"""Frozen storage-objects study. Never imports the evaluation references."""
import argparse
from contextlib import nullcontext
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
MEDIA = EXP/"objects_media"
INPUT = MEDIA/"images.jsonl"
FOLDER = HERE/".local/runs/objects-v1"
sys.path[:0] = [str(EXP),str(EXP.parent/"015/detector_transfer")]
import recognition as r
import detector as d
import boundary
from run_detector import _query
from sg_log import sha, read, stream_rows, digest, write, packed, lock, Journal, utc, ROOT

LABELS = ("box","bottle","book","shelf","bookcase","drawer","table","chair","desk","suitcase")
QUERIES = {a:[("a " if a=="article" else "")+k+"." for k in LABELS] for a in ("article","bare")}
ARMS = {f"{a}-{rule}-{cap}":(a,rule,None if cap=="all" else cap)
        for a in QUERIES for rule in ("original","clip1px") for cap in (12,24,"all")
        if rule!="original" or cap!="all"}
VLM = ("Q","G")
MAIN = ("article-original-12","bare-clip1px-24")
SPELL = {word:key for key in LABELS for word in (key, {"box":"boxes","shelf":"shelves"}.get(key,key+"s"))}
VER = [Path(__file__), HERE/"PLAN.md", EXP/"recognition.py", Path(boundary.__file__),
       *(EXP.parent/"015"/f for f in ("vision.py","detector.py","sg_log.py","run_detector.py",
                                      "run_core.py","detector_extras.py"))]


def frame_bytes(row):
    path = (MEDIA/row["path"]).resolve()
    if not path.is_relative_to(MEDIA.resolve()):
        raise ValueError("foreign input")
    data = path.read_bytes()
    if digest(data)!=row["sha256"]:
        raise ValueError("image bytes mismatch")
    return data


def inputs():
    rows = list(stream_rows(INPUT))
    if not 0<len(rows)<=90 or len({r["id"] for r in rows})!=len(rows) or len({r["sha256"] for r in rows})!=len(rows):
        raise ValueError("missing or repeated source")
    for row in rows:
        if set(row)!={"id","path","width","height","sha256"}:
            raise ValueError("unexpected media fields")
        frame_bytes(row)
    return rows


def tid(word,ident,k):
    return f"D/{word}/{ident}/{k}"


def plan(rows):
    for row in rows:
        i = row["id"]
        for a, words in QUERIES.items():
            for k, query in enumerate(words):
                yield dict(task_id=tid(a,i,k),condition="D-"+a,stage="D",unit=i,image=row["sha256"],query=query)
        for m in VLM:
            yield dict(task_id=m+"/"+i,condition=m,stage=m,unit=i,image=row["sha256"],query=None)


def manifest():
    rows = inputs()
    methods = list(ARMS)+list(VLM)+[m+"+"+n for m in VLM for n in MAIN]
    schedule = [dict(id=x["id"],condition=k) for x in rows for k in methods]
    return dict(phase="storage-transfer",run_id=FOLDER.name,source=sha(INPUT),sources=rows,
                code={p.name:sha(p) for p in VER}, labels=list(LABELS),queries=QUERIES,
                conditions=methods,versions=dict(model=r.check_model_files()), spelling=SPELL,
                request_count=22*len(rows),requests=digest(list(plan(rows))),
                output_count=len(schedule),outputs=digest(schedule))


def registration(cfg, save):
    jobs = list(plan(cfg["sources"]))
    out = [dict(id=x["id"],condition=k) for x in cfg["sources"] for k in cfg["conditions"]]
    items = {"manifest.json":packed(cfg)+b"\n","requests.jsonl":b"".join(packed(x)+b"\n" for x in jobs),
             "predictions.jsonl":b"".join(packed(x)+b"\n" for x in out)}
    for name,data in items.items():
        path = HERE/"registration"/name
        if save and not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as f:
                f.write(data)
        if path.read_bytes()!=data:
            raise ValueError("registration changed: "+name)
    return jobs


def reserve(folder,cfg,jobs):
    fp = digest(cfg)
    path = folder/"manifest.json"
    if not path.is_file():
        if (folder/"tasks.jsonl").is_file():
            raise ValueError("orphaned tasks")
        for p in VER:
            write(folder/"recipe"/p.name,p.read_bytes())
        write(path,dict(schema_version=1,run_id=folder.name,created=utc(),config=cfg,config_sha256=fp))
    if read(path)["config_sha256"]!=fp or read(path)["config"]!=cfg:
        raise ValueError("wrong frozen job")
    j = Journal(folder,fp)
    for t in jobs:
        j.plan(t["task_id"],t["condition"],t["stage"],t["unit"],inputs=[t["image"]],meta={"query":t["query"]})
    if len(j.tasks)!=len(jobs):
        raise ValueError("job count")
    return j


def submit(log, job, raw, engine):
    task = job["task_id"]
    if digest(raw)!=job["image"]:
        raise ValueError("wrong request image")
    if job["stage"]=="D":
        return _query(log,engine,task,raw,job["query"])
    m = job["stage"]
    spec = r.graph_request(m,raw)
    return log.execute(task,spec,lambda folder:r.visual(engine,folder,spec,raw,"graph"),cacheable=False)


def run(cfg,stage):
    jobs = registration(cfg,False)
    with lock(ROOT/".local/scenegraph.gpu.lock"), lock(FOLDER/"writer.lock"):
        j = reserve(FOLDER,cfg,jobs)
        pending = [t for t in jobs if t["stage"]==stage and j.tasks[t["task_id"]]["state"] in ("planned","running")]
        if not pending:
            print(j.snapshot())
            return
        sources = {x["id"]:x for x in cfg["sources"]}
        j.append("checks",stage=stage,event="start",argv=sys.argv)
        try:
            previous,raw = None,None
            with r.monitor(j,stage), (nullcontext() if stage=="D" else r.v.Server(stage,FOLDER).running()) as server:
                if stage=="D":
                    device = d.Detector()
                    j.append("model",stage=stage,model="Grounding DINO Tiny",environment=device.environment)
                for n,t in enumerate(pending,1):
                    if t["unit"]!=previous:
                        previous = t["unit"]
                        raw = frame_bytes(sources[previous])
                    submit(j,t,raw,(lambda:device) if stage=="D" else server)
                    if n%20==0 or stage!="D" or n==len(pending):
                        print(stage,n,len(pending),t["task_id"],j.snapshot()["outcomes"],flush=True)
        except BaseException as exc:
            j.append("checks",stage=stage,event="error",message=str(exc))
            raise
        else:
            j.append("checks",stage=stage,event="end")
        finally:
            print(j.snapshot())


def detections(row,data):
    out = {}
    for a, words in QUERIES.items():
        predictions = [data.get(tid(a,row["id"],k)) for k in range(len(words))]
        active = all(p is not None for p in predictions)
        if active:
            for word,p in zip(words,predictions,strict=True):
                if (p["query"]!=word or p["image_sha256"]!=row["sha256"] or
                        (p["width"],p["height"])!=(row["width"],row["height"])):
                    raise ValueError("mismatched prediction")
            with patch.object(d,"CLASSES",LABELS):
                raw = d.select(predictions,LABELS,cap=None)
        for key,(name,rule,cap) in ARMS.items():
            if name!=a:
                continue
            if not active:
                out[key] = dict(status="upstream_failed",nodes=[])
                continue
            changes = []
            seq = boundary.clean(raw,a,(row["width"],row["height"]),rule,row["id"],changes)
            result = boundary.rescore(seq,cap)
            if rule=="original" and cap==12:
                with patch.object(d,"CLASSES",LABELS):
                    boundary.check_original(result,d.select(predictions,LABELS))
            out[key] = dict(**result,changes=changes,ranked=seq["trace"],
                            suppressed=[x["source"] for x in raw["trace"] if x["state"]=="nms"])
    return out


def canonical(label):
    return SPELL.get(" ".join(label.replace("-"," ").lower().split()))


def add(base,extra):
    if base["status"]!="ok" or extra["status"]!="ok":
        return dict(status="upstream_failed",nodes=[])
    kept,trace = list(base["nodes"]),[]
    for node in extra["nodes"]:
        overlap,dup = max(((d.iou(node["bbox"],n["bbox"]),n["id"]) for n in kept if n["label"]==node["label"]),
                          default=(0,None))
        trace.append(dict(id=node["id"],iou=overlap,prior=dup,kept=overlap<.80))
        if overlap<.80:
            kept.append(dict(node,id="D."+node["id"]))
    return dict(status="ok",nodes=kept,trace=trace)


def all_conditions(row,results,states,full):
    out = detections(row,results)
    if full:
        for m in VLM:
            key = m+"/"+row["id"]
            nodes = (results.get(key) or {}).get("nodes",[])
            kept = [dict(n,label=canonical(n["label"])) for n in nodes if canonical(n["label"])]
            out[m] = dict(status=states[key],nodes=kept,other=len(nodes)-len(kept))
            for extra in MAIN:
                out[m+"+"+extra]=add(out[m],out[extra])
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["freeze","check","D","Q","G"])
    arg=p.parse_args()
    cfg=manifest()
    if arg.stage in ("freeze","check"):
        registration(cfg,arg.stage=="freeze")
        print(cfg["request_count"],cfg["output_count"],digest(cfg))
    else:
        run(cfg,arg.stage)
