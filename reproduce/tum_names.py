"""Check fixed detector vocabulary and multi-label overlap within each TUM frame."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from statistics import median

import tum_pairs as p
from tum_pairs import td, check, ev, boxes, replay, tsv, unique, write_or_verify

WORDS = frozenset(word.strip().casefold() for request in replay.r.VOCAB
                  for word in request.split(".") if word.strip())
THRESHOLDS = (0.5, 0.9)


def word(node):
    return node["label"].strip().casefold()


def candidates(node, detections, threshold):
    matches = [d for d in detections if boxes.iou(node["bbox"], d["bbox"]) >= threshold]
    labels = sorted(set(map(word, matches)))
    return dict(options=len(matches), names=len(labels), any_same=int(word(node) in labels),
                listed=json.dumps(labels, ensure_ascii=False, separators=(",", ":")))


def observations(src, old, model, task, raw, detector):
    check(task["task"] == raw["task"] == f"R1-{model}/"+src["id"] and
          src["sha256"] == raw["request"]["image_sha256"] == detector["sha256"], "wrong source")
    if task["outcome"] != "ok":
        return
    text = json.loads(raw["raw"])["choices"][0]["message"]["content"]
    nodes = replay.r.decode(model, json.loads(text))["nodes"]
    check(len(nodes) == task["nodes"], "different graph")
    det = detector["nodes"]
    assoc = unique(p.pairs(det, nodes), "right")
    for node in nodes:
        key = word(node)
        match = assoc.get((node["id"],))
        for thresh in THRESHOLDS:
            summary = candidates(node, det, thresh)
            check(thresh != .5 or not match or (summary["names"] and summary["any_same"] >= match["same"]),
                  "assigned name absent from the overlapping candidates")
            yield dict(clip=src["clip_id"], frame=src["frame_id"], pilot=int(old), condition="R1-"+model,
                       attempt=task["attempt"], node=node["id"], label=node["label"], in_vocab=int(key in WORDS),
                       assigned=match["left"] if match else "-", assigned_label=match["left_label"] if match else "-",
                       iou=match["iou"] if match else "-", assigned_same=match["same"] if match else 0,
                       threshold=thresh, **summary)


def summary(rows, expected):
    groups = defaultdict(list)
    for r in rows:
        for key in ["all",r["clip"]]:
            groups[key, "all",r["threshold"]].append(r)
            if not r["pilot"]:
                groups[key, "new",r["threshold"]].append(r)
    for clip in ["all"]+list(expected):
        for scope in ("all","new"):
            for cut in THRESHOLDS:
                group = groups[clip, scope, cut]
                ious = [r["iou"] for r in group if r["iou"] != "-"]
                yield dict(clip=clip, sample=scope, threshold=cut, frames_with_nodes=len({r["frame"] for r in group}),
                           nodes=len(group), in_vocab=sum(r["in_vocab"] for r in group),
                           out_of_vocab=sum(1-r["in_vocab"] for r in group),
                           assigned_at_50=len(ious), assigned_name_at_50=sum(r["assigned_same"] for r in group),
                           median_assigned_iou=round(median(ious),6) if ious else "-",
                           positions=sum(r["names"] >= 1 for r in group), multiple=sum(r["names"] >= 2 for r in group),
                           any_name=sum(r["any_same"] for r in group),
                           in_vocab_position=sum(bool(r["names"] and r["in_vocab"]) for r in group))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", choices=("Q","G"))
    ap.add_argument("--through", type=int, choices=range(1,7), required=True)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    check(len(WORDS) == 50, "different detector vocabulary")
    items, _, _ = td.inputs()
    prior = td.prior()
    with gzip.open(td.DETECTOR/"predictions.jsonl.gz", "rb") as f:
        det = unique((r for r in map(json.loads,f) if r["condition"] == "R2-D"), "id")
    scope = td.indices(args.through)
    method = "R1-"+args.model
    rows = []
    for clip in scope:
        jobs, raw = ev.block(td.where(args.model,clip), True)
        td.check_complete(args.model, [clip], jobs, items)
        j = unique(jobs,"task")
        r = unique(raw,"task")
        for s in items:
            if s["clip_id"] != clip:
                continue
            k = (method+"/"+s["id"],)
            rows.extend(observations(s,(s["sha256"],method) in prior,args.model,j[k],r[k],det[s["id"],]))
    first = [r for r in rows if r["threshold"] == .5]
    counts = Counter((r["clip"], r["label"], r["in_vocab"], r["assigned_label"]) for r in first)
    labels = [dict(clip=c, label=k, in_vocab=inc, assigned_label=other, n=v)
              for (c,k,inc,other),v in sorted(counts.items())]
    result = {"names.tsv":tsv(list(summary(rows, scope)))}
    if rows:
        result.update({"candidates.tsv.gz":tsv(rows), "labels.tsv":tsv(labels)})
    write_or_verify(td.BASE/args.model/f"through-{args.through}",result,args.write)


if __name__ == "__main__":
    main()
