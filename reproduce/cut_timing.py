"""CPU encoder calls within each original query-time comparison. All durations are seconds."""
import argparse
from collections import Counter
from datetime import datetime
import math
import json

import cut_metrics as c
from tum_lookup import check,sha,tsv,unique,write_or_verify

NAMES={"e5":"intfloat/multilingual-e5-small","siglip":"google/siglip-base-patch16-224"}
IDS={v:k for k,v in NAMES.items()}


def elapsed(a,b):
    return (datetime.fromisoformat(b)-datetime.fromisoformat(a)).total_seconds()


def tables(job,v):
    p,raw=c.case(job["clip"],job["quarter"],v)
    meta=json.loads((p/"receipt.json").read_bytes())
    check(all((raw/q).resolve()==raw/q and sha((raw/q).read_bytes())==h for q,h in meta["ledger"].items()),
          "wrong CPU journal "+p.name)
    man=json.loads((raw/"manifest.json").read_bytes())
    cfg=man["config"]
    check(cfg["cpu"] and man["run_id"]==meta["name"]==p.name and
          cfg==json.loads((p/"registry.json").read_bytes()),"wrong CPU trial")
    stream=list(c.data.stream(raw/"attempts.jsonl"))
    tasks={q["task_id"]:q for q in c.data.stream(raw/"tasks.jsonl")}
    starts=unique([x for x in stream if x["event"]=="start"],"attempt_id")
    ends=unique([x for x in stream if x["event"]=="end"],"attempt_id")
    check(starts.keys()==ends.keys() and len(stream)==2*len(starts) and len(tasks)==meta["tasks"],"open calls")
    loads=list(c.data.stream(raw/"load.jsonl"))
    times=Counter()
    counts=Counter()
    for x in loads:
        k=IDS[x["model"]]
        check(x["run_id"]==p.name and math.isfinite(x["seconds"])and x["seconds"]>0,"bad load")
        counts[k]+=1
        times[k]+=x["seconds"]
    sub=Counter()
    sizes=Counter()
    for task in tasks.values():
        key=task["selected_attempt_id"],
        a,b=starts[key],ends[key]
        check(a["task_id"]==b["task_id"]==task["task_id"] and task["outcome"]==b["outcome"]=="ok"and
              0<=elapsed(a["utc"],b["utc"]) and b["duration_s"]>0,"bad selected attempt")
        kind=task["task_id"].split("/")[1]
        sub[kind]+=b["duration_s"]
        sizes[kind]+=task["meta"]["size"]
    check(dict(sizes)==cfg["inputs"] and len(tasks)==sum(math.ceil(n/cfg["batch"])for n in sizes.values()),
          "batch sizes")
    delay=sum(b["duration_s"]for b in ends.values())
    seconds=elapsed(min(x["utc"]for x in starts.values()),max(x["utc"] for x in ends.values()))
    check(0<=sum(times.values())<=delay and delay<=seconds+.1,"duration accounting")
    values=dict(dataset=job["dataset"],clip=job["clip"],quarter=job["quarter"],variant=v,trial=p.name,
        reused_trial=int(job["clip"]==c.BOX and (job["quarter"],v)in c.OLD),
        at_ms=job["at_ms"],frames=len(job[v]),batch=cfg["batch"],batches=len(tasks),
        attempts=len(starts),failed=sum(v["outcome"]!="ok"for v in ends.values()),
        texts=sizes["e5"],captions=sizes["captions"],image_inputs=sizes["images"],
        e5_loads=counts["e5"],siglip_loads=counts["siglip"],e5_load_s=times["e5"],siglip_load_s=times["siglip"],
        e5_s=sub["e5"],captions_s=sub["captions"],images_s=sub["images"],
        sum_s=delay,span_s=seconds,load_fraction=sum(times.values())/delay)
    return {k:round(t,6)if type(t)is float else t for k,t in values.items()}


def audit(only=None,first=False):
    reports=[]
    for job in c.plan():
        if (only and only!=job["clip"])or(first and job["clip"]not in c.FIRST):
            continue
        for v in ("causal","control")if job["quarter"]!=4 else ("causal",):
            reports.append(tables(job,v))
    check(len(unique(reports,"trial"))==(7 if only else 21 if first else 98),"scope")
    return reports


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--only")
    parser.add_argument("--first",action="store_true")
    args=parser.parse_args()
    check(not(args.only and args.first),"one selection")
    results=audit(args.only,args.first)
    if args.only:
        check(not args.save,"no partial saves")
        print(tsv(results).decode())
    else:
        write_or_verify(c.DEST/"first" if args.first else c.DEST,{"cost.tsv":tsv(results)},args.save)
