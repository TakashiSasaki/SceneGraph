"""Can a broader box synonym recover missing frames without another detector call?"""
from collections import defaultdict
from pathlib import Path
import argparse
import json
import re
from bridge import canonical
from frames import load,digest,lines,save
from model_inputs import HERE,ROOT
from requery_detector_report import extract
from evaluate import iou
from measure import public_truth

NAMES=["R2-D","R2-low"]
RUNS=["box-k2-v1","public-v1","tum-pilot-v1","ego-pilot-v1","storage-v1"]


def source(name):
    p=HERE/"runs"/name
    cfg=load(p/"manifest.json")
    sources={r["frame_id"]:r for r in cfg["config"]["sources"]}
    out=defaultdict(dict)
    arts={r["path"]:r for r in lines(p/"artifacts.jsonl")}
    for r in lines(p/"predictions.jsonl"):
        method=r["condition"]
        if method not in NAMES:
            continue
        f=r["frame_id"]
        item=sources[f]
        path=p/r["source_ref"]
        if (r["outcome"]!="ok" or method in out[f] or digest(path)!=arts[r["source_ref"]]["sha256"]
            or digest(ROOT/item["path"])!=item["sha256"] or load(path)["result"]["nodes"]!=r["nodes"]):
            raise ValueError("inconsistent detector response")
        out[f][method]=r["nodes"]
    if set(sources)!=set(out) or any(set(v)!=set(NAMES) for v in out.values()):
        raise ValueError("missing records")
    return out


def choices(nodes,method):
    def bucket(n):
        return 0 if canonical(n["label"])=="箱" else 1 if n["label"].strip().lower()=="package" else 2
    items=sorted(nodes,key=lambda x:(-x["score"],x["id"]))
    exact=[n for n in items if bucket(n)==0]
    pack=[n for n in items if bucket(n)==1]
    if method=="base":
        return exact
    if method=="fallback":
        return exact or pack
    if method=="union":
        return [v for v in items if bucket(v)<2]
    raise ValueError(method)


def compare(samples,method,mode,truth,negative,target):
    choices_by_id={k:choices(v[method],mode) for k,v in samples.items()}
    ids=[k for k,v in choices_by_id.items() if v]
    summary=dict(n=len(samples),returned=len(ids),boxes=sum(map(len,choices_by_id.values())),ids=ids)
    if truth is not None:
        summary["positive_n"]=len(truth)
        summary["negative_n"]=len(negative)
        summary["negative_returned"]=[f for f in negative if choices_by_id[f]]
        for k in [1,3]:
            summary[f"hit{k}"]=[f for f,boxes in truth.items() if any(
                 iou(n["bbox"],b)>=.5 for n in choices_by_id[f][:k] for b in boxes)]
    if target is not None:
        summary["focused_overlap"]=[f for f,hits in choices_by_id.items() if any(
           iou(n["bbox"],m["bbox"])>=.50 for n in hits for m in target[f]["candidates"]
           if m["score"]>(.3 if method=="R2-D" else .2))]
        summary["last_returned"]=max(ids,default=None)
    return summary


def main(dest):
    qcfg,q,target=extract(HERE/"runs/box-requery-v2")
    public=defaultdict(list)
    for gt in public_truth():
        if gt["name"]=="Box":
            for f,b in gt["boxes"].items():
                public[f].append(b)
    by_clip={x["clip_id"]:x["frame_id"] for x in lines(HERE/"inputs/public.jsonl")}
    absent=load(HERE/"measurements/public-rank-v2.json")["negatives"]
    neg=[by_clip["still_"+v["image"]] for v in absent.values() if v["class"]=="Box"]
    if set(public)&set(neg):
        raise ValueError("contradictory annotations")
    result=dict(query="箱",expanded_label="package",modes=["base","fallback","union"],
        scope="Exploratory. No change to the official lexicon. A package need not be a box.",
        origin=dict(run="box-k2-v1",frame=390,t_ms=13000),code=digest(Path(__file__)),
        sources={},data={})
    for name in RUNS:
        samples=source(name)
        result["sources"][name]=digest(HERE/"runs"/name/"manifest.json")
        for method in NAMES:
            stats={}
            for mode in result["modes"]:
                stats[mode]=compare(samples,method,mode,public if name=="public-v1" else None,neg,
                                    target if name=="box-k2-v1" else None)
                stats[mode]["gain_frames"]=sorted(set(stats[mode]["ids"])-set(stats["base"]["ids"]))
            print(name,method,[(d["returned"],d["boxes"],len(d.get("focused_overlap",[]))) for d in stats.values()])
            if name=="public-v1":
                print("public",len(public),len(neg),[(len(d["hit1"]),len(d["hit3"]),len(d["negative_returned"])) for d in stats.values()])
            if name=="box-k2-v1":
                frame=next(k for k in samples if k.endswith(":00000390"))
                a=choices(samples[frame][method],"fallback")
                b=target[frame]["candidates"]
                stats["example"]=dict(group=a,focused=b,top1_iou=iou(a[0]["bbox"],b[0]["bbox"]))
                print("example",stats["example"]["top1_iou"])
            result["data"][name+"/"+method]=stats
    if dest.exists():
        if result!=load(dest):
            raise ValueError("different output")
    else:
        save(dest,result)


if __name__=="__main__":
    main(HERE/"measurements/box-alias-v1.json")
