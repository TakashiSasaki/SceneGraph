"""Global search across YCB-V excerpts without a recording hint or an order across clocks."""
import argparse
from collections import Counter,defaultdict
import gzip
import json
from pathlib import Path
import household_select as filters
from household_rank import (HERE,read,require,digest,sha,packed,preserve,stream_rows,
                            METHODS,LEVELS,order,hs,SPLITS)


def pool(files,folder,regions):
    indexed=defaultdict(dict)
    for v in files.values():
        f=folder/v["path"]
        require(sha(f)==v["sha256"],"different input")
        with gzip.open(f) as rows:
            for row in map(json.loads,rows):
                k=v["condition"],row["level"],row["alternate"],row["query"]
                for i,lex,tx,ph,_ in row["scores"]:
                    require(i not in indexed[k] and regions[i]["condition"]==v["condition"]
                            and regions[i]["clip"]==v["clip"],"wrong cohort")
                    indexed[k][i]=(lex,tx,ph)
                indexed[k]  # keep empty sets
    return indexed


def draft(condition,level,alias,indexed,regions):
    ids=[i for i,n in enumerate(regions) if n["condition"]==condition]
    allqueries=range(1,22)
    scores={q:indexed[condition,level,alias,q] for q in allqueries}
    require(all(set(t)==set(ids) for t in scores.values()),"missing region")
    votes={i:tuple(filters.winner({q:scores[q][i][j] for q in allqueries}) for j in [1,2]) for i in ids}
    for q in allqueries:
        lex,tx,ph=({i:scores[q][i][j] for i in ids} for j in range(3))
        rankings,_=order(ids,lex,tx,ph,regions)
        for g in filters.GATES:
            chosen={i for i in ids if filters.keep(g,lex[i],votes[i][1]==q,votes[i][0]==q)}
            # Original lexical is kept as a control. Other gates follow score computation.
            for method in ("siglip","fusion","e5","lexical"):
                if method in ("e5","lexical") and g!="any":
                    continue
                selected=[i for i in rankings[method] if i in chosen]
                leading={}
                latest={}
                for i in selected:
                    clip=regions[i]["clip"]
                    leading.setdefault(clip,i)
                    if clip not in latest or regions[i]["t"]>regions[latest[clip]]["t"]:
                        latest[clip]=i
                yield dict(condition=condition,level=level,alias=alias,q=q,gate=g,method=method,
                           order=selected,diverse=list(leading.values()),latest=latest)


def rank(d,split):
    plan=read(d/"frozen.json")
    cfg=read(d/"manifest.json")["config"]
    regions=read(d/"regions.json")
    require(plan["config"]==digest(cfg) and cfg["regions"]==digest(regions)
            and cfg["conditions"]==SPLITS[split] and cfg["code"]["household_rank.py"]==sha(Path(filters.h.__file__))
            and cfg["code"]["rerank.py"]==sha(Path(filters.h.enc.__file__)),"bad config")
    indexed=pool(plan["files"],d,regions)
    rows=[]
    for group,conditions in SPLITS[split].items():
        for c in conditions:
            for level in LEVELS:
                for a in (0,1):
                    rows.extend(draft(group+"/"+c,level,a,indexed,regions))
    require(len(rows)==sum(map(len,SPLITS[split].values()))*2*2*21*18,"row count")
    return regions,rows


def evaluate(r,regions,targets,latest):
    def matched(i):
        x=regions[i]
        return any(hs.overlap(x["bbox"],box)>=.50 for box in targets.get(x["fid"],[]))
    top=r["order"][:3]
    seen=r["diverse"]
    require(len(seen)==len(set(regions[i]["clip"] for i in seen))==len(r["latest"]),"duplicate clip")
    hits=[i for i in seen if matched(i)]
    last=[i for c,i in r["latest"].items() if c in latest and regions[i]["fid"]==latest[c] and matched(i)]
    m=Counter(queried=1,unknown=int(not targets),positive=int(bool(targets)),
              no_reference_offer=int(not targets and bool(top)),all_clips=len(seen),
              outside_clips=sum(c not in latest for c in r["latest"]),target_clips=len(latest),
              offered_clips=sum(c in latest for c in r["latest"]),
              first_per_clip=len(hits),latest_per_clip=len(last))
    if targets:
        m.update(empty=int(not top),top1=int(any(map(matched,top[:1]))),
                 top3=int(any(map(matched,top))),diverse3=int(bool(hits)),
                 top1_clip=int(bool(top) and regions[top[0]]["clip"] in latest),
                 exact_set=int(len(seen)==len(hits)==len(latest)),
                 all_found=int(len(hits)==len(latest)),
                 first_unannotated=int(bool(top) and regions[top[0]]["clip"] not in latest))
    return dict(metrics=m,top=[matched(i) for i in top],matched_clips=hits,matched_latest=last)


def zipped(rows):
    return gzip.compress(b"".join(packed(x)+b"\n" for x in rows),mtime=0)


def run(split,step):
    d=HERE/"runs"/("household-rank-"+split+"-v1")
    dest=HERE/".local"/(d.name+"-global")
    regions,rows=rank(d,split)
    blob=zipped(rows)
    path=dest/"rankings.jsonl.gz"
    receipt=dict(code=sha(Path(__file__)),filters=sha(Path(filters.__file__)),parent=sha(d/"frozen.json"),
                 ranks=digest(blob),rows=len(rows))
    if step=="rank":
        preserve(path,blob)
        preserve(dest/"seal.json",packed(receipt)+b"\n")
        print(receipt)
        return
    require(sha(path)==receipt["ranks"] and read(dest/"seal.json")==receipt,"changed global rankings")
    from household_rank_score import replay
    require(replay(split)[3]==receipt["parent"],"parent replay")
    truth=hs.INPUT.with_name("truth.jsonl")
    targets=defaultdict(lambda:defaultdict(list))
    latest=defaultdict(dict)
    for frame in stream_rows(truth):
        clip=frame["clip_id"]
        for o in frame["objects"]:
            if o["pixels"]>0:
                q,fid=o["obj_id"],frame["frame_id"]
                targets[q][fid].append(o["bbox"])
                latest[q][clip]=max(latest[q].get(clip,""),fid)
    local=read(HERE/"measurements"/(d.name+"-filters.json"))
    require(local["truth"]==sha(truth) and local["seal"]["parent"]==receipt["parent"],"group drift")
    summary=defaultdict(Counter)
    details=[]
    for r in rows:
        x=evaluate(r,regions,targets[r["q"]],latest[r["q"]])
        key="/".join(str(r[k]) for k in ("condition","level","method","alias","gate"))
        summary[key].update(x["metrics"])
        details.append(dict(group=key,q=r["q"],**x))
    for k,m in summary.items():
        require(m["positive"]==10 and m["unknown"]==11 and m["target_clips"]==15 and
                m["top1"]<=m["top3"]<=m["positive"] and m["top1"]<=m["diverse3"] and
                m["all_clips"]==m["offered_clips"]+m["outside_clips"],"totals")
        # RRF over the full pool is allowed to reorder within a clip. SigLIP is not.
        if "/siglip/" in k:
            require(m["first_per_clip"]==local["totals"][k+"/score"]["top1"] and
                    m["latest_per_clip"]==local["totals"][k+"/recent"]["latest"] and
                    m["outside_clips"]==local["totals"][k+"/score"]["unknown_offers"],"SigLIP drift")
    audit=dest/"assessment.jsonl.gz"
    preserve(audit,zipped(details))
    report=dict(scope="No recording hint. Only the eight observed frames per clip. No absence truth.",
                seal=receipt,answers=sha(truth),evidence=sha(audit),scores=summary)
    preserve(HERE/"measurements"/(d.name+"-global.json"),packed(report)+b"\n")
    print(len(rows),len(summary))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("split",choices=SPLITS)
    p.add_argument("step",choices=["rank","score"])
    args=p.parse_args()
    run(args.split,args.step)
