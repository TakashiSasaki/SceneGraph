"""Score the frozen prediction stream and audit native outputs against the prior 24-photo run."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse

import apply as a
from apply import HERE, PRIOR, PANEL, d, c, packed, digest, sha, freeze, read, zipped, require
from assess import conflict

MEASURES=HERE/"assessment.json"


def check_inputs():
    plan=read(a.PLAN)
    receipt=read(a.EVIDENCE)
    require(sha(a.PLAN)==receipt["design"] and plan["conditions"]==a.configurations() and
            all(sha(HERE/f)==h for f,h in receipt["files"].items()),"graph archive changed")
    prev=read(PRIOR/"receipt.json")
    require(prev["reference"]==sha(PANEL/"evaluation/lock.json") and prev["metric"]==sha(PANEL/"metric.py")
            and all(sha(PRIOR/f)==h for f,h in prev["sha256"].items()),"prior scores changed")
    control={(r["id"],r["condition"]):r for r in c.unpack(PRIOR/"details.jsonl.gz")}
    require(len(control)==384,"wrong control set")
    return plan,control


def compare(old,case,ref):
    require(case["id"]==ref["id"]==old["id"],"wrong pairing")
    def hits(r):
        return {o["id"] for o in r["objects"] if o["typed"]}
    before=hits(old)
    after=hits(case)
    base={x["id"]:x for x in old["answers"]}
    delta=Counter(gain=len(after-before),loss=len(before-after))
    change={}
    for row in case["answers"]:
        orig=base[row["id"]]
        if "full" in row:
            for key in ("full","found","guide","needs_review"):
                v=(orig["status"]==key,row["status"]==key) if key=="needs_review" else (orig[key],row[key])
                delta[key+"_gain"]+=int(v==(False,True))
                delta[key+"_loss"]+=int(v==(True,False))
            change[row["id"]]=[orig["status"],row["status"]]
    return delta,dict(gained=sorted(after-before),lost=sorted(before-after),location=change)


def by_basis(case,ref):
    stats=Counter()
    for o in case["objects"]:
        r=ref["nodes"][o["id"]]
        group=(r["name_basis"] if r["name_basis"]!="draft" else
               "draft_label" if r["box_basis"]=="dataset" else "draft_box")
        stats[group]+=1
        stats[group+"_hit"]+=int(bool(o["typed"]))
        if not o["category"]:
            require(not o["typed"],"untyped label counted")
    return stats


def measures():
    plan,control=check_inputs()
    refs,queries=c.refs()
    grouped=defaultdict(list)
    for q in queries:
        grouped[q["image"]].append(q)
    require(len(refs)==len(grouped)==24 and len(queries)==36,"unexpected panel")
    details=[]
    totals=defaultdict(Counter)
    comparisons=[]
    rows={}
    native=0
    for tid,g,t in zip(plan["tasks"],c.unpack(a.GRAPHS),c.unpack(a.TRACE),strict=True):
        cond=g["condition"]
        i=g["id"]
        box,method,cap,rule=cond.split("-")
        require(t["task"]==tid==cond+"/"+i and digest(g)==t["source"],"wrong graph")
        r=c.score(g,refs[i],grouped[i])
        if method=="native" and cap!="distinct":
            old=control[i,"base-"+box+"-"+rule]
            require(all(r[k]==old[k] for k in r if k not in {"condition","source"}),"control drift "+tid)
            native+=1
        rows[i,cond]=r
        key=box+"-native-"+cap+"-"+rule
        other=rows[i,key]
        delta,info=compare(other,r,refs[i])
        overlap=conflict(g["nodes"])
        z=Counter(r["counts"])
        z.update(conflict_nodes=overlap["conflict_nodes"],conflict_pairs=overlap["conflict_pairs"])
        z.update(delta)
        z.update(by_basis(r,refs[i]))
        require(z["typed"]==other["counts"]["typed"]+z["gain"]-z["loss"],"typed delta")
        if cap=="budget":
            require(z["nodes"]<=t["before_cap"],"excess proposals")
        if cap=="distinct":
            require(z["conflict_nodes"]==0,"unsuppressed overlaps")
        for field in ("found","full","guide","needs_review"):
            require(z[field]==other["counts"][field]+z[field+"_gain"]-z[field+"_loss"],field+" delta")
        for scene in (r["scene"],"*"):
            totals[r["medium"],scene,cond].update(z)
        details.append(r)
        comparisons.append(dict(task=tid,baseline=key,medium=r["medium"],scene=r["scene"],**info))
    require(len(details)==len(rows)==864 and native==192,"incomplete evaluation")
    columns=sorted({k for z in totals.values() for k in z})
    summary=[]
    for (medium,scene,cond),z in sorted(totals.items()):
        require(z["named"]==z["draft_box"]+z["draft_label"]+z["dataset_mapped"]+z["inventory"],"name count")
        if scene=="*":
            if medium=="real":
                require([z[k] for k in ["n","named","ref","official","refs_typed","where",
                    "dataset_mapped","draft_label","draft_box"]]==[16,121,132,80,47,16,56,13,52],"real panel")
            else:
                require(medium=="synthetic" and z["n"]==z["where"]==8 and z["inventory"]==191,"synthetic panel")
        summary.append(dict(medium=medium,scene=scene,condition=cond,**{k:z[k] for k in columns}))
    require(len(summary)==36*18,"wrong breakdown")
    return {"matches.jsonl.gz":zipped(details),"deltas.jsonl.gz":zipped(comparisons),
            "summary.tsv":c.as_tsv(summary)},native


def run(save):
    results,native=measures()
    paths=[Path(__file__),HERE.parent/"assess.py",PANEL/"metric.py",PANEL/"evaluation/lock.json",
           PRIOR/"receipt.json",a.EVIDENCE]
    proof=dict(inputs={p.relative_to(d.ROOT).as_posix():sha(p) for p in paths},
               comparisons=864,prior_matches=native,files={k:digest(v) for k,v in results.items()})
    results[MEASURES.name]=packed(proof)+b"\n"
    for name,data in results.items():
        freeze(HERE/name,data,save)
    print("prior results reproduced",native,digest(proof))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("save","check"))
    run(parser.parse_args().action=="save")
