"""Single-machine sequential runner for long benchmark calls, with idempotent stage replay."""
import argparse
from pathlib import Path
import os
import sys
import subprocess
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/"015"))
from sg_log import lock,packed,ROOT,stream_rows,sha,read,utc,digest,write

PROGRAMS={"core":"015/run_core.py","recognize":"016/recognition.py",
          "extra":"015/run_extra.py","extended":"016/extended.py","ego":"016/run_ego.py"}


def dispatch(plan):
    jobs=[s.split() for s in plan.read_text("utf8").splitlines() if s.strip() and not s.startswith("#")]
    if not jobs or any(job[0] not in PROGRAMS for job in jobs):
        raise ValueError("empty plan or unknown script")
    queue=ROOT/".local/scenegraph-jobs"/plan.stem
    with lock(ROOT/".local/scenegraph.queue.lock"):
        queue.mkdir(parents=True,exist_ok=True)
        events=queue/"events.jsonl"
        prior=list(stream_rows(events,True))
        done=set()
        def log(key,event,**props):
            item=dict(utc=utc(),key=key,event=event,pid=os.getpid(),**props)
            with events.open("ab") as f:
                f.write(packed(item)+b"\n")
                f.flush()
                os.fsync(f.fileno())
            print(item,flush=True)
        for e in prior:
            if e["event"]=="done":
                done.add(e["key"])
        for index,job in enumerate(jobs):
            script=HERE/PROGRAMS[job[0]]
            key=digest([job,sha(script)])
            if key in done:
                continue
            waiting=False
            while True:
                if (queue/"pause").exists():
                    log(key,"paused",job=job)
                    return
                try:
                    with lock(ROOT/".local/scenegraph.gpu.lock"):
                        break
                except OSError:
                    if not waiting:
                        log(key,"waiting_gpu",job=job)
                        waiting=True
                    time.sleep(5)
            cmd=[sys.executable,"-B","-u",str(script),*job[1:]]
            logfile=queue/(f"{index:03d}-"+key[:10]+".log")
            with logfile.open("ab") as logstream:
                child=subprocess.Popen(cmd,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=logstream,
                        stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                log(key,"start",job=job,child=child.pid,log=logfile.name)
                result=child.wait()
            log(key,"done" if result==0 else "error",job=job,exit=result,log=logfile.name)
            if result:
                raise SystemExit(result)
        log(digest(jobs),"drained",n=len(jobs))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("queue",type=Path)
    dispatch(p.parse_args().queue)
