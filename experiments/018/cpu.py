"""Run a selected CPU-only segment against the immutable development-01 recipe."""
from pathlib import Path
from datetime import datetime,timezone
import csv,hashlib,json,os,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[2]
JOBS={"checks":(*range(483,492),539,578),"base":(*range(622,650),609,612),"frozen":tuple(range(492,499)),
      "r5":(1102,), "ego-local":(617,), "box-equal":(762,763,764,765)}
def now():return datetime.now(timezone.utc).isoformat()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run(folder,group="checks",workspace=ROOT):
    if group=="frozen" and workspace.resolve()==ROOT:
        raise ValueError("use the frozen DINO snapshot via frozen_ego.py")
    with (ROOT/"catalog/queue.tsv").open(encoding="utf-8-sig",newline="") as f:
        rows={int(r["number"]):r for r in csv.DictReader(f,delimiter="\t")}
    folder.mkdir(parents=True,exist_ok=False)
    env={**os.environ,"CUDA_VISIBLE_DEVICES":"","OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1",
         "MKL_NUM_THREADS":"1","PYTHONIOENCODING":"utf-8"}
    env["PYTHONPATH"]=str(ROOT/"experiments/016/.local/video")
    failures=[]
    for n in JOBS[group]:
        job=rows[n]
        script,*args=job["command"].split()
        path=workspace/"experiments"/script
        if not ((not args and script in ("016/frame_dino/schedule_dino.py","016/frame_mix/schedule.py"))
                or (script=="016/frame_dino/run_dino.py" and len(args)==4 and args[0]=="verify" and
                    (args[1]=="tum" or args[2]=="ego_7115c084e3af" or (group=="frozen" and args[1]=="ego" and args[3]=="k2")))
                or (script=="016/frame_one/assess.py" and args[2]=="base" and args[3] in ("Q","G")
                    and (args[0]=="tum" or args[1]=="ego_7115c084e3af") and args[4:] in ([],["--save"]))
                or (group=="box-equal" and script=="016/frame_one/assess.py" and
                    args==["ego","ego_7115c084e3af","equal","Q" if n<764 else "G"]+
                    (["--save"] if n%2==0 else []))
                or (n==1102 and script=="016/stage_lookup/lookup.py" and args==["register"])
                or (n==617 and script=="016/local_compare/run.py" and args==["prepare","ego-k2-v1","ego-k2-local-v1"])
                or (script=="016/local_compare/run.py" and args in (
                    ["prepare","box-k2-v1","box-k2-local-v1","--families","R4"],
                    ["prepare","tum-k2-v1","tum-k2-local-v1"]))):
            raise ValueError("not a registered CPU job")
        if sha(path)!=job["script_sha256"] or path!=workspace/job["script"]:
            raise ValueError("recipe has changed")
        if n==617:
            if json.loads((workspace/"experiments/016/runs/ego-k2-v1/summary.json").read_bytes())["first_open"] is not None:
                raise ValueError("wait for job 477 to close")
        log=folder/f"{n}.log"
        entry=dict(number=n,command=job["command"],script_sha256=sha(path),started_utc=now())
        print("START",n,entry["started_utc"],flush=True)
        t=time.perf_counter()
        with log.open("xb") as out:
            p=subprocess.run([sys.executable,"-B","-X","utf8","-u",str(path),*args],cwd=workspace,env=env,
                             stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT)
        entry.update(seconds=time.perf_counter()-t,finished_utc=now(),exit=p.returncode,log_sha256=sha(log))
        with (folder/"events.jsonl").open("a",encoding="utf8",newline="\n") as stream:
            stream.write(json.dumps(entry,sort_keys=True)+"\n")
        print("EXIT",n,p.returncode,round(entry["seconds"],2),flush=True)
        if p.returncode:failures.append(n)
    if failures:raise RuntimeError(f"review failed jobs {failures}")

if __name__=="__main__":run(Path(sys.argv[1]),*sys.argv[2:])
