"""R4 on K2 complements and independent K4. Keep both the original full-frame and group-matched controls."""
from collections import Counter
from contextlib import closing, nullcontext
from pathlib import Path
import argparse
import csv
import os
import re
import sys
from unittest.mock import patch
import parents
from parents import HERE,EXP,split,base,require,sha,digest,read,Archive
import run_stage as stage
import stage_audit as audit
from local_compare import run as local
from recognition import packed,write,Journal,utc,lock,ROOT,stream_rows

s = stage.s
MODES = ["global",*local.MODES]
PARTS = split.PARTS[1:]
PROGRAM = "r4-frame-v1"


def name(dataset,clip,block,model):
    require((dataset,clip) in split.groups() and model in ("G","Q") and block in PARTS,"invalid run")
    key = f"mx1-{dataset}-{clip}-{block}-{model}"
    require(re.fullmatch(s.ID_PATTERN,key) and not Path(key).is_reserved(),"unknown path")
    return key


def scripts():
    candidates = [Path(__file__),Path(parents.__file__),Path(stage.__file__),Path(audit.__file__),
                  Path(split.__file__),Path(parents.assess.__file__),Path(stage.ri.__file__),
                  Path(stage.catalog.__file__),Path(stage.scan_inputs.__file__),EXP/"frames.py",
                  *local.SCRIPTS,EXP/"frame_dino/run_dino.py",EXP/"frame_dino/verify_dino.py",
                  EXP/"frame_dino/plan/lock.json",HERE/"schedule.py",HERE/"plan/summary.json"]
    return {f.relative_to(EXP.parent).as_posix():sha(f) for f in candidates}


def config(dataset,clip,block,model,rows,pin,code,mock=False):
    video = split.video(dataset,clip)
    sources = list(map(split.metadata,rows))
    require(len(sources)==len({x["frame_id"] for x in sources})>0,"missing inputs")
    return dict(dataset=dataset,clip=clip,block=block,model=model,conditions=["R4-"+model+"-"+k for k in MODES],
                batch=4,max_depth=2,modes=MODES,program=PROGRAM,pin=pin,sources=sources,mock=mock,
                video=video["sha256"],order=digest(rows),code=code)


def register(folder,cfg,pools):
    run = folder.name
    meta = dict(run_id=run,schema_version=1)
    requests = []
    require(list(pools)==[i["id"] for i in cfg["sources"]] and cfg["pin"]["pools"]==digest(pools),
            "pool or order changed")
    for src in cfg["sources"]:
        key = src["id"]
        pool = pools[key]
        for cond in cfg["conditions"]:
            requests.append(dict(**meta,task_id=cond+"/"+key,condition=cond,unit_id=key,state="planned",
                                 pool=digest(pool),frame_sha256=src["sha256"]))
    tables = {"sources.jsonl":[dict(**meta,**r) for r in cfg["sources"]],
              "pools.jsonl":[dict(**meta,id=k,pool=p) for k,p in pools.items()],
              "requests.jsonl":requests,"conditions.jsonl":[dict(**meta,condition=c,mode=m)
                       for c,m in zip(cfg["conditions"],cfg["modes"],strict=True)]}
    tables = {k:local.lines(v) for k,v in tables.items()}
    record = dict(**meta,experiment="016",program=PROGRAM,split="mock" if cfg["mock"] else "development",
                  config=cfg,config_sha256=digest(cfg),files={k:digest(v) for k,v in tables.items()})
    path = folder/"manifest.json"
    if not path.exists():
        require(not (folder/"tasks.jsonl").exists(),"unbound output")
        for k,v in tables.items():
            if not (folder/k).exists():
                write(folder/k,v)
        for f,h in cfg["code"].items():
            p = EXP.parent/f
            require(sha(p)==h,"recipe changed")
            if not (folder/"recipe"/f).exists():
                write(folder/"recipe"/f,p.read_bytes())
        write(path,dict(**record,created=utc()))
    old = read(path)
    old.pop("created")
    require(old==record and all((folder/f).read_bytes()==v for f,v in tables.items()) and
            all(sha(folder/"recipe"/f)==v for f,v in cfg["code"].items()),"configuration or sources changed")
    return digest(cfg)


def process(j,cfg,src,raw,pool,server):
    f = local.Frame(j,cfg,src,raw,server)
    tag = "R4-"+cfg["model"]
    # These two modes share primary/secondary IDs and apply the same subdivision on either limit.
    f.pair(tag,pool)
    parent = f.task(tag+"/source")
    # The original one-call global prompt. Its only parent is the immutable input pool.
    key = tag+"-global"
    if pool["missing"]:
        f.reduce(key,"record",[parent],dict(_outcome="upstream_failed",missing=pool["missing"],
                                           source=pool["source_task"]))
    elif not pool["nodes"]:
        f.reduce(key,"record",[parent],dict(nodes=[],edges=[],trace=pool["trace"]))
    else:
        spec = base.graph_request(cfg["model"],raw,pool["nodes"])
        spec.update(source_scope=base.upstream(tag),trace=pool["trace"])
        tid = f.plan(key,"record",[parent])
        j.execute(tid,spec,lambda folder:base.visual(server,folder,spec,raw,"graph",pool["nodes"]),cacheable=False)


def done(tasks,cfg,ident):
    return all(tasks.get(c+"/"+ident,{}).get("state")=="finished" for c in cfg["conditions"])


def advance(j,cfg,clip,rows,pools,server):
    with closing(stage.entries(clip,rows)) as packets,patch.object(s,"write",stage.crop_receipt):
        for frame,data,restored in packets:
            ident = frame["id"]
            require(not done(j.tasks,cfg,ident),"repeated result")
            j.append("intake",id=ident,sha256=frame["sha256"],restored=restored)
            process(j,cfg,frame,data,pools[ident],server)
            require(done(j.tasks,cfg,ident),"partial group")
            print(ident,[j.tasks[c+"/"+ident]["outcome"] for c in cfg["conditions"]],flush=True)


def verify(folder,cfg,clip,rows,pools):
    arc = Archive(folder)
    ordered = [v["id"] for v in cfg["sources"]]
    require(arc.cfg==cfg and list(arc.sources)==ordered and
            list(dict.fromkeys(t["unit_id"] for t in arc.tasks.values()))==ordered,"inference order")
    stage.uncached(arc.tasks)
    intake = list(arc.rows("intake"))
    require(list(dict.fromkeys(r["id"] for r in intake))==ordered and
            all(r["sha256"]==arc.sources[r["id"]]["sha256"] for r in intake),"wrong packet intake")
    expected = [c+"/"+x["id"] for x in sorted(cfg["sources"],key=lambda y:(y["t_ms"],y["frame_id"]))
                for c in cfg["conditions"]]
    require(expected==list(arc.pred), "missing or unordered exports")
    require(set(expected)=={k for k,t in arc.tasks.items() if t["stage"]=="record"}, "record tasks")
    seen = set()
    server = audit.OriginalResponse()
    server.m = cfg["model"]
    counts = Counter()
    with closing(stage.entries(clip,rows)) as packets,patch.object(s,"write",audit.crop_check):
        for frame,data,_ in packets:
            journal = audit.Review(arc)
            process(journal,cfg,frame,data,pools[frame["id"]],server)
            seen.update(journal.tasks)
            for cond in cfg["conditions"]:
                p = arc.row(cond+"/"+frame["id"])
                require(not p["text"], "unexpected text")
                counts[p["outcome"]] += 1
            arc.verified.clear()
    require(seen==arc.tasks.keys(),"unexplained task")
    info = read(folder/"record_status.json")
    require(info==dict(planned_records=len(expected),exported_records=len(expected),pending_records=0,
                        outcomes=dict(counts)),"counts")
    arc.check_pin()
    return dict(run=arc.name,verified_tasks=len(seen),**info)


def confirm(dataset,clip,block,model,rows):
    plan = HERE/"plan"
    lockfile = read(plan/"summary.json")
    require(all(sha(plan/file)==h for file,h in lockfile["order"].items()) and
            all(sha(EXP/file)==h for file,h in lockfile["inputs"].items()), "schedule changed")
    with (plan/"blocks.tsv").open(encoding="utf-8",newline="") as f:
        match, = [r for r in csv.DictReader(f,delimiter="\t") if
                  (r["dataset"],r["clip"],r["part"],r["model"])==(dataset,clip,block,model)]
    require(digest(rows)==match["rows_hash"] and match["full"]==match["local"]==name(dataset,clip,block,model)
            and split.location(dataset,clip,block,model,"one-global")==EXP/match["one"]
            and parents.detector().location(dataset,clip,block)==EXP/match["detector"], "different block")


def run(mode,dataset,clip,block,model):
    folder = HERE/"runs"/name(dataset,clip,block,model)
    require(folder.resolve()==folder,"wrong destination")
    rows = split.choose(dataset,clip,block)
    confirm(dataset,clip,block,model,rows)
    video = split.video(dataset,clip)
    pin,pools = parents.collect(dataset,clip,block,model)
    cfg = config(dataset,clip,block,model,rows,pin,scripts())
    if mode=="verify":
        require((folder/"manifest.json").is_file(),"not registered")
        register(folder,cfg,pools)
        return verify(folder,cfg,video,rows,pools)
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(folder/"writer.lock"):
        fp = register(folder,cfg,pools)
        j = Journal(folder,fp)
        stage.uncached(j.tasks)
        pending = [x for x in rows if not done(j.tasks,cfg,split.metadata(x)["id"])]
        if mode=="prepare" or not pending:
            return stage.export(j,cfg)
        need = any(pools[split.metadata(r)["id"]]["nodes"] for r in pending)
        require(base.v.SETTINGS["cache_prompt"] is False and base.check_model_files()==pin["weights"],"runtime")
        j.append("checks",stage=model,event="start",pid=os.getpid(),argv=sys.argv)
        try:
            with (base.monitor(j,model) if need else nullcontext()), \
                    (base.v.Server(model,folder).running() if need else nullcontext()) as server:
                advance(j,cfg,video,pending,pools,server)
        except BaseException as exc:
            j.append("checks",stage=model,event="error",message=str(exc))
            raise
        else:
            j.append("checks",stage=model,event="end")
        finally:
            status = stage.export(j,cfg)
        require(not status["pending_records"],"missing outputs")
        return status


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("run","prepare","verify"))
    p.add_argument("dataset",choices=("tum","ego"))
    p.add_argument("clip")
    p.add_argument("block",choices=PARTS)
    p.add_argument("model",choices=("Q","G"))
    print(run(**vars(p.parse_args())))
