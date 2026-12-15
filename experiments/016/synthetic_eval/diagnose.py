"""CPU diagnosis of the two development runs. All writes are confined to synthetic_eval."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from snapshot import (HERE, EXP, ROOT, RUNS, CONDITIONS, blob, check, digest, load,
                      catalog, file_hashes, read_reference, snapshot)
import bridge
import history
from alignment import observations,tracking,repair,scripted,sample_state
from judge import Judge,availability
import numpy
import scipy

TRACKS = ("features","iou","independent")
ORACLES = ("id","name","relation")


def scores(rows):
    ready = [r for r in rows if r["gate"]=="ready"]
    result = dict(planned=len(rows),ready=len(ready),strict=sum(r["ok"] for r in ready),
                  gates=Counter(r["gate"] for r in rows),diagnosis=Counter(r["diagnosis"] for r in rows),
                  limitations=Counter(r["limitation"] for r in rows if r["limitation"]),
                  states=Counter(r["expected"]+"->"+r["state"] for r in ready))
    loc = [r for r in ready if "top" in r]
    best = [(r["top"] or [{}])[0] for r in loc]
    result["locations"] = dict(n=len(loc),top1=sum(r["ok"] for r in loc),top3=sum(r["top3"] for r in loc),
        matched=sum(bool(r["target_matched"]) for r in loc),ranked=sum(bool(r["top"]) for r in loc),
        **{k:sum(bool(b.get(k)) for b in best) for k in
           ("identity","path_ids","path_names","relations","time","evidence","unmixed","attributes")})
    for kind in ("contents","recursive"):
        lists = [r for r in ready if r.get("list_type")==kind]
        if lists:
            tp,fp,fn = [sum(r[k] for r in lists) for k in ("tp","fp","fn")]
            result[kind] = dict(n=len(lists),complete=sum(r["scope_complete"] for r in lists),
                     exact=sum(r["ok"] for r in lists),tp=tp,fp=fp,fn=fn,
                     id_only_tp=sum(r["id_tp"] for r in lists),
                     micro_f1=2*tp/(2*tp+fp+fn) if tp+fp+fn else None,
                     count_mae=sum(r["count_error"] for r in lists)/len(lists))
    return result


def paired(a,b):
    idx = {r["query_id"]:r for r in b}
    check(len(idx)==len(a)==len(b)==80 and {r["query_id"] for r in a}==set(idx),
          "unpaired query set")
    counts = Counter()
    for row in a:
        other = idx[row["query_id"]]
        if row["gate"]!="ready" or other["gate"]!="ready":
            counts["not_jointly_ready"] += 1
            continue
        x,y = row["ok"],other["ok"]
        counts["both" if x and y else "gain" if y else "loss" if x else "neither"] += 1
    return counts


def comparisons():
    yield "R1-Q","R1-G"
    for c in ("R2-geo","R2-low","R2-cap12"):
        yield "R2-D",c
    for m in "QG":
        yield "R1-"+m,"R4-"+m
        yield "R2-D","R3-"+m
        yield "R6-noD-"+m,"R6-withD-"+m


def paired_observations(matched):
    """Same-frame item comparisons restricted to jointly usable records."""
    tables = defaultdict(dict)
    for r in matched:
        if r["kind"]=="item":
            tables[r["condition"]][(r["frame_id"],r["reference"])] = r
    result = {}
    for a,b in comparisons():
        left,right = tables[a],tables[b]
        both = left.keys() & right.keys()
        pair = dict(joint_frames=len({f for f,_ in both}),items=len(both))
        for metric in ("event_id","named","correct_parent","edge"):
            cells = Counter()
            for k in both:
                x,y = left[k].get(metric),right[k].get(metric)
                cells["both" if x and y else "gain" if y else "loss" if x else "neither"] += 1
            pair["aligned" if metric=="event_id" else metric] = cells
        result[a+"->"+b] = pair
    return result


def ask(frames,questions,answers,truth,events,identity,gates,caption=False):
    idx = history.index_frames(frames,events,"K3")
    # The normal index receives model events only. No alignment IDs are supplied to the search function.
    predictions = [bridge.answer(idx,q,0 if caption else 4) for q in questions]
    judge = Judge(frames,truth,idx,identity)
    return [judge.evaluate(q,answers[q["query_id"]],a,gates[q["query_id"]])
            for q,a in zip(questions,predictions,strict=True)]


def scene_controls(frames,questions,answers,truth,metadata):
    events,identity = scripted(frames,truth,metadata)
    ready = {q["query_id"]:dict(gate="ready") for q in questions}
    return ask(frames,questions,answers,truth,events,identity,ready)


def analyze(frames,selected,predictions,truth,questions,answers):
    check(set(predictions)==set(CONDITIONS),"missing conditions")
    by_scene = defaultdict(list)
    for f in frames:
        by_scene[f["scene_id"]].append(f)
    results = defaultdict(list)
    diagnostics,matched = {},[]
    for condition,raw in predictions.items():
        caption = condition.startswith("R0")
        observations_total,problems = Counter(),Counter()
        tracking_total = defaultdict(Counter)
        for sid,group in sorted(by_scene.items()):
            fs = sorted(group,key=lambda r:r["t_ms"])
            available = [f for f in fs if f["frame_id"] in selected]
            ready = {f["frame_id"] for f in available if sample_state(f["frame_id"],selected,raw)=="ready"}
            qs = [q for q in questions if q["scene_id"]==sid]
            gates = {q["query_id"]:availability(q,answers[q["query_id"]],fs,selected,raw,caption) for q in qs}
            for method in (("features",) if caption else TRACKS):
                events,_,issues = bridge.convert(available,raw,method)
                if method=="features":
                    mapping,numbers,detail = observations(fs,selected,raw,events,truth,caption)
                    observations_total.update(numbers)
                    problems.update(issues)
                    matched.extend(dict(condition=condition,**r) for r in detail)
                if not caption:
                    check(set(mapping)<={e["event_id"] for e in events},"event IDs changed with tracking")
                    tracking_total[method].update(tracking(fs,events,truth,mapping,ready))
                tag = condition+"/"+("caption" if caption else method)
                results[tag].extend(ask(fs,qs,answers,truth,events,mapping,gates,caption))
                if method=="features" and not caption:
                    for key in ORACLES:
                        repaired = repair(events,mapping,truth,key)
                        results[condition+"/oracle_"+key].extend(ask(fs,qs,answers,truth,repaired,mapping,gates))
        diagnostics[condition] = dict(outcomes=Counter(r["outcome"] for r in raw.values()),
                                   observation=observations_total,tracking=tracking_total,conversion=problems)
    for sid,group in sorted(by_scene.items()):
        fs = sorted(group,key=lambda r:r["t_ms"])
        qs = [q for q in questions if q["scene_id"]==sid]
        for key,meta in (("script/visible",False),("script/inventory",True)):
            results[key].extend(scene_controls(fs,qs,answers,truth,meta))

    summary = {}
    for key,rows in sorted(results.items()):
        check(len(rows)==len({r["query_id"] for r in rows})==80,"question count changed")
        summary[key] = scores(rows)
        if key.endswith("/features") or key.startswith("script/"):
            summary[key]["by_family"] = {family:scores([r for r in rows if r["family"]==family])
                                         for family in sorted({r["family"] for r in rows})}
    check(summary["script/inventory"]["strict"]==80,"full inventory control failed")
    differences = {}
    def compare(a,b):
        differences[a+"->"+b] = paired(results[a],results[b])
    for c in CONDITIONS:
        if c.startswith("R0"):
            continue
        for a,b in (("independent","iou"),("iou","features"),("features","oracle_id"),
                    ("oracle_id","oracle_name"),("oracle_name","oracle_relation")):
            compare(c+"/"+a,c+"/"+b)
    for a,b in comparisons():
        compare(a+"/features",b+"/features")
    compare("script/visible","script/inventory")
    return dict(diagnostics=diagnostics,summary=summary,paired=differences,
                paired_observations=paired_observations(matched)),results,matched


def programs():
    files = [HERE/f for f in ("diagnose.py","snapshot.py","alignment.py","judge.py")]
    files += [EXP/f for f in ("bridge.py","history.py","evaluate.py","frames.py","model_inputs.py",
                              "synthetic.py","synthetic_checks.json")]
    return {p.relative_to(ROOT).as_posix():digest(p) for p in files}


def emit(path,content):
    if path.exists():
        check(path.read_bytes()==content,"different prior snapshot at "+path.name)
    else:
        with path.open("xb") as f:
            f.write(content)


def validate(folder):
    hashes = load(folder/"checksums.json")
    check(set(hashes)=={"summary.json","matches.jsonl","queries.jsonl","predictions.jsonl"} and
          all(digest(folder/k)==v for k,v in hashes.items()),"corrupted archive")


def output_path(name,key):
    check(name in RUNS and re.fullmatch("[0-9a-f]{16}",key),"invalid snapshot identifier")
    folder = HERE/".local"/name/key
    check(folder.resolve()==folder,"unexpected archive path")
    return folder


def run(name,summary=None,replay=None):
    hashes = file_hashes()
    frames,sources = catalog()
    saved = None
    if replay is not None:
        previous = output_path(name,replay)
        validate(previous)
        saved = (previous/"predictions.jsonl").read_bytes()
    content,info,selected,predictions = snapshot(name,sources,saved)
    spec = dict(**info,fixture=hashes,programs=programs(),python=sys.version,
                numpy=numpy.__version__,scipy=scipy.__version__,alignment_iou=.50)
    key = sha256(blob(spec)).hexdigest()[:16]
    check(replay is None or key==replay,"snapshot, environment or program changed")
    folder = output_path(name,key)
    truth,questions,answers = read_reference(frames)
    report,results,matched = analyze(frames,selected,predictions,truth,questions,answers)
    check(hashes==file_hashes() and spec["programs"]==programs(),"changed inputs during diagnosis")
    report.update(schema=1,scope="Synthetic development diagnosis. Oracle interventions are not model results.",
                  specification=spec,archive=folder.relative_to(HERE).as_posix(),snapshot=key)
    folder.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        out = Path(tmp)/"archive"
        out.mkdir()
        emit(out/"predictions.jsonl",content)
        emit(out/"summary.json",blob(report)+b"\n")
        with (out/"queries.jsonl").open("xb") as stream:
            for tag,data in sorted(results.items()):
                for r in data:
                    stream.write(blob(dict(method=tag,**r))+b"\n")
        with (out/"matches.jsonl").open("xb") as stream:
            for r in matched:
                stream.write(blob(r)+b"\n")
        emit(out/"checksums.json",blob({p.name:digest(p) for p in out.iterdir()})+b"\n")
        if folder.exists():
            validate(folder)
            check(digest(folder/"checksums.json")==digest(out/"checksums.json"),"non-reproducible diagnosis")
        else:
            out.rename(folder)
    validate(folder)
    if summary:
        check(re.fullmatch("[a-zA-Z0-9_-]+[.]json",summary) and (HERE/summary).resolve()==HERE/summary,
              "choose a local JSON file name")
        emit(HERE/summary,blob(report)+b"\n")
    print(name,key,info["records"],"/",info["planned"],"records",info["raw_unique"],"distinct responses")
    for k,v in sorted(report["summary"].items()):
        if k.endswith(("/features","/caption")) or k.startswith("script/"):
            print(k,"ready",v["ready"],"strict",v["strict"] if v["ready"] else "NA","/",v["planned"],v["gates"])
    return report


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",choices=RUNS)
    parser.add_argument("--summary",help="Write once, file name only inside synthetic_eval")
    parser.add_argument("--replay",help="Verify an archived snapshot against the original response files")
    args = parser.parse_args()
    run(args.run,args.summary,args.replay)
