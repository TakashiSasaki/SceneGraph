"""Follow the 016 candidate sets through merging, selection and one-to-one object assignment."""
import argparse
import csv
from collections import Counter,defaultdict
from itertools import chain

import diagram_trials as d
from diagram_trial_view import localized
from replay_recognition import r
from tum_lookup import check,unique,tsv


STEPS=("verifyQ","verifyG")
REASONS=("upstream_failed","empty","no_overlap","generation_failed","dropped","unassigned","wrong_name","named")
BINS=("blocked","empty","1-4","5-12","13-24","25-40","41+")


def size(n):
    if n is None:
        return "blocked"
    check(n>=0,"negative offer count")
    return BINS[1 if not n else 2 if n<=4 else 3 if n<=12 else 4 if n<=24 else 5 if n<=40 else 6]


def pair_possible(a,b):
    return bool(a and b and len(set(a)|set(b))>=2)


def offer(key,fid,prior):
    needed=r.upstream(key)
    check(needed==d.graphs.parents(key) and key in d.graphs.REFINE,"unrecognized proposal set")
    parents=[(k,prior[k][fid])for k in needed]
    missing=[k for k,p in parents if p["outcome"]!="ok"]
    if missing:
        return None,None,missing
    pool,trace=r.merge([(k,p["nodes"])for k,p in parents])
    check(len(pool)==sum(int(x["kept"])for x in trace)and len(trace)==sum(len(p["nodes"])for k,p in parents),
          "candidate merge")
    return pool,len(trace),missing


def overlaps(pool,truth):
    return {k:{p["id"]for p in pool if r.iou(p["bbox"],v["bbox"])>=.5}for k,v in truth.items()}


def eligibility(key,fid,head,gold,raw,trace,failures,assigned):
    candidates=overlaps(trace or (),gold)
    retained={x["id"]for x in raw["nodes"]}
    valid=raw["outcome"]=="ok"
    for ref,g in sorted(gold.items()):
        if g["kind"]!="item":
            continue
        parent=g["parent_id"]
        match=assigned.get(ref,{})
        has=localized(match.get("event_id"),fid)
        proposed=candidates[ref]
        kept=proposed&retained
        pair=pair_possible(proposed,candidates[parent])
        remaining=pair_possible(kept,candidates[parent]&retained)
        check(valid==bool(match)and (not has or has in kept) and (not match.get("both") or remaining),
              "assignment requires an accepted candidate")
        reason=("upstream_failed"if failures else "empty" if not trace else "no_overlap"if not proposed
                else "generation_failed"if not valid else "dropped"if not kept else "unassigned" if not has
                else "wrong_name" if not match["named"] else "named")
        yield dict(**head,reference=ref,parent=parent,offered=len(proposed) if not failures else "-",
                   parent_offered=len(candidates[parent])if not failures else "-",
                   both_possible=int(pair)if not failures else "-",kept=len(kept)if valid else "-",
                   both_kept=int(remaining)if valid else "-",matched=has or "-",
                   both=int(bool(match.get("both")))if valid else "-",edge=int(bool(match.get("edge")))if valid else "-",
                   reason=reason)


def coverage(key,fs,prior,truth):
    """This part can be checked before recaptioning. It does not inspect completed verifier outputs."""
    for frame in fs:
        fid=frame["frame_id"]
        trace,n,fail=offer(key,fid,prior)
        group=overlaps(trace or (),truth[fid])
        items=[ref for ref,p in truth[fid].items()if p["kind"]=="item"]
        count=len(trace)if trace is not None else None
        yield dict(condition=key,scene=frame["scene_id"],frame=fid,ms=frame["t_ms"],
            status="blocked"if fail else "reply"if trace else "empty",failed="|".join(fail)or "-",
            offered=count if count is not None else "-",submitted=n if n is not None else "-",
            dino=sum(v["origin"]=="R2-D"for v in trace)if trace is not None else "-",
            band=size(count),objects=len(items),overlap=sum(bool(group[o])for o in items),
            pair=sum(pair_possible(group[o],group[truth[fid][o]["parent_id"]])for o in items))


def detail(key,fs,prior,truth,data,assignments,tasks):
    per,proof=[],[]
    for call in coverage(key,fs,prior,truth):
        fid=call["frame"]
        g=truth[fid]
        raw=data[fid]
        task=tasks[raw["task_id"],]
        trace,n,fail=offer(key,fid,prior)
        pool=unique(trace or [],"id")
        used=unique(raw["nodes"],"id")
        check(set(used)<=set(pool)and all(node["bbox"]==pool[k]["bbox"] for k,node in used.items()),
              "unoffered or moved candidate")
        expected={"blocked":"upstream_failed","reply":"reply","empty":"no_candidates"}[call["status"]]
        check(task["kind"]==expected and raw["outcome"]==(task["outcome"]or task["state"]),
              "different actual invocation")
        changed=sum(node["label"].strip().casefold()!=pool[k]["label"].strip().casefold()for k,node in used.items())
        when={k:call[k]for k in ("condition","scene","frame","ms")}
        entries=list(eligibility(key,fid,when,g,raw,trace,fail,assignments.get((key,fid),{})))
        check(call["overlap"]==sum(x["offered"]not in ("-",0) for x in entries) and
              call["pair"]==sum(x["both_possible"]==1 for x in entries),"overlap counts")
        proof.extend(entries)
        per.append(dict(**call,outcome=raw["outcome"],kept=len(used),renamed=changed,
                        dino_kept=sum(pool[k]["origin"]=="R2-D" for k in used),edges=len(raw["edges"]),
                        seconds=float(task["seconds"])if expected=="reply"else 0,
                        hit=sum(x["matched"]!="-"for x in entries),named=sum(x["reason"]=="named"for x in entries),
                        both=sum(x["both"]==1 for x in entries),edge=sum(x["edge"]==1 for x in entries)))
    check(len(proof)==4656 and len(per)==288,"missing exposure")
    return per,proof


def rollup(frames,k):
    source=[p for p in frames if p["condition"]==k]
    for band,scene in [("all",s)for s in ("all",*d.base.SCENES)]+[(b,"all")for b in BINS]:
        group=[x for x in source if scene in ("all",x["scene"]) and band in ("all",x["band"])]
        counts=Counter(r["status"]for r in group)
        result=Counter(r["outcome"]for r in group)
        def total(name):
            return sum(x[name]for x in group if x[name]!="-")
        check(counts["blocked"]==result["upstream_failed"] and
              counts["reply"]+counts["empty"]==result["ok"]+result["invalid"]+result["truncated"],
              "unclassified outcome")
        yield dict(condition=k,scene=scene,band=band,frames=len(group),calls=counts["reply"],
                   blocked=counts["blocked"],empty=counts["empty"],truncated=result["truncated"],
                   invalid=result["invalid"],seconds=round(total("seconds"),3),
                   **{key:total(key)for key in ("submitted","offered","dino","kept","renamed","dino_kept",
                     "edges","objects","overlap","pair","hit","named","both","edge")})


def drop_summary(items,k):
    part=[p for p in items if p["condition"]==k]
    for scene in ("all",*d.base.SCENES):
        group=[x for x in part if scene in ("all",x["scene"])]
        counts=Counter(x["reason"]for x in group)
        check(set(counts)<=set(REASONS),"new drop category")
        yield dict(condition=k,scene=scene,objects=len(group),**{k:counts[k]for k in REASONS},
                   both_possible=sum(x["both_possible"]==1 for x in group),
                   both_kept=sum(x["both_kept"]==1 for x in group),both=sum(x["both"]==1 for x in group),
                   edge=sum(x["edge"]==1 for x in group))


def addition(entries,prior,phase):
    suffix=phase[-1]
    first="R6-noD-"+suffix
    second="R6-withD-"+suffix
    index=unique(entries,"condition","frame")
    for (method,fid),a in index.items():
        if method!=first:
            continue
        b=index[second,fid]
        base,_,f=offer(first,fid,prior)
        extended,_,g=offer(second,fid,prior)
        check(f==g and (f or (base==extended[:len(base)]and
              all(n["origin"]=="R2-D"for n in extended[len(base):]))),"different non-DINO input")
        check(b["overlap"]>=a["overlap"]and b["pair"]>=a["pair"],"candidate loss before selection")
        fields=("status","offered","outcome","kept","seconds","overlap","pair","hit","named","both","edge")
        yield dict(scene=a["scene"],frame=fid,ms=a["ms"],first=first,second=second,
                   category="blocked"if f else "unchanged"if base==extended else "added",
                   new_boxes="-"if f else len(extended)-len(base),
                   **{k+"_a":a[k] for k in fields},**{k+"_b":b[k] for k in fields})


def effects(added):
    for category in ("all","blocked","unchanged","added"):
        group=[r for r in added if category in ("all",r["category"])]
        score={}
        for s in ("a","b"):
            score["calls_"+s]=sum(x["status_"+s]=="reply"for x in group)
            score["failed_"+s]=sum(x["outcome_"+s] in ("invalid","truncated")for x in group)
            for h in ("seconds","overlap","pair","hit","named","both","edge"):
                field=h+"_"+s
                score[field]=round(sum(x[field]for x in group),3)
        yield dict(category=category,frames=len(group),extra=sum(x["new_boxes"]for x in group
                   if x["new_boxes"]!="-"),**score)


METRICS=("position","named","edge")


def window_comparison(rows):
    """Contrast all observations with the very same items on frames valid on both sides."""
    common=[(a,b) for a,b in rows if a["both"]!="-" and b["both"]!="-"]
    for metric in METRICS:
        def hit(it):
            if metric=="position":
                return it["matched"]!="-"
            return it["reason"]=="named" if metric=="named" else it["edge"]==1
        stats={}
        for j,side in enumerate("ab"):
            all_hits=[pair[j]["frame"]for pair in rows if hit(pair[j])]
            shared=[pair[j]["frame"]for pair in common if hit(pair[j])]
            stats["all_"+side]=int(bool(all_hits))
            stats["joint_"+side]=int(bool(shared)) if common else "-"
            stats["exclusive_"+side]=int(bool(all_hits)and not shared)
            stats["hits_"+side]=" ".join(all_hits) or "-"
            stats["shared_hits_"+side]=" ".join(shared) or "-"
        yield dict(metric=metric,exposures=len(rows),common=len(common),**stats)


def scene_contrasts(proof,phase):
    suffix=phase[-1]
    methods=("R6-noD-"+suffix,"R6-withD-"+suffix)
    refs=unique(proof,"condition","frame","reference")
    groups=defaultdict(list)
    for (key,fid,ref),a in refs.items():
        if key==methods[0]:
            b=refs[methods[1],fid,ref]
            check(a["scene"]==b["scene"]and a["ms"]==b["ms"]and a["parent"]==b["parent"],"reference drift")
            groups[a["scene"],fid.partition(":")[0],ref].append((a,b))
    check(len(groups)==388 and all(len(v)==12 for v in groups.values()),"missing item or frame")
    data=[dict(scene=s,segment=t,reference=r,**row)for (s,t,r),v in sorted(groups.items())
          for row in window_comparison(sorted(v,key=lambda p:p[0]["frame"]))]
    with (d.DEST/phase/"pairs.tsv").open(encoding="utf8")as f:
        anchor=unique([r for r in csv.DictReader(f,delimiter="\t")
                       if (r["first"],r["second"])==methods],"metric","scope")
    summary=[]
    for metric in METRICS:
        for scene in ("all",*d.base.SCENES):
            parts=[r for r in data if r["metric"]==metric and scene in ("all",r["scene"])]
            common=[r for r in parts if r["common"]]
            tally={}
            for scope,subset,field in (("all",parts,"exposures"),("joint",common,"common")):
                a=sum(x[scope+"_a"] for x in subset)
                b=sum(x[scope+"_b"] for x in subset)
                both=sum(x[scope+"_a"]*x[scope+"_b"] for x in subset)
                tally.update({scope+"_a":a,scope+"_b":b,scope+"_diff":b-a})
                if scene=="all":
                    check([len(subset),sum(x[field]for x in subset),both,a-both,b-both,len(subset)-a-b+both]==
                          [int(anchor[metric,scope][k])for k in ("intervals","exposures","both","left","right","neither")],
                          "frame-level candidates disagree with interval-level scoring")
            for side in "ab":
                k="exclusive_"+side
                tally[k]=sum(x[k]for x in parts)
                check(tally[k]==tally["all_"+side]-tally["joint_"+side],"unexplained loss")
            summary.append(dict(metric=metric,scene=scene,intervals=len(parts),joint=len(common),**tally))
    return data,summary


def tables(phase):
    fs,sources,objects,truth,questions,answers,base=d.fixed_reference()
    prior=dict(base)
    for key in ("Q","G"):
        extra,_,_=d.check_inputs(d.DEST/key,key,prior,list(sources.values()))
        prior.update(extra)
    data,jobs,_=d.check_inputs(d.DEST/phase,phase,prior,list(sources.values()))
    matches=defaultdict(dict)
    for e in d.read_rows(d.DEST/phase,"matches"):
        group=matches[e["condition"],e["frame_id"]]
        check(e["reference"]not in group,"duplicate match")
        group[e["reference"]]=e
    tasks=unique(jobs,"task")
    entries,proof=[],[]
    for k in d.METHODS[phase]:
        rows,items=detail(k,fs,prior,truth,data[k],matches,tasks)
        entries.extend(rows)
        proof.extend(items)
    check(len(unique(entries,"condition","frame"))==1152 and len(unique(proof,"condition","frame","reference"))==18624,
          "different sample")
    groups=list(chain.from_iterable(rollup(entries,k)for k in d.METHODS[phase]))
    losses=list(chain.from_iterable(drop_summary(proof,k)for k in d.METHODS[phase]))
    added=list(addition(entries,prior,phase))
    check(len(added)==288,"incomplete DINO comparison")
    windows,scenes=scene_contrasts(proof,phase)
    return {"dino-windows.tsv.gz":tsv(windows),"dino-scenes.tsv":tsv(scenes),
            "offers.tsv.gz":tsv(entries),"availability.tsv.gz":tsv(proof),"candidate-groups.tsv":tsv(groups),
            "candidate-losses.tsv":tsv(losses),"additional.tsv":tsv(added),"dino-effect.tsv":tsv(list(effects(added)))}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=STEPS)
    parser.add_argument("--save",action="store_true")
    opt=parser.parse_args()
    d.write_or_verify(d.DEST/opt.stage,tables(opt.stage),opt.save)
