"""Run image-only development passes. No questions, target classes or inventory files as inputs."""
import argparse
from collections import defaultdict
import os
from pathlib import Path
import re
import sys
from contextlib import nullcontext

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"015"))
from sg_log import ROOT,Journal,lock,sha,digest,stream_rows,write,read,packed,utc
from run_core import check_model_files,monitor
import vision as v
from detector import Detector,iou
from run_detector import _query

VOCAB = [
    "shelf. bookshelf. cabinet. drawer. desk. table. rack. chair. sofa. cart.",
    "box. bin. basket. suitcase. bag. tray. container. bottle. jar. can.",
    "computer. monitor. keyboard. mouse. laptop. cable. phone. remote control. camera. lamp.",
    "book. notebook. paper. document. pen. pencil. scissors. tape. ruler. folder.",
    "cup. glass. bowl. plate. spoon. fork. mug. package. tool. battery.",
]
PRED=["inside","on","part_of","located_in","left_of","next_to","held_by"]
KINDS=["area","furniture","container","item","unknown"]
BASE=["R0-Q","R0-G","R1-Q","R1-G","R2-D","R2-geo","R2-low","R2-cap12"]
REFINE=[p+"-"+m for p in ("R3","R4","R6-noD","R6-withD") for m in "QG"]
CONDITIONS=BASE+REFINE
NAMES=[f"n{k}" for k in range(1,97)]
STRING={"type":"string"}
DESCRIBE=("Describe all visible items, their colors, identifying text, relative locations, and visible "
          "storage relationships in English. Preserve original writing exactly. Do not infer hidden contents.")


def sources(dataset,selection):
    rows=list(stream_rows(HERE/"inputs"/(dataset+".jsonl")))
    by_clip=defaultdict(list)
    for r in rows:
        by_clip[r["clip_id"]].append(r)
    if selection=="pilot":
        rows=([group[len(group)//2] for group in by_clip.values()] if dataset!="synthetic" else
              [group[len(group)//2] for cid,group in by_clip.items() if cid.endswith("_t0")])
    elif selection=="walk":
        rows=[r for group in by_clip.values() for r in group[:3]]
    if not rows or len({r["id"] for r in rows})!=len(rows):
        raise ValueError("invalid or missing manifest")
    for r in rows:
        path=(ROOT/r["path"]).resolve()
        if not path.is_relative_to(ROOT) or sha(path)!=r["sha256"]:
            raise ValueError("missing or changed source "+r["id"])
    return rows


def detector_nodes(predictions,threshold=.30,cap=None):
    candidates=[]
    for qi,p in enumerate(predictions):
        for row in p["rows"]:
            name=row["decoded"]["0.25"].lower().strip().strip(".")
            if name not in [x.strip() for x in p["query"].split(".") if x.strip()] or row["score"]<=threshold:
                continue
            b=[min(1.,max(0.,x/size)) for x,size in zip(row["xyxy"],[p["width"],p["height"]]*2)]
            if b[2]<=b[0] or b[3]<=b[1]:
                continue
            kind=("furniture" if name in ("shelf","bookshelf","cabinet","desk","table","rack","chair","sofa","cart")
                  else "container" if name in ("box","bin","basket","suitcase","bag","tray","container","jar","drawer")
                  else "item")
            candidates.append(dict(label=name,kind=kind,bbox=b,color="",text="",score=row["score"],
                                   raw_index=[qi,row["index"]]))
    candidates.sort(key=lambda n:(-n["score"],n["label"],n["bbox"],n["raw_index"]))
    return merge([("D",candidates)],threshold=.50,limit=cap)


def merge(named,threshold=.8,limit=None):
    out,trace=[],[]
    for origin,nodes in named:
        for i,n in enumerate(nodes):
            overlap,target=max(((iou(n["bbox"],u["bbox"]),u["id"]) for u in out
                                if n["label"].casefold()==u["label"].casefold()),default=(0,None))
            keep=overlap<threshold and (limit is None or len(out)<limit)
            row=dict(origin=origin,old_id=n.get("id",str(i)),kept=keep,iou=overlap,match=target)
            if keep:
                row["new_id"]="n"+str(len(out)+1)
                out.append({**n,"id":row["new_id"],"origin":origin})
            trace.append(row)
    return out,trace


def geometry(nodes):
    def area(b):
        return (b[2]-b[0])*(b[3]-b[1])
    edges=[]
    for n in nodes:
        b=n["bbox"]
        x,y=(b[0]+b[2])/2,(b[1]+b[3])/2
        parents=[u for u in nodes if u["kind"]=="container" and area(u["bbox"])>area(b)
                 and u["bbox"][0]<x<u["bbox"][2] and u["bbox"][1]<y<u["bbox"][3]]
        if parents:
            dest=min(parents,key=lambda u:area(u["bbox"]))
            edges.append(dict(subject_id=n["id"],object_id=dest["id"],predicate="inside",basis="geometry_only"))
    return edges


def graph_request(m,raw,candidates=None):
    fmt="xmin,ymin,xmax,ymax" if m=="Q" else "ymin,xmin,ymax,xmax"
    base=("Inventory visible individual items, storage containers, compartments, and furniture. "
          "Describe each separately, including similar instances. Use compact English labels and colors. "
          "In text copy ONLY legible identifiers, labels, titles or volume numbers exactly, otherwise use an empty string. "
          "Report only directly visible directed edges from the child item to its immediate parent. "
          "Use inside for containment and on for supported items. Never guess contents of closed boxes. "
          "Use different valid IDs. If none are visible return empty arrays. ")
    if candidates is None:
        ids=NAMES
        node=v.obj(id=v.enum(ids),label=STRING,kind=v.enum(KINDS),color=STRING,text=STRING,
                   bbox=dict(type="array",items={"type":"integer"},minItems=4,maxItems=4))
        prompt=base+f"Use consecutive unique IDs n1, n2, ... and integer boxes [{fmt}] scaled to 0..1000."
    else:
        ids=[n["id"] for n in candidates]
        node=v.obj(id=v.enum(ids),label=STRING,kind=v.enum(KINDS),color=STRING,text=STRING)
        shown=[{k:n[k] for k in ("id","label","bbox")} for n in candidates]
        prompt=base+("Verify these candidates only. Omit wrong detections and duplicate instances. "
                     "Keep supplied IDs and correct labels as necessary. Input boxes use xyxy at 0..1. "
                     +packed(shown).decode())
    edge=v.obj(subject_id=v.enum(ids),predicate=v.enum(PRED),object_id=v.enum(ids))
    return v.request(m,prompt,raw,v.obj(nodes=v.arr(node,len(ids)),edges=v.arr(edge,192)))


def decode(m,data,candidates=None):
    boxes={n["id"]:n for n in candidates or []}
    nodes,edges,issues=[],[],[]
    taken=set()
    for n in data["nodes"]:
        key=n["id"]
        if key in taken or not n["label"].strip() or n["kind"] not in KINDS:
            raise ValueError("duplicate id or malformed label")
        if candidates is None:
            b=n["bbox"]
            if key not in NAMES or len(b)!=4 or not all(type(x)==int and 0<=x<=1000 for x in b):
                raise ValueError("invalid box or id")
            x,y,r,s=b if m=="Q" else (b[1],b[0],b[3],b[2])
            if x>=r or y>=s:
                raise ValueError("degenerate bbox")
            b=[v/1000 for v in (x,y,r,s)]
        else:
            b=boxes[key]["bbox"]
        nodes.append({**n,"bbox":b})
        taken.add(key)
    seen=set()
    for e in data["edges"]:
        k=e["subject_id"],e["predicate"],e["object_id"]
        if k[0] not in taken or k[2] not in taken or k[0]==k[2] or k[1] not in PRED or k in seen:
            issues.append(e)
        else:
            edges.append(e)
            seen.add(k)
    return dict(nodes=nodes,edges=edges,issues=issues)


def visual(server,folder,spec,raw,method,candidates=None):
    result=server.call(folder,spec,raw,method)
    if "_outcome" not in result and method!="description":
        try:
            result.update(decode(server.m,result["data"],candidates))
        except (ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
            result.update(_outcome="invalid",error=str(exc))
    return result


def plan(j,rows):
    for r in rows:
        i=r["id"]
        for k,query in enumerate(VOCAB):
            j.plan(f"D/{i}/{k}","R2-D","detection",i,inputs=[r["sha256"]],meta=dict(query=query))
        for c in CONDITIONS:
            parents=[]
            if c.startswith("R2"):
                parents=[f"D/{i}/{k}" for k in range(len(VOCAB))]
            if c in REFINE:
                parents=[p+"/"+i for p in upstream(c)]
            j.plan(c+"/"+i,c,"record",i,parents=parents,inputs=[r["sha256"]])


def upstream(c):
    if c.startswith("R3"):
        return ["R2-D"]
    if c.startswith("R4"):
        return ["R1-"+c[-1],"R2-D"]
    return ["R1-Q","R1-G"]+(["R2-D"] if "withD" in c else [])


def export(j,rows):
    out=[]
    for r in rows:
        for c in CONDITIONS:
            tid=c+"/"+r["id"]
            row=j.tasks[tid]
            if row["state"] in ("planned","running"):
                continue
            result=j.result(tid) or {}
            ref=j.artifacts[row["response_artifact_id"]]["path"] if "response_artifact_id" in row else None
            out.append({**j.base,**{k:r[k] for k in ("id","clip_id","frame_id","time_s","t_ms","sha256")},
                        "condition":c,"task_id":tid,"source_ref":ref,"outcome":row.get("outcome",row["state"]),
                        "nodes":result.get("nodes",[]),"edges":result.get("edges",[]),
                        "text":result.get("text","") if c.startswith("R0") else ""})
    write(j.folder/"predictions.jsonl",b"".join(packed(r)+b"\n" for r in out))
    return j.snapshot()


def process(j,rows,stage):
    if stage=="prepare":
        return
    d=None
    def model():
        nonlocal d
        if d is None:
            d=Detector()
            j.append("model",model="Grounding DINO Tiny",environment=d.environment)
        return d
    choices=[c for c in CONDITIONS if (c.startswith("R2") if stage=="D" else
             (c in (REFINE if stage.startswith("verify") else BASE) and c.endswith("-"+stage[-1])))]
    if not any(j.tasks[c+"/"+r["id"]]["state"] in ("planned","running") for r in rows for c in choices):
        return
    with (nullcontext() if stage=="D" else v.Server(stage[-1],j.folder).running()) as server:
        for r in rows:
            i=r["id"]
            raw=(ROOT/r["path"]).read_bytes()
            if digest(raw)!=r["sha256"]:
                raise ValueError("source changed during run")
            if stage=="D":
                for k,query in enumerate(VOCAB):
                    _query(j,model,f"D/{i}/{k}",raw,query)
            for c in choices:
                tid=c+"/"+i
                if j.tasks[tid]["state"] not in ("planned","running"):
                    continue
                parents=j.tasks[tid]["parent_task_ids"]
                if any(j.tasks[t]["state"] in ("planned","running") for t in parents):
                    raise ValueError("incomplete prerequisites "+tid)
                if any(j.result(t) is None for t in parents):
                    j.skip(tid,"input unavailable")
                    continue
                if stage=="D":
                    kwargs=dict(threshold=.20 if c=="R2-low" else .30,cap=12 if c=="R2-cap12" else None)
                    def post(folder):
                        nodes,trace=detector_nodes([j.result(t) for t in parents],**kwargs)
                        return dict(nodes=nodes,trace=trace,edges=geometry(nodes) if c=="R2-geo" else [])
                    spec=dict(condition=c,**kwargs,inputs=[j.tasks[t]["response_artifact_id"] for t in parents])
                    j.execute(tid,spec,post)
                else:
                    pool=None
                    if parents:
                        pool,trace=merge([(t.split("/")[0],j.result(t)["nodes"]) for t in parents])
                        if not pool:
                            j.execute(tid,dict(no_candidates=True,parents=parents),
                                      lambda f:dict(nodes=[],edges=[],trace=trace),cacheable=False)
                            continue
                    method="description" if c.startswith("R0") else "graph"
                    spec=(v.request(stage[-1],DESCRIBE,raw) if method=="description"
                          else graph_request(stage[-1],raw,pool))
                    if parents:
                        spec.update(source_scope=upstream(c),trace=trace)
                    j.execute(tid,spec,lambda folder:visual(server,folder,spec,raw,method,pool))
                print(tid,j.tasks[tid].get("outcome"),flush=True)
            if len(rows)<100 or (rows.index(r)+1)%25==0:
                export(j,rows)


def run(args):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",args.run):
        raise ValueError("invalid run name")
    folder=HERE/"runs"/args.run
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(folder/"writer.lock"):
        rows=sources(args.dataset,args.selection)
        config=dict(dataset=args.dataset,selection=args.selection,sources=rows,assets=check_model_files(),
                    conditions=CONDITIONS,queries=VOCAB,code={f.name:sha(f) for f in
                       [Path(__file__),*(HERE.parent/"015"/f for f in
                       ("sg_log.py","vision.py","detector.py","run_core.py","run_detector.py"))]})
        fp=digest(config)
        manifest=folder/"manifest.json"
        if manifest.exists():
            if read(manifest)["config_sha256"]!=fp:
                raise ValueError("run changed, choose new run ID")
        else:
            for name,data in (("sources",rows),("conditions",[dict(condition=c) for c in CONDITIONS])):
                write(folder/(name+".jsonl"),b"".join(packed(dict(schema_version=1,run_id=args.run,**r))+b"\n" for r in data))
            write(folder/"recipe"/"recognition.py",Path(__file__).read_bytes())
            write(manifest,dict(schema_version=1,run_id=args.run,experiment="016",split="development",
                                created=utc(),config_sha256=fp,config=config))
        j=Journal(folder,fp)
        plan(j,rows)
        for k,stage in enumerate(args.stages):
            if stage=="D" and k!=len(args.stages)-1:
                raise ValueError("run detector last in this process")
            j.append("checks",stage=stage,event="start",pid=os.getpid(),argv=sys.argv)
            try:
                with monitor(j,stage):
                    process(j,rows,stage)
            except BaseException as exc:
                j.append("checks",stage=stage,event="error",message=str(exc))
                raise
            else:
                j.append("checks",stage=stage,event="end")
            finally:
                print(stage,export(j,rows),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("dataset",choices=["tum","public","synthetic"])
    p.add_argument("selection",choices=["pilot","walk","all"])
    p.add_argument("stages",nargs="+",choices=["prepare","D","Q","G","verifyQ","verifyG"])
    run(p.parse_args())
