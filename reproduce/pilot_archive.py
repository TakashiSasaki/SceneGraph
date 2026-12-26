"""Seal the three completed eight-frame pilots and the EgoViz CPU ranking journal."""
import argparse
import json
from pathlib import Path

from restore import catalog
from build_evidence import require
from extend_evidence import dispatch_slice,extend
from tum_stage_archive import evidence,ready
from recognition_archive import chain,package_records,verify
import ego_lookup as ego
import pilot_time as box
import pilot_diagrams as diagrams
import pilot_replay

TAG="evidence-pilots-20261227"
GROUP="pilots-8"
END_JOB=["timeline","box-anchor-v1","ego","ego_7115c084e3af","anchor","verifyQ","verifyG"]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tag",required=True)
    p.add_argument("--output",type=Path,required=True)
    opts=p.parse_args()
    base=catalog()
    require(opts.tag==TAG and not opts.output.exists()and TAG not in {r["release"]for r in base["files"].values()},
            "check tag and output path")
    packages=[]
    for name in (diagrams.RUN,ego.SOURCE,box.RUN):
        folder=chain.audit.run_path(name)
        verify(folder,pixels=True,offline=True)
        packages.extend(package_records(folder,GROUP))
    diagrams.write_or_verify(diagrams.DIR,{diagrams.LABELS.name:diagrams.packed(diagrams.annotations(),True),
            diagrams.DATA.name:diagrams.selected(chain.SNAPSHOTS/diagrams.RUN)},False)
    box.write_or_verify(box.DEST,{box.FRAMES:box.packed(box.inputs(),True),
            box.OUTPUT:box.snapshots(chain.SNAPSHOTS)},False)
    pilot_replay.replay()
    ego.write_or_verify(ego.DEST,ego.tables(),False)
    folder=ego.EX/"k2_rank/.local/runs"/ego.NEW.name
    packages.append(ready("016-pilot-encoder",evidence(folder),GROUP))
    events=list(dispatch_slice(445,451,END_JOB))
    packages.append(ready("dispatch-445-451",events,"logs"))
    revised=extend(base,TAG,packages)
    with opts.output.open("x",encoding="utf-8",newline="\n")as f:
        json.dump(revised,f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
