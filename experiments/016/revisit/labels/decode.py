"""Freeze alternate label policies directly from saved outputs. No object inventory is used here."""
from pathlib import Path
import argparse
import gzip
import io
import json
import sys

HERE=Path(__file__).resolve().parent
SRC=HERE.parent
EXP=SRC.parent
sys.path.insert(0,str(EXP/"render3d_eval"))
import dino_stages as stages
from reference import Archive, base, ROOT, packed, read, require, digest, sha
from scoring import iou
from records import lines

RUN=EXP/"runs/cpu2-revisit-v1"
PLAN=HERE/"design.json"
OUTPUT=HERE/"graphs.jsonl.gz"
PROOF=HERE/"source.json"
METHODS=("native","best","multiple")
LIMITS=("full","budget","distinct")
BASELINE={.20:"R2-low",.30:"R2-D"}


def freeze(p,b,create):
    if create and not p.exists():
        with p.open("xb") as f:
            f.write(b)
    require(p.read_bytes()==b,"different "+p.name)


def zipped(rows):
    f=io.BytesIO()
    with gzip.GzipFile(fileobj=f,mode="wb",mtime=0,compresslevel=5) as g:
        g.writelines(packed(v)+b"\n" for v in rows)
    return f.getvalue()


def conditions():
    return [dict(id=f"{int(b*100)}-{m}-{limit}",box=b,method=m,limit=limit)
            for b in BASELINE for m in METHODS for limit in LIMITS]


def plan(arc,create=False):
    verified=read(SRC/"tables/proof.json")
    require(verified["files"]==arc.pin and arc.cfg["queries"]==base.VOCAB and
            arc.fp==verified["config"] and len(arc.sources)==160, "wrong CPU run")
    files=[Path(__file__), HERE/"PLAN.md",Path(stages.__file__), EXP/"render3d_eval/scoring.py",
           EXP/"local_compare/records.py",EXP/"recognition.py",EXP.parent/"015/detector_extras.py"]
    tasks=[c["id"]+"/"+k for k in arc.sources for c in conditions()]
    require(len(tasks)==len(set(tasks))==2880, "wrong schedule")
    data=dict(run=arc.name,snapshot=arc.pin,config=arc.fp,conditions=conditions(),tasks=tasks,
              scripts={p.relative_to(ROOT).as_posix():sha(p) for p in files})
    freeze(PLAN,packed(data)+b"\n",create)
    return data


def decoded(groups,box,method):
    remapped=[]
    cfg=next(c for c in stages.conditions() if c["name"]==
             (BASELINE[box] if method=="native" else f"box{int(box*100)}-phrase25"))
    for group in groups:
        rows=[]
        for k,r in group["parsed"].items():
            if r["score"]<=box:
                continue
            if method=="multiple":
                options=[(z["word"],float(z["minimum"][k])) for z in group["spans"]
                         if float(z["minimum"][k])>.25]
            else:
                text=(r["decoded"]["0.25"] if method=="native" else stages.complete_word(group,k,.25))
                options=[(text,r["score"])]
            for text,score in options:
                rows.append(dict(r,score=score,decoded={"0.25":text}))
        remapped.append(dict(group["output"],rows=rows))
    nodes,trace=base.detector_nodes(remapped,threshold=0.)
    if method!="multiple":
        other=stages.post(groups,cfg)
        require([{k:n[k] for k in ("id","raw_index","label","bbox","score")} for n in nodes]==other["nodes"],
                "inconsistent label reconstruction")
    return nodes,len(trace)


def constrain(nodes, mode, budget):
    require(mode in LIMITS and budget>=0,"unknown limit")
    if mode=="full":
        return nodes
    if mode=="budget":
        return nodes[:budget]
    selected=[]
    for n in nodes:
        if all(iou(n["bbox"],other["bbox"])<.8 for other in selected):
            selected.append(n)
    return selected


def predictions(arc):
    for key in arc.sources:
        arc.raw(key)
        groups=[]
        for k in range(5):
            tid=f"D/{key}/{k}"
            req,p,ref,_=arc.evidence(tid)
            require(req["image_sha256"]==arc.sources[key]["sha256"]==p["image_sha256"],"wrong file")
            groups.append(stages.read_group((RUN/ref).with_name("raw.npz"),p,k))
        for box,ref in BASELINE.items():
            own=arc.row(ref+"/"+key)
            for method in METHODS:
                nodes,total=decoded(groups,box,method)
                if method=="native":
                    require(nodes==own["nodes"],"native predictions differ "+key)
                for limit in LIMITS:
                    keep=constrain(nodes,limit,len(own["nodes"]))
                    edges=base.geometry(keep)
                    if limit=="full" and method=="native" and box==.30:
                        require(edges==arc.row("R2-geo/"+key)["edges"],"wrong original geometry")
                    yield dict(task=f"{int(box*100)}-{method}-{limit}/"+key,nodes=keep,edges=edges,
                               proposed=total,after_nms=len(nodes),before_cap=len(own["nodes"]))


def main(action):
    arc=Archive(RUN)
    design=plan(arc,action=="plan")
    if action=="plan":
        print(len(design["tasks"]),sha(PLAN))
        return
    records=list(predictions(arc))
    arc.check_pin()
    require([v["task"] for v in records]==design["tasks"],"incomplete predictions")
    payload=zipped(records)
    info=dict(design=sha(PLAN),graphs=digest(payload),tasks=len(records),
              labels=sum(len(v["nodes"]) for v in records),edges=sum(len(v["edges"]) for v in records))
    freeze(OUTPUT,payload,action=="save")
    freeze(PROOF,packed(info)+b"\n",action=="save")
    print(len(records),digest(info))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("plan","save","check"))
    main(p.parse_args().action)
