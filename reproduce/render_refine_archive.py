"""Seal the completed 138+54 render rechecks alongside, never over, the earlier direct-only snapshots."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

import render_refine as m
from recognition_archive import chain,source_files
from restore import ROOT,require,sha,destination,catalog
from extend_evidence import dispatch_slice,extend
from tum_stage_archive import ready

TAG="evidence-render-rechecks-20261228"
NAMES=m.NAMES[1:]
JOB=["016/extra_views_score.py","all",*m.METHODS]


def validate(folder,offline):
    name=folder.name
    require(name in NAMES and folder in (m.BASE/"runs"/name,m.archived(name)),"unexpected run")
    first=name==NAMES[0]
    size=138 if first else 54
    cycles=2 if first else 1
    order=["prepare","D"]+["Q","G","verifyQ","verifyG"]*cycles
    timeline=list(m.q.stream_rows(folder/"checks.jsonl"))
    require([(x["stage"],x["event"])for x in timeline]==[(code,side)for code in order for side in ("start","end")],
            "unexpected run history")
    services=[x.parent for x in (folder/"servers").glob("*/start.json")]
    require(Counter(k.name[0]for k in services)=={"Q":2*cycles,"G":2*cycles}and
            all(all((k/f).is_file()for f in ("ready.json","props.json","stop.json"))for k in services),
            "missing service evidence")
    summary=m.read(folder/"summary.json")
    require(summary["logical_tasks"]==21*size and summary["first_open"]is None and
            summary["attempts"]==summary["attempt_ends"],"unfinished tasks")
    history=list(m.q.stream_rows(folder/"predictions.jsonl"))
    require(len({x["task_id"]for x in history})==len(history)==16*size and
            len(list(m.attempt_rows(folder)))==8*size,"wrong predictions")
    chain.replay(folder,pixels=True,offline=offline)
    print("Validated",name,"with",len(history),"predictions")


def package(name):
    folder=m.BASE/"runs"/name
    target=m.archived(name)
    earlier=m.BASELINE/"runs"/name
    validate(folder,True)
    prior=list(m.q.stream_rows(earlier/"predictions.jsonl"))
    current=list(m.q.stream_rows(folder/"predictions.jsonl"))
    prior_ids={p["task_id"]for p in prior}
    # Each export interleaves rechecks beside the earlier records for the same frame.
    require(len(prior_ids)==len(prior)==(1160 if name==NAMES[0]else 432)and
            [p for p in current if p["task_id"]in prior_ids]==prior and
            sha(earlier/"manifest.json")==sha(folder/"manifest.json"),"replaced baseline or pilot results")
    records=[]
    for original,h,n in source_files(folder):
        path=target/original.relative_to(folder)
        require(path==destination(ROOT,path.relative_to(ROOT).as_posix()),"unexpected entry")
        if not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            with original.open("rb")as src,path.open("xb")as out:
                shutil.copyfileobj(src,out)
        require(path.stat().st_size==n and sha(path)==h,"conflicting record")
        records.append((path,h,n))
    require({p for p,h,n in records}=={p for p in target.rglob("*")if p.is_file()},"extra archived files")
    validate(target,True)
    for ending,group,logs in [("","016-render-refined",False),("-logs","logs",True)]:
        yield ready("016-final-"+name+ending,((p,h,n)for p,h,n in records if (p.suffix==".log")==logs),group)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline",action="store_true")
    p.add_argument("--output",type=Path,help="maintainer only, verify originals and assemble the two packages")
    a=p.parse_args()
    if not a.output:
        for name in NAMES:
            validate(m.archived(name),a.offline)
        return
    current=catalog()
    require(not a.output.exists() and all(x["release"]!=TAG for x in current["files"].values()),"existing release")
    archives=[r for name in NAMES for r in package(name)]
    archives.append(ready("dispatch-469-471",dispatch_slice(469,471,JOB),"logs"))
    with a.output.open("x",encoding="utf8",newline="\n")as out:
        json.dump(extend(current,TAG,archives),out,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
