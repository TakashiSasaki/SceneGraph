"""Time-aligned Colab/PC activity. Recompute with published logs only and no cloud account."""
import argparse
import csv
from datetime import datetime,timezone
import gzip
import hashlib
import json
from pathlib import Path

from compare import check, frozen, tsv
from long_runs import BASE, HERE, read

FIRST="sg021-tum-q-20261231-b1"
LAST="sg021-tum-g-20270101-j2"
SYSTEMS={
    "Q":("1363","sg018-stage-tum-20261231-a3","sg021-tum-q-20270101-g1"),
    "G":("944","sg018-stage-tum-20261231-a4",LAST),
}
LAST_PC=13778


def tick(s):
    t=datetime.fromisoformat(s)
    check(t.utcoffset() is not None,"missing timezone")
    d=t-datetime(1970,1,1,tzinfo=timezone.utc)
    return (d.days*86400+d.seconds)*1000000+d.microseconds


def span(row):
    end=tick(row["end_utc"])
    begin=tick(row["start_utc"]) if row.get("start_utc") else end-round(float(row["duration_s"])*1e6)
    check(end>begin,"inverted request")
    return begin,end


def merged(intervals,window):
    lo,hi=window
    out=[]
    for left,right in sorted(intervals):
        check(left<right,"invalid interval")
        a,b=max(left,lo),min(right,hi)
        if a>=b:continue
        if out and a<=out[-1][1]:out[-1]=(out[-1][0],max(b,out[-1][1]))
        else:out.append((a,b))
    return out


def seconds(xs):
    return sum(b-a for a,b in xs)/1e6


def overlap(left,right):
    i=j=total=0
    while i<len(left) and j<len(right):
        a,b=left[i]
        c,d=right[j]
        total+=max(0,min(b,d)-max(a,c))
        if b<=d:i+=1
        else:j+=1
    return total/1e6


def pc613():
    seen=set()
    manifest=None
    for path in sorted((BASE/"pc-613/prefix").glob("*.jsonl.gz")):
        if len(seen)==LAST_PC:break
        with gzip.open(path,"rb") as f:
            h=json.loads(next(f))
            manifest=manifest or h["manifest"]
            check(h["first"]==len(seen)+1 and h["manifest"]==manifest,"PC prefix gap or changed plan")
            digest=hashlib.sha256()
            for line in f:
                digest.update(line)
                end=json.loads(line)["end"]
                check(end["event"]=="end" and end["attempt_id"] not in seen,"PC duplicate")
                seen.add(end["attempt_id"])
                yield dict(end_utc=end["utc"],duration_s=end["duration_s"],attempt=end["attempt_id"])
            check(h["through"]==len(seen) and h["body"]==digest.hexdigest(),"PC prefix integrity")
    check(len(seen)==LAST_PC,"incomplete PC history")


def table(path):
    with open(path,encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def compute():
    start=json.loads((BASE/FIRST/"result.json").read_bytes())["started_utc"]
    end=json.loads((BASE/LAST/"result.json").read_bytes())["finished_utc"]
    window=tick(start),tick(end)
    wall=seconds([window])
    intervals=[r for r in table(BASE.parent.parent/"021/timing.tsv")
               if r["platform"]=="Colab" and window[0]<=tick(r["start"])<window[1]]
    runs={r["run"] for r in intervals}
    check(len(runs)==len(intervals)==27 and all(r["devices"]=="Tesla T4" for r in intervals),"run scope")
    workers=[]
    for run in runs:
        r=json.loads((BASE/run/"result.json").read_bytes())
        check(r["success"] and r["run_id"]==run,"invalid run")
        workers.append((tick(r["started_utc"]),tick(r["finished_utc"])))
    workers=merged(workers,window)
    locals_=[x for n in [482,610] for x in read(Path(f"pc-{n}/closed/calls.tsv.gz"))]+list(pc613())
    check(len({x["attempt"] for x in locals_})==len(locals_),"PC duplicate")
    pc=merged([span(x) for x in locals_],window)
    check(pc[0][0]==window[0] and pc[-1][1]==window[-1],"PC window not covered")
    rates={(r["model"],r["subset"]):float(r["decode_tokens_per_s"])
           for r in table(HERE/"long-runs.tsv") if r["platform"]=="PC"}
    fixed={}
    for kind,name in [("joint","direct-comparison.tsv"),("pair","comparison.tsv")]:
        fixed[kind]={r["model"]:float(r["pc_speed_ratio"]) for r in
                     table(HERE/"records/sg022-fixed-20270101-a3"/name) if r["subset"]=="all"}
    frames=table(BASE.parent.parent/"021/continuations.tsv")
    details=[]
    attempts=[]
    outcomes=[]
    for model,(job,previous,final) in SYSTEMS.items():
        a,b=[read(Path(name)/f"calls-{int(job):04d}.tsv.gz") for name in [previous,final]]
        check(a and b[:len(a)]==a,"Kaggle input changed")
        added=b[len(a):]
        check(all(x["model"]==model for x in added),"wrong model")
        rows=[x for x in frames if x["run"] in runs and x["number"]==job]
        check(rows[-1]["run"]==final and len(added)==sum(int(x["calls"]) for x in intervals
              if x["run"] in {r["run"] for r in rows}),"continuation boundaries")
        tokens=sum(int(r["generated_tokens"] or 0) for r in added)
        good=[r for r in added if r["outcome"]=="ok"]
        ok_tokens=sum(int(r["generated_tokens"] or 0) for r in good)
        t=sum(float(r["duration_s"]) for r in added)
        parts={}
        for r in added:
            label=r["outcome"]
            if r["generated_tokens"]=="4096":
                check(label=="truncated","new outcome at token limit")
                label="4096_periodic" if int(r["repeat_period_at_limit"]) else "4096_no_match"
            elif label=="truncated":label="other_truncation"
            parts.setdefault(label,[]).append(float(r["duration_s"]))
        for label,durations in sorted(parts.items()):
            outcomes.append(dict(model=model,number=job,outcome=label,count=len(durations),
                                 attempt_s=sum(durations),pct_of_model_time=100*sum(durations)/t))
        details.append(dict(model=model,number=job,calls=len(added),ok_calls=len(good),
                       added_frames=sum(int(r["added"]) for r in rows),
                       added_both_ok=sum(int(r["new_both_ok"]) for r in rows),
                       tokens=tokens,ok_tokens=ok_tokens,attempt_s=t,
                       ok_attempt_s=sum(float(r["duration_s"]) for r in good),
                       pc_decode_est_s=tokens/rates[model,"all"],
                       pc_ok_decode_est_s=ok_tokens/rates[model,"all"],
                       pc_long_decode_est_s=tokens/rates[model,"4096"],
                       pc_joint_est_s=t/fixed["joint"][model],pc_pair_est_s=t/fixed["pair"][model]))
        attempts.extend(added)
    colab=merged([span(x) for x in attempts],window)
    check(len({r["attempt"] for r in attempts})==len(attempts),"duplicate Colab request")
    check(abs(overlap(workers,colab)-seconds(colab))<0.01,"request outside its workers")
    check(abs(sum(float(x["request_s"]) for x in intervals)-seconds(colab))<1,"request times disagree")
    both=overlap(pc,colab)
    data=dict(start_utc=start,end_utc=end,wall_s=wall,workers=len(runs),
              worker_s=seconds(workers),pc_s=seconds(pc),colab_s=seconds(colab),both_s=both,
              pc_only_s=seconds(pc)-both,colab_only_s=seconds(colab)-both,
              neither_s=wall-seconds(pc)-seconds(colab)+both,both_of_colab_pct=100*both/seconds(colab))
    for k in details[0]:
        if k not in ("model","number"):data[k]=sum(d[k] for d in details)
    return data,details,outcomes


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    data,details,outcomes=compute()
    for name,rows in [("overlap.tsv",[data]),("overlap-models.tsv",details),("overlap-outcomes.tsv",outcomes)]:
        raw=tsv(rows)
        frozen(HERE/name,raw,args.write)
        print(raw.decode().strip())
