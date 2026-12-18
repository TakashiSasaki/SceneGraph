"""Pair identities and last-sighting evidence only after validating track and static receipts."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse

from build import HERE,DESIGN,TRAJECTORIES,EDGES,PROOF,rows,d,tr,freeze,sha,require,packed,read,digest,zipped
import sys
sys.path[:0]=[str(HERE),str(d.HERE),str(d.SRC)]
import evidence
import assess
import track_score as ts
require(Path(assess.__file__)==d.HERE/"assess.py" and Path(evidence.__file__)==HERE/"evidence.py",
        "incorrect scoring module")
from retake_metrics import match, counts
from retake_score import table


def static_data(plan):
    proof=read(PROOF)
    require(proof["predictions"]==sha(TRAJECTORIES) and proof["relations"]==sha(EDGES) and
            proof["plan"]==sha(DESIGN) and sha(d.OUTPUT)==read(d.PROOF)["graphs"],"changed predictions")
    earlier=read(d.HERE/"assessment.json")
    require(earlier["graphs"]==sha(d.PROOF) and
            all(sha(d.HERE/k)==h for k,h in earlier["files"].items()),"changed static scores")
    previous,_,order=assess.references()
    rules={c["id"]:c for c in plan["conditions"]}
    other={r["task"]:r for r in rows(EDGES)}
    refs={}
    indices={}
    stat=defaultdict(Counter)
    for g,links in zip(rows(d.OUTPUT),rows(d.HERE/"matches.jsonl.gz"),strict=True):
        tid=g["task"]
        c,k=tid.split("/")
        extra=other[tid]
        require(extra["original"]==digest(g) and links["task"]==tid,"wrong photo")
        orig=previous[d.BASELINE[rules[c]["box"]]+"/"+k]
        f=orig["meta"]
        truth={i:{z:orig["objects"][i][z] for z in ("id","pixels","role","category","parent","bbox")}
               for i in order[k]}
        for i,v in truth.items():
            v["relation"]=orig["objects"][i]["predicate"]
        pairs={}
        first=match(truth,g)
        require({i:x["typed_node"] for i,x in first.items() if x["typed"]}==links["typed"],"matching drift")
        # The original tracking pass read the serialized mapping in sorted key order.
        refs[tid]=dict(meta=f,objects=dict(sorted(first.items())))
        for name,edges in (("geo",g["edges"]),("relations",extra["edges"])):
            pairs[name,f["frame_id"]]=evidence.routes(edges)
            objects=first if name=="geo" else match(truth,dict(g,edges=edges))
            ids={n["id"] for n in g["nodes"]}
            require(all(v["subject_id"] in ids and v["object_id"] in ids for v in edges),"unresolved endpoint")
            for i,x in objects.items():
                require(x["typed_node"]==first[i]["typed_node"] and x["pos_node"]==first[i]["pos_node"],
                        "edge policy affected assignments")
                val=counts(x)
                stat[c,name,"all"].update(val)
                stat[c,name,x["role"]].update(val)
        indices[tid]=pairs
    require(len(refs)==len(indices)==len(other)==2880,"incomplete scores")
    return refs,indices,table(stat,["condition","rule","role"])


def previous_pairs():
    folder=tr.OUT
    receipt=read(folder/"receipt.json")
    require(sha(Path(ts.__file__))==receipt["script"] and receipt["predictions"]==sha(tr.PROOF)
            and all(sha(folder/k)==h for k,h in receipt["fields"].items()),"changed previous results")
    return {digest(v["task"]):digest(v["comparisons"]) for v in rows(folder/"pairs.jsonl.gz")
            if v["task"]["stream"]=="all"}


def compute(plan,acc,history,stats):
    refs,indices,static=static_data(plan)
    stats["static.tsv"]=static
    before=previous_pairs()
    checked=0
    design=tr.check_plan()
    key_check={}
    for task,sol in zip(plan["tasks"],rows(TRAJECTORIES),strict=True):
        require(task==sol["task"],"order")
        c=task["detector"]
        mode=task["mode"]
        clip=task["clip"]
        seq=plan["streams"][clip]
        frames=[refs[c+"/"+k] for k in seq]
        index={u:x for k in seq for u,x in indices[c+"/"+k].items()}
        comparisons=list(ts.score_task(design,refs,sol))
        if c.endswith("-native-full"):
            old=dict(task,detector=d.BASELINE[int(c[:2])/100])
            require(before[digest(old)]==digest(comparisons),"different old pair results")
            checked+=1
        for p in comparisons:
            val=ts.metrics(p)
            key=c,mode,p["method"]
            acc[*key,p["action"]].update(val)
            if p["action"].startswith("moved_"):
                acc[*key,"moved"].update(val)
        entries=[]
        for r,z in evidence.timeline(frames,sol,index):
            scene=str(frames[0]["meta"]["scene"]+1)
            group=r["change"]
            for x in [group,"all"]+(["moved"] if group.startswith("moved_") else []):
                history[c,mode,x,"all","all"].update(z)
                if x=="all":
                    history[c,mode,x,scene,"all"].update(z)
                    history[c,mode,x,"all",r["role"]].update(z)
            entries.append(r)
        keys=[(r["start"],r["cut_ms"],r["key"],r["expected_frame"],r["change"]) for r in entries]
        require(key_check.setdefault(clip,keys)==keys and len(keys)==len(set(keys)),"different targets")
        yield dict(task=task,queries=entries,comparisons=digest(comparisons),pair_rows=len(comparisons))
    require(checked==len(before)==432,"missing controls")


def outputs():
    plan=read(DESIGN)
    pairs=defaultdict(Counter)
    last=defaultdict(Counter)
    data={}
    data["observations.jsonl.gz"]=zipped(compute(plan,pairs,last,data))
    for key,z in pairs.items():
        require(z["visible"]+z["unseen"]==z["total"] and
                z["visible"]==z["correct"]+z["wrong"]+z["unassigned"]+z["no_link"]+z["no_start"]+z["replacement"],
                "transition count mismatch")
        if key[-1]=="moved":
            require(z["visible"]==173,"bad movement denominator")
    for key,z in last.items():
        require(z["n"]==z["no_start"]+z["answered"] and
                z["answered"]==z["older"]+z["newer"]+z["correct"]+z["wrong_at_time"] and
                z["exact_time"]==z["correct"]+z["wrong_at_time"] and
                z["other_object"]+z["unassigned"]<=z["answered"]-z["correct"],"invalid timing counts")
        for rule in plan["rules"]:
            require(z[rule+"_full"]<=z[rule+"_direct"]<=z["correct"] and
                    z[rule+"_full"]+z[rule+"_failed"]==z[rule+"_reported"],"inconsistent paths")
    data["transitions.tsv"]=table(pairs,["condition","mode","method","action"])
    data["last.tsv"]=table(last,["condition","mode","change","scene","role"])
    return data


def run(save):
    results=outputs()
    files=[Path(__file__),Path(evidence.__file__),Path(ts.__file__),Path(assess.__file__),
           d.SRC/"retake_score.py",d.SRC/"retake_metrics.py",PROOF,d.HERE/"assessment.json",tr.OUT/"receipt.json"]
    report=dict(tasks=len(read(DESIGN)["tasks"]),inputs={p.relative_to(d.ROOT).as_posix():sha(p) for p in files},
                results={k:digest(v) for k,v in results.items()})
    results["assessment.json"]=packed(report)+b"\n"
    for name,b in results.items():
        freeze(HERE/name,b,save)
    print(report["tasks"],digest(report))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("save","check"))
    run(p.parse_args().action=="save")
