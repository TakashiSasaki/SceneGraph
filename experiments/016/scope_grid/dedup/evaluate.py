"""Score the four sealed CPU graphs against visible objects; replay all R5 candidate matches."""
import argparse
from collections import Counter
from pathlib import Path
from make_graphs import (TRIALS, FRAME_IDS, ROOT, score, decode, s, tsv,
                         register, manifest, load_inputs, reduce, require)
from by_object import GROUPS

m=score.metric


def edge_states(edges, mapped, targets):
    rev={v:k for k,v in mapped.items()}
    require(len(rev)==len(mapped), "assignment not one-to-one")
    out=Counter(correct=0,reverse=0,wrong=0,unmatched=0)
    for x,y in edges.items():
        a,b=rev.get(x),rev.get(y)
        if a is None or b is None:
            out["unmatched"]+=1
        elif targets.get(a)==b:
            out["correct"]+=1
        elif targets.get(b)==a:
            out["reverse"]+=1
        else:
            out["wrong"]+=1
    return out


def classify(nodes, graph, refs, source=None):
    ids={n["id"] for n in nodes}
    groups=graph["groups"]
    owner={k:j for j,g in enumerate(groups) for k in g}
    require(all(0<len(g)<=12 for g in groups) and
            sum(map(len,groups))==len(owner)==len(ids)==len(nodes) and owner.keys()==ids,"changed layout")
    adj=graph["inside"]
    require(all(k in ids and p in ids and k!=p for k,p in adj.items()),"dangling edge")
    targets={g["id"]:g["parent"] for g in refs if g["relation"]=="inside" and g["parent"]}
    items={g["id"] for g in refs if GROUPS[g["category"]]=="item"}
    require(items<=targets.keys(),"unpaired item")
    two={k for k,p in targets.items() if p in targets}
    typed={k:n["id"] for k,n in m.typed_assignment(nodes,refs,.5).items()}
    position={k:n["id"] for k,n in m.assignment(nodes,refs,.5).items()}
    if source is not None:
        for obj in source["objects"]:
            require((position.get(obj["id"]),typed.get(obj["id"]))==
                    (obj["pool"]["box"],obj["pool"]["typed"]), "original candidate mismatch")
    state=edge_states(adj,typed,targets)
    c = dict(images=1, nodes=len(ids), calls=len(groups), visible=len(refs), items=len(items),
             inside=len(targets), two=len(two), predicted=len(adj),
             unmatched=state["unmatched"], wrong=state["wrong"], reverse=state["reverse"])
    details={}
    for basis,lookup in (("position",position),("typed",typed)):
        both={k for k,p in targets.items() if k in lookup and p in lookup}
        same={k for k in both if owner[lookup[k]]==owner[lookup[targets[k]]]}
        hit={k for k in both if adj.get(lookup[k])==lookup[targets[k]]}
        chain={k for k in two if k in hit and targets[k] in hit}
        for group,keys in (("",set(lookup)),("item_",items)):
            prefix=group+basis
            c[prefix]=len(keys&lookup.keys())
            for name,values in (("both",both),("shown",same),("hit",hit),("chain",chain)):
                c[prefix+"_"+name]=len(keys&values)
        details[basis]=dict(mapping=lookup,both=sorted(both),shown=sorted(same),hit=sorted(hit),chain=sorted(chain))
    require(sum(state.values())==len(adj) and c["typed_hit"]==state["correct"],"edge count drift")
    return dict(counts=c,links=details)


def changes(primary, variant, items):
    result={}
    for field in ("position","typed"):
        for name in ("mapping","both","shown","hit","chain"):
            a,b=[set(z["links"][field][name]) for z in (primary,variant)]
            result[field+"_"+name] = dict(gain=sorted(b-a),loss=sorted(a-b),
                item_gain=sorted((b-a)&items),item_loss=sorted((a-b)&items))
    return result


def calculate(t, outputs, pools, old_rows):
    rows=[]
    for image in FRAME_IDS:
        source=outputs[t.name,image]
        pool,sha=pools[image]
        require(source["path"]==old_rows[image]["pool_file"] and sha==source["sha256"] and
                source["incomplete"]==pool["incomplete"], "changed pool")
        refs=list(score.references()[image]["nodes"].values())
        items={x["id"] for x in refs if GROUPS[x["category"]]=="item"}
        index=pool["nodes"]
        base=None
        for policy in reduce.POLICIES:
            graph=source["variants"][policy]
            keep={k for g in graph["groups"] for k in g}
            kept=[z for z in index if z["id"] in keep]
            require(policy!="raw" or len(kept)==len(index), "dropped control")
            outcome=classify(kept,graph,refs,old_rows[image] if policy=="raw" else None)
            if base is None:
                base=outcome
            rows.append(dict(run=t.name,image=image,policy=policy,**outcome,delta=changes(base,outcome,items)))
    summary=[]
    for policy in reduce.POLICIES:
        cases=[r for r in rows if r["policy"]==policy]
        total=Counter()
        for r in cases:
            total.update(r["counts"])
        require((total["images"],total["visible"],total["items"],total["inside"],total["two"])==
                (6,72,20,44,32), "missing visible objects")
        gains={}
        for label in ("position_mapping","typed_mapping","typed_both","typed_shown","typed_hit","typed_chain"):
            for k in ("item_gain","item_loss"):
                gains[label+"_"+k]=sum(len(r["delta"][label][k]) for r in cases)
        summary.append(dict(**t.parameters(),policy=policy,**total,**gains))
    return rows,summary


def run(count,save):
    register()
    folder=ROOT/f"{count:02d}"
    original=s.read(folder/"generation.json")
    data=(folder/"graphs.jsonl.gz").read_bytes()
    require(original["graphs"]==s.digest(data) and original["count"]==48*count,"invalid generation receipt")
    generated=decode(data)
    outputs={(x["run"],x["image"]):x for x in generated}
    require(len(outputs)==len(generated)==12*count,"missing or duplicate images")
    profiles=score.register()
    links,records,summary={},[],[]
    for t in TRIALS[:count*2]:
        old,pools,links[t.name]=load_inputs(t,profiles)
        rows,report=calculate(t,outputs,pools,old)
        records.extend(rows)
        summary.extend(report)
    require(original==dict(**manifest(links),graphs=s.digest(data),count=len(records)),"different inputs")
    require(len(summary)==8*count,"summary count")
    artifacts={"cases.jsonl.gz":score.compressed(records),"summary.tsv":tsv(summary)}
    receipt=dict(source=s.sha(folder/"generation.json"), code=s.sha(Path(__file__)),
                 categories=s.digest(GROUPS),references=s.digest(score.references()),
                 assignment=s.sha(Path(m.assignment.__code__.co_filename)),
                 files={k:s.digest(v) for k,v in artifacts.items()})
    artifacts["proof.json"]=s.packed(receipt)+b"\n"
    for name,payload in artifacts.items():
        score.publish(folder/name,payload,save)
    print("verified",len(records),len(summary),s.digest(receipt))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("count",type=int,choices=(10,11,12))
    cli.add_argument("--save",action="store_true")
    args=cli.parse_args()
    run(args.count,args.save)
