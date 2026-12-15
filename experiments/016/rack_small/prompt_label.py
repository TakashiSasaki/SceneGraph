"""Exploratory arm. Fix each one-word label before loading any LOCO annotation."""
from pool import (PLAN,Counter,defaultdict,require,digest,np,t,category,answer,windows,postprocess,rack)
from stages import overlaps


def fast_join(nodes,rule):
    """Equivalent to t.combine. Store IoU to the best earlier retained node per label."""
    require(rule in t.RULES,"unexpected merge rule")
    items = sorted(nodes,key=lambda n:(-n["score"],n["record"],n["source_id"]))
    top = np.zeros(len(items))
    who = [None]*len(items)
    by_name = defaultdict(list)
    valid = []
    for i,n in enumerate(items):
        if rule=="alias_inner" and n["internal_border"]:
            valid.append(False)
        else:
            valid.append(True)
            name = (category(n,"expanded") if rule!="name" else None) or n["label"]
            by_name[name].append(i)
    keep = []
    for indices in by_name.values():
        pts = np.array([items[i]["bbox"] for i in indices])
        for pos,i in enumerate(indices):
            if top[i]>=.50:
                continue
            keep.append(i)
            if pos+1==len(indices):
                continue
            ov = overlaps(pts[pos+1:],items[i]["bbox"])
            for off in np.flatnonzero(ov>=.5).tolist():
                j = indices[pos+off+1]
                if ov[off]>top[j]:
                    top[j] = ov[off]
                    who[j] = [i]
                elif ov[off]==top[j]:
                    who[j].append(i)
    ids = {idx:"n"+str(rank) for rank,idx in enumerate(sorted(keep),1)}
    output,trace = [],[]
    for i,n in enumerate(items):
        key = [n["record"],n["source_id"]]
        if not valid[i]:
            trace.append([*key,"border",None])
        elif i in ids:
            trace.append([*key,"kept",ids[i]])
            output.append(dict(n,id=ids[i]))
        else:
            trace.append([*key,"duplicate",max(ids[o] for o in who[i])])
    return output,trace


def propose(bank,native):
    require(PLAN["group"]=="single" and PLAN["text_gate"] is False and PLAN["limit"] is None and
            PLAN["window_nms"]==PLAN["merge_nms"]==.5 and PLAN["strict_box"]==[.20,.15,.10,.05] and
            len(bank)==PLAN["inputs"]==126,"unexpected pilot")
    photos = sorted({s["src"]["clip_id"] for s in bank.values()})
    require(len(photos)==PLAN["photos"]==6,"input set")
    low = min(PLAN["strict_box"])
    stage = Counter()
    for a in bank.values():
        require(a["group"]==[x+"." for x in rack.WORDS] and len(a["group"])==PLAN["queries_each"],
                "multi-word queries cannot be substituted")
        out,index,trace = postprocess(a,low,True)
        require(len(trace)==np.count_nonzero((a["score"]>low)&a["valid"]),"lost candidate")
        a["post"]["prompt"] = (out,index)
        for cut in PLAN["strict_box"]:
            stage[f"score>{cut}"] += int(np.count_nonzero(a["score"]>cut))
            stage[f"within_nms>{cut}"] += sum(n["score"]>cut for n in out)
    conditions = {}
    for source in PLAN["sources"]:
        for rule in PLAN["rules"]:
            ref = f"single/{source}-{rule}-R2-low"
            for cut in PLAN["strict_box"]:
                key = f"prompt/{source}-{rule}-{round(cut*100):02d}"
                conditions[key] = dict(group="single",source=source,code="prompt",cut=cut,
                                       forced=True,ref=ref,photos={})
            for photo in photos:
                inputs = windows(bank,"single",photo,source)
                refnodes = [n for a in inputs for n in a["post"]["R2-low"][0]]
                prior = native[ref,photo]
                require(fast_join(refnodes,rule)==(prior["nodes"],prior["trace"]),"fast merge drift")
                pool = [n for a in inputs for n in a["post"]["prompt"][0]]
                merged,trace = fast_join(pool,rule)
                scores = {(n["record"],n["source_id"]):n["score"] for n in pool}
                require(len(scores)==len(trace)==len(pool),"bad merge coverage")
                # Both NMS procedures are score-descending. A stricter threshold only drops a suffix.
                for cut in PLAN["strict_box"]:
                    key = f"prompt/{source}-{rule}-{round(cut*100):02d}"
                    nodes = [n for n in merged if n["score"]>cut]
                    audit = [r for r in trace if scores[tuple(r[:2])]>cut]
                    require([n["id"] for n in nodes]==[r[-1] for r in audit if r[-2]=="kept"],
                            "non-prefix suppression")
                    conditions[key]["photos"][photo] = dict(nodes=nodes,trace=audit,
                        answers={p:answer(nodes,p,"ok") for p in t.PROFILES})
    require(len(conditions)==48 and all(len(c["photos"])==6 for c in conditions.values()),"pilot missing")
    return conditions,dict(stage)


def fingerprints(cases):
    return [dict(condition=tag,photo=fid,n=len(a["nodes"]),trace_count=len(a["trace"]),
                 nodes=digest(a["nodes"]),trace=digest(a["trace"]),queries=digest(a["answers"]))
            for tag,cfg in cases.items() for fid,a in cfg["photos"].items()]
