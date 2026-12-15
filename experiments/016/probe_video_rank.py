"""Search the one-hertz index without adding known reference frames. Verify before scoring."""
from collections import defaultdict, Counter
from pathlib import Path
import argparse
from hashlib import sha256
import numpy as np
from probe_segments import setup, SOURCE, p
from probe_video_index import metadata, SOURCE as MEDIA
from protocol import require,load,digest,rows,create

SEED=20261215
MARGINS=[1000,3000]
THIN=[0,3000]
SUMMARY=(1,3,10)
BASE=["siglip_ja","siglip_en"]


def images(src):
    seal=load(src/"complete.json")
    require(seal["manifest"]==digest(src/"manifest.json"),"changed image indexing plan")
    meta=load(src/"manifest.json")
    require(all(meta[k]==v for k,v in metadata().items()),"different code or media")
    expected={r["clip_id"]:r for r in load(MEDIA/"verification.json")["videos"]}
    all_frames,all_vectors=[],[]
    for item in seal["clips"]:
        base=src/item["clip_id"]
        ref=expected.pop(item["clip_id"])
        require(digest(base/"complete.json")==item["sha256"],"changed clip")
        done=load(base/"complete.json")
        require(done["clock"]==ref["pts_sha256"],"timestamp mismatch")
        clock=0
        count=0
        for j,r in enumerate(done["parts"]):
            f=base/r["file"]
            require(f.name==str(j)+".json" and digest(f)==r["sha256"],"changed receipt")
            part=load(f)
            require(digest(f.with_suffix(".npy"))==part["sha256"],"changed features")
            v=np.load(f.with_suffix(".npy"),allow_pickle=False)
            require(v.shape==(len(part["records"]),768) and len(v)==r["count"] and
                    np.allclose(np.linalg.norm(v,axis=1),1,atol=1e-4),"feature shape or norm")
            for x in part["records"]:
                require(x["clip_id"]==item["clip_id"] and x["target_ms"]==clock and
                        x["prev_ms"]<clock<=x["t_ms"],"sampling mismatch")
                clock=(x["t_ms"]//1000+1)*1000
                count+=1
                all_frames.append(x)
            all_vectors.extend(v)
        require(count==item["count"]==done["count"] and clock>ref["last_relative_ms"],"incomplete clip")
    require(not expected and len(all_frames)==seal["total"]==len({r["key"] for r in all_frames}),"coverage")
    return all_frames,np.array(all_vectors)


def translations(path,qs):
    manifest=load(path/"manifest.json")
    files=load(path/"complete.json")["outputs"]
    require(manifest["parent"]==digest(SOURCE/"complete.json") and
            all(digest(path/k)==h for k,h in files.items()),"changed translation vectors")
    src=p.EXP/"runs"/manifest["run"]/"translations.jsonl"
    require(digest(src)==manifest["translations"],"translation mismatch")
    vectors=np.load(path/"translations.npy",allow_pickle=False)
    vi=iter(vectors)
    lookup={(q["query_id"],q["form"]) for q in qs}
    items=rows(src)
    require(len(vectors)==sum(r["english"] is not None for r in items),"vector count mismatch")
    for r in items:
        require((r["query_id"],r["form"]) in lookup,"unknown question")
        yield r["query_id"],r["form"],r["method"],(next(vi) if r["english"] is not None else None)


def prompts(translation,qs):
    for name in BASE:
        a=np.load(SOURCE/(name+".npy"),allow_pickle=False)
        for q,v in zip(qs,a,strict=True):
            yield q["query_id"],q["form"],name,v
    yield from translations(translation,qs)


def thin(order,frames,ms):
    if ms==0:
        return list(order)
    used=defaultdict(list)
    chosen=[]
    for i in order:
        f=frames[i]
        dates=used[f["clip_id"]]
        if all(abs(t-f["t_ms"])>ms for t in dates):
            chosen.append(i)
            dates.append(f["t_ms"])
        if len(chosen)==max(SUMMARY):
            break
    return chosen


def ordering(frames,vectors,translation):
    qs,_=setup()
    seen=set()
    keys=np.array([f["key"] for f in frames])
    for qid,form,method,v in prompts(translation,qs):
        ident=(qid,form,method)
        require(ident not in seen,"duplicate prompt")
        seen.add(ident)
        if v is not None:
            scores=vectors.astype("float64")@v.astype("float64")
            require(np.isfinite(scores).all(),"non-finite score")
            order=np.lexsort((keys,-scores)).tolist()
            values=scores[order].tolist()
        else:
            order,values=[],[]
        yield dict(query_id=qid,form=form,method=method,order=order,scores=values)
    require(len(seen)==len(qs)*6,"missing prompts")


def spec(src,trans):
    return dict(code=digest(Path(__file__)),index=src.name,index_sha256=digest(src/"complete.json"),
        translation=trans.name,translation_sha256=digest(trans/"complete.json"),
        source_sha256=digest(SOURCE/"complete.json"),margins=MARGINS,top=list(SUMMARY),thin=THIN,
        scope="Time proximity to one AI-proposed reference only. No relevance or physical truth claim.")


def rank(src,trans,path):
    frames,vectors=images(src)
    path.mkdir(parents=True,exist_ok=False)
    create(path/"spec.json",spec(src,trans))
    create(path/"frames.json",frames)
    with (path/"rankings.jsonl").open("xb") as handle:
        for item in ordering(frames,vectors,trans):
            handle.write(p.packed(item))
    create(path/"complete.json",{f.name:digest(f) for f in path.iterdir()})
    print("Indexed",len(frames),"frames")


def hit(info,target,ms):
    return info["clip_id"]==target["clip_id"] and abs(info["t_ms"]-target["t_ms"])<=ms


def measure(row,frames,target):
    order=row["order"]
    ids=list(dict.fromkeys(frames[i]["clip_id"] for i in order))
    out=dict(query_id=row["query_id"],method=row["method"],form=row["form"],clip=target["clip_id"],
             group=target["group_id"],target=target["t_ms"],missing=not order,flags={},top={})
    flags=out["flags"]
    for k in SUMMARY:
        flags["clip@"+str(k)]=target["clip_id"] in ids[:k]
    for dist in THIN:
        top=thin(order,frames,dist)[:max(SUMMARY)]
        out["top"][str(dist)]=top
        for ms in MARGINS:
            for k in SUMMARY:
                flags[f"thin{dist}/within{ms}@{k}"]=any(hit(frames[i],target,ms) for i in top[:k])
    out["rank"]=next((i+1 for i,j in enumerate(order) if hit(frames[j],target,MARGINS[0])),None)
    return out


def aggregate(items):
    summary=dict(n=len(items),missing=sum(r["missing"] for r in items),
                 mrr_1s=sum(1/r["rank"] if r["rank"] else 0. for r in items)/len(items))
    summary.update({k:sum(r["flags"][k] for r in items) for k in items[0]["flags"]})
    return summary

def paired(a,b):
    lookup={r["query_id"]:r for r in b}
    require(len(a)==len(lookup)==36,"pair count")
    data=defaultdict(list)
    for r in a:
        q=lookup[r["query_id"]]
        data[r["group"]].append((r,q))
    require(len(data)==9,"group count")
    draws=np.random.default_rng(SEED).integers(0,len(data),(10000,len(data)))
    result={}
    for k in ["thin0/within1000@1","thin0/within1000@3","thin3000/within1000@3","clip@1"]:
        counts=Counter()
        per_group=[]
        for group in data.values():
            delta=[]
            for r,q in group:
                x,y=r["flags"][k],q["flags"][k]
                counts["both" if x and y else "gain" if y else "loss" if x else "neither"]+=1
                delta.append(int(y)-int(x))
            per_group.append((sum(delta),len(group)))
        samples=np.array(per_group)[draws].sum(axis=1)
        result[k]=dict(cells=counts,delta=(counts["gain"]-counts["loss"])/len(a),
                       ci=np.quantile(samples[:,0]/samples[:,1],[.025,.975]).tolist())
    return result


def score(src,trans,path):
    frames,vectors=images(src)
    checks=load(path/"complete.json")
    require(set(checks)=={"spec.json","frames.json","rankings.jsonl"} and
            all(digest(path/k)==v for k,v in checks.items()),"unsealed result")
    require(load(path/"spec.json")==spec(src,trans) and load(path/"frames.json")==frames,"changed setup")
    saved=rows(path/"rankings.jsonl")
    for actual,expected in zip(saved,ordering(frames,vectors,trans),strict=True):
        require(actual["order"]==expected["order"] and np.allclose(actual["scores"],expected["scores"],
                rtol=1e-10,atol=1e-12) and all(actual[k]==expected[k] for k in ["query_id","form","method"]),
                "different ranking")
    import score as original
    _,keys=setup()
    targets,answers=original.references(keys)
    by_method=defaultdict(list)
    for row in saved:
        target=targets[answers[row["query_id"]]["key"]]
        by_method[row["form"]+"/"+row["method"]].append(measure(row,frames,target))
    coverage={str(ms):sum(any(hit(f,target,ms) for f in frames) for target in targets.values())
              for ms in [0,500,*MARGINS]}
    report=dict(**spec(src,trans),seal=digest(path/"complete.json"),frames=len(frames),coverage=coverage,
                summary={k:aggregate(v) for k,v in by_method.items()},
                pair_vs_direct={k:paired(by_method[k.split("/")[0]+"/siglip_ja"],v) for k,v in by_method.items()})
    for dest,content in [(path/"scores.json",by_method),(p.EXP/"measurements"/(path.name+".json"),report)]:
        if dest.exists():
            require(content==load(dest),"existing report differs")
        else:
            create(dest,content)
    print("Coverage",coverage)
    for k,v in sorted(report["summary"].items()):
        print(k,*(v[f"thin0/within1000@{i}"] for i in SUMMARY),v["thin3000/within1000@3"],v["clip@1"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["rank","score"])
    parser.add_argument("dest")
    parser.add_argument("--index",default="video-index-v1")
    parser.add_argument("--translations",default="translation-rank-v1")
    args=parser.parse_args()
    (score if args.action=="score" else rank)(*(p.run_folder(k) for k in [args.index,args.translations,args.dest]))
