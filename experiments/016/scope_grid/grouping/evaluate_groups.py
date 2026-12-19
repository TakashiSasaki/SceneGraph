"""Replay original first-pass visibility, then compare same-size and extra-context variants."""
from collections import Counter
import argparse

from register_groups import HERE,alt,arrange,plan,parent_context,PLAN,require,s,publish
from grid_pairs import Trial,decode,tsv,verified,score
from by_object import GROUPS
from opportunity import response


def baseline(block):
    roots=[HERE.parent/d/block for d in ("pairs","opportunity","alternate")]
    pin=[]
    linked=None
    for folder in roots:
        p=folder/"proof.json"
        seal=s.read(p)
        require(seal["block"]==block and (not linked or seal["source"]==linked),"broken input chain")
        linked=s.sha(p)
        pin.append(linked)
    base={}
    for folder,only_final in zip(roots[1:],(True,False)):
        p=folder/"cases.jsonl.gz"
        require(s.read(folder/"proof.json")["hashes"][p.name]==s.sha(p),"changed parent cases")
        states={}
        for r in decode(p.read_bytes()):
            if only_final and not r["final"]:
                continue
            key=(r["run"],r["mode"][:2],r["image"],r["child"])
            vals={k:r["counts"][k+"_initial"] for k in ("typed","box")}
            states.setdefault(key,{})[r["mode"][3:]]=vals
        require(len(states)==198,"incomplete reference data")
        for k,v in states.items():
            require(set(v)=={"global","local"} and v["global"]==v["local"],"different initial visibility")
            base.setdefault(k,{})["fixed" if only_final else "any"]=v["global"]
    require(len(base)==198,"unpaired references")
    return base,s.read(roots[0]/"proof.json")["proofs"],pin


def visibility(scope,x,y):
    if x is None or y is None:
        return 0
    require(x!=y,"same endpoints")
    return int(y in scope[x])


def analyze(trial,row,nodes,base):
    # Generate every layout before consulting reference boxes or fixed assignments.
    variants=list(arrange.layouts(nodes,s,parent_context.parent_hint))
    image,mode=row["image"],row["mode"][:2]
    refs={n["id"]:n for n in row["objects"]}
    candidates=alt.candidates(nodes,score.references()[image]["nodes"])
    for order,extra,groups in variants:
        scope={}
        for main,aux in groups:
            choices=set(main+aux)
            for key in main:
                scope[key]=choices
        header=dict(run=trial.name,mode=mode,image=image,order=order,extra=extra)
        cases=[]
        for child,r in refs.items():
            if not r["parent"]:
                continue
            target=r["parent"]
            baseline=base[trial.name,mode,image,child]
            scores={}
            for kind in ("typed","box"):
                x,y=r["pool"][kind],refs[target]["pool"][kind]
                seen=visibility(scope,x,y)
                prior=baseline["fixed"][kind]
                possible=any((scope[k]-{k}) & candidates[kind][target] for k in candidates[kind][child])
                both=int(x is not None and y is not None)
                require(seen<=both and seen<=possible,"missed witness")
                if order=="registered" and extra=="same":
                    require(seen==prior and possible==baseline["any"][kind],"registered visibility differs")
                scores.update({kind+"_both":both,kind:seen,kind+"_any":int(possible),
                               kind+"_gain":int(seen and not prior),kind+"_loss":int(prior and not seen)})
            cases.append(dict(**header,group=GROUPS[r["category"]],child=child,parent=target,
                              ids=[r["pool"]["typed"],refs[target]["pool"]["typed"]],counts=scores))
        yield dict(**header,pool=row["pool_file"],groups=groups),cases


def run(model,tiles,depth,configs,design,save=False):
    block=f"{model}-t{tiles}-d{depth}"
    base,seals,pin=baseline(block)
    layouts,cases,totals=[],[],[]
    for box in (20,30):
        t=Trial(model,bool(tiles),depth,box)
        rows,seal=verified(t,configs[t.name])
        require(seal==seals[t.name] and configs[t.name]["batch"]==12,"different grouping protocol")
        path=score.REPORTS/t.name/"events.jsonl.gz"
        events={r["task"]:r for r in decode(path.read_bytes())}
        done=[]
        for row in rows:
            if not row["mode"].endswith("global"):
                continue
            event=events[row["pool_task"]]
            require(event["source_ref"]==row["pool_file"],"changed pool reference")
            nodes=response(t,event)["nodes"]
            for layout,new in analyze(t,row,nodes,base):
                layouts.append(layout)
                cases.extend(new)
                done.append("/".join(layout[k] for k in ("mode","image","order","extra")))
        require(done==design["tasks"][t.name],"missed or repeated group")
        for mode in (["r1","r5"] if box==20 else ["r5"]):
            for order in arrange.ORDERS:
                for extra in arrange.EXTRAS:
                    key=t.name,mode,order,extra
                    def matches(r):
                        return (r["run"],r["mode"],r["order"],r["extra"])==key
                    groups=[g for r in layouts if matches(r) for g in r["groups"]]
                    edges=[c for c in cases if matches(c)]
                    for kind,size in (("all",66),("item",20),("box",40),("other",6)):
                        count=Counter()
                        for c in edges:
                            if kind in ("all",c["group"]):
                                count.update(c["counts"])
                                count["n"]+=1
                        require(count["n"]==size,"reference count")
                        # 'box' in the trial parameters denotes the DINO threshold.
                        for metric in ("box","typed"):
                            count[metric+"_shown"]=count.pop(metric)
                        totals.append(dict(**t.parameters(),mode=mode,order=order,extra=extra,group=kind,
                                           calls=len(groups),main=sum(len(a) for a,b in groups),
                                           helpers=sum(len(b) for a,b in groups),**count))
    require((len(layouts),len(cases),len(totals))==(180,1980,120),"size mismatch")
    files={"summary.tsv":tsv(totals),"cases.jsonl.gz":score.compressed(cases),
           "groups.jsonl.gz":score.compressed(layouts)}
    proof=dict(block=block,design=s.sha(PLAN),inputs=pin,hashes={k:s.digest(v) for k,v in files.items()})
    files["proof.json"]=s.packed(proof)+b"\n"
    for key,content in files.items():
        publish(HERE/"reports"/block/key,content,save)
    print(block,len(layouts),len(cases),s.digest(proof),flush=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("blocks",nargs="+",help="Q-t0-d0 etc.")
    cli.add_argument("--save",action="store_true")
    args=cli.parse_args()
    design=plan()
    configs=score.register()
    for name in args.blocks:
        m,t,d=name.split("-")
        require(m in ("Q","G") and t in ("t0","t1") and d in ("d0","d1","d2"),"bad block")
        run(m,int(t[1]),int(d[1]),configs,design,args.save)
