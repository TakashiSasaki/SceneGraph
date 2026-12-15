"""Compare full descriptions and graph text at frame resolution only, offline."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse
import household_failures as raw
import household_search as lookup
from household_search import (HERE,INPUT,plan,name,require,spec,sha,digest,read,stream_rows,packed,
                              preserve,PRODUCTS,CATALOG,START,END,NAMES,normalize,contains)
BASE=HERE/".local"/"household-frame-v1"
MODES=("product","category","prefer","qualifier","all")
# No brand names from observed outputs. A single catalog noun or the product's
# identifying words without its container. No clamp size may match another size.
QUALIFIERS=["coffee","cracker","sugar","tomato soup","mustard","tuna","pudding",
            "gelatin","meat","banana","pitcher","bleach","bowl","mug","drill",
            "wood block","scissors","marker","large clamp","extra large clamp","foam brick"]


def match(query,mode,snippets):
    require(mode in MODES and query.startswith(START) and query.endswith(END),"unsupported query")
    p,k=NAMES[query[len(START):-len(END)]]
    def check(words):
        def hit(phrase):
            return contains(words,phrase) and not (
                phrase=="large clamp" and contains(words,"extra large clamp") and
                not contains(words.replace("extra large clamp"," "),"large clamp"))
        exact=hit(p)
        broad=hit(k) or any(hit(product) and kind==k for product,(_,_,kind) in zip(PRODUCTS,CATALOG,strict=True))
        return {"product":int(exact),"category":int(broad),"prefer":2 if exact else int(broad),
                "qualifier":int(hit(QUALIFIERS[PRODUCTS.index(p)])),"all":1}[mode]
    return 1 if mode=="all" else max((check(normalize(w)) for w in snippets),default=0)


def extract(arc,src,k,m):
    status=raw.inspect(arc,src,k,m)
    row=arc.row(status["task"])
    require(all(row[f]==src[f] for f in ("sha256","frame_id","t_ms","clip_id")),"wrong metadata")
    snippets=[]
    if row["outcome"]=="ok":
        snippets=[row["text"]] if k=="R0" else [
            n["label"]+" "+n.get("text","") for n in row["nodes"]]
    return dict(frame=src["frame_id"],clip=src["clip_id"],t=src["t_ms"],
                task=status["task"],outcome=row["outcome"],attempt=status["selected"],
                evidence=status["source"],snippets=snippets,sha256=src["sha256"])


def make_rows(question,mode,frames):
    hits=[]
    for i,f in enumerate(frames):
        value=match(question["text"],mode,f["snippets"])
        require(value==match(question["alternate"],mode,f["snippets"]),"alias mismatch")
        if value:
            hits.append(dict(frame=f["frame"],clip=f["clip"],time=f["t"],rank=value,index=i))
    return sorted(hits,key=lambda h:(-h["rank"],h["frame"]))


def freeze(m):
    protocol=spec()
    require(read(HERE/"measurements/household-questions.json")==protocol,"changed protocol")
    inputs,cfg=plan("common")
    a=raw.Archive(HERE/"runs"/name("common"))
    require(a.cfg["sources"]==inputs and a.cfg["selection"]=="fixed_"+digest(cfg)[:20],"wrong sources")
    rows=[]
    for k in ("R0","R1"):
        frames=[extract(a,f,k,m) for f in inputs]
        for q in protocol["questions"]:
            for mode in MODES:
                rows.append(dict(question=q["id"],method=k+"-"+m+"/"+mode,
                                 hits=make_rows(q,mode,frames)))
        preserve(BASE/(k+"-"+m+".json"),packed(frames)+b"\n")
    a.check_pin()
    require(len(rows)==2*21*len(MODES),"partial rankings")
    return (packed(dict(program=sha(Path(__file__)),spec=digest(protocol),config=a.fp,
                        inputs={k:sha(BASE/(k+"-"+m+".json")) for k in ("R0","R1")},
                        rankings=rows))+b"\n")


def analyze(row,targets,clips):
    """A visit to the right image is not proof of correct identity or location."""
    hits=row["hits"]
    correct=[h["frame"] in targets for h in hits]
    stats=Counter(queries=1,positive=int(bool(targets)),positive_frames=len(targets),
                  top1=int(any(correct[:1])),top3=int(any(correct[:3])),
                  frames=len(hits),supported=sum(correct),
                  unannotated_query_returned=int(not targets and bool(hits)))
    by_clip=[]
    for clip in sorted(clips):
        ref=[t for f,(c,t) in targets.items() if c==clip]
        result=[h for h in hits if h["clip"]==clip]
        latest=max((h["time"] for h in result),default=None)
        yes=any(h["frame"] in targets for h in result)
        last=bool(ref and latest==max(ref))
        stats.update(clip_total=1,annotated_clips=int(bool(ref)),returned_clips=int(bool(result)),
                     extra_clips=int(bool(result) and not ref),found_clips=int(yes),last=int(last))
        by_clip.append(dict(clip=clip,latest=latest,reference=max(ref,default=None),found=yes,last=last))
    return dict(method=row["method"],question=row["question"],correct=correct,clips=by_clip,metrics=stats)


def run(m,score):
    blob=freeze(m)
    path=BASE/("ranks-"+m+".json")
    if not score:
        preserve(path,blob)
        print(m,"frozen",len(read(path)["rankings"]),sha(path))
        return
    require(path.read_bytes()==blob,"changed ranks")
    truth=INPUT.with_name("truth.jsonl")
    frames={r["frame_id"]:r for r in stream_rows(truth)}
    inputs=list(stream_rows(INPUT))
    require(len(inputs)==len(frames)==24 and all(all(frames[f["frame_id"]][k]==f[k]
            for k in ("sha256","t_ms","clip_id")) for f in inputs),"wrong truth")
    clips={r["clip_id"] for r in inputs}
    scores=defaultdict(Counter)
    details=[]
    for r in read(path)["rankings"]:
        targets={f:(v["clip_id"],v["t_ms"]) for f,v in frames.items()
                 if any(o["obj_id"]==r["question"] and o["pixels"]>0 for o in v["objects"])}
        item=analyze(r,targets,clips)
        scores[r["method"]].update(item["metrics"])
        details.append(item)
    require(scores["R0-"+m+"/all"]==scores["R1-"+m+"/all"],"unmatched control")
    sheet=BASE/("assessment-"+m+".jsonl")
    preserve(sheet,b"".join(packed(i)+b"\n" for i in details))
    report=dict(scope="Development only. Frame hits include incidental co-presence. No object, path or absence claims.",
                rankings=sha(path),details=sha(sheet),truth=sha(truth),scores=scores)
    preserve(HERE/"measurements"/("household-frame-"+m+"-v1.json"),packed(report)+b"\n")
    keys="top1 top3 supported frames found_clips last extra_clips unannotated_query_returned".split()
    print(*keys)
    for k,v in scores.items():
        print(k,*(v[x] for x in keys))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=["rank","score"])
    p.add_argument("models",nargs="+",choices=["Q","G"])
    args=p.parse_args()
    for m in args.models:
        run(m,args.step=="score")
