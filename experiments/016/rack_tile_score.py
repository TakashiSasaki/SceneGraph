"""Compare overlap handling for warehouse tiles. Reuse frozen LOCO scoring and hold out its truth until ranking."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import sys
import rack_tiles as tiles
from rack_tiles import HERE,sha,digest,read,packed,require,stored,rack
sys.path.insert(0,str(HERE/"rack_eval"))
from archive import Archive,selected,verify_detector,pin_settings
from match import PROFILES,answer,category,iou,valid
import evaluate as scorer

DEST=HERE/".local/rack-join-v1"
SOURCES={"full":[1],"two":[2],"four":[4],"both":[2,4],"full_two":[1,2],"full_four":[1,4],"all":[1,2,4]}
RULES=["name","alias","alias_inner"]


def restore(node,src):
    if "factor" not in src:
        return dict(node,record=src["id"],source_id=node["id"],internal_border=False)
    l,t,r,b=src["rect"]
    w,h=src["extent"]
    x,y,u,v=node["bbox"]
    # Ignore contact with the true image boundary. Mark cuts only on tile-internal edges.
    boundary=(l>0 and x*(r-l)<=2 or t>0 and y*(b-t)<=2 or r<w and (1-u)*(r-l)<=2 or b<h and (1-v)*(b-t)<=2)
    box=[(l+x*(r-l))/w,(t+y*(b-t))/h,(l+u*(r-l))/w,(t+v*(b-t))/h]
    return dict(node,bbox=box,record=src["id"],source_id=node["id"],internal_border=boundary)


def combine(inputs,rule):
    require(rule in RULES,"bad merge")
    kept=[]
    trace=[]
    def label(h):
        return (category(h,"expanded") if rule!="name" else None) or h["label"]
    for p in sorted(inputs,key=lambda h:(-h["score"],h["record"],h["source_id"])):
        src=[p["record"],p["source_id"]]
        if p["internal_border"] and rule=="alias_inner":
            trace.append([*src,"border",None])
            continue
        overlap,who=max(((iou(p["bbox"],k["bbox"]),k["id"]) for k in kept if label(k)==label(p)),
                        default=(0.,None))
        if overlap>=.5:
            trace.append([*src,"duplicate",who])
            continue
        key="n"+str(len(kept)+1)
        kept.append(dict(p,id=key))
        trace.append([*src,"kept",key])
    valid(kept)
    return kept,trace


def gather(group,settings):
    spec=settings["spec"]
    tileset=Archive(HERE/"runs"/settings["run"])
    require(tileset.cfg["sources"]==spec["ids"] and tileset.cfg["queries"]==spec["queries"]
            and tileset.cfg["selection"]==settings["selection"] and tileset.cfg["conditions"]==tiles.CONDITIONS,
            "different tile campaign")
    base,plan=pin_settings("gpu",group)
    require(base.cfg["queries"]==tileset.cfg["queries"],"mismatched baseline")
    predictions=defaultdict(list)
    proof={}
    states={}
    for arc,items in [(base,plan["photos"]),(tileset,spec["ids"])]:
        for src in items:
            fid=src["clip_id"]
            factor=src.get("factor",1)
            for c in tiles.CONDITIONS:
                out,parents=verify_detector(arc,src,c,spec["queries"],"gpu")
                for tid in parents+[out["task_id"]]:
                    proof[arc.name+"/"+tid]=selected(arc,tid)
                require(out["outcome"]=="ok","incomplete or failed input "+out["task_id"])
                states[src["id"]+"/"+c]=out["source_ref"]
                predictions[fid,factor,c].extend(restore(h,src) for h in out["nodes"])
        arc.check_pin()
    require(len(states)==252 and len(predictions)==36,"incomplete campaign")
    return predictions,dict(baseline=base.fp,tiles=tileset.fp,requests=proof,outputs=states)


def observations():
    plans=tiles.check_plan()
    proof={}
    rows=[]
    for group,settings in plans.items():
        inputs,proof[group]=gather(group,settings)
        for photo in rack.inputs():
            ident=photo["id"]
            for c in tiles.CONDITIONS:
                for source,factors in SOURCES.items():
                    candidates=[h for f in factors for h in inputs[ident,f,c]]
                    for rule in RULES:
                        merged,trace=combine(candidates,rule)
                        name="-".join([source,rule,c])
                        rows.append(dict(group=group,condition=name,id=ident,frame_id=photo["frame_id"],
                                         image_sha256=photo["sha256"],outcome="ok",nodes=merged,trace=trace,
                                         answers={p:answer(merged,p,"ok") for p in PROFILES}))
    require(len(rows)==len({(r["group"],r["condition"],r["id"]) for r in rows})==756,"unexpected trial count")
    return rows,proof


def ziprows(items):
    return gzip.compress(b"".join(packed(x)+b"\n" for x in items),mtime=0)


def execute(check):
    rows,proof=observations()
    blobs={"proposals.jsonl.gz":ziprows(rows),"provenance.json.gz":gzip.compress(packed(proof),mtime=0)}
    files=[Path(__file__),Path(tiles.__file__),Path(rack.__file__),
           *(HERE/"rack_eval"/k for k in ("match.py","archive.py","evaluate.py","reference.py"))]
    seal=dict(code={f.name:sha(f) for f in files},hashes={k:digest(v) for k,v in blobs.items()})
    blobs["lock.json"]=packed(seal)+b"\n"
    for file,data in blobs.items():
        if check:
            require((DEST/file).read_bytes()==data,"changed predictions "+file)
        else:
            stored(DEST/file,data)
    if not check:
        print(len(rows),"predictions frozen")
        return
    # Ground truth and questions enter only after every candidate list is fixed.
    gt,refs=scorer.load()
    scorer.check_outputs(rows,gt)
    by_condition=defaultdict(list)
    for r in rows:
        by_condition[r["group"]+"/"+r["condition"]].append(scorer.evaluate_frame(r,gt[r["id"]]))
    metrics={k:scorer.metrics(items,gt) for k,items in by_condition.items()}
    require(len(metrics)==126,"condition count")
    baseline=read(HERE/"rack_eval/reports/gpu/summary.json")
    for group in rack.GROUPS:
        for c in tiles.CONDITIONS:
            cur=metrics[group+"/full-name-"+c]
            ref=baseline["groups"][group+"/"+c]
            require(cur["candidates"]==ref["candidates"] and cur["questions"]==ref["questions"] and
                    all(cur["localization"][k]["matched"]==ref["localization"][k]["matched"]
                        for k in ("geometry","standard","expanded")),"baseline changed")
    detail=ziprows([r for items in by_condition.values() for r in items])
    stored(DEST/"scores.jsonl.gz",detail)
    report=dict(groups=metrics,seal=sha(DEST/"lock.json"),score_sha256=digest(detail),reference=refs,
                full_image_reference=sha(HERE/"rack_eval/reports/gpu/summary.json"))
    stored(HERE/"measurements/rack-windows-v1.json",packed(report)+b"\n")
    for key,v in metrics.items():
        if key.endswith("alias_inner-R2-low") or key.endswith("full-name-R2-low"):
            m=v["localization"]["expanded"]
            q=v["questions"]["expanded"]
            print(key,v["candidates"],m["matched"],m["size"]["short_lt32px"]["matched"],
                  q["count_exact"],q["count_and_all_boxes"],q["lowest_exact"],q["count_mae"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["merge","score"])
    execute(p.parse_args().stage=="score")
