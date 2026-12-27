"""Seal the completed public photo run without changing earlier base and pilot archives."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

import still_refine as m
from recognition_archive import chain,source_files
from restore import ROOT,require,destination,catalog,sha
from tum_stage_archive import ready
from extend_evidence import dispatch_slice,extend
from tum_lookup import write_or_verify

TAG="evidence-refined-stills-20261227"
GROUP="still-refinement"
JOB=["recognize","public-v1","public","all","verifyQ","verifyG"]


def full(folder,*,pixels=True,offline=True):
    result=m.export(folder)
    chain.replay(folder,pixels=pixels,offline=offline)
    services=list((folder/"servers").glob("*/start.json"))
    events=list(m.s.rows(folder/"checks.jsonl"))
    require(Counter(f.parent.name[0] for f in services)=={"Q":4,"G":4} and
            all((f.parent/"ready.json").is_file() and (f.parent/"stop.json").is_file() for f in services) and
            [x["event"]for x in events]==["start","end"]*10 and
            [x["stage"]for x in events[-4:]]==["verifyQ","verifyQ","verifyG","verifyG"],"unfinished stages")
    tasks={x["task_id"]:x for x in m.s.rows(folder/"tasks.jsonl")}
    for (tid,),v in m.versions().items():
        require((tasks[tid].get("selected_attempt_id")or "-")==v["selected"],"previous task changed "+tid)
    require(len(tasks)==798 and len(m.versions())==384,"missing earlier results")
    return result


def items():
    source=chain.audit.run_path(m.RUN)
    expected=full(source)
    chosen=[]
    for f,h,n in source_files(source):
        out=m.FULL/f.relative_to(source)
        require(out==destination(ROOT,out.relative_to(ROOT).as_posix()),"unexpected archive path")
        if not out.exists():
            out.parent.mkdir(parents=True,exist_ok=True)
            with f.open("rb")as left,out.open("xb")as right:
                shutil.copyfileobj(left,right)
        require(out.stat().st_size==n and sha(out)==h,"different frozen copy")
        chosen.append((out,h,n))
    require(len({p for p,h,n in chosen})==len(chosen) and
            {p for p in m.FULL.rglob("*") if p.is_file()}=={p for p,h,n in chosen} and
            m.export(m.FULL)==expected,"incomplete frozen snapshot")
    for tail,group,log in [("",GROUP,False),("-logs","logs",True)]:
        yield ready("016-final-public-v1"+tail,((p,h,n)for p,h,n in chosen if (p.suffix==".log")==log),group)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tag",choices=[TAG],default=TAG)
    cli.add_argument("--prepare",action="store_true")
    cli.add_argument("--output",type=Path)
    cli.add_argument("--replay",action="store_true")
    cli.add_argument("--offline",action="store_true",help="require the pinned DINO tokenizer to be present")
    args=cli.parse_args()
    require(sum(map(bool,(args.prepare,args.output,args.replay)))==1,"select one operation")
    if args.replay:
        write_or_verify(m.DEST,{m.PRED:full(m.FULL,offline=args.offline)},False)
        write_or_verify(m.DEST,m.tables(),False)
    else:
        current=catalog()
        require(TAG not in {q["release"]for q in current["files"].values()},"release already present")
        archives=list(items())
        if args.output:
            archives.append(ready("dispatch-467-467",dispatch_slice(467,467,JOB),"logs"))
            write_or_verify(m.DEST,{m.PRED:m.export(m.FULL)},False)
            write_or_verify(m.DEST,m.tables(),False)
            with args.output.open("x",encoding="utf8",newline="\n")as fp:
                json.dump(extend(current,TAG,archives),fp,indent=2)
                fp.write("\n")
