"""Locked development pairs. Factorial diagnosis of argument order and role wording."""
from collections import Counter
from pathlib import Path
import argparse
import json
import re

import run_controls as controls
from sg_log import Journal,digest,sha,packed,read,write,utc,stream_rows,lock,HERE,ROOT
import graphs
from run_core import check_model_files,monitor
import vision as v

PARENT=HERE/"diagnostics/gold/gold-dev40-v1"
DIRECT=("For each edge, read subject_id predicate object_id as a sentence. "
        "The subject holds, wears, or rides the object. For on, the subject rests on the object. "
        "Use that direction regardless of which candidate appears first. ")
MODES=["original","swap","roles","swap_roles"]


def variants(source,model):
    for code,stage,original,data,meta in controls.requests_for("gold",source,model,{}):
        prefix,raw=original["prompt"].rsplit("Candidates: ",1)
        items=json.loads(raw)
        ids=[q["id"] for q in items]
        if len(items)!=2 or len(set(ids))!=2 or set(ids)!=set(meta["display"]):
            raise ValueError("expected two locked objects")
        for mode in MODES:
            names=ids[::-1] if "swap" in mode else ids
            objects=[dict(items[ids.index(k)],id=i) for i,k in zip(ids,names)]
            display={i:meta["display"][k] for i,k in zip(ids,names)}
            text=prefix+(DIRECT if "roles" in mode else "")+"Candidates: "+packed(objects).decode()
            request=dict(original,prompt=text)
            changed=dict(meta,display=display)
            if mode=="original" and (request!=original or changed!=meta):
                raise ValueError("failed to recreate baseline")
            name=code if mode=="original" else code+"-"+mode
            yield name,stage,request,data,changed,mode


def specs(sources,m):
    for src in sources:
        for code,stage,req,data,meta,mode in variants(src,m):
            yield code+"/"+src["id"],code,stage,src["id"],req,data,meta,mode


def baseline():
    s=controls.checked_snapshot(PARENT)
    if len(s.tasks)!=160 or any(t.get("outcome")!="ok" for t in s.tasks.values()):
        raise ValueError("incomplete baseline")
    for m in "QG":
        for key,_,_,_,req,data,meta,mode in specs(s.config["sources"],m):
            if mode!="original":
                continue
            ref=s.tasks[key]
            if ref["meta"]!=meta or ref["request_sha256"]!=digest([s.fp,req]) or digest(data)!=req["image_sha256"]:
                raise ValueError("baseline input mismatch")
    return s


def config(parent):
    return dict(scope="exploratory locked development pairs only",prefix=DIRECT,additional=MODES[1:],
                code={f.name:sha(f) for f in [Path(__file__),HERE/"run_controls.py",HERE/"graphs.py",
                      HERE/"sg_log.py",HERE/"vision.py",HERE/"run_core.py"]},
                parent=parent.fp,sources=parent.config["sources"],weights=parent.config["weights"])


def infer(folder):
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(folder/"writer.lock"):
        s=baseline()
        cfg=config(s)
        fp=digest(cfg)
        if cfg["weights"]!=check_model_files():
            raise ValueError("different runtime")
        manifest=folder/"manifest.json"
        if manifest.exists():
            if read(manifest)["config"]!=cfg:
                raise ValueError("different inputs")
        else:
            write(manifest,dict(run_id=folder.name,experiment="015-role-diagnostic",config=cfg,
                                config_sha256=fp,created=utc()))
        j=Journal(folder,fp)
        for m in "QG":
            for key,code,stage,ident,_,data,meta,mode in specs(cfg["sources"],m):
                if mode!="original":
                    j.plan(key,code,stage,ident,inputs=[digest(data)],meta=meta)
        print(j.snapshot(),flush=True)
        for m in "QG":
            with monitor(j,m),v.Server(m,folder).running() as server:
                for pos,(key,_,stage,_,req,data,meta,mode) in enumerate(specs(cfg["sources"],m)):
                    if mode=="original":
                        continue
                    j.execute(key,req,lambda path:server.call(path,req,data,stage),cacheable=False)
                    if (pos+1)%40==0:
                        print(m,pos+1,j.snapshot()["outcomes"],flush=True)
        j.snapshot()

def rows_for(s,mode,model,stage):
    gt={r["id"]:r for r in stream_rows(controls.GOLD)}
    result=[]
    for key,code,sc,ident,req,data,meta,which in specs(s.config["sources"],model):
        if which!=mode or sc!=stage:
            continue
        task=s.tasks[key]
        if task["request_sha256"]!=digest([s.fp,req]) or task["meta"]!=meta:
            raise ValueError("inconsistent request")
        src=next(x for x in s.config["sources"] if x["id"]==ident)
        row=controls.gold_row(s,gt[ident],src,code,False)
        subject=gt[ident]["subject"]
        uid,=[n["uid"] for n in src["nodes"] if n["bbox"]==subject["bbox"] and n["label"]==subject["label"]]
        row["subject_first"]=uid==meta["display"]["A" if sc=="P" else "n1"]
        row["edges_first"]=sum(e["subject_id"]==meta["display"]["A" if sc=="P" else "n1"] for e in row["edges"])
        result.append(row)
    if len(result)!=40:
        raise ValueError("need all images")
    return result


def summary(rows):
    def count(items):
        return dict(n=len(items),hits=sum(r["hit"] for r in items),reverse=sum(r["reverse"] for r in items),
                    neither=sum(r["direction"]=="neither" for r in items),edges=sum(r["e"] for r in items),
                    first=sum(r["edges_first"] for r in items),empty=sum(r["normal_empty"] for r in items),
                    issues=sum(bool(r["issues"]) for r in items),states=Counter(r["state"] for r in items))
    return dict(overall=count(rows),subject_first=count([r for r in rows if r["subject_first"]]),
                subject_second=count([r for r in rows if not r["subject_first"]]))


def delta(left,right):
    def keys(row):
        return {graphs.edge_key(e) for e in row["edges"]}
    pairs=[(a,b) for a,b in zip(left,right,strict=True) if a["id"]==b["id"]]
    if len(pairs)!=40:
        raise ValueError("unpaired samples")
    return dict(gain=sum(not a["hit"] and b["hit"] for a,b in pairs),
                loss=sum(a["hit"] and not b["hit"] for a,b in pairs),
                same_nonempty=sum(bool(keys(a)) and keys(a)==keys(b) for a,b in pairs),
                same_empty=sum(a["normal_empty"] and b["normal_empty"] for a,b in pairs),
                reversed_only=sum(bool(keys(a)) and keys(a)!=keys(b) and keys(a)=={(z,y,x) for x,y,z in keys(b)}
                                  for a,b in pairs))


def analyze(folder=None):
    s=baseline()
    if folder:
        snap=controls.ec.Snapshot(folder)
        if snap.config!=config(s) or len(snap.tasks)!=480:
            raise ValueError("unexpected run")
        for row in stream_rows(folder/"artifacts.jsonl"):
            if sha(folder/row["path"])!=row["sha256"]:
                raise ValueError("corrupt trial")
        if any(t["state"]!="finished" for t in snap.tasks.values()):
            raise ValueError("pending trials")
    output=dict(parent=s.fp,diagnostic_only=True,conditions={})
    for m in "QG":
        for stage in "FP":
            key=m+"-"+stage
            rows={mode:rows_for(s if mode=="original" else snap,mode,m,stage)
                  for mode in (MODES if folder else MODES[:1])}
            comp={}
            if folder:
                for a,b in [("original","swap"),("roles","swap_roles"),("original","roles"),("swap","swap_roles")]:
                    comp[a+"->"+b]=delta(rows[a],rows[b])
            counts={mode:summary(rs) for mode,rs in rows.items()}
            output["conditions"][key]=dict(summary=counts,changes=comp,rows=rows)
            for name,r in counts.items():
                print(key,name,*(r["overall"][k] for k in ["hits","reverse","first","edges"]),
                      r["subject_first"]["hits"],r["subject_second"]["hits"],flush=True)
    if folder:
        output["trial"]=snap.fp
        dest=HERE/"measurements"/(folder.name+".json")
        if dest.exists() and read(dest)!=output:
            raise ValueError("changed report")
        if not dest.exists():
            write(dest,output)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["check","run","score"])
    p.add_argument("name",nargs="?",default="direction-v1")
    args=p.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",args.name):
        raise ValueError("name")
    folder=HERE/"diagnostics/direction"/args.name
    if args.stage=="check":
        analyze()
    elif args.stage=="score":
        analyze(folder)
    else:
        folder.mkdir(exist_ok=True,parents=True)
        infer(folder)
        analyze(folder)
