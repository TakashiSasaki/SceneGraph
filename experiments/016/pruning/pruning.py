"""Run or replay the CPU-only proposal diagnostic. No relation scoring or execution of models."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from evaluate_pairs import (HERE,EXP,DATA,RUNS,check,catalog,snapshot,annotations,evaluate,
                            blob,digest,METHODS)
import numpy
import scipy

FILES = ("predictions.jsonl","summary.json","details.jsonl","counts.tsv","edges.tsv","zones.tsv",
         "examples.tsv","records.tsv")
PUBLIC = ("counts.tsv","edges.tsv","zones.tsv","examples.tsv","records.tsv","receipt.json")
THRESHOLD = .50


def tabulate(rows):
    stream = StringIO()
    writer = csv.DictWriter(stream,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def namecheck(value):
    check(re.fullmatch(r"[A-Za-z0-9_-]{1,50}",value),"unsafe file name")


def archive(name,key):
    check(name in RUNS and re.fullmatch("[a-f0-9]{16}",key),"invalid run or snapshot")
    folder = HERE/".local"/name/key
    check(folder.resolve()==folder,"unexpected path")
    return folder


def check_archive(folder):
    receipt = json.loads((folder/"receipt.json").read_bytes())
    check(receipt["snapshot"]==folder.name and set(receipt["files"])==set(FILES), "unexpected receipt")
    for file,expected in receipt["files"].items():
        check(digest(folder/file)==expected,"changed artifact "+file)
    return receipt


def artifacts():
    paths = [HERE/f for f in ("pruning.py","proposals.py","evaluate_pairs.py")]
    paths += [EXP/"synthetic_eval"/f for f in ("alignment.py","snapshot.py")]
    paths += [EXP/f for f in ("bridge.py","evaluate.py","history.py","frames.py","model_inputs.py",
              "inputs/synthetic.jsonl","inputs/synthetic_frames.jsonl","synthetic_checks.json","synthetic.py")]
    paths += [DATA/f for f in ("sources.json","scripted_events.jsonl","evaluation/detection.jsonl")]
    return {p.relative_to(EXP).as_posix():digest(p) for p in paths}


def scores(data):
    for tag,report in data["geometry"].items():
        yield tag,report
    for name,entry in data["models"].items():
        if entry["eligible"]:
            yield "model/"+name,entry
            yield "geometry/valid_"+name,entry["same_frames_geometry"]


def tables(data):
    costs,edges,records = [],[],[]
    for name,r in data["models"].items():
        counts = Counter(r["outcomes"])
        errors = {k:v for k,v in counts.items() if k not in ("pending","ok")}
        records.append(dict(condition=name,selected=r["selected"],pending=counts["pending"],
                            ok=counts["ok"],failed=sum(errors.values()),errors=blob(errors).decode(),
                            supported=int(not r["unsupported"]),assessed=r["eligible"],valid_empty=r["empty"]))
    for tag,report in scores(data):
        for key,c in sorted(report["costs"].items()):
            n = c["all"]
            costs.append(dict(sample=tag,group=key,frames=c["frames"],nodes=c["nodes"],
                 items=c["item_refs"],geometry_checks=c["directions"],**{m:c[m] for m in METHODS},
                 priority_directed=c["priority_directed"],saved=n-c["priority"],
                 saved_fraction=round((n-c["priority"])/n,6) if n else "NA"))
        for key,c in sorted(report["links"].items()):
            n = c["available"]
            edges.append(dict(sample=tag,group=key,reference=c["required"],
                    both_missing=c["both_missing"],child_missing=c["child_missing"],
                    parent_missing=c["parent_missing"],available=n,**{m:c[m] for m in METHODS},
                    lost_near3=n-c["near3"],lost_parent1=n-c["parent1"],
                    lost_priority=n-c["priority"],priority_retention=round(c["priority"]/n,6) if n else "NA",
                    parent_forward=c["via_parent_forward"],parent_reverse=c["via_parent_reverse"],
                    rescued_by_lr=c["via_adjacent"],rescued_by_near3=c["via_near"]))
    return {"counts.tsv":tabulate(costs),"edges.tsv":tabulate(edges),"records.tsv":tabulate(records)}


def projections(recorded):
    areas,examples,found = [],[],set()
    for tag,r in recorded:
        prefix = dict(source=tag,frame=r["frame_id"],time_ms=r["t_ms"])
        if r["t_ms"] in (900,20900):
            for area in r["zones"]:
                areas.append(dict(**prefix,**area,lost=area["available"]-area["retained"]))
        for e in r["edges"]:
            reasons = []
            if e["stage"]!="available":
                reasons.append(e["stage"])
            else:
                for key in ("near3","parent1","parent3","priority"):
                    if key not in e["retained"]:
                        reasons.append("lost_"+key)
                if "priority" in e["retained"]:
                    reasons.append("via_"+e["priority_stage"])
            for why in reasons:
                token = tag,r["scene"],e["kind"],why
                if token in found:
                    continue
                found.add(token)
                indices = [e["child_index"],e["parent_index"]]
                ids = [r["events"][i]["event_id"] if i is not None else "-" for i in indices]
                examples.append(dict(**prefix,reason=why,child=e["child"],parent=e["parent"],kind=e["kind"],
                                relation=e["relation"],depth=e["depth"],child_event=ids[0],parent_event=ids[1],
                                parent_filter=e.get("parent_stage","-"),forward=",".join(e.get("forward",[])) or "-",
                                reverse=",".join(e.get("reverse",[])) or "-",task=r["source_task"] or "-"))
    return {"zones.tsv":tabulate(areas),"examples.tsv":tabulate(examples)}


def publish(folder,name):
    namecheck(name)
    dest = HERE/"reports"/name
    check(dest.resolve()==dest,"unexpected report path")
    if dest.exists():
        for f in PUBLIC:
            check(digest(dest/f)==digest(folder/f),"published report differs, choose another name")
    else:
        dest.mkdir(parents=True)
        for f in PUBLIC:
            with (dest/f).open("xb") as out:
                out.write((folder/f).read_bytes())


def run(name,replay=None,report=None):
    t0 = perf_counter()
    check(name in RUNS,"unsupported run")
    if report:
        namecheck(report)
    hashes = artifacts()
    frames,sources = catalog()
    raw = None
    if replay:
        stored = archive(name,replay)
        check_archive(stored)
        raw = (stored/"predictions.jsonl").read_bytes()
    content,meta,selected,pred = snapshot(name,sources,raw)
    spec = dict(schema=1,programs_and_inputs=hashes,source=meta,python=sys.version,
                scipy=scipy.__version__,numpy=numpy.__version__,threshold=THRESHOLD,
                scope="unordered pair proposals only, not relation judgments")
    key = sha256(blob(spec)).hexdigest()[:16]
    check(not replay or key==replay,"source, program or environment changed")
    truth = annotations(frames)
    data,recorded = evaluate(frames,selected,pred,truth)
    check(artifacts()==hashes,"inputs changed during run")
    folder = archive(name,key)
    folder.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp)/"results"
        stage.mkdir()
        (stage/"predictions.jsonl").write_bytes(content)
        (stage/"summary.json").write_bytes(blob(dict(spec=spec,**data))+b"\n")
        with (stage/"details.jsonl").open("xb") as out:
            for tag,r in recorded:
                out.write(blob(dict(condition=tag,**r))+b"\n")
        for file,bytes_ in {**tables(data),**projections(recorded)}.items():
            (stage/file).write_bytes(bytes_)
        receipt = dict(snapshot=key,spec=spec,files={f:digest(stage/f) for f in FILES})
        (stage/"receipt.json").write_bytes(blob(receipt)+b"\n")
        if folder.exists():
            check(check_archive(folder)==receipt,"recomputed scores differ")
        else:
            stage.rename(folder)
    check_archive(folder)
    if report:
        publish(folder,report)
    print(name,key,meta["records"],"records, elapsed",round(perf_counter()-t0,3),"s")
    for tag,r in scores(data):
        if not tag.startswith("geometry/valid_"):
            c,l = r["costs"]["all"],r["links"]["all"]
            print(tag,"pairs",c["priority"],"/",c["all"],"required",l["required"],
                  "available",l["available"],"retained",l["priority"] if l["available"] else "NA")
    return key


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",choices=RUNS)
    parser.add_argument("--replay",help="use a previously archived 16-character snapshot ID")
    parser.add_argument("--report",help="publish the five summary tables and receipt under reports/NAME")
    args = parser.parse_args()
    run(args.run,args.replay,args.report)
