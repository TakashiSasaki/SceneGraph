"""Clipwise staged R1 on verified native PNG packets. Only 'run' requests an inference server."""
from collections import Counter
from contextlib import contextmanager,closing
from pathlib import Path
import argparse
import os
import re
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
RUNS=HERE/"runs"
sys.path[:0]=[str(EXP),str(EXP/"frame_inputs")]
# scan_inputs hides CUDA on import. Preserve the launching process's settings for llama-server.
with patch.dict(os.environ,{}):
    import replay_inputs as ri
    import frame_catalog as catalog
    import scan_inputs
import stage_v2
from stage_v2 import staged as s

MODES=("r1-global","r1-local")
PARTS=("k2","equal","rest","shuffle")
WORKER="frame_stage_v1"
require=ri.require
write=s.write
read=s.read
sha=s.sha
digest=s.digest


def sections(entries):
    groups=catalog.check_group(entries)
    selected=dict(k2=groups["K2"],
                  equal=[r for r in groups["K1_equal"] if "K2" not in r["selected"]],
                  rest=[r for r in groups["K3"] if {"K2","K1_equal"}.isdisjoint(r["selected"])],
                  shuffle=groups["K4"])
    ids=[r["frame_id"] for part in PARTS[:3] for r in selected[part]]
    require(len(ids)==len(set(ids))==len(entries) and set(ids)=={r["frame_id"] for r in entries},
            "partitions must cover K3 exactly")
    return selected


def capture(dataset,clip_id):
    meta,table=ri.catalog()
    matches=[c for c in read(EXP/(dataset+"_sources.json"))["clips"] if c["clip_id"]==clip_id]
    require(dataset in ri.DATASETS and len(matches)==1,"unknown clip or data set")
    clip=matches[0]
    require(clip["sha256"]==meta["clips"][clip_id]["sha256"],"wrong clip")
    rows=[r for r in table if r["dataset"]==dataset and r["clip_id"]==clip_id]
    require(rows and len(rows)==meta["clips"][clip_id]["frames"],"missing source records")
    return clip,sections(rows)


def source(r):
    return dict(id=r["frame_id"].replace(":","_"),frame_id=r["frame_id"],clip_id=r["clip_id"],
                t_ms=r["t_ms"],time_s=(r["t_ms"]-r["offset_ms"])/1000,path=r["path"],sha256=r["sha256"])


def run_name(dataset,clip_id,part,model):
    require(dataset in ri.DATASETS and part in PARTS and model in ("Q","G"),"unknown study")
    return f"fs-v1-{dataset}-{clip_id}-{part}-{model}"


def location(name):
    require(re.fullmatch(s.ID_PATTERN,name) and not Path(name).is_reserved(),"unsafe name")
    folder=RUNS/name
    require(folder.resolve()==folder and folder.parent==RUNS,"unsafe run path")
    return folder


def design(dataset,clip,part,model,rows,mock=False):
    require(rows and part in PARTS and model in ("Q","G"),"empty or invalid request")
    sources=[source(r) for r in rows]
    require(len(sources)==len({f["id"] for f in sources}) and
            all(f["clip_id"]==clip["clip_id"] for f in sources),"source mismatch")
    return dict(worker=WORKER,mock=mock,dataset=dataset,clip_id=clip["clip_id"],selection=part,
                source_video_sha256=clip["sha256"],catalog_sha256=sha(catalog.OUT/"lock.json"),
                frame_rows_sha256=digest(rows),source_order_sha256=digest([f["id"] for f in sources]),
                sources=sources,model=model,modes=list(MODES),conditions=[s.condition(model,m) for m in MODES],
                steps=s.steps(MODES),tiles=False,max_depth=2,batch=12,box=.20,limit=None,
                method="R1 inventory016 on independent frames, global/local from shared proposals",
                image_storage="source packet and crop checksums",inference_cache=False,tracking=False,
                decoder=scan_inputs.av.__version__)


def instructions(cfg,name):
    return dict(run=name,dataset=cfg["dataset"],clip_id=cfg["clip_id"],part=cfg["selection"],
                model=cfg["model"],frames=len(cfg["sources"]),records=2*len(cfg["sources"]),
                conditions=cfg["conditions"],order=cfg["source_order_sha256"])


@contextmanager
def recipe():
    with stage_v2.inventory_mode():
        more=[Path(__file__),Path(ri.__file__),Path(catalog.__file__),Path(scan_inputs.__file__),EXP/"frames.py"]
        with patch.object(s,"SCRIPTS",[*s.SCRIPTS,*more]):
            require(len({p.name for p in s.SCRIPTS})==len(s.SCRIPTS),"ambiguous recipe")
            yield


def runtime(mock):
    if mock:
        return dict(code={p.name:sha(p) for p in s.SCRIPTS},packages={},weights={})
    return s.runtime_hashes()


def open_config(folder,base):
    man=read(folder/"manifest.json")
    cfg=man["config"]
    require(man["program"]=="staged" and man["experiment"]=="016" and man["run_id"]==folder.name and
            man["split"]==("mock" if base["mock"] else "exploratory") and
            digest(cfg)==man["config_sha256"],"invalid manifest")
    require(set(cfg)==set(base)|{"code","weights","packages"} and
            all(cfg[k]==v for k,v in base.items()),"changed clip, model, split or plan")
    require(cfg["code"]=={p.name:sha(p) for p in s.SCRIPTS} and
            all(sha(folder/"recipe"/k)==v for k,v in cfg["code"].items()),"different code")
    return cfg


def entries(clip,rows):
    """Stream PNGs in their declared order. A missing K4 PNG may require a temporary spool."""
    # replay_inputs normally spools into frame_inputs/.local; here keep all writes under this study.
    with patch.object(ri,"HERE",HERE),closing(ri.packets(clip,rows,pixels=True)) as packets:
        for r,(observed,png) in zip(rows,packets,strict=True):
            expected=source(r)
            require(observed.get("path") in (None,expected["path"]) and
                    dict(observed,path=expected["path"])==expected and digest(png)==r["sha256"],
                    "restored packet changed")
            yield expected,png,observed["path"] is None


def crop_receipt(path,data):
    if path.name=="crop.jpg":
        write(path.with_suffix(".json"),dict(bytes=len(data),sha256=digest(data)))
    else:
        write(path,data)


def done(tasks,cfg,ident):
    return all(tasks.get(c+"/"+ident,{}).get("state")=="finished" for c in cfg["conditions"])


def uncached(tasks):
    require(not any(t["state"]=="reused" or t.get("cacheable") for t in tasks.values()),
            "unexpected inference reuse")


def export(j,cfg):
    uncached(j.tasks)
    # The manifest and requests remain in submission order, the export in playback order.
    timed=sorted(cfg["sources"],key=lambda r:(r["t_ms"],r["frame_id"]))
    return s.export(j,dict(cfg,sources=timed))


def work_items(j,cfg,rows,limit):
    require(limit is None or limit>=1,"--next must be positive")
    uncached(j.tasks)
    require([source(r) for r in rows]==cfg["sources"],"wrong source order")
    remaining=[r for r,src in zip(rows,cfg["sources"],strict=True) if not done(j.tasks,cfg,src["id"])]
    return remaining[:limit]


def advance(j,cfg,clip,rows,server):
    """One independent Frame per packet. No detector, OCR or temporal state is supplied."""
    require(s.v.SETTINGS["cache_prompt"] is False,"prompt cache enabled")
    with closing(entries(clip,rows)) as stream,patch.object(s,"write",crop_receipt):
        for src,png,restored in stream:
            ident=src["id"]
            require(not done(j.tasks,cfg,ident),"repeated completed frame")
            j.append("intake",id=ident,sha256=src["sha256"],restored=restored)
            frame=s.Frame(j,cfg,src,png,server=server)
            if j.tasks.get(frame.task("proposed"),{}).get("outcome")!="ok":
                frame.propose()
            frame.verify()
            require(done(j.tasks,cfg,ident),"missing record: "+ident)
            result={c:j.tasks[c+"/"+ident]["outcome"] for c in cfg["conditions"]}
            j.append("completed",id=ident,outcomes=result)
            print("staged",ident,result,flush=True)
            del frame,png


def register(folder,base,assets):
    require(not (folder/"manifest.json").exists(),"existing run, use run to resume")
    # Neither a foreign run nor a partial registration may be converted into this study.
    require(not any(x.name!="writer.lock" for x in folder.iterdir()),"foreign files in run folder")
    cfg=dict(base,**assets)
    s.register(folder,cfg)
    return cfg


def execute(folder,base,clip,rows,limit=None):
    require(not base["mock"],"mock cannot run a server")
    with s.lock(s.ROOT/".local/scenegraph.gpu.lock"),s.lock(folder/"writer.lock"):
        cfg=open_config(folder,base) if (folder/"manifest.json").exists() else None
        if cfg is not None:
            j=s.Journal(folder,digest(cfg))
            work=work_items(j,cfg,rows,limit)
            if not work:
                return export(j,cfg)
        assets=runtime(False)
        if cfg is None:
            cfg=register(folder,base,assets)
            j=s.Journal(folder,digest(cfg))
            work=work_items(j,cfg,rows,limit)
        else:
            require(all(cfg[k]==v for k,v in assets.items()),"weights or environment changed")
        movie=(EXP/clip["path"]).resolve()
        require(movie.is_relative_to(s.ROOT) and sha(movie)==cfg["source_video_sha256"],"source video changed")
        j.append("checks",event="start",frames=len(work),pid=os.getpid(),argv=sys.argv)
        try:
            with s.base.monitor(j,"staged"),s.v.Server(cfg["model"],folder).running() as server:
                require(isinstance(server,stage_v2.InventoryServer),"wrong stage validator")
                advance(j,cfg,clip,work,server)
        except BaseException as exc:
            j.append("checks",event="error",message=str(exc))
            raise
        else:
            j.append("checks",event="end")
        finally:
            result=export(j,cfg)
        return result


def status(folder,cfg):
    tasks={}
    fp=digest(cfg)
    for i,row in enumerate(s.stream_rows(folder/"tasks.jsonl"),1):
        require(row["event_seq"]==i and row["config_sha256"]==fp,"changed task sequence")
        tasks[row["task_id"]]=row
    uncached(tasks)
    outcomes=Counter()
    for r in cfg["sources"]:
        for c in cfg["conditions"]:
            task=tasks.get(c+"/"+r["id"],{})
            outcomes[task.get("outcome","pending")]+=1
    return dict(**instructions(cfg,folder.name),finished_frames=sum(done(tasks,cfg,r["id"]) for r in cfg["sources"]),
                record_outcomes=dict(outcomes),tasks=len(tasks))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("plan","prepare","run","verify","status"))
    cli.add_argument("dataset",choices=ri.DATASETS)
    cli.add_argument("clip_id")
    cli.add_argument("part",choices=PARTS)
    cli.add_argument("model",choices=("Q","G"))
    cli.add_argument("--name")
    cli.add_argument("--next",type=int,metavar="N",help="only the next N unfinished frames of a registered clip")
    cli.add_argument("--partial",action="store_true",help="verify available final records only")
    a=cli.parse_args()
    require(a.next is None or (a.action=="run" and a.next>0),"--next N is for run")
    require(not a.partial or a.action=="verify","--partial is for verify")
    name=a.name or run_name(a.dataset,a.clip_id,a.part,a.model)
    folder=location(name)
    clip,blocks=capture(a.dataset,a.clip_id)
    rows=blocks[a.part]
    base=design(a.dataset,clip,a.part,a.model,rows)
    with recipe():
        if a.action=="plan":
            result=instructions(base,name)
        elif a.action=="prepare":
            with s.lock(folder/"writer.lock"):
                cfg=register(folder,base,runtime(False))
                result=instructions(cfg,name)
        elif a.action=="run":
            result=execute(folder,base,clip,rows,a.next)
        else:
            cfg=open_config(folder,base)
            if a.action=="status":
                result=status(folder,cfg)
            else:
                from stage_audit import verify
                result=verify(folder,cfg,clip,rows,a.partial)
    print(s.packed(result).decode(),flush=True)


if __name__=="__main__":
    main()
