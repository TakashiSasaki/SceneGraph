"""Post-hoc duplicate and rank sensitivity for shelf OCR. Keep candidate identities through clustering."""
import argparse
import gzip
import json
from collections import Counter,defaultdict
from statistics import median
from pathlib import Path
import book_crops as b
from book_crops import HERE,MEDIA,OUT,sha,read,rows,packed,digest,stored,require,score,rank,questions

DEST=HERE/".local/book-consensus-v1"
MODES=("baseline","unsuppressed","support","median","support-median","enlarged","support-enlarged")


def observations():
    config=read(OUT/"tasks.json")
    archives=read(OUT/"complete.json")
    require(sha(OUT/"tasks.json")==archives["tasks"] and sha(OUT/"ranks.jsonl")==archives["rankings"],
            "wrong crops")
    items=json.loads(gzip.decompress((MEDIA/"ocr.json.gz").read_bytes()))["words"]
    for meta in config["tasks"]:
        p=OUT/"tsv"/(meta["name"]+".tsv")
        require(sha(p)==archives["raw"][p.name],"raw changed")
        items.extend(b.restore(p.read_bytes().decode("utf8"),meta))
    require(digest(items)==archives["words"],"wrong evidence")
    return items


def transform(words,term):
    passes=rank.BRANCHES["all"]+tuple(x[0] for x in b.FAMILIES)
    all_hits=sorted([w for w in words if rank.normalize(w["raw"])==term],
                   key=lambda w:(-w["conf"],w["image"],passes.index(w["pass"]),w["index"]))
    groups=[]
    for w in all_hits:
        existing=next((c for c in groups if c[0]["image"]==w["image"] and rank.overlap(c[0]["bbox"],w["bbox"])>=.5),None)
        if existing is not None:
            existing.append(w)
        else:
            groups.append([w])
    require([c[0] for c in groups]==rank.rank(words,term,passes),"different baseline")
    require(sum(map(len,groups))==len(all_hits),"missed hits")
    for mode in MODES:
        if mode=="unsuppressed":
            yield mode,all_hits
            continue
        out=[]
        for group in groups:
            head=dict(group[0])
            if mode.endswith("median"):
                head["bbox"]=[median(v) for v in zip(*(w["bbox"] for w in group))]
                head["derived"]="coordinate-wise median"
            if mode.endswith("enlarged"):
                enlarged=next((w for w in group if w["pass"] in ("jp3","en3") and
                               w["conf"]>=head["conf"]-5),None)
                head=dict(enlarged or head)
            if mode!="baseline":
                head["votes"]=len({w["pass"] for w in group})
                head["members"]=[(w["pass"],w["index"]) for w in group]
            out.append(head)
        if mode.startswith("support"):
            out.sort(key=lambda w:(-w["votes"],-w["conf"]))
        yield mode,out


def run(check):
    words=observations()
    original={r["id"]:r["ranked"] for r in rows(OUT/"ranks.jsonl") if r["method"]=="union"}
    trials=[]
    for k,term in questions().items():
        for mode,data in transform(words,term):
            if mode=="baseline":
                require(data==original[k],"different ranking")
            trials.append(dict(id=k,mode=mode,ranked=data))
    blob=b"".join(packed(x)+b"\n" for x in trials)
    plan=dict(data=digest(blob),code=sha(Path(__file__)),source=sha(OUT/"complete.json"),
              questions=sha(MEDIA/"questions.tsv"),scorer=sha(MEDIA/"score.py"),modes=list(MODES))
    if not check:
        stored(DEST/"rankings.jsonl",blob)
        stored(DEST/"seal.json",packed(plan)+b"\n")
        print("frozen",len(trials),digest(blob))
        return
    require(plan==read(DEST/"seal.json") and blob==(DEST/"rankings.jsonl").read_bytes(),"rank mismatch")
    refs={x["id"]:x for x in rows(MEDIA/"truth.jsonl")}
    detail=[]
    totals=defaultdict(Counter)
    for r in trials:
        ref=refs[r["id"]]
        ranked=r["ranked"]
        assessed=score.grade(ranked,ref)
        overlap=[rank.overlap(w["bbox"],ref["bbox"]) if w["image"]==ref["image"] else 0. for w in ranked]
        first=next((i+1 for i,v in enumerate(overlap) if v>=.5-1e-12),None)
        require(assessed["word1"]==(first==1),"bad first record")
        row=dict(id=r["id"],mode=r["mode"],kind=ref["kind"],first=first,
            first_iou=overlap[0] if overlap else None,best_iou=max(overlap,default=None),**assessed)
        detail.append(row)
        c=totals[r["mode"]]
        c["n"]+=1
        for k in ["image1","word1","word3","any_word","returned"]:
            c[k]+=int(assessed[k])
        c["volume1"]+=int(assessed["word1"] and ref["kind"]=="volume")
        c["volume_any"]+=int(assessed["any_word"] and ref["kind"]=="volume")
    report=dict(scope="exploratory shelf OCR, same eight images, not a held-out result",
                inputs=plan,reference=sha(MEDIA/"truth.jsonl"),counts=totals,details=detail)
    stored(HERE/"measurements/book-consensus-v1.json",packed(report)+b"\n")
    for k,v in totals.items():
        print(k,*[v[t] for t in ("word1","word3","any_word","image1","volume1","volume_any")])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=["rank","score"])
    run(p.parse_args().step=="score")
