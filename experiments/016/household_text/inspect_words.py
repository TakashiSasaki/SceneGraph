"""After scoring only, test whether a shared OCR word is located on each matched visible mask."""
from evidence import (EXP, ROOT, compressed, digest, parse, provenance, publish, read, require, sha,
                      unpacked, validate)
from collections import Counter, defaultdict
from functools import lru_cache
import json
from PIL import Image
import numpy as np
import read_text as text


def image_rect(page,word,size):
    r = page["rect"] or [0,0,*size]
    offset_x,offset_y,right,bottom = r
    return tuple(x+d for x,d in zip(text.rect(word["bbox"],(right-offset_x,bottom-offset_y)),
                                     [offset_x,offset_y]*2,strict=True))


def coverage(mask,rect):
    x,y,r,b = rect
    require(0<=x<r<=mask.shape[1] and 0<=y<b<=mask.shape[0],"word box outside mask")
    return float(np.count_nonzero(mask[y:b,x:r]))/((r-x)*(b-y))


def location(first,second):
    if first is None or second is None:
        return "unresolved"
    return ("both_majority" if first>.5 and second>.5 else
            "one_majority" if first>.5 or second>.5 else "neither_majority")


def examine(folder):
    ocr = folder/"ocr"
    pred = folder/"prediction"
    judged = folder/"evaluation"
    manifest = validate(judged,["totals.csv","states.csv","changes.jsonl.gz","shared_candidates.jsonl.gz",
                                 "transitions.jsonl.gz","chains.jsonl.gz"])
    pmeta = validate(pred,["links.jsonl.gz","observations.jsonl.gz"])
    validate(ocr,["raw.jsonl.gz"])
    require(manifest["prediction"]==sha(pred/"manifest.json") and pmeta["ocr"]==sha(ocr/"manifest.json"),
            "incorrect scoring inputs")
    truth = EXP/"household_media/truth.jsonl"
    require(sha(truth)==manifest["source"]["truth"],"different reference set")
    frames = {f["frame_id"]:f for f in map(json.loads,truth.read_bytes().splitlines())}
    objects = {(fid,g["id"]):g for fid,f in frames.items() for g in f["objects"]}

    @lru_cache(None)
    def mask(frame,obj):
        record = objects[frame,obj]
        source = ROOT/record["mask"]
        require(sha(source)==record["mask_sha256"],"wrong mask")
        with Image.open(source) as im:
            require(im.size==(frames[frame]["width"],frames[frame]["height"]),"wrong mask size")
            return np.asarray(im.convert("L"))

    pages = unpacked(ocr/"raw.jsonl.gz")
    boxes = {(r["group"],r["condition"],r["frame"],n["id"]):n
             for r in unpacked(pred/"observations.jsonl.gz") for n in r["nodes"]}
    chosen = defaultdict(list)
    for r in unpacked(pred/"links.jsonl.gz"):
        for p in r["accepted"]:
            if p["evidence"]["shared"]:
                key = r["group"],r["condition"],r["start"],r["end"],p["a"],p["b"]
                chosen[key].append("/".join(r[x] for x in ("method","label","direction")))

    @lru_cache(None)
    def inspect(group,condition,frame,nid,obj,token):
        n = boxes[group,condition,frame,nid]
        size = frames[frame]["width"],frames[frame]["height"]
        records = []
        for i,j in n["words"][token]:
            page = pages[i]
            words = text.ocr.words(page["raw"],*page["size"],page["angle"])
            word = words[j]
            require(page["frame"]==frame and page["ordinal"]==i,"mixed OCR page")
            rect = image_rect(page,word,size)
            share = coverage(mask(frame,obj),rect) if obj else None
            records.append(dict(page=i,index=j,rect=rect,conf=word["conf"],fraction=share))
        require(records,"missing token evidence")
        return dict(evidence=records,highest=max(x["fraction"] for x in records) if obj else None)

    cases = []
    counts = Counter()
    for r in unpacked(judged/"shared_candidates.jsonl.gz"):
        g,c,a,b,x,y = key = tuple(r[k] for k in ("group","condition","start","end","a","b"))
        words = []
        for token in r["shared"]:
            left = inspect(g,c,a,x,r["first_id"],token)
            right = inspect(g,c,b,y,r["second_id"],token)
            outcome = location(left["highest"],right["highest"])
            words.append(dict(token=token,first=left,second=right,location=outcome))
        evidence = any(w["location"]=="both_majority" for w in words)
        selected = chosen.pop(key,[])
        counts[r["category"]+"/" + ("present" if evidence else "unverified")] += 1
        cases.append(dict(r,selected=selected,words=words,mask_support=evidence))
    require(not chosen,"shared link without a candidate")
    summary = dict(scores=sha(judged/"manifest.json"),code=provenance(["inspect_words.py"]),
                   counts=counts,rows=len(cases),criterion="any token with >0.5 mask coverage on both sides")
    return summary,{"word_locations.jsonl.gz":compressed(cases)}


if __name__=="__main__":
    folder,check = parse(__doc__)
    meta,files = examine(folder)
    publish(folder/"word_locations",meta,files,check)
    print(meta["counts"])
