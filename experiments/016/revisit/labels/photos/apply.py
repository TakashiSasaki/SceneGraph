"""Replay fixed word rules and both existing spatial policies. No new observations or references."""
from pathlib import Path
import argparse
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import decode as d
from decode import read, require, packed, sha, digest, freeze, zipped
PANEL=d.EXP/"still_storage"
sys.path.insert(0,str(PANEL))
import base_runs as br
import compare as c
from vocabulary import relations

PLAN=HERE/"design.json"
EVIDENCE=HERE/"source.json"
GRAPHS=HERE/"graphs.jsonl.gz"
TRACE=HERE/"parents.jsonl.gz"
LOGS=HERE/"attempts.jsonl.gz"
RULES=("geo","relations")
BASE=PANEL/"baseline/detector"
PRIOR=PANEL/"vocabulary/reports/comparison"


def configurations():
    return [dict(case,id=case["id"]+"-"+rule,rule=rule) for case in d.conditions() for rule in RULES]


def referenced_plan(register):
    original=read(d.PLAN)
    require(sha(d.PLAN)==read(d.PROOF)["design"] and original["conditions"]==d.conditions(),
            "different label conditions")
    for name,h in original["scripts"].items():
        require(sha(d.ROOT/name)==h,"changed upstream "+name)
    cfg=br.manifests()
    panel=br.units(cfg)
    conditions=configurations()
    keys=[s["id"]+"/"+x["id"] for x in panel for s in conditions]
    require(len(keys)==len(set(keys))==864,"invalid task list")
    files=[Path(__file__),HERE/"PLAN.md",d.PLAN,d.PROOF,Path(br.__file__),Path(c.__file__),
           PANEL/"panel.py",Path(relations.__file__),PANEL/"panel/inputs.jsonl",PANEL/"panel/selection.json",
           BASE/"receipt.json",BASE/"graphs.jsonl.gz",BASE/"receipts.jsonl.gz",BASE.parent/"plan.json"]
    data=dict(inputs=panel,configs={k:digest(v) for k,v in cfg.items()},conditions=conditions,tasks=keys,
              hashes={p.relative_to(d.ROOT).as_posix():sha(p) for p in files})
    freeze(PLAN,packed(data)+b"\n",register)
    return data


def groups(source,ledger,design,unit):
    roots={p.name:p.resolve() for p in br.ALL}
    keys=source[unit["id"],"R2-D"]["receipts"][:5]
    data=[]
    for j,key in enumerate(keys):
        entry=ledger[key]
        ident=unit["detector"]
        expected=f'D/{unit["src"]}/{j}'
        require(key==ident+":"+expected and entry["task"]==expected and entry["run"]==ident and
                entry["outcome"]=="ok" and entry["config"]==design["configs"][ident],"wrong detector")
        root=roots[ident]
        path=(root/entry["path"]).resolve()
        raw=path.with_name("raw.npz")
        require(path.is_relative_to(root) and raw.resolve().is_relative_to(root) and
                sha(path)==entry["result"] and sha(raw)==entry["response"],"different detector output")
        wrapper=read(path)
        p=wrapper["result"]
        require(wrapper["outcome"]=="ok" and wrapper["request_sha256"]==entry["input"] and
                p["image_sha256"]==unit["image"],"wrong photo or request")
        data.append(d.stages.read_group(raw,p,j))
    require(len(data)==5,"lost query")
    return data,keys


def predict(design):
    base,_=c.load_base("detector")
    source={(a["id"],a["condition"]):a for a in base}
    require(len(source)==len(base)==96,"unexpected base size")
    ledger={a["key"]:a for a in c.unpack(BASE/"receipts.jsonl.gz")}
    graphs=[]
    evidence=[]
    trace=[]
    err=px=0.
    for unit in design["inputs"]:
        i=unit["id"]
        parts,keys=groups(source,ledger,design,unit)
        evidence.extend(ledger[k] for k in keys)
        err=max(err,*(g["max_score_error"] for g in parts))
        px=max(px,*(g["max_pixel_error"] for g in parts))
        candidates={}
        for box,control in d.BASELINE.items():
            ref=source[i,control]
            geo=source[i,"R2-geo" if box==.30 else "R2-geo-low"]
            require(ref["image"]==geo["image"]==unit["image"] and ref["outcome"]==geo["outcome"]=="ok" and
                    ref["receipts"][:5]==geo["receipts"][:5]==keys and not ref["edges"],"wrong base")
            for method in d.METHODS:
                nodes,total=d.decoded(parts,box,method)
                if method=="native":
                    require(ref["nodes"]==geo["nodes"]==nodes and geo["edges"]==d.base.geometry(nodes),
                            "native graph drift "+i)
                for limit in d.LIMITS:
                    keep=d.constrain(nodes,limit,len(ref["nodes"]))
                    candidates[box,method,limit]=keep,total,len(nodes),len(ref["nodes"])
        for cfg in design["conditions"]:
            cond=cfg["id"]
            keep,total,after,cap=candidates[cfg["box"],cfg["method"],cfg["limit"]]
            if cfg["rule"]=="geo":
                edges,reason=d.base.geometry(keep),{}
            else:
                edges,reason=relations.spatial(keep)
            graph=dict(id=i,condition=cond,image=unit["image"],nodes=keep,edges=edges,
                       outcome="ok",receipts=keys)
            graphs.append(graph)
            trace.append(dict(task=cond+"/"+i,source=digest(graph),proposed=total,
                              after_nms=after,before_cap=cap,parents=reason))
    require([r["task"] for r in trace]==design["tasks"] and len(evidence)==len({x["key"] for x in evidence})==120,
            "missing or reordered task")
    return graphs,trace,evidence,err,px


def run(action):
    design=referenced_plan(action=="plan")
    if action=="plan":
        print("registered",len(design["tasks"]),sha(PLAN))
        return
    graphs,trace,logs,err,px=predict(design)
    require(referenced_plan(False)==design,"inputs changed during replay")
    files={GRAPHS:zipped(graphs),TRACE:zipped(trace),LOGS:zipped(logs)}
    trials={a["id"]:a for row in logs for a in row["attempts"]}
    info=dict(design=sha(PLAN),graphs=len(graphs),queries=len(logs),attempts=len(trials),
              reused_seconds=sum(v["seconds"] for v in trials.values()),max_score_error=err,max_pixel_error=px,
              nodes=sum(len(g["nodes"]) for g in graphs),edges=sum(len(g["edges"]) for g in graphs),
              files={p.name:digest(b) for p,b in files.items()})
    files[EVIDENCE]=packed(info)+b"\n"
    for p,b in files.items():
        freeze(p,b,action=="save")
    print(info["graphs"],info["queries"],err,px,digest(info))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("plan","save","check"))
    run(parser.parse_args().action)
