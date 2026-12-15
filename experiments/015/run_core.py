"""Prepare an immutable run or continue one processing stage, under an OS lock."""
import argparse
import contextlib
import importlib.metadata
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from sg_log import ROOT,HERE,Journal,read,sha,utc,digest,packed,write,stream_rows,lock
from catalog import FIXED, catalog
from vision import Server,request,detection,DESC,BINARY,WEIGHTS


def shell(*cmd):
    return subprocess.check_output(cmd,cwd=ROOT,encoding="utf8",errors="replace",
                                   creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).strip()


def check_model_files():
    specs = {Path(w["path"]):w["expected"] for w in WEIGHTS}
    dll = read(HERE.parent/"007/runtime.json")
    specs.update({BINARY.parent/name:val for name,val in dll["files"].items()})
    dino = read(HERE.parent/"001/results/dino-smoke/model.json")
    specs.update({ROOT/".local/weights/grounding-dino-tiny"/f["name"]:f["sha256"] for f in dino["files"]})
    for path,expected in specs.items():
        if sha(path)!=expected:
            raise ValueError("asset hash mismatch: "+path.name)
    for file in BINARY.parent.glob("*.dll"):
        if file not in specs:
            specs[file] = sha(file)
    return {p.name if p.parent==BINARY.parent else p.parent.name+"/"+p.name:v for p,v in specs.items()}


def select(phase):
    manifest = HERE/"dataset"/("images.jsonl" if phase=="test" else "dev40.jsonl" if phase=="dev40" else "dev8.jsonl")
    if phase=="smoke":
        manifest = HERE.parent/"003/images.jsonl"
    records=[]
    for row in stream_rows(manifest):
        file=(manifest.parent/row["path"]).resolve()
        if not file.is_file() or sha(file)!=row["sha256"]:
            raise ValueError(f"image missing or changed: {row['id']}")
        records.append(dict(id=row["id"],sha256=row["sha256"],path=file.relative_to(ROOT).as_posix(),
                            bytes=file.stat().st_size))
        if phase=="smoke":
            break
    if len(set(r["id"] for r in records))!=len(records) or not records:
        raise ValueError("invalid sources")
    if phase in ("dev8","dev40") and len(records)!=int(phase[3:]):
        raise ValueError("wrong development set size")
    return records


def prepare(folder,phase):
    sources=select(phase)
    if phase=="test" and not (HERE/"dataset/evaluation/freeze.json").is_file():
        raise ValueError("independent test decisions have not been frozen")
    config = dict(phase=phase,conditions=list(catalog()),sources=sources,weights=check_model_files(),
                  versions={m:importlib.metadata.version(m) for m in ("pillow","torch","transformers","numpy","requests")},
                  code={n:sha(HERE/n) for n in ("sg_log.py","vision.py","catalog.py","detector.py","conditions.tsv")},
                  docs={n:sha(HERE/n) for n in ("PLAN.md","SINGLE_MODEL.md","DINO.md","RECORDS.md","EVALUATION.md")})
    fp=digest(config)
    tag=dict(schema_version=1,run_id=folder.name)
    manifest=folder/"manifest.json"
    if manifest.exists():
        if read(manifest)["config_sha256"]!=fp:
            raise ValueError("different inputs, model files, code or settings: use another run ID")
    else:
        folder.mkdir(parents=True,exist_ok=True)
        for source,filename in ((sources,"sources"),(config["conditions"],"conditions")):
            write(folder/(filename+".jsonl"),b"".join(packed({**tag,**r})+b"\n" for r in source))
        write(folder/"environment.json",dict(**tag,python=platform.python_version(),os=platform.platform(),
             cpu=platform.processor(),gpu=shell("nvidia-smi","--query-gpu=name,memory.total,driver_version",
             "--format=csv"),versions=config["versions"],assets=config["weights"],disk_free=shutil.disk_usage(ROOT).free))
        write(manifest,dict(**tag,experiment="015",experiment_type="benchmark",harness="llama-server and transformers",
                       config_sha256=fp,config=config,created=utc(),git=shell("git","rev-parse","HEAD"),
                       changes=shell("git","status","--porcelain","--","experiments/015")))
    return Journal(folder,fp),sources


@contextlib.contextmanager
def monitor(journal,stage):
    if shutil.disk_usage(ROOT).free < 5 * 1024**3:
        raise OSError("insufficient free space")
    event = threading.Event()
    def sample():
        while not event.is_set():
            try:
                row = shell("nvidia-smi","--query-gpu=memory.used,utilization.gpu,temperature.gpu",
                            "--format=csv,noheader,nounits")
                journal.append("gpu",stage=stage,values=row,fields=["MiB","percent","C"])
            except Exception as exc:
                journal.append("gpu",stage=stage,error=str(exc))
            event.wait(5)
    thread=threading.Thread(target=sample,daemon=True)
    thread.start()
    try:
        yield
    finally:
        event.set()
        thread.join(timeout=6)


def plan_sources(j,sources):
    for r in sources:
        for m in "QG":
            for stage in ("objects","joint","description"):
                j.plan(f"{m}/{stage}/{r['id']}",m+"-"+stage,stage,r["id"],inputs=[r["sha256"]])
        for c in FIXED:
            j.plan("graph/"+c["condition_id"]+"/"+r["id"], c["condition_id"],"graph",r["id"],
                   inputs=[r["sha256"]],meta=dict(nodes=c["nodes"],method=c["method"]))


def generate(j,sources,m):
    todo=[]
    for r in sources:
        for stage in ("objects","joint","description"):
            tid=f"{m}/{stage}/{r['id']}"
            if j.tasks[tid]["state"] in ("planned","running"):
                todo.append((tid,stage,r))
    if not todo:
        return
    with Server(m,j.folder).running() as server:
        for tid,stage,r in todo:
            raw=(ROOT/r["path"]).read_bytes()
            prompt,schema=(DESC,None) if stage=="description" else detection(m,stage=="joint")
            spec=request(m,prompt,raw,schema)
            j.execute(tid,spec,lambda folder:server.call(folder,spec,raw,stage))
            print(tid,j.tasks[tid]["outcome"],flush=True)
            if stage=="description":
                j.snapshot()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("run_id")
    p.add_argument("phase",choices=["smoke","dev8","dev40","test"])
    p.add_argument("stages",nargs="+",choices=["prepare","Q","G","D","DX","linksQ","linksG","assemble"])
    a=p.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",a.run_id):
        raise ValueError("invalid run ID")
    folder=HERE/"runs"/a.run_id
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(folder/"writer.lock"):
        j,sources=prepare(folder,a.phase)
        plan_sources(j,sources)
        for stage in a.stages:
            if stage in ("D","DX") and stage!=a.stages[-1]:
                raise ValueError("run the PyTorch stage last to release its CUDA context")
            files=[Path(__file__)]
            if stage in ("D","DX"):
                files.extend([HERE/"run_detector.py",HERE/"detector_extras.py"])
            if stage.startswith("links") or stage=="assemble":
                files.append(HERE/"graphs.py")
            code={f.name:sha(f) for f in files}
            snapshot=folder/"recipe"/stage
            for f in files:
                dest=snapshot/f.name
                if dest.exists() and sha(dest)!=code[f.name]:
                    raise ValueError(f"changed stage implementation: {f.name}")
                if not dest.exists():
                    write(dest,f.read_bytes())
            j.append("checks",stage=stage,event="start",pid=os.getpid(),argv=sys.argv,files=code)
            try:
                with monitor(j,stage):
                    if stage in ("Q","G"):
                        generate(j,sources,stage)
                    elif stage in ("D","DX"):
                        import run_detector
                        run_detector.run(j,sources,extras=stage=="DX")
                    elif stage.startswith("links"):
                        import graphs
                        graphs.infer(j,sources,stage[-1])
                    elif stage=="assemble":
                        import graphs
                        graphs.assemble(j,sources)
            except BaseException as exc:
                j.append("checks",stage=stage,event="error",message=str(exc))
                raise
            else:
                j.append("checks",stage=stage,event="end")
            finally:
                print(stage,j.snapshot(),flush=True)


if __name__=="__main__":
    main()
