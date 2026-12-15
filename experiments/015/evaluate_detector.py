"""Evaluate saved D00–D08 and V03 outputs without loading the model or changing the run."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import re

import numpy as np

from detector import CLASSES, iou
from evaluate_core import (ALIASES, HERE, REPS, SEED, Snapshot, bootstrap_weights, detect,
                           detector_summary, grouped, match, prefix, sha, targets, total)
from sg_log import digest, packed


GROUPS = [f"D0{i}" for i in range(9)] + ["V03"]
VARIANTS = [
    "D00", "D01-forward", "D01-reverse", "D02-text015", "D02-text035",
    "D02-no-article", "D02-bike", "D02-mug", "D03-020", "D03-040", "D03-050",
    "D04-030", "D04-070", "D04-off", "D05-flag", "D05-suppress",
    "D06-02", "D06-04", "D06-06", "D06-all", "D06-balanced",
    "D07-tiles", "D07-full-tiles",
]
SIDES = ("subject", "object")


def query_ids(variant, ident):
    """Queries consumed by a variant, not the number paid again in this run."""
    full = [f"D00/{ident}/{j}" for j in range(10)]
    if variant.startswith("D01") or variant.startswith("D02-text"):
        return [f"D01/{ident}/" + ("reverse" if variant == "D01-reverse" else "forward")]
    if variant == "D02-no-article":
        return [f"D02/{ident}/bare-{j}" for j in range(10)]
    if variant in ("D02-bike", "D02-mug"):
        i = CLASSES.index("bicycle" if variant == "D02-bike" else "cup")
        full[i] = "D02/"+ident+"/"+variant.split("-")[1]
    if variant.startswith("D07"):
        tiles = [f"D07/{ident}/{i}-{j}" for i in range(4) for j in range(10)]
        return (full if variant == "D07-full-tiles" else []) + tiles
    return full


def query_times(s, results, tids):
    selected = sorted({s.tasks[t].get("reused_from", t) for t in tids})
    available = [results[t] for t in selected if results.get(t)]
    return dict(logical=len(tids), unique=len(selected), completed=len(available),
                peak_allocated_bytes=max((r["peak_allocated_bytes"] for r in available), default=None),
                **{k: sum(r[k] for r in available)
                   for k in ("forward_s", "preprocess_s", "postprocess_s", "save_s", "elapsed_seconds")})


def all_nodes(nodes):
    return [dict(n, uid=n["id"]) for n in nodes]


def ambiguous_kind(raw):
    tokens = raw.split()
    if not tokens:
        return "empty"
    if all(token == "a" for token in tokens):
        return "article_only"
    if sum(bool(re.search(r"\b"+label+r"\b", raw)) for label in CLASSES) > 1:
        return "multiple_classes"
    return "other"


def score_selection(gt, data, fallback):
    if data is None:
        data = dict(status=fallback, trace=[], nodes=[], invalid=[])
    trace = data["trace"]
    nodes = all_nodes(data["nodes"]) if data["status"] == "ok" else []
    r = detect(gt, nodes)
    before = [dict(x, uid=str(x["rank"])) for x in trace
              if x.get("rank") and x["bbox"] is not None]
    pre = detect(gt, before)
    ambiguous = [x["label"] for x in trace if x["state"] == "ambiguous_or_unknown"]
    r.update(status=data["status"], invalid=data["invalid"], normal_empty=not nodes and data["status"] == "ok",
             states=Counter(x["state"] for x in trace), ambiguity=Counter(ambiguous),
             ambiguity_kind=Counter(ambiguous_kind(x) for x in ambiguous),
             conflicts=sum(bool(x.get("conflicts")) for x in trace),
             actual_classes=Counter(n["label"] for n in nodes),
             before_cap=data.get("before_cap"), before_cap_valid_both=pre["both"], both_before_merge=None,
             accepted_tile_nodes=sum(x["state"] == "accepted" and str(x["source"][0]).startswith("tile")
                                     for x in trace) if data["status"] == "ok" else 0,
             before_cap_valid_endpoints=pre["endpoints"],
             suppressed=sum(x["state"] in ("nms", "tile_duplicate", "cross_nms") for x in trace),
             overlap_pairs_08=sum(a["label"] == b["label"] and iou(a["bbox"], b["bbox"]) >= .8
                                  for i, a in enumerate(nodes) for b in nodes[i+1:]),
             sensitivity={str(t): {k: d[k] for k in ("endpoints", "both")}
                          for t in (.3, .7) for d in [detect(gt, nodes, t)]})
    for side in SIDES:
        ref, item = gt[side], r[side]
        item.update(area_fraction=(ref["bbox"][2]-ref["bbox"][0])*(ref["bbox"][3]-ref["bbox"][1]),
                    location_other_labels=sorted({n["label"] for n in nodes if n["label"] != ref["label"]
                                                and iou(n["bbox"], ref["bbox"]) >= .5}),
                    matching_rows=[dict(state=x["state"], source=x["source"], rank=x.get("rank"),
                                        score=x["score"], label=x["label"])
                                   for x in trace if x["bbox"] and x["label"] == ref["label"]
                                   and iou(x["bbox"], ref["bbox"]) >= .5],
                    ambiguous_at_location=[x["label"] for x in trace if x["bbox"]
                                           and x["state"] == "ambiguous_or_unknown"
                                           and iou(x["bbox"], ref["bbox"]) >= .5])
        if item["matches"]:
            item["result"] = "found"
        elif data["status"] != "ok":
            item["result"] = data["status"]
        else:
            discarded = {x["state"] for x in item["matching_rows"]}
            item["result"] = next((reason for reason in ("over_cap", "tile_duplicate", "cross_nms",
                                   "nms", "below_threshold") if reason in discarded),
                                  "same_label_low_iou" if item["best_id"] else "no_same_label")
    return r


def inspect_raw(s, job, pred, ref):
    """Locate missed targets before the 0.20 export cut for their D00 class query."""
    row = s.tasks[job]
    raw, = [s.artifacts[k] for k in row["output_artifact_ids"]
            if s.artifacts[k]["path"].endswith("/raw.npz")]
    path = (s.folder / raw["path"]).resolve()
    if not path.is_relative_to(s.folder) or sha(path) != raw["sha256"] or raw["sha256"] != pred["raw_sha256"]:
        raise ValueError("raw checksum mismatch " + job)
    with np.load(path, allow_pickle=False) as data:
        if str(data["query"]) != pred["query"] or str(data["image_sha256"]) != pred["image_sha256"]:
            raise ValueError("raw query mismatch " + job)
        boxes = data["pred_boxes"].astype(np.float64)
        xyxy = np.column_stack((boxes[:, :2]-boxes[:, 2:]/2, boxes[:, :2]+boxes[:, 2:]/2))
        scores = np.exp(-np.logaddexp(0., -data["logits"].astype(np.float64).max(axis=1)))
    matches = [(iou(box, ref["bbox"]), float(score), i) for i, (box, score)
               in enumerate(zip(xyxy.tolist(), scores, strict=True))]
    eligible = [(score, ov, i) for ov, score, i in matches if ov >= .5]
    best = max(eligible, default=None)
    return dict(job=job, max_iou=max(matches)[0], rows_at_iou_05=len(eligible),
                best_score=best[0] if best else None, best_row=best[2] if best else None,
                best_iou_at_best_score=best[1] if best else None)


def changes(base, rows, weights):
    result = {key: [] for key in ("gained_both", "lost_both", "gained_endpoints", "lost_endpoints")}
    for a, b in zip(base, rows, strict=True):
        if a["id"] != b["id"]:
            raise ValueError("unpaired detector outputs")
        if a["both"] != b["both"]:
            result["gained_both" if b["both"] else "lost_both"].append(a["id"])
        for side in SIDES:
            hit = bool(b[side]["matches"])
            if hit != bool(a[side]["matches"]):
                result["gained_endpoints" if hit else "lost_endpoints"].append([a["id"], side, b[side]["label"]])
    for k, divisor in (("both", 1), ("endpoints", 2)):
        diff = np.array([int(b[k])-int(a[k]) for a, b in zip(base, rows)], dtype=np.int32)
        n = divisor*len(base)
        result[k+"_delta"] = int(diff.sum())/n
        result[k+"_ci95"] = np.percentile((weights @ diff)/n, [2.5, 97.5]).tolist()
    return result


def aggregate(rows, base, weights):
    counts = detector_summary(rows)
    counts.pop("both_lost_to_suppression")
    return dict(**counts, changes=changes(base, rows, weights),
                groups={k: dict(images=len(v), endpoints=sum(x["endpoints"] for x in v),
                                both=sum(x["both"] for x in v)) for k, v in grouped(rows).items()},
                normal_empty=sum(x["normal_empty"] for x in rows),
                accepted_tile_nodes=sum(x["accepted_tile_nodes"] for x in rows),
                trace=total(rows, "states"), ambiguity=total(rows, "ambiguity"),
                ambiguity_kind=total(rows, "ambiguity_kind"), conflicts=sum(r["conflicts"] for r in rows),
                output_classes=total(rows, "actual_classes"),
                misses=Counter(r[k]["result"] for r in rows for k in SIDES if not r[k]["matches"]),
                missed_with_other_label=sum(bool(r[k]["location_other_labels"]) for r in rows
                                            for k in SIDES if not r[k]["matches"]),
                before_cap_valid_both=sum(x["before_cap_valid_both"] for x in rows),
                before_cap_valid_endpoints=sum(x["before_cap_valid_endpoints"] for x in rows),
                sensitivity={k: total([x["sensitivity"] for x in rows], k) for k in ("0.3", "0.7")})


def check_crops(gt, result, fallback):
    row = dict(id=gt["id"], status=result["status"] if result else fallback,
               collisions=[], crops=[])
    if result:
        for r in result["leaders"]:
            if r["conflicts"]:
                row["collisions"].append(r)
        for item in result["details"]:
            node = item["original"]
            local = item["comparisons"]
            best = max((w["iou"] for w in local), default=0.)
            row["crops"].append(dict(label=node["label"], id=node["id"], best_iou=best,
                                      repeated=best >= .5, candidates=len(local),
                                      matches_target=any(node["label"] == gt[k]["label"]
                                                         and iou(node["bbox"], gt[k]["bbox"]) >= .5
                                                         for k in SIDES)))
    return row


def phrases(gt, base, result, fallback):
    pairs = result["pairs"] if result else []
    edges = result["edges"] if result else []
    decisions = [x for pair in pairs for x in pair["decisions"]]
    hits, rev, _, _ = match(gt, base, edges)
    selected = []
    for pair in pairs:
        for d in pair["decisions"]:
            if match(gt, base, [d])[0]:
                selected.append(d)
    if len(edges) != sum(d["reason"] == "accepted" for d in decisions):
        raise ValueError("inconsistent V03 decisions")
    return dict(id=gt["id"], status="ok" if result else fallback,
                both=base["both"], pairs=len(pairs), target_in_subset=bool(selected), target=selected,
                reason=Counter(d["reason"] for d in decisions),
                scores=Counter(v["status"] for pair in pairs for direction in pair["scores"]
                               for v in direction.values()),
                edges=len(edges), predicates=Counter(e["predicate"] for e in edges),
                hit=bool(hits), reverse=bool(rev))


def evaluate(folder):
    s = Snapshot(folder)
    gts, gt_hash = targets(s)
    ids = [gt["id"] for gt in gts]
    # This report stays identical when unrelated graph generation continues.
    jobs = {t: row for t, row in s.tasks.items() if row["condition_id"] in GROUPS
            and row["stage"] in ("dino_query", "dino_postprocess")}
    if any(s.status(f"{g}/{i}", False) in ("unplanned", "planned", "running") for g in GROUPS for i in ids):
        raise ValueError("detector diagnostics still pending")
    for art in prefix(s.folder / "artifacts.jsonl"):
        if art["task_id"] in jobs:
            s.artifacts[art["artifact_id"]] = art
    # No later recovery can leak into this first-attempt report.
    queries = {t: s.result(t, True) for t in jobs if jobs[t]["stage"] == "dino_query"}
    data = {k: [] for k in VARIANTS}
    weights = bootstrap_weights(gts)
    checks, phrase_rows, tiles = [], [], []
    for gt in gts:
        ident = gt["id"]
        selections = {}
        for group in GROUPS:
            tid = group+"/"+ident
            state, item = s.status(tid, True), s.result(tid, True)
            if group == "D08":
                checks.append(check_crops(gt, item, state))
            elif group == "V03":
                phrase_rows.append(phrases(gt, data["D00"][-1], item, state))
            else:
                variants = [k for k in VARIANTS if k.startswith(group)]
                if group == "D07" and item:
                    tiles.append(dict(id=ident, source_states=[r["selection"]["status"] for r in item["D07-sources"]],
                                      source_invalid=sum(len(r["selection"]["invalid"]) for r in item["D07-sources"])))
                for k in variants:
                    selection = item if group == "D00" or item is None else item[k]
                    selections[k] = score_selection(gt, selection, state)
                    data[k].append(selections[k])
        for side in SIDES:
            endpoint = selections["D00"][side]
            if not endpoint["matches"]:
                job = f"D00/{ident}/{CLASSES.index(endpoint['label'])}"
                if queries.get(job):
                    endpoint["raw"] = inspect_raw(s, job, queries[job], gt[side])
                    raw = endpoint["raw"]
                    if raw["best_score"] is not None and raw["best_score"] < .20:
                        endpoint["result"] = "below_export_cut"
                    if not raw["rows_at_iou_05"]:
                        endpoint["result"] = "no_raw_localization"
    metrics = {}
    for k, rows in data.items():
        tids = [t for i in ids for t in query_ids(k, i) if t in jobs]
        metrics[k] = aggregate(rows, data["D00"], weights)
        metrics[k]["queries"] = query_times(s, queries, tids)
    crops = [x for r in checks for x in r["crops"]]
    leaders = [x for r in checks for x in r["collisions"]]
    d08 = dict(rows=checks, leaders_with_conflicts=len(leaders), conflicts=sum(len(x["conflicts"]) for x in leaders),
               crops=len(crops), repeated=sum(x["repeated"] for x in crops),
               matching_targets=sum(x["matches_target"] for x in crops),
               repeated_targets=sum(x["repeated"] and x["matches_target"] for x in crops))
    v03 = dict(rows=phrase_rows, **{k: sum(r[k] for r in phrase_rows)
               for k in ("pairs", "both", "target_in_subset", "edges", "hit", "reverse")},
               reason=total(phrase_rows, "reason"), scores=total(phrase_rows, "scores"),
               predicates=total(phrase_rows, "predicates"))
    times = {}
    for group in GROUPS:
        tids = [t for t, row in jobs.items() if row["condition_id"] == group]
        times[group] = dict(requests=query_times(s, queries, [t for t in tids if t in queries]),
                            journal=s.cost(tids))
    # A stage-wide wall measurement is separate from the sum of task functions.
    start, end = min(r["utc"] for r in jobs.values()), max(r["utc"] for r in jobs.values())
    checks_log = [r for r in prefix(s.folder / "checks.jsonl") if r["stage"] == "DX"]
    starts = [r["utc"] for r in checks_log if r["event"] == "start" and r["utc"] <= start]
    ends = [r["utc"] for r in checks_log if r["event"] == "end" and r["utc"] >= end]
    span = None
    if starts and ends:
        a, b = max(starts), min(ends)
        if not any(a < r["utc"] < b for r in checks_log):
            span = dict(start_utc=a, end_utc=b,
                        seconds=(datetime.fromisoformat(b)-datetime.fromisoformat(a)).total_seconds())
    return dict(schema_version=1, run_id=s.run_id, phase=s.config["phase"],
                config_sha256=s.fp, tasks_sha256=digest(jobs), last_event=max(r["event_seq"] for r in jobs.values()),
                annotations_sha256=gt_hash, aliases_sha256=sha(ALIASES),
                code_sha256={f: sha(HERE/f) for f in ("evaluate_detector.py", "evaluate_core.py", "detector.py")},
                images=ids, variants=metrics, rows=data, d07=tiles, d08=d08, v03=v03, timing=times,
                cost=s.cost(jobs), stage_wall=span, first_attempt=True,
                bootstrap=dict(seed=SEED, repetitions=REPS, unit="image within group"),
                caveat="One positive per image. No claims on absent objects or precision. "
                       "Query durations overlap across variants. Measured request costs exclude journal I/O.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--out", type=Path, help="create a new JSON report outside runs/")
    mode.add_argument("--check", type=Path, help="reproduce and compare an existing report byte for byte")
    args = parser.parse_args()
    runs = (HERE/"runs").resolve()
    folder = (runs/args.run_id).resolve()
    if folder.parent != runs or folder.name != args.run_id:
        parser.error("expected a local run ID")
    if args.out and args.out.resolve().is_relative_to(runs):
        parser.error("report must be outside runs/")
    result = evaluate(folder)
    blob = packed(result)+b"\n"
    if args.out:
        args.out.parent.mkdir(exist_ok=True, parents=True)
        with args.out.open("xb") as stream:
            stream.write(blob)
    if args.check:
        if args.check.read_bytes() != blob:
            raise ValueError("report differs from the saved measurements")
        print("Verified", args.check)
    print(args.run_id, "detector event", result["last_event"], "sha256", digest(blob))
    print("variant     targets both  pre-cap  boxes pairs rejected-by-cap fwd-seconds")
    for k in VARIANTS:
        v = result["variants"][k]
        print(k, v["endpoints"], v["both"], v["before_cap_valid_both"], v["candidates"],
              v["pairs"], v["trace"]["over_cap"], round(v["queries"]["forward_s"], 3))


if __name__ == "__main__":
    main()
