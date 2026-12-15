"""Map six prespecified 015 families to directed storage relations on the fixed panel."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import csv
import json
import gzip
import io
import sys
from unittest.mock import patch

from PIL import Image
from panel import HERE,EXP,ROOT,digest,sha,require,packed,stream_rows,save_or_check
import staged as s
from recognition import v,read,merge,decode
import graphs as old
from catalog import FIXED

DEV = EXP.parent/"015/still_next"
RUN = HERE/".local/runs/transfer-v1"
PLAN = HERE/"transfer"
CAP = 12
LOCAL_CAP = 6
PRED = ["inside","on","part_of","located_in","left_of"]
CONDITIONS = ("Q","G","Q+G","Q+D","G+D","Q+G+D")
CROPS = ("plain","recover")


def choose(summary,n=40):
    rows = [x for g in summary["groups"].values() for x in g]
    by = {r["id"]:r for r in rows}
    require(summary["images"]==n and len(by)==len(rows)==36 and
            set(by)=={c["condition_id"] for c in FIXED},"incomplete condition results")
    result = []
    for family in CONDITIONS:
        choices = [c for c in FIXED if c["models"]==family and c["nodes"]!="D"]
        eligible = sorted(choices,key=lambda c:(-by[c["condition_id"]]["hit"],
                                      by[c["condition_id"]]["reverse"],c["condition_id"]))
        require(len(eligible)=={"Q":7,"G":7,"Q+G":6,"Q+D":3,"G+D":3,"Q+G+D":6}[family],"family")
        best = eligible[0]
        result.append(dict(**best,ranking=[{k:by[c["condition_id"]][k] for k in ("id","hit","reverse")}
                                           for c in eligible]))
    return result


def arms(routes):
    return [c["models"]+"/"+p for c in routes for p in CROPS]


def info(save=False):
    summary = read(DEV/"summary.json")
    require(summary["run"]=="dev40-v1" and
            summary["report"]==digest(read(DEV.parent/"core_checkpoint/reports/dev40-v1.json")) and
            summary["tables"]==digest(read(DEV.parent/"core_checkpoint/reports/dev40-v1-tables.json")),
            "wrong core checkpoint")
    chosen = choose(summary)
    rows = list(stream_rows(HERE/"panel/inputs.jsonl"))
    require(len(rows)==24 and digest(rows)==read(HERE/"panel/selection.json")["inputs"] and
            all(sha(ROOT/r["path"])==r["sha256"] for r in rows),"changed panel")
    jobs = [dict(id=r["id"],image=r["sha256"],arm=c["models"]+"/"+p,
                 source=c["condition_id"],judge=c["relation_model"],method=c["method"])
            for r in rows for c in chosen for p in CROPS]
    require(len(jobs)==len(set((j["id"],j["arm"]) for j in jobs))==288,"plans")
    config = dict(phase="development",run_id=RUN.name,selection=digest(summary),
                  conditions=chosen,arms=arms(chosen),outputs=digest(jobs),panel=rows,
                  cap=CAP,local=LOCAL_CAP,predicates=PRED,settings=v.SETTINGS,
                  base_plan=sha(HERE/"baseline/plan.json"),
                  docs=sha(HERE/"TRANSFER.md"),
                  code={a.relative_to(EXP.parent).as_posix():sha(a) for a in (
                       Path(__file__),HERE/"routed.py",HERE/"metric.py",HERE/"compare.py",
                       EXP/"recognition.py",EXP/"staged.py",EXP/"stage_v2.py",
                       *(EXP.parent/"015"/k for k in ("vision.py","detector.py","sg_log.py","run_core.py",
                                  "graphs.py","conditions.tsv","detector_extras.py","catalog.py")))})
    save_or_check(PLAN/"settings.json",packed(config)+b"\n",save)
    save_or_check(PLAN/"units.jsonl",b"".join(packed(x)+b"\n" for x in jobs),save)
    print("storage",[(x["models"],x["condition_id"]) for x in chosen],"outputs",len(jobs))
    return config


def baseline(config):
    path = HERE/"baseline/all"
    receipt = read(path/"receipt.json")
    require(receipt["plan"]==config["base_plan"],"wrong baseline plan")
    with gzip.open(path/"graphs.jsonl.gz","rb") as f:
        rows = [json.loads(line) for line in f]
    require(digest(rows)==receipt["outputs"] and len(rows)==336,"wrong graph table")
    data = {(x["id"],x["condition"]):x for x in rows if x["condition"] in ("R1-Q","R1-G","R2-D")}
    require(len(data)==72 and all(data[r["id"],c]["image"]==r["sha256"] for r in config["panel"]
                                for c in ("R1-Q","R1-G","R2-D")),"baseline mismatch")
    return data


def limited(g,cap=CAP):
    """Keep complete individual nodes and their induced subgraph. Never accept an incomplete response."""
    require(g["outcome"]=="ok","failed upstream")
    nodes = g["nodes"][:cap]
    ids = {n["id"] for n in nodes}
    edges = [e for e in g["edges"] if e["subject_id"] in ids and e["object_id"] in ids
                and e["predicate"] in PRED]
    return dict(nodes=nodes,edges=edges,excluded=len(g["nodes"])-len(nodes))


def search_request(model,raw,nodes):
    pool = [{k:n[k] for k in ("id","label","bbox")} for n in nodes]
    fmt = "xmin,ymin,xmax,ymax" if model=="Q" else "ymin,xmin,ymax,xmax"
    prompt = ("Check this image for a single clearly visible item or storage container NOT localized by any "
        "supplied box. Account for duplicate instances, but ignore synonyms and slightly inaccurate boxes. "
        "Never guess hidden contents. Candidates use xyxy at 0..1. If something is missing, return just "
        f"one region containing it and its immediate surroundings as an integer rectangle [{fmt}] at 0..1000. "
        "If nothing is missing return an empty regions array. Candidates: "+packed(pool).decode())
    return v.request(model,prompt,raw,v.obj(regions=v.arr(s.BOX,1)))


def select_region(m,raw,d):
    regions = d["regions"]
    require(isinstance(regions,list) and len(regions)<=1,"invalid proposal")
    if not regions:
        return dict(rect=None)
    with Image.open(io.BytesIO(raw)) as im:
        w,h = im.size
    box = s.mapped_bbox(m,regions[0],[0,0,w,h],(w,h))
    rect = list(s.dx.crop_rectangle((w,h),[box],.12))
    require(0<=rect[0]<rect[2]<=w and 0<=rect[1]<rect[3]<=h,"bad region")
    return dict(rect=rect)


def local_graph(m,d,rect,size,joint):
    if joint:
        result = decode(m,d)
        for node in result["nodes"]:
            node["bbox"] = s.dx._mapped(node["bbox"],rect,size)
        return limited(dict(outcome="ok",**result),LOCAL_CAP)
    result = s.normalize_items(d,"objects",m,rect,size,LOCAL_CAP)
    return dict(nodes=result["items"],edges=[],hit_limit=result["hit_limit"])


def pool(base,extra,dino,origin):
    # ID stability makes a within-source pair reusable after adding another source.
    nodes,edges,trace = [],[],[]
    for prefix,data in ((origin,base),(origin+"-crop",extra),("D",dino)):
        if data is None:
            continue
        ids = {}
        for n in data["nodes"]:
            uid = prefix+"/"+n["id"]
            overlap,dest = max(((old.iou(n["bbox"],p["bbox"]),p["uid"]) for p in nodes
                             if p["label"].casefold()==n["label"].casefold()),default=(0,None))
            kept = prefix==origin or overlap<.80
            ids[n["id"]] = uid if kept else dest
            if kept:
                nodes.append(dict(n,id=uid,uid=uid,origin=prefix))
            trace.append(dict(uid=uid,kept=kept,iou=overlap,match=dest))
        for e in data["edges"]:
            a,b = ids[e["subject_id"]],ids[e["object_id"]]
            edge = dict(subject_id=a,predicate=e["predicate"],object_id=b)
            if a!=b and edge not in edges:
                edges.append(edge)
    return dict(nodes=nodes,edges=edges,trace=trace)


def relation(m,i,raw,group,method,desc=None):
    with patch.object(v,"PREDS",PRED):
        spec,image,meta = old.scoped_request(m,i,raw,group,method,desc)
    text = "Predicates are on, holding, wearing, riding."
    require(text in spec["prompt"],"unsupported relation template")
    spec["prompt"] = spec["prompt"].replace(text,"Use inside for a visible item in its direct container, "
        "on for the immediate support, part_of for a fixed compartment in a larger unit, located_in for "
        "furniture in an area and left_of for the immediately adjacent object to the right of the subject. "
        "Direct all storage edges from child to immediate parent. Never infer hidden contents.",1)
    return spec,image,meta


def relation_output(data,meta):
    with patch.object(v,"PREDS",PRED):
        return old.decode(dict(data=data),meta)
