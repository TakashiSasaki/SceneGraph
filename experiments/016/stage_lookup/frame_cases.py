"""Require each independent R1 staged clip, run identity and frame order before combining evidence."""
from collections import Counter
import csv
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
import lookup as compare_stage
from lookup import require, digest, sha, read, s, compact

PLAN = EXP/"frame_stage/plan/runs.tsv"
HELPER = HERE/"frame_source.py"
FRAMES = {f"{d}-k2-r1-staged-{m}-v1":(d,m) for d in ("tum","ego") for m in "QG"}


def registered(name):
    dataset,model = FRAMES[name]
    sources = s.base.sources(dataset,"all")
    tags = [s.condition(model,"r1-"+side) for side in ("global","local")]
    groups = Counter(r["clip_id"] for r in sources)
    with PLAN.open(encoding="utf-8",newline="") as f:
        selected = [r for r in csv.DictReader(f,delimiter="\t")
                    if (r["dataset"],r["part"],r["model"])==(dataset,"k2",model)]
    require(Counter(r["clip_id"] for r in selected)=={k:1 for k in groups} and
            len(groups)==(6 if dataset=="tum" else 8) and len(sources)==(1185 if dataset=="tum" else 915),
            "missing or repeated clip")
    runs = {}
    for r in selected:
        clip = r["clip_id"]
        ids = [x["id"] for x in sources if x["clip_id"]==clip]
        require(r["run"]==f"fs-v1-{dataset}-{clip}-k2-{model}" and r["conditions"]=="|".join(tags)
                and int(r["frames"])==len(ids) and r["ordered_ids"]==digest(ids)
                and int(r["planned_records"])==len(ids)*2,"wrong R1 plan")
        runs[clip] = r["run"]
    files = [Path(__file__),HELPER,PLAN,EXP/"frame_stage/stage_audit.py",EXP/"i5_frame/adapter.py"]
    pins = {f.relative_to(EXP).as_posix():sha(f) for f in files}
    return dict(run=name,dataset=dataset,model=model,selection="all",files=pins,clips=dict(groups),
                records=len(sources)*2,conditions=tags,search=tags,runs=runs,config=digest([pins,selected]))


def collect(run):
    raw = subprocess.run([sys.executable,"-B","-X","utf8",str(HELPER),run],check=True,
                         stdout=subprocess.PIPE).stdout
    return json.loads(raw)


def origins(info):
    prior = read(s.run_path(info["dataset"]+"-pilot-v1")/"manifest.json")
    require(digest(prior["config"])==prior["config_sha256"], "bad assets")
    inputs = s.base.sources(info["dataset"],"all")
    rows,pins = [],{}
    for clip,run in info["runs"].items():
        out = collect(run)
        src = [r for r in inputs if r["clip_id"]==clip]
        require(out["name"]==run and out["weights"]==prior["config"]["assets"]
                and out["proof"]["all_complete"] and out["sources"]==src,"wrong R1 source")
        pins[run] = dict(audit=out["proof"],files=out["pin"])
        require({r["task_id"] for r in out["records"]}=={c+"/"+i["id"] for c in info["search"] for i in src},
                "missing R1 graph")
        for r in out["records"]:
            require(r["run_id"]==run and not r["text"], "wrong R1 row")
            rows.append(compact(r,run))
    return rows,pins


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",choices=["check",*FRAMES])
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    if args.case=="check":
        for name in FRAMES:
            plan = registered(name)
            print(name,len(plan["runs"]),plan["records"])
    else:
        info = registered(args.case)
        compare_stage.execute(args.case,args.save,info,origins)
