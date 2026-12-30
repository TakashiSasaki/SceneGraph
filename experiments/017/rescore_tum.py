"""Recalculate E5 and SigLIP dot products from the saved float32 embeddings.

Only rank.zip and the small Git records are needed. Compare stored scores
within a stated tolerance and report exact float32 and ordering agreement.
No new inference, external weights, source videos or Kaggle account required.
"""
import argparse
from collections import Counter
from contextlib import ExitStack
import gzip
import io
import json
from pathlib import Path

import numpy as np

from inspect_tum import Archive, packed
from verify import HERE, check, read, sha, verify

ATOL=1e-6


def validate_vectors(plan,vectors):
    dims={"e5":384,"images":768,"captions":768}
    check(set(dims)==set(vectors)==set(plan["inputs"]),"encoder names")
    for key,size in dims.items():
        mat=vectors[key]
        check(mat.shape==(len(plan["inputs"][key]),size) and mat.dtype==np.float32 and
              np.isfinite(mat).all() and np.allclose(np.linalg.norm(mat,axis=1),1,atol=1e-4),
              "invalid vectors for "+key)


def scores(group,plan,vectors):
    """Preserve the original per-vector float32 dot product and I4 average."""
    info=group["info"]
    candidates=group["regions"]
    check(sha(packed(candidates))==info["pool_sha256"],"candidate pool")
    images=vectors["images"]
    pairs=[plan["refs"][sha(packed(r))] for r in candidates]
    for q in group["queries"]:
        key=info["condition"],info["clip"],q["id"],q["level"]
        qi=plan["queries"][q["target"]]
        tx,im=[],[]
        check(q["level"] in ("I2","I4"),"query level")
        for r,(a,b) in zip(candidates,pairs,strict=True):
            text=vectors["e5"][plan["docs"][r[q["level"]]]]
            crop=images[a] if q["level"]=="I2" else (images[a]+images[b])/2.
            tx.append(float(text@vectors["e5"][qi]))
            im.append(float(crop@vectors["captions"][qi]))
        yield key,info["pool_sha256"],q,{"e5":tx,"siglip":im}


def order(values):
    return sorted(range(len(values)),key=lambda i:(-values[i],i))


def combine(n,orders):
    result=[0.]*n
    for ids in orders:
        for rank,i in enumerate(ids,1):
            result[i]+=1/(60+rank)
    return result


def replay(groups,records,plan,vectors):
    validate_vectors(plan,vectors)
    results=iter(records)
    empty=object()
    seen=set()
    totals=Counter()
    delta={"e5":0.,"siglip":0.}
    for group in groups:
        for key,pool,q,computed in scores(group,plan,vectors):
            r=next(results,empty)
            check(r is not empty and (r["condition"],r["clip"],r["id"],r["level"])==key
                  and key not in seen and r["pool"]==pool and all(r[k]==v for k,v in q.items()),
                  "misaligned rank rows")
            seen.add(key)
            n=len(computed["e5"])
            check(len(set(q["lexical"]))==len(q["lexical"]) and set(q["lexical"])<=set(range(n))
                  and q["lexical"]==r["orders"]["lexical"],"literal ranking")
            totals["queries"]+=1
            totals["nonempty"]+=int(n>0)
            totals["candidates"]+=n
            orders=[q["lexical"]]
            for k,values in computed.items():
                check(len(r[k])==n and r["orders"][k]==order(r[k]),"recorded score order")
                diffs=[abs(a-b) for a,b in zip(values,r[k],strict=True)]
                check(all(d<=ATOL for d in diffs),"score mismatch "+k+" "+str(key))
                delta[k]=max(delta[k],max(diffs,default=0.))
                totals[k+"_exact_values"]+=sum(d==0. for d in diffs)
                orders.append(order(values))
                totals[k+"_order"]+=int(orders[-1]==r["orders"][k])
            expected=combine(n,[r["orders"][k] for k in ("lexical","e5","siglip")])
            check(expected==r["fusion"] and order(expected)==r["orders"]["fusion"],"saved fusion")
            totals["fusion_order"]+=int(order(combine(n,orders))==r["orders"]["fusion"])
    check(len(seen)>0 and next(results,empty) is empty,"extra rank rows")
    return dict(totals=totals,max_abs_difference=delta,absolute_tolerance=ATOL)


def rescore(folder,archives):
    check(verify(folder)=="verified","rank not verified")
    out=read(folder/"result.json")["outputs"]
    with ExitStack() as stack:
        z=Archive(archives,"rank",out["files"]["rank.zip"],stack)
        meta=z.json("registry.json")
        check(sha(packed(meta))==out["rank"]["config_sha256"],"registry")
        plan=json.loads(gzip.decompress(z.data("plan.json.gz")))
        check(sha(packed(plan))==meta["plan"],"vector references")
        with np.load(io.BytesIO(z.data("vectors.npz")),allow_pickle=False) as data:
            matrices=dict(data)
        summary=replay(z.rows("groups.jsonl.gz",meta["groups"]),z.rows("ranks.jsonl.gz"),plan,matrices)
        check(summary["totals"]["queries"]==out["rank"]["rows"]==1920,"rank count")
        return summary


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",required=True)
    p.add_argument("--archives",type=Path,required=True)
    args=p.parse_args()
    print(json.dumps(rescore(HERE/"records"/args.run,args.archives),indent=2))
