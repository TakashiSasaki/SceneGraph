"""Run the registered three eight-frame samples under new IDs, then compare on identical scoring rules."""
import argparse
from pathlib import Path
import subprocess
import sys
import re
from unittest.mock import patch

import pilot_diagrams as d
import pilot_time as b
from ego_lookup import SOURCE,LEX
from still38 import check,packed,write_or_verify,rows,read,sha
import recognition as model
from sg_log import digest
import trajectory


RUNS={"diagrams":d.RUN,"ego":SOURCE,"anchors":b.RUN}
NEW=d.EX/"runs"
ORDER=("prepare","D","Q","G","verifyQ","verifyG")


def labels(label):
    check(re.fullmatch(r"[a-z][a-z0-9-]{0,23}",label),"label must be 1–24 lower-case letters, digits or hyphens")
    return {k:"repeat-"+k+"-"+label for k in RUNS}


def inputs():
    sources=dict(diagrams=model.sources("synthetic","pilot"),ego=model.sources("ego","pilot"),
                 anchors=trajectory.subset("ego",b.CLIP,"anchor"))
    expected=d.clips()
    check(all(len(x)==8 for x in sources.values())and
          len({x["frame_id"]for v in sources.values()for x in v})==24,"need 24 distinct inputs")
    check({x["frame_id"]:x["sha256"]for x in sources["diagrams"]}==
          {k:r["photo_sha256"]for k,r in expected.items()},"diagram files")
    e=b.e.get(b.e.NEW/"registry.json")["provenance"]
    check({x["id"]:x for x in sources["ego"]}==e["frames"] and sources["anchors"]==b.inputs()["anchor"],
          "pilot timepoints changed")
    return sources


def schedule(label,which,stages):
    names=labels(label)
    check(which in RUNS and stages and list(stages)==[k for k in ORDER if k in stages],"stage order")
    args=argparse.Namespace(stages=list(stages),run=names[which],dataset="synthetic" if which=="diagrams"else "ego",
                            selection="pilot")
    folder=NEW/args.run
    check(folder.resolve()==folder and folder.is_relative_to(d.ROOT),"redirected run folder")
    if which=="anchors":
        args.sampling="anchor"
        args.clip=b.CLIP
    return args


def batches(stages):
    """The detector must be the last stage of its interpreter. Release its CUDA context before Q/G."""
    stages=tuple(stages)
    if "D" in stages and stages[-1]!="D":
        pos=stages.index("D")+1
        return (stages[:pos],stages[pos:])
    return (stages,)


def generate(label,which,stages):
    args=schedule(label,which,stages)
    batches_to_run=batches(args.stages)
    if len(batches_to_run)>1:
        for part in batches_to_run:
            subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),
                            "run",label,which,*part],cwd=d.ROOT,check=True)
        return
    import infer
    import torch
    check(torch.cuda.is_available(),"generation requires a CUDA environment")
    infer.portable()
    inputs()
    if which=="anchors":
        trajectory.run(args)
    else:
        model.run(args)


def validate(folder,which,data):
    manifest=read(folder/"manifest.json")
    cfg=manifest["config"]
    summary=read(folder/"summary.json")
    check(folder.resolve()==folder and manifest["run_id"]==folder.name and cfg["sources"]==data and
          cfg["conditions"]==list(d.METHODS) and cfg["queries"]==model.VOCAB and digest(cfg)==manifest["config_sha256"]
          and cfg["dataset"]==("synthetic" if which=="diagrams"else "ego")
          and cfg["selection"]==("anchor-"+b.CLIP if which=="anchors"else "pilot")
          and summary["first_open"] is None and summary["attempt_ends"]==summary["attempts"]
          and summary["logical_tasks"]==168,"wrong input or unfinished run "+folder.name)
    if which=="anchors":
        check(read(folder/"trajectory.json")==b.selection()[-1],"trajectory drift")
    tasks={r["task_id"]:r for r in rows(folder/"tasks.jsonl")}
    preds=list(rows(folder/"predictions.jsonl"))
    check(len(preds)==128 and len(tasks)==168 and {x["task_id"]for x in preds}==
          {k+"/"+s["id"] for k in d.METHODS for s in data},"expected 128 outputs")
    for p in preds:
        task=tasks[p["task_id"]]
        check(task["config_sha256"]==manifest["config_sha256"] and task["state"]in ("finished","upstream_failed")
              and p["outcome"]==task.get("outcome",task["state"]) and p["run_id"]==folder.name,
              "task outcome mismatch "+p["task_id"])
    return preds


def score(label=None):
    import pilot_replay as replay
    sources=inputs()
    name=labels(label)if label else RUNS
    root=NEW if label else b.FROZEN
    raw={}
    seals={}
    for key,run in name.items():
        folder=root/run
        seals[run]=sha((folder/"predictions.jsonl").read_bytes())
        raw[key]=validate(folder,key,sources[key])
    # Map to the roles used in the published comparison only in memory, preserving actual IDs on disk.
    def as_role(key):
        return [dict(p,run_id=RUNS[key])for p in raw[key]]
    tables=d.compute(as_role("diagrams"),d.read(d.LABELS),compare_earlier=label is None)
    ego=name["ego"]
    def locate(n):
        check(n==ego,"other source")
        return root/n
    comp=replay.compare
    with patch.dict(comp.RUNS,{"ego":(ego,"ego","pilot")}),patch.object(comp.records.staged,"run_path",locate):
        parts,answers,stats=comp.evaluate("ego",False)
    check(len(parts)==112 and len(answers)==4000,"incomplete lexical replay")
    metrics={"indexes.jsonl.gz":comp.records.lines(parts),"questions.jsonl.gz":comp.records.lines(answers),
             "summary.json":comp.packed(stats)+b"\n"}
    records=as_role("anchors")+[x for x in as_role("ego")if x["clip_id"]==b.CLIP]
    timing=b.compute(b.inputs(),records,pivot_rows=answers)
    check(all(sha((root/run/"predictions.jsonl").read_bytes())==seal for run,seal in seals.items()),
          "inputs changed while scoring")
    if label:
        out=d.ROOT/".local/reports/pilots"/label
        for p in (out,out/"diagrams",out/"ego",out/"anchors"):
            check(p.resolve()==p,"redirected report directory")
        write_or_verify(out,{"inputs.json":packed(dict(actual_ids=name,prediction_sha256=seals),True)},True)
    for key,folder,files in (("diagrams",d.DIR,tables),("ego",LEX,metrics),("anchors",b.DEST,timing)):
        write_or_verify(out/key if label else folder,files,bool(label))
    print("24 registered frames, 384 outcomes, 4000 lexical lookups, 2560 timeline rows")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    actions=p.add_subparsers(dest="action",required=True)
    actions.add_parser("inputs")
    actions.add_parser("released")
    cli=actions.add_parser("run")
    cli.add_argument("label")
    cli.add_argument("sample",choices=tuple(RUNS))
    cli.add_argument("stages",nargs="*",metavar="stage")
    actions.add_parser("score").add_argument("label")
    opts=p.parse_args()
    if opts.action=="inputs":
        for k,v in inputs().items():
            print(k,len(v),digest(v))
    elif opts.action=="run":
        generate(opts.label,opts.sample,opts.stages or ORDER)
    elif opts.action=="released":
        score()
    else:
        score(opts.label)
