"""Publish only the completed TUM pilot and its two verified CPU search ledgers."""
import argparse
from collections import Counter
import json
from pathlib import Path

from build_evidence import ROOT, EXP, rows, artifacts, journals, require, sha
from extend_evidence import extend, closed_logs, dispatch_slice, read
from extra_runs_archive import freeze
from restore import catalog, destination
from tum_lookup import tables, DEST, write_or_verify

STUDY = EXP / "016"
TAG = "evidence-tum-stages-20261227"


def evidence(folder, additions=()):
    records = [*journals(folder), *artifacts(folder), *additions]
    paths = {p for p,_,_ in records}
    require(len(paths)==len(records) and paths == {p for p in folder.rglob("*") if p.is_file()
            and p.name!="writer.lock"}, "unexpected files in " + folder.name)
    return records


def ready(name, data, group):
    items=[]
    for p,h,n in data:
        key=p.relative_to(ROOT).as_posix()
        require(p==destination(ROOT,key) and not p.is_symlink() and p.is_file(),"unsafe archive source")
        actual = sha(p)
        size = p.stat().st_size
        require((h is None or h==actual) and (n is None or n==size),"changed source "+key)
        items.append((p,actual,size))
    return freeze(name,sorted(items),group)


def staged(m):
    run="tum-staged-"+m+"-v2"
    folder=STUDY/"runs"/run
    report=STUDY/"stage_lookup/reports"/(run.lower()+"-search")
    proof=read(report/"proof.json")["stage"]
    for file,digest in proof["parent"].items():
        require(sha(folder/file)==digest, "stage changed "+file)
    state=read(folder/"record_status.json")
    t=read(folder/"summary.json")
    predictions=list(rows(folder/"predictions.jsonl"))
    require(len(predictions)==state["planned_records"]==state["exported_records"]==36
            and state["pending_records"]==0 and state["outcomes"]==Counter(q["outcome"] for q in predictions)
            and len({s["id"] for s in predictions})==6 and len({s["condition"] for s in predictions})==6,
            "wrong prediction count "+m)
    require(t["attempts"]==t["attempt_ends"]==proof["attempts"] and
            proof["tasks"]==t["logical_tasks"] and t["first_open"] is None,"incomplete model "+m)
    require([s["event"] for s in rows(folder/"checks.jsonl")]==["start","end"]*3,
            "unexpected stage boundaries "+m)
    logs=list(closed_logs(folder))
    require(len(logs)==2,"missing server log "+m)
    return [x for x in evidence(folder,logs) if x[0].suffix!=".log"],logs


def rank(m):
    label="tum-staged-"+m.lower()+"-v2-search"
    folder=STUDY/"stage_lookup/.local/runs"/label
    report=STUDY/"stage_lookup/reports"/label
    receipt=read(report/"receipt.json")
    require(receipt["name"]==label and receipt["rows"]==480,"rank scope")
    for file,digest in receipt["ledger"].items():
        require(sha(folder/file)==digest,"rank changed "+file)
    events={e["task_id"]:e for e in rows(folder/"tasks.jsonl")}
    require(len(events)==receipt["tasks"] and all(e.get("outcome")=="ok" for e in events.values()),
            "unfinished rank tasks "+m)
    return evidence(folder)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag",required=True)
    parser.add_argument("--output",type=Path,required=True)
    a=parser.parse_args()
    base=catalog()
    require(a.tag==TAG and not a.output.exists() and TAG not in {v["release"] for v in base["files"].values()},
            "use a fresh output and this study's release tag")
    write_or_verify(DEST,tables(),False)
    items,logs=[],[]
    for m in "QG":
        parts,tails=staged(m)
        items.append(ready("tum-staged-"+m+"-v2",parts,"tum-stages"))
        logs+=tails
    items.append(ready("016-tum-encoders",rank("Q")+rank("G"),"tum-stages"))
    items.append(ready("016-tum-service-logs",logs,"logs"))
    events=list(dispatch_slice(399,442,["016/stage_lookup/lookup.py","tum-staged-G-v2"]))
    items.append(ready("dispatch-399-442",events,"logs"))
    revised=extend(base,a.tag,items)
    with a.output.open("x",encoding="utf8",newline="\n") as f:
        json.dump(revised,f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
