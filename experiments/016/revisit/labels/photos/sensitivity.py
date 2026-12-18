"""Diagnose query ties after freezing predictions. No graph editing or reference-driven ranking."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse

from measure import a, c, d, check_inputs, MEASURES, HERE, freeze, sha, require, read, packed, digest, zipped
import metric as m

CUTOFFS=(.30,.50,.70)


def rank_intervals(q,nodes):
    def order(rows):
        return m.rank_query(rows,q["label"],q["code"],q["hint"])
    ids={n["id"] for n in nodes}
    require(len(ids)==len(nodes) and all("!"<i<"~" for i in ids),"unsupported identifiers")
    default=order(nodes)
    bounds={}
    for k,i in enumerate(default,1):
        def placed(marker):
            tmp=[dict(n,id=marker) if n["id"]==i else n for n in nodes]
            return order(tmp).index(marker)+1
        lo,hi=placed("!"),placed("~")
        require(lo<=k<=hi,"rank out of range")
        bounds[i]=[lo,hi]
    leaders=[i for i in default if bounds[i][0]==1]
    require(all(bounds[i][1]==len(leaders) for i in leaders),"noncontiguous leading tie")
    scores={n["id"]:n["score"] for n in nodes}
    strongest=max(leaders,key=scores.get,default=None)
    return default,bounds,leaders,strongest


def take(i,edges,q,expected,complete):
    path,relations,state=m.route(i,edges,q["predicates"][0]=="left_of") if i else ([],[],"not_found")
    guide=state=="answered"
    full=guide and path[:len(expected)]==expected and relations[:len(expected)-1]==q["predicates"] and (
        not complete or len(path)==len(expected))
    return dict(id=i,guide=guide,full=full,found=bool(i and i==expected[0]),path=path,relations=relations)


def audit(g,ref,query,base,threshold,ranks):
    order,bounds,leaders,strongest=ranks
    outcome=next(r for r in base["answers"] if r["id"]==query["id"])
    expected=outcome["expected"]
    edges={(e["subject_id"],e["predicate"],e["object_id"]) for e in g["edges"] if e["predicate"] in m.ASKED}
    choices={i:take(i,edges,query,expected,ref["complete"]) for i in leaders}
    empty=take(None,edges,query,expected,ref["complete"])
    first=choices[leaders[0]] if leaders else empty
    require(order==outcome["candidate_order"] and all(outcome[k]==first[k] for k in ["found","guide","full"]) and
            outcome["reported"]==first["path"] and outcome["relations"]==first["relations"],"different original result")
    target=expected[0]
    lo,hi=bounds.get(target,[0,0])
    z=Counter(n=1,tied=int(len(leaders)>1),possible3=int(0<lo<=3),stable3=int(0<hi<=3),
              stable_found=int(hi==1),possible_found=int(lo==1),possible_full=int(any(x["full"] for x in choices.values())),
              stable_full=int(bool(leaders) and all(x["full"] for x in choices.values())))
    for label,selection in [("original",first),("score",choices.get(strongest,empty)),
                             ("unique",first if len(leaders)==1 else empty)]:
        for metric in ("found","guide","full"):
            z[label+"_"+metric]+=int(selection[metric])
        z[label+"_unmatched"]+=int(selection["guide"] and not selection["full"])
    require(z["stable_full"]<=z["original_full"]<=z["possible_full"] and
            z["stable3"]<=int(outcome["found3"])<=z["possible3"] and
            z["stable_full"]==z["unique_full"],"order bounds violated")
    for k in ("box","typed","official_hit","both","hits","members_ok","count_ok"):
        z[k]=base["counts"].get(k,0)
    record=dict(task=g["condition"]+"/"+g["id"],threshold=threshold,question=query["id"],
                expected=expected,bounds=bounds,leaders=leaders,strongest=strongest,
                choices=choices,counts=z)
    return z,record


def run(save):
    plan,_=check_inputs()
    source=read(MEASURES)
    require(all(sha(d.ROOT/p)==h for p,h in source["inputs"].items()) and
            all(sha(HERE/p)==h for p,h in source["files"].items()),"scores changed")
    refs,qs=c.refs()
    groups=defaultdict(list)
    for q in qs:
        groups[q["image"]].append(q)
    allrows=[]
    totals=defaultdict(Counter)
    for t,g,old in zip(plan["tasks"],c.unpack(a.GRAPHS),c.unpack(HERE/"matches.jsonl.gz"),strict=True):
        i=g["id"]
        ref=refs[i]
        question,=[q for q in groups[i] if q["kind"]=="where"]
        ranks=rank_intervals(question,g["nodes"])
        for cut in CUTOFFS:
            result=c.score(g,ref,groups[i],threshold=cut)
            if cut==.50:
                require(packed(old)==packed(result),"different reference score")
            z,row=audit(g,ref,question,result,cut,ranks)
            require(row["task"]==t,"unexpected prediction order")
            totals[ref["medium"],g["condition"],cut].update(z)
            allrows.append(row)
    require(len(allrows)==2592 and len(totals)==216,"incomplete order audit")
    table=[dict(medium=m,condition=cond,threshold=cut,**v) for (m,cond,cut),v in sorted(totals.items())]
    out={"ties.tsv":c.as_tsv(table),"ties.jsonl.gz":zipped(allrows)}
    proof=dict(scores=sha(MEASURES),procedure=sha(HERE/"SENSITIVITY.md"),code=sha(Path(__file__)),
               queries=len(allrows),files={name:digest(b) for name,b in out.items()})
    out["sensitivity.json"]=packed(proof)+b"\n"
    for name,b in out.items():
        freeze(HERE/name,b,save)
    print(len(allrows),digest(proof))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("save","check"))
    run(parser.parse_args().action=="save")
