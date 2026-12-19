"""Read-only model start accounting. No GPU calls or inference imports."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import json
import statistics

import measure as m


def elapsed(start, end):
    return (datetime.fromisoformat(end["utc"])-datetime.fromisoformat(start["utc"])).total_seconds()


def stages(folder, model):
    """Charge each server or detector to one invocation, including restarts."""
    events = [row for row,_ in m.lines(folder/"checks.jsonl")]
    devices = []
    for p in sorted((folder/"servers").glob("*/start.json")):
        start = m.read(p)
        ready, stop = [m.read(q) if q.exists() else {} for q in
                       (p.with_name("ready.json"),p.with_name("stop.json"))]
        devices.append((start,p.parent.name.split("-")[0],ready.get("seconds"),
                        elapsed(start,stop) if stop else None,p.parent.name))
    for row,_ in m.lines(folder/"model.jsonl"):
        m.check(row["model"]=="Grounding DINO Tiny","unexpected model")
        devices.append((row,"D",row["environment"]["load_seconds"],None,row["utc"]))
    slots = []
    for e in events:
        m.check(e["run_id"]==folder.name,"wrong run")
        if e["event"]=="start":
            slots.append([e,None,[]])
        else:
            m.check(slots and slots[-1][1] is None and slots[-1][0]["stage"]==e["stage"],
                    "unpaired stage events "+folder.name)
            slots[-1][1]=e
    for dev in devices:
        for start,stop,items in reversed(slots):
            if elapsed(start,dev[0])>=0 and (stop is None or elapsed(dev[0],stop)>=0):
                items.append(dev)
                break
        else:
            raise ValueError("start outside logged stage "+folder.name)
    result=[]
    attempts=Counter()
    for start,stop,items in slots:
        stage=start["stage"]
        attempts[stage]+=1
        engine={"propose":model,"verify":model,"D":"D","project":"reuse"}[stage]
        issues=[]
        if attempts[stage]>1:
            issues.append("repeated stage")
        if len(items)>int(engine!="reuse"):
            issues.append("extra load")
        if any(d[1]!=engine for d in items):
            issues.append("unexpected engine")
        if stop and stop["event"]!="end":
            issues.append(stop["event"])
        if stop and engine!="reuse" and (not items or any(
                d[2] is None or (engine!="D" and d[3] is None) for d in items)):
            issues.append("missing load evidence")
        result.append(dict(run=folder.name,stage=stage,model=engine,start=start["utc"],
                           status=stop["event"] if stop else "unclosed",issues=issues,
                           stage_s=elapsed(start,stop) if stop else None,
                           loads=len(items),measured=sum(d[2] is not None for d in items),
                           startup_s=sum(d[2] for d in items if d[2] is not None),
                           server_s=sum(d[3] for d in items if d[3] is not None),
                           d_setup_s=elapsed(start,items[0][0]) if engine=="D" and items else None,
                           refs=[d[4] for d in items],reused=(stop or {}).get("queries_reused",0)))
    return result


def read_table(path):
    with (m.EXP/path).open(encoding="utf8",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def grid():
    trials={r["run_id"]:r["model"] for r in read_table("scope_grid/registration/design.tsv")
            if r["reused"]=="0"}
    return [item for run,model in trials.items() for item in stages(m.RUNS/run,model)]


def video():
    """Join the registered full video workers, omitting earlier one-frame pilots."""
    plans={(r["dataset"],r["clip_id"],r["part"],r["model"]):int(r["frames"])
           for r in read_table("frame_stage/plan/runs.tsv")}
    parents={(r["dataset"],r["clip"],r["part"],r["model"]):int(r["images"])
             for r in read_table("frame_mix/plan/blocks.tsv")}
    m.check(plans==parents and len(plans)==112,"frame plans disagree")
    dino={(r["dataset"],r["clip"],r["part"]):int(r["frames"])
          for r in read_table("frame_dino/plan/runs.tsv") if r["action"]=="run"}
    q=[s.split() for s in (m.EXP.parent/"development-01.txt").read_text("utf8").splitlines()
       if s.strip() and not s.lstrip().startswith("#")]
    jobs=q[q.index(["016/frame_dino/schedule_dino.py"]):]
    result={}
    for worker in ("one","stage","mix","dino"):
        keys=[tuple(job[2:]) for job in jobs if job[:2]==["016/frame_"+worker+"/run_"+worker+".py","run"]]
        expected={"dino":set(dino),"stage":set(plans),
                  "mix":{k for k in plans if k[2]!="k2"},
                  "one":{k for k in plans if k[:3] in dino}}[worker]
        m.check(len(keys)==len(set(keys)) and set(keys)==expected,"unexpected jobs "+worker)
        sizes=[(dino if worker=="dino" else plans)[k] for k in keys]
        result[worker]=dict(jobs=len(sizes),frames=sum(sizes),min=min(sizes),
                            median=statistics.median(sizes),max=max(sizes))
    return result


def report(items):
    for engine in ("Q","G","D"):
        active=[r for r in items if r["model"]==engine]
        done=[r for r in active if r["status"]=="end" and not r["issues"]]
        if not active:
            continue
        duration=sum(r["stage_s"] for r in done)
        setup=sum(r["startup_s"] for r in done)
        print(engine,"起動記録",sum(r["loads"] for r in active),"終了を照合",len(done),
              f"起動計 {setup:.2f} 秒 / 終了工程 {duration:.2f} 秒",
              f"({100*setup/duration:.3f}%)" if duration else "")
        if engine=="D":
            print("  D工程開始からモデル記録まで",round(sum(r["d_setup_s"] for r in done),2),
                  "秒（重みの読み込みを含む）")
    print("しきい値変更時のDINO再利用",sum(x["reused"] for x in items))
    for row in items:
        if row["issues"] or row["status"]!="end":
            print(row["run"],row["stage"],row["status"],row["issues"],"起動",row["loads"],
                  "時間記録あり",row["measured"],round(row["startup_s"],2))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--json",action="store_true")
    args=p.parse_args()
    data=grid()
    blocks=video()
    if args.json:
        print(json.dumps(dict(stages=data,video=blocks,warnings=m.WARNINGS),ensure_ascii=False))
    else:
        report(data)
        print("動画の予定（各実行器の全区間。試行済みコマの再開分を含む）")
        for worker,row in blocks.items():
            print(worker,row)
        for warning in m.WARNINGS:
            print(warning)
