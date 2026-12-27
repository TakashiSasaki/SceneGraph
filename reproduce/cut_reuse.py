"""Audit repeated encoder requests and replay a hypothetical within-clip cache."""
import argparse
import gzip
import json
import hashlib
from collections import Counter

import cut_metrics as cm
from tum_lookup import check,sha,tsv,write_or_verify
from cut_replay import rt

rank=rt.rank

KINDS={"e5":384,"captions":768,"images":768}


def token(record):
    return hashlib.sha256(json.dumps(record,ensure_ascii=False,sort_keys=True,
                                     separators=(",",":"),allow_nan=False).encode()).hexdigest()


def compare(job,path,variant,definition,cached,actual):
    """Recompute the original scores first, then change just the repeated vectors."""
    groups=rank.rows_from(path/"groups.jsonl.gz")
    baseline=rank.rows_from(path/"ranks.jsonl.gz")
    check(rank.packed(rank.rerank(groups,definition,actual))==rank.packed(baseline),
          "baseline scores differ from those in the report")
    check(len(baseline)==40,"wrong task count")
    for before,after in zip(baseline,rank.rerank(groups,definition,cached),strict=True):
        columns=("condition","clip","level","id","pool","at_ms")
        check(all(before[k]==after[k] for k in columns) and before["at_ms"]==job["at_ms"] and
              before["clip"]==job["clip"],"pool changed")
        for method in cm.METHODS:
            a,b=before["method"][method],after["method"][method]
            order=before["orders"][method]
            new=after["orders"][method]
            check(sorted(order)==sorted(new) and (method!="lexical" or order==new),"candidates changed")
            diff=[i+1 for i,(x,y) in enumerate(zip(order,new,strict=True)) if x!=y]
            scores=int(method!="lexical" and before[method]!=after[method])
            yield dict(dataset=job["dataset"],clip=job["clip"],quarter=job["quarter"],variant=variant,
                at_ms=before["at_ms"],trial=path.name,condition=before["condition"],level=before["level"],
                question=before["id"],ranker=method,candidates=len(order),changed_scores=scores,
                changed_order=int(bool(diff)),first_difference=diff[0] if diff else "-",
                changed_top=int(a["top"]!=b["top"]),changed_ties=int(a["tied"]!=b["tied"]),
                original=a.get("event","-"),simulated=b.get("event","-"),pool_sha256=before["pool"])


def scan(names=None):
    """Use the fixed schedule order, not the time at which the jobs ran."""
    import numpy as np
    models=json.loads((cm.EX/"encoder_assets.json").read_bytes())
    groups={}
    summary=[]
    matches=[]
    outcome=[]
    current={}
    check(KINDS==rank.ENCODERS and rank.enc.BATCH==12,"encoder contract")
    for job in cm.plan():
        cid,cut=job["clip"],job["quarter"]
        if names and cid not in names:
            continue
        check(current.get(cid,0)==cut-1,"schedule order changed")
        current[cid]=cut
        frames={v["id"]:v for k,v in job["frames"].items() if k in job["causal"]|job["control"]}
        for v in ("causal","control") if cut!=4 else ("causal",):
            path,_=cm.case(cid,cut,v)
            receipt=json.loads((path/"receipt.json").read_bytes())
            check(receipt["name"]==path.name,"wrong recording")
            for fname in ("plan.json.gz","vectors.npz","registry.json","ranks.jsonl.gz","groups.jsonl.gz"):
                check(sha((path/fname).read_bytes())==receipt["files"][fname],"modified trial file")
            cfg=json.loads((path/"registry.json").read_bytes())
            definition=json.loads(gzip.decompress((path/"plan.json.gz").read_bytes()))
            check(rank.digest(definition)==cfg["plan"] and rank.digest(cfg)==receipt["config_sha256"],
                  "wrong plan")
            plan=definition["inputs"]
            actual={}
            cached={}
            check(cfg["models"]==models and cfg["batch"]==12 and set(plan)==KINDS.keys(),"encoder mismatch")
            with np.load(path/"vectors.npz",allow_pickle=False)as data:
                check(set(data)==set(KINDS),"different vector set")
                for kind,width in KINDS.items():
                    items=plan[kind]
                    vectors=data[kind]
                    check(vectors.shape==(len(items),width)and vectors.dtype==np.float32 and np.isfinite(vectors).all(),
                          "wrong vector shape")
                    digests=[token(t)for t in items]
                    check(len(set(digests))==len(digests)==cfg["inputs"][kind],"duplicate within one call list")
                    hashes=[token(digests[i:i+12])for i in range(0,len(items),12)]
                    info=Counter()
                    largest=0.
                    actual[kind]=vectors
                    cached[kind]=vectors.copy()
                    for i,(key,value)in enumerate(zip(digests,vectors,strict=True)):
                        if kind=="images":
                            r=items[i]
                            f=frames[r["id"]]
                            check(f["frame_id"]in job[v] and f["sha256"]==r["image_sha256"] and
                                  f["t_ms"]<=job["at_ms"] and set(r)=={"id","bbox","image_sha256"},"foreign crop")
                        else:
                            check(type(items[i]) is str,"wrong string input")
                        pointer=cid,kind,key
                        batch=hashes[i//12]
                        if pointer not in groups:
                            groups[pointer]=(path.name,i,batch,value.copy())
                            continue
                        original,offset,first_batch,vec=groups[pointer]
                        delta=float(np.max(np.abs(vec-value)))
                        cached[kind][i]=vec
                        info["repeated"]+=1
                        info["same_batch"]+=int(batch==first_batch)
                        info["bitwise"]+=int(vec.tobytes()==value.tobytes())
                        info["identical"]+=int(delta==0)
                        info["same_batch_change"]+=int(batch==first_batch and delta!=0)
                        largest=max(largest,delta)
                        matches.append(dict(clip=cid,kind=kind,request_sha256=key,first_trial=original,
                            first_index=offset,trial=path.name,index=i,batch_equal=int(batch==first_batch),
                            equal=int(delta==0),max_abs=delta))
                    summary.append(dict(dataset=job["dataset"],clip=cid,trial=path.name,quarter=cut,variant=v,
                        kind=kind,requests=len(digests),new_keys=len(digests)-info["repeated"],
                        repeated=info["repeated"],same_batch=info["same_batch"],same_batch_change=info["same_batch_change"],
                        bitwise=info["bitwise"],equal=info["identical"],different=info["repeated"]-info["identical"],
                        max_abs=largest))
            outcome.extend(compare(job,path,v,definition,cached,actual))
        if cut==4:
            print(cid,"verified 7 trials",flush=True)
    n=len(names)if names else 14
    check(len(summary)==21*n and len(matches)==sum(x["repeated"]for x in summary) and
          sum(x["new_keys"]for x in summary)==len(groups),"job coverage")
    check(len(outcome)==len(cm.unique(outcome,"trial","condition","level","question","ranker"))==n*7*160,
          "incomplete replacement experiment")
    return summary,matches,outcome


def group(rows):
    for ds in ("all","tum","ego"):
        for kind in KINDS:
            group=[x for x in rows if x["kind"]==kind and ds in ("all",x["dataset"])]
            if not group:
                continue
            out=dict(dataset=ds,kind=kind,clips=len({r["clip"]for r in group}),jobs=len(group))
            for field in ("requests","new_keys","repeated","same_batch","same_batch_change","bitwise","equal","different"):
                out[field]=sum(r[field] for r in group)
            out.update(max_abs=max(r["max_abs"]for r in group))
            yield out


def effects(rows):
    for ds in ("all","tum","ego"):
        for ranker in cm.METHODS:
            selection=[x for x in rows if x["ranker"]==ranker and ds in ("all",x["dataset"])]
            if not selection:
                continue
            out=dict(dataset=ds,ranker=ranker,clips=len({r["clip"] for r in selection}),rows=len(selection))
            for field in ("changed_scores","changed_order","changed_top","changed_ties"):
                out[field]=sum(r[field] for r in selection)
            yield out


def prefixes(rows):
    """Report order changes separately from how many results a search actually has."""
    for ds in ("all","tum","ego"):
        for ranker in cm.METHODS:
            chosen=[r for r in rows if r["ranker"]==ranker and ds in ("all",r["dataset"])]
            if not chosen:
                continue
            changed=[]
            counts=Counter()
            for r in chosen:
                count=r["candidates"]
                first=r["first_difference"]
                check(type(count) is int and count>=0 and (first=="-" or type(first) is int and 1<=first<count),
                      "rank outside candidate list")
                check((first!="-")==bool(r["changed_order"]) and (first==1)==bool(r["changed_top"]),
                      "inconsistent order change")
                counts["empty" if count==0 else "one_two" if count<3 else "three_plus"]+=1
                if first!="-":
                    changed.append(first)
            yield dict(dataset=ds,ranker=ranker,clips=len({r["clip"]for r in chosen}),rows=len(chosen),
                       empty=counts["empty"],one_two=counts["one_two"],three_plus=counts["three_plus"],
                       changed_order=len(changed),first_difference=min(changed,default="-"),
                       **{"changed_top"+str(k):sum(t<=k for t in changed)for k in (1,3,5,10)})


def tables():
    summary,matches,outcome=scan()
    return {"reuse.tsv":tsv(list(group(summary))),"reuse-by-trial.tsv":tsv(summary),"matches.tsv.gz":tsv(matches),
            "reuse-prefix.tsv":tsv(list(prefixes(outcome))),
            "reuse-effects.tsv":tsv(list(effects(outcome))),"reuse-orders.tsv.gz":tsv(outcome)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument("--first",action="store_true")
    g.add_argument("--clip")
    p.add_argument("--save",action="store_true")
    o=p.parse_args()
    if o.first or o.clip:
        check(not o.save,"partial tables are diagnostic only")
        data,pairs,results=scan(cm.FIRST if o.first else [o.clip])
        print(tsv(list(group(data))).decode())
        print(tsv(list(effects(results))).decode())
    else:
        write_or_verify(cm.DEST,tables(),o.save)
