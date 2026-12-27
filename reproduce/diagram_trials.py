"""Freeze only closed stages from the 288-frame synthetic run. The active journal is read-only."""
import argparse
from collections import Counter,defaultdict
from itertools import combinations
import gzip
import json
from pathlib import Path
import sys
from unittest.mock import patch

import graph_pairs as graphs
import reply_evidence as ev
import reply_time as time
import series_diagrams as base
from tum_lookup import check,read_rows,tsv,unique,write_or_verify,sha

DEST=base.DEST.parent/"diagram-trials"
SOURCE=base.EX/"runs"/base.RUN
FULL=base.ROOT/".local/recognition-016/runs"/base.RUN
PREVIOUS=base.ROOT/".local/recognition-016/runs/synthetic-pilot-v1"
ORDERS=("Q","G","verifyQ","verifyG")
METHODS={k:tuple(a+"-"+k[-1] for a in (("R0","R1")if len(k)==1 else ("R3","R4","R6-noD","R6-withD")))
         for k in ORDERS}


def complete(path):
    with path.open("rb")as f:
        for line in f:
            if not line.endswith(b"\n"):
                break
            yield json.loads(line)


def selected(phase):
    return [c for k in ORDERS[:ORDERS.index(phase)+1]for c in METHODS[k]]


def freeze(folder,phase):
    """Keep exactly the responses for the chosen phase. No outputs from the next one."""
    import replay_recognition as replay
    methods=METHODS[phase]
    path=folder/"manifest.json"
    key=sha(path.read_bytes())
    cfg=json.loads(path.read_bytes())
    pilot=folder.name=="synthetic-pilot-v1"
    count=8 if pilot else 288
    check(folder.resolve()==folder and (folder==PREVIOUS if pilot else folder in (SOURCE,FULL) and key==base.SHA_REG),
          "unrecognized source")
    args=cfg["config"]
    check(cfg["run_id"]==folder.name and args["dataset"]=="synthetic" and
          args["selection"]==("pilot"if pilot else "all")and len(args["sources"])==count,"registration")
    markers=[x for x in complete(folder/"checks.jsonl")if x["stage"]==phase]
    check([x["event"]for x in markers]==["start","end"] and markers[0]["utc"]<markers[1]["utc"] and
          all(x["run_id"]==folder.name for x in markers),"stage incomplete or restarted")
    ids={c+"/"+src["id"]for c in methods for src in args["sources"]}
    with patch.object(ev.audit,"rows",complete),patch.object(ev.audit,"run_path",lambda name:folder):
        tasks=[ev.normalize(t)for t in ev.audit.inspect(folder,"all")if t["condition"]in methods]
        check({r["task"]for r in tasks}==ids and len(tasks)==len(ids) and
              not any(t["state"]in ("planned","running")for t in tasks),"missing stage tasks")
        data=list(replay.collect(tasks))
    replay.validate(data,tasks)
    events=[x for x in complete(folder/"attempts.jsonl") if x["task_id"]in ids]
    chosen={t["attempt"]for t in tasks if t["attempt"]}
    check(len(events)==2*len(chosen) and all(x["run_id"]==folder.name and
          markers[0]["utc"]<=x["utc"]<=markers[1]["utc"]for x in events),"stage time or attempt changed")
    for kind in ("start","end"):
        check({x["attempt_id"]for x in events if x["event"]==kind}==chosen,"wrong attempt")
    predictions=[x for x in complete(folder/"predictions.jsonl")if x["condition"]in methods]
    check(len(predictions)==count*len(methods)==len(ids) and {x["task_id"]for x in predictions}==ids,
          "wait for the predictions export")
    files={"predictions.jsonl.gz":ev.pack(predictions),"tasks.tsv":ev.audit.tsv(tasks),
           "responses.jsonl.gz":ev.pack(data)}
    files["stage.json"]=ev.pack([dict(phase=phase,run=folder.name,images=count,manifest_sha256=key,
            start=markers[0]["utc"],end=markers[1]["utc"],records=len(tasks),calls=len(data),
            unpacked={name:sha(v)for name,v in files.items()})])
    return files


def check_inputs(root,phase,prior,sources,decode=True,pilot=False):
    from replay_recognition import r
    files=json.loads((root/"stage.json").read_bytes())
    n=8 if pilot else 288
    run="synthetic-pilot-v1"if pilot else base.RUN
    methods=METHODS[phase]
    check(files["run"]==run and files["images"]==n==len(sources) and files["phase"]==phase and
          files["start"]<files["end"] and (pilot or files["manifest_sha256"]==base.SHA_REG) and
          set(files["unpacked"])=={"predictions.jsonl.gz","tasks.tsv","responses.jsonl.gz"},"stage identity")
    for name,digest in files["unpacked"].items():
        b=(root/name).read_bytes()
        check(sha(gzip.decompress(b)if name.endswith(".gz")else b.replace(b"\r\n",b"\n"))==digest,
              "changed response evidence "+name)
    tasks,raw=ev.block(root,decode)
    replies=unique(raw,"run","task")
    tm=unique(tasks,"run","task")
    pm=unique(read_rows(root,"predictions"),"condition","frame_id")
    check(len(tm)==len(pm)==files["records"]==n*len(methods) and len(raw)==files["calls"] and
          len({a["attempt"]for a in raw})==len(raw),"coverage")
    by_condition=defaultdict(dict)
    for src in sources:
        image=src["frame_id"]
        for c in methods:
            uid=c+"/"+src["id"]
            t=tm[run,uid]
            pred=pm[c,image]
            check(t["condition"]==c and pred["task_id"]==uid and pred["run_id"]==run and
                  pred["outcome"]==(t["outcome"]or t["state"]) and
                  all(pred[k]==src[k]for k in ("id","frame_id","clip_id","t_ms","sha256","time_s")),
                  "mixed input or outcome")
            if c.startswith("R0-"):
                a=replies[run,uid]
                content=json.loads(a["raw"])["choices"][0]["message"]["content"]
                check(a["request"]["image_sha256"]==src["sha256"] and not pred["nodes"] and not pred["edges"]
                      and pred["source_ref"]=="raw/"+a["attempt"][:2]+"/"+a["attempt"]+"/output.json" and
                      pred["text"]==(content if pred["outcome"]=="ok"else ""),"caption changed")
            else:
                group={k:prior[k][image]for k in graphs.parents(c)}
                group[c]=pred
                graphs.verify_model(c,replies,t,r,src["sha256"],group,decode)
                check(not pred["text"],"text in graph")
                graphs.features(pred,t["kind"])
            by_condition[c][image]=pred
    return dict(by_condition),tasks,raw

def fixed_reference():
    """Recreate the reference and the four frozen detector outputs from checked-in files."""
    fs,sm,pm,gold,objects,mm=base.inputs()
    data=defaultdict(dict)
    for (c,fid),p in pm.items():
        data[c][fid]=p
    truth=defaultdict(dict)
    for (fid,ref),row in gold.items():
        if row["kind"]=="flash":
            row=dict(row,event_id=fid+".flash")
        truth[fid][ref]=row
    questions=base.lines(base.EX/"queries/synthetic.jsonl")
    answers={a["query_id"]:a for a in read_rows(base.DEST,"answers")}
    check(len(questions)==len(answers)==80 and all(q["at_ms"]==answers[q["query_id"]]["at_ms"] for q in questions),
          "unpaired questions")
    return fs,sm,objects,truth,questions,answers,dict(data)


def measure(fs,truth,questions,answers,data,*,trial=None):
    """Keep pending methods out of exported tables, even though the official scorer registers their names."""
    sys.path[:0]=[str(base.EX/"synthetic_eval"),str(base.EX)]
    import diagnose
    check(set(data)<=set(diagnose.CONDITIONS),"unknown method")
    all_frames={f["frame_id"]for f in fs}
    plan={c:data.get(c,{}) for c in diagnose.CONDITIONS}
    check(all(set(b)==all_frames for b in data.values()),"partial image selection")
    diag,results,matches=diagnose.analyze(fs,all_frames,plan,truth,questions,answers)
    check(all(x["condition"]in data for x in matches),"pending method in matches")
    # Every published detector entry must be identical when scoring the later VLM stages.
    expected=read_rows(base.DEST,"matches")
    if not trial:
        check([r for r in matches if r["condition"]in base.METHODS]==expected,"baseline matching changed")
    old=read_rows(base.DEST,"queries")
    queries=[dict(method=k,**q)for k,qs in sorted(results.items())for q in qs
             if k.split("/")[0]in (*data,"script")]
    if trial:
        check(trial.startswith("repeat-synthetic-")and all(v["run_id"]==trial for row in data.values()
              for v in row.values()),"invalid repeat name")
        return diag,queries,matches
    check([q for q in queries if q["method"].split("/")[0]in (*base.METHODS,"script")]==
          [q for q in old if q["method"].split("/")[0]in (*base.METHODS,"script")],"detector search changed")
    return diag,queries,matches


def interval_records(fs,objects,data,details):
    """All visible intervals stay in the denominator. Failed frames aren't assigned detector misses."""
    ix=unique(details,"condition","frame_id","reference")
    clocks={r["frame_id"]:r["t_ms"]for r in fs}
    usable={m:{k for k,p in group.items()if p["outcome"]in ("ok","empty","ok_empty")}for m,group in data.items()}
    for unit in objects:
        clip,token=unit["unit_id"].split(".")
        scene,period=clip.split("_")
        obj=scene+"."+token
        refs=sorted(unit["boxes"],key=clocks.__getitem__)
        kind="tag"if token=="flash"else "visible"if refs else "hidden"
        for method in data:
            if method.startswith("R0-"):
                continue
            available=[k for k in refs if k in usable[method]]
            check(all(((method,fid,obj)in ix)==(fid in usable[method])for fid in refs),"availability mismatch")
            matched=[ix[method,k,obj]for k in available if ix[method,k,obj]["event_id"]is not None]
            status="hidden"if not refs else "unavailable"if not available else "found"if matched else "miss"
            yield dict(condition=method,scene=scene,stage=period,unit=unit["unit_id"],object=obj,
                       name=unit["name"],group=kind,visible_frames=len(refs),usable_frames=len(available),
                       failed_frames=len(refs)-len(available),matched_frames=len(matched),status=status,
                       found=int(bool(matched))if refs else "-",named=int(any(v["named"]for v in matched))if refs else "-",
                       both=int(any(v.get("both")for v in matched))if kind=="visible"else "-",
                       edge=int(any(v.get("edge")for v in matched))if kind=="visible"else "-",
                       tracks=len({v["track"]for v in matched})if refs else "-",
                       frame_ids=" ".join(v["frame_id"] for v in matched)or "-")


def status_rows(data,tasks,raw):
    calls=unique(raw,"run","task")
    tm=unique(tasks,"run","task")
    for c,part in data.items():
        for fid,x in part.items():
            status=x["outcome"]
            key=x["run_id"],x["task_id"]
            task=tm.get(key)
            if c in base.METHODS:
                check(task is None,"DINO in VLM calls")
            else:
                check(task is not None and (key in calls)==(task["kind"]=="reply"),"missing VLM task")
            yield dict(condition=c,scene=fid.split("_",1)[0],frame=fid,ms=x["t_ms"],status=status,
                       kind=task["kind"]if task else "detector",valid=int(status in ("ok","empty","ok_empty")),
                       nodes=len(x["nodes"]),edges=len(x["edges"]),caption_chars=len(x["text"]),
                       seconds=float(task["seconds"])if key in calls else 0,attempt=calls[key]["attempt"]if key in calls else "-",
                       image=x["sha256"])


def summarize(data,units,frames):
    for method in data:
        for scene in ("all",*base.SCENES):
            rows=[r for r in frames if r["condition"]==method and scene in ("all",r["scene"])]
            check(len(rows)==(288 if scene=="all"else 36),"incorrect selection")
            good=sum(r["valid"]for r in rows)
            broken=Counter(r["status"] for r in rows if not r["valid"])
            check(set(broken)<={"truncated","invalid","upstream_failed"},"unexpected VLM failure")
            metrics=dict(condition=method,scene=scene,title=base.SCENES.get(scene,"全体"),frames=len(rows),
                         valid=good,truncated=broken["truncated"],invalid=broken["invalid"],
                         upstream=broken["upstream_failed"],replies=sum(r["kind"]=="reply"for r in rows),
                         seconds=round(sum(r["seconds"]for r in rows),3),
                         nonempty=sum(bool(r["nodes"] or r["caption_chars"])for r in rows),
                         with_edges=sum(bool(r["edges"])for r in rows),
                         nodes=sum(r["nodes"]for r in rows),edges=sum(r["edges"]for r in rows))
            if not method.startswith("R0-"):
                part=[r for r in units if r["condition"]==method and scene in ("all",r["scene"])]
                regular=[r for r in part if r["group"]=="visible"]
                met=base.sum_intervals(part)
                count=Counter(r["status"]for r in regular)
                check(sum(count.values())==met["visible"] and count["found"]==met["position"],"interval count")
                metrics.update(unavailable=count["unavailable"],miss=count["miss"],
                               applicable=sum(r["usable_frames"]for r in regular),**met)
            yield metrics


def search_rows(data,queries,questions):
    index=unique(questions,"query_id")
    wanted={c+("/caption"if c.startswith("R0-")else "/features") for c in data}
    wanted.update(("script/inventory","script/visible"))
    for q in queries:
        if q["method"]not in wanted:
            continue
        k=q["query_id"]
        query=index[k,]
        ok=q["gate"]=="ready"
        loc="top"in q
        cnt=q.get("list_type")
        yield dict(method=q["method"],query=k,scene=query["scene_id"],family=q["family"],ms=query["at_ms"],
                   text=query["text"],expected=q["expected"],gate=q["gate"],state=q.get("state")or "-",
                   strict=int(bool(q.get("ok"))) if ok else "-",diagnosis=q.get("diagnosis")or "-",
                   limitation=q.get("limitation")or "-",list_type=cnt or "-",
                   candidates=q["candidates"]if loc else "-",target=int(bool(q.get("target_matched")))if loc else "-",
                   top3=int(q["top3"])if loc else "-",tp=q.get("tp","-"),fp=q.get("fp","-"),fn=q.get("fn","-"))


def search_summary(rows,diag):
    by=defaultdict(list)
    for r in rows:
        by[r["method"]].append(r)
    for method,all_rows in sorted(by.items()):
        spec=diag["summary"][method]
        ready=[r for r in all_rows if r["gate"]=="ready"]
        loc=[r for r in ready if r["top3"]!="-"]
        check(len(unique(all_rows,"query"))==80 and len(ready)==spec["ready"] and
              sum(r["strict"]for r in ready)==spec["strict"]and len(loc)==spec["locations"]["n"] and
              sum(r["top3"]for r in loc)==spec["locations"]["top3"],"query count "+method)
        res=dict(method=method,questions=80,ready=len(ready),unavailable=80-len(ready),strict=spec["strict"],
                 unknown=sum(r["state"]=="unknown"for r in ready),locations=len(loc),
                 top1=spec["locations"]["top1"],top3=spec["locations"]["top3"])
        for kind in ("contents","recursive"):
            part=[r for r in ready if r["list_type"]==kind]
            res[kind+"_ready"]=len(part)
            res[kind+"_exact"]=sum(r["strict"]for r in part)
            for field in ("tp","fp","fn"):
                res[kind+"_"+field]=sum(r[field]for r in part)
        yield res

def search_pairs(rows):
    """Count changes separately for questions both graph methods could address."""
    # Descriptions have no boxes or provenance path. Script controls are never model outputs.
    methods=sorted({r["method"] for r in rows if r["method"].endswith("/features")})
    by=unique(rows,"method","query")
    qids=sorted({r["query"]for r in rows})
    check(len(qids)==80 and len(methods)>=4,"missing query universe")
    for left,right in combinations(methods,2):
        cases=Counter()
        for qid in qids:
            a,b=by[left,qid],by[right,qid]
            check(all(a[n]==b[n]for n in ("family","scene","ms","expected","text")),"query drift")
            key="neither"
            if a["gate"]!="ready"or b["gate"]!="ready":
                key="only_first_ready"if a["gate"]=="ready"else "only_second_ready"if b["gate"]=="ready"else "neither_ready"
            else:
                x,y=a["strict"],b["strict"]
                check(x in (0,1) and y in (0,1),"non-binary query score")
                key="both"if x and y else "first_only"if x else "second_only"if y else "neither"
            cases["all",key]+=1
            cases[a["family"],key]+=1
        for family in ("all",*sorted({r["family"]for r in rows})):
            keys=("both","first_only","second_only","neither","only_first_ready","only_second_ready","neither_ready")
            values={k:cases[family,k]for k in keys}
            n=sum(values.values())
            check(n==(80 if family=="all"else 8),"wrong question family")
            yield dict(first=left.split("/")[0],second=right.split("/")[0],family=family,questions=n,
                       joint=sum(values[k]for k in keys[:4]),**values)


def caption_mentions(data,truth,diag):
    """Literal occurrence of the fixture name, never a location, track or pointing score."""
    from history import norm
    for key in sorted(data):
        if not key.startswith("R0-"):
            continue
        count=Counter()
        for fid,result in sorted(data[key].items()):
            ready=result["outcome"]=="ok"
            check(ready or not result["text"],"failed caption used")
            words=norm(result["text"])
            for entity,row in sorted(truth[fid].items()):
                if row["kind"]!="item":
                    continue
                name=row["features"]["name"]
                hit=bool(ready and norm(name) in words)
                count["all"]+=1
                count["available"]+=ready
                count["found"]+=hit
                yield dict(condition=key,scene=fid.split("_")[0],frame=fid,object=entity,name=name,
                           status=result["outcome"],available=int(ready),mention=int(hit)if ready else "-")
        reference=diag["diagnostics"][key]["observation"]
        check(count["all"]==4656 and count["available"]==reference.get("items_visible_in_caption_frames",0)
              and count["found"]==reference.get("item_name_substring",0),"caption name count")


def caption_summary(rows):
    for k in sorted({r["condition"]for r in rows}):
        for scene,title in [("all","全体"),*base.SCENES.items()]:
            part=[r for r in rows if r["condition"]==k and scene in ("all",r["scene"])]
            spoken={r["frame"]for r in part if r["mention"]==1}
            have=[r for r in part if r["available"]]
            yield dict(condition=k,scene=scene,title=title,exposures=len(part),usable=len(have),
                       failed=len(part)-len(have),mentions=sum(r["mention"]for r in have),
                       frames_with_name=len(spoken),distinct_names=len({r["name"] for r in have if r["mention"]}))


def all_graph_pairs(data):
    methods=[k for k in data if not k.startswith("R0-")]
    return list(combinations(methods,2))


def overlap_pairs(methods,units,detail,objects,*,complete_grid=False):
    """Contrast all scheduled exposures with detections on jointly processed images."""
    common=unique(detail,"condition","frame_id","reference")
    by=unique(units,"condition","unit")
    pairs=all_graph_pairs(methods)if complete_grid else list(graphs.DUAL)+[(d,'R1-'+m)for m in 'QG'for d in ('R2-D','R2-low')]
    for left,right in pairs:
        if left not in methods or right not in methods:
            continue
        totals=Counter()
        for unit in objects:
            key=unit["unit_id"]
            pair=[by[m,key]for m in (left,right)]
            if pair[0]["group"]!="visible":
                continue
            target=pair[0]["object"]
            joint=[f for f in unit["boxes"]if all((m,f,target) in common for m in (left,right))]
            totals["all"]+=1
            totals["joint"]+=int(bool(joint))
            totals["frames"]+=len(joint)
            for choice,field in (("position","event_id"),("named","named"),("edge","edge")):
                for scope in ("all","joint"):
                    if scope=="joint"and not joint:
                        continue
                    flags=([x["found"if choice=="position"else choice]for x in pair]if scope=="all"else
                           [any(common[m,f,target].get(field)for f in joint)for m in (left,right)])
                    state="both"if all(flags)else "left"if flags[0]else "right"if flags[1]else "neither"
                    totals[scope,choice,state]+=1
        check(totals["all"]==388,"wrong interval cohort")
        for scope in ("all","joint"):
            for choice in ("position","named","edge"):
                vals={k:totals[scope,choice,k]for k in ("both","left","right","neither")}
                check(sum(vals.values())==totals[scope],"pair mismatch")
                yield dict(first=left,second=right,scope=scope,metric=choice,intervals=totals[scope],
                           exposures=4656 if scope=="all"else totals["frames"],**vals)


CONTEXT=8192  # vision.py checks the server's single-slot n_ctx before accepting a request.


def budgets(calls):
    """A long prompt may exhaust the context before the generation cap."""
    for r in calls:
        prompt=r["prompt_tokens"]
        n=r["tokens"]
        maximum=4096
        reason=time.finish_limit(r["finish"],r["outcome"],n,maximum,prompt,CONTEXT)
        yield dict(condition=r["condition"],task=r["task"],server=r["server"],attempt=r["attempt"],
                   prompt=prompt,generated=n,total=prompt+n,maximum=maximum,context=CONTEXT,
                   available=min(maximum,CONTEXT-prompt),finish=r["finish"],outcome=r["outcome"],
                   limit=reason,seconds=r["call_us"]/1e6)


def budget_totals(entries):
    for key in sorted({r["condition"]for r in entries}):
        group=[e for e in entries if e["condition"]==key]
        reasons=Counter(e["limit"]for e in group)
        cut=sum(e["outcome"]=="truncated"for e in group)
        check(cut==reasons["context"]+reasons["both"]+reasons["output"],"length partition")
        yield dict(condition=key,calls=len(group),max_prompt=max(x["prompt"]for x in group),
                   max_generation=max(x["generated"]for x in group),fit_below_max=sum(e["available"]<4096 for e in group),
                   truncated=cut,output=reasons["output"],context=reasons["context"],both=reasons["both"],
                   seconds=round(sum(e["seconds"]for e in group),6),
                   context_seconds=round(sum(e["seconds"]for e in group if e["limit"]in ("context","both")),6))


def results(phase,fixed,data,tasks,raw):
    fs,sm,objects,truth,qs,answers,control=fixed
    diag,queries,matches=measure(fs,truth,qs,answers,data)
    stages=set(METHODS[phase])
    keep={m for m in data if m not in control}
    check(keep==set(selected(phase)) and len(tasks)==288*len(keep),"wrong completed methods")
    units=list(interval_records(fs,objects,data,matches))
    frames=list(status_rows(data,tasks,raw))
    scores=list(summarize(data,units,frames))
    detail=list(search_rows(data,queries,qs))
    cmds=list(search_summary(detail,diag))
    lookup=unique(tasks,"run","task")
    raw_by=unique(raw,"run","task")
    check(len(unique(raw,"attempt"))==len(raw_by)==sum(t["kind"]=="reply"for t in tasks),"reused attempt")
    calls=[time.call(lookup[ev.pair(x)],x,phase,context=CONTEXT)for x in raw if x["task"].split("/")[0]in stages]
    by=unique(calls,"run","task")
    picked=[t for t in tasks if t["condition"]in stages]
    messages=[dict(condition=m,**time.summary([r for r in picked if r["condition"]==m],by))for m in METHODS[phase]]
    # Store only new source rows for each release, with a cumulative summary for comparisons.
    def new(xs):
        return [x for x in xs if x["condition"] in stages]
    summary=[x for x in scores if not x["condition"].startswith("R0-")]
    captions=[x for x in scores if x["condition"].startswith("R0-")]
    paired=list(overlap_pairs(data,units,matches,objects,complete_grid=True))
    mention=list(caption_mentions(data,truth,diag))
    q_pairs=list(search_pairs(detail))
    check(len(q_pairs)==11*len(all_graph_pairs(data)) and len(paired)==6*len(all_graph_pairs(data)),
          "incomplete set of method pairs")
    check(len(summary)==9*(len(data)-len(captions)//9) and len(detail)==80*(2+len(data)),"scope")
    output={"graphs.tsv":tsv(summary),"captions.tsv":tsv(captions),"search.tsv":tsv(cmds),"pairs.tsv":tsv(paired),
            "search-pairs.tsv":tsv(q_pairs),"caption-names.tsv":tsv(list(caption_summary(mention))),
            "messages.tsv":tsv(messages),"calls.tsv.gz":tsv(calls),"flags.tsv.gz":tsv(time.decisions(calls)),
            "questions.tsv":tsv([x for x in detail if x["method"].split("/")[0]in stages]),
            "windows.tsv.gz":tsv(new(units)),"frames.tsv.gz":tsv(new(frames)),
            "matches.jsonl.gz":ev.pack(new(matches)),
            "queries.jsonl.gz":ev.pack([x for x in queries if x["method"].split("/")[0]in stages]),
            "diagnosis.json.gz":ev.pack([dict(methods={k:diag["diagnostics"][k]for k in stages},
                 search={k:v for k,v in diag["summary"].items()if k.split("/")[0]in stages})])}
    if phase.startswith("verify"):
        records=list(budgets(calls))
        output.update({"budgets.tsv.gz":tsv(records),"limits.tsv":tsv(list(budget_totals(records)))})
    if any(m.startswith("R0-")for m in stages):
        output["mentions.tsv.gz"]=tsv(new(mention))
    return output


def combine(phase,root=DEST):
    fixed=fixed_reference()
    sources=[s for s in fixed[1].values()]
    data=dict(fixed[-1])
    tasks,raw=[],[]
    for k in ORDERS[:ORDERS.index(phase)+1]:
        extra,t,b=check_inputs(root/k,k,data,sources)
        data.update(extra)
        tasks.extend(t)
        raw.extend(b)
    return results(phase,fixed,data,tasks,raw)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=ORDERS)
    parser.add_argument("--original",action="store_true",help="also verify a sealed stage against the local journal")
    parser.add_argument("--save",action="store_true",help="write missing tables without replacing earlier releases")
    opts=parser.parse_args()
    folder=DEST/opts.stage
    if opts.original:
        write_or_verify(folder,freeze(SOURCE,opts.stage),opts.save)
    write_or_verify(folder,combine(opts.stage),opts.save)
