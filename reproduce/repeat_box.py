"""Repeat recognition of one 60-frame sequence and rerun the query protocol under new IDs."""
import argparse
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import box_history as b
from repeat_pilots import batches,labels,ORDER
from tum_lookup import check,read_rows,tsv,write_or_verify
import trajectory


ROOT=b.ego.EX.parents[1]
RUNS=b.ego.EX/"runs"


def name(label):
    labels(label)
    return "repeat-box-"+label


def paths(label):
    run=name(label)
    folder=RUNS/run
    output=ROOT/".local/box-reruns"/label
    for p in (folder,output):
        check(p.resolve()==p and p.is_relative_to(ROOT) and not p.is_symlink(),"redirected run")
    return run,folder,output


def sources():
    _,_,expected,_=b.inputs()
    check(trajectory.subset("ego",b.CLIP,"K2")==expected,"different registered K2 frames")
    return expected


def schedule(label,stages):
    run,_,_=paths(label)
    check(stages and tuple(stages)==tuple(k for k in ORDER if k in stages),"duplicate or out-of-order stages")
    return argparse.Namespace(stages=list(stages),run=run,dataset="ego",clip=b.CLIP,sampling="K2")


def generate(label,stages):
    args=schedule(label,stages)
    todo=batches(args.stages)
    if len(todo)>1:
        for subset in todo:
            subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),
                            "run",label,*subset],cwd=ROOT,check=True)
        return
    import infer
    import torch
    check(torch.cuda.is_available(),"CUDA required for image recognition")
    infer.portable()
    sources()
    trajectory.run(args)


def score(label):
    from pilot_replay import compare
    run,folder,output=paths(label)
    sources()
    before=b.export(folder)
    results=list(b.rows(folder/"predictions.jsonl"))
    methods,questions,items,repeats=b.collect(results,run)
    expected=b.unique(read_rows(b.DEST,"predictions"),"condition","frame_id")
    changes=[]
    for r in results:
        prior=expected.pop((r["condition"],r["frame_id"]))
        check(prior["sha256"]==r["sha256"],"changed image")
        changes.append(dict(condition=r["condition"],frame=r["frame_id"],before=prior["outcome"],
                            after=r["outcome"],same_text=int(prior["text"]==r["text"]),
                            same_nodes=int(prior["nodes"]==r["nodes"]),same_edges=int(prior["edges"]==r["edges"])))
    check(not expected,"incomplete predictions")
    with patch.dict(compare.RUNS,{"box":(run,"ego",b.CLIP)}):
        import compare_k4
        indexes,answers,summary=compare_k4.evaluate("box")
    check(len(indexes)==56 and len(answers)==2000 and before==b.export(folder),"incomplete lexical replay")
    write_or_verify(output,{"methods.tsv":tsv(methods),"answers.tsv.gz":tsv(questions),
            "changes.tsv.gz":tsv(items),"selection.tsv":tsv(list(b.summarize(items))),
            "earlier.tsv":tsv(repeats),"original.tsv":tsv(changes),"indexes.jsonl.gz":compare.records.lines(indexes),
            "questions.jsonl.gz":compare.records.lines(answers),"summary.json":compare.packed(summary)+b"\n"},True)
    print(run,len(changes),"recognition records checked against the original",flush=True)


def rank_run(label,verify):
    # Rerun the original CPU method under the new ID without extending the released journals.
    from pilot_replay import rank
    import repeat_cut
    run,folder,output=paths(label)
    sources()
    expected=b.export(folder)
    config=dict(b.read(b.NOW/"registry.json")["args"],source=run)
    check(not config["local"] and not config["require_full"] and not config["midpoint"] and
          set(config["conditions"])==b.ego.BASE,"wrong ranking protocol")
    with patch.multiple(rank,REPORTS=output/"reports",LOCAL=output):
        dest,ledger=rank.address(run)
        check(all(p==p.resolve() and p.is_relative_to(output) for p in (dest,ledger)),"rank destination")
        if not verify and not (dest/"receipt.json").exists():
            check(not dest.exists() and not ledger.exists(),"existing incomplete run")
            repeat_cut.assets(True)
            rank.build(run,config)
        cfg,groups,rows=rank.replay(run,original=True)
    check(cfg["args"]==config and len(groups)==16 and len(rows)==320 and b.export(folder)==expected,"ranking evidence")
    print(run,len(rows)*4,"new orders verified",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    commands=p.add_subparsers(dest="command",required=True)
    commands.add_parser("inputs")
    for action in ("run","score","rank","check"):
        sub=commands.add_parser(action)
        sub.add_argument("label")
        if action=="run":
            sub.add_argument("stages",nargs="+",choices=ORDER)
    opts=p.parse_args()
    if opts.command=="inputs":
        print(len(sources()),"registered K2 images and times checked")
    elif opts.command=="run":
        generate(opts.label,opts.stages)
    elif opts.command=="score":
        score(opts.label)
    else:
        rank_run(opts.label,opts.command=="check")
