"""C02 response diagnosis. Score graph alternatives only after their replay has finished."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse

import recover as repair
from register import HERE,PLAN,BY_ID,op,plan,require,s
from diagnostic_proof import publish_result as publish
import checkpoint as ck


def measure(ref,graph):
    nodes,edges=graph["nodes"],graph["edges"]
    mapped=ck.match(nodes,edges,ref)
    parents=op.score.metric.parents_of({(e["subject_id"],e["predicate"],e["object_id"]) for e in edges})
    stats=Counter(nodes=len(nodes),edges=len(edges),multiple=sum(len(v)>1 for v in parents.values()))
    for k,o in mapped.items():
        v=ref["nodes"][k]
        item=op.GROUPS[v["category"]]=="item"
        stats.update(visible=1,box=int(bool(o["box"])),typed=int(bool(o["typed"])),
                     item_typed=int(item and bool(o["typed"])),items=int(item))
        if not v["parent"]:
            continue
        match=o["typed_hit"]
        stats.update(links=1,both=int(o["typed_both"]),hits=int(match),
                     unambiguous=int(o["typed_unique"]),reverse=int(o["reverse"]),
                     box_hits=int(o["box_hit"]),item_both=int(item and o["typed_both"]),
                     item_hits=int(item and match),item_unique=int(item and o["typed_unique"]))
        b=v["parent"]
        if v["relation"]==ref["nodes"][b]["relation"]=="inside":
            stats.update(pairs=1,two=int(o["typed_unique"] and mapped[b]["typed_unique"]))
    return stats,mapped


def assess(t,cfg):
    seal,saved,failures=repair.observations(t,cfg)
    refs=op.score.references()
    entries=[]
    agg=defaultdict(Counter)
    for result in saved:
        mode,photo,stage,final=[result[k] for k in ("cond","photo","stage","final")]
        official=result["reference"]
        control={v["id"]:v for v in official["objects"]}
        base=None
        for policy,g in result["graphs"].items():
            scores,alignment=measure(refs[photo],g)
            if policy=="registered" or (policy=="partial" and final):
                label="scored" if policy=="registered" else "generated"
                require({k:v[label] for k,v in control.items()}==alignment,"changed control "+photo+" "+label)
            if policy=="partial":
                base=alignment
            old=base or alignment
            gained=[]
            lost=[]
            for key,r in alignment.items():
                if bool(r.get("typed_hit"))!=bool(old[key].get("typed_hit")):
                    (gained if r["typed_hit"] else lost).append(key)
            scores.update(images=1,original_ok=int(final and official["status"]=="ok"),
                          gained=len(gained),lost=len(lost))
            scores.update({k:int(result[k]) for k in
                           ["calls","invalid","pure","same","conflict","blocked","only_repeat"]})
            task="/".join([mode,photo,stage,policy])
            agg[mode,stage,final,policy].update(scores)
            entries.append(dict(task=task,graph=s.digest({k:g[k] for k in ("nodes","edges")}),
                                original=official["status"],final=final,counts=scores,gained=gained,lost=lost,
                                matches=alignment))
    report=[]
    for (mode,stage,final,policy),z in agg.items():
        require((z["images"],z["visible"],z["items"],z["links"],z["pairs"])==(6,72,20,66,32),
                "unexpected denominator")
        part=agg[mode,stage,final,"partial"]
        if policy!="registered":
            require(part["hits"]+z["gained"]-z["lost"]==z["hits"],"changed edge totals")
        report.append(dict(mode=mode,stage=stage,terminal=int(final),policy=policy,**z))
    require(sum(x["invalid"] for x in report if x["policy"]=="partial")==len(failures),"missing failure")
    return seal,report,entries,failures


def run(names,save=False):
    design=plan()
    configs=op.score.register()
    require(len(set(names))==len(names),"duplicate task")
    for name in names:
        t=BY_ID[name]
        key,report,entries,failures=assess(t,configs[name])
        require([r["task"] for r in entries]==design["tasks"][name],"incomplete comparison")
        files={"summary.tsv":op.tsv(report),"observations.jsonl.gz":op.score.compressed(entries),
               "invalid.jsonl.gz":op.score.compressed(failures)}
        proof=dict(name=name,design=s.sha(PLAN),upstream=key,
                   code={p.name:s.sha(p) for p in (Path(__file__),Path(repair.__file__))},
                   graphs=len(entries),invalid=len(failures),hashes={k:s.digest(v) for k,v in files.items()})
        files["receipt.json"]=s.packed(proof)+b"\n"
        for f,data in files.items():
            publish(HERE/"reports"/name/f,data,save)
        print(name,len(entries),len(failures),s.digest(proof),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("runs",nargs="+",choices=tuple(BY_ID))
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    run(args.runs,args.save)
