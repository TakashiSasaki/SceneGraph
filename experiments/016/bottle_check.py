"""Paired DINO-region rechecks. Exclude source label/score from the six-way categorization."""
import argparse
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import re
from recognition import HERE,ROOT,Journal,check_model_files,digest,lock,monitor,packed,read,sha,stream_rows,utc,v,write

PARENTS={"box-k2-v1":60,"box-gap-v1":510,"storage-v1":54}
OPTIONS={"category":["bottle","box","hand","electronic_device","other","uncertain"],
         "verify":["yes","no","uncertain"]}
MARGINS={"tight":.05,"context":.75}
TASKS={"category":"What type of object is visible in the given rectangle? Choose one category.",
       "verify":"Is there a clearly visible bottle in the given rectangle? Answer yes or no."}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def registered():
    output=[]
    seen=set()
    for name,count in PARENTS.items():
        folder=HERE/"runs"/name
        meta=read(folder/"manifest.json")
        require(digest(meta["config"])==meta["config_sha256"],"manifest")
        images={s["frame_id"]:s for s in meta["config"]["sources"]}
        require(len(images)==count and not seen.intersection(images),"overlap")
        seen.update(images)
        artifacts={a["path"]:a for a in stream_rows(folder/"artifacts.jsonl")}
        processed=set()
        for r in stream_rows(folder/"predictions.jsonl"):
            if r["condition"] not in ("R2-low","R2-D"):
                continue
            fid=r["frame_id"]
            src=images[fid]
            key=r["condition"],fid
            a=artifacts[r["source_ref"]]
            orig=folder/a["path"]
            require(key not in processed and a["task_id"]==r["task_id"] and r["outcome"]=="ok" and
                   r["run_id"]==name and r["sha256"]==src["sha256"] and r["t_ms"]==src["t_ms"] and
                   sha(orig)==a["sha256"] and read(orig)["result"]["nodes"]==r["nodes"],"wrong source")
            processed.add(key)
            for n in r["nodes"]:
                if n["label"]!="bottle":
                    continue
                require(sha(ROOT/src["path"])==r["sha256"],"changed pixels")
                record=dict(frame_id=fid,clip_id=r["clip_id"],run_id=name,t_ms=src["t_ms"],
                            path=src["path"],image=r["sha256"],original=a["path"],proof=a["sha256"],
                            box=n["bbox"],node=n["id"],score=n["score"],index=n["raw_index"])
                output.append((r["condition"],record))
        require(len(processed)==count*2,"incomplete proposals")
    items=[]
    common={(r["frame_id"],tuple(r["box"]),tuple(r["index"])) for c,r in output if c=="R2-D"}
    require(len(common)==8,"expected eight at the standard threshold")
    for c,r in output:
        if c!="R2-low":
            continue
        uid=digest([r["run_id"],r["frame_id"],r["node"],r["box"]])[:16]
        signature=(r["frame_id"],tuple(r["box"]),tuple(r["index"]))
        items.append(dict(r,id=uid,standard=signature in common))
    require(len(items)==len(set(x["id"] for x in items))==41 and sum(r["standard"] for r in items)==8,"cohort")
    return sorted(items,key=lambda r:r["id"])


def config():
    files=[Path(__file__),HERE/"recognition.py",HERE.parent/"015/vision.py",HERE.parent/"015/sg_log.py",
           HERE.parent/"015/run_core.py"]
    return dict(stage="development",items=registered(),margins=MARGINS,questions=TASKS,choices=OPTIONS,
                code={f.name:sha(f) for f in files},weights=check_model_files())


def request(model,mode,raw,relative):
    box=[round(x*1000) for x in relative]
    order="left, top, right, bottom"
    if model=="G":
        box=[box[i] for i in (1,0,3,2)]
        order="top, left, bottom, right"
    prompt=(f"The target rectangle is {box} in [{order}] on a 0 to 1000 scale relative to this image. "
            +TASKS[mode]+" Judge only the target. If there is not enough visual evidence, choose uncertain.")
    return v.request(model,prompt,raw,v.obj(answer=v.enum(OPTIONS[mode])),max_tokens=64)


def expand(j,items):
    inputs={}
    for r in items:
        raw=(ROOT/r["path"]).read_bytes()
        require(digest(raw)==r["image"],"changed input")
        for view,margin in MARGINS.items():
            picture,rect,boxes=v.crop(raw,[dict(bbox=r["box"])],margin)
            key=digest(picture)
            path=j.folder/"images"/(key+".jpg")
            if not path.exists():
                write(path,picture)
            require(sha(path)==key,"bad crop")
            for model in "QG":
                for mode in OPTIONS:
                    tag="-".join((model,view,mode))
                    tid=tag+"/"+r["id"]
                    req=request(model,mode,picture,boxes[0])
                    j.plan(tid,tag,"recheck",r["id"],inputs=[r["proof"],r["image"],key],
                           meta=dict(source=r["original"],run=r["run_id"],rect=rect,bbox=boxes[0],
                                     view=view,mode=mode,model=model,spec=digest(req)))
                    inputs[tid]=picture,req,mode
    require(len(inputs)==len(j.tasks)==328,"partial design")
    return inputs


def run(folder,steps):
    with ExitStack() as stack:
        if any(s in steps for s in "QG"):
            stack.enter_context(lock(ROOT/".local/scenegraph.gpu.lock"))
        stack.enter_context(lock(folder/"writer.lock"))
        cfg=config()
        fp=digest(cfg)
        path=folder/"manifest.json"
        if not path.exists():
            write(path,dict(run_id=folder.name,config=cfg,config_sha256=fp,created=utc(),experiment="016"))
        require(read(path)["config"]==cfg and read(path)["config_sha256"]==fp,"changed design")
        j=Journal(folder,fp)
        inputs=expand(j,cfg["items"])
        print(j.snapshot(),flush=True)
        for model in steps:
            if model=="prepare":
                continue
            with ExitStack() as phase:
                phase.enter_context(monitor(j,model))
                server=None
                for tid,(image,req,mode) in inputs.items():
                    if req["model"]!=model:
                        continue
                    if server is None and j.tasks[tid]["state"] in ("planned","running"):
                        server=phase.enter_context(v.Server(model,folder).running())
                    def call(dest):
                        obj=server.call(dest,req,image,"recheck")
                        if not obj.get("_outcome") and obj.get("data",{}).get("answer") not in OPTIONS[mode]:
                            obj["_outcome"]="invalid"
                        return obj
                    j.execute(tid,req,call,cacheable=False)
                    if j.seq%20==0:
                        print(tid,j.snapshot()["outcomes"],flush=True)
            print(j.snapshot(),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("steps",choices=("prepare","Q","G"),nargs="+")
    a=p.parse_args()
    require(re.fullmatch("bottle-check-[a-zA-Z0-9-]{1,40}",a.run),"run ID")
    folder=HERE/"runs"/a.run
    folder.mkdir(parents=True,exist_ok=True)
    run(folder,a.steps)
