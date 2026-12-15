"""Exploratory query ranking on frozen *public still* candidates without changing recognition.
No evaluation import until the rankings are committed. No aliases from the evaluator.
"""
import os
os.environ["OMP_NUM_THREADS"]="2"
os.environ["MKL_NUM_THREADS"]="2"
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["TOKENIZERS_PARALLELISM"]="false"
os.environ["HF_HUB_OFFLINE"]="1"
os.environ["TRANSFORMERS_OFFLINE"]="1"
os.environ["CUDA_VISIBLE_DEVICES"]=""
from collections import Counter,defaultdict
from pathlib import Path
from io import BytesIO
import argparse
import re
import math
import sys
from time import perf_counter

import numpy as np
from PIL import Image
from frames import HERE,load,lines,digest as file_hash,save
sys.path.insert(0,str(HERE/".local/encoder"))
from bridge import LEXICON,canonical
from history import norm
sys.path.insert(0,str(HERE.parent/"015"))
from sg_log import ROOT,Journal,lock,digest,packed,write,read,utc,stream_rows

METHODS=["lexical","e5","siglip","fusion"]
LEVELS=["I2","I4"]
BATCH=12
REPO=ROOT/".local/weights/016"
META=HERE/"encoder_assets.json"


def rows_for(run,conds):
    folder=HERE/"runs"/run
    data=read(folder/"manifest.json")["config"]
    if data["dataset"]!="public":
        raise ValueError("still ranking only")
    regions=[]
    lookup=defaultdict(list)
    frames={}
    present=set()
    for r in data["sources"]:
        if file_hash(ROOT/r["path"])!=r["sha256"]:
            raise ValueError("image changed")
        frames[r["id"]]=r
    for r in stream_rows(folder/"predictions.jsonl"):
        c=r["condition"]
        if c not in conds:
            continue
        f=frames[r["id"]]
        if r["sha256"]!=f["sha256"] or r["frame_id"]!=f["frame_id"]:
            raise ValueError("bad source")
        if (c,r["id"]) in present:
            raise ValueError("duplicate request")
        present.add((c,r["id"]))
        if r["outcome"]!="ok":
            continue
        resp=read(folder/r["source_ref"])["result"]
        if r["nodes"]!=resp["nodes"] or r["edges"]!=resp["edges"]:
            raise ValueError("wrong response")
        nodes={n["id"]:n for n in r["nodes"]}
        for key,n in nodes.items():
            direct=sorted(set(e["object_id"] for e in r["edges"] if e["subject_id"]==key and
                                    e["predicate"] in ("on","inside","located_in","part_of") and e["object_id"] in nodes))
            name=n["label"]
            args=[name,n.get("color"),n.get("text")]
            text=" ".join(filter(bool,args))
            description=text
            if len(direct)==1:
                description+=". Parent: "+nodes[direct[0]]["label"]
            elif len(direct)>1:
                description+=". Conflicting parents."
            idx=len(regions)
            lookup[c,r["clip_id"]].append(idx)
            regions.append(dict(frame_id=r["frame_id"],id=r["id"],key=key,condition=c,ref=r["source_ref"],
                       image_sha256=f["sha256"],bbox=n["bbox"],label=name,I2=text,I4=description,
                       detector_score=n.get("score"),conflict=len(direct)>1))
    if len(present)!=len(conds)*len(frames):
        raise ValueError("wait for complete snapshot")
    return frames,regions,lookup


def init_models(name):
    import torch
    from transformers import AutoTokenizer,AutoModel,AutoImageProcessor
    torch.set_num_threads(2)
    torch.manual_seed(20261215)
    folder=str(REPO/name)
    tok=AutoTokenizer.from_pretrained(folder,local_files_only=True)
    model=AutoModel.from_pretrained(folder,local_files_only=True).to("cpu").eval()
    if "siglip" in name:
        if tok.eos_token_id != tok.pad_token_id or tok.pad_token_id>=model.config.text_config.vocab_size:
            raise ValueError("unexpected SigLIP padding")
        print("SigLIP effective EOS and pad",tok.eos_token_id,tok.pad_token_id,flush=True)
    image=AutoImageProcessor.from_pretrained(folder,local_files_only=True) if "siglip" in name else None
    return tok,model,image


def vectors(models,kind,items):
    import torch
    tok,model,proc=models
    with torch.inference_mode():
        if kind=="e5":
            x=tok(items,return_tensors="pt",padding=True,max_length=512,truncation=True)
            mask=x["attention_mask"][...,None]
            v=(model(**x).last_hidden_state*mask).sum(1)/mask.sum(1).clamp(min=1)
        elif kind=="captions":
            x=tok(items,return_tensors="pt",padding="max_length",truncation=True,max_length=64)
            if x["input_ids"].max()>=model.config.text_config.vocab_size:
                raise ValueError("invalid tokenizer ID")
            v=model.get_text_features(**{k:v for k,v in x.items() if k in ("input_ids","attention_mask")})
        else:
            x=proc(images=items,return_tensors="pt")
            v=model.get_image_features(**x)
        if hasattr(v,"pooler_output"):
            v=v.pooler_output
        arr=torch.nn.functional.normalize(v.float(),dim=-1).cpu().numpy()
    if not np.isfinite(arr).all() or not np.allclose(np.linalg.norm(arr,axis=1),1,atol=1e-4):
        raise ValueError("bad vectors")
    return arr


def crop(r,frames):
    with Image.open(ROOT/frames[r["id"]]["path"]) as original:
        w,h=original.size
        l,t,a,b=r["bbox"]
        coords=(math.floor(l*w),math.floor(t*h),math.ceil(a*w),math.ceil(b*h))
        return original.crop(coords).convert("RGB")


def dispatch(j,frames,inputs):
    jobs=[]
    for kind,records in inputs.items():
        for start in range(0,len(records),BATCH):
            batch=records[start:start+BATCH]
            tid=f"encode/{kind}/{start}"
            j.plan(tid,kind,"vector",str(start),inputs=[digest(row) for row in batch],
                   meta=dict(size=len(batch)))
            jobs.append((tid,kind,batch))
    result=defaultdict(list)
    models=None
    prior=None
    for tid,kind,batch in jobs:
        name="intfloat/multilingual-e5-small" if kind=="e5" else "google/siglip-base-patch16-224"
        def compute(folder):
            nonlocal models,prior
            if name!=prior:
                models=None
                start=perf_counter()
                models=init_models(name)
                prior=name
                j.append("load",model=name,seconds=perf_counter()-start)
            items=batch if kind!="images" else [crop(r,frames) for r in batch]
            ar=vectors(models,kind,items)
            buf=BytesIO()
            np.save(buf,ar,allow_pickle=False)
            write(folder/"embeddings.npy",buf.getvalue())
            return dict(shape=list(ar.shape),dtype=str(ar.dtype),sha256=digest(buf.getvalue()))
        r=j.execute(tid,dict(items=batch,kind=kind,repo=name),compute)
        if not r:
            raise RuntimeError(j.done[j.tasks[tid]["selected_attempt_id"]]["error"])
        path=next(j.artifacts[a]["path"] for a in j.tasks[tid]["output_artifact_ids"] if
                  j.artifacts[a]["path"].endswith("embeddings.npy"))
        result[kind].append(np.load(j.folder/path,allow_pickle=False))
        if len(result[kind])%20==0:
            print(tid,j.snapshot()["outcomes"],flush=True)
    return {kind:np.concatenate(batches) for kind,batches in result.items()}


def ranks(indices,values):
    return sorted(indices,key=lambda i:(-float(values[i]),i))


def rrf(indices,lists):
    scores=Counter()
    for order in lists:
        for k,i in enumerate(order,1):
            scores[i]+=1/(60+k)
    return ranks(indices,scores),scores


def plan(folder,source,conds):
    frames,regions,lookup=rows_for(source,conds)
    vocab=[r["text"].removesuffix("はどこ") for r in lines(HERE/"queries/public.jsonl")]
    targets=sorted(set(vocab))
    english={k:"a photo of a "+LEXICON[k][0]+"." for k in targets}
    docs=sorted(set("passage: "+r[lev] for lev in LEVELS for r in regions))
    texts=["query: "+word for word in targets]+docs
    unique={}
    indices=[]
    for r in regions:
        items={k:r[k] for k in ("id","image_sha256","bbox")}
        key=digest(items)
        if key not in unique:
            unique[key]=(len(unique),items)
        indices.append(unique[key][0])
    inputs=dict(e5=texts,captions=[english[w] for w in targets],images=[x[1] for x in unique.values()])
    meta=load(META)
    for model in meta:
        for row in model["files"]:
            if file_hash(ROOT/row["path"])!=row["sha256"]:
                raise ValueError("weight changed")
    config=dict(source=source,conditions=conds,levels=LEVELS,methods=METHODS,targets=targets,english=english,
             models=meta,code=file_hash(Path(__file__)),bridge=file_hash(HERE/"bridge.py"),
             source_config=load(HERE/"runs"/source/"manifest.json")["config_sha256"],
             regions=digest(regions),queries=file_hash(HERE/"queries/public.jsonl"),batch=BATCH)
    fp=digest(config)
    p=folder/"manifest.json"
    if not p.exists():
        write(folder/"recipe"/"rerank.py",Path(__file__).read_bytes())
        write(folder/"regions.jsonl",b"".join(packed(r)+b"\n" for r in regions))
        write(p,dict(run_id=folder.name,schema_version=1,split="development",config=config,
                     config_sha256=fp,created=utc()))
    elif load(p)["config_sha256"]!=fp:
        raise ValueError("configuration changed")
    j=Journal(folder,fp)
    questions=list(lines(HERE/"queries/public.jsonl"))
    # Each frame's candidate set remains unchanged between rankers.
    for cond in conds:
        tid=f"search/{cond}"
        j.plan(tid,cond,"ranking","public",inputs=[config["queries"],config["regions"]],
               meta=dict(queries=len(questions),levels=LEVELS,methods=METHODS))
    j.append("checks",event="start",stage="vectors",pid=os.getpid(),argv=sys.argv)
    vv=dispatch(j,frames,inputs)
    tt={s:k for k,s in enumerate(texts)}
    text_scores={lev:vv["e5"][[tt["passage: "+r[lev]] for r in regions]]@vv["e5"][:len(targets)].T for lev in LEVELS}
    visual=vv["images"][indices]@vv["captions"].T
    for cond in conds:
        def compute(out):
            rows=[]
            for q in questions:
                word=q["text"].removesuffix("はどこ")
                qi=targets.index(word)
                ids=lookup[cond,q["segment"]]
                literal=[i for i in ids if canonical(regions[i]["label"])==word]
                for lev in LEVELS:
                    ts=text_scores[lev][:,qi]
                    vs=visual[:,qi]
                    ranking=dict(lexical=literal,e5=ranks(ids,ts),siglip=ranks(ids,vs))
                    ranking["fusion"],s=rrf(ids,ranking.values())
                    rows.append(dict(query_id=q["query_id"],condition=cond,level=lev,order=ranking,
                         scores=[dict(region=i,text=float(ts[i]),photo=float(vs[i]),fusion=float(s[i]))
                                 for i in ids]))
            write(out/"ranks.jsonl",b"".join(packed(row)+b"\n" for row in rows))
            return dict(rows=len(rows),hash=file_hash(out/"ranks.jsonl"))
        inputs=[t["response_artifact_id"] for t in j.tasks.values() if t["stage"]=="vector"]
        j.execute("search/"+cond,dict(condition=cond,vectors=inputs),compute)
    print(j.snapshot())
    j.append("checks",event="end",stage="vectors")
    return j


def evaluate(j):
    # Only import positive boxes after all predictions and rankings are written.
    from measure import QUERY,public_truth
    from evaluate import iou
    expected=defaultdict(list)
    for r in public_truth():
        for fid,box in r["boxes"].items():
            expected[fid,r["name"]].append(box)
    queries={q["query_id"]:q for q in lines(HERE/"queries/public.jsonl")}
    nodes=list(lines(j.folder/"regions.jsonl"))
    output=[]
    summary=defaultdict(Counter)
    for tid,t in j.tasks.items():
        if t["stage"]!="ranking":
            continue
        if not j.result(tid):
            raise ValueError(tid)
        path=next(j.folder/j.artifacts[a]["path"] for a in t["output_artifact_ids"]
                  if j.artifacts[a]["path"].endswith("ranks.jsonl"))
        for row in lines(path):
            q=queries[row["query_id"]]
            fid=q["segment"]+":00000000"
            gt=expected[fid,QUERY[q["text"].removesuffix("はどこ")]]
            if not gt:
                continue
            for method,order in row["order"].items():
                if any(nodes[i]["frame_id"]!=fid or nodes[i]["condition"]!=row["condition"] for i in order):
                    raise ValueError("cross-source retrieval")
                scores=[max(iou(nodes[k]["bbox"],b) for b in gt) for k in order]
                best=next((k+1 for k,v in enumerate(scores) if v>=.5),None)
                key="/".join((row["condition"],row["level"],method))
                summary[key].update(n=1,top1=best==1,top3=best is not None and best<=3,
                                    any=best is not None,abstain=not bool(order))
                output.append(dict(key=key,question=row["query_id"],ious=scores,first_match=best))
    report=dict(run=j.folder.name,config_sha256=j.fingerprint,summary=dict(summary),rows=output,
                caveat="Position on preselected positives only. No assertion of content, identity, absence, or route.")
    path=j.folder/"evaluation.json"
    if path.exists():
        if read(path)!=report:
            raise ValueError("non-reproducible")
    else:
        write(path,report)
    for key,d in summary.items():
        if "/I2/" in key:
            print(key,dict(d))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("source")
    p.add_argument("conditions",nargs="+")
    a=p.parse_args()
    if not all(re.fullmatch("[a-zA-Z0-9_.+-]+",n) and ".." not in n for n in [a.name,a.source,*a.conditions]):
        raise ValueError("invalid name")
    folder=HERE/"runs"/a.name
    with lock(folder/"writer.lock"):
        evaluate(plan(folder,a.source,a.conditions))
