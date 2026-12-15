"""Controlled comparison of temporal evidence, with and without DINO candidates."""
import argparse
import base64
from collections import defaultdict,Counter
import gzip
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont
import detect as d
from detect import base,replay,ROOT,HERE,MEDIA,ROI,packed,read,sha,digest,put,stream_rows,r,lock

PLAN=HERE/"ACTIONS.md"
VERSIONS=[Path(__file__),PLAN,*(p for p in d.RECIPE if p.name!="PLAN.md")]
WORDS=["book","pen","bottle","bag","box"]
ACTIONS=["in","out","pretend"]
PARENTS=["bag","box"]
PROMPT="""Read a time sequence of 8 views in row-major order, 0 to 7. It shows the same scene over time, not 8 collections.
Record each distinct interaction involving a book, pen, bottle or bag and a bag (including backpack) or box.
in = actually put the item into the container. out = remove the item from the container. pretend = make a gesture of putting it in but do not deposit it.
Report an interaction once only when its midpoint falls in views 1 to 6. Views 0 and 7 are context. Choose a single central view (1-6) as evidence. Give the center of the container in that view, x then y from 0 to 1000 over its content before padding, left to right and top to bottom. Do not use coordinates of the entire grid.
Do not count standing close, passing in front, touching, opening, or holding an item as a deposit. Ignore unrelated items. If not supported by the views return an empty events array. Sort events by view."""
AUGMENT="""
Fallible detector observations for a subset of the views are supplied below as hints. Names may be wrong and objects may be missing. Coordinates per view are [left,top,right,bottom] from 0 to 1000. These are not actions or certain facts.
"""
NUMBER=dict(type="integer",minimum=0,maximum=1000)
SCHEMA=r.v.obj(events=r.v.arr(r.v.obj(action=r.v.enum(ACTIONS),item=r.v.enum(WORDS[:-1]),
               container=r.v.enum(PARENTS),view=dict(type="integer",minimum=1,maximum=6),x=NUMBER,y=NUMBER),6))
CAND=HERE/"predictions/candidates.jsonl.gz"


def grid(views):
    b=Image.new("RGB",(4*384,2*306),(23,23,23))
    draw=ImageDraw.Draw(b)
    for i,im in enumerate(views):
        im=im.copy()
        im.thumbnail((384,282),Image.Resampling.LANCZOS)
        x,y=(i%4)*384,(i//4)*306
        draw.text((x+6,y),str(i),fill="white",font=ImageFont.load_default(size=21))
        b.paste(im,(x+(384-im.width)//2,y+24+(282-im.height)//2))
    return jpeg(b)


def jpeg(b):
    f=io.BytesIO()
    b.save(f,format="JPEG",quality=95,subsampling=0)
    return f.getvalue()


def windows(seq):
    ix={z["frame"]:z for z in seq}
    last=seq[-1]["frame"]
    if list(ix)!=sorted(set(range(0,last+1,15))|{last}) or len(ix)!=len(seq):
        raise ValueError("missing view")
    for start in range(0,last+1,90):
        yield start,[ix[max(0,min(last,start+i))] for i in range(-15,91,15)]


def sheets(rows,save):
    groups=defaultdict(list)
    for z in rows:
        groups[z["clip"]].append(z)
    for clip,seq in groups.items():
        for start,views in windows(seq):
            imgs=[]
            for z in views:
                raw=(MEDIA/z["path"]).read_bytes()
                if digest(raw)!=z["sha256"]:
                    raise ValueError("changed frame")
                with Image.open(io.BytesIO(raw)) as im:
                    imgs.append(im.convert("RGB"))
            raw=grid(imgs)
            ident=f"{clip}_{start:06d}"
            path=HERE/".local"/"grids"/(ident+".jpg")
            put(path,raw,save)
            yield dict(id=ident,clip=clip,start=start,path=path.relative_to(HERE).as_posix(),
                       sha256=digest(raw),views=[{k:v[k] for k in ("frame","id","t_us","pts","time_base","sha256")}
                                                for v in views])


def hints(row,by_id):
    extra={}
    for i in (1,3,5):
        frame=row["views"][i]
        pred=by_id[frame["id"]]
        if pred["clip"]!=row["clip"] or pred["frame"]!=frame["frame"] or pred["t_us"]!=frame["t_us"]:
            raise ValueError("foreign detection")
        nodes=[x for x in pred["nodes"] if x["label"] in WORDS][:12]
        extra[i]=[[n["label"],*[round(x*1000) for x in n["bbox"]]] for n in nodes] if pred["status"]=="ok" else "failed"
    return packed(extra).decode()


def jobs_for(rows,scope):
    name=scope=="augmented"
    if name:
        report=read(HERE/"predictions/receipt.json")
        if report["hashes"][CAND.name]!=sha(CAND):
            raise ValueError("DINO archive changed")
        with gzip.open(CAND) as fh:
            preds=[p for p in map(json.loads,fh) if p["condition"]=="grouped-30"]
        by_id={p["id"]:p for p in preds}
        if len(by_id)!=len(preds) or set(by_id)!={x["id"] for x in stream_rows(ROI) if x["detection"]}:
            raise ValueError("incomplete or repeated DINO rows")
    for row in rows:
        query=PROMPT+(AUGMENT+hints(row,by_id) if name else "")
        for m in "QG":
            code=m+("D" if name else "")
            yield dict(task_id=code+"/"+row["id"],condition=code,unit=row["id"],stage=m,image=row["sha256"],query=query)


def folder(scope):
    return HERE/".local"/"runs"/("interactions-"+scope+"-v1")


def config(scope,save=False):
    rows=list(sheets(stream_rows(ROI),save))
    jobs=list(jobs_for(rows,scope))
    cfg=dict(scope=scope,source=sha(ROI),sources=rows,run=folder(scope).name,dino=sha(CAND) if scope=="augmented" else None,
             code={p.relative_to(ROOT).as_posix():sha(p) for p in VERSIONS},study=digest(jobs),models=r.check_model_files(),
             sheet_version=1,pillow=Image.__version__,schema=SCHEMA,max_tokens=512,count=len(jobs))
    for name,seq in [("tasks.jsonl",jobs),("config.json",[cfg])]:
        put(HERE/"registration"/scope/name,b"".join(packed(a)+b"\n" for a in seq),save)
    print(scope,len(rows),len(jobs),digest(cfg),flush=True)
    return cfg,jobs


def spec(t,raw):
    if digest(raw)!=t["image"]:
        raise ValueError("grid changed")
    return r.v.request(t["stage"],t["query"],raw,SCHEMA,max_tokens=512)


def events(parsed):
    if not isinstance(parsed,dict) or set(parsed)!={"events"} or not isinstance(parsed["events"],list) or len(parsed["events"])>6:
        raise ValueError("events array")
    for e in parsed["events"]:
        if (not isinstance(e,dict) or set(e)!={"item","container","action","view","x","y"} or e["item"] not in WORDS[:-1]
            or e["container"] not in PARENTS or e["action"] not in ACTIONS
            or type(e["view"])!=int or not 1<=e["view"]<=6
            or any(type(e[k])!=int or not 0<=e[k]<=1000 for k in ("x","y"))):
            raise ValueError("bad event")
    return parsed["events"]


def invoke(server,path,req,raw):
    answer=server.call(path,req,raw,"interaction")
    if "_outcome" not in answer:
        try:
            answer["events"]=events(answer["data"])
        except ValueError as ex:
            answer.update(_outcome="invalid",error=str(ex))
    return answer


def run(cfg,jobs,m):
    run_dir=folder(cfg["scope"])
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(run_dir/"writer.lock"),patch.object(base,"VER",VERSIONS):
        j=base.reserve(run_dir,cfg,jobs)
        todo=[t for t in jobs if t["stage"]==m and j.tasks[t["task_id"]]["state"] in ("running","planned")]
        if todo:
            j.append("checks",stage=m,event="start",argv=sys.argv)
            try:
                rows={x["id"]:x for x in cfg["sources"]}
                with r.monitor(j,m),r.v.Server(m,run_dir).running() as server:
                    for i,t in enumerate(todo,1):
                        raw=base.frame_bytes(rows[t["unit"]])
                        req=spec(t,raw)
                        j.execute(t["task_id"],req,lambda path:invoke(server,path,req,raw),cacheable=False)
                        if i%5==0 or i==len(todo):
                            print(i,len(todo),t["task_id"],j.snapshot()["outcomes"],flush=True)
            except BaseException as exc:
                j.append("checks",stage=m,event="error",message=str(exc))
                raise
            else:
                j.append("checks",stage=m,event="end")
        print(j.snapshot())


def validate(path,result,req,raw,m):
    msg=[dict(type="image_url",image_url=dict(url="data:image/jpeg;base64,"+base64.b64encode(raw).decode())),
         dict(type="text",text=req["prompt"])]
    payload=dict(model="local",messages=[dict(role="user",content=msg)],**req["settings"],
                 response_format=dict(type="json_schema",json_schema=dict(name="scene",schema=SCHEMA)))
    if sha(path)!=result["response_sha256"] or digest(payload)!=result["payload_sha256"] or req["model"]!=m:
        raise ValueError("HTTP verification")
    if result.get("finish_reason") is not None:
        res=read(path)
        choice=res["choices"][0]
        if choice["finish_reason"]!=result["finish_reason"] or choice["message"]["content"]!=result["text"]:
            raise ValueError("response drift")
        if choice["finish_reason"]!="stop":
            if result.get("_outcome")!="truncated":
                raise ValueError("truncated status")
        elif "_outcome" not in result:
            obj=json.loads(result["text"])
            if obj!=result["data"] or events(obj)!=result["events"]:
                raise ValueError("event mismatch")
    elif "_outcome" not in result:
        raise ValueError("missing finish reason")


def derive(cfg,jobs,save):
    with patch.object(replay,"expected",spec),patch.object(replay,"validate_vlm",validate):
        data,states,receipts=replay.audit(folder(cfg["scope"]),cfg,jobs,True)
    rows={x["id"]:x for x in cfg["sources"]}
    out=[]
    for t in jobs:
        key=t["task_id"]
        state=states[key]
        row=rows[t["unit"]]
        seq=[dict(**e,evidence=row["views"][e["view"]]) for e in data.get(key,{}).get("events",[])]
        out.append(dict(clip=row["clip"],start=row["start"],task=key,condition=t["condition"],
                        status=state,events=seq,grid=t["image"]))
    files={"attempts.jsonl.gz":replay.compress(receipts),"events.jsonl":b"".join(packed(x)+b"\n" for x in out)}
    desc=dict(job=digest(cfg),outcomes=Counter(states.values()),attempts=len(receipts),seconds=sum(x["seconds"] for x in receipts),
              counts=Counter(x["condition"] for x in out for _ in x["events"]),hashes={k:digest(v) for k,v in files.items()})
    files["receipt.json"]=packed(desc)+b"\n"
    replay.store(files,HERE/"predictions"/cfg["scope"],save)
    print(desc)
    return out


def main():
    p=argparse.ArgumentParser()
    p.add_argument("scope",choices=["solo","augmented"])
    p.add_argument("stage",choices=["freeze","check","Q","G","derive"])
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    with patch.object(base,"MEDIA",HERE):
        cfg,jobs=config(a.scope,a.stage=="freeze")
        if a.stage=="derive":
            derive(cfg,jobs,a.save)
        if a.stage in ("Q","G"):
            run(cfg,jobs,a.stage)


if __name__=="__main__":
    main()
