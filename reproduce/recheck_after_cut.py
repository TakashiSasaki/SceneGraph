"""Compare prior direct graph cutoffs with the independent Grounding DINO -> R3 route.

Join by run, frame, request image and model. Include tasks without replies. The
288-diagram evaluation has its own denominator and overlaps the first-755 sample.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import json

from direct_stops import DEST as DIRECT
from direct_stops import audit, check, di, ev, gl, td, tsv, unique, write_or_verify

HERE = DIRECT.parent/"after-dino"


def pool(raw):
    q = raw["request"]
    marker = "Input boxes use xyxy at 0..1. "
    check(q["source_scope"] == ["R2-D"] and q["prompt"].count(marker)==1, "not a DINO-only source")
    shown = json.loads(q["prompt"].split(marker)[1])
    ids = [v["id"] for v in shown]
    check(all(v["origin"]=="R2-D" for v in q["trace"]) and
          ids == [v["new_id"] for v in q["trace"] if v["kept"]] and
          ids == q["schema"]["properties"]["nodes"]["items"]["properties"]["id"]["enum"] and
          len(set(ids))==len(ids)>0 and all(set(v)=={"id","label","bbox"} for v in shown),
          "incorrect candidate list")
    return shown


def sources(validate):
    found = {}
    paths = list(di.evidence_files()) + [("diagram",gl.DIAGRAM/("verify"+m)) for m in "QG"]
    for sample, folder in paths:
        tasks, raw = ev.block(folder, False)
        jobs = [t for t in tasks if t["condition"] in ("R3-Q","R3-G")]
        idx = unique(raw,"run","task")
        if validate and jobs:
            import replay_recognition as replay
            replay.validate([idx[ev.pair(t)] for t in jobs if t["kind"]=="reply"], jobs)
        for t in jobs:
            key = ev.pair(t)
            check(key not in found and t["state"]=="finished" and
                  t["kind"] in ("reply","no_candidates"), "duplicate or failed detector task")
            found[key] = (t, idx.get(key), folder)
    return found


def pair(row, previous):
    c = row["condition"]
    check(c in {"R1-Q","R1-G"} and row["task"].startswith(c+"/"),"expected direct graph")
    key = row["run"], "R3-"+row["model"]+"/"+row["task"].split("/",1)[1]
    result = dict(sample=row["sample"], first=int(row["first"]), model=row["model"],
                  run=row["run"], source=row["source"], direct=row["status"], direct_attempt=row["attempt"],
                  direct_nodes=int(row["complete_nodes"]) if row["outcome"]=="ok" else 0,
                  task=key[1], route="absent", status="absent", attempt="-", candidates="-",
                  pool="-", nodes=0, edges=0, seconds="-", output_tokens="-", reply="-", raw_file="-")
    if key not in previous:
        return result
    task, record, folder = previous[key]
    check(task["condition"]==key[1].split("/")[0] and ev.pair(task)==key, "different task")
    result.update(route=task["kind"], status=di.timing.category(task), attempt=task["attempt"])
    if task["kind"]=="no_candidates":
        check(record is None and task["outcome"]=="ok","unexpected empty task")
        return dict(result,candidates=0)
    check(record["request"]["image_sha256"]==row["source"] and record["attempt"]==task["attempt"]
          and record["request"]["model"]==row["model"], "different image or model")
    candidates = pool(record)
    result.update(candidates=len(candidates),pool=audit.digest(candidates),nodes=int(task["nodes"] or 0),
                  edges=int(task["edges"] or 0),seconds=task["seconds"],output_tokens=int(task["tokens"]),
                  reply=task["response"],raw_file=(folder/"responses.jsonl.gz").relative_to(audit.ROOT).as_posix())
    check(0<=result["nodes"]<=len(candidates) and
          (result["status"] in {"edges","nodes"}) == (result["nodes"]>0), "inconsistent graph")
    return result


def pairs(validate=False):
    upstream = sources(validate)
    data = [pair(r,upstream) for r in td.rows(DIRECT/"calls.tsv.gz") if r["output"]=="graph"]
    by = unique(data,"run","task")
    check(len(by)==1544 and set(upstream)<=set(by), "unpaired comparison")
    pictures = di.group_by(data,"run","source")
    check(len(pictures)==772 and sum(r["first"] for r in data)==1510,"sample changed")
    for arms in pictures.values():
        check(len(arms)==2 and {v["model"] for v in arms}=={"Q","G"} and
              len({(v["route"],v["pool"],v["first"],v["task"].split("/")[1]) for v in arms})==1,
              "non-identical R3 inputs")
    return data


def summarize(data):
    sets = defaultdict(list)
    for r in data:
        if r["first"]:
            for name in ("first",r["sample"],"run/"+r["run"]):
                sets[name,r["model"],r["direct"]].append(r)
        else:
            sets["repeat",r["model"],r["direct"]].append(r)
    for (name,model,direct),items in sorted(sets.items()):
        n = Counter(r["status"] for r in items)
        calls = sum(r["route"]=="reply" for r in items)
        check(calls==sum(n[k] for k in ("invalid","truncated","nodes","edges","empty")) and
              len(items)==n["absent"]+n["no_candidates"]+calls, "lost outcomes")
        yield dict(scope=name,model=model,direct=direct,frames=len(items),absent=n["absent"],
                   compared=len(items)-n["absent"],no_candidates=n["no_candidates"],calls=calls,
                   r3_cut=n["truncated"],r3_invalid=n["invalid"],empty=n["empty"],
                   nodes_only=n["nodes"],with_edges=n["edges"],with_nodes=n["nodes"]+n["edges"])


def stream(path):
    with gzip.open(path,"rb") as f:
        yield from map(json.loads,f)


def matches(path, method):
    return unique((r for r in stream(path/"matches.jsonl.gz")
                   if r["condition"]==method and r["kind"]=="item"),"frame_id","reference")


def diagram_rows(data):
    base = td.di.BASE/"diagram-series"
    actual = unique((r for r in stream(base/"predictions.jsonl.gz") if r["condition"]=="R2-D"),"frame_id")
    gold = matches(base,"R2-D")
    low = matches(base,"R2-low")
    check(set(low)==set(gold), "threshold comparison lost item frames")
    check(len(gold)==4656 and len(actual)==288, "expected visible diagram item frames")
    index = unique([r for r in data if r["run"]=="synthetic-all-v1"],"task")
    check(len(index)==576,"diagram comparison missing")
    for model in "QG":
        method = "R3-"+model
        path = gl.DIAGRAM/("verify"+model)
        aligned = matches(path,method)
        targets = unique((r for r in td.rows(path/"edge-targets.tsv.gz") if r["condition"]==method),
                         "frame","reference")
        check(set(aligned)<=set(gold)==set(targets),"target sets differ")
        for key, dino in gold.items():
            fid, ref = key
            det = actual[fid,]
            task = index[method+"/"+det["id"],]
            check(det["sha256"]==task["source"] and len(det["nodes"])>=int(task["candidates"]) and
                  bool(det["nodes"])==(task["route"]=="reply"), "other diagram input")
            match = aligned.get(key, {})
            target = targets[key]["status"]
            valid = task["status"] not in ("truncated","invalid")
            check(valid==(key in aligned)==(target!="unavailable"), "mask failed responses explicitly")
            hit = int(bool(match.get("event_id")))
            check(hit==int(target not in {"item_missing","unavailable"}) and
                  all(not r.get("event_id") or r["iou"]>=.50 for r in (dino,match)), "alignment mismatch")
            yield dict(model=model,frame=fid,reference=ref,source=task["source"],
                       direct=task["direct"],r3=task["status"],route=task["route"],
                       direct_attempt=task["direct_attempt"],attempt=task["attempt"],
                       dino_hit=int(bool(dino["event_id"])),dino_named=int(bool(dino.get("named"))),
                       low_hit=int(bool(low[key]["event_id"])),r3_hit=hit,
                       r3_named=int(bool(match.get("named"))),edge=target)


def detector_counts():
    base = td.di.BASE/"diagram-series"
    rows = {}
    for method in ("R2-D","R2-low"):
        lookup = unique((r for r in stream(base/"predictions.jsonl.gz") if r["condition"]==method),"id")
        check(len(lookup)==288,"wrong number of frames")
        for key, r in lookup.items():
            check(r["outcome"]=="ok", "detector failure")
            dest = rows.setdefault(key[0],dict(sha=r["sha256"],frame=r["frame_id"]))
            check((dest["sha"],dest["frame"])==(r["sha256"],r["frame_id"]), "changed image")
            dest[method] = len(r["nodes"])
    return rows


def diagram_totals(rows, data):
    detections = detector_counts()
    groups, frames = defaultdict(list), defaultdict(list)
    for r in rows:
        for key in (r["direct"],"all"):
            groups[r["model"],key].append(r)
    for row in data:
        if row["run"] != "synthetic-all-v1":
            continue
        d = detections[row["task"].split("/")[1]]
        check(d["sha"] == row["source"], "wrong detector frame")
        for label in (row["direct"],"all"):
            frames[row["model"],label].append((d, row["nodes"]))
    check(set(groups)<=set(frames), "unknown group")
    for (model,direct),images in sorted(frames.items()):
        block = groups[model,direct]
        visible = {r["frame"] for r in block}
        check(visible <= {d["frame"] for d,_ in images}, "item counted under another group")
        count = {k:sum(r[k] for r in block) for k in ("dino_hit","dino_named","low_hit","r3_hit","r3_named")}
        yield dict(model=model,direct=direct,frames=len(images),with_nodes=sum(n>0 for _,n in images),
                   visible_frames=len(visible),visible_with_nodes=sum(n>0 and d["frame"] in visible for d,n in images),
                   frames_hit=len({r["frame"] for r in block if r["r3_hit"]}),item_frames=len(block),**count,
                   low_gain=sum(r["low_hit"] and not r["dino_hit"] for r in block),
                   low_loss=sum(r["dino_hit"] and not r["low_hit"] for r in block),
                   boxes=sum(d["R2-D"] for d,_ in images),low_boxes=sum(d["R2-low"] for d,_ in images),
                   correct_parent_relation=sum(r["edge"]=="correct" for r in block),
                   unavailable=sum(r["edge"]=="unavailable" for r in block))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate",action="store_true",help="also replay the R3 request and decoder")
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    data = pairs(args.validate)
    outcomes = list(diagram_rows(data))
    out = {"frames.tsv.gz":tsv(data),"summary.tsv":tsv(list(summarize(data))),
           "diagram-items.tsv.gz":tsv(outcomes),"diagram.tsv":tsv(list(diagram_totals(outcomes,data)))}
    write_or_verify(HERE,out,args.write)


if __name__ == "__main__":
    main()
