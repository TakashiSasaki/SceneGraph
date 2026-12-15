"""Read-only I5/I6 query experiments. No model, detector, GPU or server is started on import."""
import argparse
from collections import Counter,defaultdict
from copy import deepcopy
import io
import json
import os
import sys
from pathlib import Path
import re

from PIL import Image
import bridge
import frames
from history import index_frames,parsed,norm
from model_inputs import HERE,ROOT,DATASETS
from evaluate import iou
import recognition as base
from recognition import Journal,lock,sha,digest,read,write,packed,utc,stream_rows,v

METHODS=("I5-Q","I5-G","I6-D-Q","I6-D-G","I6-Q","I6-G")
BASELINES=("R2-D","R2-low","R2-geo","R2-cap12")
BOX=dict(type="array",items={"type":"integer"},minItems=4,maxItems=4)
STR={"type":"string"}
CAP=24
PROGRAM=[Path(__file__),*(HERE/(n+".py") for n in ("bridge","frames","history","evaluate",
         "model_inputs","recognition")),*(HERE.parent/"015"/(n+".py") for n in
         ("sg_log","vision","detector","run_core","run_detector"))]


def folder(name):
    if not re.fullmatch("[a-zA-Z0-9_-]{1,60}",name):
        raise ValueError("Unsafe run name")
    return HERE/"runs"/name


def snapshot(path):
    return list(stream_rows(path))


def artifacts(run):
    return {a["path"]:a for a in stream_rows(run/"artifacts.jsonl") if a["kind"]=="response"}


def source_record(run,registry,r):
    if not r.get("source_ref"):
        if bridge.usable(r):
            raise ValueError("Missing successful upstream evidence")
        return dict(source_ref=None,outcome=r["outcome"])
    ref=r["source_ref"]
    a=registry[ref]
    file=(run/ref).resolve()
    if (a["task_id"]!=r["task_id"] or not file.is_relative_to(run.resolve())
            or sha(file)!=a["sha256"]):
        raise ValueError("Upstream source mismatch")
    raw=read(file)
    result=raw.get("result") or {}
    if (raw["outcome"]!=r["outcome"] or
            bridge.usable(r) and (result["nodes"]!=r["nodes"] or result["edges"]!=r["edges"])):
        raise ValueError("Upstream export differs from the response")
    return dict(source_ref=ref,sha256=a["sha256"],outcome=r["outcome"],artifact_id=a["artifact_id"])


def prefix_rows(rows,clip,t):
    """Recalculate K2 *on* the prefix. Never use the full-clip percentile, flags or prior tracks."""
    inside=[deepcopy(r) for r in rows if r["t_ms"]<=t]
    if not inside or any(r["clip_id"]!=clip["clip_id"] or r["number"]!=i
                         or i and inside[i-1]["t_ms"]>r["t_ms"] for i,r in enumerate(inside)):
        raise ValueError("Missing or unordered prefix frames")
    for r in inside:
        r["through_ms"]=t
        for key in ("selected","anchor","k4_order","change_top10","trigger"):
            r.pop(key,None)
    frames.select(inside,clip,{})
    return inside


def baseline(run_name,dataset,prefix,question,condition):
    """Rebuild I4 for the question from independent per-image rows only."""
    run=folder(run_name)
    manifest=read(run/"manifest.json")
    if manifest["config"]["dataset"]!=dataset or digest(manifest["config"])!=manifest["config_sha256"]:
        raise ValueError("Unexpected upstream dataset or manifest")
    if condition not in BASELINES:
        raise ValueError("Use frame-independent DINO outputs")
    wanted={r["frame_id"]:r for r in prefix if "K2" in r["selected"]}
    registry=artifacts(run)
    avail={s["frame_id"]:s for s in manifest["config"]["sources"] if s["frame_id"] in wanted}
    predictions={}
    refs={}
    for r in stream_rows(run/"predictions.jsonl"):
        fid=r["frame_id"]
        if r["condition"]!=condition or fid not in wanted:
            continue
        f=wanted[fid]
        if (fid in predictions or r["run_id"]!=run_name or r["clip_id"]!=question["segment"]
                or r["t_ms"]!=f["t_ms"] or r["t_ms"]>question["at_ms"]):
            raise ValueError("Duplicate, incorrect or future prediction")
        src=avail[fid]
        image=(ROOT/src["path"]).resolve()
        if (not image.is_relative_to(ROOT) or r["sha256"]!=src["sha256"] or
                sha(image)!=src["sha256"] or src["id"]!=r["id"] or
                r["task_id"]!=condition+"/"+r["id"]):
            raise ValueError("Upstream input changed")
        with Image.open(image) as im:
            if digest(im.convert("RGB").tobytes())!=f["rgb_sha256"]:
                raise ValueError("Prediction was made on another image")
        refs[fid]=source_record(run,registry,r)
        predictions[fid]=r
    missing=set(wanted)-set(predictions)
    if missing:
        raise ValueError("Missing DINO rows for recomputed prefix K2, for example "+
                         str(sorted(missing)[:5])+". Provide that prefix run or use I6 without --source.")
    events,links,issues=bridge.convert(list(wanted.values()),predictions,"features")
    idx=index_frames(prefix,events,"K2")
    answer=bridge.answer(idx,question,4)
    for item in answer["ranked"]:
        for evidence in item["links"]:
            if evidence["t_ms"]>question["at_ms"] or evidence["frame_id"] not in wanted:
                raise ValueError("Future or extraneous I4 evidence")
    return dict(run=run_name,condition=condition,index_id=idx["index_id"],result=answer,
                sources=refs,issues=issues,failed_frames=[k for k,x in predictions.items()
                                                        if not bridge.usable(x)])


def plan_question(question,prefix,methods,before=None):
    """All lists are query specific. Empty top-3 produces a visible I5 abstention."""
    if not re.fullmatch("[a-zA-Z0-9_-]+",question["query_id"]):
        raise ValueError("Bad question ID")
    if any(f["t_ms"]>question["at_ms"] or f["clip_id"]!=question["segment"] for f in prefix):
        raise ValueError("Out-of-scope frame in prefix")
    if any(k.startswith("I5") for k in methods) and before is None:
        raise ValueError("I5 needs an indexed source")
    slot=parsed(question)
    key=next((t for t in bridge.LEXICON if norm(t)==slot["target"]),None)
    if key is None or slot["mode"]!="last":
        raise ValueError("This development CLI accepts the ten frozen last-seen probes only")
    aliases=list(dict.fromkeys(a for a in bridge.LEXICON[key] if re.fullmatch("[a-z ]+",a)))
    if not aliases:
        raise ValueError("No English search alias")
    anchors=[]
    by_id={r["frame_id"]:r for r in prefix}
    if before is not None:
        for rank,item in enumerate(before["result"]["ranked"][:3],1):
            ev=item["links"][0]
            if ev["frame_id"] not in by_id or by_id[ev["frame_id"]]["t_ms"]!=ev["t_ms"]:
                raise ValueError("Invalid I4 anchor")
            anchors.append(dict(rank=rank,entity_id=item["entity_id"],t_ms=ev["t_ms"],bbox=ev["bbox"],
                       frame_id=ev["frame_id"],start=max(0,ev["t_ms"]-3000),
                       stop=min(question["at_ms"],ev["t_ms"]+3000)))
    ids=[f["frame_id"] for f in prefix]
    window=[f["frame_id"] for f in prefix if any(a["start"]<=f["t_ms"]<=a["stop"] for a in anchors)]
    return dict(question=question,aliases=aliases,target=key,before=before,anchors=anchors,
                full=ids,windows=window)


def scope(q,method):
    return q["windows"] if method.startswith("I5") else q["full"]


def tasks(q,methods):
    primary=["D"] if any(m.startswith("I6-D-") for m in methods) else []
    for method in primary+list(methods):
        for fid in scope(q,method):
            yield method,fid


def tid(q,method,fid):
    return "/".join((method,q["question"]["query_id"],fid))


def register(j,cfg):
    for q in cfg["plans"]:
        seed=q["before"]
        qid=q["question"]["query_id"]
        inputs=[v["artifact_id"] for v in seed["sources"].values() if v.get("artifact_id")] if seed else []
        ref="probe/"+qid
        j.plan(ref,"probe","query",qid,inputs=[digest(q)],meta={"deadline_ms":q["question"]["at_ms"]})
        j.execute(ref,dict(question=q["question"],aliases=q["aliases"]),lambda _:dict(
                  question=q["question"],aliases=q["aliases"]),cacheable=False)
        if seed:
            j.plan("I4/"+qid,"I4","pre_search",qid,parents=[ref],inputs=inputs)
            j.execute("I4/"+qid,dict(index_id=seed["index_id"],refs=seed["sources"]),
                      lambda _:dict(before=seed,anchors=q["anchors"]),cacheable=False)
        for method,fid in tasks(q,cfg["methods"]):
            parents=[ref]
            if method.startswith("I5"):
                parents.append("I4/"+qid)
            elif method.startswith("I6-D-"):
                parents.append(tid(q,"D",fid))
            j.plan(tid(q,method,fid),method,"detector" if method=="D" else "question_frame",
                   fid,parents=parents,inputs=[cfg["frames"][fid]["rgb_sha256"]],
                   meta=dict(query_id=qid,deadline_ms=q["question"]["at_ms"]))


def d_candidates(pred,threshold):
    out=[]
    for row in sorted(pred["rows"],key=lambda r:(-r["score"],r["index"])):
        if row["score"]<=threshold:
            continue
        box=[max(0.,min(1.,x/n)) for x,n in zip(row["xyxy"],[pred["width"],pred["height"]]*2)]
        if box[2]<=box[0] or box[3]<=box[1]:
            continue
        if any(iou(o["bbox"],box)>=.8 for o in out):
            continue
        out.append(dict(id="d"+str(row["index"]),bbox=box,score=row["score"],decoded=row["decoded"]))
    return out


def make_request(model,q,raw,candidates):
    order="xmin,ymin,xmax,ymax" if model=="Q" else "ymin,xmin,ymax,xmax"
    prompt=("Question: "+q["question"]["text"]+". Target aliases: "+packed(q["aliases"]).decode()+
         ". Examine only this frame. Report every directly visible matching instance. Never assume hidden "
         "contents or identity from a container. Return an empty items list if none. "
         "Use exact visible identifying text only. Describe its immediate visible location and parent only "
         "when directly supported. If unsure leave parent blank, predicate unknown and parent_bbox [0,0,0,0]. "
         "Coordinates are integer ["+order+"] on 0..1000. Do not repeat entries.")
    fields=dict(label=STR,text=STR,color=STR,location=STR,parent=STR,
                predicate=v.enum(["inside","on","part_of","located_in","unknown"]),parent_bbox=BOX)
    if candidates is not None:
        prompt+=(" Verify only these candidate IDs, retaining only true target matches. "
                 "Proposed boxes are normalized xyxy in 0..1. "+
                 packed([{k:n[k] for k in ("id","bbox")} for n in candidates]).decode())
        fields["id"]=v.enum([n["id"] for n in candidates])
    else:
        fields["bbox"]=BOX
    return v.request(model,prompt,raw,v.obj(items=v.arr(v.obj(**fields),CAP),
                                            more={"type":"boolean"}))


def box(model,xy):
    if len(xy)!=4 or any(type(x)!=int or x<0 or x>1000 for x in xy):
        raise ValueError("Invalid box values")
    l,t,r,b=xy if model=="Q" else (xy[1],xy[0],xy[3],xy[2])
    if not l<r or not t<b:
        raise ValueError("Degenerate box")
    return [x/1000 for x in (l,t,r,b)]


def decode_answer(data,model,candidates):
    seen=set()
    items=[]
    allowed={n["id"]:n for n in candidates or []}
    if not isinstance(data["items"],list) or len(data["items"])>CAP or type(data["more"])!=bool:
        raise ValueError("Invalid item list")
    for i,item in enumerate(data["items"]):
        if not all(isinstance(item[k],str) for k in ("label","text","color","location","parent","predicate")):
            raise ValueError("Malformed text")
        if not item["label"].strip():
            raise ValueError("Empty label")
        parent=item["parent"].strip()
        if parent:
            if item["predicate"] not in ("inside","on","part_of","located_in"):
                raise ValueError("Unknown parent relation")
            parent_box=box(model,item["parent_bbox"])
        elif item["predicate"]!="unknown" or item["parent_bbox"]!=[0,0,0,0]:
            raise ValueError("Unsupported relation")
        else:
            parent_box=None
        if candidates is None:
            ident="x"+str(i+1)
            loc=box(model,item["bbox"])
        else:
            ident=item["id"]
            loc=allowed[ident]["bbox"]
        if ident in seen:
            raise ValueError("Duplicate match")
        seen.add(ident)
        items.append(dict(item,id=ident,bbox=loc,parent_bbox=parent_box))
    return dict(observations=items,overflow=data["more"] or len(items)==CAP)

def detector_request(j,cfg,q,f,raw,get):
    key=tid(q,"D",f["frame_id"])
    query=". ".join(q["aliases"])+"."
    req=dict(model="Grounding DINO Tiny",frame_id=f["frame_id"],image_sha256=digest(raw),
             question=q["question"],query=query,threshold=cfg["box"])
    def run(path):
        pred=get().predict(raw,query,path/"raw.npz")
        if (pred["query"]!=query or pred["image_sha256"]!=req["image_sha256"] or
                [pred["width"],pred["height"]]!=f["size"] or sha(path/"raw.npz")!=pred["raw_sha256"]):
            raise ValueError("Detector output alignment failed")
        return dict(pred,candidates=d_candidates(pred,cfg["box"]))
    return j.execute(key,req,run,cacheable=False)


def verify_request(j,q,method,f,raw,server):
    key=tid(q,method,f["frame_id"])
    model=method[-1]
    candidates=None
    extra=0
    if method.startswith("I6-D-"):
        k=tid(q,"D",f["frame_id"])
        if j.tasks[k]["state"] in ("planned","running"):
            raise ValueError("Finish D before verification")
        result=j.result(k)
        if result is None:
            j.skip(key,"DINO request unavailable")
            return
        candidates=result["candidates"][:CAP]
        extra=len(result["candidates"])-len(candidates)
        if not candidates:
            j.execute(key,dict(frame=f["frame_id"],question=q["question"],detector=k,no_candidates=True),
                      lambda _:dict(observations=[],no_candidates=True,overflow=False),cacheable=False)
            return
    req=make_request(model,q,raw,candidates)
    req.update(question=q["question"],method=method,candidate_omissions=extra,frame_id=f["frame_id"])
    def run(path):
        val=server().call(path,req,raw,"question")
        if "_outcome" not in val:
            try:
                decoded=decode_answer(val["data"],model,candidates)
                val.update(decoded)
                val["overflow"]|=bool(extra)
            except (KeyError,ValueError,IndexError,AttributeError,TypeError) as exc:
                val.update(_outcome="invalid",error=str(exc))
        return val
    return j.execute(key,req,run,cacheable=False)


def chronological(plan,cfg):
    """Decode the registered source at native size. No inference input depends on later pixels."""
    manifest=DATASETS[cfg["dataset"]][0]
    clip=cfg["clip"]
    if frames.digest(manifest)!=cfg["sources_sha256"]:
        raise ValueError("Source metadata changed")
    records=cfg["frames"]
    by_number={f["number"]:f for f in records.values()}
    if not plan:
        return
    last=max(records[fid]["t_ms"] for fid in plan)
    for n,t,im,meta in frames.decode(manifest.parent,clip,last):
        f=by_number.get(n)
        if f is None:
            raise ValueError("Missing frame")
        if f["frame_id"] not in plan:
            continue
        if (t!=f["t_ms"] or tuple(f["size"])!=im.size or digest(im.tobytes())!=f["rgb_sha256"]
                or meta["pts"]!=f["pts"] or meta["time_base"]!=f["time_base"]):
            raise ValueError("Cannot reproduce evidence from original video")
        buf=io.BytesIO()
        im.save(buf,format="PNG",compress_level=1)
        yield f,buf.getvalue()


def stage_jobs(j,cfg,stage,limit):
    work=defaultdict(list)
    count=0
    for q in cfg["plans"]:
        for method,fid in tasks(q,cfg["methods"]):
            if (method if method=="D" else method[-1])!=stage:
                continue
            t=j.tasks[tid(q,method,fid)]
            if t["state"] not in ("planned","running"):
                continue
            f=cfg["frames"][fid]
            if f["t_ms"]>q["question"]["at_ms"] or f["clip_id"]!=q["question"]["segment"]:
                raise ValueError("Attempt to read out-of-scope evidence")
            if method.startswith("I6-D-") and j.tasks[tid(q,"D",fid)]["state"] in ("planned","running"):
                raise ValueError("D still has pending frame requests")
            work[fid].append((q,method))
            count+=1
            if limit and count>=limit:
                return work
    return work


def dispatch(j,cfg,work,iterator,detector,server):
    seen=set()
    for f,raw in iterator:
        fid=f["frame_id"]
        if fid not in work or fid in seen or f!=cfg["frames"][fid]:
            raise ValueError("Unexpected frame")
        seen.add(fid)
        for q,method in work[fid]:
            if fid not in scope(q,method) or f["t_ms"]>q["question"]["at_ms"]:
                raise ValueError("Out-of-scope question evidence")
            if method=="D":
                detector_request(j,cfg,q,f,raw,detector)
            else:
                verify_request(j,q,method,f,raw,server)
        if len(seen)%25==0:
            print("Frames",len(seen),"/",len(work),j.snapshot()["outcomes"],flush=True)
    if set(work)!=seen:
        raise ValueError("Incomplete decode")


def rank(entries):
    """One-to-one consecutive overlap hints. Abstain from declaring a physical identity."""
    tracks=[]
    for x in entries:
        candidates=[]
        for i,track in enumerate(tracks):
            prev=track[-1]
            if not (0<x["t_ms"]-prev["t_ms"]<=1500):
                continue
            if any(prev[k] and x[k] and norm(prev[k])!=norm(x[k]) for k in ("text","parent","predicate")):
                continue
            overlap=iou(x["bbox"],prev["bbox"])
            if overlap>=.50:
                candidates.append((-overlap,i))
        if candidates:
            tracks[min(candidates)[1]].append(x)
        else:
            tracks.append([x])
    ranked=[dict(last=t[-1],first_ms=t[0]["t_ms"],sightings=len(t),evidence=t) for t in tracks]
    return sorted(ranked,key=lambda z:(-z["last"]["t_ms"],-z["sightings"],
                                       z["last"]["frame_id"],z["last"]["id"]))


def result(j,cfg,q,method):
    observations=[]
    scope_ids=scope(q,method)
    counts=Counter()
    bad=[]
    runtime_s=0.
    for fid in scope_ids:
        key=tid(q,method,fid)
        row=j.tasks[key]
        if row["state"] in ("planned","running"):
            return None
        x=j.result(key)
        if x is None:
            bad.append(key)
            counts[row.get("outcome",row["state"])]+=1
            continue
        ref=j.artifacts[row["response_artifact_id"]]
        runtime_s+=read(j.folder/ref["path"]).get("duration_s") or 0.
        counts["no_dino_candidates" if x.get("no_candidates") else "vlm_frames"]+=1
        if x["overflow"]:
            counts["limited"]+=1
            bad.append(key)
        for item in x["observations"]:
            f=cfg["frames"][fid]
            if f["t_ms"]>q["question"]["at_ms"]:
                raise ValueError("Future observation")
            observations.append(dict(item,frame_id=fid,t_ms=f["t_ms"],pts=f["pts"],time_base=f["time_base"],
                                     task_id=key,source_ref=ref["path"],sha256=ref["sha256"]))
    if method.startswith("I6-D-"):
        for fid in scope_ids:
            row=j.tasks[tid(q,"D",fid)]
            counts["dino_frames"]+=1
            if row.get("response_artifact_id"):
                runtime_s+=read(j.folder/j.artifacts[row["response_artifact_id"]]["path"]).get("duration_s") or 0.
    ranked=rank(observations)
    initial=q.get("before")
    missing=initial["failed_frames"] if initial and method.startswith("I5") else []
    if bad or missing:
        state="incomplete"
    elif not scope_ids:
        state="no_seed"
    elif not ranked:
        state="unknown"
    elif len(ranked)>1 and ranked[0]["last"]["t_ms"]==ranked[1]["last"]["t_ms"]:
        state="ambiguous"
    else:
        state="candidate"
    return dict(run_id=j.folder.name,question=q["question"],method=method,state=state,scope_frames=len(scope_ids),
                counts=counts,failed_or_limited=bad,failed_seed_frames=missing,
                selected_attempt_seconds=runtime_s,before_index_id=initial["index_id"] if initial else None,
                anchors=q["anchors"] if method.startswith("I5") else [],ranked=ranked,
                order="last direct observation descending, sightings descending, stable ID",
                limitation="Unreviewed observations and local tracks, no physical identity or absence verdict.")


def export(j,cfg):
    values=[]
    status=[]
    for q in cfg["plans"]:
        for method in cfg["methods"]:
            output=result(j,cfg,q,method)
            count=sum(j.tasks[tid(q,method,fid)]["state"] in ("planned","running") for fid in scope(q,method))
            status.append(dict(query_id=q["question"]["query_id"],method=method,
                               expected=len(scope(q,method)),pending=count,state=output["state"] if output else "pending"))
            if output is not None:
                values.append(output)
    if values:
        write(j.folder/"answers.jsonl",b"".join(packed(o)+b"\n" for o in values))
    info=dict(expected=len(status),exported=len(values),states=dict(Counter(v["state"] for v in status)),
              questions=status)
    write(j.folder/"answer_status.json",info)
    print(j.snapshot(),info["states"],flush=True)
    return info


def recipes():
    return {p.name:sha(p) for p in PROGRAM}


def register_run(path,cfg):
    if path.exists():
        raise FileExistsError("Choose another run name")
    path.mkdir(parents=True,exist_ok=False)
    meta=dict(schema_version=1,run_id=path.name)
    for p in PROGRAM:
        write(path/"recipe"/p.name,p.read_bytes())
    for file,items in (
           ("conditions",[dict(condition=m) for m in cfg["methods"]]),
           ("requests",[dict(query_id=q["question"]["query_id"],method=m,planned_frames=len(scope(q,m)),
                            state="planned") for q in cfg["plans"] for m in cfg["methods"]]),
           ("before",[dict(question=q["question"],baseline=q["before"],anchors=q["anchors"])
                      for q in cfg["plans"]])):
        write(path/(file+".jsonl"),b"".join(packed(dict(**meta,**v))+b"\n" for v in items))
    write(path/"manifest.json",dict(**meta,experiment="016",program="requery",created=utc(),
          split="mock" if cfg["mock"] else "exploratory",config=cfg,config_sha256=digest(cfg)))
    with lock(path/"writer.lock"):
        j=Journal(path,digest(cfg))
        register(j,cfg)
        export(j,cfg)

def configure(a):
    if len(set(a.methods))!=len(a.methods):
        raise ValueError("Duplicate condition")
    manifest,records=DATASETS[a.dataset]
    source_hash=frames.digest(manifest)
    clip,=[c for c in frames.load(manifest)["clips"] if c["clip_id"]==a.clip]
    if clip["kind"]!="video" or clip["offset_ms"]!=0:
        raise ValueError("This development version supports an independent clip clock only")
    if not re.fullmatch("[a-zA-Z0-9_-]+",a.clip):
        raise ValueError("Unsafe clip name")
    rows=[r for r in frames.lines(records) if r["clip_id"]==a.clip]
    if not rows or any(r["sources_sha256"]!=source_hash for r in rows):
        raise ValueError("Changed source catalog")
    questions=HERE/f"queries/{a.dataset}.jsonl"
    qs=[q for q in frames.lines(questions) if q["segment"]==a.clip]
    if a.questions:
        ids=[a.clip+"-"+key if re.fullmatch("q[0-9]{2}",key) else key for key in a.questions]
        qs=[q for q in qs if q["query_id"] in ids]
        if {q["query_id"] for q in qs}!=set(ids) or len(qs)!=len(ids):
            raise ValueError("Unknown or duplicate question")
    if not qs or len(set(q["query_id"] for q in qs))!=len(qs):
        raise ValueError("Expected nonempty, unique question IDs")
    plans=[]
    source={}
    for prompt in qs:
        cutoff=prompt["at_ms"] if a.through_ms is None else a.through_ms
        if not 0<=cutoff<=prompt["at_ms"] or cutoff>rows[-1]["t_ms"]:
            raise ValueError("Invalid deadline")
        question=dict(prompt,at_ms=cutoff)
        data=prefix_rows(rows,clip,cutoff)
        before=baseline(a.source,a.dataset,data,question,a.baseline) if a.source else None
        plans.append(plan_question(question,data,a.methods,before))
        for f in data:
            source[f["frame_id"]]={k:f[k] for k in ("frame_id","number","clip_id","t_ms","size","pts",
                                                   "time_base","rgb_sha256")}
    return dict(dataset=a.dataset,clip=clip,sources_sha256=source_hash,question_catalog=sha(questions),
                plans=plans,frames=source,methods=a.methods,box=a.box,code=recipes(),mock=False)


def check_stage(path,check_weights):
    manifest=read(path/"manifest.json")
    cfg=manifest["config"]
    if (manifest.get("program")!="requery" or manifest["run_id"]!=path.name or
            digest(cfg)!=manifest["config_sha256"] or manifest["split"]!="exploratory" or cfg["mock"]):
        raise ValueError("Wrong run, changed settings, or mock data")
    if cfg["code"]!=recipes() or check_weights and cfg["weights"]!=base.check_model_files():
        raise ValueError("Changed code or assets")
    return cfg


def execute(a):
    path=folder(a.run)
    if a.stage=="prepare":
        if path.exists():
            raise FileExistsError(path)
        cfg=configure(a)
        if a.dry_run:
            print(json.dumps([dict(query=q["question"]["query_id"],
                            through_ms=q["question"]["at_ms"],anchors=len(q["anchors"]),
                            planned_frame_tasks=dict(Counter(m for m,_ in tasks(q,cfg["methods"]))))
                            for q in cfg["plans"]],indent=2))
            return
        cfg.update(weights=base.check_model_files())
        register_run(path,cfg)
        return
    if a.stage=="status":
        print(read(path/"answer_status.json"))
        return
    if a.budget is not None and a.budget<1:
        raise ValueError("Use a positive task budget")
    cfg=check_stage(path,True)
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(path/"writer.lock"):
        j=Journal(path,digest(cfg))
        register(j,cfg)
        work=stage_jobs(j,cfg,a.stage,a.budget)
        if not work:
            export(j,cfg)
            return
        from contextlib import ExitStack
        j.append("checks",stage=a.stage,event="start",pid=os.getpid(),argv=sys.argv)
        try:
            with ExitStack() as contexts:
                contexts.enter_context(base.monitor(j,a.stage))
                model=None
                endpoint=None
                def detector():
                    nonlocal model
                    if a.stage!="D":
                        raise ValueError("Detector requested in VLM pass")
                    if model is None:
                        model=base.Detector()
                        j.append("model",model="Grounding DINO Tiny",environment=model.environment)
                    return model
                def server():
                    nonlocal endpoint
                    if a.stage not in ("Q","G"):
                        raise ValueError("VLM requested in detector pass")
                    if endpoint is None:
                        endpoint=contexts.enter_context(v.Server(a.stage,path).running())
                    return endpoint
                dispatch(j,cfg,work,chronological(work,cfg),detector,server)
        except BaseException as exc:
            j.append("checks",stage=a.stage,event="error",message=str(exc))
            raise
        else:
            j.append("checks",stage=a.stage,event="end")
        finally:
            export(j,cfg)


def cli():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="stage",required=True)
    p=sub.add_parser("prepare")
    p.add_argument("run")
    p.add_argument("dataset",choices=("ego","tum"))
    p.add_argument("clip")
    p.add_argument("--questions",nargs="+",help="q03, q01 q02, or full IDs. Default all ten")
    p.add_argument("--source",help="Existing per-frame DINO run for I4 / I5")
    p.add_argument("--baseline",choices=BASELINES,default="R2-low")
    p.add_argument("--methods",choices=METHODS,nargs="+",default=list(METHODS))
    p.add_argument("--through-ms",type=int)
    p.add_argument("--dry-run",action="store_true",help="Only print the CPU plan, no model or run writes")
    p.add_argument("--box",type=float,choices=[.20,.30],default=.20)
    for stage in ("D","Q","G"):
        cmd=sub.add_parser(stage)
        cmd.add_argument("run")
        cmd.add_argument("--budget",type=int,help="Process at most this many pending frame tasks")
    sub.add_parser("status").add_argument("run")
    execute(parser.parse_args())


if __name__=="__main__":
    cli()
