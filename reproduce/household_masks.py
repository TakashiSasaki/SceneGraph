"""Recheck the YCB-Video development masks and common-vocabulary recognition on CPU."""
import argparse
from contextlib import nullcontext
import sys
from unittest.mock import patch

from build_evidence import OUT, ROOT, make, require, rows, sha
from extend_evidence import read
from restore import destination, restore

BASE = ROOT/"experiments/016"
MEDIA = BASE/"household_media"
DATA = ROOT/".local/data/household016"
REPORTS = BASE/"household_eval"
sys.path.insert(0,str(REPORTS))
import audit

ALL = ["R1-Q","R1-G","R2-D","R2-low","R2-cap12","R2-geo",*audit.survey.r.REFINE]
ASSET = "016-household-masks"


def references():
    notices = read(MEDIA/"provenance.json")["notices"]
    samples,_ = audit.load()
    require(len(samples)==24 and len(ALL)==14,"different sample")
    for k in ("LICENSE","classes.txt"):
        p = DATA/"sources"/k
        yield p,notices[k]["sha256"],p.stat().st_size
    for x in rows(MEDIA/"inputs.jsonl"):
        p = ROOT/x["path"]
        require(p.parent==DATA/"rgb","RGB path")
        yield p,x["sha256"],p.stat().st_size
    for r in rows(MEDIA/"truth.jsonl"):
        for obj in r["objects"]:
            for f,d in (("mask","mask_sha256"),("full_mask","full_sha256")):
                p = ROOT/obj[f]
                require(p.is_relative_to(DATA/"labels"),"wrong annotation folder")
                yield p,obj[d],p.stat().st_size


def evidence():
    files = list(references())
    require(len(files)==len({p for p,k,n in files})==266,"wrong number of references")
    for p,k,n in files:
        require(destination(ROOT,p.relative_to(ROOT).as_posix())==p and sha(p)==k,
                "different source "+p.name)
    return files


def package():
    files = evidence()
    make(ASSET,files)
    meta = read(OUT/(ASSET+".json"))
    archive = OUT/(ASSET+".zip")
    require(meta["files"]==266 and not archive.with_suffix(".review").exists(),"review original masks")
    restore(archive,meta,ROOT,verify=True)
    return ASSET,meta,["016-snapshots"]


def compare(name,groups,conditions,save=False):
    report,tables = audit.evaluate(groups,conditions)
    audit.store(name,tables,not save)
    print("Matched",name,len(tables),"files")
    for row in report["totals"]:
        require(row["visible"]==120 and row["eligible"]+row["failed_visible"]==120,"changed denominator")
        print(row["condition"],row["matched"],row["kind_hit"],row["product_hit"],"failed",row["failed_visible"])
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original",action="store_true",help="read the main experiment instead of a restored snapshot")
    p.add_argument("--base-only",action="store_true",help="skip the combined verification stages")
    p.add_argument("--save",action="store_true",help="maintainer only, create the new paired comparison once")
    a = p.parse_args()
    require(not a.save or (a.original and not a.base_only),"save only from terminal evidence")
    evidence()
    compare("visible-control-v1",["truth"],["visible-control"])
    # The release has its own journal root so an older D-only snapshot can coexist.
    with (nullcontext() if a.original else patch.object(audit,"EXP",ROOT/".local/recognition-016")):
        compare("common-r1-v1",["common"],ALL[:2])
        if not a.base_only:
            compare("common-combined-v1",["common"],ALL[6:])
            compare("common-complete-v1",["common"],ALL,save=a.save)


if __name__=="__main__":
    main()
