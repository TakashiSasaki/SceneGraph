"""Transfer the same overlap policies to saved 24-photo DINO graphs. Separate generation and scoring."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import sys
import reduce

HERE=Path(__file__).resolve().parent/"photos"
PRIOR=HERE.parents[2]/"revisit/labels/photos/expanded"
sys.path.insert(0,str(PRIOR))
import evaluate as e
from expand import c,d,require,read,packed,digest,sha,freeze,zipped,relations
import metric
import sensitivity as se

require(e.HERE==PRIOR and c.score is metric.score, "unintended source modules")
PLAN=HERE/"design.jsonl.gz"
GRAPHS=HERE/"graphs.jsonl.gz"


def design(save=False):
    source=read(PRIOR/"source.json")
    require(source["plan"]==sha(e.PLAN) and source["files"][e.RESULT.name]==sha(e.RESULT),"source drift")
    tasks=[f"{q}/{policy}" for q in e.design() for policy in reduce.POLICIES]
    require(len(tasks)==len(set(tasks))==13824,"wrong plan")
    controls=[Path(__file__),Path(reduce.__file__),HERE/"PLAN.md",PRIOR/"source.json",
              Path(metric.__file__),Path(se.__file__),Path(relations.__file__),Path(d.base.__file__)]
    pins={f.relative_to(d.ROOT).as_posix():sha(f) for f in controls}
    freeze(PLAN,zipped([dict(tasks=tasks,pins=pins)]),save)
    return tasks


def subset(nodes):
    groups=reduce.clusters(nodes)
    return reduce.select(nodes,groups,metric.category)


def predict(save=False):
    tasks=design()
    outputs=[]
    by_nodes,by_rule={},{}
    for g in c.unpack(e.RESULT):
        i=g["id"]
        require(g["outcome"]=="ok" and len(g["nodes"])==len({n["id"] for n in g["nodes"]}),"invalid source")
        rule=g["condition"].split("-")[-1]
        require(rule in ("relations","geo"),"unknown relation policy")
        key=(i,digest(g["nodes"]))
        if key not in by_nodes:
            by_nodes[key]=subset(g["nodes"])
        parent=digest(g)
        for label,ns in by_nodes[key].items():
            job=f"{g['condition']}/{i}/{label}"
            require(job==tasks[len(outputs)],"order mismatch")
            op=i,digest(ns),rule
            if op not in by_rule:
                by_rule[op]=relations.spatial(ns)[0] if rule=="relations" else d.base.geometry(ns)
            edges=by_rule[op]
            if label=="raw":
                require(g["edges"]==edges and g["nodes"]==ns,"raw graph mismatch")
            outputs.append(dict(task=job,source=parent,ids=[n["id"] for n in ns],edges=edges,
                                result=digest(dict(g,nodes=ns,edges=edges))))
    require(len(tasks)==len(outputs),"missing graph")
    raw=zipped(outputs)
    receipt=dict(plan=sha(PLAN),inputs=len(by_nodes),calculations=len(by_rule),tasks=len(outputs),hash=digest(raw))
    freeze(GRAPHS,raw,save)
    freeze(HERE/"generation.json",packed(receipt)+b"\n",save)
    print(receipt,flush=True)


def recover(source,row):
    ids=set(row["ids"])
    nodes=[n for n in source["nodes"] if n["id"] in ids]
    result=dict(source,nodes=nodes,edges=row["edges"])
    require(row["source"]==digest(source) and [n["id"] for n in nodes]==row["ids"]
            and digest(result)==row["result"],"modified graph")
    return result


def differences(old,result,old_inside,inside,prior,new):
    def typed(r):
        return {o["id"] for o in r["objects"] if o["typed"]}
    def successes(v):
        return {o["child"] for o in v if o["hit"]}
    def change(a,b):
        return dict(gained=sorted(b-a),lost=sorted(a-b))
    record=dict(typed=change(typed(old),typed(result)),inside=change(successes(old_inside),successes(inside)))
    count=Counter()
    for label,x in record.items():
        for k,v in x.items():
            count[label+"_"+k]=len(v)
    for k in ("original_full","stable_full","original_found"):
        count[k+"_gained"]=int(new[k] and not prior[k])
        count[k+"_lost"]=int(prior[k] and not new[k])
    return record,count


def history():
    old=read(PRIOR/"receipt.json")
    tie=read(PRIOR/"ties.json")
    require(all(sha(d.ROOT/k)==h for k,h in old["inputs"].items()) and
            all(sha(PRIOR/k)==h for k,h in old["hashes"].items()) and
            tie["source"]==sha(PRIOR/"receipt.json") and tie["helper"]==sha(Path(se.__file__)) and
            all(sha(PRIOR/k)==h for k,h in tie["files"].items()), "reference scores changed")
    traces=[r for r in c.unpack(PRIOR/"ties.jsonl.gz") if r["threshold"]==.5]
    require(len(traces)==3456,"tie baselines missing")
    return c.unpack(PRIOR/"matches.jsonl.gz"),traces


def evaluate(save=False):
    jobs=design()
    pin=read(HERE/"generation.json")
    require(pin["plan"]==sha(PLAN) and pin["hash"]==sha(GRAPHS) and pin["tasks"]==len(jobs),"invalid generation")
    original,tie=history()
    refs,questions=c.refs()
    grouped=defaultdict(list)
    for q in questions:
        grouped[q["image"]].append(q)
    actual=c.unpack(GRAPHS)
    ranks={}
    totals=defaultdict(Counter)
    results=[]
    for g,previous,orig_tie in zip(c.unpack(e.RESULT),original,tie,strict=True):
        i,cond=g["id"],g["condition"]
        require(previous["task"]==orig_tie["task"]==cond+"/"+i,"different image")
        question,=[q for q in grouped[i] if q["kind"]=="where"]
        for method in reduce.POLICIES:
            data=actual[len(results)]
            require(data["task"]==jobs[len(results)]==previous["task"]+"/"+method,"task mismatch")
            sub=recover(g,data)
            case=c.score(sub,refs[i],grouped[i])
            inside,items=e.count_inside(case)
            rank_key=question["id"],digest(sub["nodes"])
            if rank_key not in ranks:
                ranks[rank_key]=se.rank_intervals(question,sub["nodes"])
            stats,audit=se.audit(sub,refs[i],question,case,.5,ranks[rank_key])
            stats.update(inside)
            if method=="raw":
                require(case==previous["score"] and previous["pairs"]==items and audit==orig_tie,"raw score drift")
            changes,gains=differences(previous["score"],case,previous["pairs"],items,orig_tie["counts"],stats)
            count=Counter(case["counts"])
            for k,v in stats.items():
                require(k not in count or count[k]==v,"inconsistent count")
                count[k]=v
            count.update(gains)
            count["groups"]=(len(sub["nodes"])+11)//12
            for scene in ("all",case["scene"]):
                totals[case["medium"],scene,cond,method].update(count)
            results.append(dict(task=data["task"],delta=changes,answers=case["answers"],matched=items,
                                bounds=audit["bounds"],leaders=audit["leaders"],counts=count))
        if len(results)%3456==0:
            print(len(results),"cases",len(ranks),"ranks",flush=True)
    require(len(jobs)==len(actual)==len(results)==13824 and len(totals)==2*9*144*4,"coverage")
    rows=[]
    for (medium,scene,cond,method),counts in sorted(totals.items()):
        if scene=="all":
            require((counts["n"],counts["inside"])==((16,20) if medium=="real" else (8,68)),"wrong panel")
        before=totals[medium,scene,cond,"raw"]
        for base,name in (("inside_hit","inside"),("typed","typed"),("full","original_full"),
                          ("stable_full","stable_full"),("found","original_found")):
            require(counts[base]-before[base]==counts[name+"_gained"]-counts[name+"_lost"],"unbalanced change")
        rows.append(dict(medium=medium,scene=scene,condition=cond,policy=method,**counts))
    artifacts={"summary.tsv":c.as_tsv(rows),"cases.jsonl.gz":zipped(results)}
    proof=dict(source=sha(HERE/"generation.json"),prior=sha(PRIOR/"ties.json"),
               records=len(results),rows=len(rows),hashes={k:digest(v) for k,v in artifacts.items()})
    artifacts["proof.json"]=packed(proof)+b"\n"
    for name,raw in artifacts.items():
        freeze(HERE/name,raw,save)
    print(proof,flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage",choices=("design","predict","evaluate"))
    cli.add_argument("--save",action="store_true")
    args=cli.parse_args()
    if args.stage=="design":
        print(len(design(args.save)),sha(PLAN))
    elif args.stage=="predict":
        predict(args.save)
    else:
        evaluate(args.save)
