"""Read-only 015 diagnostic evaluation. No model loads, repairs or run writes.

python experiments/015/evaluate_extras.py RUN_ID [--out NEW.json] [--timings TIMES.json]

TIMES.json is a list in combinations.budget3 format. Its absence leaves BUD3
unmeasured. A colon in a result key denotes a secondary view of an existing task.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
import math
from pathlib import Path

import combinations as combo
import evaluate_core as ec
from catalog import catalog
from detector_extras import fixed_pairs
from graphs import edge_key
from sg_log import HERE, digest, packed, read, sha
from solo_extras import _model_only


INFERENCE = ec.INFERENCE | {"classify", "resolve", "class_names", "plain", "triples",
                            "choice", "pair", "dual"}
PAIR_SAMPLE = {"X03", "X04", "X06", "X07", "X08"}
NO_RELATION = {"X02", "V00"}
FAMILIES = {r["family"] for r in catalog() if r["scope"] == "diagnostic"
            and r["family"] not in {"BUD3", "NEG", "V03"} and r["family"][0] in "XHTVB"}


class Snapshot(ec.Snapshot):
    def __init__(self, folder):
        super().__init__(folder)
        self.core = {c["condition_id"]: c for c in self.config["conditions"] if c["scope"] == "core"}
        self.extra = {c["condition_id"]: c for c in self.config["conditions"] if c["family"] in FAMILIES}
        expected = {c["condition_id"] for c in catalog() if c["family"] in FAMILIES}
        if len(self.core) != 36 or set(self.extra) != expected:
            raise ValueError("unexpected protocol inventory")
        self.solo_checked = defaultdict(set)
        self._first = {}
        if any(t["stage"] in {"consensus", "majority"} for t in self.tasks.values()):
            for art in ec.prefix(self.folder / "artifacts.jsonl"):
                if self.tasks.get(art["task_id"], {}).get("stage") in {"consensus", "majority"}:
                    self.artifacts[art["artifact_id"]] = art

    def status(self, tid, first):
        if not first:
            return super().status(tid, False)
        if tid not in self._first:
            self._first[tid] = super().status(tid, True)
        return self._first[tid]

    def direct(self, tid):
        t = self.tasks[tid]
        code = t["condition_id"]
        if t["stage"] != "graph" or code in self.core or tid in self.parents:
            return super().direct(tid)
        known, meta = t["parent_task_ids"], t["meta"]
        missing = meta.get("missing", []) + meta.get("unavailable", [])
        parents = list(dict.fromkeys(known + missing))
        if self.status(tid, False) == "ok":
            request = self.load(tid, request=True)
            if request["condition"] != code:
                raise ValueError("wrong condition " + tid)
            if code.startswith("X"):
                m, ident = self.extra[code]["model"], t["unit_id"]
                graph = self.result(tid, False)
                refs = graph["dependencies"]
                records = [dict(task_id=p, response=self.tasks[p].get("response_artifact_id"),
                                state=self.tasks[p]["state"]) for p in refs]
                if (set(refs) != set(parents) or records != request["dependencies"]
                        or request["graph_sha256"] != digest(graph) or graph["source_model"] != m
                        or any(n["origin"] not in {code, f"O{m}", f"J{m}"} for n in graph["nodes"])):
                    raise ValueError("wrong single-model provenance " + tid)
                for p in parents:
                    _model_only(self, p, m, ident, self.solo_checked[(m,ident)])
            elif (request["image_id"] != t["unit_id"] or request["meta"] != meta
                  or request["references"] != [self.tasks[k]["response_artifact_id"] for k in known]):
                raise ValueError("wrong graph dependency " + tid)
        if any(self.tasks[p]["unit_id"] != t["unit_id"] for p in parents if p in self.tasks):
            raise ValueError("mixed images " + tid)
        self.parents[tid] = parents
        return parents

    def cost(self, tids):
        r = super().cost(tids)
        r["inference_requests"] = sum(r["committed_by_stage"][stage] for stage in INFERENCE)
        r["logical_inference_tasks"] = sum(self.tasks[t]["stage"] in INFERENCE for t in tids)
        r["reused_inference_tasks"] = sum(self.tasks[t]["stage"] in INFERENCE
                                          and self.tasks[t]["state"] == "reused" for t in tids)
        return r


def inventory(s, ids, t02):
    """Task denominators exclude secondary views, the 36 core and BUD3 timings."""
    plans = {}
    for code, c in s.extra.items():
        identifiers = t02 if c["family"] == "T02" else ids
        plans[code] = ["graph/" + code + "/" + ident for ident in identifiers]
    consensus = {}
    for m in "QG":
        for method in ("S1", "S3"):
            for regime in ("fixed", "sampled"):
                code = f"X12-{m}-{method}-{regime}"
                consensus[code] = [f"consensus/{code}/{i}" for i in ids]
    for v in ("QG", "GQ", "QGD", "GQD"):
        consensus["T02-"+v] = [f"consensus/T02-{v}/{i}" for i in t02]
    expected = {tid for units in [*plans.values(), *consensus.values()] for tid in units}
    actual = {tid for tid in s.tasks if tid.startswith(("graph/", "consensus/"))
              and tid.split("/")[1].split("-")[0] in FAMILIES}
    for tid in actual:
        kind, code, ident = tid.split("/")
        stage = "graph" if kind == "graph" else "majority" if code.startswith("X") else "consensus"
        t = s.tasks[tid]
        if (t["stage"], t["condition_id"], t["unit_id"]) != (stage, code, ident):
            raise ValueError("incorrect graph task " + tid)

    def tally(tasks):
        states = Counter(s.status(t, False) for t in tasks)
        pending = sum(states[k] for k in ec.PENDING)
        return dict(expected=len(tasks), pending=pending, terminal=len(tasks)-pending, states=states)

    def summary(mapping):
        families = defaultdict(list)
        for code, tasks in mapping.items():
            families[code.split("-")[0]].extend(tasks)
        return dict(**tally([t for tasks in mapping.values() for t in tasks]),
                    families={f:tally(tasks) for f,tasks in families.items()},
                    by_condition={code:tally(tasks) for code,tasks in mapping.items()})

    solo = Counter()
    for tid, row in s.tasks.items():
        if tid.startswith("solo/") and "/X12/" in tid:
            if row["state"] == "reused" or row.get("cacheable"):
                raise ValueError("cached repeat " + tid)
            solo[row["state"]] += 1
    return {**plans, **consensus}, dict(graphs=summary(plans), consensus=summary(consensus),
                                       unexpected=sorted(actual - expected), x12_request_states=solo)


def secondary(code):
    if code.startswith("BUD1-"):
        return ["", "F"]
    if code.startswith("X07-") and code.endswith("-reverse-options"):
        return ["", "binary8"]
    if code.startswith("H11-") and code.endswith("-recheck"):
        return ["", "own"]
    if code.startswith("T02-") and code.count("-") == 1:
        return ["intersection", "union"]
    if code.startswith("T03-") and code.endswith("-noD"):
        return ["", "F-agree", "P-agree"]
    return [""]


def branch(g, suffix):
    if not suffix:
        return g
    if suffix == "F":
        return dict(g["full"], selection=g["selection"])
    if suffix == "binary8":
        return dict(g["binary8"], sample=g["sample"])
    if suffix == "own":
        return dict(nodes=g["nodes"], edges=g["own_recheck"], issues=g["issues"])
    agree = g["full" if suffix == "F-agree" else "pairs"] if suffix.endswith("-agree") else g
    return dict(nodes=g["nodes"], edges=agree.get(suffix, agree["intersection"]),
                issues=[i for items in agree["per_model_issues"].values() for i in items],
                failed=agree["failed"])


def sample(g):
    if "sample" in g:
        return g["sample"]
    if "groups" in g:
        return g["groups"]
    if "requests" in g:
        return [list(item["display"].values()) for item in g["requests"]]
    return None


def check_counts(s, tid, g):
    """Check saved counts against distinct outputs and protocol-derived request counts."""
    kind, code, ident = tid.split("/")
    family, m, variant = code.split("-", 2) if code.count("-") >= 2 else (None, None, None)
    n = len(g["nodes"])
    p = math.comb(n,2)
    expected = dict(n=n, p=p, e=len(g.get("edges", [])), missing=len(g.get("failed", [])))
    if kind == "graph" and any(g["counts"][key] != value for key,value in expected.items()):
        raise ValueError("output count mismatch " + tid)
    if "sample" in g:
        reference = [[x["uid"] for x in pair] for pair in fixed_pairs(ident, g["nodes"])]
        if g["sample"] != reference or g["sample_count"] != len(reference):
            raise ValueError("pair sample drift " + tid)
    if kind == "consensus":
        parents = s.direct(tid)
        request = s.load(tid, request=True)
        if code.startswith("X12"):
            if (len(parents) != 3 or request["votes_required"] != 2
                    or request["references"] != [s.tasks[t]["response_artifact_id"] for t in parents]):
                raise ValueError("bad vote references " + tid)
        elif parents != [f"graph/T02-{k}-{code[4:]}/{ident}" for k in "QG"] or parents != request["tasks"]:
            raise ValueError("bad consensus references " + tid)
        return
    if family == "V00" and len(g["geometry"]) != 2*p:
        raise ValueError("incomplete geometry " + tid)
    if family.startswith("X"):
        count = sum(t.startswith("solo/") for t in s.direct(tid))
        slots = min(6, p)
        want = None
        if family in PAIR_SAMPLE:
            want = slots * {"direction4":4, "binary8":8, "reverse-options":12}.get(variant, 1)
        elif family == "X01":
            want = {"schema":0, "plain":1, "relation-first":2}[variant]
        elif family == "X02":
            want = {"single":0, "tiles":4, "per-class":10}[variant]
        elif family == "X05":
            want = sum(math.comb(n, k) for k in (2,3,4) if variant in ("group"+str(k), "union"))
        elif family == "X09":
            want = 0 if variant == "full" else 2*slots-len(g["not_extracted"])
        elif family == "X10":
            source = s.result(f"graph/A-O{m}-F{m}/{ident}", False)
            want = int(bool(source and not source["failed"] and n >= 2))
        elif family == "X11":
            want = int(not variant.endswith("4096"))
            want += int(variant.startswith("desc") and g["text_outcome"] == "ok" and n >= 2)
        elif family == "X12":
            want = 1 if variant.startswith("S1") else slots
        if count != want:
            raise ValueError(f"solo request count {count} != {want} {tid}")
    if "requests" in g:
        expected_p = p
        if family in {"BUD1", "BUD2", "H12"}:
            om = s.result(f"{m}/objects/{ident}", False)["nodes"]
            d = s.result(f"D00/{ident}", False)["nodes"]
            if family == "BUD1":
                k = min(6, len(om), len(d))
                if (k != g["selection"]["k"] or n + g["selection"]["shortage"] != k
                        or len(g["full"]["requests"]) != int(n >= 2)):
                    raise ValueError("candidate budget mismatch " + tid)
            elif family == "BUD2":
                merged = ec.merge([dict(x,uid="O/"+x["id"]) for x in om],
                                  [dict(x,uid="D/"+x["id"]) for x in d])[0]
                expected_p = min(15, *(math.comb(len(group),2) for group in (om,d,merged)))
                if expected_p != g["selection"]["b"]:
                    raise ValueError("pair budget mismatch " + tid)
            elif variant in {"nearest", "random"}:
                near = s.result(f"graph/H12-{m}-nearest/{ident}", False)
                expected_p = len(near["requests"]) if near else len(g["requests"])
        full = g.get("full", {}).get("requests", [])
        if len(g["requests"]) != expected_p or s.tasks[tid]["meta"]["logical_requests"] != expected_p+len(full):
            raise ValueError("logical request mismatch " + tid)
        if not {r["task_id"] for r in g["requests"]+full} <= set(s.direct(tid)):
            raise ValueError("untracked request " + tid)


def features(g, gt, det, code):
    """Additive factors only. No precision labels inferred from unmatched outputs."""
    f = Counter()
    family = code.split("-")[0]
    f["overlap_08"] = sum(a["label"] == b["label"] and ec.iou(a["bbox"],b["bbox"]) >= .8
                          for a,b in combinations(g["nodes"],2))
    f["changed_box"] = sum("before_bbox" in n and n["bbox"] != n["before_bbox"] for n in g["nodes"])
    f["changed_label"] = sum("before_label" in n and n["label"] != n["before_label"] for n in g["nodes"])
    for k in ("added", "removed", "reversed", "changed_predicate", "checked", "disputed",
              "not_extracted", "evidence"):
        if k in g:
            f[k] = len(g[k])
    for k in ("words", "repeated_8grams", "before_cap", "group_count"):
        if k in g:
            f[k] = g[k]
    if "text_outcome" in g:
        f["text_" + str(g["text_outcome"])] = 1
    if family == "X02":
        f["suppressed"] = sum(bool(r.get("suppressed_by")) for r in g.get("trace", []))
        f["above_cap"] = max(0, g.get("before_cap", 0)-12)
    if family == "X12" and "votes" in g:
        f.update("edge_votes_" + str(r["count"]) for r in g["votes"])
        f["unmatched_later_nodes"] = sum(len(x["new"]) for x in g["alignment"][1:])
        if not g["failed"]:
            for a,b in combinations(g["alignment"], 2):
                left, right = (set(map(tuple,x["translated"])) for x in (a,b))
                f["repeat_pairs"] += 1
                f["identical_edge_sets"] += left == right
                f["common_edges"] += len(left & right)
                f["union_edges"] += len(left | right)
                f["added_later"] += len(right-left)
                f["lost_later"] += len(left-right)
    if family == "V00":
        f["spatial_pairs"] = len(g["geometry"])
        f["intersecting"] = sum(r["intersects"] for r in g["geometry"])
        f["covered_90pct"] = sum(r["covered_90pct"] for r in g["geometry"])
    if family == "H11":
        for r in g.get("removed", []):
            f["removed_"+r["reason"]] += 1
            if ec.match(gt, det, [r["edge"]])[0]:
                f["removed_target_"+r["reason"]] += 1
    if family == "T03" and "added" in g:
        f["added_target"] = int(bool(ec.match(gt, det, g["added"])[0]))
    selection = g.get("selection", [])
    if isinstance(selection, dict):
        for k in ("logical_queries", "shortage", "k", "b"):
            if k in selection:
                f[k] = selection[k]
        if "labels" in selection:
            for side in ("subject", "object"):
                f["not_queried_"+side] = int(ec.norm(gt[side]["label"]) not in selection["labels"])
    else:
        for r in selection:
            if "reason" in r:
                f["selection_"+r["reason"]] += 1
            if "choice" in r:
                f["choice_"+r["choice"]] += 1
            if family == "H07":
                f["classification_"+("same" if r["before"] == r["after"] else
                    r["after"] if r["after"] in {"none","uncertain"} else "different")] += 1
            if family == "H09":
                f["updated" if r.get("chosen") else "unchanged"] += 1
    for decision in g.get("decisions", []):
        f["answer_"+str(decision["answer"])] += 1
    return +f


def recovered_core_inputs(s, tid, suffix, graph, recovered):
    """Find recovered calls used by a saved core graph in this derived view.

    Core graph parents are recorded in input.dependencies rather than parent_task_ids.
    Leave their direct per-edge scoring to evaluate_core. A derivative can depend on
    a subset of these graphs (agreement and H11 controls), or only rechecked P calls.
    """
    if not recovered:
        return []
    code = tid.split("/")[1]
    dependent = set()
    for key in s.tasks[tid]["parent_task_ids"]:
        if not key.startswith("graph/") or key.split("/")[1] not in s.core:
            continue
        base = key.split("/")[1]
        if code.startswith("T03-") and suffix in {"F-agree","P-agree"}:
            if base.split("-")[-1][0] != suffix[0]:
                continue
        if code.startswith("H11-") and code.endswith("-recheck"):
            # Own-box control uses the base graph and matched-model P results.
            # The main arm uses the base graph and the checked D-box pairs.
            if suffix == "own" and base.startswith("A-D-P"):
                continue
            if not suffix and "-P" in base and not base.startswith("A-D-P"):
                continue
        affected = recovered & s.closure([key])
        if not suffix and "checked" in graph and code.startswith(("T03-","H11-")):
            checked = set(graph["checked"])
            affected = {p for p in affected if s.tasks[p]["stage"] != "P" or p in checked}
        dependent.update(affected)
    return sorted(dependent)


def response_view(s, tid, suffix, first, bad):
    """Keep independent surviving calls, censor inseparable recovered inputs."""
    state = s.status(tid, first)
    graph = s.result(tid, False)
    if graph is None:
        return state, None
    code = tid.split("/")[1]
    g = branch(graph, suffix)
    failed = set(g.get("failed",[]))
    recovered = {t for t in bad if s.status(t,False) == "ok"}
    if first and recovered_core_inputs(s, tid, suffix, graph, recovered):
        return "upstream_failed", None
    if state != "ok":
        parents = s.tasks[tid]["parent_task_ids"]
        local = {t for t in parents if t in recovered}
        if (state != "upstream_failed" or not local or "frozen_edges_from" in g
                or any(s.tasks[t]["stage"] not in {"pair","P","F","choice","dual","text","description"}
                       for t in local)):
            return state, None
        # Nested agreements, shared candidate generation and post-hoc edits
        # cannot be reconstructed safely from the final edge list alone.
        if "requests" in g:
            local &= {r["task_id"] for r in g["requests"]}
        if any("task_id" not in e for e in g["edges"]):
            return state, None
        g = {**g, "edges":[e for e in g["edges"] if e["task_id"] not in local],
             "issues":[e for e in g["issues"] if e.get("task_id") not in local]}
        for key in ("decisions","evidence"):
            if key in g:
                g[key] = [e for e in g[key] if e["task_id"] not in local]
        if "text_outcome" in g:
            for t in local:
                if s.tasks[t]["stage"] == "description":
                    g["text_outcome"] = bad[t]
                    for key in ("words","repeated_8grams","usage"):
                        g.pop(key,None)
        if code.startswith("X10-"):
            for key in ("added","removed","reversed","changed_predicate"):
                g.pop(key,None)
        failed.update(local)
        state = "ok"
    if code.startswith("X07-") and code.endswith("reverse-options"):
        # Each source graph records both question blocks in its dependencies.
        # A missing binary answer cannot count as a missing four-way answer.
        question = suffix or "direction4"
        failed = {t for t in failed|set(graph.get("failed", []))
                  if s.tasks[t]["meta"].get("question",question) == question}
        if graph.get("unknown_nodes"):
            g = dict(g,unknown_nodes=True)
    if suffix == "own":
        _,m,v = code.split("-",2)
        base = f"C-J{m}" if v.startswith("S1") else f"A-O{m}-F{m}"
        own = f"B-J{m}-P{m}" if v.startswith("S1") else f"A-O{m}-P{m}"
        for ref in (base,own):
            original = s.result(f"graph/{ref}/"+tid.split("/")[2],first)
            failed.update(original["failed"])
            if ref == own:
                g = dict(g,issues=g["issues"] + original["issues"])
    return state, dict(g,failed=sorted(failed))


def score(s, gt, tid, suffix, closure, first):
    code = tid.split("/")[1]
    family = code.split("-")[0]
    semantic = family not in NO_RELATION
    bad = {t:s.status(t, first) for t in sorted(closure-{tid}) if s.status(t, first) != "ok"}
    state,graph = response_view(s,tid,suffix,first,bad)
    g = graph or {"nodes":[], "edges":[]}
    nodes, edges = g["nodes"], g.get("edges", [])
    lookup = {n["uid"]: n for n in nodes}
    if (len(lookup) != len(nodes) or len({edge_key(e) for e in edges}) != len(edges)
            or any(e["subject_id"] == e["object_id"] or e["subject_id"] not in lookup
                   or e["object_id"] not in lookup for e in edges)):
        raise ValueError("invalid graph " + tid)
    if any(e["task_id"] not in closure for e in edges if "task_id" in e):
        raise ValueError("untracked edge " + tid)
    missing = Counter(bad.get(t, "invalid_output") for t in set(g.get("failed",[])))
    issues = Counter(i["reason"] for key in ("issues", "recheck_issues") for i in g.get(key,[]))
    det = ec.detect(gt, nodes)
    a,b = det["subject"]["matches"], det["object"]["matches"]
    hits, rev, wrong, different = ec.match(gt,det,edges)
    groups = sample(g)
    if graph and tid.startswith("consensus/X12-") and "-S3-" in code:
        groups = s.result(s.direct(tid)[0], first)["sample"]
    if groups is not None and any(not set(group) <= set(lookup) for group in groups):
        raise ValueError("foreign candidate in subset " + tid)
    possible = {frozenset((x,y)) for x in a for y in b if x != y}
    eligible = det["both"] and (groups is None or any(pair.issubset(group)
                              for group in groups for pair in possible))
    if hits and not eligible:
        raise ValueError("target absent from sample " + tid)
    displays = defaultdict(list)
    for r in g.get("requests",[]):
        displays[r["task_id"]].append(set(r["display"].values()))

    def relevant(t):
        if not eligible:
            return False
        if t is None:
            return True
        if displays[t]:
            return any(pair <= display for pair in possible for display in displays[t])
        displayed = set(s.tasks[t]["meta"].get("display",{}).values())
        if not displayed:
            return True
        if t in g.get("checked",[]) and g.get("mapping"):
            inverse = {v:k for k,v in g["mapping"].items()}
            displayed = {inverse.get(k,k) for k in displayed}
        return any(pair <= displayed for pair in possible)

    lost = [t for t in g.get("failed",[]) if relevant(t)]
    rejected = {r.get("task_id") for key in ("issues","recheck_issues") for r in g.get(key,[])}
    affected = any(relevant(t) for t in rejected)
    strict = [e for e in edges if e.get("task_id") not in rejected
              and (not affected or ("task_id" in e and not g.get("recheck_issues")))]
    def recovered(d):
        return bool(ec.match(gt,d,edges)[0]) if semantic else d["both"]
    sensitivity = {f"iou_{v}":recovered(ec.detect(gt,nodes,threshold=v)) for v in (.3,.7)}
    sensitivity["no_glass"] = recovered(ec.detect(gt,nodes,no_glass=True))
    if semantic:
        sensitivity["accept_riding"] = bool(ec.match(gt,det,edges,riding=True)[0])
        sensitivity["reject_issue_response"] = bool(ec.match(gt,det,strict)[0])
    unknown = bool(g.get("unknown_nodes")) or state != "ok"
    empty = (semantic and not unknown and not issues and not missing and not edges
             and len(nodes) >= 2 and groups != [])
    reasons = set()
    if state != "ok":
        reasons.add("pending" if state in ec.PENDING else state)
    else:
        if unknown:
            reasons.add("incomplete_detection")
        if not hits and lost:
            reasons.add("target_missing")
        if not hits and affected:
            reasons.add("target_structural_issue")
        if not det["both"] and not unknown:
            if not a:
                reasons.add("subject_absent")
            if not b:
                reasons.add("object_absent")
            if a and b:
                reasons.add("same_candidate")
        if semantic and det["both"] and not hits:
            if not eligible:
                reasons.add("target_outside_sample")
            if rev:
                reasons.add("reverse")
            if wrong:
                reasons.add("other_predicate")
            if different:
                reasons.add("different_pair")
            if not reasons:
                reasons.add("empty" if empty else "target_not_returned")

    def origins(es):
        return Counter("->".join(lookup[e[k]].get("origin","unknown")
                                 for k in ("subject_id","object_id")) for e in es)

    return dict(id=gt["id"], group=gt["group"], state=state, both=det["both"],
                endpoints=det["endpoints"], n=det["n"], p=det["p"], e=len(edges),
                hit=bool(hits) if semantic else None, reverse=bool(rev) if semantic else None,
                groups=len(groups) if groups is not None else None, target_in_scope=eligible,
                can_judge=semantic and len(nodes)>=2 and groups != [],
                subject=det["subject"],object=det["object"],sensitivity=sensitivity,
                missing_target=lost, direction=(
                    "both" if hits and rev else "forward" if hits else "reverse" if rev else "neither"),
                normal_empty=empty, incomplete=bool(unknown or missing), reasons=sorted(reasons),
                dependency_failures=Counter(bad.values()), issues=issues, missing=missing,
                edge_origin=origins(edges), hit_origin=origins(hits),
                factors=features(g, gt, det, code) if graph else {},
                hit_edges=[list(edge_key(e)) for e in hits],
                order_test_edges=[list(edge_key(e)) for e in edges] if family in {"X06","X07"} else None,
                edge_set_sha256=digest(sorted(edge_key(e) for e in edges)) if graph else None)


def summarize(rows, semantic):
    n = len(rows)
    both = sum(r["both"] for r in rows)
    hits = sum(bool(r["hit"]) for r in rows)
    eligible = sum(r["target_in_scope"] for r in rows)
    can_judge = sum(r["can_judge"] for r in rows)
    output = dict(images=n, states=Counter(r["state"] for r in rows),
                  pending=sum(r["state"] in ec.PENDING for r in rows), both=both,
                  both_rate=ec.ratio(both,n), incomplete=sum(r["incomplete"] for r in rows),
                  candidates=sum(r["n"] for r in rows), pairs=sum(r["p"] for r in rows),
                  endpoints=sum(r["endpoints"] for r in rows),
                  metric="relation" if semantic else "both_endpoints")
    for key in ("factors", "reasons", "missing", "issues", "dependency_failures",
                "edge_origin", "hit_origin"):
        output[key] = ec.total(rows,key)
    output["sensitivity_successes"] = ec.total(rows,"sensitivity")
    classes = defaultdict(Counter)
    for r in rows:
        for side in ("subject","object"):
            cell = classes[r[side]["label"]]
            cell["targets"] += 1
            cell["found"] += bool(r[side]["matches"])
    output["classes"] = classes
    if semantic:
        output.update(hits=hits, rate=ec.ratio(hits,n), rate_given_both=ec.ratio(hits,both),
                      target_in_scope=eligible, rate_given_target=ec.ratio(hits,eligible),
                      can_judge=can_judge, rate_given_judgable=ec.ratio(hits,can_judge),
                      groups_evaluated=sum(r["groups"] or 0 for r in rows),
                      normal_empty=sum(r["normal_empty"] for r in rows),
                      missing_target=sum(len(r["missing_target"]) for r in rows),
                      direction=Counter(r["direction"] for r in rows),
                      reverse=sum(r["reverse"] for r in rows), edges=sum(r["e"] for r in rows))
    return output


def contrasts(keys):
    """Orient every paired difference as variant minus control."""
    pairs = defaultdict(list)

    def add(base, other, factor):
        if base in keys and other in keys and base != other:
            pairs[base, other].append(factor)

    for code in sorted(keys):
        family = code.split("-")[0]
        if family not in FAMILIES:
            continue
        if code.startswith(family+"-Q-"):
            add(code, code.replace("-Q-", "-G-",1), "model" if family != "T02" else "judge")
        if family.startswith("V"):
            source = code.split("-")[-1]
            for rival in ("OQ", "OG"):
                add(f"{family}-shared-{rival}", f"{family}-shared-D", "rule_candidates")
            if family == "V02":
                add(f"V01-shared-{source}",code,"spatial_filter")
                for m in "QG":
                    add(code,f"A-{source}-P{m}","P_vs_rule")
            continue
        if family == "T02":
            if ":" in code:
                variant = code.split(":")[0].split("-")[1]
                for m in "QG":
                    add(f"T02-{m}-{variant}",code,"agreement_policy")
                add(code.replace("D:",":"),code,"add_D")
                add(code.replace("GQ","QG"),code,"merge_order")
            else:
                add(code.removesuffix("D"),code,"add_D")
                add(code.replace("-GQ","-QG"),code,"merge_order")
            continue
        _,m,v = code.split("-",2)
        s1, s2, s3 = f"C-J{m}", f"A-O{m}-F{m}", f"A-O{m}-P{m}"
        d, merged = f"A-D-P{m}", f"A-O{m}D-P{m}"
        if family.startswith("X"):
            ref = {"X01":"schema", "X02":"single", "X03":"pad5", "X04":"numeric",
                   "X05":"group2", "X06":"list", "X08":"names", "X09":"pair"}.get(family)
            if ref is not None:
                add(f"{family}-{m}-{ref}",code,family)
            if family == "X07":
                method = "binary8" if v.endswith(":binary8") else "direction4" if v == "reverse-options" else "list"
                add(f"X06-{m}-{method}",code,"order_or_id")
            if family == "X09":
                add(f"X09-{m}-full",code,"full_vs_sample")
            if family == "X10":
                add(s2,code,"revision")
                add(f"C-V{m}",code,"revision_vs_verification")
            if family == "X11":
                name = "desc" if v.startswith("desc") else "joint"
                add(f"X11-{m}-{name}4096",code,"length_or_repetition")
            if family == "X12":
                method,regime = v.split("-")
                add(f"X12-{m}-{method}-fixed1",code,"repeat")
                add(s1 if method == "S1" else f"X06-{m}-list",code,"repeat_vs_reference")
                if regime == "sampled":
                    add(code.replace("sampled","fixed"),code,"majority_sampling")
        if family.startswith("H"):
            if family == "H11":
                add(s1 if v.startswith("S1") else s2,code,"verification")
                if v.endswith("-recheck"):
                    add(code.replace("recheck","match"),code,"match_vs_recheck")
                    add(code+":own",code,"verification_boxes")
                    if v.startswith("S2"):
                        add(f"C-V{m}",code,"S7_vs_D")
                continue
            for base, label in ((s3,"vs_OM"),(d,"vs_D"),(merged,"vs_full_merge")):
                add(base, code, label)
            if family == "H03":
                add(f"H03-{m}-iou80",code,"suppression_or_limit")
            if family == "H04":
                add(f"H04-{m}-keepM",code,"matched_boxes")
            if family == "H05":
                add(code.replace("recrop","static"),code,"recrop")
                add(code.replace("-mean-","-D-"),code,"box_average")
            if family == "H06":
                for name in ("preferM","preferD","select"):
                    if v.startswith("select"):
                        add(f"H06-{m}-{name}",code,"conflict_choice")
            if family == "H07":
                add(f"H07-{m}-agreement",code,"reclassification")
            if family == "H08":
                add(f"H08-{m}-OM",code,"query_vocabulary")
            if family == "H09":
                add(f"H05-{m}-D-recrop",code,"unmatched_redetection")
                add(f"H09-{m}-M",code,"local_detector")
            if family == "H10" and v=="tiles":
                add(f"X02-{m}-tiles",code,"tile_endpoint_coverage")
            if family == "H12" and v=="nearest":
                add(f"H12-{m}-random",code,"equal_pair_count")
        if family == "T03" and v in ("withD","noD"):
            add(f"T03-{m}-noD",code,"adjudication_add_D")
            for method in "FP":
                prefix = f"T03-{m}-" + ("noD:" if v=="noD" else "")
                add(prefix+method+"-agree",code,"adjudication_vs_"+method)
        if family in ("BUD1","BUD2"):
            suffix = ":F" if ":" in code else ""
            for base in ("OM","D"):
                if v.split(":")[0] != "OM":
                    add(f"{family}-{m}-{base}"+suffix,code,"equal_candidates" if family=="BUD1"
                        else "equal_pair_count")
            if family=="BUD1":
                add(code.replace("D-first","OM-first"),code,"first_source")
                add(code.removesuffix(":F"),code,"P_vs_F")
    return {pair:sorted(set(labels)) for pair,labels in pairs.items()}


def compare(rows, controls, weights):
    output = []
    for (a,b),labels in controls.items():
        left,right = rows[a],rows[b]
        if not left or not right:
            continue
        if [r["id"] for r in left] != [r["id"] for r in right]:
            raise ValueError("different evaluation cohorts " + a + " vs " + b)
        ids = tuple(r["id"] for r in left)
        if ids not in weights:
            weights[ids] = ec.bootstrap_weights(left)
        endpoints = any(k.split("-")[0] in NO_RELATION for k in (a,b))
        if endpoints:
            left, right = ([dict(r,hit=r["both"],e=0) for r in data] for data in (left,right))
        stats = ec.compare(left,right,weights[ids])
        if stats["pending"]:
            stats["delta"] = None
        if endpoints:
            stats["edge_delta"] = None
        if "order_or_id" in labels:
            comparable = [(x,y) for x,y in zip(left,right) if not x["incomplete"] and not y["incomplete"]
                          and x["groups"] and not x["issues"] and not y["issues"]]
            stats["edge_agreement_images"] = len(comparable)
            stats["identical_edge_sets"] = sum(x["edge_set_sha256"] == y["edge_set_sha256"]
                                               for x,y in comparable)
            stats["edge_agreement_rate"] = ec.ratio(stats["identical_edge_sets"],len(comparable))
            added = lost = 0
            for x,y in comparable:
                prior, after = (set(map(tuple,t["order_test_edges"])) for t in (x,y))
                added += len(after-prior)
                lost += len(prior-after)
            stats.update(edges_added=added,edges_lost=lost)
        output.append(dict(base=a,other=b,labels=labels,images=len(left),
                           metric="both_endpoints" if endpoints else "relation",**stats))
    return output


def summarize_view(rows, core_rows, controls, weights):
    summary = {}
    for code, data in rows.items():
        semantic = code.split("-")[0] not in NO_RELATION
        groups = {k:summarize(v,semantic) for k,v in ec.grouped(data).items()}
        summary[code] = dict(**summarize(data,semantic), groups=groups)
    return dict(conditions=summary,rows=rows,
                comparisons=compare({**core_rows,**rows},controls,weights))


def evaluate(folder, t02_ids=None, measurements=None):
    s = Snapshot(folder)
    gts, gt_hash = ec.targets(s)
    targets = {r["id"]:r for r in gts}
    dev8 = combo._subset(None)
    wanted = dev8 if t02_ids is None else set(t02_ids)
    t02 = [ident for ident in targets if ident in wanted]
    plans, coverage = inventory(s, list(targets), t02)
    costs, weights = {}, {}
    both = {first:{} for first in (True,False)}
    core = {first:defaultdict(list) for first in (True,False)}
    shared = Counter()
    for code, tasks in plans.items():
        dependencies = set()
        for suffix in secondary(code):
            name = code + (":"+suffix if suffix else "")
            for data in both.values():
                data[name] = []
        logical = Counter()
        for tid in tasks:
            gt = targets[tid.split("/")[2]]
            closure = s.closure([tid])
            dependencies.update(closure)
            graph = s.result(tid,False)
            if graph is not None:
                check_counts(s,tid,graph)
                for group in [graph, graph["full"]] if code.startswith("BUD1-") else [graph]:
                    for r in group.get("requests",[]):
                        logical[r["task_id"]] += 1
            for suffix in secondary(code):
                name = code + (":"+suffix if suffix else "")
                for first in (True,False):
                    both[first][name].append(score(s,gt,tid,suffix,closure,first))
            s.results.pop(tid,None)
        shared.update(dependencies)
        costs[code] = dict(**s.cost(dependencies), explicit_relation_slots=sum(logical.values()),
                           distinct_relation_tasks=len(logical))

    # Read the core controls through the same scoring routine as evaluate_core.py.
    controls = contrasts(set(both[True]) | set(s.core))
    needed = {code for pair in controls for code in pair if code in s.core}
    for gt in gts:
        for first in (True,False):
            pools,det = ec.pools(s,gt,first)
            for code in sorted(needed):
                c = s.core[code]
                pool = c["nodes"]
                r = ec.score(s,gt,c,first,pools[pool],det[pool])
                core[first][code].append({k:r[k] for k in ("id","group","state","both","hit","e")})
    first,selected = (summarize_view(both[f],core[f],controls,weights) for f in (True,False))
    retry_changes = {}
    for code,data in both[True].items():
        paired = list(zip(data, both[False][code], strict=True))
        retry_changes[code] = dict(added=[a["id"] for a,b in paired if b["hit"] and not a["hit"]],
                                   lost=[a["id"] for a,b in paired if a["hit"] and not b["hit"]],
                                   endpoints_gained=[a["id"] for a,b in paired if b["both"] and not a["both"]])
    pending = coverage["graphs"]["pending"] + coverage["consensus"]["pending"]
    bud3 = {m:combo.budget3(measurements or [],dev8,m) for m in "QG"}
    return dict(schema_version=1,run_id=s.run_id,phase=s.config["phase"],config_sha256=s.fp,
                event_seq=s.seq,last_event_utc=s.utc,annotation_sha256=gt_hash,
                aliases_sha256=sha(ec.ALIASES),planned_images=len(gts),t02_ids=t02,
                code_sha256={name:sha(HERE/name) for name in (
                    "evaluate_extras.py","evaluate_core.py","solo_extras.py","combinations.py",
                    "detector_extras.py","graphs.py","catalog.py","detector.py")},
                bootstrap=dict(seed=ec.SEED,repetitions=ec.REPS,unit="image within group"),
                coverage=coverage, pending_tasks=pending,
                complete=not pending and not coverage["unexpected"], first=first, selected=selected,
                retry_changes=retry_changes, bud3=bud3,
                cost=dict(conditions=costs,combined=s.cost(set(shared)),
                          shared_dependency_tasks=sum(n>1 for n in shared.values()),
                          caveat="Closures overlap and include source and comparison calls. "
                                 "A task can fill multiple logical slots. Startup and save excluded. "
                                 "These task times are not standalone BUD3 measurements."),
                caveat="Single selected positives, no precision labels. All scoped images stay in the "
                       "denominator including pending and failed tasks. Recovered independent calls "
                       "are censored on first attempts. Inseparable derivatives of recovered core "
                       "graph inputs are unavailable, including frozen edges and adjudications. "
                       "For merged responses lacking per-edge provenance, strict issue rejection "
                       "drops the affected graph. Pending comparisons are provisional. X02 and V00 only "
                       "score endpoint coverage. Completion refers to graph and consensus tasks, "
                       "not BUD3 timing, human adjudication or successful inference.")


def brief(report):
    return dict(run_id=report["run_id"],event_seq=report["event_seq"],complete=report["complete"],
                scheduled_graphs=report["coverage"]["graphs"]["expected"],
                consensus_tasks=report["coverage"]["consensus"]["expected"],
                pending=report["pending_tasks"],unexpected=report["coverage"]["unexpected"],
                families=report["coverage"]["graphs"]["families"],
                bud3={m:row["status"] for m,row in report["bud3"].items()},caveat=report["caveat"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--timings",type=Path)
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    runs = (HERE/"runs").resolve()
    folder = (runs/args.run_id).resolve()
    if folder.parent != runs or folder.name != args.run_id:
        parser.error("expected an existing local run ID")
    if args.out and args.out.resolve().is_relative_to(runs):
        parser.error("output must be outside runs/")
    report = evaluate(folder,measurements=read(args.timings) if args.timings else None)
    if args.out:
        with args.out.open("xb") as f:
            f.write(packed(report)+b"\n")
    print(json.dumps(brief(report),indent=2))


if __name__ == "__main__":
    main()
