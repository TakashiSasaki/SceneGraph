"""Reconcile every archived common summary with the task and physical-attempt ledgers.

Only approved archives are opened, and only the index and necessary members are read.
No extraction, model, network, or private run directories.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile

from condition_proof import SRC, check, digest, table

LAST = SRC/"journal_ends.tsv"
TIMES = SRC/"journal_stages.tsv"
TERMINAL = {"finished","reused","upstream_failed"}


def source(name):
    return table((SRC/(name+".tsv")).read_bytes())


def indices(directory, files, full):
    kept = {}
    for spec in files:
        name = spec["package"]
        path = directory/(name+".zip")
        if full:
            with path.open("rb") as f:
                check(hashlib.file_digest(f,"sha256").hexdigest()==spec["archive_sha256"], name)
        with ZipFile(path) as z:
            index=z.read("index.json")
            check(digest(index)==spec["index_sha256"],"index "+name)
            for key,sha,n in json.loads(index):
                if key.endswith(("/tasks.jsonl","/attempts.jsonl","/summary.json")):
                    check(kept.setdefault(key,(sha,n,name))[:2]==(sha,n), "conflicting evidence "+key)
    return kept


def content(directory, loc):
    sha,n,pkg=loc
    with ZipFile(directory/(pkg+".zip")) as z:
        data=z.read("sha256/"+sha)
    check(len(data)==n and digest(data)==sha,"member "+pkg)
    return data


def stream(directory, token, name):
    if not token:
        return
    sha,size,pkg=token
    h=hashlib.sha256()
    length=0
    with ZipFile(directory/(pkg+".zip")) as z,z.open("sha256/"+sha) as f:
        for line in f:
            check(line.endswith(b"\n"),"partial line "+pkg)
            length+=len(line)
            h.update(line)
            row=json.loads(line)
            check(row["run_id"]==name,"mixed run "+name)
            yield row
    check(h.hexdigest()==sha and length==size,"changed log "+pkg)


def rollup(tasks):
    states=Counter(t[0] for t in tasks)
    outputs=Counter(t[1] for t in tasks)
    return states,outputs


def stats(tasks):
    st,oc=rollup(tasks)
    return dict(tasks=len(tasks),finished=st["finished"],reused=st["reused"],
                upstream_failed=st["upstream_failed"],open=sum(v for k,v in st.items() if k not in TERMINAL),
                ok=oc["ok"],invalid=oc["invalid"],truncated=oc["truncated"],incomplete=oc["incomplete"],
                other=len(tasks)-sum(oc[k] for k in ("ok","invalid","truncated","incomplete")))


def timing(entries):
    values=sorted(t for _,t in entries if t is not None)
    def q(p):
        return values[math.ceil(p*len(values))-1] if values else "-"
    return dict(ends=len(entries),measured=len(values),attempt_ok=sum(s=="ok" for s,_ in entries),
                total_us=sum(values) if values else "-",median_us=q(.5),p95_us=q(.95),max_us=q(1))


def analyze(summary, tasks, attempts):
    name=summary["run_id"]
    current={}
    prefixes=summary["events"]
    last=0
    latest="-"
    after=[]
    def verify_counts():
        st,oc=rollup(current.values())
        check(summary["states"]==dict(st) and summary["outcomes"]==dict(oc) and
              summary["logical_tasks"]==len(current),"state mismatch "+name)
    if not prefixes:
        verify_counts()
    for i,t in enumerate(tasks,1):
        k=t["task_id"]
        check(t["event_seq"]==i,"event gap "+name)
        value=(t["state"],t.get("outcome","pending"),t["stage"],t.get("selected_attempt_id"),
               t.get("reused_from",k))
        if k in current:
            check(current[k][2]==t["stage"],"stage changed "+k)
        current[k]=value
        if i==prefixes:
            verify_counts()
        if i>prefixes:
            after.append(k)
        last=i
        latest=t["utc"]
    check(last>=prefixes,"missing task history "+name)
    started,closed={},{}
    stages=defaultdict(list)
    durations=defaultdict(list)
    physical=defaultdict(int)
    for event in attempts:
        key=event["task_id"]
        aid=event["attempt_id"]
        step=current[key][2]
        if event["event"]=="start":
            check(aid and aid not in started,"repeated attempt "+name)
            started[aid]=key
            physical[step]+=1
        else:
            check(event["event"]=="end" and started.get(aid)==key and aid not in closed,
                  "orphan end "+name)
            closed[aid]=event["outcome"]
            s=event.get("duration_s")
            check(s is None or (math.isfinite(s) and s>=0),"invalid seconds "+name)
            durations[step].append((closed[aid],None if s is None else round(s*1e6)))
    for key,item in current.items():
        state,outcome,stage,aid,original=item
        stages[stage].append(item)
        if state in ("finished","reused"):
            check(aid and started.get(aid)==original and closed.get(aid)==outcome,
                  "wrong selected attempt "+name+" "+key)
    check(summary["attempts"]<=len(started) and summary["attempt_ends"]<=len(closed),
          "missing attempts "+name)
    details=[]
    for stage,items in sorted(stages.items()):
        details.append(dict(stage=stage,**stats(items),starts=physical[stage],
                            **timing(durations[stage]),unclosed=physical[stage]-len(durations[stage])))
    extra=last-prefixes
    tail=dict(summary_events=prefixes,events=last,later_events=extra,later_tasks=len(set(after)),
              extra_attempts=len(started)-summary["attempts"],extra_ends=len(closed)-summary["attempt_ends"],
              **stats(current.values()),starts=len(started),ends=len(closed),unclosed=len(started)-len(closed),
              last_task_utc=latest)
    return tail,details


def run(directory, full):
    idx=indices(directory,source("archive_indices"),full)
    ends,logs=[],[]
    for item in source("archive_runs"):
        path=item["path"]
        root=path.rsplit("/",1)[0]
        check(idx[path][0]==item["sha256"],path)
        car=json.loads(content(directory,idx[path]))
        run_id=car["run_id"]
        t=idx.get(root+"/tasks.jsonl")
        a=idx.get(root+"/attempts.jsonl")
        tail,details=analyze(car,stream(directory,t,run_id),stream(directory,a,run_id))
        base=dict(path=path,source=item["source"],name=run_id)
        ends.append(dict(**base,**tail,task_zip=t[2] if t else "-",task_sha256=t[0] if t else "-",
                         attempt_zip=a[2] if a else "-",attempt_sha256=a[0] if a else "-",
                         summary_sha256=idx[path][0]))
        logs.extend(dict(**base,**d) for d in details)
        if tail["later_events"] or tail["extra_ends"] or tail["extra_attempts"]:
            print(path,tail["later_events"],tail["extra_attempts"],tail["extra_ends"],
                  item["open"],"->",tail["open"],flush=True)
    return ends,logs


def blob(rows):
    out=io.StringIO()
    w=csv.DictWriter(out,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode("utf8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives",type=Path,required=True)
    parser.add_argument("--hash-zips",action="store_true")
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    ends,logs=run(args.archives,args.hash_zips)
    for target,data in ((LAST,ends),(TIMES,logs)):
        checked=blob(data)
        if args.write:
            target.write_bytes(checked)
        check(target.read_bytes().replace(b"\r\n",b"\n")==checked,"changed "+target.name)
        print(target.name,len(data),sum(r["starts"] for r in data),sum(r["unclosed"] for r in data))


if __name__=="__main__":
    main()
