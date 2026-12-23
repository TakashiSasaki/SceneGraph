"""Summarize stages separately and trace the same physical objects before and after review."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import json

from register import HERE,PLAN,plan,op,s,require
from diagnostic_proof import publish_result as publish, source_matches
from design import TRIALS
import recover
import evaluate_response as ev


def source(t,schedule):
    folder=HERE/"reports"/t.name
    meta=folder/"receipt.json"
    proof=s.read(meta)
    require(proof["design"]==s.sha(PLAN) and proof["name"]==t.name and
            proof["upstream"]==s.sha(op.HERE/"checkpoints"/t.name/"proof.json") and
            all(source_matches(HERE/k,v,meta) for k,v in proof["code"].items()) and
            all(s.sha(folder/k)==v for k,v in proof["hashes"].items()),"changed repair run")
    report=op.score.REPORTS/t.name
    receipt=report/"receipt.json"
    require(s.sha(receipt)==s.read(op.HERE/"checkpoints"/t.name/"proof.json")["source"] and
            s.sha(report/"events.jsonl.gz")==s.read(receipt)["hashes"]["events.jsonl.gz"],"source drift")
    events={r["task"]:r for r in op.decode((report/"events.jsonl.gz").read_bytes())}
    rows=op.decode((folder/"observations.jsonl.gz").read_bytes())
    require([v["task"] for v in rows]==schedule,"different roster")
    return rows,events,s.sha(meta)


def review(t,mode,image,events,outcomes,refs):
    def read(key):
        e=events[key+"/"+image]
        return op.response(t,e),e["source_ref"]
    pool,_=read("r1-pool")
    g1,loc1=read(mode+"/relationships-merged")
    g2,loc2=read(mode+"/review-merged")
    before=outcomes[mode,image,"relationships"]
    after=outcomes[mode,image,"review"]
    first_ok=not pool["incomplete"] and not g1["incomplete"]
    final_ok=first_ok and not g2["incomplete"]
    require((after["original"]=="ok")==final_ok,"terminal result differs")
    for obs,graph in ((before,g1),(after,g2)):
        require(obs["graph"]==s.digest({k:graph[k] for k in ("nodes","edges")}),"stage drift")
    counts=Counter(photos=1,first_ok=int(first_ok),final_ok=int(final_ok))
    examples=[]
    for flag,data,status in (("first",before,first_ok),("final",after,final_ok)):
        for k in ("typed","item_typed","both","hits","item_hits","unambiguous","reverse","two"):
            counts[flag+"_all_"+k]+=data["counts"][k]
            counts[flag+"_completed_"+k]+=int(status)*data["counts"][k]
    for key,ref in refs["nodes"].items():
        if not ref.get("parent"):
            continue
        left=before["matches"][key]
        right=after["matches"][key]
        hit=left["typed_hit"]
        new=right["typed_hit"]
        counts.update(lost=int(hit and not new),gained=int(new and not hit),
                      kept=int(hit and new),eligible=1)
        if not hit and not new:
            continue
        b=ref["parent"]
        examples.append(dict(child=key,parent=b,predicate=ref["relation"],category=ref["category"],
                             before=left,before_parent=before["matches"][b]["typed"],
                             after=right,after_parent=after["matches"][b]["typed"]))
    require(counts["first_all_hits"]-counts["lost"]+counts["gained"]==counts["final_all_hits"],"review mismatch")
    return dict(run=t.name,mode=mode,image=image,initial=loc1,review=loc2,counts=counts,examples=examples)


def comparison(model,n,save=False):
    spec=plan()
    trials=[t for t in TRIALS if t.model==model][:n]
    require(len(trials)==n and 1<=n<=12,"unknown batch")
    pins={}
    totals=defaultdict(Counter)
    visits=[]
    summary=defaultdict(Counter)
    refs=op.score.references()
    for t in trials:
        rows,events,pins[t.name]=source(t,spec["tasks"][t.name])
        parts={}
        for entry in rows:
            mode,image,stage,policy=entry["task"].split("/")
            scope="terminal" if entry["final"] else "initial"
            counts=entry["counts"]
            totals[scope,policy].update(counts)
            if policy=="partial":
                parts[mode,image,stage]=entry
        for mode,image,stage in parts:
            if stage=="review":
                v=review(t,mode,image,events,parts,refs[image])
                visits.append(v)
                for key in (mode,"both"):
                    summary[key].update(v["counts"])
    terminal=sum(6*len(t.modes) for t in trials)
    require(totals["terminal","registered"]["images"]==terminal and
            totals["initial","partial"]["images"]==len(visits)==12*((n+1)//2),"lost images")
    require(summary["both"]["eligible"]==132*((n+1)//2),"edge total")
    groups=[dict(stage=k,policy=p,**c) for (k,p),c in totals.items()]
    out={"policies.tsv":op.tsv(groups),"review.tsv":op.tsv([dict(mode=k,**c) for k,c in summary.items()]),
         "cases.jsonl.gz":op.score.compressed(visits)}
    proof=dict(model=model,trials=n,counts=terminal,checkpoints=pins,script=s.sha(Path(__file__)),
               files={k:s.digest(v) for k,v in out.items()})
    out["receipt.json"]=s.packed(proof)+b"\n"
    for k,b in out.items():
        publish(HERE/"summary"/f"{model}-{n:02d}"/k,b,save)
    print(model,n,terminal,len(visits),s.digest(proof))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("model",choices=("Q","G"))
    p.add_argument("n",type=int)
    p.add_argument("--save",action="store_true")
    comparison(**vars(p.parse_args()))
