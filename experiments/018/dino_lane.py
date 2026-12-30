"""Standalone lane on one visible CUDA device; preserve the registered graph recipe."""
from pathlib import Path
from datetime import datetime,timezone
import collections, concurrent.futures, hashlib, json, os, subprocess, sys, time, zipfile
root=Path.cwd()
sys.path.insert(0,str(root/"experiments/016/frame_dino"))
import run_dino as w
import verify_dino
import run_core

def utc():return datetime.now(timezone.utc).isoformat()
def save(path,obj):
    data=(json.dumps(obj,sort_keys=True,ensure_ascii=False)+"\n").encode()
    with path.open("xb") as f:f.write(data)
    return hashlib.sha256(data).hexdigest()

def archive(folder,target):
    path=target/(folder.name+".zip")
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file() and p.name!="writer.lock":
                z.write(p,p.relative_to(folder).as_posix(),
                        compress_type=zipfile.ZIP_STORED if p.suffix==".npz" else zipfile.ZIP_DEFLATED)
    return dict(name=path.name,bytes=path.stat().st_size,sha256=w.sha(path))

def audit(job,folder,target):
    # Use the same deep audit as the registered 'verify' command, in a CPU-only process.
    start=time.perf_counter()
    out=target/(folder.name+".audit.json")
    proc=subprocess.run([sys.executable,"-B","-u",__file__,"audit",str(out),*job["args"]],
                        cwd=root,env={**os.environ,"CUDA_VISIBLE_DEVICES":""})
    elapsed=time.perf_counter()-start
    info=json.loads(out.read_bytes()) if out.exists() else {}
    return dict(verify=job["verify"],verify_exit=proc.returncode,verify_s=elapsed,
                audit=info,audit_sha256=w.sha(out) if out.exists() else None,archive=archive(folder,target))

def lane(index,jobs,target):
    import torch
    assert torch.cuda.device_count()==1 and torch.cuda.is_available()
    device=torch.cuda.get_device_name(0)
    print("DEVICE",index,device,"PARTS",len(jobs),flush=True)
    shell=run_core.shell
    def observed(*args):
        if args[0]=="nvidia-smi":
            return shell(args[0],"-i",index,*args[1:])
        return shell(*args)
    run_core.shell=observed
    ctor=w.d.Detector
    cached=[]
    def engine():
        if not cached:cached.append(ctor())
        return cached[0]
    w.d.Detector=engine
    results=[]
    pending=[]
    def complete(job,row,future):
        row.update(future.result())
        row.update(sealed_utc=utc())
        save(target/("job-%04d.json"%job["number"]),row)
        print("SEALED",index,row["number"],row["verify"],row["verify_exit"],
              row["audit"].get("images"),row["archive"]["bytes"],flush=True)
        results.append(row)
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as cpu:
            for job in jobs:
                while pending and pending[0][-1].done():complete(*pending.pop(0))
                folder,rows=w.partition(*job["args"])
                assert len(rows)==job["frames"] and not folder.exists()
                row=dict(**job,device=device,gpu=index,start_utc=utc(),loaded_here=not cached)
                print("JOB",index,job["number"],job["args"],len(rows),flush=True)
                sys.argv=[str(w.HERE/"run_dino.py"),"run",*job["args"]]
                t=time.perf_counter()
                try:
                    w.run("run",*job["args"])
                except BaseException:
                    if folder.exists():
                        save(target/(folder.name+".interrupted.json"),dict(**row,partial=archive(folder,target)))
                    raise
                row.update(run_s=time.perf_counter()-t,run_exit=0,end_utc=utc())
                row["summary"]=w.read(folder/"summary.json")
                row["model_loads"]=int(row["loaded_here"])
                print("INFERENCE",index,job["number"],round(row["run_s"],3),flush=True)
                pending.append((job,row,cpu.submit(audit,job,folder,target)))
            while pending:complete(*pending.pop(0))
    finally:
        for entry in pending:
            if entry[-1].done() and entry[-1].exception() is None:complete(*entry)
        save(target/("lane-"+index+".json"),results)
    assert len(results)==len(jobs) and len(cached)==1
    for row in results:
        a=row["audit"]; n=row["frames"]
        assert row["verify_exit"]==0 and a["deep"] and a["frames"]==a["images"]==a["planned"]==n
        assert a["records"]==2*n and a["queries"]==a.get("arrays",0)+a.get("failed_queries",0)==5*n

if __name__=="__main__":
    if sys.argv[1]=="audit":
        _,info=verify_dino.audit(*sys.argv[3:],deep=True)
        save(Path(sys.argv[2]),info)
    else:
        lane(sys.argv[1],json.loads(sys.argv[2]),Path(sys.argv[3]))
