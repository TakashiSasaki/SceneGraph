"""Freeze and reproduce all detector-assisted answers before opening TextOCR words or query targets."""
import argparse
from collections import defaultdict
import json
from capture import (HERE,MEDIA,EXP,regions,legacy,read,sha,packed,require,rows,keep,zipdata,unzip,geometry)
import ranking
from common import normalize

import numpy as np


def locked(clean):
    stem="clean-" if clean else ""
    path=HERE/(stem+"frozen.json")
    seal=read(path)
    require(seal["inputs"]==ranking.dependencies() and all(sha(HERE/k)==h for k,h in seal["results"].items()),
            "ranking evidence changed")
    groups,plan=geometry()
    old=unzip(HERE/"whole.json.gz")
    cut=unzip(HERE/"words.json.gz")
    if clean:
        cut=ranking.exclude_flagged(cut)
    ranks,stats=ranking.simulate(groups,plan,old,cut,ranking.prior_rankings())
    require(ranks==unzip(HERE/(stem+"rankings.json.gz")) and stats==read(HERE/(stem+"policy-counts.json"))
            and seal["total"]==7776,"replay mismatch")
    return groups,plan,old,cut,ranks,sha(path)


def truth():
    mapping={p["openimages_id"]:p["id"] for p in rows(MEDIA/"credits.jsonl")}
    sizes={p["id"]:p["size"] for p in rows(MEDIA/"inputs.jsonl")}
    records=[]
    for a in rows(MEDIA/"words.jsonl"):
        if a["utf8_string"]==".":
            continue
        image=mapping[a["image_id"]]
        w,h=sizes[image]
        x,y,dx,dy=a["bbox"]
        records.append(dict(id=a["id"],image=image,bbox=[x/w,y/h,(x+dx)/w,(y+dy)/h],
                            token=normalize(a["utf8_string"])))
    targets={r["id"]:r for r in rows(MEDIA/"truth.jsonl")}
    require(len(records)==567 and len(targets)==24 and sum(x["kind"]=="volume" for x in targets.values())==5,
            "references changed")
    return records,targets


def overlap_graph(refs,words):
    """Cache eligible edges, never preassign the predictions to targets."""
    index=defaultdict(list)
    for w in words:
        index[w["image"]].append(w)
    edges={False:[],True:[]}
    for k,candidates in index.items():
        a=np.asarray([w["bbox"] for w in candidates])
        x,y,r,b=a.T
        area=(r-x)*(b-y)
        for t in refs:
            if t["image"]!=k:
                continue
            x0,y0,r0,b0=t["bbox"]
            cross=np.maximum(0,np.minimum(r,r0)-np.maximum(x,x0))*np.maximum(0,np.minimum(b,b0)-np.maximum(y,y0))
            indices=np.nonzero(cross/(area+(r0-x0)*(b0-y0)-cross)>=.5-1e-12)[0]
            valid=[candidates[i] for i in indices if regions.score.at_least_half(t["bbox"],candidates[i]["bbox"])]
            edges[False].append([w["uid"] for w in valid])
            edges[True].append([w["uid"] for w in valid if normalize(w["raw"])==t["token"]])
    require(len(edges[False])==len(refs),"photo without a word pool")
    return edges


def cardinality(edges, allowed):
    # Same augmenting-path criterion as books_media/score.py count_matches.
    owners={}
    def find(i,seen):
        for w in edges[i]:
            if w not in allowed or w in seen:
                continue
            seen.add(w)
            if w not in owners or find(owners[w],seen):
                owners[w]=i
                return True
        return False
    return sum(find(i,set()) for i in range(len(edges)))


def coverage(t,rect):
    x,y,r,b=t["bbox"]
    a,c,d,e=rect
    inter=max(0,min(r,d)-max(x,a))*max(0,min(b,e)-max(y,c))
    return inter/((r-x)*(b-y))


def possible(tasks,keys,refs,target):
    by_img=defaultdict(list)
    for task in tasks:
        if task["key"] in keys:
            w,h=task["size"]
            l,y,r,b=task["rect"]
            by_img[task["image"]].append([l/w,y/h,r/w,b/h])
    def best(t):
        return max((coverage(t,box) for box in by_img[t["image"]]),default=0)
    overlap=[best(g) for g in refs]
    values={ident:best(t) for ident,t in target.items()}
    missing=[q for q,v in values.items() if v<.5-1e-12]
    return dict(words_possible=sum(x>=.5-1e-12 for x in overlap),complete_extent=sum(x>=1-1e-12 for x in overlap),
                queries_possible=len(target)-len(missing),volume_possible=sum(t["kind"]=="volume" and q not in missing
                       for q,t in target.items()),unreachable=missing,query_fractions=values)


def sets(group,frames,old,by_crop,plan):
    """Construct word pools without answer-dependent membership."""
    out={}
    for base,modes in ranking.OLD_PASSES.items():
        original=[w for w in old if w["pass"] in modes]
        for side in ("all","item"):
            inside=[w for w in original if regions.containing(w,frames,side)]
            for p in ranking.MODES:
                out[f"{base}/{side}/{p}"]=inside if p=="require" else original
    selected,_=ranking.pool_for_trial(group,frames,plan,by_crop)
    for kind,items in selected.items():
        out["cut/"+kind]=items
        if kind in ranking.FUSE:
            for base in ranking.BASES:
                out[f"pool/{base}/{kind}"]=out[f"{base}/all/keep"]+items
    return out


def grade_group(group,frames,plan,old,by_crop,graph,refs,target,lookup,orders,prior):
    pools=sets(group,frames,old,by_crop,plan)
    scope={}
    for mode in ("all","small","item","item10","item_d40"):
        keys,_=ranking.selected_crops(group,frames,plan,mode)
        scope[mode]=possible(plan["tasks"],keys,refs,target)
    for side in ("all","item"):
        scope["prior_"+side]=dict(inside=[k for k,t in target.items() if regions.containing(t,frames,side)])
    fields=("returned","image1","word1","word3","any_word")
    result={}
    details={}
    used={}
    for name,candidates in pools.items():
        ids=frozenset(w["uid"] for w in candidates)
        if ids not in used:
            used[ids]=dict(predictions=len(ids),located=cardinality(graph[False],ids),
                           transcribed=cardinality(graph[True],ids))
        matches=used[ids]
        if name=="cut/item" and group in ("single/R2-low","common/R2-D"):
            for key,with_text in (("located",False),("transcribed",True)):
                direct=sum(regions.score.count_matches([t for t in refs if t["image"]==k],
                                                      [w for w in candidates if w["image"]==k],with_text)
                           for k in frames)
                require(matches[key]==direct,"word score differs from original evaluator")
        decisions={}
        for ident,t in target.items():
            seq=orders[ident][name]
            require(all(k in ids for k in seq),"foreign word")
            answer=[lookup[k] for k in seq]
            scored=regions.score.grade(answer,t)
            decisions[ident]=dict(**scored,top=seq[0] if seq else None)
            if name.startswith("cut/"):
                mode=name.split("/")[1]
                cap=scope[mode if mode in scope else "item"]
                require(not scored["any_word"] or ident not in cap["unreachable"],"geometry ceiling failed")
        counts={k:sum(x[k] for x in decisions.values()) for k in fields}
        counts["volume"]=sum(x["word1"] and target[q]["kind"]=="volume" for q,x in decisions.items())
        counts["volume_any"]=sum(x["any_word"] and target[q]["kind"]=="volume" for q,x in decisions.items())
        counts["cut_heads"]=sum(bool(x["top"]) and x["top"].startswith("c") for x in decisions.values())
        if not name.startswith(("cut/","pool/")):
            priorrow=prior["counts"][group+"/"+name]
            require(all(priorrow[k]==counts[k] for k in fields),"position preference baseline changed")
        result[name]=dict(**counts,**matches)
        details[name]=decisions
    contrasts={}
    for baseline in ("en2/item/prefer","en3/item/prefer","union/item/prefer"):
        base=baseline.split("/")[0]
        for method in (base+"/item/require","cut/all","cut/item","cut/item10","cut/item_d40",
                       "pool/"+base+"/item","pool/"+base+"/all","pool/"+base+"/item10"):
            before={q for q,r in details[baseline].items() if r["word1"]}
            after={q for q,r in details[method].items() if r["word1"]}
            contrasts[baseline+" -> "+method]=dict(common=sorted(before&after),gain=sorted(after-before),
                                                    loss=sorted(before-after))
    return dict(coverage=scope,totals=result,changes=contrasts),details


def execute(create,clean):
    groups,plan,old,cut,ranks,seal=locked(clean)
    # Only here are published positions and scores accessed.
    refs,target=truth()
    prior=read(EXP/"measurements/book-regions-v1.json")
    baseline=read(EXP/"measurements/book-crops-v2.json")
    require(prior["seal"]==sha(ranking.PRIOR/"complete.json"),"source score is not pinned")
    by_crop=ranking.attach(old,cut)
    lookup={w["uid"]:w for w in old+cut}
    require(len(lookup)==len(old)+len(cut),"word ID collision")
    graph=overlap_graph(refs,old+cut)
    details={}
    summaries={}
    for group,frames in groups.items():
        order={r["id"]:r["ranks"] for r in ranks if r["group"]==group}
        res,decisions=grade_group(group,frames,plan,old,by_crop,graph,refs,target,lookup,order,prior)
        for base in ranking.BASES:
            control=res["totals"][base+"/all/keep"]
            require(all(control[k]==v for k,v in baseline["words"][base]["total"].items() if k!="total"),
                    "full-frame reference score drift")
        details[group]=decisions
        summaries[group]=res
        print(group,[(k,res["totals"][k]["word1"],res["totals"][k]["transcribed"])
                     for k in ("en3/item/prefer","cut/all","cut/item","cut/item10","pool/en3/item")],flush=True)
    stem="clean-" if clean else ""
    out=HERE/(stem+"details.json.gz")
    zipdata(out,packed(details),create)
    report=dict(groups=summaries,rank_seal=seal,details=sha(out),code=sha(__file__),
                sources={str(p.relative_to(EXP).as_posix()):sha(p) for p in
                         (MEDIA/"credits.jsonl",MEDIA/"words.jsonl",MEDIA/"truth.jsonl",MEDIA/"score.py",
                          EXP/"measurements/book-regions-v1.json",EXP/"measurements/book-crops-v2.json")})
    keep(HERE/(stem+"summary.json"),(json.dumps(report,sort_keys=True,indent=2)+"\n").encode(),create)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    cli.add_argument("--clean",action="store_true")
    opt=cli.parse_args()
    execute(opt.save,opt.clean)
