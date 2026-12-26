"""Run new E5/SigLIP embeddings on published deadline inputs, away from the original ledger."""
import argparse
from collections import Counter
from functools import lru_cache
import gzip
import json
import os
from pathlib import Path
import re
from unittest.mock import patch

import cut_metrics as cm
import cut_view
from restore import ROOT,fetch,sha,require

META=cm.EX/"encoder_assets.json"
PIN="3c87200400a2c847f5b2b44fbc540a34728e68a3db88d5d2e826fce17d85c3e0"
REPOS=("intfloat/multilingual-e5-small","google/siglip-base-patch16-224")
DEST=ROOT/".local/deadline-repeats"


def metadata():
    require(sha(META)==PIN,"the registered encoder manifest changed")
    data=json.loads(META.read_bytes())
    require(tuple(m["repo"]for m in data)==REPOS,"unexpected model")
    return data


def assets(offline):
    seen=set()
    size=0
    for m in metadata():
        repo,revision=m["repo"],m["revision"]
        folder=ROOT/".local/weights/016"/repo
        for ref in m["files"]:
            p=ROOT/ref["path"]
            require(p.parent==folder and p==p.resolve() and p not in seen and
                    re.fullmatch(r"[a-zA-Z0-9_.-]+",p.name),"wrong or redirected model path")
            fetch(f"https://huggingface.co/{repo}/resolve/{revision}/{p.name}",p,ref["size"],ref["sha256"],offline)
            seen.add(p)
            size+=ref["size"]
        require({p for p in folder.iterdir()if p.is_file()}<=(seen|{folder/".gitignore"}),
                "additional files in "+str(folder))
        print(repo,revision,len(m["files"]),"checked",flush=True)
    require(len(seen)==15 and size==1309168227,"incomplete model set")


def targets(names):
    rows={}
    for job in cm.plan():
        for v in ("causal","control") if job["quarter"]!=4 else ("causal",):
            report,_=cm.case(job["clip"],job["quarter"],v)
            require(report.name not in rows,"duplicate trial")
            rows[report.name]=(job,v)
    require(len(rows)==98,"original grid changed")
    result={}
    for t in names:
        found={k:row for k,row in rows.items() if t in (k,"all",row[0]["dataset"],row[0]["clip"])}
        require(found and not result.keys()&found.keys(),"unknown or repeated selection "+t)
        result.update(found)
    return result


def new_root(label):
    require(re.fullmatch(r"trial[0-9]{2,6}",label),"use a trial ID such as trial01")
    ptr=DEST/label
    require(ptr==ptr.resolve() and ptr.is_relative_to(ROOT) and not ptr.is_symlink(),"redirected trial")
    return ptr


def prepared(job,v):
    path,_=cm.case(job["clip"],job["quarter"],v)
    cm.load(job,v)
    cfg=json.loads((path/"registry.json").read_bytes())
    require(cfg["models"]==metadata() and cfg["cpu"] and cfg["split"]=="development"and
            cfg["batch"]==12,"invalid execution settings")
    for k,h in cfg["code"].items():
        p=ROOT/k
        require(p==p.resolve()and p.is_relative_to(ROOT/"experiments")and sha(p)==h,"modified code "+k)
    records=list(cm.data.stream(path/"observations.jsonl.gz"))
    parts=list(cm.data.stream(path/"groups.jsonl.gz"))
    plan=json.loads(gzip.decompress((path/"plan.json.gz").read_bytes()))
    # The on-disk JSON sorts keys. Match candidates.encoder_input before
    # dispatching so that e5, text and pixels run in the registered order.
    kinds=("e5","captions","images")
    require(set(plan["inputs"])==set(kinds),"unknown encoder input kind")
    plan["inputs"]={k:plan["inputs"][k]for k in kinds}
    provenance=cfg["provenance"]
    frames=provenance["frames"]
    chosen={job["frames"][f]["id"]:f for f in job[v]}
    # The older prefix-v1 registry also lists later metadata. Only selected
    # frames may reach the actual encoder, including its cached crop lookup.
    for key,f in chosen.items():
        r=job["frames"][f]
        p=cut_view.photo_path(f,r)
        q=frames[key]
        require(q["id"]==key and q["frame_id"]==f and q["t_ms"]==r["t_ms"]<=job["at_ms"]and
                p==ROOT/q["path"] and sha(p)==q["sha256"]==r["sha256"],"different image "+key)
    require(all(r["id"]in chosen and r["image_sha256"]==frames[r["id"]]["sha256"]
                for r in plan["inputs"]["images"])and
            all(r["frame_id"]in job[v]for r in records),"wrong cutoff")
    source={**provenance,"frames":{k:frames[k]for k in chosen}}
    return source,records,parts,plan,cfg


def public_rank(job,v,rank):
    path,_=cm.case(job["clip"],job["quarter"],v)
    with patch.multiple(rank,REPORTS=path.parent,LOCAL=path.parent.parent/".local"):
        return rank.replay(path.name)


def compare(path,fresh,rank):
    """Preserve raw numerical drift, whole-order differences and top changes separately."""
    with rank.np.load(path/"vectors.npz",allow_pickle=False) as a, \
         rank.np.load(fresh/"vectors.npz",allow_pickle=False) as b:
        vectors={}
        for kind in rank.ENCODERS:
            require(a[kind].shape==b[kind].shape,"embedding dimensions differ")
            delta=rank.np.abs(a[kind]-b[kind])
            vectors[kind]=dict(rows=len(delta),width=delta.shape[1],
                changed_rows=int(rank.np.any(delta!=0,axis=1).sum()),max_abs=float(delta.max(initial=0)))
    fields=("id","condition","level")
    before,after=[cm.unique(rank.rows_from(folder/"ranks.jsonl.gz"),*fields) for folder in (path,fresh)]
    require(before.keys()==after.keys()and len(before)==40,"different evaluation units")
    results=[]
    for key,a in sorted(before.items()):
        b=after[key]
        require(a["pool"]==b["pool"] and a["at_ms"]==b["at_ms"],"changed pool or deadline")
        for method in cm.METHODS:
            lt,rt=a["method"][method],b["method"][method]
            results.append(dict(zip(fields,key),method=method,
                order_same=a["orders"][method]==b["orders"][method],
                top_same=lt["top"]==rt["top"],old_event=lt.get("event"),new_event=rt.get("event"),
                old_tie=lt["tied"],new_tie=rt["tied"]))
    require(len(results)==160,"wrong ranking count")
    return {"trial":path.name,"vectors":vectors,"top_equal":sum(t["top_same"]for t in results),
            "order_equal":sum(t["order_same"]for t in results),"total":len(results),"details":results}


def run(label,selection,check_only):
    import cut_replay
    rank=cut_replay.rt.rank
    root=new_root(label)
    counts=Counter()
    loader=rank.enc.init_models

    @lru_cache(maxsize=2)
    def load_model(name):
        require(name in REPOS,"unknown retrieval model")
        counts[name]+=1
        return loader(name)

    enc=rank.enc
    if not check_only:
        assets(True)
    require(os.environ.get("CUDA_VISIBLE_DEVICES")=="","CPU only")
    for name,(job,v)in selection.items():
        path,_=cm.case(job["clip"],job["quarter"],v)
        src=prepared(job,v)
        old=public_rank(job,v,rank)
        cfg=src[-1]
        require(old[0]==cfg and rank.digest(src[1])==cfg["evidence"] and rank.digest(src[2])==cfg["groups"]and
                rank.digest(src[3])==cfg["plan"],"different requests")

        def supply(args):
            require(args==cfg["args"],"changed experiment arguments")
            return src

        with patch.multiple(rank,REPORTS=root/"reports",LOCAL=root,prepared=supply), \
             patch.object(enc,"init_models",load_model):
            fresh,folder=rank.address(name)
            for location in (root,fresh,folder):
                require(location.resolve()==location and not location.is_symlink(),"redirected repeat")
            require(fresh!=path and fresh.is_relative_to(root) and folder.is_relative_to(root),"unsafe destination")
            if not check_only and not (fresh/"receipt.json").exists():
                require(not fresh.exists() and not folder.exists(),"use a fresh trial number after interruption")
                rank.build(name,cfg["args"])
            rank.replay(name,original=True)
            result=compare(path,fresh,rank)
            dest=fresh/"comparison.json"
            if check_only:
                require(rank.read(dest)==result,"comparison not reproduced")
            else:
                rank.frozen(dest,result)
            print(name,result["vectors"],"same orders",result["order_equal"],"same top",result["top_equal"],
                  "of",result["total"],flush=True)
    require(all(n==1 for n in counts.values()),"redundant model loading")
    print("actual encoder initializations",dict(counts),"cache hits",load_model.cache_info().hits,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("assets").add_argument("--verify",action="store_true",help="offline check only")
    for command in ("inputs","run","check"):
        p=sub.add_parser(command)
        if command!="inputs":
            p.add_argument("trial",help="fresh trial number, e.g. trial01")
        p.add_argument("targets",nargs="+",help="registered run names, clip IDs, tum, ego or all")
    args=parser.parse_args()
    if args.action=="assets":
        assets(args.verify)
    elif args.action=="inputs":
        for name,(job,variant)in targets(args.targets).items():
            source,_,_,plan,_=prepared(job,variant)
            print(name,len(source["frames"]),"frames",len(plan["inputs"]["images"]),"crop requests")
    else:
        run(args.trial,targets(args.targets),args.action=="check")


if __name__=="__main__":
    main()
