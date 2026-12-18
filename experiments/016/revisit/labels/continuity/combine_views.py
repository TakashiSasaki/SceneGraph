"""Does a second view improve evidence about a moved object? Frozen observations only."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse

from evaluate_tracks import (HERE,DESIGN,TRAJECTORIES,PROOF,rows,freeze,sha,require,packed,
                             read,digest,zipped,static_data,table,evidence as e,d)


def merged(pair,sol,indices):
    """Use predictions only. The newest observation backs each unique relation in the visit."""
    parents=defaultdict(set)
    proof={}
    for frame in pair:
        fid=frame["meta"]["frame_id"]
        for n,edges in indices["relations",fid].items():
            src=sol["tracks"][fid+"."+n]
            for rel,b in edges:
                obj=sol["tracks"][fid+"."+b]
                parents[src].add((rel,obj))
                proof[src,rel,obj]=[fid,n,b]
    return dict(parents),proof


def validate(path,verbs,proof,want,goal,identity):
    ref,rel=e.ancestor_chain(goal["objects"],want)
    evidence=[]
    for a,p,b in zip(path,verbs,path[1:]):
        fid,na,nb=proof[a,p,b]
        evidence.append([fid,na,p,nb,identity.get((fid,na)),identity.get((fid,nb))])
    held=[i<len(rel) and v[2]==rel[i] and v[4:]==ref[i:i+2] for i,v in enumerate(evidence)]
    return bool(held and held[0]),bool(len(held)==len(rel) and held and all(held)),evidence


def time_for(frame):
    return frame["meta"]["t_ms"]


def photo(frame):
    return frame["meta"]["frame_id"]


def candidates(pair,key):
    return [photo(f)+"."+f["objects"][key]["typed_node"] for f in pair
            if key in f["objects"] and f["objects"][key]["typed_node"]]


def experiment(frames,sol,indices,original):
    pairs=[frames[j:j+2] for j in range(0,len(frames),2)]
    times={photo(f):time_for(f) for f in frames}
    pair_by_id={photo(f):pair for pair in pairs for f in pair}
    identity={(photo(f),g["typed_node"]):key for f in frames for key,g in f["objects"].items() if g["typed_node"]}
    log={time_for(b[-1]):e.latest_by_track(sol["tracks"],times,time_for(b[-1])) for b in pairs[1:]}
    archive={time_for(b[-1]):merged(b,sol,indices) for b in pairs}
    for (src,k,cut,goal,change),old in zip(e.targets(pairs),original,strict=True):
        require(old["key"]==k and old["start"]==src["meta"]["id"] and old["cut_ms"]==cut and
                old["expected_frame"]==goal["meta"]["id"],"different observation")
        origins=candidates(pair_by_id[photo(src)],k)
        ends=candidates(pair_by_id[photo(goal)],k)
        fixed=old["source"]
        for policy,anchor in (("last",fixed),("either",origins[-1] if origins else None)):
            r=dict(origin=anchor,key=k,cut=cut,change=change,policy=policy,
                   expected=photo(goal),source_photo=photo(src),starts=origins,targets=ends)
            z=Counter(n=1,start=int(bool(anchor)),target=int(bool(ends)),both=int(bool(ends and anchor)))
            if anchor:
                track=sol["tracks"][anchor]
                ms,fid,node=log[cut][track]
                actual=identity.get((fid,node))
                observed=pair_by_id[fid]
                stop=time_for(observed[-1])
                require(ms<=stop<=cut,"unavailable camera")
                exact=actual==k and fid==photo(goal)
                visit=actual==k and observed is pair_by_id[photo(goal)]
                require(not visit or fid+"."+node in ends,"invalid interval evidence")
                z.update(strict=int(exact),visit=int(visit),earlier_view=int(visit and not exact))
                path1,verbs1,state1=e.trace(node,indices["relations",fid])
                local={(n,p,b):(fid,n,b) for n,edges in indices["relations",fid].items() for p,b in edges}
                index,proof=archive[stop]
                path2,verbs2,state2=e.trace(track,index)
                r.update(answer=[ms,fid,node,actual],exact=exact,visit=visit)
                for rule,path,verbs,state,data in (("single",path1,verbs1,state1,local),
                                                   ("merged",path2,verbs2,state2,proof)):
                    first,full,ev=validate(path,verbs,data,k,goal,identity)
                    ready=state=="returned"
                    z[rule+"_conflict"]+=int(state in {"cycle","ambiguous"})
                    z[rule+"_guide"]+=int(ready)
                    z[rule+"_strict_direct"]+=int(exact and ready and first)
                    z[rule+"_strict_full"]+=int(exact and ready and full)
                    z[rule+"_visit_direct"]+=int(visit and ready and first)
                    z[rule+"_visit_full"]+=int(visit and ready and full)
                    r[rule]=dict(edges=ev,state=state)
                if policy=="last":
                    require([ms,fid,node]==old["observed"] and (old["state"]=="correct")==exact and
                            old["relations"]["direct"]==z["single_strict_direct"] and
                            old["relations"]["full"]==z["single_strict_full"],"changed control")
            r["counts"]=z
            yield r,z


def outcomes(plan,totals):
    refs,edges,_=static_data(plan)
    for t,sol,old in zip(plan["tasks"],rows(TRAJECTORIES),rows(HERE/"observations.jsonl.gz"),strict=True):
        require(t==sol["task"]==old["task"],"different task order")
        c=t["detector"]
        m=t["mode"]
        seq=plan["streams"][t["clip"]]
        frames=[refs[c+"/"+k] for k in seq]
        index={u:a for k in seq for u,a in edges[c+"/"+k].items()}
        results=[]
        for r,z in experiment(frames,sol,index,old["queries"]):
            for change in ["all",r["change"]]+(["moved"] if r["change"].startswith("moved_") else []):
                totals[c,m,r["policy"],change].update(z)
            results.append(r)
        yield dict(task=t,records=results)


def run(save):
    receipt=HERE/"assessment.json"
    prior=read(receipt)
    require(all(sha(d.ROOT/p)==h for p,h in prior["inputs"].items()) and
            all(sha(HERE/p)==h for p,h in prior["results"].items()),"different archives")
    plan=read(DESIGN)
    totals=defaultdict(Counter)
    raw=zipped(outcomes(plan,totals))
    require(sum(1 for k in totals if k[-1]=="all")==324,"missing comparisons")
    for (c,m,p,k),z in totals.items():
        require(z["strict"]+z["earlier_view"]==z["visit"]<=z["both"]<=z["start"]<=z["n"],"inconsistent count")
        if k in ("all","moved"):
            require(z["n"]==dict(all=1192,moved=100)[k],"panel size")
        for rule in ("single","merged"):
            require(z[rule+"_strict_full"]<=z[rule+"_visit_full"]<=z[rule+"_visit_direct"]<=z["visit"]
                    and z[rule+"_visit_full"]<=z[rule+"_guide"],"route denominator")
    results={"views.jsonl.gz":raw,"views.tsv":table(totals,["condition","mode","anchor","change"])}
    proof=dict(input=sha(receipt),script=sha(Path(__file__)),procedure=sha(HERE/"VIEWS.md"),
               queries=sum(z["n"] for k,z in totals.items() if k[-1]=="all"),
               outputs={k:digest(v) for k,v in results.items()})
    results["views.json"]=packed(proof)+b"\n"
    for f,b in results.items():
        freeze(HERE/f,b,save)
    print(proof["queries"],digest(proof))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=("save","check"))
    run(p.parse_args().action=="save")
