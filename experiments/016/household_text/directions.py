"""Reconcile forward/backward discrepancies against full precision, unrounded assignment values."""
from evidence import (SOURCE, parse, provenance, publish, read, require, sha, stable, unpacked, validate)
from link_text import RULE, indexed, pairs_with_text, fraction
from collections import Counter
import math


def score_edges(keys,lookup,method,back):
    selected = []
    for k in sorted(keys):
        p = lookup[k]
        score = p["iou"]+RULE["base"]["rgb_weight"]*p["rgb"]+RULE["weight"]*fraction(p["evidence"],method,back)
        selected.append(dict(a=k[0],b=k[1],score=score,iou=p["iou"],rgb=p["rgb"],shared=p["evidence"]["shared"]))
    return selected,math.fsum(r["score"] for r in selected)


def audit(folder):
    pred = folder/"prediction"
    m = validate(pred,["observations.jsonl.gz","links.jsonl.gz"])
    require(m["inputs"]["source_sha256"]==sha(SOURCE/"manifest.json") and m["rule"]==RULE,"base changed")
    plan = read(SOURCE/"schedule.json")
    motion = {(r["start"],r["end"]):r for r in plan["motion"]}
    obs = indexed(unpacked(pred/"observations.jsonl.gz"))
    lookup = {}
    for row in unpacked(pred/"links.jsonl.gz"):
        key = tuple(row[k] for k in ("group","condition","method","label","start","end"))
        entry = lookup.setdefault(key,{})
        require(row["direction"] not in entry,"duplicate direction")
        entry[row["direction"]] = {(e["a"],e["b"]) for e in row["accepted"]}
    rows = []
    for (g,c,method,label,start,end),s in lookup.items():
        f,b = s["forward"],s["backward"]
        require(f&b==s["mutual"],"invalid intersection")
        if f==b:
            continue
        nodes = obs[g,c]
        pairs = pairs_with_text(nodes[start],nodes[end],motion[start,end])
        by_key = {(r["a"],r["b"]):r for r in pairs}
        forward,x = score_edges(f-b,by_key,method,False)
        backward,y = score_edges(b-f,by_key,method,True)
        shared = any(r["shared"] for r in forward+backward)
        tied = len(f)==len(b) and abs(x-y)<=1e-12
        rows.append(dict(group=g,condition=c,label=label,method=method,start=start,end=end,
                         forward=forward,backward=backward,score_gap=x-y,tied=tied,shared=shared,
                         elapsed_ms=motion[start,end]["dt_ms"]))
    summary = dict(prediction=sha(pred/"manifest.json"),code=provenance(["directions.py"]),
                   pair_count=len(lookup),different=Counter(r["method"] for r in rows),
                   equal_score_without_text=Counter(r["method"] for r in rows if r["tied"] and not r["shared"]))
    return summary,{"disagreements.json":stable(rows)}


if __name__=="__main__":
    folder,check = parse(__doc__)
    meta,files = audit(folder)
    publish(folder/"directions",meta,files,check)
    print(meta["different"],meta["equal_score_without_text"])
