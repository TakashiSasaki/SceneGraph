"""Freeze the completed public still stage and the image tile journal independently of prior records."""
import argparse
from collections import Counter
import json
from pathlib import Path

from build_evidence import require
from extend_evidence import extend, read, dispatch_slice
from restore import catalog
from tum_stage_archive import evidence,ready,STUDY
import recognition_archive
import still_snapshot as proof
from still38 import rows,write_or_verify

TAG="evidence-stills-20261227"
GROUP="still-photos"
TILE="public-tile-v1"


def tiles():
    d=STUDY/"runs"/TILE
    summary=read(d/"summary.json")
    require(summary["first_open"] is None and summary["logical_tasks"]==summary["attempts"]==
            summary["attempt_ends"]==1064 and summary["outcomes"]=={"ok":1064} and
            [r["event"] for r in rows(d/"checks.jsonl")]==["start","end"],"unfinished tiles")
    expected={k:38 for k in ("R2-tile","R2-full-tile","R2-full-tile-low")}
    require(Counter(r["condition"]for r in rows(d/"predictions.jsonl"))==expected,"different photo outputs")
    return ready(TILE,evidence(d),GROUP)


def sealed(folder):
    starts=list((folder/"servers").glob("*/start.json"))
    require(Counter(p.parent.name[0]for p in starts)=={"Q":3,"G":3} and
            all((p.parent/"stop.json").is_file() and (p.parent/"ready.json").is_file() for p in starts),
            "missing or open visual generation")
    require([r["event"] for r in rows(folder/"checks.jsonl")]==["start","end"]*8,
            "not a frozen base stage")
    summary=read(folder/"summary.json")
    require(summary["logical_tasks"]==798 and summary["attempts"]==summary["attempt_ends"]
            and summary["states"].get("running",0)==0,
            "open attempt")
    write_or_verify(proof.TARGET,proof.audit(folder,archive=True),False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tag",required=True)
    p.add_argument("--output",type=Path,required=True)
    opt=p.parse_args()
    initial=catalog()
    require(opt.tag==TAG and not opt.output.exists() and TAG not in {v["release"]for v in initial["files"].values()},
            "fresh publication required")
    events=list(dispatch_slice(443,444,["recognize","public-v1","public","all","Q","G"]))
    sealed(proof.OLD)
    staged=list(recognition_archive.package_records(proof.OLD,GROUP))
    require(len(staged)==2,"split service logs")
    sealed(proof.NEW)
    packages=[tiles(),*staged,ready("dispatch-443-444",events,"logs")]
    revised=extend(initial,opt.tag,packages)
    with opt.output.open("x",encoding="utf8",newline="\n")as f:
        json.dump(revised,f,indent=2)
        f.write("\n")
    for name,m,_ in packages:
        print(name,m["files"],m["bytes"],m["expanded"],m["sha256"])


if __name__=="__main__":
    main()
