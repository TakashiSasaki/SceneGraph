"""Pair lexical answers by the *same* clip, query time, ID and intent. No model, video or dependency."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path

from tum_lookup import check, unique, tsv, sha, write_or_verify

DEST=Path(__file__).resolve().parent/"inventory/k2-detection"
EX=DEST.parents[2]/"experiments/016"
METHODS=("R2-D","R2-geo","R2-low","R2-cap12")
SAMPLES=("K0","K1","K2","K4")
LEVELS=("I1","I2","I3","I4")
SETS={"tum":(6,1185),"ego":(8,915)}
AXES=("condition","sample","level","question")
FIELDS=("returned","candidates","query_ms","depth")
DASH="-"


def read(folder,name):
    op=gzip.open if name.endswith(".gz") else open
    with op(folder/name,"rt",encoding="utf8",newline="")as stream:
        return list(csv.DictReader(stream,delimiter="\t"))


def stream(path):
    op=gzip.open if path.name.endswith(".gz") else open
    with op(path,"rb")as f:
        for row in f:
            yield json.loads(row)


def sources(ds):
    clips,n=SETS[ds]
    questions=unique(stream(EX/"queries"/(ds+".jsonl")),"query_id")
    groups=defaultdict(list)
    for q in questions.values():
        groups[q["segment"]].append(q["text"])
    check(len(groups)==clips and len(set(map(tuple,groups.values())))==1 and
          all(len(set(t))==len(t)==10 for t in groups.values()),"ten registered questions per clip")
    frames=unique(stream(EX/"inputs"/(ds+".jsonl")),"frame_id")
    check(len(frames)==n and set(groups)=={v["clip_id"] for v in frames.values()},"wrong source frames")
    return questions,frames


def clean(a,q):
    check((a["text"],a["clip"],int(a["query_ms"]))==(q["text"],q["segment"],q["at_ms"]) and
          a["level"] in LEVELS and a["intent"]==("last" if a["level"]=="I4" else "find"),"different intents")
    for k in FIELDS:
        a[k]=int(a[k])
    check(a["state"] in ("confirmed","ambiguous","unknown") and a["candidates"]>=0 and
          a["returned"]==int(a["candidates"]>0),"status")
    path=json.loads(a["path"])
    check(isinstance(path,list) and a["depth"]==len(path),"bad parent names")
    if a["returned"]:
        a["seen_ms"],a["age_ms"]=int(a["seen_ms"]),int(a["age_ms"])
        check(a["age_ms"]==a["query_ms"]-a["seen_ms"]>=0 and a["seen_ms"]>=0 and
              a["event"].rsplit(".",1)[0]==a["frame"] and a["name"]!=DASH and
              len(a["cited"].split("|"))==len(path)+1 and a["event"]==a["cited"].split("|")[0],
              "wrong event")
    else:
        check(not path and a["state"]=="unknown" and a["box"]=="null" and
              all(a[k]==DASH for k in ("event","name","cited","frame","seen_ms","age_ms")),"empty hit")
    return a


def load(ds,*,include_pilot=False):
    folder=DEST/ds
    queries,frames=sources(ds)
    decisions=unique([clean(a,queries[a["question"],])for a in read(folder,"answers.tsv.gz")],*AXES)
    check(decisions.keys()=={(c,k,l,i) for c in METHODS for k in SAMPLES for l in LEVELS for i, in queries},
          "unbalanced grid")
    if include_pilot:
        single=unique([clean(a,queries[a["question"],])for a in read(folder,"pilot-answers.tsv.gz")],*AXES)
        check(single.keys()=={(c,"one",l,q)for c in METHODS[:2]for l in LEVELS for q, in queries},"pilot scope")
        groups=defaultdict(list)
        for f in frames.values():
            groups[f["clip_id"]].append(f["frame_id"])
        pivot={clip:fs[len(fs)//2]for clip,fs in groups.items()}
        check(all(not a["returned"]or a["frame"]==pivot[a["clip"]]for a in single.values()),"not a middle frame")
        decisions.update(single)
    events=defaultdict(set)
    for a in decisions.values():
        if a["returned"]:
            for e in a["cited"].split("|"):
                events[a["condition"]].add(e)
    proof={}
    count=0
    predictions=set()
    for p in stream(folder/"predictions.jsonl.gz"):
        f,c=p["frame_id"],p["condition"]
        src=frames[f,]
        check((f,c)not in predictions and c in METHODS and
              all(p[k]==src[k] for k in ("clip_id","t_ms","sha256","frame_id","id")) and p["outcome"]=="ok",
              "wrong prediction target")
        predictions.add((f,c))
        for n in p["nodes"]:
            event=f+"."+n["id"]
            if event in events[c]:
                check((c,event) not in proof,"duplicate event")
                proof[c,event]=dict(frame=f,label=n["label"],box=n["bbox"],score=n["score"],
                                    task=p["task_id"],source=p["source_ref"])
        count+=1
    check(count==len(frames)*len(METHODS) and len(proof)==sum(map(len,events.values())),"missing evidence")
    meta={t["frame_id"]:t["selected"]for t in stream(EX/(ds+"_frames.jsonl")) if "K2"in t["selected"]}
    for a in decisions.values():
        if not a["returned"]:
            continue
        links=[proof[a["condition"],e] for e in a["cited"].split("|")]
        check(links[0]["box"]==json.loads(a["box"]) and
              frames[a["frame"],]["t_ms"]==a["seen_ms"] and
              all(frames[x["frame"],]["clip_id"]==a["clip"] and frames[x["frame"],]["t_ms"]<=a["query_ms"]
                  and (a["sample"] in meta[x["frame"]] or
                       (include_pilot and a["sample"]=="one" and x["frame"]==pivot[a["clip"]]))for x in links),"unmatched evidence")
    return queries,frames,decisions,proof


def one_pair(a,b):
    check(all(a[k]==b[k]for k in ("clip","text","query_ms","question","level","intent")),"unpaired observations")
    both=bool(a["returned"] and b["returned"])
    role=("both" if both else "left_only" if a["returned"] else "right_only" if b["returned"] else "neither")
    diff=both and any(a[k]!=b[k] for k in ("event","box","frame","name"))
    delta=b["seen_ms"]-a["seen_ms"] if both else DASH
    return dict(outcome=role,changed_top=int(diff),delta_ms=delta,
                earlier=int(both and delta<0),later=int(both and delta>0),
                changed_path=int(both and a["path"]!=b["path"]),changed_status=int(a["state"]!=b["state"]),
                parent_evidence=int(both and a["cited"].split("|")[1:]!=b["cited"].split("|")[1:]))


def audit_pairs(ds,queries,decisions):
    headers=read(DEST/ds,"sampling-pairs.tsv")
    check(len(unique(headers,"left","left_sample","right","right_sample","level"))==96,"pairs")
    expected={("sampling" if s!="K4" else "tracking",c,s,c,"K2",l)
              for c in METHODS for s in ("K0","K1","K4")for l in LEVELS}
    expected.update((kind,"R2-D",s,c,s,l)for c,kind in zip(METHODS[1:],("geometry","threshold","limit"))
                    for s in SAMPLES for l in LEVELS)
    check({tuple(row[k] for k in ("factor","left","left_sample","right","right_sample","level"))
           for row in headers}==expected,"unexpected contrasts")
    for h in headers:
        count=Counter()
        desc={k:h[k]for k in ("factor","left","left_sample","right","right_sample","level")}
        for q, in sorted(queries):
            left=decisions[h["left"],h["left_sample"],h["level"],q]
            right=decisions[h["right"],h["right_sample"],h["level"],q]
            d=one_pair(left,right)
            count[d["outcome"]]+=1
            count["questions"]+=1
            count.update({k:v for k,v in d.items() if k not in ("delta_ms","outcome","parent_evidence")})
            yield dict(dataset=ds,**desc,clip=left["clip"],question=q,text=left["text"],query_ms=left["query_ms"],
                       **d,before=left["event"],after=right["event"],left_state=left["state"],right_state=right["state"],
                       left_path=left["path"],right_path=right["path"])
        check(all(int(v)==count[k] for k,v in h.items() if k not in desc),"inconsistent totals")


def tables(ds):
    queries,frames,answers,proof=load(ds)
    rows=list(audit_pairs(ds,queries,answers))
    counts=defaultdict(Counter)
    for row in rows:
        c=counts[tuple(row[k]for k in ("factor","left","left_sample","right","right_sample","level","clip"))]
        c[row["outcome"]]+=1
        c["questions"]+=1
        c.update({k:row[k]for k in ("changed_top","earlier","later","changed_status","changed_path","parent_evidence")})
    totals=[]
    for (kind,l,s,r,t,level,clip),c in sorted(counts.items()):
        check(c["questions"]==10,"clip not balanced")
        totals.append(dict(dataset=ds,clip=clip,factor=kind,left=l,left_sample=s,right=r,right_sample=t,
                           level=level,**{k:c[k]for k in ("questions","both","left_only","right_only","neither",
                           "changed_top","earlier","later","changed_status","changed_path","parent_evidence")}))
    return {"paired.tsv.gz":tsv(rows),"pairs-by-clip.tsv":tsv(totals)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("datasets",nargs="+",choices=tuple(SETS))
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    for ds in a.datasets:
        write_or_verify(DEST/ds,tables(ds),a.save)
