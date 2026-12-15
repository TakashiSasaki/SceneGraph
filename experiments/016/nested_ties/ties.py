"""Reorder only the first lexical score group, without reading clock or capture fields."""
import argparse
from collections import defaultdict
from pathlib import Path
import gzip
from math import isfinite
from inputs import (HERE,REPORT,LOCAL,METRICS,POLICIES,LIMIT,v,replay,old,require,digest,sha,read,packed,
                    fixed,gzrows)


def score(item,language,container):
    """Only box area, the D score and the two image embeddings enter the comparator."""
    values=dict(id=0.,detector=item["d"],large=item["area"],small=-item["area"])
    for view in ("crop","full"):
        for key in ("name","english","ja","wrap"):
            name=key if key!="wrap" or container else "english"
            values[view+"_"+key]=float(item[view]@language[name])
    values["mean_english"]=(values["crop_english"]+values["full_english"])/2
    require(set(values)==set(METRICS) and all(isfinite(x) for x in values.values()),"invalid metric")
    return values


def arrange(words,scores,policy):
    """The original ID order is the only residual tiebreaker. Only equal slots can trade."""
    require(policy in POLICIES and len(scores)==len(words),"unknown rule or missing values")
    groups=defaultdict(list)
    for i,word in enumerate(words):
        groups[digest(word) if policy=="word" else "*"].append(i)
    order=list(range(len(scores)))
    possible=[]
    for indices in groups.values():
        if 0 in indices:
            possible=indices
        new=sorted(indices,key=lambda i:-scores[i])
        for before,after in zip(indices,new,strict=True):
            order[before]=after
    require(sorted(order)==list(range(len(scores))) and
            (policy!="word" or [words[i] for i in order]==words),"changed candidate slots")
    return order,possible


def recompute(cfg,values,languages):
    for req in cfg["requests"]:
        words=[it["word"] for it in req["items"]]
        text=languages[req["id"]]
        evidence=[score(dict(d=it["d"],area=it["area"],crop=values[it["crop"]],full=values[it["full"]]),
                        text,req["packaging"]) for it in req["items"]]
        n=len(words)
        for policy in POLICIES:
            for mode in METRICS:
                amounts=[e[mode] for e in evidence]
                leading,possible=arrange(words,amounts,policy)
                full=leading+list(range(n,req["hits"]))
                if mode=="id":
                    require(full==list(range(req["hits"])),"baseline changed")
                yield dict(condition=req["condition"],id=req["id"],policy=policy,method=mode,
                           parent=req["parent"],order=full,possible=possible,values=amounts)


def save():
    with v.lock(LOCAL/"writer.lock"):
        require(not (REPORT/"sealed.json").exists(),"already ranked")
        cfg,_,images,texts=replay()
        rows=list(recompute(cfg,images,texts))
        require(len(rows)==LIMIT==1248,"missing rank task")
        fixed(REPORT/"rankings.jsonl.gz",gzip.compress(old.lines(rows),mtime=0))
        fixed(REPORT/"sealed.json",dict(utc=v.utc(),code=sha(Path(__file__)),index=sha(REPORT/"index.json"),
              rankings=sha(REPORT/"rankings.jsonl.gz"),count=len(rows)))
    print("ranked",len(rows))


def verify(raw=False):
    seal=read(REPORT/"sealed.json")
    require(seal["code"]==sha(Path(__file__)) and seal["index"]==sha(REPORT/"index.json") and
            seal["rankings"]==sha(REPORT/"rankings.jsonl.gz"),"different ranking")
    cfg,parents,images,texts=replay(raw)
    rows=gzrows(REPORT/"rankings.jsonl.gz")
    require(len(rows)==seal["count"]==LIMIT and packed(rows)==packed(list(recompute(cfg,images,texts))),
            "replay mismatch")
    sources={digest(h):h for h in parents}
    require(len(sources)==48,"wrong parent count")
    for r in rows:
        before=sources[r["parent"]]
        n=len(r["values"])
        hits=before["hits"]
        after=[hits[i] for i in r["order"]]
        require(r["condition"]==before["condition"] and r["id"]==before["id"] and
                sorted(r["order"])==list(range(len(hits))) and
                [h["score"] for h in after]==[h["score"] for h in hits] and
                after[n:]==hits[n:],"changed lexical group")
    return rows,sources


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=["rank","verify"])
    action=cli.parse_args().action
    if action=="rank":
        save()
    else:
        print("replayed",len(verify()[0]))
