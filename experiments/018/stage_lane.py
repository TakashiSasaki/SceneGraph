"""Isolated Linux adaptation of the registered 016 staged worker. Uses one visible GPU."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
import json,os,re,subprocess,sys,time,zipfile

ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/"experiments/016/frame_stage"))
import run_stage as w
import run_core
s=w.s

def utc():return datetime.now(timezone.utc).isoformat()
def put(p,obj):
    with p.open("xb") as f:f.write((json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n").encode())

def bind(c):
    pins=c["pins"]
    shell=run_core.shell
    def on_gpu(*args):
        return shell(args[0],"-i",c["index"],*args[1:]) if args[0]=="nvidia-smi" else shell(*args)
    run_core.shell=on_gpu
    w.require(c["device"]==on_gpu("nvidia-smi","--query-gpu=name","--format=csv,noheader"),"device changed")
    v=s.v
    v.BINARY=run_core.BINARY=Path(c["launcher"])
    for item in v.WEIGHTS:
        basename=Path(item["path"].replace("\\","/")).name
        key,=[k for k in pins if k.split("/")[-1]==basename]
        item["path"]=str(ROOT/".local/weights"/key)
        w.require(pins[key]==item["expected"] and Path(item["path"]).is_file(),"different model "+basename)
    def check():
        # The parent checked all 14 immutable files, including both Linux archives, against 017.
        w.require(w.sha(Path(c["server"]))==pins["linux/llama-server"],"different Linux server")
        return dict(pins)
    run_core.check_model_files=s.base.check_model_files=check
    w.require(v.SETTINGS==dict(temperature=0,seed=20261208,max_tokens=4096,cache_prompt=False,repeat_penalty=1.0),
              "different sampling settings")

def archive(folder,target):
    path=target/(folder.name+".zip")
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for p in sorted(folder.rglob("*")):
            if p.is_file() and p.name!="writer.lock":
                z.write(p,p.relative_to(folder).as_posix())
    return dict(name=path.name,bytes=path.stat().st_size,sha256=w.sha(path))

def verify(row,folder,target):
    args=[sys.executable,"-u","-B",str(w.HERE/"run_stage.py"),"verify",*row["args"]]
    if row["status"]["finished_frames"]!=row["frames"]:args.append("--partial")
    t=time.monotonic()
    p=subprocess.run(args,cwd=ROOT,env={**os.environ,"CUDA_VISIBLE_DEVICES":""},stdout=subprocess.PIPE)
    row.update(verify_s=time.monotonic()-t,verify_exit=p.returncode)
    row["archive"]=archive(folder,target)
    if p.returncode:
        put(target/f"failed-{row['number']:04d}.json",row)
        raise ValueError("stage verification failed "+str(row["number"]))
    audit=json.loads(p.stdout.decode("utf8").strip().splitlines()[-1])
    row.update(audit=audit,sealed_utc=utc())
    put(target/f"stage-{row['number']:04d}.json",row)
    done=row["status"]["finished_frames"]
    w.require(audit["run"]==folder.name and audit["order"]==row["order"] and
              audit["records"]//2==done and audit["frames_replayed"]==(audit["records"]+1)//2 and
              audit["all_complete"]==(done==row["frames"]),"incomplete audit")
    print("SEALED",row["number"],audit["all_complete"],audit["frames_replayed"],audit["outcomes"],flush=True)

def calculate(c,job,target):
    ds,clip_id,part,model=job["args"]
    clip,groups=w.capture(ds,clip_id)
    rows=groups[part]
    folder=w.location(w.run_name(*job["args"]))
    w.require(folder.name==job["name"] and len(rows)==job["frames"] and
              folder.exists()==("continued_from" in job),"stage selection")
    row=dict(**job,device=c["device"],gpu=c["index"],started=utc())
    before=time.monotonic()
    prior=(folder/"attempts.jsonl").stat().st_size if "continued_from" in job else 0
    original=w.entries
    call=s.Journal.execute
    class ReserveReached(Exception):pass
    def guarded(*a,**kw):
        if time.monotonic()>=c["hard"]:raise ReserveReached("close at task boundary for continuation")
        return call(*a,**kw)
    def packets(clip,frames):
        with closing(original(clip,frames)) as source:
            for _ in frames:
                if time.monotonic()>=c["soft"]:break
                yield next(source)
    def placed():
        log=server.folder/"server.log"
        text=log.read_text(encoding="utf-8",errors="replace")
        offload=re.findall(r"offloaded\s+(\d+)/(\d+)\s+layers",text)
        w.require(offload and "CUDA" in text,"offload log missing")
        loaded,total=map(int,offload[-1])
        w.require(loaded==total and loaded>0,"incomplete offload")
        row.update(loaded=loaded,total=total,startup=w.read(server.folder/"ready.json"),
                   server_folder=server.folder.name)
        print("READY",job["number"],loaded,total,row["startup"]["seconds"],flush=True)
    print("BEGIN",c["index"],job["number"],job["name"],len(rows),flush=True)
    sys.argv=[str(w.HERE/"run_stage.py"),"run",*job["args"]]
    base=w.design(ds,clip,part,model,rows)
    w.require(base["source_order_sha256"]==job["order"],"source order")
    server=None
    original_advance=w.advance
    def observe(j,cfg,clip,rows,instance):
        nonlocal server
        server=instance
        placed()
        return original_advance(j,cfg,clip,rows,instance)
    try:
        with w.recipe():
            with patch.object(w,"entries",packets),patch.object(w,"advance",observe),patch.object(s.Journal,"execute",guarded):
                try:
                    w.execute(folder,base,clip,rows)
                except ReserveReached:
                    row["time_reserve"]=True
            cfg=w.open_config(folder,base)
            status=w.status(folder,cfg)
        row.update(ended=utc(),status=status,run_s=time.monotonic()-before,run_exit=0)
        w.require(server is not None,"no server")
        done=status["finished_frames"]
        if done<=row.get("previous_frames",0):
            # A single frame can take longer than a short remaining GPU allocation.
            # Accept only new, journaled model calls after a previously verified pair.
            w.require(row.get("time_reserve") and prior and done==row["previous_frames"]>0,
                      "no sealed progress")
            with (folder/"attempts.jsonl").open("rb") as f:
                f.seek(prior)
                row["continued_calls"]=0
                for a in map(json.loads,f):
                    if a["event"]!="end":continue
                    aid=a["attempt_id"]
                    w.require(re.fullmatch("[a-f0-9]{32}",aid) and a["log_ref"]==f"raw/{aid[:2]}/{aid}",
                              "invalid attempt reference")
                    result=w.read(folder/a["log_ref"]/"output.json")["result"] or {}
                    row["continued_calls"]+=int(result.get("server")==row["server_folder"])
            w.require(row["continued_calls"]>0,"no new model call")
    except BaseException:
        if folder.exists():
            put(target/f"failed-{job['number']:04d}.json",dict(**row,partial=archive(folder,target)))
        raise
    print("INFERENCE",job["number"],status["finished_frames"],round(row["run_s"],2),flush=True)
    return row,folder

def lane(config):
    target=Path(config["target"])
    bind(config)
    results=[]
    with ThreadPoolExecutor(max_workers=1) as cpu:
        for j in config["jobs"]:
            if time.monotonic()>=config["soft"]-90:break
            for prev in results:
                if prev.done():prev.result()
            row,folder=calculate(config,j,target)
            results.append(cpu.submit(verify,row,folder,target))
            if row["status"]["finished_frames"]<j["frames"]:break
        for prev in results:prev.result()

if __name__=="__main__":lane(json.loads(sys.argv[1]))
