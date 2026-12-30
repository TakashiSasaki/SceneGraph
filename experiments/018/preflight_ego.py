"""Replay the 915 K2 inputs and check jobs 478-481 in a temporary checkout. No inference."""
import argparse
from datetime import datetime,timezone
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from capture import ROOT,WORK,require,sha,put,packed,read
from pc_archive import DEST,file_sha,script_jobs
from prepare import BASE,PREV,rank_code

def worker():
    source=(PREV/"worker.py").read_text("utf8")+"\n"+rank_code()
    scope={"SPEC":{"dataset":"ego"}}
    exec(compile(source,"018-ego-preflight","exec"),scope)
    return scope

def verify(q):
    row=read(DEST/"input-check.json")
    require(row["base"]==BASE and row["decoder"].startswith("DECODER 19.1.0 ") and
            (row["clips"],row["verified"],row["inference_calls"])==(8,915,0) and
            row["input_sha256"]==file_sha(ROOT/"experiments/016/inputs/ego.jsonl") and
            row["replay_sha256"]==sha(worker()["REPLAY_EGO"].encode()) and
            row["script_sha256"]=={str(n):q[n]["script_sha256"] for n in range(478,482)} and
            all(file_sha(ROOT/q[n]["script"])==q[n]["script_sha256"] for n in range(478,482)),
            "different input replay or search plan")
    elapsed=(datetime.fromisoformat(row["finished_utc"])-datetime.fromisoformat(row["started_utc"])).total_seconds()
    require(row["seconds"]>0 and abs(elapsed-row["seconds"])<2,"invalid replay time")

def check(media,record=False):
    target=DEST/"input-check.json"
    require(not record or not target.exists(),"input check already recorded")
    start=datetime.now(timezone.utc).isoformat()
    clock=time.perf_counter()
    code=worker()
    q=script_jobs()
    WORK.mkdir(exist_ok=True,parents=True)
    require(shutil.disk_usage(WORK).free>9*2**30,"need 9 GiB free for isolated replay")
    with tempfile.TemporaryDirectory(dir=WORK,prefix="rank-") as tmp:
        root=Path(tmp).resolve()
        require(root.parent==WORK.resolve(),"unexpected temporary directory")
        env=dict(os.environ,GIT_INDEX_FILE=str(root/"scratch.index"),CUDA_VISIBLE_DEVICES="",
                 OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",PYTHONUTF8="1")
        subprocess.run(["git","read-tree",BASE],cwd=ROOT,env=env,check=True)
        patterns=[":(glob)"+s[1:]+("**" if s.endswith("/") else "") for s in code["PATTERNS"]]
        paths=subprocess.check_output(["git","ls-files","-z","--",*patterns],cwd=ROOT,env=env)
        subprocess.run(["git","checkout-index","-z","--stdin","--prefix="+root.as_posix()+"/"],
                       cwd=ROOT,env=env,input=paths,check=True)
        code["normalize"](root)
        for n,command in enumerate(code["JOBS"],478):
            path=root/q[n]["script"]
            require(q[n]["command"]==command and file_sha(path)==q[n]["script_sha256"],"job pin "+str(n))
            if n in (478,480):
                subprocess.run([sys.executable,"-B","-X","utf8",str(path),"--help"],
                               cwd=root,env=env,check=True,stdout=subprocess.DEVNULL)
        clips=code["restore_videos"](root,media)
        require(len(clips)==8,"EgoViz source count")
        proc=subprocess.run([sys.executable,"-B","-X","utf8","-c",code["REPLAY_EGO"]],
                            cwd=root,env=env,check=True,text=True,stdout=subprocess.PIPE)
        print(proc.stdout.strip())
        require(proc.stdout.splitlines()[-1]=="REPLAY 915","missing verification")
        manifest=root/"experiments/016/inputs/ego.jsonl"
        report=dict(started_utc=start,finished_utc=datetime.now(timezone.utc).isoformat(),
                    seconds=time.perf_counter()-clock,base=BASE,input_sha256=file_sha(manifest),
                    script_sha256={n:q[n]["script_sha256"] for n in range(478,482)},
                    replay_sha256=sha(code["REPLAY_EGO"].encode()),clips=len(clips),verified=915,
                    decoder=proc.stdout.splitlines()[0],inference_calls=0)
        if record:put(target,packed(report))
        print("verified",BASE,"clips",len(clips),"jobs 478-481 inputs only")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--media",type=Path,default=ROOT/".local/data/ego016")
    parser.add_argument("--record",action="store_true",help="maintainer: record the first verified replay")
    args=parser.parse_args()
    check(args.media.resolve(),args.record)
