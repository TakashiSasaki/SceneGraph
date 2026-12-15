"""Post-hoc analysis. Only open public annotations once all score-only candidates have been ranked."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import io
import json
from pathlib import Path
import numpy as np

import extract as x
from extract import HERE, EXP, r, check, digest, packed, sha, read
import sys
sys.path[:0] = [str(EXP/"last_seen"), str(EXP)]
import evaluate as e
import scoring as s
check(Path(e.__file__) == EXP/"last_seen/evaluate.py" and Path(e.assess.__file__) == EXP/"assess.py",
      "wrong scorer")

BASELINE = "9ce0b89e27b49a5474a7aa5cd573ded87aa93fa07b7c7c8ceb33eb82750f3f8e"


def parse(data):
    return list(csv.DictReader(io.StringIO(data.decode()), delimiter="\t"))


def prior(retrieval, evidence):
    target = EXP/"last_seen/tables"
    p = read(target/"receipt.json")
    check(sha(target/"receipt.json") == BASELINE and p["retrieval"] == digest(retrieval)
          and all(sha(target/k) == v for k,v in p["files"].items())
          and all(sha(a) == p["code"][a.name] for a in map(Path,(e.__file__,s.__file__,e.assess.__file__))),
          "prior scoring changed")
    expected = [z for z in parse(gzip.decompress((target/"queries.tsv.gz").read_bytes())) if z["label"]=="pen"]
    check(len(expected)==600 and expected==parse(s.encode(evidence)), "original ranks or scores drift")


def overlap(boxes, target):
    x0, y0, x1, y1 = target
    left, top, right, bottom = boxes.T
    inside = np.maximum(0, np.minimum(right, x1)-np.maximum(left, x0))*np.maximum(
                        0, np.minimum(bottom, y1)-np.maximum(top, y0))
    return inside/((x1-x0)*(y1-y0)+(right-left)*(bottom-top)-inside)


def near(ref, clock, selected, last):
    return [f for f in selected if ref.get(f) and 0 <= clock[last]-clock[f] <= 1_000_000]


def target_map(anns):
    return {f: [a for a in objs.values() if a["label"]=="pen"] for f, objs in anns.items()}


def raw_windows(positives, refs, times, blocks):
    """No confidence threshold for the localization ceiling. Retain a witness for each stage."""
    windows = {}
    anchors = []
    for q in positives:
        clip, last, limit = q["clip"], q["last"], q["limit"]
        clock = times[clip]
        for group in x.d.QUERIES:
            rows = []
            for f in near(refs[clip], clock, s.grid(len(clock)), last):
                b = blocks[clip,f,group]
                targets = refs[clip][f]
                matrix = np.stack([overlap(b["boxes"], gt["bbox"]) for gt in targets])
                top = matrix.max(axis=0)
                closest = int(top.argmax())
                # Keep all rows reaching .30 and always one best row if none get there.
                ids = np.flatnonzero(top >= .30).tolist() or [closest]
                for i in ids:
                    gt = targets[int(matrix[:,i].argmax())]
                    a = gt["bbox"]
                    name = b["names"].get(i,"")
                    record = dict(clip=clip, limit=limit, group=group, last=last, last_us=clock[last],
                        frame=f, t_us=clock[f], gap_us=clock[last]-clock[f], image=b["image"],
                        track=gt["track"], gold=json.dumps(a,separators=(",",":")),
                        short_px=min((a[2]-a[0])*b["width"],(a[3]-a[1])*b["height"]),
                        raw=i, iou=float(top[i]), bbox=json.dumps(b["boxes"][i].tolist(),separators=(",",":")),
                        maximum=float(b["maximum"][i]), pen=float(b["pen"][i]),
                        native_name=name or "(empty)", has_saved_row=i in b["names"],
                        request=b["task"], attempt=b["attempt"])
                    check(abs(record["iou"]-s.iou(a,b["boxes"][i].tolist()))<1e-12, "IoU mismatch")
                    rows.append(record)
            check(len(set(z["frame"] for z in rows))==q["within_second_frames"], "different opportunity")
            windows[clip,limit,group] = rows
            anchors.extend(rows)
    return windows, anchors


def best(records, field):
    return max(records, key=lambda v:(v[field], v["iou"], v["frame"], -v["raw"]), default={})


def classify(b, refs, last, times):
    f = b["frame"]
    if last is None:
        return "unlabelled_clip"
    if times[f] > times[last]:
        return "later_unlabelled"
    if not refs.get(f):
        return "other_unlabelled"
    if max(s.iou(b["bbox"], gt["bbox"]) for gt in refs[f]) < .5:
        return "low_iou"
    return "too_early" if times[last]-times[f]>1_000_000 else "matched"


def account(q, refs, times, anchors, latest, score):
    clip, method, end = q["clip"], q["condition"], q["limit"]
    group = method.split("-")[0]
    token = "-token-" in method
    threshold = int(method.split("-")[-1])/100
    prefix = q["orders"]["latest"]
    categories = Counter()
    for n in prefix:
        f = n["frame"]
        check(f<=q["end_frame"] and n["t_us"]<=q["at_us"], "future evidence")
        targets = refs.get(f, [])
        kind = ("unlabelled" if not targets else "aligned" if
                max(s.iou(n["bbox"], gt["bbox"]) for gt in targets)>=.50 else "below_iou")
        categories[kind] += 1
    top = prefix[0] if prefix else None
    target = latest["last"]
    status = classify(top,refs,target,times) if top else "no_offer"
    check((status=="matched")==latest["second_1"], "rank interpretation")
    eligible = [z for z in anchors if z["iou"]>=.50]
    above = [z for z in eligible if z["pen"]>float(np.float32(threshold))] if token else [
        z for z in eligible if z["maximum"]>threshold]
    named = above if token else [z for z in above if z["native_name"]=="pen"]
    pos = best(anchors, "iou")
    max_pen = best(eligible, "pen")
    max_above = best(above, "maximum")
    rank = latest["rank_second"]
    check(not rank or bool(named), "matched without an upstream candidate")
    steps = [("positive", latest["positive"]), ("sampled", latest["opportunity"]),
             ("iou30",pos.get("iou",0)>=.30), ("iou50", bool(eligible)),
             ("above_cut",bool(above)), ("named",bool(named)), ("retained", bool(rank)),
             ("top3",latest["second_3"]), ("top1",latest["second_1"])]
    check(all(a>=b for (_,a),(_,b) in zip(steps,steps[1:])), "non-monotone stage")
    losses = ("unlabelled", "sampling", "localization", "localization", "score", "name", "nms", "rank", "rank")
    cause = next((loss for (_,got),loss in zip(steps,losses) if not got),"hit")
    if cause=="name" and not token:
        check(all(z["native_name"]!="pen" for z in above), "missed name")
    selected = prefix[rank-1] if rank else {}
    return dict(limit=end, condition=method, clip=clip, **dict(steps), cause=cause,
        through=q["end_frame"], at_us=q["at_us"], last=target, last_us=latest["last_us"],
        exact_sample=latest["exact_opportunity"], opportunities=latest["within_second_frames"],
        best_iou=pos.get("iou"), best_frame=pos.get("frame"), best_row=pos.get("raw"),
        best_short_px=pos.get("short_px"), best_pen_in_position=max_pen.get("pen"),
        pen_frame=max_pen.get("frame"), pen_row=max_pen.get("raw"),
        max_above_name=max_above.get("native_name"), max_above_score=max_above.get("maximum"),
        total=len(prefix), aligned=categories["aligned"], below_iou=categories["below_iou"],
        unlabelled=categories["unlabelled"], first=latest["first"], first_status=status,
        first_iou=latest["first_iou"], first_gap_us=latest["first_gap_us"],
        first_raw=top["raw"] if top else None, first_score=top["score"] if top else None,
        first_request=top["request"] if top else None, hit_rank=rank, hit_frame=selected.get("frame"),
        hit_score=selected.get("score"), hit_raw=selected.get("raw"), hit_request=selected.get("request"),
        score_top1=score["second_1"], score_top3=score["second_3"], score_rank=score["rank_second"],
        latest_unbounded=latest["any_1"], score_unbounded=score["any_1"])


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["limit"],row["condition"]].append(row)
    for (limit,condition), data in groups.items():
        positive = [z for z in data if z["positive"]]
        stats = {k:sum(z[k] for z in positive) for k in
                 "positive exact_sample sampled iou30 iou50 above_cut named retained top3 top1 score_top3 score_top1 latest_unbounded score_unbounded".split()}
        stats.update({k:sum(z[k] for z in data) for k in "total aligned below_iou unlabelled".split()})
        check(stats["total"]==stats["aligned"]+stats["below_iou"]+stats["unlabelled"], "wrong candidate counts")
        causes = Counter(z["cause"] for z in positive)
        check(sum(causes.values())==stats["positive"]==10 and causes["hit"]==stats["top1"], "denominator mismatch")
        yield dict(limit=limit, condition=condition, **stats,
                   **{"loss_"+k:causes[k] for k in ("sampling","localization","score","name","nms","rank")},
                   unknown_clip_offers=sum(not z["positive"] and z["total"]>0 for z in data),
                   later_unlabelled=sum(z["first_status"]=="later_unlabelled" for z in positive))


def evaluate(pred, queries, blocks, plan):
    check(sha(e.assess.TRUTH)==read(EXP/"last_seen/tables/receipt.json")["positive_reference"], "reference drift")
    gold = list(x.stream_rows(e.assess.TRUTH))
    times = s.official_timeline(gold)
    s.index(pred,gold,times)
    annotations = {v["video"]:s.references(v)[0] for v in gold}
    scores = e.evaluate(queries,annotations,times)
    original = [z for z in scores if z["condition"] in r.CONDITIONS]
    prior(plan, original)
    positive = [z for z in original if z["condition"]=="single-20" and z["rule"]=="latest" and z["positive"]]
    refs = {k:target_map(v) for k,v in annotations.items()}
    windows, anchors = raw_windows(positive, refs, times, blocks)
    stats = {(z["condition"],z["clip"],z["limit"],z["rule"]):z for z in scores}
    details = []
    for q in queries:
        clip, limit, method = q["clip"], q["limit"], q["condition"]
        detail = account(q, refs[clip], times[clip], windows.get((clip,limit,method.split("-")[0]),[]),
                         stats[method,clip,limit,"latest"], stats[method,clip,limit,"score"])
        details.append(detail)
    return details, anchors, list(summarize(details))


def run(save=False):
    pred, queries, blocks, evidence, plan = x.extract()
    files = {"sources.tsv.gz":s.encode(evidence,compress=True), "orders.jsonl.gz":r.replay.compress(queries)}
    before = dict(plan=x.PLAN, pins={str(k.relative_to(EXP.parent)):v for k,v in x.PINS.items()},
                  baseline=digest(plan), script=sha(Path(x.__file__)), arrays=len(blocks),
                  hashes={k:digest(v) for k,v in files.items()})
    files["lock.json"] = packed(before)+b"\n"
    r.replay.store(files,HERE/"ranked",save)
    details, anchors, summary = evaluate(pred, queries, blocks, plan)
    check(len(details)==700 and len(summary)==28, "incomplete summary")
    tables = {"questions.tsv.gz":s.encode(details,compress=True), "windows.tsv.gz":s.encode(anchors,compress=True),
              "summary.tsv":s.encode(summary), "positive.tsv":s.encode([q for q in details
                           if q["positive"] and q["condition"] in r.CONDITIONS])}
    receipt = dict(script=sha(Path(__file__)), ranking=digest(before), old_scores=BASELINE,
                   truth=sha(e.assess.TRUTH), hashes={k:digest(v) for k,v in tables.items()})
    tables["receipt.json"] = packed(receipt)+b"\n"
    r.replay.store(tables,HERE/"reports",save)
    print("verified",digest(receipt))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    run(p.parse_args().save)
