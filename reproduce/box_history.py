"""Separate the effect of retaining 1, 8 or 60 frames from re-running recognition on the same pixels."""
import argparse
from collections import Counter

import pilot_time as prior
import ego_lookup as ego
from still38 import read,rows,packed
from tum_lookup import check,unique,tsv,write_or_verify,read_rows

CLIP=prior.CLIP
SOURCE="box-k2-v1"
RUN="box-vlm-v1"
DEST=prior.DEST.parent/"box-history"
PRED="predictions.jsonl.gz"
LEX=prior.e.EX/"index_compare/reports/box-v1"
BASELINE=ego.RANK/"box-v1"
NOW=ego.RANK/RUN
ALL=prior.CASES
DINO=("R2-D","R2-geo")
SUBSETS=("pivot_earlier","pivot","eight_earlier","eight","last","all")
COMPARISONS=(("pivot_earlier","pivot"),("eight_earlier","eight"),
             ("pivot","all"),("last","all"),("eight","all"),("last","eight"))


def inputs():
    ref=prior.inputs()
    frames=[x for x in prior.bridge.segments("ego")[CLIP] if "K2" in x["selected"]]
    sources=[x for x in rows(ego.EX/"inputs/ego.jsonl") if x["clip_id"]==CLIP]
    c=read(BASELINE/"registry.json")["provenance"]
    registration=dict(dataset="ego",clip=CLIP,sampling="K2",count=60,start=0,end=prior.DUE,
                      code=prior.sha(ego.EX/"trajectory.py"),inputs=prior.digest(sources))
    check(c["source"]==SOURCE and c["expected"]=={CLIP:60} and len(frames)==len(sources)==60 and
          c["frames"]=={x["id"]:x for x in sources} and c["questions"]==sorted(ref["questions"],key=lambda x:x["query_id"]),
          "wrong query or frame selection")
    seq=[]
    for f,x in zip(frames,sources,strict=True):
        check(f["frame_id"]==x["frame_id"] and f["t_ms"]==x["t_ms"] and
              (not seq or seq[-1]<f["t_ms"]),"out of order observations")
        seq.append(f["t_ms"])
    check(seq[0]==0 and seq[-1]==prior.DUE and frames[-1]["frame_id"]==ref["anchor"][-1]["frame_id"],
          "different endpoint")
    return ref,frames,sources,registration


def export(folder):
    _,_,sources,settings=inputs()
    manifest=read(folder/"manifest.json")
    cfg=manifest["config"]
    summary=read(folder/"summary.json")
    check(read(folder/"trajectory.json")==settings and manifest["config_sha256"]==prior.digest(cfg)
          and cfg["selection"]=="K2-"+CLIP and cfg["sources"]==sources and manifest["run_id"]==folder.name
          and tuple(cfg["conditions"])==ALL and cfg["dataset"]=="ego","registration")
    check(summary["first_open"] is None and summary["logical_tasks"]==1260 and
          summary["attempts"]==summary["attempt_ends"],"unfinished box recognition")
    data=list(rows(folder/"predictions.jsonl"))
    check(len(data)==60*len(ALL) and all(x["run_id"]==folder.name for x in data),"output count")
    return b"".join(packed(r) for r in data)


def original_detectors():
    obs=read_rows(BASELINE,"observations")
    metadata=read(BASELINE/"registry.json")
    check(ego.fingerprint(obs)==metadata["evidence"],"changed earlier detector outputs")
    return unique(obs,"frame_id","condition")


def validate(outputs,sources,run,conditions):
    old=original_detectors()
    current=unique(outputs,"frame_id","condition")
    registered={x["frame_id"]:x for x in sources}
    check(set(current)=={(fid,c) for fid in registered for c in conditions},"missing frame result")
    for k,r in current.items():
        fid,c=k
        src=registered[fid]
        check(r["clip_id"]==CLIP and r["run_id"]==run and r["id"]==src["id"] and
              r["t_ms"]==src["t_ms"] and r["sha256"]==src["sha256"] and r["task_id"]==c+"/"+src["id"],
              "changed frame identity")
        check(r["outcome"]=="ok" or not (r["edges"] or r["nodes"]),"graph on failed record")
        if run==SOURCE and c in DINO:
            check(all(old[k][x]==r[x] for x in ("task_id","source_ref","nodes","edges","outcome")),
                  "prior DINO graph or source changed")
    return current


def detector_reference(sources):
    """Expose just the old DINO results for a pre-inference control."""
    ref={x["id"]:x for x in sources}
    return [dict(r,run_id=SOURCE,text="",t_ms=ref[r["id"]]["t_ms"],clip_id=CLIP,
                 sha256=ref[r["id"]]["sha256"])for r in original_detectors().values()]


def drift(earlier,current,conditions):
    for (fid,condition),old in sorted(earlier.items()):
        if condition not in conditions:
            continue
        new=current[fid,condition]
        check(old["sha256"]==new["sha256"] and old["t_ms"]==new["t_ms"] and
              old["id"]==new["id"] and old["run_id"]!=new["run_id"],"different image in repeat")
        def status(row):
            return [row["outcome"],row["nodes"],row["edges"],row["text"]]
        old_key,new_key=map(lambda x:ego.fingerprint(status(x)),(old,new))
        yield dict(frame=fid,condition=condition,sha256=old["sha256"],earlier=old["run_id"],current=new["run_id"],
                   seen_ms=new["t_ms"],before=old["outcome"],after=new["outcome"],
                   nodes_before=len(old["nodes"]),nodes_after=len(new["nodes"]),
                   same_nodes=int(old["nodes"]==new["nodes"]),same_edges=int(old["edges"]==new["edges"]),
                   same_text=int(old["text"]==new["text"]),same_output=int(old_key==new_key),
                   before_sha256=old_key,after_sha256=new_key)


def contrast(a,b):
    common=("condition","question","text","level","at_ms")
    check(all(a[k]==b[k]for k in common) and (a["selection"],b["selection"]) in COMPARISONS,"mismatched question")
    both=a["returned"] and b["returned"]
    return dict(condition=a["condition"],question=a["question"],text=a["text"],level=a["level"],
                first=a["selection"],second=b["selection"],state_a=a["state"],state_b=b["state"],
                returned_a=a["returned"],returned_b=b["returned"],
                response="both" if both else "gained" if b["returned"] else "lost" if a["returned"] else "neither",
                name_a=a["name"],name_b=b["name"],cites_a=a["cites"],cites_b=b["cites"],
                seen_a=a["seen_ms"],seen_b=b["seen_ms"],depth_a=a["depth"],depth_b=b["depth"],
                delta_ms=b["seen_ms"]-a["seen_ms"] if both else "-",
                changed_name=int(a["name"]!=b["name"]) if both else "-",
                changed_cites=int(a["cites"]!=b["cites"]) if both else "-")


def collect(data=None,run=SOURCE):
    ref,frames,sources,settings=inputs()
    conditions=DINO if data is None else ALL
    current=validate(detector_reference(sources) if data is None else data,sources,run,conditions)
    original=prior.validated(ref,read_rows(prior.DEST,"predictions"))
    anchors=[x for x in frames if x["frame_id"] in {v["frame_id"] for v in ref["anchor"]}]
    center=[x for x in frames if x["frame_id"]==ref["pivot"]["frame_id"]]
    check(len(center)==1 and len(anchors)==8 and anchors[-1]==frames[-1],"sampling")
    methods=[]
    questions=[]
    for name,selected,lookup,src in (
            ("pivot_earlier",center,original,ego.SOURCE),("pivot",center,current,run),
            ("eight_earlier",anchors,original,prior.RUN),("eight",anchors,current,run),
            ("last",frames[-1:],current,run),("all",frames,current,run)):
        for condition in conditions:
            rec,answers=prior.look(ref,lookup,name,selected,src,condition)
            check(rec["frames"]==sum(rec[k] for k in ("ok","upstream","invalid","truncated")),"unclassified results")
            methods.append(rec)
            questions.extend(answers)
    by_key=unique(questions,"condition","selection","question")
    items=[contrast(by_key[c,a,q["query_id"]],by_key[c,b,q["query_id"]]) for a,b in COMPARISONS
           for c in conditions for q in ref["questions"]]
    repeats=list(drift(original,current,conditions))
    check(len(methods)==6*len(conditions) and len(items)==len(questions)==60*len(conditions) and
          len(repeats)==9*len(conditions),"incomplete comparisons")
    return methods,questions,items,repeats


def summarize(items):
    for first,second in COMPARISONS:
        subset=[r for r in items if (r["first"],r["second"])==(first,second)]
        for condition in sorted({r["condition"] for r in subset}):
            cases=[r for r in subset if r["condition"]==condition]
            both=[r for r in cases if r["response"]=="both"]
            ct=Counter(r["response"] for r in cases)
            check(len(unique(cases,"question"))==10,"ten queries per condition")
            yield dict(condition=condition,first=first,second=second,before=ct["both"]+ct["lost"],
                       after=ct["both"]+ct["gained"],both=ct["both"],gained=ct["gained"],lost=ct["lost"],
                       neither=ct["neither"],newer=sum(r["delta_ms"]>0 for r in both),
                       older=sum(r["delta_ms"]<0 for r in both),different_name=sum(r["changed_name"] for r in both),
                       different_citations=sum(r["changed_cites"] for r in both))


def tables():
    methods,questions,items,repeats=collect(read_rows(DEST,"predictions"))
    return {"methods.tsv":tsv(methods),"answers.tsv.gz":tsv(questions),"changes.tsv.gz":tsv(items),
            "selection.tsv":tsv(list(summarize(items))),"overlap.tsv":tsv(repeats)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot",action="store_true",help="check all 960 records against the restored recognition journal")
    p.add_argument("--detector",action="store_true",help="only earlier detector evidence is required")
    p.add_argument("--save",action="store_true")
    o=p.parse_args()
    if o.detector:
        check(not o.save and not o.snapshot,"cannot publish preliminary controls")
        *_,items,repeats=collect()
        print(tsv(list(summarize(items))).decode())
        print("matching image outputs",sum(r["same_output"] for r in repeats),"/",len(repeats))
    else:
        if o.snapshot:
            write_or_verify(DEST,{PRED:export(prior.FROZEN/SOURCE)},o.save)
        write_or_verify(DEST,tables(),o.save)
