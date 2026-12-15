"""Execute only the sealed 016 scene probes, with recognition.py's unchanged worker functions."""
import argparse
from contextlib import nullcontext
import importlib.metadata
import os
import sys

from scene_plan import (HERE, EXP, ROOT, SPLIT, CONDITIONS, FROZEN, PLAN, now, require,
                        create, load, digest, verified, run_folder, verify_frozen)

STAGES = ("prepare","D","Q","G","verifyQ","verifyG")


def validate_stages(stages):
    require(stages and len(stages)==len(set(stages)) and set(stages)<=set(STAGES), "invalid stages")
    require("D" not in stages[:-1], "D must be last in this process")


def validate_prerequisites(j,stage,rows):
    if stage.startswith("verify"):
        for r in rows:
            for name in ("R1-Q","R1-G","R2-D"):
                state = j.tasks[name+"/"+r["id"]]["state"]
                require(state not in ("planned","running"), "run Q, G and D before verification")


def prepare(r, folder, rows, assets):
    require(r.CONDITIONS==CONDITIONS and len(r.VOCAB)==5,"recognition inventory changed")
    config = dict(dataset="independent",selection="all",sources=rows,assets=assets,
                  conditions=r.CONDITIONS,queries=r.VOCAB,plan_sha256=digest(PLAN),
                  python=sys.version,packages={m:importlib.metadata.version(m)
                    for m in ("numpy","pillow","requests","torch","transformers")})
    fingerprint = r.digest(config)
    tag = dict(schema_version=1,run_id=folder.name)
    manifest = folder/"manifest.json"
    if manifest.exists():
        meta = load(manifest)
        require(meta["config"]==config and meta["config_sha256"]==fingerprint and
                meta["run_id"]==folder.name and meta["split"]==SPLIT,"run or assets changed")
    else:
        r.write(manifest,dict(**tag,experiment="016",split=SPLIT,created=r.utc(),
                              config_sha256=fingerprint,config=config))
    for name,data in (("sources",rows),("conditions",[dict(condition=c) for c in CONDITIONS])):
        path = folder/(name+".jsonl")
        blob = b"".join(r.packed(dict(**tag,**row))+b"\n" for row in data)
        if not path.exists():
            r.write(path,blob)
        require(path.read_bytes()==blob,"changed "+name)
    journal = r.Journal(folder,fingerprint)
    r.plan(journal,rows)
    require(len(journal.tasks)==len(rows)*(len(CONDITIONS)+len(r.VOCAB)), "unexpected task inventory")
    return journal


def execute(r,j,rows,stages):
    for stage in stages:
        validate_prerequisites(j,stage,rows)
        j.append("checks",stage=stage,event="start",pid=os.getpid(),argv=sys.argv)
        try:
            with (nullcontext() if stage=="prepare" else r.monitor(j,stage)):
                r.process(j,rows,stage)
        except BaseException as exc:
            j.append("checks",stage=stage,event="error",message=str(exc))
            raise
        else:
            j.append("checks",stage=stage,event="end")
        finally:
            summary = r.export(j,rows)
            print(stage,summary,flush=True)
    return summary


def freeze(folder, summary, expected):
    require(summary["first_open"] is None and summary["attempts"]==summary["attempt_ends"],
            "unfinished recognition")
    require(len((folder/"predictions.jsonl").read_bytes().splitlines())==expected,
            "missing recognition records")
    create(folder/"frozen.json",dict(run=folder.name,plan_sha256=digest(PLAN),finished_jst=now(),
           files={f:digest(folder/f) for f in FROZEN}))
    verify_frozen(folder)
    print("Recognition SHA-256",digest(folder/"frozen.json"),flush=True)


def run(name, stages):
    validate_stages(stages)
    folder = run_folder(name)
    sys.path.insert(0,str(EXP))
    import recognition as r
    with r.lock(ROOT/".local/scenegraph.gpu.lock"),r.lock(folder/"writer.lock"):
        inputs = verified(copy=True)
        if (folder/"frozen.json").exists():
            verify_frozen(folder)
            print("Recognition already frozen",digest(folder/"frozen.json"))
            return
        j = prepare(r,folder,inputs,r.check_model_files())
        summary = execute(r,j,inputs,stages)
        if summary["first_open"] is None:
            require(inputs==verified(), "inputs changed during run")
            freeze(folder,summary,len(inputs)*len(CONDITIONS))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("stages",nargs="+",choices=STAGES)
    args = parser.parse_args()
    run(args.run_id,args.stages)
