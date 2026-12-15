"""Separate a box hit from a competing visible mask, keeping both outcomes after ranking."""
import argparse
from collections import Counter,defaultdict
from functools import lru_cache
from pathlib import Path
import re
import numpy as np
from PIL import Image
from household_search import (HERE,ROOT,INPUT,MODES,sha,spec,stream_rows,read,require,digest,overlap,
                              packed,preserve)


def integral(a):
    return np.pad(a.astype(np.int64),((1,0),(1,0))).cumsum(0).cumsum(1)


@lru_cache(maxsize=20)
def masks(fid):
    result=[]
    for o in TRUTH[fid]["objects"]:
        path=ROOT/o["mask"]
        require(sha(path)==o["mask_sha256"],"changed mask")
        with Image.open(path) as im:
            a=np.asarray(im)>0
        require(a.ndim==2 and int(a.sum())==o["pixels"],"wrong mask")
        result.append((o,integral(a)))
    return result


def box_iou(mask,bb):
    h,w=mask.shape[0]-1,mask.shape[1]-1
    l,t,r,b=[round(v*m) for v,m in zip(bb,[w,h,w,h])]
    require(0<=l<=r<=w and 0<=t<=b<=h,"box")
    area=(b-t)*(r-l)
    inside=int(mask[b,r]-mask[t,r]-mask[b,l]+mask[t,l])
    return inside/max(int(mask[h,w])+area-inside,1)


def measure(h,q):
    fid=h["frame"]
    rect=h["box"]
    data=masks(fid)
    scores=[(box_iou(arr,rect),o["id"],o["obj_id"]) for o,arr in data]
    own=max((s[0] for s in scores if s[2]==q),default=0.)
    competitor=max((s for s in scores if s[2]!=q),default=(0.,None,None))
    candidates=[o for o,_ in data if o["obj_id"]==q and o["pixels"]]
    loc=max((overlap(o["bbox"],rect) for o in candidates),default=0.)
    return dict(clip=h["clip"],frame=fid,key=h["key"],iou=loc,hit=loc>=.5,mask=own,
                stronger=competitor[0]>own,tie=competitor[0]==own,
                other=competitor[1],rival=competitor[0],lead=loc>=.5 and own>competitor[0])


def control():
    results=[]
    for k,r in TRUTH.items():
        for o in r["objects"]:
            h=dict(frame=k,clip=r["clip_id"],key=o["id"],box=o["bbox"])
            results.append(measure(h,o["obj_id"]))
    require(len(results)==120 and all(x["hit"] for x in results),"location positive control")
    return results


def run(name):
    base=HERE/".local"/name
    seal=read(base/"complete.json")
    path=base/"rankings.jsonl"
    require(sha(path)==seal["rankings"] and digest(spec())==seal["spec"],"inconsistent retrieval")
    eligible={o["obj_id"] for r in TRUTH.values() for o in r["objects"] if o["pixels"]}
    results=[]
    scores=defaultdict(Counter)
    seen=set()
    for r in stream_rows(path):
        q=r["query"]
        key="/".join(r[k] for k in ("group","condition","mode"))
        require((key,q) not in seen,"duplicate rank")
        seen.add((key,q))
        if q not in eligible:
            continue
        hits=[measure(h,q) for h in r["hits"][:3]]
        bucket=scores[key]
        bucket["eligible"]+=1
        for n in (1,3):
            found=any(x["hit"] for x in hits[:n])
            leading=any(x["lead"] for x in hits[:n])
            bucket["box_hit_"+str(n)]+=int(found)
            bucket["mask_lead_"+str(n)]+=int(leading)
            bucket["ambiguous_"+str(n)]+=int(found and not leading)
        results.append(dict(query=q,method=key,top=hits))
    require(len(seen)==len(seal["groups"])*len(seal["conditions"])*len(MODES)*21 and
            all(b["eligible"]==10 for b in scores.values()),"incomplete analysis")
    preserve(base/"ambiguity.jsonl",b"".join(packed(r)+b"\n" for r in results))
    report=dict(scope="Follows locked top3. A stronger mask is a risk flag, not a revised class.",
                scores=scores,rankings=seal["rankings"],evidence=sha(base/"ambiguity.jsonl"),
                code=sha(Path(__file__)),truth=sha(INPUT.with_name("truth.jsonl")))
    preserve(HERE/"measurements"/(name+"-ambiguity.json"),packed(report)+b"\n")
    for k,v in scores.items():
        if "/R2-D/" in k and k.endswith("prefer"):
            print(k,dict(v))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("name",nargs="?")
    a=p.parse_args()
    TRUTH={r["frame_id"]:r for r in stream_rows(INPUT.with_name("truth.jsonl"))}
    controls=control()
    report=dict(code=sha(Path(__file__)),truth=sha(INPUT.with_name("truth.jsonl")),matched=len(controls),
                with_stronger_mask=sum(r["stronger"] for r in controls),ties=sum(r["tie"] for r in controls),
                conflicts=[r for r in controls if not r["lead"]])
    preserve(HERE/"measurements/household-mask-control-v1.json",packed(report)+b"\n")
    print("mask conflicts",report["with_stronger_mask"],report["ties"])
    if a.name:
        require(re.fullmatch("household-search-[A-Za-z0-9-]+",a.name),"invalid analysis path")
        run(a.name)
