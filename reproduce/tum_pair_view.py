"""Render the three methods and all three geometric matches from saved TUM data."""
import argparse
import gzip
import json
from pathlib import Path

import tum_pairs as p
from tum_pairs import audit, td, gl, ev, unique, check, boxes, write_or_verify

TEMPLATE = Path(__file__).with_name("tum-pairs.html.in")


def output(groups, model, records, folder):
    """Decode only accepted results. Failures remain visible without salvaging incomplete output."""
    selected = {}
    for r in records:
        aid = r["attempt"]
        if aid not in groups:
            continue
        x = groups[aid]
        text = json.loads(r["raw"])["choices"][0]["message"]["content"]
        check(aid not in selected and x["task"] == r["task"] and x["raw_file"] ==
              (folder/"responses.jsonl.gz").relative_to(audit.ROOT).as_posix() and
              audit.digest(text.encode()) == x["body"] and x["model"] == model, "wrong VLM body")
        data = p.replay.r.decode(model, json.loads(text)) if x["outcome"] == "ok" else dict(nodes=[], edges=[])
        selected[aid] = data
    check(set(selected) == set(groups), "missing VLM output")
    return selected


def panel(items, detectors, tables, calls, pilot, pixels=False):
    samples = []
    old = None
    if pilot:
        old = ev.SOURCE/"reference"
        _, ref = ev.block(old, False)
    for clip in dict.fromkeys(r["clip"] for r in tables):
        rows = [r for r in tables if r["clip"] == clip]
        replies = {}
        for m in p.MODELS:
            folder = old or td.where(m, clip)
            src = ref if pilot else ev.block(folder, False)[1]
            method = {r[m+"_attempt"]:calls[r[m+"_attempt"],] for r in rows}
            replies.update(output(method, m, src, folder))
        saved = {} if pixels else boxes.saved_images(td.where("Q", clip)/"compare.html")
        for r in rows:
            item = items[r["frame"],]
            photo = boxes.preview(item) if pixels else saved[item["id"]]
            d = detectors[item["id"],]
            check(d["sha256"] == item["sha256"] == r["image"] and d["task_id"] == r["dino_task"]
                  and len(d["nodes"]) == int(r["D_nodes"]), "different detector frame")
            slots = {"D": d["nodes"]}
            page = dict(frame=r["frame"], clip=clip, ms=int(r["ms"]), pilot=int(r["pilot"]),
                        img=photo[1], rgb=photo[0], relations={}, meta={}, links={})
            for m in p.MODELS:
                aid = r[m+"_attempt"]
                x = calls[aid,]
                slots[m] = replies[aid]["nodes"]
                page["relations"][m] = replies[aid]["edges"]
                check(len(slots[m]) == int(r[m+"_nodes"]) and len(page["relations"][m]) == int(r[m+"_edges"])
                      and r[m+"_status"] == x["status"] and x["source"] == r["image"], "different VLM count")
                page["meta"][m] = {k:x[k] for k in ("attempt","status","generated",
                                                     "prompt","boundary","spare","kept_distinct","top_edge",
                                                     "node_run","periodic_chars","signal")}
            for method in p.PAIRS:
                pairs = p.pairs(slots[method[0]], slots[method[1]])
                check(len(pairs) == int(r[method+"_matches"]) and
                      sum(int(q["same"]) for q in pairs) == int(r[method+"_names"]), "different matches")
                page["links"][method] = [[q["left"], q["right"], q["iou"], q["same"]] for q in pairs]
            page["models"] = {k:[boxes.boxes(d) for d in v] for k,v in slots.items()}
            samples.append(page)
    return samples


def render(samples):
    template = TEMPLATE.read_text(encoding="utf8")
    check(template.count("__PAIR_DATA__") == 1, "template slot")
    data = json.dumps(samples, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    return template.replace("__PAIR_DATA__", data).encode("utf8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--through", type=int, choices=range(1,7))
    which.add_argument("--pilot", action="store_true")
    ap.add_argument("--pixels", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    folder = p.destination(args.through)
    tables = gl.read_table(folder/"frames.tsv")
    items = unique(td.inputs()[0],"frame_id")
    with gzip.open(td.DETECTOR/"predictions.jsonl.gz","rb") as f:
        detections = unique((d for d in map(json.loads, f) if d["condition"] == "R2-D"), "id")
    calls = unique(td.rows(folder/"calls.tsv.gz"), "attempt")
    groups = ["pilot"] if args.pilot else td.indices(args.through)
    for clip in groups:
        group = tables if args.pilot else [r for r in tables if r["clip"] == clip]
        check(len(group) == (6 if args.pilot else td.CLIPS[clip]), "incomplete group")
        rows = panel(items, detections, group, calls, args.pilot, args.pixels)
        write_or_verify(p.BASE/"views",{clip+".html":render(rows)},args.write)
        print(clip,len(rows),"images verified")


if __name__ == "__main__":
    main()
