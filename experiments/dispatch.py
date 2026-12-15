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
          "extra":"015/run_extra.py","extended":"016/extended.py","ego":"016/run_ego.py",
          "control":"015/run_controls.py","budget":"015/run_budget.py","staged":"016/staged.py",
          "timeline":"016/trajectory.py","requery":"016/requery.py",
          "translate":"016/probe_translate.py","scene":"016/independent_media/scene_probe/run_scene.py",
          "direction":"015/role_probe.py"}


def target(name):
    if name in PROGRAMS:
        return HERE/PROGRAMS[name]
    # Extension programs must be repository scripts, never files in an output directory.
    path=(HERE/name).resolve()
    allowed=any(path.is_relative_to((HERE/n).resolve()) for n in ("015","016"))
    if (not allowed or not path.is_file() or path.suffix!=".py"
            or any(x.lower() in (".local","runs","diagnostics") for x in path.parts)):
        raise ValueError("unknown script: "+name)
    return path


def read_plan(plan):
    jobs=[s.split() for s in plan.read_text("utf8").splitlines() if s.strip() and not s.lstrip().startswith("#")]
    if not jobs:
        raise ValueError("empty plan")
    for row in jobs:
        target(row[0])
    if len({tuple(job) for job in jobs})!=len(jobs):
        raise ValueError("duplicate stage in schedule")
    return jobs


def dispatch(plan):
    jobs=read_plan(plan)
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
        def pending(jobs):
            for idx,row in enumerate(jobs):
                script=target(row[0])
                key=digest([row,sha(script)])
                if key not in done:
                    yield idx,row,script,key
        while True:
            jobs=read_plan(plan)
            task=next(pending(jobs),None)
            if task is None:
                break
            index,job,script,key=task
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
                # Windows otherwise defaults to cp932 on redirected output, including tracebacks.
                child=subprocess.Popen(cmd,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=logstream,
                        env={**os.environ,"PYTHONIOENCODING":"utf-8"},
                        stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                log(key,"start",job=job,child=child.pid,log=logfile.name)
                result=child.wait()
            log(key,"done" if result==0 else "error",job=job,exit=result,log=logfile.name)
            if result:
                raise SystemExit(result)
            done.add(key)
        log(digest(jobs),"drained",n=len(jobs))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("queue",type=Path)
    dispatch(p.parse_args().queue)
