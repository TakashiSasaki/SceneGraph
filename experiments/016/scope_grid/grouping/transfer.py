"""Test the frozen grouping rules on the existing fixed-vocabulary pools across eight scenes."""
import argparse
from collections import Counter,defaultdict
from pathlib import Path

from register_groups import HERE,PLAN,plan,s,arrange,parent_context,require,publish
from grid_pairs import decode,score,tsv
from evaluate_groups import visibility

SRC=HERE.parents[1]/"revisit/labels"
PAN=SRC/"photos"
OUT=HERE/"transfer"
SCENES=("shelf","crowded","room","desk","books","warehouse","boxes","nested")
SETS={"revisit":(160,2846,1269),"real":(16,47,20),"synthetic":(8,183,68)}


def design(save=False):
    plan()
    pinned={}
    for d in (SRC,PAN):
        upstream=s.read(d/"source.json")
        truth=s.read(d/"assessment.json")
        parent=s.sha(d/"source.json")
        require((truth["graphs"] if d==SRC else truth["inputs"]["experiments/016/revisit/labels/photos/source.json"])==parent,"source unpaired")
        require(s.sha(d/"graphs.jsonl.gz")== (upstream["graphs"] if d==SRC else upstream["files"]["graphs.jsonl.gz"])
                and s.sha(d/"matches.jsonl.gz")==truth["files"]["matches.jsonl.gz"]
                and s.sha(d/"design.json")==upstream["design"],"changed evidence")
        pinned[d.name]=[parent,s.sha(d/"assessment.json")]
    doc=SRC.parent/"tables/proof.json"
    require(s.sha(doc)==s.read(SRC/"assessment.json")["truth"] and
            s.sha(doc.parent/"objects.jsonl.gz")==s.read(doc)["tables"]["objects.jsonl.gz"],"changed references")
    jobs=s.read(SRC/"design.json")["tasks"]+[j.replace("-geo/","/") for j in
         s.read(PAN/"design.json")["tasks"] if "-geo/" in j]
    tasks=[f"{j}/{meta}/{order}/{extra}" for j in jobs for meta in ("known","unknown")
           for order in arrange.ORDERS for extra in arrange.EXTRAS]
    require(len(tasks)==len(set(tasks))==66240,"task count")
    record=dict(pinned=pinned,grouping=s.sha(PLAN),code=s.sha(Path(__file__)),plan=s.sha(HERE/"TRANSFER.md"),
                tasks=tasks)
    publish(OUT/"design.jsonl.gz",score.compressed([record]),save)
    return tasks


def cases():
    gold={r["meta"]["id"]:r for r in decode((SRC.parent/"tables/objects.jsonl.gz").read_bytes())
          if r["task"].startswith("R2-low/")}
    require(len(gold)==160,"anchor photos")
    for pred,match in zip(decode((SRC/"graphs.jsonl.gz").read_bytes()),decode((SRC/"matches.jsonl.gz").read_bytes()),strict=True):
        require(pred["task"]==match["task"],"wrong frame")
        cond,image=pred["task"].split("/")
        ref=gold[image]
        links=[(k,g["parent"],g["predicate"]) for k,g in ref["objects"].items() if g["pair"]]
        yield "revisit",SCENES[ref["meta"]["scene"]],cond,image,pred["nodes"],links,match["typed"]
    predictions=decode((PAN/"graphs.jsonl.gz").read_bytes())
    index={(x["condition"],x["id"]):x for x in predictions}
    require(len(index)==len(predictions)==864,"image panel size")
    for pred,match in zip(predictions,decode((PAN/"matches.jsonl.gz").read_bytes()),strict=True):
        cond,image=pred["condition"],pred["id"]
        require((cond,image)==(match["condition"],match["id"]),"wrong panel order")
        if not cond.endswith("-geo"):
            continue
        name=cond[:-4]
        require(pred["nodes"]==index[name+"-relations",image]["nodes"],"two node sets")
        links=[(r["id"],r["target"],r["predicate"]) for r in match["objects"] if "both" in r]
        typed={r["id"]:r["typed"] for r in match["objects"] if r["typed"]}
        require(len(links)==match["counts"]["refs_typed"] and
                sum(x in typed and y in typed for x,y,_ in links)==match["counts"]["both"],"panel reference drift")
        yield match["medium"],match["scene"],name,image,pred["nodes"],links,typed


def simulate(nodes,links,typed):
    require(len(set(typed.values()))==len(typed) and set(typed.values())<={x["id"] for x in nodes},"wrong assignment")
    pairs=[(k,p,r,typed.get(k),typed.get(p)) for k,p,r in links]
    for kind in ("known","unknown"):
        items=nodes if kind=="known" else [dict(n,kind=kind) for n in nodes]
        for order,extra,groups in arrange.layouts(items,s,parent_context.parent_hint):
            table={}
            for main,aux in groups:
                ids=set(main+aux)
                for k in main:
                    table[k]=ids
            hit={k for k,p,r,a,b in pairs if visibility(table,a,b)}
            if order=="registered" and extra=="same":
                ref=hit
                calls=len(groups)
            require(calls==len(groups),"different call count")
            counts=Counter(images=1,calls=calls,nodes=len(items),helpers=sum(len(g[1]) for g in groups))
            for prefix,edges in (("all",pairs),("inside",[g for g in pairs if g[2]=="inside"])):
                ids={x[0] for x in edges}
                both={k for k,p,r,a,b in edges if a and b}
                require(len(ids)==len(edges) and hit&ids<=both,"invalid parent")
                counts.update({prefix+"_"+k:v for k,v in
                              dict(n=len(ids),both=len(both),shown=len(hit&ids),gain=len((hit-ref)&ids),
                                   loss=len((ref-hit)&ids)).items()})
            yield kind,order,extra,counts,sorted(hit),sorted(hit-ref),sorted(ref-hit)


def run(save):
    jobs=design()
    totals=defaultdict(Counter)
    detail=[]
    for dataset,scene,cond,img,nodes,links,typed in cases():
        require(scene in SCENES,"unknown scene")
        for kind,order,extra,z,hit,add,lost in simulate(nodes,links,typed):
            key=f"{cond}/{img}/{kind}/{order}/{extra}"
            require(jobs[len(detail)]==key,"unexpected task "+key)
            for tag in ["all",scene]+(["except_nested"] if scene!="nested" else []):
                totals[dataset,tag,cond,kind,order,extra].update(z)
            detail.append(dict(task=key,source=dataset,scene=scene,shown=hit,gained=add,lost=lost,counts=z))
    require(len(detail)==len(jobs) and len(totals)==3*10*18*2*10,"missing tasks")
    rows=[]
    for (ds,scene,cond,kind,order,extra),z in sorted(totals.items()):
        if scene=="all":
            require((z["images"],z["all_n"],z["inside_n"])==SETS[ds],"denominator")
        old=totals[ds,scene,cond,kind,"registered","same"]
        for tag in ("all_","inside_"):
            require(z[tag+"shown"]-old[tag+"shown"]==z[tag+"gain"]-z[tag+"loss"],"unpaired")
        rows.append(dict(dataset=ds,scene=scene,condition=cond,kind=kind,order=order,extra=extra,**z))
    tables={"summary.tsv":tsv(rows),"cases.jsonl.gz":score.compressed(detail)}
    proof=dict(design=s.sha(OUT/"design.jsonl.gz"),tasks=len(jobs),files={k:s.digest(v) for k,v in tables.items()})
    for k,v in tables.items():
        publish(OUT/k,v,save)
    publish(OUT/"receipt.json",s.packed(proof)+b"\n",save)
    print(len(detail),len(rows),s.digest(proof))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("action",choices=("register","measure"))
    cli.add_argument("--save",action="store_true")
    args=cli.parse_args()
    if args.action=="register":
        print(len(design(args.save)))
    else:
        run(args.save)
