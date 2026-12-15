"""Additional 016 development contrasts. Keep exploratory follow-ups separate from the first run."""
from collections import defaultdict
import argparse
import os
import io
from pathlib import Path
import re
import sys
from PIL import Image
import recognition as base
from recognition import HERE,ROOT,Journal,lock,sha,digest,stream_rows,write,read,packed,utc,check_model_files,monitor
from run_detector import _query
import detector_extras as dx
import vision as v
from detector import Detector

VOCAB=tuple(name.strip() for g in base.VOCAB for name in g.split(".") if name.strip())
RETEST=("brief","penalty")
DSET=("R2-single","R2-single-low","R2-single-fixed","R2-single-fixed-low")
def variants(mode):
    if mode=="single":
        return DSET
    if mode=="repeat":
        return [f"{kind}-{m}-{test}" for m in "QG" for kind in ("R0","R1") for test in RETEST]
    if mode=="tile":
        return ["R2-tile","R2-full-tile","R2-full-tile-low"]
    raise ValueError(mode)


def single_output(predictions,threshold,assign):
    trace=[]
    groups=[]
    for word,p in zip(VOCAB,predictions,strict=True):
        if p["query"]!=word+".":
            raise ValueError("query mismatch")
        if assign:
            rows=[]
            for c in p["rows"]:
                trace.append(dict(query=word,index=c["index"],decoded=c["decoded"]["0.25"]))
                rows.append({**c,"decoded":{"0.25":word}})
            p={**p,"rows":rows}
        groups.append(p)
    ns,t=base.detector_nodes(groups,threshold)
    return dict(nodes=ns,edges=[],trace=t,raw_mapping=trace)


def regions(raw):
    im=Image.open(io.BytesIO(raw)).convert("RGB")
    width,height=im.size
    yield 0,[0,0,width,height],raw
    for n,rect in enumerate(dx.tile_rectangles(im.size),1):
        data=io.BytesIO()
        im.crop(rect).save(data,"JPEG",quality=95,subsampling=0)
        yield n,list(rect),data.getvalue()


def tile_output(predictions,condition,rects):
    ns=[]
    w,h=rects[0][2:]
    for k,(a,b,x,y) in enumerate(rects):
        if k==0 and condition=="R2-tile":
            continue
        boxes,_=base.detector_nodes(predictions[k],.20 if condition.endswith("low") else .30)
        mapped=[]
        for n in boxes:
            box=[(v*size+off)/total for v,off,size,total in
               zip(n["bbox"],(a,b,a,b),(x-a,y-b,x-a,y-b),(w,h,w,h))]
            mapped.append({**n,"bbox":box})
        ns.append((str(k),mapped))
    nodes,trace=base.merge(ns)
    return dict(nodes=nodes,edges=[],trace=trace,regions=rects)


def plan(j,rows,mode):
    for r in rows:
        i=r["id"]
        tids=[]
        if mode=="single":
            qs=[(0,w+".") for w in VOCAB]
        elif mode=="tile":
            qs=[(k,g) for k in range(5) for g in base.VOCAB]
        else:
            qs=[]
        for num,(region,q) in enumerate(qs):
            tid=f"d/{i}/{num}"
            j.plan(tid,mode,"query",i,inputs=[r["sha256"]],meta=dict(region=region,query=q))
            tids.append(tid)
        for c in variants(mode):
            j.plan(c+"/"+i,c,"record",i,parents=tids,inputs=[r["sha256"]])


def detect(j,rows,mode):
    model=None
    def get():
        nonlocal model
        if model is None:
            model=Detector()
            j.append("model",model="Grounding DINO Tiny",environment=model.environment)
        return model
    for r in rows:
        i=r["id"]
        raw=(ROOT/r["path"]).read_bytes()
        if digest(raw)!=r["sha256"]:
            raise ValueError(i)
        regions_by_key={0:raw}
        rects=[]
        if mode=="tile":
            for k,rect,img in regions(raw):
                regions_by_key[k]=img
                rects.append(rect)
        parents=j.tasks[variants(mode)[0]+"/"+i]["parent_task_ids"]
        preds=defaultdict(list)
        for t in parents:
            meta=j.tasks[t]["meta"]
            k=meta["region"]
            result=_query(j,get,t,regions_by_key[k],meta["query"],crop=k>0)
            preds[k].append(result)
        for c in variants(mode):
            tid=c+"/"+i
            if any(j.tasks[t].get("outcome")!="ok" for t in parents):
                j.skip(tid,"incomplete detector requests")
                continue
            def post(folder):
                if mode=="tile":
                    return tile_output(preds,c,rects)
                return single_output(preds[0],.20 if c.endswith("low") else .30,"fixed" in c)
            j.execute(tid,dict(condition=c,inputs=[j.tasks[t]["response_artifact_id"] for t in parents]),post)
        print(i,j.snapshot()["outcomes"],flush=True)


def repeat(j,rows):
    for m in "QG":
        todo=[(r,c) for r in rows for c in variants("repeat") if c.split("-")[1]==m
              and j.tasks[c+"/"+r["id"]]["state"] in ("planned","running")]
        if not todo:
            continue
        with v.Server(m,j.folder).running() as server:
            for r,c in todo:
                raw=(ROOT/r["path"]).read_bytes()
                if digest(raw)!=r["sha256"]:
                    raise ValueError(r["id"])
                tid=c+"/"+r["id"]
                method="description" if c.startswith("R0") else "graph"
                req=(v.request(m,base.DESCRIBE,raw) if method=="description" else base.graph_request(m,raw))
                if c.endswith("brief"):
                    req["prompt"]+=" Be concise. Mention each item and each relationship only once."
                else:
                    req["settings"].update(repeat_penalty=1.10,repeat_last_n=128)
                j.execute(tid,req,lambda f:base.visual(server,f,req,raw,method),cacheable=False)
                print(tid,j.tasks[tid]["outcome"],flush=True)
                j.snapshot()

def run(args):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",args.run):
        raise ValueError("bad run")
    folder=HERE/"runs"/args.run
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(folder/"writer.lock"):
        rows=base.sources(args.dataset,args.selection)
        files=[Path(__file__),HERE/"recognition.py",*(HERE.parent/"015"/s for s in
               ("sg_log.py","detector.py","detector_extras.py","run_detector.py","vision.py","run_core.py"))]
        cfg=dict(dataset=args.dataset,selection=args.selection,mode=args.mode,sources=rows,
                 weights=check_model_files(),code={p.name:sha(p) for p in files},vocabulary=VOCAB,
                 conditions=variants(args.mode))
        fp=digest(cfg)
        manifest=folder/"manifest.json"
        if manifest.exists():
            if read(manifest)["config_sha256"]!=fp:
                raise ValueError("changed configuration")
        else:
            for p in files:
                write(folder/"recipe"/p.name,p.read_bytes())
            for name,records in (("sources",rows),("conditions",[dict(condition=c) for c in cfg["conditions"]])):
                write(folder/(name+".jsonl"),b"".join(packed(dict(schema_version=1,run_id=args.run,**r))+b"\n" for r in records))
            write(manifest,dict(schema_version=1,run_id=args.run,experiment="016",split="exploratory",
                                config_sha256=fp,config=cfg,created=utc()))
        j=Journal(folder,fp)
        plan(j,rows,args.mode)
        base.CONDITIONS=cfg["conditions"]
        j.append("checks",stage=args.mode,event="start",pid=os.getpid(),argv=sys.argv)
        try:
            with monitor(j,args.mode):
                if args.mode=="repeat":
                    repeat(j,rows)
                else:
                    detect(j,rows,args.mode)
        except BaseException as exc:
            j.append("checks",stage=args.mode,event="error",message=str(exc))
            raise
        else:
            j.append("checks",stage=args.mode,event="end")
        finally:
            print(base.export(j,rows),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("dataset",choices=["ego","tum","public","synthetic"])
    p.add_argument("selection",choices=["pilot","walk","all"])
    p.add_argument("mode",choices=["single","repeat","tile"])
    run(p.parse_args())
