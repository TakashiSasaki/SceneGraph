"""Read-only eligibility checks and an explicit prospective schedule. This never unlocks test inference."""
import argparse
from collections import Counter
from pathlib import Path
import sys
from sg_log import HERE,ROOT,digest,sha,packed,stream_rows,write,read
from catalog import FIXED
from run_core import select
from test_extensions.selection import resolve,outputs,summary,PENDING

GROUPS=("object_on","holding","person_on","wearing")
DATA=HERE/"dataset"
EVAL=DATA/"evaluation"


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def sample(targets):
    require(Counter(t["group"] for t in targets)==Counter({g:15 for g in GROUPS}),"wrong groups")
    rank=lambda i:digest(f"015|20261215|test|{i}".encode())
    return [i for g in GROUPS for i in sorted((t["id"] for t in targets if t["group"]==g),key=rank)[:5]]


def separate(inputs,oldids,hashes):
    ids={r["id"] for r in inputs}
    sha256={r["sha256"] for r in inputs}
    require(len(ids)==len(sha256)==len(inputs)==60,"duplicate test photo")
    require(not ids.intersection(oldids) and not sha256.intersection(hashes),"previously used image")
    return [r["id"] for r in inputs]


def prospective(ids,common):
    choice=dict(mode="pending_review",sample_ids=common,**PENDING)
    extras=resolve(choice,ids,common,"test")
    jobs=[]
    for i in ids:
        for m in "QG":
            for stage in ("objects","joint","description"):
                jobs.append(("base",f"{m}/{stage}/{i}"))
        jobs.extend(("detector",f"D00/{i}/{k}") for k in range(10))
        jobs.append(("detector",f"D00/{i}"))
        for r in FIXED:
            jobs.append(("graph",f"graph/{r['condition_id']}/{i}"))
    jobs.extend(("extended",x) for x in outputs(extras))
    require(len(jobs)==len(set(x for _,x in jobs))==5360,"schedule drift")
    return jobs,summary(extras)


def design():
    info=read(EVAL/"summary.json")
    inputs=select("test")
    old=select("dev40")+list(stream_rows(HERE.parent/"016/public_media/assets.jsonl"))
    oldids=set(info["previous_ids"])|{r["id"] for r in old}
    hashes=set(info["previous_hashes"])|{r["sha256"] for r in old}
    ids=separate(inputs,oldids,hashes)
    targets=list(stream_rows(EVAL/"annotations.jsonl"))
    require(len(targets)==len(set(ids)) and {r["id"] for r in targets}==set(ids),"unpaired labels")
    common=sample(targets)
    require(common==info["independent"]["sample_ids"],"changed review subset")
    neg=list(stream_rows(EVAL/"test-negative-candidates.jsonl"))
    require(len({r["candidate_id"] for r in neg})==len(neg)==83,"negative candidate count")
    for kind,wanted in (("reverse",ids),("predicate",common)):
        require(Counter(r["image_id"] for r in neg if r["kind"]==kind)==Counter(wanted),"wrong subset")
    require(all(r["image_id"] in common for r in neg if r["kind"]=="alternate_object"),"other instance")
    jobs,plan=prospective(ids,common)
    inventory=("block\ttask_id\n"+"".join(f"{k}\t{t}\n" for k,t in jobs)).encode()
    files=[DATA/"images.jsonl",DATA/"sources.jsonl",EVAL/"summary.json",EVAL/"annotations.jsonl",
           EVAL/"test-negative-candidates.jsonl",EVAL/"test-missing-alternates.jsonl",
           HERE/"conditions.tsv",HERE/"catalog.py",HERE/"DINO.md",HERE/"SINGLE_MODEL.md",
           HERE/"EVALUATION.md",HERE/"PLAN.md",HERE/"RECORDS.md",HERE/"test_extensions/selection.py",
           HERE/"run_core.py",HERE/"test_preflight.py",HERE.parent/"016/public_media/assets.jsonl"]
    report=dict(stage="preview only",unlocks_inference=False,groups=Counter(r["group"] for r in targets),
                bytes=sum(r["bytes"] for r in inputs),prior_ids=len(oldids),prior_sha256=len(hashes),
                jpeg_or_id_overlap=0,negative_candidates=Counter(r["kind"] for r in neg),
                confirmed_negatives=None,individual_human_reviews=None,extensions=plan,
                planned=Counter(k for k,_ in jobs),tasks=len(jobs),ledger=digest(inventory),
                files={p.relative_to(ROOT).as_posix():sha(p) for p in files},
                exclusions=["dependent relation requests","isolated wall clock measurements","human review","retry attempts"])
    return inventory,report


def main(check):
    table,info=design()
    for name,blob in [("provisional.tsv",table),("preview.json",packed(info)+b"\n")]:
        path=HERE/"preflight"/name
        if not check and not path.exists():
            write(path,blob)
        require(path.read_bytes()==blob,"changed preview: "+name)
    print(info["planned"],info["extensions"]["by_family"],info["prior_ids"],info["prior_sha256"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--check",action="store_true")
    main(p.parse_args().check)
