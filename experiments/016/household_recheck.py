"""Pair full and local views of the same 150 DINO candidates with no source labels in prompts."""
from pathlib import Path
import argparse
from contextlib import ExitStack
import household_search as search
from household_search import HERE,ROOT,PRODUCTS,overlap,read_frames,require,digest,sha,packed,preserve
from recognition import Journal,monitor,lock,read,write,check_model_files,v,utc

NAME="household-recheck-v1"
PARENT="household-oneproduct-v1"
BASE=HERE/"runs"/PARENT
DEST=HERE/"runs"/NAME
CHOICES=[*PRODUCTS,"other","uncertain"]
VIEWS=("whole","crop")
LIMIT=512
THRESH=.7


def partition(nodes):
    clusters=[]
    for n in sorted(nodes,key=lambda x:(-x["score"],x["label"],x["bbox"],x["raw_index"])):
        match=max(((overlap(n["bbox"],c["head"]["bbox"]),-i) for i,c in enumerate(clusters)),default=(0,0))
        if match[0]<THRESH:
            clusters.append(dict(head=n,members=[n["id"]]))
        else:
            clusters[-match[1]]["members"].append(n["id"])
    require(sorted(n["id"] for n in nodes)==sorted(k for c in clusters for k in c["members"]),"missing member")
    return clusters


def samples():
    records=[]
    for r in read_frames("oneproduct","R2-D"):
        require(r["outcome"]=="ok" and r["run_id"]==PARENT,"unexpected upstream")
        for c in partition(r["nodes"]):
            h=c["head"]
            records.append(dict(frame=r["frame_id"],node=h["id"],bbox=h["bbox"],
                      region=r["id"]+"-"+h["id"],members=c["members"],image=r["sha256"],
                      source=r["source_ref"],proof=sha(BASE/r["source_ref"])))
    require(len(records)==len({r["region"] for r in records})==150 and
            sum(len(r["members"]) for r in records)==467,"new proposal set")
    return records


def config():
    files=[Path(__file__),HERE/"recognition.py",HERE/"household_search.py",HERE/"household_run.py",
           HERE.parent/"015/sg_log.py",HERE.parent/"015/vision.py",HERE.parent/"015/run_core.py"]
    return dict(stage="development",parent=PARENT,source=sha(BASE/"manifest.json"),
                vocabulary=CHOICES,views=list(VIEWS),limit=LIMIT,overlap=THRESH,items=samples(),
                weights=check_model_files(),code={p.name:sha(p) for p in files})


def ask(model,picture,box):
    pos=[round(1000*k) for k in box]
    order="left, top, right, bottom"
    if model=="G":
        order="top, left, bottom, right"
        pos=[pos[i] for i in (1,0,3,2)]
    text=(f"Identify the single object inside the rectangle {pos} in [{order}] on a 0 to 1000 scale. "
          "Use its appearance and readable package printing. Choose its most specific catalog name. "
          "If the object is not listed, choose other. If obscured, ambiguous or unreadable, choose uncertain. "
          "Do not identify an object outside the target. Catalog: "+", ".join(PRODUCTS)+".")
    return v.request(model,text,picture,v.obj(answer=v.enum(CHOICES)),max_tokens=LIMIT)


def tasks(cfg):
    inputs={r["frame_id"]:r for r in search.stream_rows(search.INPUT)}
    for rec in cfg["items"]:
        path=ROOT/inputs[rec["frame"]]["path"]
        orig=path.read_bytes()
        require(digest(orig)==rec["image"],"changed source frame")
        for view in VIEWS:
            if view=="whole":
                picture,rect,box=orig,None,rec["bbox"]
            else:
                picture,rect,boxes=v.crop(orig,[dict(bbox=rec["bbox"])],.30)
                box=boxes[0]
            key=digest(picture)
            for model in "QG":
                tag=model+"-"+view
                tid=tag+"/"+rec["region"]
                req=ask(model,picture,box)
                meta=dict(rect=rect,bbox=box,frame=rec["frame"],node=rec["node"],model=model,
                          view=view,spec=digest(req),evidence=rec["source"])
                yield tid,tag,rec["region"],[rec["proof"],rec["image"],key],meta,picture,req


def run(steps):
    DEST.mkdir(parents=True,exist_ok=True)
    with ExitStack() as stack:
        if any(m in steps for m in "QG"):
            stack.enter_context(lock(ROOT/".local/scenegraph.gpu.lock"))
        stack.enter_context(lock(DEST/"writer.lock"))
        cfg=config()
        fp=digest(cfg)
        path=DEST/"manifest.json"
        if not path.exists():
            write(path,dict(run_id=NAME,config=cfg,config_sha256=fp,created=utc(),experiment="016"))
        require(read(path)["config"]==cfg and read(path)["config_sha256"]==fp,"changed design")
        j=Journal(DEST,fp)
        batch={}
        for tid,tag,region,inp,meta,picture,req in tasks(cfg):
            j.plan(tid,tag,"recheck",region,inputs=inp,meta=meta)
            if meta["view"]=="crop":
                preserve(DEST/"images"/(inp[-1]+".jpg"),picture)
            batch[tid]=picture,req
        require(len(batch)==len(j.tasks)==600,"incomplete task ledger")
        print(j.snapshot(),flush=True)
        for model in steps:
            if model=="prepare":
                continue
            with ExitStack() as phase:
                phase.enter_context(monitor(j,model))
                server=None
                for tid,(image,req) in batch.items():
                    if req["model"]!=model:
                        continue
                    if server is None and j.tasks[tid]["state"] in ("planned","running"):
                        server=phase.enter_context(v.Server(model,DEST).running())
                    def call(dest):
                        response=server.call(dest,req,image,"recheck")
                        if not response.get("_outcome") and response.get("data",{}).get("answer") not in CHOICES:
                            response["_outcome"]="invalid"
                        return response
                    j.execute(tid,req,call,cacheable=False)
                    if j.seq%20==0:
                        print(tid,j.snapshot()["outcomes"],flush=True)
            print(j.snapshot(),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("steps",nargs="+",choices=["prepare","Q","G"])
    run(p.parse_args().steps)
