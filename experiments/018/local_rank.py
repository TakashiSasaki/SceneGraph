"""Run the registered K2 local comparison searches on CPU, after their GPU inputs close."""
import argparse
from datetime import datetime, timezone
import json
import os
import subprocess
import sys
import time

from archives import file_sha
from capture import ROOT, WORK, RECORDS, require, read, sha
from direct import pack
from local_plan import PLANS, load
from pc_archive import script_jobs

RUNS={615:("tum",1185,60),620:("ego",915,80)}
ARMS=("R3-Q","R3-G","R4-Q","R4-G")
K2=ROOT/"experiments/016/k2_rank"
PROGRAM="016/k2_rank/run_rank.py"


def recipe(n,queue):
    ds,frames,questions=RUNS[n]
    local=ds+"-k2-local-v1"
    source=ds+"-k2-v1"
    name=ds+"-local-all-v1"
    manifest=json.loads(load(RECORDS/PLANS[n-2],"manifest.json"))
    config=manifest["config"]
    require(manifest["run_id"]==local and config["source_run"]==source and len(config["sources"])==frames
            and set(config["top"])==set(ARMS) and config["modes"]==["global-group","local"]
            and sha(pack(config))==manifest["config_sha256"],"different comparison plan")
    commands=[[PROGRAM,"build",name,"--source",source,"--local",local,"--conditions",*ARMS,"--require-full"],
              [PROGRAM,"replay",name,"--original"]]
    code=file_sha(ROOT/"experiments"/PROGRAM)
    for k,args in enumerate(commands,n):
        q=queue[k]
        require(q["command"]==" ".join(args) and q["script"]=="experiments/"+PROGRAM and
                q["script_sha256"]==code and q["dispatch_sha256"]==sha(pack([args,code])),"changed rank job")
    return dict(number=n,dataset=ds,frames=frames,questions=questions,local=local,source=source,name=name,
                config=manifest["config_sha256"],commands=commands,script_sha256=code)


def check_models():
    models=read(K2.parent/"encoder_assets.json")
    require({m["repo"] for m in models}=={"intfloat/multilingual-e5-small","google/siglip-base-patch16-224"},
            "different encoders")
    for m in models:
        for x in m["files"]:
            p=ROOT/x["path"]
            require(p.resolve().is_relative_to((ROOT/".local/weights/016").resolve())
                    and p.stat().st_size==x["size"] and file_sha(p)==x["sha256"],"encoder changed")
    return sum(len(m["files"]) for m in models)


def closed(plan):
    """Fail before starting the CPU runner if the child data are still mutable."""
    n=plan["number"]-2
    base=K2.parent/"runs"/plan["local"]
    p=RECORDS/f"pc-{n}"/"closed"/"receipt.json"
    if not p.exists():return False
    r=read(p)
    require(r["number"]==n and r["run"]==plan["local"] and r["config"]==plan["config"]
            and r["records"]==8*plan["frames"] and r["predictions"]==file_sha(base/"predictions.jsonl")
            and read(base/"manifest.json")["config_sha256"]==plan["config"]
            and [(s["number"],s["exit"]) for s in r["steps"]]==[(n,0),(n+1,0)],"unconfirmed inputs")
    return True


def now():
    return datetime.now(timezone.utc).isoformat()


def run(plan,folder):
    require(closed(plan),"global/local comparison still open")
    require(not (K2/"reports"/plan["name"]).exists() and not (K2/".local/runs"/plan["name"]).exists(),
            "build already exists")
    folder.mkdir(parents=True,exist_ok=False)
    env={**os.environ,"CUDA_VISIBLE_DEVICES":"","HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1",
         "PYTHONIOENCODING":"utf-8","PYTHONPATH":str(K2.parent/".local/video")}
    for n,cmd in enumerate(plan["commands"],plan["number"]):
        log=folder/f"{n}.log"
        require(file_sha(ROOT/"experiments"/PROGRAM)==plan["script_sha256"],"program changed")
        event=dict(number=n,command=" ".join(cmd),script_sha256=plan["script_sha256"],started_utc=now())
        print("START",n,event["started_utc"],flush=True)
        begin=time.perf_counter()
        with log.open("xb") as out:
            proc=subprocess.run([sys.executable,"-B","-X","utf8","-u",str(ROOT/"experiments"/cmd[0]),*cmd[1:]],
                                cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
        event.update(seconds=time.perf_counter()-begin,finished_utc=now(),exit=proc.returncode,log_sha256=file_sha(log))
        with (folder/"events.jsonl").open("ab") as f:
            f.write(pack(event)+b"\n")
        print("EXIT",n,proc.returncode,round(event["seconds"],3),flush=True)
        require(proc.returncode==0,"review job "+str(n))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("number",type=int,choices=RUNS)
    cli.add_argument("--run",action="store_true",help="start the two registered commands once")
    a=cli.parse_args()
    plan=recipe(a.number,script_jobs())
    print(plan["name"],"encoder files",check_models(),"verified local inputs",closed(plan),flush=True)
    if a.run:run(plan,WORK/f"pc-{a.number}")
