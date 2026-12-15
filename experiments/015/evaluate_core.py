"""Read-only evaluation of an append-only 015 run. See EVALUATION.md.

    python experiments/015/evaluate_core.py dev8-v1 [--out NEW.json]

Only committed task events count. No Journal, writer locks, repairs, inference,
or writes inside a run. The first-attempt view cannot use descendants of a
recovered source. For pairwise calls, censor only the affected responses.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
import math
from pathlib import Path

import numpy as np

from detector import iou
from graphs import merge, source_ids
from sg_log import HERE, digest, packed, read, sha, stream_rows

ALIASES = HERE.parent / "003/config.json"
CONFIG = read(ALIASES)
SEED = 20261215
REPS = 10000
POOL_NAMES = ("OQ", "OG", "JQ", "JG", "D", "OQ+D", "OG+D", "JQ+D", "JG+D")
PENDING = {"unplanned", "planned", "running"}
INFERENCE = {"dino_query", "joint", "objects", "description", "text", "F", "P"}


def prefix(path):
    """Bound each read, even if the producer is appending more complete rows."""
    if not path.exists():
        return
    with path.open("rb") as f:
        limit = path.stat().st_size
        while f.tell() < limit:
            line = f.readline(limit - f.tell())
            if not line.endswith(b"\n"):
                return
            yield json.loads(line)


class Snapshot:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        manifest = read(self.folder / "manifest.json")
        self.run_id = manifest["run_id"]
        self.config = manifest["config"]
        self.fp = manifest["config_sha256"]
        if digest(self.config) != self.fp or self.folder.name != self.run_id:
            raise ValueError("manifest mismatch")
        self.seq, self.utc = 0, None
        self.tasks = {}
        # Task completion is the commit marker. Attempts and artifacts referenced
        # by a completed task must already be durable at that cut.
        for r in prefix(self.folder / "tasks.jsonl"):
            if (r["event_seq"] != self.seq + 1 or r["config_sha256"] != self.fp
                    or r["run_id"] != self.run_id):
                raise ValueError("inconsistent task journal")
            self.seq, self.utc = r["event_seq"], r["utc"]
            self.tasks[r["task_id"]] = r
        self.history = defaultdict(list)
        for a in prefix(self.folder / "attempts.jsonl"):
            tid = a["task_id"]
            if a["event"] == "end" and self.tasks.get(tid, {}).get("state") == "finished":
                self.history[tid].append(a)
        for tid, t in self.tasks.items():
            if t["state"] not in ("finished", "reused"):
                continue
            attempts = self.history[t.get("reused_from", tid)]
            if (not attempts or [a["attempt_no"] for a in attempts] != list(range(1, len(attempts)+1))
                    or attempts[-1]["attempt_id"] != t["selected_attempt_id"]
                    or attempts[-1]["response_artifact_id"] != t["response_artifact_id"]
                    or attempts[-1]["outcome"] != t["outcome"]
                    or any(a["request_sha256"] != t["request_sha256"] for a in attempts)):
                raise ValueError("inconsistent attempt history " + tid)
        self.artifacts, self.bytes = {}, Counter()
        for art in prefix(self.folder / "artifacts.jsonl"):
            tid = art["task_id"]
            if tid in self.history:
                self.bytes[tid] += art["size"]
                if self.tasks[tid]["stage"] in {"graph", "objects", "joint", "dino_postprocess"}:
                    self.artifacts[art["artifact_id"]] = art
        self.parents = {}
        self.results = {}

    def load(self, tid, request=False):
        t = self.tasks[tid]
        k = t["output_artifact_ids"][0] if request else t["response_artifact_id"]
        a = self.artifacts[k]
        path = (self.folder / a["path"]).resolve()
        if not path.is_relative_to(self.folder) or a["attempt_id"] != t["selected_attempt_id"]:
            raise ValueError("invalid artifact reference " + tid)
        raw = path.read_bytes()
        if digest(raw) != a["sha256"]:
            raise ValueError("artifact checksum mismatch " + tid)
        obj = json.loads(raw)
        if request:
            if digest([self.fp, obj]) != t["request_sha256"]:
                raise ValueError("request mismatch " + tid)
            return obj
        if obj["request_sha256"] != t["request_sha256"] or obj["outcome"] != t["outcome"]:
            raise ValueError("response mismatch " + tid)
        return obj["result"]

    def direct(self, tid):
        if tid in self.parents:
            return self.parents[tid]
        t = self.tasks[tid]
        parents = t["parent_task_ids"]
        if t["stage"] == "graph" and t["state"] not in PENDING:
            if t["state"] == "upstream_failed":
                refs = t["reason"]
            else:
                obj = self.load(tid, request=True)
                if obj["condition"]["condition_id"] != t["condition_id"]:
                    raise ValueError("graph condition mismatch " + tid)
                refs = obj["dependencies"]
            parents = [r["task_id"] for r in refs]
            for ref in refs:
                p = self.tasks[ref["task_id"]]
                if (p.get("outcome", p["state"]) != ref["outcome"]
                        or p.get("response_artifact_id") != ref["response_artifact_id"]):
                    raise ValueError("graph dependency mismatch " + tid)
        self.parents[tid] = parents
        return parents

    def closure(self, roots):
        stack, visited = list(roots), set()
        while stack:
            t = stack.pop()
            if t in self.tasks and t not in visited:
                visited.add(t)
                stack.extend(self.direct(t))
        return visited

    def status(self, tid, first):
        t = self.tasks.get(tid)
        if not t:
            return "unplanned"
        if first and t["state"] in ("finished", "reused"):
            if any(self.status(p, True) != "ok" for p in t["parent_task_ids"]):
                return "upstream_failed"
            return self.history[t.get("reused_from", tid)][0]["outcome"]
        return t.get("outcome", t["state"])

    def result(self, tid, first):
        if self.status(tid, first) != "ok":
            return None
        if tid not in self.results:
            self.results[tid] = self.load(tid)
        return self.results[tid]

    def cost(self, tids):
        """Logical requests and de-duplicated measured work in their closure."""
        ids = sorted(set(tids))
        physical = sorted({self.tasks[t].get("reused_from", t) for t in ids
                           if self.tasks[t]["state"] in ("finished", "reused")})
        records = [a for t in physical for a in self.history[t]]
        stages = Counter(self.tasks[t]["stage"] for t in physical)
        by_stage = Counter()
        for a in records:
            by_stage[self.tasks[a["task_id"]]["stage"]] += a["duration_s"] or 0
        return dict(logical_tasks=len(ids), committed=len(physical),
                    reused=sum(self.tasks[t]["state"] == "reused" for t in ids),
                    inference_requests=sum(stages[k] for k in INFERENCE),
                    committed_by_stage=stages, attempted_s_by_stage=by_stage,
                    attempts=len(records), retries=len(records)-len(physical),
                    missing_duration=sum(a["duration_s"] is None for a in records),
                    first_s=sum(self.history[t][0]["duration_s"] or 0 for t in physical),
                    selected_s=sum(self.history[t][-1]["duration_s"] or 0 for t in physical),
                    all_s=sum(by_stage.values()), artifact_bytes=sum(self.bytes[t] for t in physical),
                    first_outcomes=Counter(self.history[t][0]["outcome"] for t in physical),
                    selected_outcomes=Counter(self.history[t][-1]["outcome"] for t in physical))


def targets(s):
    test = s.config["phase"] == "test"
    data = HERE / "dataset"
    gt = data / "evaluation" / ("annotations.jsonl" if test else "dev40-annotations.jsonl")
    index = data / ("images.jsonl" if test else "dev40.jsonl")
    rows = list(stream_rows(gt))
    lookup = {r["id"]: r for r in rows}
    checks = {r["id"]: r["sha256"] for r in stream_rows(index)}
    images = s.config["sources"]
    if (len(lookup) != len(rows) or not images or len(set(r["id"] for r in images)) != len(images)
            or any(checks.get(r["id"]) != r["sha256"] for r in images)):
        raise ValueError("wrong or duplicate evaluation image")
    return [lookup[r["id"]] for r in images], sha(gt)


def norm(value, predicate=False, no_glass=False):
    key = value.strip().lower()
    if key == "glass" and no_glass:
        return key
    return CONFIG["predicate_aliases" if predicate else "class_aliases"].get(key, key)


def detect(gt, nodes, threshold=.5, no_glass=False):
    nodes = nodes or []
    out = {"id": gt["id"], "group": gt["group"], "n": len(nodes),
           "p": len(nodes)*(len(nodes)-1)//2}
    for side in ("subject", "object"):
        ref = gt[side]
        values = {n["uid"]: iou(n["bbox"], ref["bbox"]) for n in nodes
                  if norm(n["label"], no_glass=no_glass) == norm(ref["label"])}
        best = max(values, key=values.get, default=None)
        # A nominal 0.5 can be 0.49999999999999994 after the union subtraction.
        matches = sorted(k for k, v in values.items()
                         if v >= threshold or math.isclose(v, threshold, rel_tol=1e-15))
        out[side] = dict(label=ref["label"], best_id=best, iou=values.get(best, 0), matches=matches)
    a, b = out["subject"]["matches"], out["object"]["matches"]
    out["both"] = any(x != y for x in a for y in b)
    out["endpoints"] = int(bool(a)) + int(bool(b))
    return out


def pools(s, gt, first):
    pools, info = {}, {}
    for name in POOL_NAMES:
        tids = source_ids(name, gt["id"])
        states = {t: s.status(t, first) for t in tids}
        missing = [v for v in states.values() if v != "ok"]
        nodes, trace, unsuppressed = None, [], None
        if not missing:
            if "+" in name:
                base = pools[name.split("+")[0]]
                nodes, trace = merge(base, pools["D"])
                unsuppressed = detect(gt, base + pools["D"])["both"]
            else:
                nodes = [{**n, "uid": name+"/"+n["id"], "origin": name}
                         for n in s.result(tids[0], first)["nodes"]]
        pools[name] = nodes
        row = detect(gt, nodes)
        row.update(status=missing[0] if missing else "ok", sources=states,
                   overlap_pairs_08=sum(a["label"] == b["label"] and iou(a["bbox"], b["bbox"]) >= .8
                                        for a, b in combinations(nodes or [], 2)),
                   suppressed=sum(not r["kept"] for r in trace), both_before_merge=unsuppressed)
        info[name] = row
    return pools, info


def origin(edge, by_id):
    count = sum(by_id[edge[k]]["origin"] == "D" for k in ("subject_id", "object_id"))
    return ("vlm", "mixed", "dino")[count]


def match(gt, det, edges, riding=False):
    sub, obj = det["subject"]["matches"], det["object"]["matches"]
    accepted = {norm(gt["predicate"], predicate=True)}
    if riding and "on" in accepted and norm(gt["object"]["label"]) in ("bicycle", "horse"):
        accepted.add("riding")
    hits, reverse, other, different_pair = [], [], 0, 0
    for e in edges:
        x, y = e["subject_id"], e["object_id"]
        if x == y:
            continue
        forward, rev = x in sub and y in obj, y in sub and x in obj
        if norm(e["predicate"], predicate=True) in accepted:
            if forward:
                hits.append(e)
            if rev:
                reverse.append(e)
            if not (forward or rev) and (x in sub or y in obj):
                different_pair += 1
        elif forward:
            other += 1
    return hits, reverse, other, different_pair


def score(s, gt, c, first, nodes, det):
    ident, name = gt["id"], c["nodes"]
    tid = "graph/"+c["condition_id"]+"/"+ident
    state = s.status(tid, first)
    dependencies = s.closure([tid])
    bad = {t: s.status(t, first) for t in dependencies if s.status(t, first) != "ok"}
    graph = s.result(tid, first)
    if graph is not None and (nodes is None or any(s.tasks[t]["stage"] in {"description", "graph"} for t in bad)):
        state, graph = "upstream_failed", None
    if graph is not None and graph["nodes"] != nodes:
        raise ValueError("candidate origin/coordinates changed " + tid)
    graph = graph or dict(edges=[], issues=[], failed=[], verification=[])
    if any(t not in dependencies for t in graph["failed"]):
        raise ValueError("untracked missing relation call " + tid)
    lookup = {n["uid"]: n for n in nodes or []}
    if len(lookup) != len(nodes or []):
        raise ValueError("nonunique candidate IDs " + tid)
    # The graph assembler has already removed invalid and duplicate edges.
    issues = [i for i in graph["issues"] if i["task_id"] not in bad]
    rejected = {i["task_id"] for i in issues}
    edges = []
    for e in graph["edges"]:
        refs = {e["task_id"], e.get("verification_task_id")} - {None}
        if not refs <= dependencies:
            raise ValueError("untracked edge " + tid)
        if not refs.intersection(bad):
            edges.append(e)
    hits, rev, other, different = match(gt, det, edges)
    strict = [e for e in edges if e["task_id"] not in rejected and e.get("verification_task_id") not in rejected]
    sens = {f"iou_{v}": bool(match(gt, detect(gt, nodes, threshold=v), edges)[0]) for v in (.3, .7)}
    sens.update(no_glass=bool(match(gt, detect(gt, nodes, no_glass=True), edges)[0]),
                accept_riding=bool(match(gt, det, edges, riding=True)[0]),
                reject_issue_response=bool(match(gt, det, strict)[0]))
    sub, obj = det["subject"]["matches"], det["object"]["matches"]

    def relevant(t):
        if s.tasks[t]["stage"] != "P":
            return True
        pair = set(s.tasks[t]["meta"]["display"].values())
        return any(x != y and {x, y} == pair for x in sub for y in obj)

    lost = {t: v for t, v in bad.items() if s.tasks[t]["stage"] in ("F", "P", "text")}
    target_lost = [t for t in sorted(lost) if det["both"] and relevant(t)]
    decisions, target_decisions = Counter(), Counter()
    for v in graph["verification"]:
        if v["original"]["task_id"] in bad:
            continue
        decision = "missing" if v["task_id"] in bad else v["decision"]
        decisions[decision] += 1
        if match(gt, det, [v["original"]])[0]:
            target_decisions[decision] += 1
    empty = state == "ok" and not edges and not lost and not issues
    reasons = set()
    if not hits:
        if state in PENDING:
            reasons.add("pending")
        elif state != "ok":
            reasons.add(state)
        if nodes is None:
            reasons.add("detection_pending" if det["status"] in PENDING else "detection_failed")
        elif not det["both"]:
            if not sub:
                reasons.add("subject_absent")
            if not obj:
                reasons.add("object_absent")
            if sub and obj:
                reasons.add("same_candidate")
        elif state == "ok":
            if target_lost:
                reasons.add("target_missing")
            if any(relevant(t) for t in rejected):
                reasons.add("target_structural_issue")
            if rev:
                reasons.add("reverse")
            if other:
                reasons.add("other_predicate")
            if different:
                reasons.add("different_pair")
            if target_decisions["remove"]:
                reasons.add("verification_removed")
            if not reasons:
                reasons.add("empty" if empty else "target_not_returned")
    return dict(id=ident, group=gt["group"], state=state, pool=name, both=det["both"],
                endpoints=det["endpoints"], hit=bool(hits), reverse=bool(rev), e=len(edges),
                direction="both" if hits and rev else "forward" if hits else "reverse" if rev else "neither",
                hits=hits, normal_empty=empty, issues=Counter(i["reason"] for i in issues),
                missing=lost, missing_target=target_lost, dependency_failures=Counter(bad.values()),
                reasons=sorted(reasons), verification=decisions, target_verification=target_decisions,
                edge_origin=Counter(origin(e, lookup) for e in edges),
                hit_origin=Counter(origin(e, lookup) for e in hits), sensitivity=sens)


def ratio(n, d):
    return n/d if d else None


def total(rows, field):
    counts = Counter()
    for r in rows:
        value = r[field]
        if isinstance(value, dict):
            value = {k: int(v) for k, v in value.items()}
        counts.update(value)
    return counts


def grouped(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["group"]].append(r)
    return groups


def detector_summary(rows):
    n = len(rows)
    endpoints = sum(r["endpoints"] for r in rows)
    both = sum(r["both"] for r in rows)
    counts = defaultdict(Counter)
    for r in rows:
        for side in ("subject", "object"):
            cell = counts[r[side]["label"]]
            cell["targets"] += 1
            cell["found"] += bool(r[side]["matches"])
    return dict(images=n, states=Counter(r["status"] for r in rows), endpoints=endpoints,
                endpoint_rate=ratio(endpoints, 2*n), both=both, both_rate=ratio(both, n),
                classes=counts, candidates=sum(r["n"] for r in rows), pairs=sum(r["p"] for r in rows),
                overlap_pairs_08=sum(r["overlap_pairs_08"] for r in rows),
                suppressed=sum(r["suppressed"] for r in rows),
                both_lost_to_suppression=[r["id"] for r in rows if r["both_before_merge"] and not r["both"]])


def summary(rows):
    n = len(rows)
    hits = sum(r["hit"] for r in rows)
    both = sum(r["both"] for r in rows)
    pending = sum(r["state"] in PENDING for r in rows)
    return dict(images=n, pending=pending, states=Counter(r["state"] for r in rows),
                endpoints=sum(r["endpoints"] for r in rows), both=both, hits=hits,
                rate=ratio(hits, n), rate_given_both=ratio(hits, both),
                direction=Counter(r["direction"] for r in rows), reasons=total(rows, "reasons"),
                edges=sum(r["e"] for r in rows), normal_empty=sum(r["normal_empty"] for r in rows),
                issues=total(rows, "issues"), missing=Counter(v for r in rows for v in r["missing"].values()),
                missing_target=sum(len(r["missing_target"]) for r in rows),
                verification=total(rows, "verification"), target_verification=total(rows, "target_verification"),
                edge_origin=total(rows, "edge_origin"), hit_origin=total(rows, "hit_origin"),
                sensitivity_hits=total(rows, "sensitivity"))


def bootstrap_weights(gts):
    """Every paired comparison uses exactly the same within-stratum draws."""
    weights = np.zeros((REPS, len(gts)), dtype=np.int16)
    rng = np.random.default_rng(SEED)
    groups = defaultdict(list)
    for i, r in enumerate(gts):
        groups[r["group"]].append(i)
    for k in sorted(groups):
        idx = groups[k]
        weights[:, idx] = rng.multinomial(len(idx), [1/len(idx)] * len(idx), size=REPS)
    return weights


def contrasts(conditions):
    pairs = {}

    def add(a, b, label):
        if a in conditions and b in conditions:
            pairs.setdefault((a, b), []).append(label)

    for m in "QG":
        add(f"A-O{m}-P{m}", f"A-D-P{m}", "primary_replace")
        add(f"A-O{m}-P{m}", f"A-O{m}D-P{m}", "primary_add")
        solo = {c["solo_method"]: k for k, c in conditions.items() if c["models"] == m}
        for a, b in ((1,4), (2,3), (4,5), (2,4), (3,5), (2,6), (2,7)):
            add(solo.get("S"+str(a)), solo.get("S"+str(b)), f"S{a}_S{b}")
    for a, x in conditions.items():
        for b, y in conditions.items():
            same = x["relation_model"] == y["relation_model"]
            if x["nodes"] == y["nodes"]:
                if same and (x["method"], y["method"]) == ("F", "P"):
                    add(a, b, "F_P")
                if not same and x["relation_model"] == "Q" and x["method"] == y["method"]:
                    add(a, b, "Q_G_judge")
            if same and x["method"] == y["method"] and x["method"] in ("F", "P"):
                if y["nodes"] == x["nodes"]+"+D":
                    add(a, b, "add_D")
                if x["nodes"] == "D" and y["nodes"].endswith("+D"):
                    add(a, b, "add_VLM")
                if x["nodes"].startswith("O") and y["nodes"] == "J"+x["nodes"][1:]:
                    add(a, b, "O_J")
                if "Q" in x["nodes"] and y["nodes"] == x["nodes"].replace("Q", "G"):
                    add(a, b, "Q_G_candidates")
            if (x["models"] == "Q" and y["models"] == "G"
                    and x["solo_method"] == y["solo_method"]):
                add(a, b, "Q_G_solo")
    return pairs


def cell(a, b):
    return "both" if a and b else "base_only" if a else "other_only" if b else "neither"


def compare(base, other, weights):
    if [r["id"] for r in base] != [r["id"] for r in other]:
        raise ValueError("unpaired images")
    changes, eligibility, groups = Counter(), defaultdict(Counter), defaultdict(Counter)
    gains, losses, new_coverage, alternative = [], [], [], []
    delta = []
    for a, b in zip(base, other):
        change = cell(a["hit"], b["hit"])
        changes[change] += 1
        eligibility[cell(a["both"], b["both"])][change] += 1
        groups[a["group"]][change] += 1
        delta.append(int(b["hit"])-int(a["hit"]))
        if change == "other_only":
            gains.append(a["id"])
            (alternative if a["both"] else new_coverage).append(a["id"])
        if change == "base_only":
            losses.append(a["id"])
    common = eligibility["both"]
    n = sum(common.values())
    pending = any(r["state"] in PENDING for r in base + other)
    interval = None
    if not pending:
        draws = (weights @ np.asarray(delta, dtype=np.int32)) / len(delta)
        interval = np.percentile(draws, [2.5, 97.5]).tolist()
    return dict(pending=pending, paired=changes, gains=gains, losses=losses, groups=groups,
                delta=sum(delta)/len(delta), delta_ci95=interval, by_both=eligibility,
                common_both=n, base_common_rate=ratio(common["both"]+common["base_only"], n),
                other_common_rate=ratio(common["both"]+common["other_only"], n),
                gains_new_coverage=new_coverage, gains_already_covered=alternative,
                edge_delta=sum(b["e"]-a["e"] for a, b in zip(base, other)))


def view(s, gts, conditions, weights, first):
    detector_rows, rows = defaultdict(list), defaultdict(list)
    for gt in gts:
        candidates, scores = pools(s, gt, first)
        for pool, r in scores.items():
            detector_rows[pool].append(r)
        for name, c in conditions.items():
            pool = c["nodes"]
            rows[name].append(score(s, gt, c, first, candidates[pool], scores[pool]))
    methods = {}
    for name, data in rows.items():
        groups = {k: summary(v) for k, v in grouped(data).items()}
        macro = sum(g["rate"] for g in groups.values())/4 if len(groups) == 4 else None
        methods[name] = dict(**summary(data), groups=groups, group_macro_rate=macro)
    comparisons = []
    for (a, b), labels in contrasts(conditions).items():
        stats = compare(rows[a], rows[b], weights)
        if "add_D" in labels and conditions[a]["method"] == "P" and not stats["pending"]:
            stats["investigate_nonmonotonic_loss"] = stats["losses"]
        comparisons.append(dict(base=a, other=b, labels=labels, **stats))
    detections = {k: dict(**detector_summary(v), groups={g: detector_summary(z)
                  for g, z in grouped(v).items()}) for k, v in detector_rows.items()}
    return dict(conditions=methods, detectors=detections, comparisons=comparisons,
                rows=rows, detector_rows=detector_rows)


def evaluate(folder):
    s = Snapshot(folder)
    gts, gt_hash = targets(s)
    conditions = {r["condition_id"]: r for r in s.config["conditions"] if r["scope"] == "core"}
    if len(conditions) != 36:
        raise ValueError("expected 36 core conditions")
    weights = bootstrap_weights(gts)
    first = view(s, gts, conditions, weights, True)
    selected = view(s, gts, conditions, weights, False)
    pending = sum(c["pending"] for c in selected["conditions"].values())
    costs = {k: s.cost(s.closure("graph/"+k+"/"+gt["id"] for gt in gts)) for k in conditions}
    detectors = {k: s.cost(s.closure(t for gt in gts for t in source_ids(k, gt["id"])))
                 for k in POOL_NAMES}
    retry_changes = {}
    for k in conditions:
        retry_changes[k] = dict(added=[], lost=[])
        for a, b in zip(first["rows"][k], selected["rows"][k]):
            if a["hit"] != b["hit"]:
                retry_changes[k]["added" if b["hit"] else "lost"].append(a["id"])
    memory = []
    for r in prefix(s.folder / "gpu.jsonl"):
        if s.utc and r["utc"] <= s.utc and r.get("fields", [])[:1] == ["MiB"]:
            value = r["values"].split(",")[0].strip()
            if value.isdigit():
                memory.append(int(value))
    return dict(schema_version=1, run_id=s.run_id, config_sha256=s.fp,
                event_seq=s.seq, last_event_utc=s.utc, phase=s.config["phase"],
                annotation_sha256=gt_hash, aliases_sha256=sha(ALIASES),
                code_sha256={f: sha(HERE/f) for f in ("evaluate_core.py", "graphs.py", "detector.py")},
                planned_images=len(gts), planned_graphs=len(gts)*len(conditions),
                pending_graphs=pending, complete=pending == 0,
                bootstrap=dict(seed=SEED, repetitions=REPS, unit="image within group"),
                caveat="Prespecified single positives per image only. No precision or human labels. "
                       "Pending images remain in the denominator. Interpret unfinished runs as progress only.",
                first=first, selected=selected, retry_changes=retry_changes,
                cost=dict(conditions=costs, detectors=detectors, physical_run=s.cost(s.tasks),
                          sampled_device_peak_mib=max(memory, default=None),
                          caveat="Committed task function durations only. No startup, switching or journal I/O. "
                                 "Not BUD3 standalone wall times. Condition closures overlap. "
                                 "Unassembled graphs have no dependency costs. Physical run includes diagnostics."))


def brief(report):
    primary = report["first"]
    return dict(run_id=report["run_id"], event_seq=report["event_seq"],
                planned_graphs=report["planned_graphs"], pending_graphs=report["pending_graphs"],
                images=report["planned_images"], complete=report["complete"], caveat=report["caveat"],
                first_both={k: r["both"] for k, r in primary["detectors"].items()},
                first_hits={k: r["hits"] for k, r in primary["conditions"].items() if r["pending"] < r["images"]},
                primary=[r for r in primary["comparisons"] if not r["pending"]
                         and any(label.startswith("primary_") for label in r["labels"])])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--out", type=Path, help="new JSON report path outside runs/")
    args = parser.parse_args()
    runs = (HERE / "runs").resolve()
    folder = (runs / args.run_id).resolve()
    if folder.parent != runs or folder.name != args.run_id:
        parser.error("expected an existing local run ID")
    if args.out and args.out.resolve().is_relative_to(runs):
        parser.error("output must be outside runs/")
    report = evaluate(folder)
    if args.out:
        with args.out.open("xb") as f:
            f.write(packed(report) + b"\n")
    print(json.dumps(brief(report), indent=2))


if __name__ == "__main__":
    main()
