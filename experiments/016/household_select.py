"""Post-hoc precision/coverage and last-evidence check. Uses frozen model scores only."""
from collections import defaultdict,Counter
import argparse
import gzip
import json
from pathlib import Path
import household_rank as h
from household_rank import HERE,read,sha,digest,require,packed,preserve,stream_rows,hs

GATES=("any","category","specific","photo","text","both","photo_category","photo_specific")
ORDERS=("score","recent")


def winner(scores):
    if not scores:
        return None
    peaks=[q for q,s in scores.items() if s==max(scores.values())]
    return peaks[0] if len(peaks)==1 else None


def keep(gate,specific,photo,text):
    return dict(any=True,category=specific>0,specific=specific==2,photo=photo,text=text,
                both=photo and text,photo_category=photo and specific>0,
                photo_specific=photo and specific==2)[gate]


def filter_batch(batch,regions):
    require(len(batch)==21 and {r["query"] for r in batch}==set(range(1,22)),"incomplete vocabulary")
    scores=defaultdict(dict)
    for row in batch:
        for idx,lex,tx,ph,_ in row["scores"]:
            scores[idx][row["query"]]=(lex,tx,ph)
    require(all(len(v)==21 for v in scores.values()),"missing candidates")
    votes={i:[winner({q:s[k] for q,s in v.items()}) for k in (1,2)] for i,v in scores.items()}
    for r in batch:
        q=r["query"]
        for order in ("siglip","fusion"):
            ids=r["order"][order]
            require(len(ids)==len(scores) and set(ids)==set(scores),"pool mismatch")
            for g in GATES:
                selected=[i for i in ids if keep(g,scores[i][q][0],votes[i][1]==q,votes[i][0]==q)]
                latest=sorted(selected,key=lambda i:-regions[i]["t"])
                for mode,candidates in zip(ORDERS,(selected,latest)):
                    yield dict(query=q,model=order,gate=g,sort=mode,offered=len(candidates),top=candidates[:3])


def freeze(folder):
    data=read(folder/"frozen.json")
    cfg=read(folder/"manifest.json")["config"]
    regs=read(folder/"regions.json")
    require(data["config"]==digest(cfg) and cfg["regions"]==digest(regs) and
            cfg["code"]["household_rank.py"]==sha(Path(h.__file__)),"input changed")
    out=[]
    for b in data["files"].values():
        file=folder/b["path"]
        require(sha(file)==b["sha256"],"rank changed")
        by=defaultdict(list)
        with gzip.open(file) as f:
            for row in map(json.loads,f):
                by[row["level"],row["alternate"]].append(row)
        require(len(by)==4 and all(regs[i]["clip"]==b["clip"] and regs[i]["condition"]==b["condition"]
                for i in b["ids"]),"wrong frame set")
        for (level,alias),block in by.items():
            require(all([s[0] for s in row["scores"]]==b["ids"] for row in block),"ordering mismatch")
            for item in filter_batch(block,regs):
                out.append(dict(c=b["condition"],clip=b["clip"],index=level,alias=alias,**item))
    return regs,out


def assess(row,regs,targets):
    hits=[]
    for i in row["top"]:
        r=regs[i]
        require(r["condition"]==row["c"] and r["clip"]==row["clip"],"wrong recording")
        hits.append(any(hs.overlap(b,r["bbox"])>=.50 for b in targets.get(r["fid"],[])))
    if not targets:
        return dict(unknown=1,unknown_offers=int(bool(hits)))
    correct=bool(hits and hits[0])
    latest=max(targets)
    return dict(annotated=1,held=int(not hits),top1=int(correct),top3=int(any(hits)),
                mismatch=int(bool(hits) and not correct),
                latest=int(correct and regs[row["top"][0]]["fid"]==latest),
                latest3=int(any(hit and regs[i]["fid"]==latest for hit,i in zip(hits,row["top"]))))


def run(split,step):
    d=HERE/"runs"/("household-rank-"+split+"-v1")
    regions,rows=freeze(d)
    dest=HERE/".local"/(d.name+"-filters")
    path=dest/"predictions.jsonl.gz"
    blob=gzip.compress(b"".join(packed(r)+b"\n" for r in rows),mtime=0)
    receipt=dict(parent=sha(d/"frozen.json"),code=sha(Path(__file__)),ranks=digest(blob),rows=len(rows))
    if step=="rank":
        preserve(path,blob)
        preserve(dest/"seal.json",packed(receipt)+b"\n")
        print(receipt)
        return
    require(sha(path)==receipt["ranks"] and read(dest/"seal.json")==receipt,"replay mismatch")
    from household_rank_score import replay
    require(replay(split)[3]==receipt["parent"],"changed source")
    truth=hs.INPUT.with_name("truth.jsonl")
    wanted=defaultdict(lambda:defaultdict(list))
    for fr in stream_rows(truth):
        for obj in fr["objects"]:
            if obj["pixels"]>0:
                wanted[fr["clip_id"],obj["obj_id"]][fr["frame_id"]].append(obj["bbox"])
    totals=defaultdict(Counter)
    details=[]
    original=read(HERE/"measurements"/(d.name+".json"))
    require(original["seal"]==receipt["parent"] and original["truth"]==sha(truth),"wrong cohort")
    for row in rows:
        key="/".join(str(row[k]) for k in ("c","index","model","alias","gate","sort"))
        record=assess(row,regions,wanted[row["clip"],row["query"]])
        totals[key].update(record)
        details.append(dict(**row,results=record))
    evidence=dest/"adjudication.jsonl.gz"
    preserve(evidence,gzip.compress(b"".join(packed(r)+b"\n" for r in details),mtime=0))
    for k,v in totals.items():
        require(v["annotated"]==v["held"]+v["top1"]+v["mismatch"]==15 and
                v["unknown"]==48 and v["latest"]<=v["top1"]<=v["top3"],"wrong totals")
        if k.endswith("/any/score"):
            a=original["totals"][k.removesuffix("/any/score")]
            require([a[x] for x in ("top1","top3","last_top1","last_top3","empty","offers_unannotated")]==
                    [v[x] for x in ("top1","top3","latest","latest3","held","unknown_offers")],"failed baseline")
    report=dict(scope="Post-hoc. Unknown product recording pairs are not negatives.",
                totals=totals,seal=receipt,truth=sha(truth),details=sha(evidence))
    preserve(HERE/"measurements"/(d.name+"-filters.json"),packed(report)+b"\n")
    print(len(totals),len(rows))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("split",choices=h.SPLITS)
    p.add_argument("step",choices=["rank","score"])
    args=p.parse_args()
    run(args.split,args.step)
