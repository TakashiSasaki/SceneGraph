"""Package only the closed 60-image box trial and its ranking and dispatch records."""
import argparse
from pathlib import Path
import json

import box_history as box
import box_orders as orders
import box_replay as replay
from recognition_archive import chain,verify,package_records
from tum_stage_archive import evidence,ready
from restore import require,catalog
from extend_evidence import dispatch_slice,extend
from tum_lookup import write_or_verify


TAG="evidence-box-history-20261227"
GROUP="box-history"
LAST_JOB=["016/k2_rank/run_rank.py","replay",box.RUN,"--original"]


def recognition():
    folder=chain.audit.run_path(box.SOURCE)
    box.export(folder)
    verify(folder,pixels=True,offline=True)
    specs=list(package_records(folder,GROUP))
    require(len(specs)==2,"missing recognition evidence")
    require(box.export(chain.SNAPSHOTS/box.SOURCE)==box.export(folder),"changed export during snapshot")
    return specs


def package():
    entries=recognition()
    folder=box.ego.EX/"k2_rank/.local/runs"/box.RUN
    replay.replay(raw=True)
    write_or_verify(box.DEST,box.tables(),False)
    write_or_verify(box.DEST,orders.tables(),False)
    entries.append(ready("016-box-search",evidence(folder),GROUP))
    events=list(dispatch_slice(462,466,LAST_JOB))
    entries.append(ready("dispatch-462-466",events,"logs"))
    return entries


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tag",default=TAG,choices=[TAG])
    p.add_argument("--output",type=Path)
    p.add_argument("--prepare",action="store_true",help="freeze recognition outputs before the CPU ranker finishes")
    opts=p.parse_args()
    base=catalog()
    require(TAG not in {r["release"] for r in base["files"].values()},"already sealed")
    if opts.prepare:
        require(opts.output is None,"do not set --output for preflight")
        recognition()
    else:
        require(opts.output and not opts.output.exists(),"need an unused output file")
        result=extend(base,TAG,package())
        with opts.output.open("x",encoding="utf8",newline="\n")as fp:
            json.dump(result,fp,indent=2)
            fp.write("\n")
