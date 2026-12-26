"""Seal only the 91 completed supplemental encoding journals, keeping previous box archives intact."""
import argparse
import json
from pathlib import Path

import cut_confirmation as confirmation
import cut_metrics as cm
import cut_timing as costs
from evidence_layout import DEADLINE_ROOTS
from extra_runs_archive import freeze
from extend_evidence import extend,dispatch_slice
from restore import ROOT,require,destination,catalog,sha
from tum_stage_archive import ready

TAG="evidence-deadlines-20261227"
FIRST_TAG="evidence-deadline-first-20261227"


def closed(job,variant):
    report,folder=cm.case(job["clip"],job["quarter"],variant)
    key=folder.relative_to(ROOT).as_posix()+"/"
    require(key in DEADLINE_ROOTS,"not a supplemental run")
    receipt=json.loads((report/"receipt.json").read_bytes())
    ledger=receipt["ledger"]
    require(len(cm.load(job,variant))==160 and receipt["name"]==folder.name and
            set(ledger)=={"manifest.json","tasks.jsonl","attempts.jsonl","artifacts.jsonl","load.jsonl"},"ledger")
    costs.tables(job,variant)
    chosen=cm.unique([k for k in cm.data.stream(folder/"attempts.jsonl") if k["event"]=="end"],"attempt_id")
    table={}
    for k in ledger:
        f=folder/k
        table[f]=(ledger[k],f.stat().st_size)
    for a in cm.data.stream(folder/"artifacts.jsonl"):
        aid=a["attempt_id"]
        task=chosen[aid,]
        path=folder/a["path"]
        require(path not in table and path.name in ("input.json","output.json","embeddings.npy") and
                path==folder/"raw"/aid[:2]/aid/path.name and path==destination(ROOT,key+a["path"]) and
                a["task_id"]==task["task_id"] and task["outcome"]=="ok","unexpected attempt")
        table[path]=(a["sha256"],a["size"])
    # Some long-running encoders also have periodic progress snapshots. These
    # can precede the last task. Preserve them without treating them as receipts.
    interim=folder/"summary.json"
    if interim.is_file():
        obj=json.loads(interim.read_bytes())
        require(obj["run_id"]==folder.name and obj["logical_tasks"]==receipt["tasks"] and
                0<=obj["attempt_ends"]<=obj["attempts"]<=receipt["tasks"],"progress snapshot")
        table[interim]=(sha(interim),interim.stat().st_size)
    require(len(chosen)==receipt["tasks"] and len(table)==5+len(chosen)*3+int(interim in table) and
            set(table)=={p for p in folder.rglob("*")if p.is_file() and p!=folder/"writer.lock"},"unexpected files")
    for p,(h,n)in table.items():
        require(destination(ROOT,p.relative_to(ROOT).as_posix())==p and p.stat().st_size==n and sha(p)==h,
                "wrong evidence "+p.name)
        yield p,h,n


def package(ds):
    found=set()
    items=[]
    for job in cm.plan():
        if job["clip"]==cm.BOX or job["dataset"]!=("tum"if ds=="first"else ds):
            continue
        if (job["clip"]in cm.FIRST)!=(ds=="first"):
            continue
        for v in ("causal","control")if job["quarter"]!=4 else ("causal",):
            items.extend(closed(job,v))
            _,folder=cm.case(job["clip"],job["quarter"],v)
            found.add(folder.relative_to(ROOT).as_posix()+"/")
    require(len(found)=={"first":14,"tum":28,"ego":49}[ds] and found.issubset(DEADLINE_ROOTS),"job count")
    return freeze("deadline-cpu-"+ds,sorted(items),"deadline-cpu")


def repack():
    entries=[(p,sha(p),p.stat().st_size)for _,files in confirmation.checked()for p in files]
    return freeze("deadline-recheck",sorted(entries),"deadline-repeat")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prepare",choices=("tum","ego","first"))
    p.add_argument("--tag")
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.prepare:
        require(not a.tag and not a.output,"choose only --prepare")
        package(a.prepare)
        return
    base=catalog()
    require(a.tag in (TAG,FIRST_TAG) and a.output and not a.output.exists()and
            all(r["release"]!=a.tag for r in base["files"].values()),"new manifest required")
    if a.tag==FIRST_TAG:
        jobs=[package("first"),repack()]
    else:
        require(base["files"]["deadline-cpu-first"]["release"]==FIRST_TAG,"first release required")
        jobs=[package(ds) for ds in ("tum","ego")]
        logs=list(dispatch_slice(458,461,["016/k2_deadline/supplement.py","replay","ego"]))
        jobs.append(ready("dispatch-458-461",logs,"logs"))
    result=extend(base,a.tag,jobs)
    with a.output.open("x",encoding="utf8",newline="\n")as f:
        json.dump(result,f,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
