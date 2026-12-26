"""Rebuild the archived 30-photo unboxing study and optionally stage it for publication."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

import recognition_chain as chain
from build_evidence import ROOT, OUT, make, rows, require, sha
from evidence_layout import NESTED_FRAMES, NESTED_RUN
from extend_evidence import extend, read
from recognition_archive import source_files
from restore import catalog, destination, restore

RUN = ROOT/NESTED_RUN
sys.path.insert(0,str(RUN.parent.parent))
import nested_run


def frame_files():
    frames = nested_run.checked()
    cfg = read(RUN/"manifest.json")["config"]
    require(frames==cfg["sources"] and cfg["selection"]=="fixed_"+nested_run.INPUT_SHA[:20],
            "different frame order or selection")
    for r in frames:
        path = destination(ROOT,r["path"])
        require(path==ROOT/NESTED_FRAMES/(r["id"]+".png") and sha(path)==r["sha256"],
                "PNG disagrees with source list")
        yield path,r["sha256"],path.stat().st_size


def terminal(summary, predictions):
    require(summary["run_id"]=="nested-v1" and summary["first_open"] is None and
            summary["logical_tasks"]==630 and summary["attempt_ends"]==summary["attempts"]==555 and
            summary["states"]=={"finished":555,"upstream_failed":75} and
            summary["outcomes"]=={"ok":523,"invalid":15,"truncated":17,"pending":75},
            "different run or open tasks")
    require(Counter(r["outcome"] for r in predictions)==
            {"ok":373,"invalid":15,"truncated":17,"upstream_failed":75},
            "different export or unresolved tasks")


def verify(offline):
    images = list(frame_files())
    terminal(read(RUN/"summary.json"),rows(RUN/"predictions.jsonl"))
    chain.replay(RUN,pixels=True,offline=offline)
    for item in ("start.json","ready.json","props.json","stop.json"):
        dirs = {p.parent.name for p in (RUN/"servers").glob("*/"+item)}
        if item=="start.json":
            sessions = dirs
        require(Counter(d[0] for d in dirs)=={"Q":2,"G":2} and sessions==dirs,
                "open or incomplete model sessions")
    return images


def package(images):
    records = list(source_files(RUN))
    logs = [x for x in records if x[0].suffix==".log"]
    results = [x for x in records if x[0].suffix!=".log"]
    require(len(logs)==4 and len(results)==1573 and len(images)==30,"incomplete evidence")
    for part,items in (("images",images),("records",results),("logs",logs)):
        key = "016-nested-"+part
        for p,h,n in items:
            require(p==destination(ROOT,p.relative_to(ROOT).as_posix()),"unapproved source")
        make(key,items)
        meta = read(OUT/(key+".json"))
        require(not (OUT/(key+".review")).exists() and meta["files"]==len(items),"review "+key)
        archive = OUT/(key+".zip")
        restore(archive,meta,ROOT,verify=True)
        with ZipFile(archive) as z:
            require(json.loads(z.read("index.json"))==[[p.relative_to(ROOT).as_posix(),h,n] for p,h,n in items],
                    "unexpected unboxing index")
        yield key,meta,["logs" if part=="logs" else "016-nested"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--offline",action="store_true",help="require the pinned tokenizer locally")
    cli.add_argument("--tag",help="maintainer only, prepare three local archives")
    cli.add_argument("--output",type=Path,help="new catalog to review")
    a = cli.parse_args()
    if not a.tag:
        require(a.output is None,"unexpected destination")
        verify(a.offline)
        return
    require(a.output and not a.output.exists() and re.fullmatch("evidence-nested-[0-9]{8}",a.tag),
            "use a new destination and date")
    before = catalog()
    require(a.tag not in {r["release"] for r in before["files"].values()},"published tag")
    after = extend(before,a.tag,package(verify(offline=True)))
    with a.output.open("x",encoding="utf8",newline="\n") as f:
        json.dump(after,f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
