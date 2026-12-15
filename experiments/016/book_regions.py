"""Compare existing word retrieval with image-only region priors. Never score a book as a word box."""
import argparse
from collections import Counter,defaultdict
import gzip
import json
import sys
from pathlib import Path
import book_run as book
from book_run import HERE,MEDIA,ROOT,sha,read,digest,packed,stored,require
sys.path.insert(0,str(MEDIA))
import score
from common import questions,rows
sys.path.insert(0,str(HERE/"local_compare"))
from records import Archive

GROUPS=list(book.GROUPS)
TRIALS=["R2-D","R2-low","R2-cap12"]
POLICIES=["keep","prefer","require"]
SIDES=["all","item"]


def frames(group,condition,prefix=""):
    require(prefix in ("","cpu2-"),"unexpected device")
    settings=book.sampling(group)
    require(read(HERE/"measurements"/("book-plan-"+group+".json"))==settings,"unscheduled group")
    a=Archive(HERE/"runs"/(prefix+book.run_id(group)))
    require(a.cfg.get("device","cuda")==("cpu" if prefix else "cuda"),"device mismatch")
    require(a.cfg["sources"]==settings["photos"] and a.cfg["queries"]==settings["queries"]
            and a.cfg["selection"]=="fixed_"+digest(settings)[:20],"mismatched photos or prompts")
    results={}
    for f in settings["photos"]:
        key=f["clip_id"].removeprefix("photo_")
        tid=condition+"/"+f["id"]
        r=a.row(tid)
        require(r["t_ms"]==0 and r["outcome"]=="ok","unsuccessful detector")
        inputs=[]
        for i,q in enumerate(settings["queries"]):
            parent=f"D/{f['id']}/{i}"
            req,payload,ref,_=a.evidence(parent)
            require(req["image_sha256"]==payload["image_sha256"]==f["sha256"] and
                    req["query"]==q==payload["query"],"detector source")
            inputs.append(payload)
        nodes,_=book.r.detector_nodes(inputs,threshold=.20 if condition=="R2-low" else .30,
                                       cap=12 if condition=="R2-cap12" else None)
        require(nodes==r["nodes"],"reduction drift")
        results[key]=dict(nodes=nodes,ref=r["source_ref"],input=f["sha256"])
    a.check_pin()
    return results


def containing(w,lookup,side):
    frame=lookup[w["image"]]
    l,t,r,b=w["bbox"]
    area=(r-l)*(b-t)
    require(area>0,"invalid word box")
    hits=[]
    for n in frame["nodes"]:
        x0,y0,x1,y1=n["bbox"]
        size=(x1-x0)*(y1-y0)
        common=max(0,min(r,x1)-max(l,x0))*max(0,min(b,y1)-max(t,y0))
        if size>.40 or common/area<.6:
            continue
        if side=="item" and n["label"] not in {"book","book spine","magazine","dvd case","cd case"}:
            continue
        hits.append(dict(id=n["id"],label=n["label"],score=n["score"],cover=common/area,area=size))
    return sorted(hits,key=lambda h:(h["area"],-h["score"],h["id"]))


def rerank(pred,lookup,side,policy):
    result=[]
    for w in pred:
        support=containing(w,lookup,side)
        if policy!="require" or support:
            result.append(dict(w,regions=support))
    if policy=="prefer":
        result.sort(key=lambda x: not x["regions"])
    return result


def simulate(ranks,by_group):
    for g,lookup in by_group.items():
        for side in SIDES:
            for policy in POLICIES:
                for row in ranks:
                    current=rerank(row["ranked"],lookup,side,policy)
                    yield dict(id=row["id"],method="/".join([g,row["method"],side,policy]),ranked=current)


def execute(check,prefix=""):
    require(prefix in ("","cpu2-"),"unexpected device")
    name=prefix+"book-regions-v1"
    dest=HERE/".local"/name
    corpus=HERE/".local/book-crops-v2"
    require(sha(corpus/"ranks.jsonl")==read(corpus/"complete.json")["rankings"],"unfrozen OCR")
    queries=questions()
    ranked=rows(corpus/"ranks.jsonl")
    methods=sorted({x["method"] for x in ranked})
    require(len(methods)==11 and all(x["id"] in queries for x in ranked),"OCR record")
    require(len(ranked)==len({(x["id"],x["method"]) for x in ranked})==264,"OCR scope")
    groups={g+"/"+c:frames(g,c,prefix) for g in GROUPS for c in TRIALS}
    trials=list(simulate(ranked,groups))
    require(len(trials)==len(groups)*2*3*len(ranked),"missing condition")
    content=gzip.compress(b"".join(packed(t)+b"\n" for t in trials),mtime=0)
    plan=dict(reference=digest(groups),inputs=sha(corpus/"ranks.jsonl"),questions=sha(MEDIA/"questions.tsv"),
              code={p.name:sha(p) for p in [Path(__file__),HERE/"book_run.py",MEDIA/"score.py",MEDIA/"rank.py"]},
              rankings=digest(content))
    if not check:
        stored(dest/"rankings.jsonl.gz",content)
        stored(dest/"complete.json",packed(plan)+b"\n")
        print("Frozen",len(trials),plan["rankings"])
        return
    require(read(dest/"complete.json")==plan and (dest/"rankings.jsonl.gz").read_bytes()==content,"rank drift")
    refs={x["id"]:x for x in rows(MEDIA/"truth.jsonl")}
    require(set(refs)==set(queries),"different question set")
    totals=defaultdict(Counter)
    detail=[]
    for r in trials:
        ref=refs[r["id"]]
        decision=score.grade(r["ranked"],ref)
        detail.append(dict(id=r["id"],method=r["method"],**decision))
        t=totals[r["method"]]
        t["n"]+=1
        for key,v in decision.items():
            if key!="outcome":
                t[key]+=int(v)
    cands={}
    for k,data in groups.items():
        cands[k]=dict(regions=sum(len(v["nodes"]) for v in data.values()))
        for side in SIDES:
            cands[k][side]=sum(bool(containing(ref,data,side)) for ref in refs.values())
    baseline=read(HERE/"measurements/book-crops-v2.json")
    for k,c in totals.items():
        if k.endswith("/keep"):
            base=baseline["total"][k.split("/")[2]]
            require(all(c[key]==base[key] for key in ("word1","word3","image1","returned","any_word")),
                    "baseline agreement")
        if k.endswith("union/item/prefer"):
            print(k,c,cands["/".join(k.split("/")[:2])])
    summary=dict(seal=sha(dest/"complete.json"),truth=sha(MEDIA/"truth.jsonl"),results=detail,counts=totals,
                coverage=cands,note="Word-IoU only. Detector coverage does not identify a book or verify a title.")
    stored(HERE/"measurements"/(name+".json"),packed(summary)+b"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=["rank","score"])
    p.add_argument("--cpu2",action="store_true")
    a=p.parse_args()
    execute(a.step=="score","cpu2-" if a.cpu2 else "")
