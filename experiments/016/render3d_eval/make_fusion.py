"""Freeze r22 fusion proposals from image-only predictions. No inventory, mask, receipt or answer access."""
import argparse
from collections import Counter
import gzip
from pathlib import Path
import re
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"local_compare"))
from records import Source, base, digest, lines, packed, read, require, sha, write

RUN = "render-pilot-v1"
IDS = [f"r22_{i:08d}" for i in range(6)]
DET = ("R2-D","R2-geo","R2-low","R2-cap12")
THRESHOLDS = (.50,.30,.70)
MODES = ("G","D","agreement-G","agreement-D","G-name","D-read","union-G","union-D")


def collect():
    """Read only the run manifest, exported predictions, evidence logs, attempt files and image bytes."""
    source = Source(RUN)
    require(list(source.sources) == IDS and source.cfg["dataset"] == "render3d", "r22 only")
    output = []
    for i in IDS:
        raw = source.raw(i)
        task = "R1-G/" + i
        g = source.row(task)
        req, obj, ref, _ = source.evidence(task)
        require(req == base.graph_request("G",raw) and g["outcome"] == "invalid"
                and obj["response_sha256"] and obj["finish_reason"] == "stop", "different Gemma evidence")
        nodes = []
        for idx, item in enumerate(obj["data"]["nodes"]):
            coords = item["bbox"]
            require(len(coords)==4 and all(type(x) is int and 0<=x<=1000 for x in coords), "coordinates")
            t,x,b,r = coords
            require(x<r and t<b and isinstance(item["text"],str), "ineligible Gemma row")
            nodes.append(dict(id=f"g{idx}",raw_id=item["id"],kind=item["kind"],label="",
                              bbox=[v/1000 for v in (x,t,r,b)],text=item["text"].strip()))
        require(len(set(n["raw_id"] for n in nodes))==len(nodes), "duplicate source IDs")
        detectors = {}
        d = source.verify_parent("R2-D/"+i,raw)
        for name in DET:
            key = name+"/"+i
            row = source.row(key)
            parent = source.tasks[key]["parent_task_ids"]
            require(parent == source.tasks[d["task_id"]]["parent_task_ids"], "different D parent")
            pool,_ = base.detector_nodes([source.evidence(t)[1] for t in parent],
                threshold=.20 if name=="R2-low" else .30, cap=12 if name=="R2-cap12" else None)
            require(row["outcome"]=="ok" and row["nodes"]==pool and
                    row["edges"]==(base.geometry(pool) if name=="R2-geo" else []), "detector mismatch")
            detectors[name] = dict(source_ref=row["source_ref"],task_id=key,nodes=pool,edges=row["edges"],
                                   row_sha256=digest(row))
        output.append(dict(source=source.sources[i], gemma=dict(nodes=nodes,task_id=task,source_ref=ref,
                      response_sha256=obj["response_sha256"],outcome=g["outcome"]),detectors=detectors))
    require(sum(len(x["gemma"]["nodes"]) for x in output)==28, "unexpected r22 revision")
    return source.fp, output


def overlap(a,b):
    x = max(0.,min(a[2],b[2])-max(a[0],b[0])) * max(0.,min(a[3],b[3])-max(a[1],b[1]))
    return x / ((a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - x) if x else 0.


def links(gs,ds,threshold):
    if not gs or not ds:
        return []
    ious = np.array([[overlap(g["bbox"],d["bbox"]) for d in ds] for g in gs])
    weights = np.where(ious>=threshold,min(ious.shape)+1+ious,0.)
    left,right = linear_sum_assignment(weights,maximize=True)
    chosen = set(zip(left,right))
    return [dict(g=g["id"],d=d["id"],iou=float(ious[a,b]),accepted=(a,b) in chosen)
            for a,g in enumerate(gs) for b,d in enumerate(ds) if weights[a,b]>0]


def build(gs,ds,edges,correspondences,mode):
    """Use original G text on its assigned proposal only. Never use it as a category."""
    require(mode in MODES,"bad fusion mode")
    by_g = {g["id"]:g for g in gs}
    by_d = {d["id"]:d for d in ds}
    gd = {e["g"]:e["d"] for e in correspondences if e["accepted"]}
    dg = {v:k for k,v in gd.items()}
    require(len(gd)==len(dg)==sum(e["accepted"] for e in correspondences), "not one-to-one")
    primary_g = mode in ("G","G-name","agreement-G","union-G")
    single = mode in ("G","D")
    matched = mode.startswith("agreement")
    union = mode.startswith("union")
    nodes, rel, dmap = [], [], {}

    def add(gk,dk,owner):
        g = by_g[gk] if gk is not None else None
        d = by_d[dk] if dk is not None else None
        ident = ("G."+gk) if owner=="G" else ("D."+dk)
        nodes.append(dict(id=ident,g=gk,d=dk,owner=owner,bbox=(g if owner=="G" else d)["bbox"],
                          label=d["label"] if d else "",kind=d["kind"] if d else g["kind"],
                          text=g["text"] if g else ""))
        if d:
            dmap[dk] = ident

    if primary_g:
        for gk in by_g:
            if not matched or gk in gd:
                add(gk,None if single else gd.get(gk),"G")
        if union:
            for dk in by_d.keys():
                if dk not in dg:
                    add(None,dk,"D")
    else:
        for dk in by_d:
            if not matched or dk in dg:
                add(None if single else dg.get(dk),dk,"D")
        if union:
            for gk in by_g:
                if gk not in gd:
                    add(gk,None,"G")
    for e in edges:
        a,b = e["subject_id"],e["object_id"]
        if a in dmap and b in dmap:
            rel.append(dict(subject_id=dmap[a],predicate=e["predicate"],object_id=dmap[b],basis="geometry_only"))
    duplicate = [dict(a=n["id"],b=m["id"],iou=overlap(n["bbox"],m["bbox"]))
                 for i,n in enumerate(nodes) for m in nodes[i+1:] if overlap(n["bbox"],m["bbox"])>=.50]
    return dict(condition=mode,outcome="ok",nodes=nodes,edges=rel,overlap_pairs=duplicate)


def generate():
    fp, inputs = collect()
    predictions = []
    for r in inputs:
        gs = r["gemma"]["nodes"]
        for detector in DET:
            d = r["detectors"][detector]
            for threshold in THRESHOLDS:
                proposals = links(gs,d["nodes"],threshold)
                graphs = {k:build(gs,d["nodes"],d["edges"],proposals,k) for k in MODES}
                predictions.append(dict(id=r["source"]["id"],detector=detector,threshold=threshold,
                                        proposals=proposals,graphs=graphs))
    recipe = {p.name:sha(p) for p in [Path(__file__),HERE.parent/"local_compare/records.py",HERE.parent/"recognition.py"]}
    files = {"inputs.jsonl":lines(inputs),"predictions.jsonl.gz":gzip.compress(lines(predictions),compresslevel=6,mtime=0)}
    meta = dict(run=RUN,fp=fp,ids=IDS,detectors=DET,modes=MODES,thresholds=THRESHOLDS,primary=.50,
                status="exploratory image predictions only",code=recipe,sha256={k:digest(v) for k,v in files.items()})
    files["freeze.json"] = packed(meta)+b"\n"
    return files


def fixed(tag):
    require(re.fullmatch("[a-zA-Z0-9_-]{1,60}",tag),"unsafe tag")
    return HERE / "fixed" / tag


def check(tag):
    folder = fixed(tag)
    for k,v in generate().items():
        require(sha(folder/k)==digest(v),"changed frozen output "+k)
    return folder


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    a = p.add_mutually_exclusive_group(required=True)
    a.add_argument("--save")
    a.add_argument("--check")
    args = p.parse_args()
    if args.save:
        folder = fixed(args.save)
        files = generate()
        folder.mkdir(parents=True,exist_ok=False)
        for k,v in files.items():
            write(folder/k,v)
    else:
        folder = check(args.check)
    print(folder,sha(folder/"freeze.json"))
