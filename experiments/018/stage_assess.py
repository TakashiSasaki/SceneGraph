"""Run the registered staged R1 search and replay jobs on a CPU in a fresh temporary checkout."""
import argparse
import csv
from datetime import datetime,timezone
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

import archives
from capture import RECORDS, ROOT, WORK, read, put, packed, require, safe, sha
from control import worker
from stage_archive import DEFAULT_RESERVE_MIB,check_space,process,rows
from stage_index import selected

EXP=Path("experiments/016")
DEST=EXP/"frame_one/reports"
PHASE={"k2":"base","shuffle":"shuffle","equal":"equal","rest":"all"}
NEEDS={"base":["k2"],"equal":["k2","equal"],"shuffle":["k2","shuffle"],"all":["k2","equal","rest","shuffle"]}

def inventory():
    ready={}
    for path in sorted(p for prefix in ("sg018-","sg021-") for p in RECORDS.glob(prefix+"*/stage-????.json")):
        r=read(path)
        if not r["audit"]["all_complete"]:continue
        a=path.with_name(f"archive-{r['number']:04d}.json")
        if not a.exists():continue
        require(r["archive"]==read(a)["archive"],"wrong stage receipt")
        key=tuple(r["args"])
        require(key not in ready,"completed twice")
        ready[key]=(path.parent.name,r)
    return ready

def sources(q,n,ready):
    ds,clip,part,model=q[n]["command"].split()[2:]
    selected(q,ds,n)
    phase=PHASE[part]
    needed=[(ds,clip,k,model) for k in NEEDS[phase]]
    if any(k not in ready for k in needed):return None
    group=[ready[k] for k in needed]
    require(ready[ds,clip,part,model][1]["number"]==n,"wrong search dependency")
    return group

def plan(q,n):
    ds,clip,part,model=q[n]["command"].split()[2:]
    phase=PHASE[part]
    for i,kind in enumerate(("staged-global","staged-local")):
        for skip in range(2):
            num=n+2+2*i+skip
            args=["016/frame_one/assess.py",ds,clip,phase,model,"--kind",kind]
            if skip==0:args.append("--save")
            require(q[num]["command"]==" ".join(args) and q[num]["script"]=="experiments/"+args[0] and
                    archives.file_sha(ROOT/q[num]["script"])==q[num]["script_sha256"],"unregistered analysis")
            yield num,args,DEST/clip/f"R1-{model}-{kind}"/phase

def result_hashes(root,folder,ds):
    target=root/folder
    hashes=read(target/"hashes.json")
    pins=[EXP/"frame_one/assess.py",EXP/"frame_one/split.py",EXP/"history.py",EXP/"bridge.py",
          EXP/"queries"/(ds+".jsonl"),EXP/(ds+"_frames.jsonl"),EXP/"frame_one/registration/summary.json"]
    keys=["metrics.tsv","last_ms.tsv","answers.json.gz","sources.json.gz"]
    if folder.name in ("shuffle","all"):keys.append("repeat.tsv")
    expected={p.name:archives.file_sha(root/p) for p in pins}
    for k in keys:
        data=(target/k).read_bytes()
        expected[k]=sha(data)
        if k.endswith(".gz"):json.loads(gzip.decompress(data))
    require(hashes==expected,"changed queries, scripts or results")
    return {name:archives.file_sha(target/name) for name in keys+["hashes.json"]}

def receipt_path(ready,n):
    rid,=[rid for rid,r in ready.values() if r["number"]==n]
    return RECORDS/rid/f"assessment-{n:04d}.json"

def refs(group):
    return [dict(run=rid,number=r["number"],sha256=r["archive"]["sha256"]) for rid,r in group]

def collect(q,complete):
    ready=inventory()
    for _,record in ready.values():
        n=record["number"]
        path=receipt_path(ready,n)
        if not path.exists():continue
        group=sources(q,n,ready)
        require(group and all(r["number"] in complete for _,r in group),"incomplete upstream")
        meta=read(path)
        require(meta["sources"]==refs(group) and len(meta["events"])==4,"wrong search group")
        seen={}
        for (num,args,folder),r in zip(plan(q,n),meta["events"],strict=True):
            require(num==r["number"] and q[num]["command"]==r["command"] and
                    q[num]["script_sha256"]==r["script_sha256"] and r["exit"]==0 and r["seconds"]>0 and
                    datetime.fromisoformat(r["start"])<=datetime.fromisoformat(r["end"]) and
                    sha(r["output"].encode())==r["output_sha256"],"wrong staged search event")
            require(r["files"]==result_hashes(ROOT,folder,args[1]),"unverified reports")
            if folder in seen:require(seen[folder]==r["output_sha256"],"replay changed")
            seen[folder]=r["output_sha256"]
            yield num,path.parent.name+"-pc",r["seconds"],path

def checkout(wd,env=None):
    namespace=worker()
    paths=namespace["PATTERNS"]+["/experiments/016/frame_one/registration/summary.json"]
    globs=[":(glob)"+s[1:]+("**" if s.endswith("/") else "") for s in paths]
    files=subprocess.check_output(["git","ls-files","-z","--",*globs],cwd=ROOT,env=env)
    subprocess.run(["git","checkout-index","--prefix="+wd.as_posix()+"/","-z","--stdin"],
                   input=files,cwd=ROOT,check=True,env=env)
    namespace["normalize"](wd)

def materialize(wd,zpath,*,reserve_mib=DEFAULT_RESERVE_MIB):
    """The registered assessor reads the journal and only the final record artifacts."""
    dst=wd/EXP/"frame_stage/runs"/zpath.stem
    require(not dst.exists() and dst.resolve()==dst,"unsafe extraction")
    with zipfile.ZipFile(zpath) as z:
        keys={"manifest.json","tasks.jsonl","artifacts.jsonl","attempts.jsonl","predictions.jsonl"}
        needed={a for t in rows(z,"tasks") if t["stage"]=="record" and t["state"]=="finished"
                for a in t["output_artifact_ids"]}
        keys.update(a["path"] for a in rows(z,"artifacts") if a["artifact_id"] in needed)
        check_space(wd,(z.getinfo(k).file_size for k in keys),reserve_mib)
        for name in keys:
            p=dst/archives.valid_name(name)
            p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(name) as src,p.open("xb") as out:shutil.copyfileobj(src,out)

def calculate(q,n,wd,planner=plan):
    env={**os.environ,"PYTHONPATH":str(ROOT/EXP/".local/video"),"CUDA_VISIBLE_DEVICES":"",
         "OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","PYTHONUTF8":"1"}
    events=[]
    for num,args,folder in planner(q,n):
        code=wd/q[num]["script"]
        require(archives.file_sha(code)==q[num]["script_sha256"],"different analysis source")
        start=datetime.now(timezone.utc).isoformat()
        t=time.perf_counter()
        v=subprocess.run([sys.executable,"-B","-X","utf8",str(code),*args[1:]],cwd=wd,env=env,
                         stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,check=True)
        seconds=time.perf_counter()-t
        end=datetime.now(timezone.utc).isoformat()
        files=result_hashes(wd,folder,args[1])
        events.append(dict(number=num,command=q[num]["command"],script_sha256=q[num]["script_sha256"],
                           start=start,end=end,seconds=seconds,exit=v.returncode,output=v.stdout.decode(),
                           output_sha256=sha(v.stdout),files=files))
        if args[-1]!="--save":
            require(events[-2]["output"]==events[-1]["output"] and events[-2]["files"]==files,"replay mismatch")
        print(num,round(seconds,2),v.stdout.decode().strip(),flush=True)
    return events

def compare_reports(temp,published,files):
    # Each gzip file has already been checked against its own native hash manifest.
    # A different zlib can change the envelope even for identical answer bytes.
    for name in files:
        left=(temp/name).read_bytes()
        right=(published/name).read_bytes()
        if name.endswith(".gz"):
            require(gzip.decompress(left)==gzip.decompress(right),"changed report content "+name)
        elif name=="hashes.json":
            def pins(b):
                return {k:h for k,h in json.loads(b).items() if not k.endswith(".gz")}
            require(pins(left)==pins(right),"changed report provenance")
        else:require(left==right,"changed report "+name)

def store_reports(q,n,wd,events,record,planner=plan,reference=None):
    for (num,args,folder),e in zip(planner(q,n),events,strict=True):
        if args[-1]=="--save":continue
        if not record:
            original,=[r for r in reference["events"] if r["number"]==num]
            require(result_hashes(ROOT,folder,args[1])==original["files"],"changed public report")
            compare_reports(wd/folder,ROOT/folder,e["files"])
            continue
        for name in e["files"]:
            data=(wd/folder/name).read_bytes()
            dst=ROOT/folder/name
            if not dst.exists():
                safe(gzip.decompress(data) if name.endswith(".gz") else data)
                dst.parent.mkdir(exist_ok=True,parents=True)
                with dst.open("xb") as f:f.write(data)
            require(dst.read_bytes()==data,"different published report "+name)

def run(q,n,cache=None,offline=False,record=False,*,reserve_mib=DEFAULT_RESERVE_MIB):
    require(type(reserve_mib) is int and reserve_mib>=0,"invalid disk reserve")
    ready=inventory()
    group=sources(q,n,ready)
    require(group,"missing verified partitions")
    target=receipt_path(ready,n)
    require(target.exists()!=record,"already recorded or missing replay target")
    WORK.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=WORK,prefix="assess-") as temp:
        wd=Path(temp).resolve()
        require(wd.parent==WORK.resolve(),"wrong checkout")
        check_space(wd,[],reserve_mib)
        checkout(wd)
        for rid,r in group:
            p=process(rid,r["number"],cache,offline,reserve_mib=reserve_mib)
            materialize(wd,p,reserve_mib=reserve_mib)
        events=calculate(q,n,wd)
        store_reports(q,n,wd,events,record,reference=None if record else read(target))
        if record:put(target,packed(dict(sources=refs(group),events=events)))

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("number",type=int,nargs="*")
    cli.add_argument("--cache",type=Path)
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--record",action="store_true",help="maintainer: store previously unrecorded reports")
    cli.add_argument("--reserve-mib",type=int,default=DEFAULT_RESERVE_MIB,help="free margin when downloading or extracting each archive, in MiB (default 5120)")
    a=cli.parse_args()
    with (ROOT/"catalog/queue.tsv").open(encoding="utf-8-sig",newline="") as f:
        q={int(row["number"]):row for row in csv.DictReader(f,delimiter="\t")}
    if not a.number:
        ready=inventory()
        for rid,r in ready.values():
            n=r["number"]
            print(n,"ready" if sources(q,n,ready) else "waiting","recorded" if receipt_path(ready,n).exists() else "")
    for n in a.number:run(q,n,a.cache,a.offline,a.record,reserve_mib=a.reserve_mib)
