"""Verify per-stage timing, one-time DINO initialization and sampled GPU use without a model."""
import argparse
import csv
from datetime import datetime
import gzip
import json
import math
from pathlib import Path
from statistics import mean,median

from evidence_layout import K2_STAGE
from restore import ROOT
from tum_lookup import check,tsv,write_or_verify,unique

DEST=Path(__file__).resolve().parent/"inventory/k2-detection"
JOURNAL=ROOT/".local/replay-logs/development-01-452-457/events.jsonl"
LIVE=ROOT/".local/scenegraph-jobs/development-01/events.jsonl"
JOBS={"tum":(451,["recognize","tum-k2-v1","tum","all","prepare","D"]),
      "ego":(452,["ego","ego-k2-v1","all","prepare","D"]),
      "tum-gap":(453,["016/k2_deadline/supplement.py","D","tum"]),
      "ego-gap":(455,["016/k2_deadline/supplement.py","D","ego"])}
TIME=("job_start","d_start","loaded_at","d_stop","job_stop")


def seconds(a,b):
    delta=(datetime.fromisoformat(b)-datetime.fromisoformat(a)).total_seconds()
    check(delta>=0,"clock discontinuity")
    return delta


def raw(key,seal,original=False):
    ix,command=JOBS[key]
    run=seal["run"]
    folder=ROOT/K2_STAGE/run
    journal=JOURNAL
    if original:
        ex=ROOT/"experiments/016"
        folder=(ex/"k2_deadline/.local" if key.endswith("-gap") else ex)/"runs"/run
        journal=LIVE
    def read(path):
        with path.open("rb")as f:
            for row in f:
                yield json.loads(row)
    def rows(name):
        for row in read(folder/(name+".jsonl")):
            check(row["run_id"]==run,"wrong run")
            yield row
    selected=[]
    for job in read(journal):
        if job["event"]in ("start","done")and job["job"]==command and job["log"].startswith(str(ix)+"-"):
            selected.append(job)
            if job["event"]=="done":
                break
    a,b=selected
    check(a["event"]=="start" and b["event"]=="done" and b["exit"]==0 and a["key"]==b["key"] and
          a["log"]==b["log"],"job is open")
    model,=rows("model")
    env=model["environment"]
    check(model["model"]=="Grounding DINO Tiny","model identity")
    start,end=[t for t in rows("checks")if t["stage"]=="D"]
    check(start["event"]=="start" and end["event"]=="end","wrong stage")
    gpu=[]
    for g in rows("gpu"):
        if g["stage"]=="D":
            check(g["fields"]==["MiB","percent","C"],"GPU fields")
            mib,pct,temp=map(int,g["values"].split(","))
            gpu.append(dict(utc=g["utc"],mib=mib,pct=pct,celsius=temp))
    other=[t["duration_s"]for t in rows("attempts") if t["event"]=="end" and t["task_id"].startswith("R2-")]
    check(len(other)==seal["exports"],"postprocessing size")
    return dict(run=run,log=a["log"],model=model["model"],job_start=a["utc"],job_stop=b["utc"],d_start=start["utc"],
                d_stop=end["utc"],loaded_at=model["utc"],load_seconds=env["load_seconds"],device=env["device"],
                cuda=env["cuda"],torch=env["torch"],transformers=env["transformers"],post_s=math.fsum(other),
                post=len(other),samples=gpu)


def summarize(key,clock,seal,ledger):
    i,job=JOBS[key]
    check(clock["run"]==seal["run"] and clock["log"].startswith(str(i)+"-") and
          clock["post"]==seal["exports"]and clock["model"]=="Grounding DINO Tiny" and
          seal["calls"]==len(unique(ledger,"attempt"))==len(ledger)==5*seal["frames"] and
          all(v["run"]==seal["run"]for v in ledger),"wrong registration")
    t=[clock[k] for k in TIME]
    check(t==sorted(t)and t[1]<=ledger[0]["start"]<=t[2]<=ledger[0]["stop"]and ledger[-1]["stop"]<=t[-2],
          "wrong order")
    samples=clock["samples"]
    check(samples and all(0<=g["pct"]<=100 and g["mib"]>=0 and t[1]<=g["utc"]<=t[-2]for g in samples),
          "invalid sample")
    intervals=[seconds(a["utc"],b["utc"]) for a,b in zip(samples,samples[1:])]
    durations=[float(r["seconds"])for r in ledger]
    check(all(v>0 and math.isfinite(v)for v in durations) and
          all(a["start"]<=a["stop"]<=b["start"] for a,b in zip(ledger,ledger[1:])),"overlap")
    total=seconds(t[0],t[-1])
    stage=seconds(t[1],t[-2])
    load=clock["load_seconds"]
    check(0<load<=durations[0]and 0<math.fsum(durations)<=stage<=total and len(intervals)>0,
          "time budget")
    return dict(dataset=key,run=seal["run"],job=i+1,frames=seal["frames"],calls=len(durations),
                job_s=total,stage_s=stage,before_s=seconds(t[0],t[1]),after_s=seconds(t[-2],t[-1]),
                loads=1,load_s=load,load_pct=100*load/total,first_call_s=durations[0],call_median_s=median(durations),
                call_sum_s=math.fsum(durations),post_s=clock["post_s"],samples=len(samples),
                sample_interval_s=median(intervals),gpu_mean_pct=mean(s["pct"]for s in samples),
                gpu_median_pct=median(s["pct"]for s in samples),gpu_zero=sum(s["pct"]==0 for s in samples),
                gpu_max_mib=max(s["mib"]for s in samples),temp_max_c=max(s["celsius"]for s in samples))


def tables(raw_log=False,original=False,save=False,sets=tuple(JOBS)):
    results=[]
    for key in sets:
        folder=DEST/key
        seal=json.loads((folder/"boundary.json").read_bytes())
        with gzip.open(folder/"detections.tsv.gz","rt",encoding="utf8",newline="")as f:
            calls=list(csv.DictReader(f,delimiter="\t"))
        if raw_log:
            snapshot=raw(key,seal,original)
            blob=(json.dumps(snapshot,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n").encode()
            write_or_verify(folder,{"telemetry.json":blob},save)
        clock=json.loads((folder/"telemetry.json").read_bytes())
        row=summarize(key,clock,seal,calls)
        results.append({k:f"{v:.4f}"if isinstance(v,float)else v for k,v in row.items()})
    return {"timing.tsv":tsv(results)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw",action="store_true")
    p.add_argument("--original",action="store_true",help="read completed production jobs before any further inference")
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    check(not a.original or a.raw,"use --original with --raw")
    write_or_verify(DEST,tables(a.raw,a.original,a.save),a.save)
