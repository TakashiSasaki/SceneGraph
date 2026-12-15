"""CPU A16. Read a published prediction snapshot once. Write only within synthetic_ablation."""
import argparse
from collections import Counter,defaultdict
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from interventions import ARMS,HERE,EXP,check,blob
from panels import analyze,PANELS
from snapshot import RUNS,catalog,digest,file_hashes,load,read_reference,snapshot
from diagnose import emit,programs
import numpy
import scipy

PUBLIC = ("status.tsv","comparisons.tsv","families.tsv","cases.tsv","receipt.json")
LOCAL = ("summary.json","predictions.jsonl","frames.jsonl","edits.jsonl","queries.jsonl")
HASHED = PUBLIC[:-1]+LOCAL


def files():
    return dict(fixture=file_hashes(),shared=programs(),
                code={f:digest(HERE/f) for f in ("ablate.py","panels.py","interventions.py")})


def tabular(rows,fields=None):
    output = StringIO()
    writer = csv.DictWriter(output,fieldnames=fields or list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def tables(data,records):
    status,pairs,cases = [],[],[]
    for condition,entry in data.items():
        n = Counter(entry.get("observations",{}))
        status.append(dict(condition=condition,supported=int(entry["supported"]),selected=entry["selected"],
                    received=entry["received"],outcomes=blob(entry["outcomes"]).decode(),
                    **{k:n[k] if entry["supported"] else "NA" for k in
                       ("ready","failed","pending","not_sampled","predicted","visible","matched","missing",
                        "matched_iou70","box_iou70","visible_items","matched_items","parent_pairs","correct_pairs")}))
        if not entry["supported"]:
            continue
        for panel in PANELS:
            for comparison,detail in entry[panel]["paired"].items():
                left,right = comparison.split("->")
                a,b = (entry[panel]["arms"][arm] for arm in (left,right))
                x = Counter(detail["counts"])
                z = Counter(b["edits_over_prefixes"])
                check(a["ready"]==b["ready"]==x["ready"] and
                      a["strict"]+x["gain"]-x["loss"]==b["strict"],"invalid matched comparison")
                ident = dict(panel=panel,condition=condition,comparison=comparison)
                pairs.append(dict(**ident,planned=x["planned"],ready=x["ready"],
                     left_strict=a["strict"] if x["ready"] else "NA",right_strict=b["strict"] if x["ready"] else "NA",
                     **{k:x[k] if x["ready"] else "NA" for k in
                        ("gain","loss","both","neither","changed_state","changed_decision","changed_diagnosis")},
                     changed_slots_planned=x["changed_slots"],prefixes=z["prefixes"],
                     right_changed_events=z["changed_events"],right_changed_fields=blob(
                        {k:v for k,v in z.items() if k not in ("matched","prefixes","observations","changed_events")}).decode()))
                cases.extend(dict(**ident,**item) for item in detail["cases"])
    groups = defaultdict(list)
    for r in records:
        groups[r["panel"],r["condition"],r["arm"],r["family"]].append(r)
    families = []
    for (panel,condition,arm,key),rows in groups.items():
        ready = [r for r in rows if r["gate"]=="ready"]
        families.append(dict(panel=panel,condition=condition,arm=arm,family=key,planned=len(rows),
               ready=len(ready),strict=sum(r["ok"] for r in ready) if ready else "NA",
               ranked=sum(bool(r["candidates"]) for r in ready) if ready else "NA",
               slots_agree_planned=sum(r["slots_agree"] for r in rows),
               gates=blob(Counter(r["gate"] for r in rows)).decode(),
               diagnosis_when_ready=blob(Counter(r["diagnosis"] for r in ready)).decode()))
    return {"status.tsv":tabular(status),"comparisons.tsv":tabular(pairs),"families.tsv":tabular(families),
            "cases.tsv":tabular(cases,["panel","condition","comparison","query_id","at_ms",
                                      "before","after","from_state","to_state"])}


def archive(name,key):
    check(name in RUNS and re.fullmatch("[0-9a-f]{16}",key),"unexpected run or snapshot")
    path = HERE/".local"/name/key
    check(path.resolve()==path,"unexpected archive location")
    return path


def validate(folder):
    receipt = load(folder/"receipt.json")
    check(receipt["snapshot"]==folder.name and set(receipt["checksums"])==set(HASHED),"unexpected receipt")
    for key,value in receipt["checksums"].items():
        check(digest(folder/key)==value,"changed file "+key)
    return receipt


def publish(source,dest):
    if dest.exists():
        for k in PUBLIC:
            check(digest(source/k)==digest(dest/k),"different result already exists, choose a new label")
    else:
        dest.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp)/"report"
            stage.mkdir()
            for k in PUBLIC:
                emit(stage/k,(source/k).read_bytes())
            stage.rename(dest)


def run(name,replay=None,report=None):
    check(name in RUNS,"unknown recognition run")
    if report:
        check(re.fullmatch("[a-zA-Z0-9_-]{1,48}",report),"invalid report label")
        dest = HERE/"reports"/report
        check(dest.resolve()==dest,"unexpected report location")
    inputs = files()
    fs,sources = catalog()
    saved = None
    if replay:
        source = archive(name,replay)
        validate(source)
        saved = (source/"predictions.jsonl").read_bytes()
    elif not (EXP/"runs"/name/"predictions.jsonl").is_file():
        raise FileNotFoundError("A completed export of the available predictions is required")
    content,info,selected,predictions = snapshot(name,sources,saved)
    specification = dict(schema=1,inputs=inputs,source=info,python=sys.version,scipy=scipy.__version__,
                         numpy=numpy.__version__,iou=.50,arms=list(ARMS),
                         note="Synthetic development only. Assumed fields are not model predictions.")
    key = sha256(blob(specification)).hexdigest()[:16]
    check(not replay or key==replay,"snapshot, source code or environment changed")
    folder = archive(name,key)
    data,counts,records,edits = analyze(fs,selected,predictions,*read_reference(fs))
    check(files()==inputs,"inputs changed while scoring")
    folder.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        out = Path(tmp)/"snapshot"
        out.mkdir()
        emit(out/"predictions.jsonl",content)
        emit(out/"summary.json",blob(data)+b"\n")
        for k,rows in (("frames",counts),("edits",edits),("queries",records)):
            with (out/(k+".jsonl")).open("xb") as stream:
                for r in rows:
                    stream.write(blob(r)+b"\n")
        for k,b in tables(data,records).items():
            emit(out/k,b)
        receipt = dict(snapshot=key,specification=specification,
                       checksums={k:digest(out/k) for k in HASHED})
        emit(out/"receipt.json",blob(receipt)+b"\n")
        if folder.exists():
            check(validate(folder)==receipt,"different replay result")
        else:
            out.rename(folder)
    validate(folder)
    if report:
        publish(folder,dest)
    print(name,key,info["records"],"/",info["planned"],"predictions")
    for condition,e in data.items():
        if e["supported"] and e["received"]:
            for panel in PANELS:
                arms = e[panel]["arms"]
                n = arms["base"]["ready"]
                print(condition,panel,"ready",n,"/",PANELS[panel],"strict",
                      {k:r["strict"] for k,r in arms.items()} if n else "NA")
    return receipt


if __name__=="__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("run",choices=RUNS)
    cmd.add_argument("--replay",help="recalculate using an archived 16-character snapshot")
    cmd.add_argument("--report",help="export comparison tables and receipt to reports/NAME")
    args = cmd.parse_args()
    run(args.run,args.replay,args.report)
