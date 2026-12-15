"""Verify the fixed retrieval answers first, then score and prepare a local evidence index."""
import argparse
from collections import Counter, defaultdict
import csv
import io
import json
from pathlib import Path
import sys
import replay as r
from replay import HERE,EXP,NAME,FILTER,MEASURE,RANK,read,require,digest,sha

sys.path.insert(0,str(EXP/"household_eval"))
import survey_reference as reference


def iou(a,b):
    if b is None:
        return None
    area=lambda box:(box[2]-box[0])*(box[3]-box[1])
    inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter/(area(a)+area(b)-inter)


def targets():
    samples,stats=reference.load()
    require(stats["objects"]==stats["visible"]==120,"reference size")
    frames={}
    for s in samples:
        fid=s["frame_id"]
        labels={o["obj_id"]:o["bbox"] for o in s["objects"] if o["pixels"]}
        require(len(labels)==len(s["objects"]) and fid==s["id"].replace("_",":")
                and all(1<=q<=21 for q in labels),"wrong reference")
        frames[fid]=dict(clip=s["clip_id"],time=s["t_ms"],boxes=labels,sha256=s["sha256"])
    clips=sorted({f["clip"] for f in frames.values()})
    scope={}
    for clip in clips:
        order=sorted((fid for fid,f in frames.items() if f["clip"]==clip),key=lambda fid:frames[fid]["time"])
        require(len(order)==8 and all(frames[a]["time"]<frames[b]["time"] for a,b in zip(order,order[1:])),"clock")
        for q in range(1,22):
            scope[clip,q]={fid:frames[fid]["boxes"][q] for fid in order if q in frames[fid]["boxes"]}
    require(len({k[1] for k,t in scope.items() if t})==10 and sum(bool(t) for t in scope.values())==15,
            "changed annotation scope")
    return frames,scope


def assess(ids,regs,truth):
    overlap=[iou(regs[i]["bbox"],truth.get(regs[i]["fid"])) for i in ids]
    if not truth:
        return dict(unknown=1,unknown_offers=int(bool(ids))),overlap
    last=next(reversed(truth))
    right=[k for k,x in enumerate(overlap) if x is not None and x>=.5]
    latest=[k for k in right if regs[ids[k]]["fid"]==last]
    return dict(annotated=1,held=int(not ids),top1=int(0 in right),top3=int(bool(right)),
                mismatch=int(bool(ids) and 0 not in right),latest=int(0 in latest),latest3=int(bool(latest))),overlap


def row_id(k):
    c,method,gate,mode,clip,q=k
    return "/".join((c,"I2",method,"0",gate,mode))


def tsv(data):
    out=io.StringIO(newline="")
    writer=csv.DictWriter(out,fieldnames=list(data[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return out.getvalue().encode("utf-8-sig")


def checked_reports(receipt):
    path=reference.TRUTH
    base,filters=[read(MEASURE/(NAME+n+".json")) for n in ("","-filters")]
    require(base["seal"]==receipt["parent"] and filters["seal"]==receipt and
            filters["truth"]==base["truth"]==sha(path) and base["program"]==sha(EXP/"household_rank_score.py")
            and filters["details"]==sha(FILTER/"adjudication.jsonl.gz")
            and base["details"]==sha(RANK/"assessments.jsonl.gz"), "different score evidence")
    raw={}
    for d in r.rows(RANK/"assessments.jsonl.gz"):
        if d["level"]=="I2" and not d["alternate"] and d["method"] in r.METHODS:
            k=d["condition"],d["method"],"any","score",d["clip"],d["q"]
            require(k not in raw,"ambiguous baseline")
            raw[k]=d
    return raw,filters


def build():
    regs,sources,questions,answers,winners,receipt=r.replay()
    frozen=digest([[k,v] for k,v in sorted(answers.items())])
    frames,scope=targets()
    baseline,report=checked_reports(receipt)
    tally=defaultdict(Counter)
    labels=defaultdict(Counter)
    conflicts=[]
    traces=[]
    checked=set()
    cases={}
    used=set()
    for d in r.rows(FILTER/"adjudication.jsonl.gz"):
        if not r.relevant(d):
            continue
        k=r.key(d)
        c,method,gate,mode,clip,q=k
        require(k not in checked and answers[k]==dict(offered=d["offered"],top=d["top"]),"unverified top")
        checked.add(k)
        truth=scope[clip,q]
        last=next(reversed(truth),None)
        ids=d["top"]
        result,overlap=assess(ids,regs,truth)
        require(result==d["results"],"result mismatch")
        row=row_id(k)
        tally[row].update(result)
        first=regs[ids[0]] if ids else {}
        if gate=="any" and mode=="score":
            old=baseline.pop(k)
            require(old["first"]==(ids[0] if ids else None) and old["returned"]==d["offered"] and
                    old["latest_frame"]==last and old["first_time"]==first.get("t") and
                    all(bool(result.get(metric))==((old[pos] or 99)<=limit) for metric,pos,limit in
                        (("top1","position",1),("top3","position",3),("latest","latest_position",1),
                         ("latest3","latest_position",3))),"baseline")
        product=r.h.PRODUCTS[q-1]
        if result.get("top1"):
            labels[row]["same_exact_label"]+=int(first["name"]==product)
            labels[row]["other_label"]+=int(first["name"]!=product)
        if ids and truth and result.get("mismatch"):
            conflicts.append((row,clip,q))
        cases["|".join(map(str,k))]=[d["offered"],ids]
        used.update(ids)
        traces.append(dict(condition=row,clip=clip,query=q,annotated=int(bool(truth)),last=last,
                           offered=d["offered"],first=first.get("fid"),candidate=ids[0] if ids else None,
                           first_iou=overlap[0] if overlap else None,top1=result.get("top1"),latest=result.get("latest"),
                           top3=result.get("top3"),latest3=result.get("latest3"),
                           top_ids=" ".join(map(str,ids)),overlaps=" ".join(str(x) for x in overlap),
                           state=("unknown_offered" if ids else "unknown_empty") if not truth else
                                 "held" if not ids else "latest" if result["latest"] else
                                 "earlier" if result["top1"] else "mismatch"))
    require(checked==answers.keys() and not baseline and len(tally)==84 and
            all(dict(v)==report["totals"][k] for k,v in tally.items()),"missing or different scores")
    totals=[dict(condition=k,**{f:tally[k][f] for f in
                 ("annotated","held","top1","mismatch","latest","top3","latest3","unknown","unknown_offers")},
                 same_exact_label=labels[k]["same_exact_label"],other_label=labels[k]["other_label"])
            for k in sorted(tally)]
    nodes={i:dict(fid=regs[i]["fid"],box=regs[i]["bbox"],label=regs[i]["name"],text=regs[i]["I2"],
                  key=regs[i]["key"],e5=winners[i][0],image=winners[i][1]) for i in sorted(used)}
    site=dict(frames=frames,nodes=nodes,questions=questions,products=r.h.PRODUCTS,cases=cases,
              status={k:s["outcome"] for k,s in sources.items()})
    payload=json.dumps(site,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(",",":"))
    files={"totals.tsv":tsv(totals),"queries.tsv":tsv(sorted(traces,key=lambda d:(d["condition"],d["clip"],d["query"]))),
           "evidence.js":("globalThis.reviewData="+payload.replace("<","\\u003c")+";\n").encode()}
    report=dict(scope="solo / I2 / original words. Exploratory post-hoc. Unannotated does not mean absent.",
                seal=receipt,selected_sha256=frozen,regions=len(regs),checked=len(checked),metrics=len(tally),
                selected_regions=len(used),mismatches=len(conflicts),references=sha(reference.TRUTH),
                files={k:digest(v) for k,v in files.items()},inputs={p.name:sha(p) for p in
                (RANK/"manifest.json",RANK/"regions.json",RANK/"sources.json",RANK/"vectors.json",
                 MEASURE/(NAME+".json"),MEASURE/(NAME+"-filters.json"),Path(reference.__file__),Path(r.__file__),
                 Path(__file__))})
    files["review.json"]=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
    return files


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    args=p.parse_args()
    for name,buf in build().items():
        f=HERE/name
        if args.save and not f.exists():
            with f.open("xb") as stream:
                stream.write(buf)
        require(f.is_file() and f.read_bytes()==buf,"missing or changed "+name)
        print(name,digest(buf))
