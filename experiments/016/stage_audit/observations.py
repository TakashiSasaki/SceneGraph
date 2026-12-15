"""Expose intermediate candidates without repairing incomplete chains or duplicating pooled counts."""
from collections import Counter,defaultdict
from replay import s,render,variants,Source,EXP,require,digest,lines,read,replay,open_staged,sha

BASELINE = ("R1-Q","R1-G","R2-D","R2-low")
SINGLE = "R2-single-fixed-low"


def base_cases(dataset):
    src = Source(dataset+"-pilot-v1")
    cfg = src.cfg
    if dataset=="tum":
        require(cfg["dataset"]=="tum" and cfg["selection"]=="pilot" and cfg["sources"]==s.base.sources("tum","pilot"),
                "TUM frames changed")
    else:
        require(dataset=="render" and cfg["dataset"]=="render3d" and
                list(src.sources)==[f"r22_{i:08d}" for i in range(6)],"wrong render pilot")
    require(len(src.sources)==6,"expected six pilot images")
    rows = []
    proof = {}
    for ident,source in src.sources.items():
        for c in BASELINE:
            row,fp = render.prediction(src,dict(meta=dict(id=ident),source=source),c)
            proof[row["task_id"]] = fp
            rows.append(dict(row,method="single_dino" if c.startswith("R2") else "single_vlm",level="baseline"))
    src.check_pin()
    if dataset=="render":
        _,extra = variants.bind("render-single-v1","extended",cfg)
        for ident in src.sources:
            raw = extra.raw(ident)
            row = extra.row(SINGLE+"/"+ident)
            variants.extended_output(extra,row,raw)
            token,_ = variants.lineage(extra,row["task_id"],raw,False)
            proof[row["task_id"]] = digest([row,token])
            rows.append(dict(row,method="single_dino",level="fixed_phrase"))
        extra.check_pin()
    return cfg,rows,proof


def phase(frame,arc,c,key,method,step,earlier=()):
    tid = key+"/"+frame["id"]
    _,out,ref,_ = arc.evidence(tid)
    missing = [x for x in (*earlier,out) for x in x.get("incomplete",[])]
    status = arc.tasks[tid]["outcome"]
    if missing and status=="ok":
        status = "incomplete"
    present = status=="ok"
    return dict(**{k:v for k,v in frame.items() if k!="path"},run_id=arc.name,task_id=tid,
                source_ref=ref,condition=c,method=method,level=step,outcome=status,text="",
                nodes=out.get("nodes",[]) if present else [],edges=out.get("edges",[]) if present else [],
                blocked_by=missing,partial_nodes=len(out.get("nodes",[])) if not present else 0)


def changes(old,new):
    before,after = ({n["id"]:n for n in x["nodes"]} for x in (old,new))
    common = sorted(before.keys()&after.keys())
    require(all(before[k]["bbox"]==after[k]["bbox"] for k in common),"renumbered candidate")
    return dict(common=len(common),removed=sorted(before.keys()-after.keys()),added=sorted(after.keys()-before.keys()),
                renamed=[k for k in common if before[k]["label"]!=after[k]["label"]])


def frame_cases(arc,frame):
    model,ident = arc.cfg["model"],frame["id"]
    def get(key):
        return arc.evidence(key+"/"+ident)[1]
    areas = get("areas")
    words = get("r5-words")
    info = dict(id=ident,frame_id=frame["frame_id"],run=arc.name,model=model,sha256=frame["sha256"],path=frame["path"],
                area_count=len(areas["nodes"]),regions=areas["rects"],names=words["names"],
                scheduled_queries=len(words["names"])*len(words["rects"]),name_failures=words["incomplete"],
                ocr_words=len(get("ocr-pool")["words"]),pools={},graphs={})
    rows = []
    for family,method,prefix in (("r1","single_vlm","R1-"+model+"-staged"),
                                 ("r5","vlm_dino","R5-"+model+"-D")):
        key = family+"-pool"
        pool = get(key)
        info["pools"][key] = {k:pool[k] for k in ("pre_merge","trace","incomplete","nodes")}
        rows.append(phase(frame,arc,prefix+"-pool",key,method,"before_check"))
        initial = s.choose_groups(pool["nodes"],arc.cfg["batch"])
        groups = [[n["id"] for n in g] for g in initial]
        initial_ids = {n["id"] for n in pool["nodes"]}
        for view in ("global","local"):
            mode = family+"-"+view
            c = s.condition(model,mode)
            first = mode+"/relationships-merged"
            judged = get(first)
            require(judged["group_ids"]==groups,"different global/local input membership")
            record = dict(groups=groups,accepted=changes(pool,judged),conflicts=judged["conflicts"],
                          rejected=judged["rejected_edges"],initial_failures=judged["incomplete"])
            last = judged
            if family=="r1":
                rows.append(phase(frame,arc,c+"-relations",first,method,"relations",[pool]))
                last = get(mode+"/review-merged")
                require(last["group_ids"]==groups,"review group changed")
                record.update(review=changes(judged,last),review_conflicts=last["conflicts"],
                              review_rejected=last["rejected_edges"],review_failures=last["incomplete"])
            final = arc.row(c+"/"+ident)
            require(not final["text"] and {n["id"] for n in last["nodes"]}<=initial_ids,"created new candidate")
            rows.append(dict(final,method=method,level="final",blocked_by=get(c).get("incomplete",[]),
                             partial_nodes=0 if final["outcome"]=="ok" else len(last["nodes"])))
            record.update(outcome=final["outcome"],excluded_partial=rows[-1]["partial_nodes"])
            info["graphs"][c] = record
    for mode in ("reading","ocr-reading"):
        c = s.condition(model,mode)
        final = arc.row(c+"/"+ident)
        rows.append(dict(final,method="vlm_ocr" if mode=="ocr-reading" else "single_vlm",
                         level="reading",blocked_by=get(c).get("incomplete",[]),
                         partial_nodes=0 if final["outcome"]=="ok" else len(get(c).get("nodes",[]))))
    return rows,info


def stage_counts(events):
    batches = defaultdict(list)
    for e in events:
        batches[e["stage"]].append(e)
    report = {}
    for key,group in batches.items():
        report[key] = dict(logical=len(group),used_cache=sum(e["state"]=="reused" for e in group),
                           outcomes=Counter(e["outcome"] for e in group),hit_limit=sum(e["hit_limit"] for e in group),
                           tokens=sum(e["tokens"] or 0 for e in group),selected_seconds=sum(e["seconds"] or 0 for e in group),
                           rows=sum(e["rows"] for e in group),items=sum(e["items"] for e in group))
        if key=="objects":
            valid = [e["legacy_check"] for e in group if e["legacy_check"]]
            rejected = [v for v in valid if v["would_reject_015"]]
            report[key]["legacy_diagnostic"] = dict(valid_v2=len(valid),would_reject_015=len(rejected),
                items=sum(v["items"] for v in rejected),reasons=Counter(v["reason"] for v in rejected))
    return report


def prepare(dataset):
    pilot,rows,proof = base_cases(dataset)
    events,details,runs = [],[],{}
    for model in "QG":
        arc = open_staged(dataset,model,pilot)
        timeline = replay(arc)
        events.extend(timeline)
        for frame in pilot["sources"]:
            batch,info = frame_cases(arc,frame)
            rows.extend(batch)
            info["execution"] = stage_counts([e for e in timeline if e["id"]==frame["id"]])
            details.append(info)
        attempts = list(arc.rows("attempts"))
        ends = [a for a in attempts if a["event"]=="end"]
        require(len({a["attempt_id"] for a in attempts})==len(ends)==len(attempts)/2,"unfinished attempt")
        runs[arc.name] = dict(config=arc.fp,pin=arc.pin,executed=stage_counts(timeline),attempts=len(ends),
            retries=sum(a["attempt_no"]>1 for a in ends),selected=Counter(e["outcome"] for e in timeline),
            additional={f:sha(arc.folder/f) for f in ("record_status.json","requests.jsonl","checks.jsonl")})
        arc.check_pin()
    require(len(rows)==len({(r["id"],r["condition"]) for r in rows})==(150 if dataset=="render" else 144),
            "cohort mismatch")
    require(all(not (r["nodes"] or r["edges"]) or r["outcome"]=="ok" for r in rows),"partial leakage")
    return rows,details,events,dict(baselines=proof,runs=runs)


def contrasts(dataset):
    for m in "QG":
        staged,hybrid = "R1-"+m+"-staged","R5-"+m+"-D"
        yield "R1-"+m,staged+"-pool"
        yield "R2-low",hybrid+"-pool"
        if dataset=="render":
            yield SINGLE,hybrid+"-pool"
        yield staged+"-pool",hybrid+"-pool"
        for view in ("global","local"):
            final = staged+"-"+view
            verified = hybrid+"-"+m+"-"+view
            yield staged+"-pool",final+"-relations"
            yield final+"-relations",final
            yield "R1-"+m,final
            yield hybrid+"-pool",verified
            yield "R2-low",verified
            yield final,verified
        yield staged+"-global",staged+"-local"
        yield hybrid+"-"+m+"-global",hybrid+"-"+m+"-local"
