"""Scoped, append-only extension of a *read-only* completed core run. See README.md."""
from collections import ChainMap
import argparse
import contextlib
import importlib.metadata
import json
from pathlib import Path
import re
import sys

from selection import HERE,EXP,PENDING,require,resolve,outputs,summary
import sg_log as log
import evaluate_core as ec
import run_core
import catalog
import dispatch

RUNS=EXP/"runs"
FREEZE=EXP/"dataset/evaluation/freeze.json"
FILES=["test_extensions/"+n for n in ("selection.py","dispatch.py","run.py","score.py")]+[
    "sg_log.py","catalog.py","graphs.py","combinations.py","solo_extras.py","vision.py","run_core.py",
    "detector.py","run_detector.py","detector_extras.py","evaluate_core.py","evaluate_extras.py","conditions.tsv"]
SEALED=("manifest.json","tasks.jsonl","attempts.jsonl","artifacts.jsonl")


def directory(name):
    require(re.fullmatch("[A-Za-z0-9_-]{1,60}",name),"Bad run name")
    target=(RUNS/name).resolve()
    require(target.parent==RUNS.resolve() and target.name==name,"Bad run path")
    return target


def seal(folder):
    return {n:log.sha(folder/n) for n in SEALED}


def plan_for(phase,sources,development=None,freeze=FREEZE):
    """Use the same common IDs for V03 and selected T02. No answers or labeled boxes."""
    ids=[r["id"] for r in sources]
    if phase=="test":
        require(development is None,"No overrides for independent data")
        require(freeze.is_file(),"Independent decisions have not been frozen")
        data=log.read(freeze)
        require("test_extensions" in data,"No extension decision in freeze.json")
        choice=data["test_extensions"]
        sample=log.read(EXP/"dataset/evaluation/summary.json")["independent"]["sample_ids"]
    else:
        require(phase in ("dev8","dev40","smoke"),"Invalid source phase")
        sample=ids if phase=="smoke" else [r["id"] for r in run_core.select("dev8")]
        choice=development if development is not None else dict(mode="pending_review",sample_ids=sample,**PENDING)
    return resolve(choice,ids,sample,phase)


class Source(ec.Snapshot):
    """No Journal is opened for the source, not even in resume mode."""
    def __init__(self,folder):
        self.hashes=seal(folder)
        super().__init__(folder)
        self.request_keys={}
        for key,t in self.tasks.items():
            require(t["state"] not in ec.PENDING,"Unfinished parent "+key)
            if t["stage"] in {"P","F"} and t.get("cacheable") and t.get("outcome")=="ok" and (
                    t["state"]=="finished" and key.startswith("link/")):
                self.request_keys.setdefault((t["unit_id"],t["stage"],t["request_sha256"]),key)
        for a in ec.prefix(folder/"artifacts.jsonl"):
            if self.tasks[a["task_id"]]["stage"] in {"dino_query","P","F"}:
                self.artifacts[a["artifact_id"]]=a
        self.checked=set()
        require(self.hashes==seal(folder),"Writer active on source run")

    def check_raw(self,tid):
        if tid in self.checked:
            return
        t=self.tasks[tid]
        if t.get("outcome")!="ok":
            return
        files={}
        for key in t["output_artifact_ids"]:
            a=self.artifacts[key]
            p=(self.folder/a["path"]).resolve()
            require(p.is_relative_to(self.folder) and a["attempt_id"]==t["selected_attempt_id"]
                    and a["task_id"]==t.get("reused_from",tid) and log.sha(p)==a["sha256"],
                    "Changed source artifact "+tid)
            files[p.name]=a["sha256"]
        result=super().load(tid)
        spec=super().load(tid,request=True)
        if t["stage"]=="dino_query":
            require("raw.npz" in files and result["raw_sha256"]==files["raw.npz"]
                    and spec["image_sha256"]==result["image_sha256"],"Missing parent detector arrays")
        elif spec.get("model") in ("Q","G"):
            require("response.bin" in files and result["response_sha256"]==files["response.bin"],
                    "Missing parent VLM response")
        self.checked.add(tid)

    def load(self,tid,request=False):
        self.check_raw(tid)
        return super().load(tid,request)

    def find(self,t,req):
        key=self.request_keys.get((t["unit_id"],t["stage"],log.digest([self.fp,req])))
        if key:
            require(self.load(key,True)==req,"Source request mismatch")
        return key


class Extension(log.Journal):
    def __init__(self,folder,fp,source):
        super().__init__(folder,fp)
        self.source=source
        self.local=self.tasks
        require(self.local.keys().isdisjoint(source.tasks),"Source task shadowed")
        self.tasks=ChainMap(self.local,source.tasks)

    def plan(self,tid,*args,**kwargs):
        require(tid not in self.source.tasks,"Cannot change source "+tid)
        super().plan(tid,*args,**kwargs)

    def result(self,tid):
        if tid in self.source.tasks:
            return self.source.result(tid,False)
        return super().result(tid)

    def snapshot(self):
        all_tasks=self.tasks
        try:
            self.tasks=self.local
            return super().snapshot()
        finally:
            self.tasks=all_tasks

    def execute(self,tid,request,function,cacheable=True):
        t=self.local[tid]
        if cacheable and t["stage"] in ("F","P") and tid.startswith("combo/"):
            key=self.source.find(t,request)
            if key:
                origin=self.source.tasks[key]
                # A local materialization is explicit work, never charged as a second VLM call.
                ref=dict(source_run=self.source.run_id,source_task=key,
                         source_attempt=origin["selected_attempt_id"],source_response=origin["response_artifact_id"],
                         source_request=origin["request_sha256"])
                if t["state"]=="planned" and "external" not in t:
                    self.update(t,"planned",external=ref)
                require(self.local[tid]["external"]==ref,"Source cache changed")
                return super().execute(tid,dict(external=ref,request=request),
                                       lambda _:self.source.load(key,False),cacheable=False)
        return super().execute(tid,request,function,cacheable)


def config_for(source,decision=None):
    cfg=source.config
    phase=cfg["phase"]
    require(phase!="test" or FREEZE.is_file(),"Independent decisions have not been frozen")
    require(phase in ("test","dev40","dev8","smoke") and cfg["conditions"]==list(catalog.catalog()),
            "Not a fixed core run")
    require(cfg["sources"]==run_core.select(phase),"Source roster or bytes changed")
    require(all(log.sha(EXP/k)==v for k,v in {**cfg["code"],**cfg["docs"]}.items()),"Parent code changed")
    require(cfg["weights"]==run_core.check_model_files(),"Changed model weights")
    require(all(importlib.metadata.version(m)==v for m,v in cfg["versions"].items()),"Library drift")
    for stage in ("linksQ","linksG","assemble"):
        require(log.sha(source.folder/"recipe"/stage/"graphs.py")==log.sha(EXP/"graphs.py"),
                "Different relation implementation")
    for r in cfg["sources"]:
        i=r["id"]
        needed=[f"graph/{k['condition_id']}/{i}" for k in catalog.FIXED]+[
                f"D00/{i}",*[f"{m}/{op}/{i}" for m in "QG" for op in ("objects","joint")]]
        require(all(t in source.tasks for t in needed),"Incomplete source graph inventory "+i)
        for tid in needed:
            require(source.tasks[tid]["unit_id"]==i,"Mismatched source image "+tid)
            source.check_raw(tid)
        for tid in source.tasks[f"D00/{i}"]["parent_task_ids"]:
            source.check_raw(tid)
    fixed={r["condition_id"] for r in catalog.FIXED}
    require(all(k.startswith(("Q/","G/","D00/","link/")) or
                (k.startswith("graph/") and k.split("/")[1] in fixed) for k in source.tasks),
            "Use a core-only source run with D00, not a previous extras campaign")
    frozen=log.sha(FREEZE) if phase=="test" and FREEZE.is_file() else None
    plan=plan_for(phase,cfg["sources"],decision)
    if phase=="test":
        require(frozen and frozen==log.sha(FREEZE),"Changed freeze while planning")
    return dict(phase=phase,kind="scoped-extensions",sources=cfg["sources"],conditions=cfg["conditions"],
                source_run=source.run_id,source_sha256=source.hashes,source_config_sha256=source.fp,
                freeze_sha256=frozen,plan=plan,code={k:log.sha(EXP/k) for k in FILES},
                versions=cfg["versions"],weights=cfg["weights"])


def open_run(folder,cfg,source,resume):
    fp=log.digest(cfg)
    if resume:
        manifest=log.read(folder/"manifest.json")
        require(manifest["run_id"]==folder.name and manifest["config_sha256"]==fp
                and manifest["config"]==cfg,"Changed scope, recipe or parent")
    else:
        log.write(folder/"manifest.json",dict(experiment="015-extensions",run_id=folder.name,
                  schema_version=1,created=log.utc(),config=cfg,config_sha256=fp,argv=sys.argv))
    for name,expected in cfg["code"].items():
        raw=(EXP/name).read_bytes()
        require(log.digest(raw)==expected,"Code changed "+name)
        target=folder/"recipe"/name
        if not target.exists():
            log.write(target,raw)
        require(log.sha(target)==expected,"Saved code changed "+name)
    inventory=b"".join(log.packed(dict(run_id=folder.name,order=n,task_id=k,config_sha256=fp))+b"\n"
                       for n,k in enumerate(outputs(cfg["plan"]),1))
    path=folder/"inventory.jsonl"
    if not path.exists():
        log.write(path,inventory)
    require(path.read_bytes()==inventory,"Changed planned outputs")
    return Extension(folder,fp,source)


def execute(j,cfg,stages):
    require(not ("D" in stages and stages.index("D")!=len(stages)-1),"D must end its process")
    require(len(stages)==len(set(stages)),"Duplicate stage")
    plan=cfg["plan"]
    for stage in stages:
        j.append("checks",stage=stage,event="start",argv=sys.argv)
        try:
            with run_core.monitor(j,stage) if stage in ("Q","G","D") else contextlib.nullcontext():
                if stage=="D":
                    dispatch.detector_stage(j,cfg["sources"],plan)
                elif stage in ("Q","G"):
                    dispatch.vlm_stage(j,cfg["sources"],plan,stage)
                elif stage=="assemble":
                    dispatch.assemble(j,plan)
                elif stage!="prepare":
                    raise ValueError(stage)
            require(j.source.hashes==seal(j.source.folder),"Parent changed during extension")
            j.append("checks",event="end",stage=stage)
        except BaseException as exc:
            j.append("checks",event="error",stage=stage,message=str(exc))
            raise
        finally:
            print(stage,j.snapshot(),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    check=sub.add_parser("preview")
    check.add_argument("phase",choices=("dev8","dev40","smoke","test"))
    run=sub.add_parser("run")
    run.add_argument("source")
    run.add_argument("target")
    run.add_argument("stages",nargs="+",choices=("prepare","D","Q","G","assemble"))
    run.add_argument("--resume",action="store_true")
    for p in (check,run):
        p.add_argument("--development-choice",type=Path)
    args=parser.parse_args()
    if args.action=="preview":
        phase=args.phase
    else:
        source=Source(directory(args.source))
        phase=source.config["phase"]
    require(not (phase=="test" and args.development_choice),"Independent selection must be frozen")
    require(phase!="test" or FREEZE.is_file(),"Independent decisions have not been frozen")
    choice=log.read(args.development_choice) if args.development_choice else None
    if args.action=="preview":
        plan=plan_for(phase,run_core.select(phase),choice)
        print(json.dumps(summary(plan),indent=2))
        return
    cfg=config_for(source,choice)
    folder=directory(args.target)
    require(folder!=source.folder,"Choose a new extension run ID")
    require(not ("D" in args.stages and args.stages.index("D")!=len(args.stages)-1),
            "Use D at the end of a process")
    print(json.dumps(summary(cfg["plan"]),indent=2),flush=True)
    with log.lock(log.ROOT/".local/scenegraph.gpu.lock"):
        if args.resume:
            require((folder/"manifest.json").is_file(),"Nothing to resume")
        else:
            folder.mkdir(parents=True,exist_ok=False)
        with log.lock(folder/"writer.lock"):
            j=open_run(folder,cfg,source,args.resume)
            execute(j,cfg,args.stages)


if __name__=="__main__":
    main()
