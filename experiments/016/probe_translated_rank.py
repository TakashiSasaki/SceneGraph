"""Freeze and verify the search ranks before loading the proposal for each prompt."""
import argparse
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np
from probe_segments import setup, SOURCE, p
import probe_translate as t

BASES=["siglip_ja","siglip_en"]


def checked(folder):
    # The translation stage is complete. Do not open a live Journal here.
    cfg=t.read(folder/"manifest.json")
    if cfg["config"].get("answer_limit")==512:
        import probe_long
        probe_long.configure()
    fingerprint=t.config(cfg["config"]["weights"])
    if cfg["config"]!=fingerprint or cfg["config_sha256"]!=t.digest(fingerprint):
        raise ValueError("translation inputs changed")
    arts={a["artifact_id"]:a for a in t.stream_rows(folder/"artifacts.jsonl")}
    tasks={x["task_id"]:x for x in t.stream_rows(folder/"tasks.jsonl")}
    staged=list(t.stream_rows(folder/"translations.jsonl"))
    if len(staged)!=len(tasks) or len(tasks)!=288:
        raise ValueError("not complete")
    known={t.tag(m,c):(m,c) for m in t.MODELS for c in t.cases()}
    for r in staged:
        key=r["task_id"]
        m,item=known.pop(key)
        task=tasks[key]
        if (task["state"]!="finished" or task["request_sha256"]!=t.digest([cfg["config_sha256"],t.spec(m,item)])
                or task["outcome"]!=r["outcome"] or r["query_id"]!=item["query_id"]
                or r["form"]!=item["form"] or r["method"]!=m+"-"+item["mode"]):
            raise ValueError("translation mismatch")
        for aid in task["output_artifact_ids"]:
            a=arts[aid]
            if t.sha(folder/a["path"])!=a["sha256"]:
                raise ValueError("changed artifact")
        source=arts[task["response_artifact_id"]]["path"]
        response=t.read(folder/source)["result"]
        if r["response"]!=source or r["english"]!=(response["translation"] if task["outcome"]=="ok" else None):
            raise ValueError("translation content changed")
    return staged


def rank_all(items,keys,path):
    vectors=np.load(path/"translations.npy",allow_pickle=False)
    images=np.load(SOURCE/"images.npy",allow_pickle=False)
    if len(vectors)!=sum(r["english"] is not None for r in items) or not np.isfinite(vectors).all():
        raise ValueError("unexpected number of vectors or values")
    vi=iter(vectors)
    for r in items:
        scored=dict(zip(keys,(images@next(vi)).tolist(),strict=True)) if r["english"] is not None else {}
        order=p.ordered(scored)
        yield dict(query_id=r["query_id"],form=r["form"],method=r["method"],order=order,
                   scores=[scored[k] for k in order])


def fingerprint(folder):
    return dict(code=p.digest(Path(__file__)),parent=p.digest(SOURCE/"complete.json"),
                translations=p.digest(folder/"translations.jsonl"),run=folder.name,
                context="Exploratory automatic English queries with saved SigLIP images, no gold in translation")


def infer(folder,path):
    _,keys=setup()
    items=checked(folder)
    p.check_weights()
    sys.path.insert(0,str(p.EXP/".local/encoder"))
    import torch
    torch.set_num_threads(2)
    torch.manual_seed(p.SEED)
    path.mkdir(parents=True,exist_ok=False)
    p.create(path/"manifest.json",dict(**fingerprint(folder),started=p.now()))
    timing={}
    _,counts=p.encode(path,p.SIGLIP,{"translations":[r["english"] for r in items if r["english"] is not None]}, {},timing)
    p.create(path/"tokens.json",counts)
    p.create(path/"ranking.json",list(rank_all(items,keys,path)))
    p.create(path/"complete.json",dict(outputs={k.name:p.digest(k) for k in sorted(path.iterdir())},
                                       finished=p.now(),timing=timing))


def score(folder,path):
    _,keys=setup()
    items=checked(folder)
    seal=p.load(path/"complete.json")
    p.require(set(seal["outputs"])=={"ranking.json","manifest.json","tokens.json","translations.npy"},"output missing")
    for k,d in seal["outputs"].items():
        p.require(p.digest(path/k)==d,"output changed")
    saved=p.load(path/"manifest.json")
    p.require(all(saved[k]==v for k,v in fingerprint(folder).items()),"source changed")
    ranks=list(rank_all(items,keys,path))
    p.require(ranks==p.load(path/"ranking.json"),"different ranking")
    import score as scoring
    prior,original=scoring.verify_ranking(SOURCE)
    p.require(original==keys,"media mismatch")
    frames,answers=scoring.references(keys)
    groups=defaultdict(list)
    for r in ranks+[r for r in prior if r["method"] in BASES]:
        groups[r["form"]+"/"+r["method"]].append(scoring.measure(r,frames,answers[r["query_id"]]))
    stats={k:scoring.summarize(v) for k,v in groups.items()}
    comparisons={k:{b:scoring.paired(groups[k.split("/")[0]+"/"+b],v) for b in BASES} for k,v in groups.items()}
    tokens=p.load(path/"tokens.json")["translations"]
    result=dict(**fingerprint(folder),seal=p.digest(path/"complete.json"),summary=stats,paired=comparisons,
                translated=len(tokens),truncated=sum(q["truncated"] for q in tokens))
    out=p.EXP/"measurements"/(path.name+".json")
    if out.exists():
        p.require(p.load(out)==result,"existing score changed")
    else:
        p.create(out,result)
    print("translated, truncated",len(tokens),result["truncated"])
    for k,v in sorted(stats.items()):
        print(k,v["n"],v["abstain"],v["frame"]["top1"],v["frame"]["top3"],v["clip"]["top1"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["infer","score"])
    parser.add_argument("source")
    parser.add_argument("run")
    args=parser.parse_args()
    p.run_folder(args.source)
    (infer if args.action=="infer" else score)(t.HERE/"runs"/args.source,p.run_folder(args.run))
