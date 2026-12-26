"""Recorded runtimes and exact detector-input overlap for the two 016 TUM pilot runs."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from statistics import median, mean

from tum_lookup import EX, DEST, check, fingerprint, sha, tsv, write_or_verify

PHASES = ("propose","D","verify")
MODELS = {"zones","objects","names","review","relationships","read"}


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open("rb") as f:
        return [json.loads(line) for line in f]


def utc(row):
    return datetime.fromisoformat(row["utc"])


def summary(folder, model):
    events=rows(folder/"checks.jsonl")
    check([(x["stage"],x["event"]) for x in events]==[(k,v) for k in PHASES for v in ("start","end")],
          "phase boundaries")
    bounds={k:(utc(events[i*2]),utc(events[i*2+1])) for i,k in enumerate(PHASES)}
    def phase(time):
        name, = [k for k,(a,b) in bounds.items() if a<=time<=b]
        return name
    log=rows(folder/"model.jsonl")
    check(len(log)==1 and log[0]["model"]=="Grounding DINO Tiny" and phase(utc(log[0]))=="D",
          "detector initialization")
    init={"D":log[0]["environment"]["load_seconds"]}
    servers={}
    for s in (folder/"servers").iterdir():
        start=read(s/"start.json")
        ready=read(s/"ready.json")
        stop=read(s/"stop.json")
        k=phase(utc(start))
        check(k not in init and utc(start)<=utc(ready)<=utc(stop)<=bounds[k][1]
              and abs((utc(ready)-utc(start)).total_seconds()-ready["seconds"])<1,"server window")
        init[k]=ready["seconds"]
        servers[k]=s.name
    check(set(init)==set(PHASES),"one server in each language model phase")
    gpu=defaultdict(list)
    for g in rows(folder/"gpu.jsonl"):
        check(g["fields"]==["MiB","percent","C"],"telemetry units")
        values=list(map(int,g["values"].split(",")))
        check(len(values)==3 and 0<=values[1]<=100,"telemetry row")
        gpu[g["stage"]].append(values)
    tasks={r["task_id"]:r for r in rows(folder/"tasks.jsonl")}
    calls=[a for a in rows(folder/"attempts.jsonl") if a["event"]=="end"]
    check(len({a["attempt_id"] for a in calls})==len(calls)==len(tasks) and
          {t["state"] for t in tasks.values()}=={"finished"},"unresolved or repeated attempt")
    phases=defaultdict(list)
    stages=defaultdict(list)
    inputs={}
    for a in calls:
        k=phase(utc(a))
        task=tasks[a["task_id"]]
        aid=a["attempt_id"]
        stage=task["stage"]
        check(aid==task["selected_attempt_id"] and a["outcome"]==task["outcome"], "selected attempt")
        phases[k].append(a)
        stages[k,stage].append(a)
        if stage not in MODELS and stage!="grounding":
            continue
        d=folder/"raw"/aid[:2]/aid
        result=read(d/"output.json")["result"]
        if stage in MODELS:
            check(k!="D" and result["server"]==servers[k],"VLM service ID")
        else:
            req=read(d/"input.json")
            key=fingerprint(req)
            check(k=="D" and req["model"]=="Grounding DINO Tiny" and key not in inputs
                  and fingerprint([task["config_sha256"],req])==task["request_sha256"]
                  and sha((d/"raw.npz").read_bytes())==result["raw_sha256"],"DINO request")
            inputs[key]=(task["unit_id"],a["task_id"],result["raw_sha256"],a["duration_s"])
    runtime=[]
    for i,k in enumerate(PHASES):
        a,b=bounds[k]
        data=phases[k]
        span=(b-a).total_seconds()
        activity=[p for _,p,_ in gpu[k]]
        check(activity and data and span>0,"missing measurements")
        runtime.append(dict(model=model,phase=k,started=a.isoformat(),ended=b.isoformat(),
                            elapsed_s=f"{span:.3f}",gap_before_s=f"{(a-bounds[PHASES[i-1]][1]).total_seconds():.3f}" if i else "-",
                            init_s=f"{init[k]:.3f}",first_end_s=f"{(utc(data[0])-a).total_seconds():.3f}",
                            attempts=len(data),attempt_s=f"{sum(x['duration_s'] for x in data):.3f}",
                            gpu_samples=len(activity),gpu_mean_pct=f"{mean(activity):.2f}",gpu_zero=sum(p==0 for p in activity),
                            max_mib=max(r[0] for r in gpu[k]),max_c=max(r[2] for r in gpu[k]),
                            loader=servers.get(k,"Grounding DINO Tiny")))
    breakdown=[]
    for (k,stage),items in sorted(stages.items()):
        outcomes=Counter(a["outcome"] for a in items)
        times=[a["duration_s"] for a in items]
        check(set(outcomes)<={"ok","truncated","invalid","incomplete","upstream_failed"},"new outcome")
        breakdown.append(dict(model=model,phase=k,stage=stage,count=len(items),ok=outcomes["ok"],
                              truncated=outcomes["truncated"],invalid=outcomes["invalid"],
                              incomplete=outcomes["incomplete"],upstream_failed=outcomes["upstream_failed"],
                              total_s=f"{sum(times):.3f}",first_s=f"{times[0]:.4f}",
                              median_s=f"{median(times):.4f}",max_s=f"{max(times):.4f}"))
    return runtime,breakdown,inputs


def common(q,g):
    for k in sorted(q.keys()&g.keys()):
        a,b=q[k],g[k]
        check(a[0]==b[0],"cross-image duplicate")
        yield dict(input_sha256=k,image=a[0],q_task=a[1],g_task=b[1],
                   q_raw=a[2],g_raw=b[2],same_raw=int(a[2]==b[2]),q_s=f"{a[3]:.4f}",g_s=f"{b[3]:.4f}")


def tables():
    q,qa,qi=summary(EX/"runs/tum-staged-Q-v2","Q")
    g,ga,gi=summary(EX/"runs/tum-staged-G-v2","G")
    shared=list(common(qi,gi))
    print("DINO Q, G, common inputs, same archived arrays",len(qi),len(gi),len(shared),
          sum(r["same_raw"] for r in shared))
    return {"runtime.tsv":tsv(g+q),"processing.tsv":tsv(ga+qa),"detector-overlap.tsv":tsv(shared)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    write_or_verify(DEST,tables(),args.save)
