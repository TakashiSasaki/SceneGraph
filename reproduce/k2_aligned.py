"""Match earlier pilot and box runs to the same frames, and extend their observation histories."""
import argparse
from collections import Counter, defaultdict
import json

import k2_pairs as pairs
import k2_lookup as lookup
import k2_records as kd
from tum_lookup import unique,tsv,check,write_or_verify,grouped

RANK=kd.EX/"k2_rank/reports"
INDEX=kd.EX/"index_compare/reports"
ANCHORS=kd.DEST.parent/"box-anchors"
PREVIOUS={"tum":("tum-v1","tum-v1","tum-pilot-v1",6),
          "ego":("ego-v1","ego-d-v1","ego-pilot-v1",8),
          "box":("box-v1","box-d-v1","box-k2-v1",60)}
BOX="ego_7115c084e3af"


def earlier(group):
    if group=="anchors":
        items=[r for r in kd.rows(ANCHORS/"predictions.jsonl.gz")if r["condition"]in kd.STANDARD
               and r["run_id"]=="box-anchor-v1"]
        size=8
    else:
        rname,folder,run,size=PREVIOUS[group]
        items=[r for r in kd.rows(RANK/rname/"observations.jsonl.gz") if r["condition"] in kd.STANDARD]
        check({r["source_run"]for r in items}=={run},"unexpected previous run")
        root=RANK/rname
        receipt=kd.read(root/"receipt.json")
        for path in ("registry.json","observations.jsonl.gz"):
            check(kd.sha((root/path).read_bytes())==receipt["files"][path],"changed archive "+path)
        registry=kd.read(root/"registry.json")["provenance"]["frames"]
        for v in items:
            src=registry[v["id"]]
            check(v["frame_id"]==src["frame_id"]and src["id"]==v["id"],"unregistered frame")
            v.update(sha256=src["sha256"],t_ms=src["t_ms"])
    by=unique(items,"frame_id","condition")
    ids={f for f,c in by}
    check(len(ids)==size and set(by)=={(f,c)for f in ids for c in kd.STANDARD},"incomplete old grid")
    return by


def compare_input(group,by,items):
    for (f,c),old in sorted(by.items()):
        new=items[f,c]
        check(old["task_id"]==new["task_id"] and old["outcome"]==new["outcome"]=="ok" and old["id"]==new["id"]
              and old["source_ref"]!=new["source_ref"] and old["sha256"]==new["sha256"] and old["t_ms"]==new["t_ms"],"not repeated")
        yield dict(prior=group,run=old.get("source_run",old.get("run_id")),repeat=new["run_id"],
                   frame=f,condition=c,time_ms=new["t_ms"],frame_sha256=new["sha256"],boxes=len(old["nodes"]),
                   repeat_boxes=len(new["nodes"]),nodes_equal=int(old["nodes"]==new["nodes"]),
                   edges_equal=int(old["edges"]==new["edges"]),before=old["source_ref"],after=new["source_ref"])


def smaller(group,by,latest,frames,questions):
    # Rebuild earlier one- and eight-frame inputs using the newer predictions, keeping the final query time.
    history={}
    for (f,c) in by:
        item=latest[f,c]
        history.setdefault(item["clip_id"],{}).setdefault(f,{})[c]=item
    out=[]
    for clip,observed in sorted(history.items()):
        all_frames=[f for f in frames if f["clip_id"]==clip and "K2"in f["selected"]]
        taken=[v for v in all_frames if v["frame_id"]in observed]
        check(len(observed)==len(taken),"frame selection outside K2")
        if group in ("tum","ego"):
            check(taken==[all_frames[len(all_frames)//2]],"different pilot frame")
        if group=="anchors":
            check(len(taken)==8 and clip==BOX,"anchor scope")
        qs=[q for q in questions.values()if q["segment"]==clip]
        for c in kd.STANDARD:
            part=lookup.compare.partition(clip,taken,observed,c,"K2")
            times={f["frame_id"]:f["t_ms"]for f in taken}
            out.extend(lookup.record(x,times) for x in lookup.compare.results(part,qs)
                       if group!="anchors" or x["level"]==4)
    return unique(out,"condition","sample","level","question")


def check_prior(group,answers,by,full):
    if group=="anchors":
        earlier_rows=[t for t in pairs.read(ANCHORS,"by-question.tsv.gz")if t["condition"]in kd.STANDARD
                      and t["selection"]=="first8"]
        check(len(unique(earlier_rows,"condition","question"))==len(answers)==20,"anchor question scope")
        for r in earlier_rows:
            x=answers[r["condition"],"K2","I4",r["question"]]
            check(all(r[k]==str(x[k])for k in ("text","state","returned","candidates","name","seen_ms","age_ms","depth"))
                  and r["at_ms"]==str(x["query_ms"]) and json.loads(r["path"])==json.loads(x["path"]) and
                  r["cites"]==x["cited"],"changed anchor response")
        return
    rows=kd.rows(INDEX/PREVIOUS[group][1]/"questions.jsonl.gz")
    times={f:v["t_ms"]for (f,c),v in full.items()if (f,c)in by}
    levels=[lookup.record(a,times) for a in rows if a["condition"]in kd.STANDARD]
    old=unique(levels,"condition","sample","level","question")
    if group=="box":
        check(len(old)==320,"old box scope")
        for k,v in old.items():
            check(all(str(z)==str(answers[k][f])for f,z in v.items()),"box history did not reproduce")
    else:
        check(answers==old,"pilot with repeated observations did not reproduce")


def comparisons(group,prior,recent,by,frames):
    fids=defaultdict(set)
    for f,c in by:
        fids[frames[f,]["clip_id"]].add(f)
    clips=Counter(r["clip_id"]for r in frames.values())
    for k,old in sorted(prior.items()):
        new=recent[k]
        if k[1]!="K2":
            continue
        result=pairs.one_pair(old,new)
        yield dict(prior=group,condition=old["condition"],level=old["level"],clip=old["clip"],
                   old_frames=len(fids[old["clip"]]),all_frames=clips[old["clip"]],question=old["question"],
                   text=old["text"],at=old["query_ms"],before=old["event"],after=new["event"],**result,
                   from_new_frame=int(new["returned"] and new["frame"] not in fids[old["clip"]]),
                   old_state=old["state"],new_state=new["state"])


def summary(pairings):
    for (k,c,l),rows in sorted(grouped(pairings,["prior","condition","level"]).items()):
        count=Counter(t["outcome"]for t in rows)
        yield dict(prior=k,condition=c,level=l,questions=len(rows),before=count["left_only"]+count["both"],
            after=count["right_only"]+count["both"],both=count["both"],before_only=count["left_only"],
            after_only=count["right_only"],neither=count["neither"],
            **{n:sum(v[n]for v in rows)for n in ("changed_top","earlier","later","changed_status","from_new_frame")})


def tables(ds):
    qs,frames,current,_=pairs.load(ds)
    items=kd.check_items(ds,list(kd.rows(kd.DEST/ds/"predictions.jsonl.gz")))
    full=list(kd.rows(kd.EX/(ds+"_frames.jsonl")))
    pairings=[]
    repeated=[]
    samples=[]
    stats=[]
    for group in (["ego","box","anchors"]if ds=="ego"else [ds]):
        by=earlier(group)
        records=list(compare_input(group,by,items))
        check(all(v["nodes_equal"]and v["edges_equal"]for v in records),"changed repeat graph")
        repeated+=records
        before=current if group=="box" else smaller(group,by,items,full,qs)
        check_prior(group,before,by,items)
        if group==ds:
            samples.extend(dict(row,sample="one") for row in before.values())
            for f,c in sorted(by):
                r=items[f,c]
                stats.append(dict(clip=r["clip_id"],condition=c,sample="one",frames=1,boxes=len(r["nodes"]),
                    accepted=0,tracks=len(r["nodes"]),edge_count=len(r["edges"]),last_ms=r["t_ms"],frame=f))
        if group!="box":
            pairings.extend(comparisons(group,before,current,by,frames))
    check(len(repeated)==(152 if ds=="ego"else 12) and len(pairings)==(660 if ds=="ego"else 480),"scope")
    check(len(samples)==len(qs)*8 and len(stats)==len(qs)//5,"not one frame per clip")
    return {"pilot-answers.tsv.gz":tsv(samples),"pilot-history.tsv":tsv(stats),"repeated.tsv":tsv(repeated),"history-change.tsv.gz":tsv(pairings),
            "history-summary.tsv":tsv(list(summary(pairings)))}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("datasets",nargs="+",choices=tuple(pairs.SETS))
    p.add_argument("--save",action="store_true")
    opts=p.parse_args()
    for ds in opts.datasets:
        write_or_verify(kd.DEST/ds,tables(ds),opts.save)
