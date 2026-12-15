"""Use one complete DINO vocabulary entry instead of accepting only exact decoded labels.
Run after household_run. No new requests or answer-conditioned prompt selection.
"""
import argparse
import sys
from pathlib import Path
from unittest.mock import patch
import household_search as search
from household_search import HERE, PROMPTS, require, digest, read, sha, packed, preserve, plan, name
sys.path.insert(0,str(HERE/"render3d_eval"))
from reference import Archive, base, lines
import dino_stages as stages
sys.path.insert(0,str(HERE/"household_eval"))
import survey_reference as refs
import survey_score as score

STEM="household-search-phrase-v1"
DEST=HERE/".local"/STEM
METHODS=["box30-phrase25","box20-phrase25","box30-text35"]
SCRIPTS=[Path(__file__),HERE/"household_search.py",HERE/"household_run.py",
         HERE/"render3d_eval/dino_stages.py",HERE/"household_eval/survey_score.py",
         HERE/"household_eval/survey_reference.py",HERE/"local_compare/records.py",
         HERE.parent/"015/detector_extras.py"]
CONFIG=[c for c in stages.conditions() if c["name"] in [*stages.ANCHORS,*METHODS]]


def replay(group):
    inputs,cfg=plan(group)
    folder=HERE/"runs"/name(group)
    arc=Archive(folder)
    queries=cfg["queries"]
    require(read(folder/"sampling.json")==cfg and arc.cfg["queries"]==queries and
            arc.cfg["sources"]==inputs and arc.cfg["dataset"]=="ycb-video","changed selection")
    variants={c:[] for c in METHODS}
    records=[]
    for source in inputs:
        ident=source["id"]
        parent_ids=[f"D/{ident}/{i}" for i in range(len(queries))]
        raw_data=[]
        evidence=[]
        with patch.object(base,"VOCAB",queries):
            for i,tid in enumerate(parent_ids):
                req,out,ref,_=arc.evidence(tid)
                require(req["query"]==queries[i]==out["query"] and
                        req["image_sha256"]==source["sha256"]==out["image_sha256"],"wrong prompt or frame")
                raw_data.append(stages.read_group((folder/ref).parent/"raw.npz",out,i))
                evidence.append(dict(id=tid,ref=ref,raw=out["raw_sha256"]))
            for config in CONFIG:
                method=config["name"]
                trial=stages.post(raw_data,dict(config,groups=list(range(len(queries)))))
                nodes=trial["nodes"]
                if method in stages.ANCHORS:
                    dep=method+"/"+ident
                    row=arc.row(dep)
                    require(arc.tasks[dep]["parent_task_ids"]==parent_ids and row["outcome"]=="ok" and
                            [{k:n[k] for k in ("raw_index","bbox","score","label","id")} for n in row["nodes"]]
                             ==nodes,"failed baseline reproduction")
                else:
                    ref=f"derived/{group}/{method}/{ident}"
                    row=dict(source,condition=method,nodes=nodes,outcome="ok",source_ref=ref)
                    variants[method].append(row)
                    records.append(dict(group=group,row=row,parents=evidence,stats=trial["stats"]))
    arc.check_pin()
    return variants,records


def run(do_score):
    results,raw={},[]
    for g in PROMPTS:
        results[g],records=replay(g)
        raw.extend(records)
    require(len(raw)==len(METHODS)*len(PROMPTS)*24,"missing variants")
    blob=lines(raw)
    cfg=dict(derived=sha_bytes(blob),code={p.name:sha(p) for p in SCRIPTS},
             conditions=CONFIG,queries=PROMPTS,methods=METHODS)
    if do_score:
        require(read(DEST/"derived.json")==cfg and (DEST/"derived.jsonl").read_bytes()==blob,
                "changed derived predictions")
    else:
        preserve(DEST/"derived.jsonl",blob)
        preserve(DEST/"derived.json",packed(cfg)+b"\n")
    with patch.object(search,"read_frames",lambda group,condition:results[group][condition]):
        search.execute(STEM,list(PROMPTS),METHODS,do_score)
    if not do_score:
        return
    samples,stats=refs.load()
    detail=[]
    metrics={}
    for group in PROMPTS:
        for c in METHODS:
            rows=[]
            for s,row in zip(samples,results[group][c],strict=True):
                require(row["frame_id"]==s["frame_id"] and row["sha256"]==s["sha256"],"unaligned key")
                rows.extend(dict(group=group,**d) for d in score.score(s,row,PROMPTS[group]))
            m=score.summarize(rows)
            require(m["visible"]==m["eligible"]==120,"incomplete scoring")
            metrics[group+"/"+c]=m
            detail.extend(rows)
            print(group,c,*[m[k] for k in ("predictions","kind_hit","product_hit")])
    data=lines(detail)
    preserve(DEST/"matches.jsonl",data)
    report=dict(details=sha_bytes(data),seal=sha(DEST/"complete.json"),truth=sha(refs.TRUTH),settings=cfg,
                stats=stats,summary=metrics)
    preserve(HERE/"measurements"/(STEM+"-detections.json"),packed(report)+b"\n")


def sha_bytes(blob):
    import hashlib
    return hashlib.sha256(blob).hexdigest()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=["register","rank","score"])
    a=p.parse_args()
    b=packed(dict(variants=METHODS,configs=CONFIG,prompts=PROMPTS,
                  code={p.name:sha(p) for p in SCRIPTS}))+b"\n"
    key=HERE/"measurements/household-phrase-plan.json"
    if a.step=="register":
        preserve(key,b)
        print(METHODS,digest(b))
    else:
        require(key.read_bytes()==b,"protocol changed")
        run(a.step=="score")
