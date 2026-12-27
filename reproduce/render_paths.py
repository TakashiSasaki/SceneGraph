"""Find the first missed prerequisite for the original 120 object questions on I4."""
import argparse
from collections import Counter
import json

import render_view as v
from render_refine import q,ALL,DEST,HERE,blobs,table,require,check_or_save

STEPS=("visible","processed","box","kind","complete_masks","all_boxes","valid_path","ranked","top3","top1")
REASONS=("not_visible","processing","missed","category","masked_ancestor","missing_ancestor",
         "relation","not_ranked","below_three","below_first","correct")


def path(inv,k):
    ids=[]
    while k:
        require(k in inv and k not in ids,"missing or cyclic reference parent")
        ids.insert(0,k)
        k=inv[k]["parent"]
    return ids


def matching(scene,ref):
    assignment=q.search.correspondence(scene,ref)
    inverse={o:k for k,o in assignment.items()}
    require(len(assignment)==len(inverse),"non-unique assignment")
    return assignment,inverse


def object_steps(scene,ref,mapped,oid):
    """Count only one coherent object, view and hierarchy at a time."""
    direct,inv=mapped
    parent_path=path(ref["inv"],oid)
    joint={k:False for k in STEPS[:7]}
    result=dict(frame=scene["frame_id"],object=oid,expected=" ".join(parent_path),
                target_node=inv.get(oid,"-"),no_mask=" ".join(o for o in parent_path if o not in ref["boxes"])or "-",
                no_box=" ".join(o for o in parent_path if o not in inv)or "-",issue="-",actual="-")
    joint["visible"]=oid in ref["boxes"]
    joint["processed"]=joint["visible"]and scene["outcome"]=="ok"
    joint["box"]=joint["processed"]and oid in inv
    joint["kind"]=joint["box"]and ref["inv"][oid]["category"]==scene["nodes"][inv[oid]]["category"]
    joint["complete_masks"]=joint["kind"]and result["no_mask"]=="-"
    joint["all_boxes"]=joint["complete_masks"]and result["no_box"]=="-"
    if joint["kind"]:
        nodes,issue=q.find_history.trace(scene,inv[oid])
        expected=[ref["inv"][o]["relation"]for o in parent_path[1:]]
        actual=[x["relation"]for x in nodes[1:]]
        ids=[direct.get(n["id"])for n in nodes]
        result.update(issue=issue or "-",actual=" ".join(o or "?"for o in ids))
        joint["valid_path"]=not issue and ids==parent_path and expected==actual
        require(not joint["valid_path"]or joint["all_boxes"],"impossible matched path")
    return joint,result


def first_miss(flags):
    n=sum(flags)
    require(flags==[True]*n+[False]*(len(STEPS)-n),"nonmonotone path")
    return REASONS[n]


LOCAL=("has_item","has_parent","has_inner","has_room","has_all","right_parent","right_inner","right_all")


def nearby(scene,ref,mapped,oid,flags):
    loc={k:False for k in LOCAL}
    if not flags["kind"]:
        return loc
    direct,inv=mapped
    ids=path(ref["inv"],oid)
    require(len(ids)>=3 and ids[0]=="room","different scope of applicable roots")
    loc.update(has_item=True,has_parent=ids[-2]in inv,has_inner=all(k in inv for k in ids[1:]),
               has_room=ids[0]in inv,has_all=flags["all_boxes"])
    def connects(child,parent):
        if child not in inv or parent not in inv:
            return False
        links=scene["links"].get(inv[child],[])
        return len(links)==1 and tuple(links[0])==(ref["inv"][child]["relation"],inv[parent])
    loc.update(right_parent=connects(ids[-1],ids[-2]),
               right_inner=all(connects(b,a)for a,b in zip(ids[1:],ids[2:])),
               right_all=flags["valid_path"])
    require((not loc["right_parent"]or loc["has_parent"])and (not loc["right_inner"] or
             loc["has_inner"]and loc["right_parent"])and (not loc["right_all"]or loc["right_inner"]),
            "inconsistent parent coverage")
    return loc


def by_rank(variants,r):
    first=r["candidates"][:1]
    valid=bool(first and first[0]["when"])
    if valid:
        idx=first[0]["frame"],first[0]["oid"]
        chosen=variants[idx]
        require(chosen["has_item"] and chosen["right_all"]==r["exact_1"],"different top answer")
    output={}
    for mode in ("available","first"):
        pool=variants.values() if mode=="available" else [chosen]if valid else []
        output[mode]={k:int(any(e[k]for e in pool))for k in LOCAL}
    return output


def local_totals(records):
    for mode in ("available","first"):
        for name in ALL:
            data=[x for x in records if x["mode"]==mode and x["condition"]==name]
            require(len({v["query"]for v in data})==len(data)==120,"missing local probes")
            for scene in ("all",*q.SCENES):
                part=[x for x in data if scene in ("all",x["scene"])]
                yield dict(mode=mode,condition=name,scene=scene,questions=len(part),
                           **{k:sum(v[k]for v in part)for k in LOCAL})


def records(local=None):
    prompts,truth=v.library()
    refs=json.loads(blobs(DEST/"reference.json.gz"))
    for part in [*q.SETS,"refine"]:
        by_clip=json.loads(blobs(DEST/part/"scenes.json.gz"))
        maps={(m,x["frame_id"]):matching(x,refs[clip][x["frame_id"]])
              for clip,g in by_clip.items()for m,frames in g.items()for x in frames}
        for line in blobs(DEST/part/"assessments.jsonl.gz").splitlines():
            r=json.loads(line)
            if r["form"]!="queries"or r["level"]!=4 or r["task"]not in q.ACTS["identity"]:
                continue
            k,clip,m=r["id"],r["clip"],r["condition"]
            at=truth[k]["at_ms"]
            targets=prompts[k]["targets"]
            distinct=set(targets)
            require(len(distinct)==len(targets)>0 and prompts[k]["clip"]==clip,"wrong targets")
            now=[x for x in by_clip[clip][m] if x["t_ms"]<=at]
            latest=None
            if r["task"]=="last":
                latest=max((x["t_ms"]for x in now if truth[k]["object"]in
                            refs[clip][x["frame_id"]]["boxes"]),default=None)
                require(r["last_pixel_time"]==latest and distinct=={truth[k]["object"]},"last seen drift")
            checks=[]
            variants={}
            for scene in now:
                if latest is not None and scene["t_ms"]!=latest:
                    continue
                fid=scene["frame_id"]
                for oid in targets:
                    checks.append(object_steps(scene,refs[clip][fid],maps[m,fid],oid))
                    variants[fid,oid]=nearby(scene,refs[clip][fid],maps[m,fid],oid,checks[-1][0])
            if local is not None:
                for group,flags in by_rank(variants,r).items():
                    local.append(dict(mode=group,condition=m,scene=q.CLIPS[clip],query=k,**flags))
            vals={n:any(flags[n]for flags,entry in checks)for n in STEPS[:7]}
            vals.update(ranked=any(x["exact"]for x in r["candidates"]),top3=r["exact_3"],top1=r["exact_1"])
            miss=first_miss(list(vals.values()))
            _,example=max(checks,key=lambda row:sum(row[0].values()))
            tier=any(x["when"]for x in r["candidates"])
            require((not tier or vals["kind"])and (not vals["ranked"]or tier),"inconsistent ranking")
            yield dict(condition=m,scene=q.CLIPS[clip],clip=clip,query=k,task=r["task"],at=at,
                last=latest if latest is not None else "-",targets=len(distinct),frames=len(now),
                failed=r["failed"],possible_mask=int(any(z["no_mask"]=="-"for _,z in checks)),
                **{n:int(val)for n,val in vals.items()},any_when=int(tier),when_1=int(r["when_1"]),
                item_1=int(r["item_1"]),item_3=int(r["item_3"]),cause=miss,**example)


def summaries(rows):
    require(len(rows)==len({(x["condition"],x["query"])for x in rows})==1680,"incomplete sample")
    reference=None
    for m in ALL:
        group=[r for r in rows if r["condition"]==m]
        fixed={x["query"]:(x["task"],x["visible"],x["possible_mask"],x["at"],x["last"])for x in group}
        require(len(fixed)==120 and (reference is None or fixed==reference),"unpaired inputs")
        reference=fixed
        for scene in ("all",*q.SCENES):
            selected=[r for r in group if scene in ("all",r["scene"])]
            total={field:sum(x[field]for x in selected)for field in
                   ("possible_mask",*STEPS,"any_when","item_1","item_3","when_1")}
            common=dict(condition=m,scene=scene,questions=len(selected))
            failures=Counter(r["cause"]for r in selected)
            misses={k:failures[k]for k in REASONS}
            require(sum(misses.values())==len(selected)and
                    list(misses.values())==[a-b for a,b in zip([len(selected)]+[total[f]for f in STEPS],
                                            [total[f]for f in STEPS]+[0],strict=True)],"unclassified loss")
            yield dict(**common,**total),dict(**common,**misses)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    save=parser.parse_args().save
    local=[]
    detail=list(records(local))
    stages,losses=zip(*summaries(detail),strict=True)
    for name,rows in (("paths.tsv.gz",detail),("prerequisites.tsv",stages),("losses.tsv",losses),
                      ("parent-queries.tsv.gz",local),("parent-scope.tsv",list(local_totals(local)))):
        check_or_save(HERE/name,table(rows),save)
        print(name,len(rows))
