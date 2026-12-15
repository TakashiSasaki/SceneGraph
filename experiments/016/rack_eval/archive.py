"""Verify the selected 016 request -> output -> exported row chain without inference or writable journals."""
import os
import re
import sys
from pathlib import Path

os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
MEDIA = EXP/"rack_media"
_previous_path = sys.path[:]
try:
    sys.path.insert(0,str(EXP))
    import rack_run as rack
    from local_compare.records import Archive, digest, packed, read, sha, require
finally:
    sys.path[:] = _previous_path
from match import PROFILES, answer, valid


def tasks(graphs, group, r1=False):
    cond = list(rack.D)
    if group=="common" and (graphs or r1):
        cond += ["R1-Q","R1-G"]
        if graphs:
            cond += list(rack.r.REFINE)
    return cond


def pin_settings(device,group):
    settings = rack.sampling(group)
    plan = EXP/"measurements"/("rack-plan-"+group+".json")
    require(read(plan)==settings,"unscheduled photos or prompts")
    require(device=="gpu" or re.fullmatch(r"cpu[0-9]*",device),"backend")
    run = ("" if device=="gpu" else device+"-")+rack.run_id(group)
    folder = EXP/"runs"/run
    if not (folder/"predictions.jsonl").is_file() or not (folder/"predictions.jsonl").stat().st_size:
        raise ValueError(f"{run} has no completed prediction export")
    archive = Archive(folder)
    cfg=archive.cfg
    require(read(folder/"manifest.json")["split"]=="development" and cfg["dataset"]=="racks","source type")
    require(cfg["selection"]=="fixed_"+digest(settings)[:20] and cfg["sources"]==settings["photos"]
            and cfg["queries"]==settings["queries"],"source or query mismatch")
    require(cfg["conditions"]==(settings["conditions"] if device=="gpu" else list(rack.D)),
            "wrong condition scope")
    require((cfg.get("device")=="cpu")==device.startswith("cpu"),"device mismatch")
    return archive,settings


def selected(arc,tid):
    t=arc.tasks[tid]
    return {k:t.get(k) for k in ("selected_attempt_id","response_artifact_id","outcome",
                                  "state","parent_task_ids","request_sha256","reused_from")}


def verify_detector(arc,source,condition,queries,device):
    ident=source["id"]
    tid=f"{condition}/{ident}"
    row=arc.row(tid)
    parents=[f"D/{ident}/{i}" for i in range(len(queries))]
    require(arc.tasks[tid]["parent_task_ids"]==parents and row["t_ms"]==0,"different detector parents")
    payloads=[]
    ok=True
    for parent,query in zip(parents,queries,strict=True):
        req,out,_,_=arc.evidence(parent)
        require(arc.tasks[parent]["parent_task_ids"]==[] and req["image_sha256"]==source["sha256"]
                and req["query"]==query and req["model"]=="Grounding DINO Tiny","foreign detector input")
        require((req.get("device")=="cpu")==device.startswith("cpu"),"device field mismatch")
        if device.startswith("cpu"):
            require(req["weights_manifest_sha256"]==arc.cfg["assets"],"different weights")
        if arc.tasks[parent]["outcome"]!="ok":
            ok=False
        else:
            require(out["query"]==query and out["image_sha256"]==source["sha256"] and out["raw_sha256"],
                    "detector response mismatch")
            payloads.append(out)
    require((row["outcome"]=="upstream_failed")== (not ok),"wrong D upstream state")
    if ok:
        req,out,_,_=arc.evidence(tid)
        kwargs=dict(threshold=.20 if condition=="R2-low" else .30,cap=12 if condition=="R2-cap12" else None)
        goal=dict(condition=condition,**kwargs,inputs=[arc.tasks[t]["response_artifact_id"] for t in parents])
        require(req==goal,"wrong detector reduction")
        if row["outcome"]=="ok":
            nodes,trace=rack.r.detector_nodes(payloads,**kwargs)
            edges=rack.r.geometry(nodes) if condition=="R2-geo" else []
            require(nodes==row["nodes"] and trace==out["trace"] and edges==row["edges"], "D export changed")
    return row,parents


def verify_graph(arc,source,condition,raw,previous):
    ident=source["id"]
    tid=f"{condition}/{ident}"
    row=arc.row(tid)
    names=[] if condition.startswith("R1-") else rack.r.upstream(condition)
    parents=[f"{name}/{ident}" for name in names]
    require(arc.tasks[tid]["parent_task_ids"]==parents and row["t_ms"]==0,"different graph parents")
    upstream=any(previous[n]["outcome"]!="ok" for n in names)
    require((row["outcome"]=="upstream_failed")==upstream,"inconsistent upstream outcome")
    if not upstream:
        req,out,_,_=arc.evidence(tid)
        model=condition[-1]
        if names:
            pool,trace=rack.r.merge([(n,previous[n]["nodes"]) for n in names])
            goal=(dict(rack.r.graph_request(model,raw,pool),source_scope=names,trace=trace) if pool
                  else dict(no_candidates=True,parents=parents))
        else:
            pool=None
            goal=rack.r.graph_request(model,raw)
        require(req==goal,"different graph or refinement prompt")
        if row["outcome"]=="ok":
            if pool==[]:
                require(not row["nodes"] and not row["edges"] and out["trace"]==trace,"nonempty skipped graph")
            else:
                decoded=rack.r.decode(model,out["data"],pool)
                require(out["response_sha256"] and all(out[k]==decoded[k] for k in decoded),"graph parse changed")
    return row,parents


def group_rows(device,group,graphs,r1):
    arc,settings=pin_settings(device,group)
    conditions=tasks(graphs,group,r1)
    expected={f"{c}/{s['id']}" for c in conditions for s in settings["photos"]}
    missing=sorted(expected-arc.pred.keys())
    require(not missing,f"{arc.name} not fully exported, missing {len(missing)} tasks: {missing[:3]}")
    observed=[]
    proof={}
    for s in settings["photos"]:
        raw=arc.raw(s["id"])
        previous={}
        for c in conditions:
            if c in rack.D:
                row,parents=verify_detector(arc,s,c,settings["queries"],device)
            else:
                row,parents=verify_graph(arc,s,c,raw,previous)
            valid(row["nodes"])
            previous[c]=row
            for tid in [*parents,row["task_id"]]:
                proof[tid]=selected(arc,tid)
            observed.append(dict(group=group,condition=c,id=s["id"],frame_id=s["frame_id"],
                                 image_sha256=s["sha256"],run=arc.name,task_id=row["task_id"],
                                 source_ref=row["source_ref"],outcome=row["outcome"],nodes=row["nodes"],
                                 answers={m:answer(row["nodes"],m,row["outcome"]) for m in PROFILES}))
        if previous["R2-D"]["outcome"]==previous["R2-geo"]["outcome"]=="ok":
            require(previous["R2-D"]["nodes"]==previous["R2-geo"]["nodes"],"geometry changed nodes")
    arc.check_pin()
    return observed,dict(run=arc.name,config=arc.fp,settings=digest(settings),tasks=proof,
                         manifest=sha(arc.folder/"manifest.json"))


def blind_outputs(device,groups,graphs,r1):
    all_rows,proof=[],{}
    require(device=="gpu" or not (graphs or r1),"graph trials only available on GPU records")
    for group in groups:
        observed,cert=group_rows(device,group,graphs,r1)
        all_rows+=observed
        proof[group]=cert
    keys={(r["group"],r["condition"],r["id"]) for r in all_rows}
    require(len(keys)==len(all_rows)==6*sum(len(tasks(graphs,g,r1)) for g in groups),"coverage mismatch")
    return all_rows,proof
