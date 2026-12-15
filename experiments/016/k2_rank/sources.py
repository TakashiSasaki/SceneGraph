"""Read selected development K2 outputs and their requests. Never instantiate a parent Journal."""
from pathlib import Path
import os
import sys
from collections import Counter,defaultdict

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
LOCAL=HERE/".local"
os.environ["CUDA_VISIBLE_DEVICES"]=""
os.environ["HF_HOME"]=str(LOCAL/"huggingface")
os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
sys.path.insert(0,str(EXP))
import rerank as enc
import history,bridge
from rerank import ROOT,read,packed,digest,stream_rows,np
sys.path.insert(0,str(EXP/"local_compare"))
import run as local_compare
from records import Source,Archive,require,sha,base,lines
from paired import indicators

D=("R2-D","R2-geo")
JUDGES=tuple(f"R6-{v}-{m}" for v in ("noD","withD") for m in "QG")
DEFAULT=("R1-Q","R1-G",*D,"R3-Q","R3-G","R4-Q","R4-G",*JUDGES)


def source_catalog(dataset):
    require(dataset in ("tum","ego"),"TUM and EgoViz development only")
    catalog={r["id"]:r for r in stream_rows(EXP/"inputs"/(dataset+".jsonl"))}
    meta={r["frame_id"]:r for group in bridge.segments(dataset).values() for r in group if "K2" in r["selected"]}
    require(len(meta)==len(catalog) and {v["frame_id"] for v in catalog.values()}==meta.keys(),"wrong K2 catalog")
    questions=list(stream_rows(EXP/"queries"/(dataset+".jsonl")))
    require(len(questions)==len({q["query_id"] for q in questions}),"repeated question")
    for q in questions:
        slot=history.parsed(q)
        require(set(q)=={"at_ms","query_id","segment","text"} and slot["mode"]=="last"
                and slot["target"] in bridge.LEXICON,"new query form requires explicit handling")
    return catalog,meta,questions


def compact(r,run,outcome=None,extra=None):
    status=outcome or r["outcome"]
    require(status=="ok" or (not r["nodes"] and not r["edges"]),"failed output contains a graph")
    return dict(id=r["id"],frame_id=r["frame_id"],condition=r["condition"],outcome=status,
                nodes=r["nodes"],edges=r["edges"],task_id=r["task_id"],source_ref=r.get("source_ref"),
                source_run=run,metadata=extra or {})


def combine(q,g,pool,policy):
    """Both readings survive lexical comparison. No replacement by a detector label on disagreement."""
    require(policy in ("both","union") and q["frame_id"]==g["frame_id"] and q["id"]==g["id"]
            and q["condition"].endswith("-Q") and g["condition"]==q["condition"][:-1]+"G","different views")
    c=q["condition"][:-1]+policy
    status="ok" if q["outcome"]==g["outcome"]=="ok" else "upstream_failed"
    details=dict(inputs=[r["task_id"] for r in (q,g)],input_status=[r["outcome"] for r in (q,g)],
                 pool=digest(pool),policy=policy)
    result=dict(id=q["id"],frame_id=q["frame_id"],condition=c,outcome=status,source_run=q["source_run"],
                task_id=c+"/"+q["id"],source_ref=None,nodes=[],edges=[],metadata=details)
    if status!="ok":
        return result
    graph=indicators(pool,q,g)["graphs"][policy]
    details["graph_sha256"]=digest(graph)
    details["conflicts"]=graph["conflicts"]
    result["edges"]=graph["edges"]
    for n in graph["nodes"]:
        readings=list(n["readings"].values())
        def unique(field):
            return sorted({v[field] for v in readings if v.get(field)})
        labels=unique("label")
        node=dict(id=n["id"],bbox=n["bbox"],label=labels[0],names=labels,readings=n["readings"])
        for key in ("kind","color","text"):
            fields=unique(key)
            if len(fields)==1:
                node[key]=fields[0]
            elif len(fields)>1 and key!="kind":
                node[key]=" / ".join(fields)
        result["nodes"].append(node)
    return result


def detector(src,ident,c):
    tid=c+"/"+ident
    r=src.row(tid)
    parents=[f"D/{ident}/{i}" for i in range(len(src.cfg["queries"]))]
    require(src.tasks[tid]["parent_task_ids"]==parents,"incorrect detector queries")
    outputs=[]
    for parent,query in zip(parents,src.cfg["queries"],strict=True):
        spec,out,_,_=src.evidence(parent)
        require(spec["query"]==query and spec["image_sha256"]==r["sha256"],"foreign detector input")
        if src.tasks[parent]["outcome"]=="ok":
            require(out["query"]==query and out["image_sha256"]==r["sha256"] and out["raw_sha256"],"wrong D response")
            outputs.append(out)
    require((len(outputs)!=len(parents))==(r["outcome"]=="upstream_failed"),"wrong detector failure")
    if r["outcome"]=="ok":
        req,out,_,_=src.evidence(tid)
        require(req==dict(condition=c,threshold=.30,cap=None,inputs=[src.tasks[p]["response_artifact_id"] for p in parents]),
                "different detector settings")
        nodes,trace=base.detector_nodes(outputs)
        require(nodes==r["nodes"] and trace==out["trace"] and
                r["edges"]==(base.geometry(nodes) if c=="R2-geo" else []),"different detector reduction")
    return compact(r,src.name)


def local_rows(src,child,ident,c,pool):
    for mode in local_compare.MODES:
        name=c+"-"+mode
        tid=name+"/"+ident
        raw=child.row(tid)
        r=child.evidence(tid)[1]
        if raw["outcome"]=="ok":
            require(not pool["missing"] and r.get("pool_sha256",pool["pool_sha256"])==pool["pool_sha256"],
                    "wrong local pool")
            lookup={n["id"]:n["bbox"] for n in pool["nodes"]}
            require(all(lookup[n["id"]]==n["bbox"] for n in raw["nodes"]),"wrong mapped box")
        for leaf in r.get("leaves",[]):
            call=child.evidence(leaf["tasks"][mode])[0]
            require(call["pool_sha256"]==pool["pool_sha256"] and
                    all(call[k]==leaf[k] for k in ("primary_ids","scope_ids")),"local leaf correspondence")
        yield compact(raw,child.name,extra=dict(pool=pool["pool_sha256"],parent=c+"/"+ident))


def read_run(name,conditions=DEFAULT,local=None,require_full=False):
    src=Source(name)
    requested=tuple(conditions)
    require(requested and len(set(requested))==len(requested) and set(requested)<=set(DEFAULT),"unknown condition")
    dataset=src.cfg["dataset"]
    catalog,meta,questions=source_catalog(dataset)
    require(src.sources.keys()<=catalog.keys() and (not require_full or src.sources.keys()==catalog.keys()),
            "not all K2 frames available")
    clip_ids={s["clip_id"] for s in src.sources.values()}
    questions=sorted((r for r in questions if r["segment"] in clip_ids),key=lambda r:r["query_id"])
    require({r["segment"] for r in questions}==clip_ids,"missing questions")
    pins={src.name:src.pin}
    if local:
        child=Archive(local_compare.staged.run_path(local))
        cfg=local_compare.config(child.folder)
        require(cfg["source_run"]==src.name and cfg["source_pin"]==src.pin and child.sources==src.sources
                and set(cfg["top"])<=set(requested),"local parent differs")
        pins[child.name]=child.pin
    evidence=[]
    for ident,s in sorted(src.sources.items()):
        require(catalog[ident]==s,"noncanonical source")
        f=meta[s["frame_id"]]
        require(f["clip_id"]==s["clip_id"] and f["t_ms"]==s["t_ms"] and f["split"]=="development","frame time")
        raw=src.raw(ident)
        pools={}
        current={}
        for condition in requested:
            tid=condition+"/"+ident
            if condition in D:
                row=detector(src,ident,condition)
            elif condition.startswith("R1-"):
                row=compact(src.verify_parent(tid,raw),src.name)
            else:
                pool=src.pool(condition,ident,raw)
                pools[condition]=pool
                row=compact(src.row(tid),src.name,extra=dict(parent=pool["parents"],refs=pool["source_refs"],
                            failures=pool["missing"],pool=pool["pool_sha256"]))
                if local and condition in cfg["top"]:
                    evidence.extend(local_rows(src,child,ident,condition,pool))
            current[condition]=row
            evidence.append(row)
        for variant in ("noD","withD"):
            q,g=(f"R6-{variant}-{m}" for m in "QG")
            if not {q,g}<=current.keys():
                continue
            require(all(pools[q][k]==pools[g][k] for k in ("nodes","trace","missing","parents")),"unequal R6 input")
            for mode in ("both","union"):
                evidence.append(combine(current[q],current[g],pools[q]["nodes"],mode))
    src.check_pin()
    if local:
        child.check_pin()
    names=sorted({r["condition"] for r in evidence})
    require(len(evidence)==len({(r["id"],r["condition"]) for r in evidence})==len(src.sources)*len(names),
            "partial coverage")
    if src.name=="tum-pilot-v1" and set(JUDGES)<=set(names):
        proof=EXP/"local_compare/reports/tum-r6-v1/graphs.jsonl"
        old={r["condition"]+"/"+r["id"]:digest(r["graph"]) if r["graph"] is not None else None
             for r in stream_rows(proof)}
        require({r["task_id"]:r["metadata"].get("graph_sha256") for r in evidence
                 if "policy" in r["metadata"]}==old,"paired graph mismatch")
        pins["prior_graphs"]=sha(proof)
    files=[EXP/(dataset+"_frames.jsonl"),EXP/(dataset+"_sources.json"),EXP/"inputs"/(dataset+".jsonl"),
           EXP/"queries"/(dataset+".jsonl")]
    return dict(dataset=dataset,source=name,local=local,conditions=names,
                complete_set=src.sources.keys()==catalog.keys(),catalog_count=len(catalog),
                expected=dict(Counter(s["clip_id"] for s in catalog.values() if s["clip_id"] in clip_ids)),
                source_pins=pins,catalog={p.relative_to(EXP).as_posix():sha(p) for p in files},
                frames=src.sources,metadata={s["frame_id"]:meta[s["frame_id"]] for s in src.sources.values()},
                questions=questions,observed=evidence)
