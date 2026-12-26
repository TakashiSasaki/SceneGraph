"""Estimate refinement calls using only existing base predictions, then check the observed branch."""
import argparse
from collections import Counter
import csv
from statistics import mean

import diagnose_recognition as audit
from restore import ROOT, require

TABLES = ROOT/"reproduce/inventory/recognition"
SOURCE = ("R1-Q","R1-G","R2-D")
SIZES = {"scene-v1":36, "storage-v1":54, "household-common-v1":24}
FOLDERS = dict(zip(SIZES, ("scene-verify","storage-verify","household-verify")))
REFERENCE = {"tum-pilot-v1","render-pilot-v1","rack-common-v1","book-common-v1"}


def prices():
    control = audit.from_table(TABLES/"reference/tasks.tsv")
    require({x["run"] for x in control}==REFERENCE and len(control)==312,"wrong timing sources")
    valid = [x for x in control if x["condition"] not in audit.DIRECT and x["kind"]=="reply"]
    result = {}
    for model in "QG":
        values = [x["seconds"] for x in valid if x["condition"].endswith(model)]
        require(len(values)==dict(Q=66,G=61)[model] and all(v>0 for v in values),"missing reference calls")
        result[model] = mean(values)
    return result


def base(path):
    """No verification replies or sample answers are used to estimate candidate availability."""
    out = []
    for row in audit.rows(path/"predictions.jsonl"):
        if row["condition"] not in SOURCE:
            continue
        require(row["task_id"]==row["condition"]+"/"+row["id"] and row["run_id"]==path.name,
                "different prediction identity")
        out.append(dict(id=row["id"],condition=row["condition"],outcome=row["outcome"],
                        nodes=len(row["nodes"]),sha256=audit.digest(row)))
    return sorted(out,key=lambda x:(x["id"],x["condition"]))


def forecast(rows,n,per_call):
    lookup = {(r["id"],r["condition"]):r for r in rows}
    ids = sorted({r["id"] for r in rows})
    require(len(ids)==n and len(lookup)==len(rows)==3*n and
            set(lookup)=={(i,k) for i in ids for k in SOURCE},"incomplete parent coverage")
    results = []
    for prefix in ("R3","R4","R6-noD","R6-withD"):
        for model in "QG":
            needed = {"R3":("R2-D",),"R4":("R1-"+model,"R2-D"),
                      "R6-noD":SOURCE[:2],"R6-withD":SOURCE}[prefix]
            for uid in ids:
                parents = [lookup[uid,key] for key in needed]
                if any(p["outcome"]!="ok" for p in parents):
                    branch = "upstream_failed"
                elif not any(int(p["nodes"]) for p in parents):
                    branch = "no_candidates"
                else:
                    # The first node of a nonempty list survives the registered merge.
                    branch = "call"
                value = per_call[model] if branch=="call" else 0
                results.append(dict(task=prefix+"-"+model+"/"+uid,model=model,
                                    branch=branch,seconds=round(value,6)))
    return results


def observed(estimates,table):
    predicted = {x["task"]:x["branch"] for x in estimates}
    require(len(table)==len(estimates)==len(predicted) and {x["task"] for x in table}==predicted.keys(),
            "different verification scope")
    for x in table:
        expected = predicted[x["task"]]
        actual = x["kind"]
        require((expected=="call" and actual in ("reply","reused","transport")) or
                (expected!="call" and expected==actual),"different branch "+x["task"])
    return Counter(x["kind"] for x in table),sum(x["seconds"] for x in table if x["kind"]=="reply")


def check(name,opt):
    price = prices()
    here = TABLES/"estimates"/name
    if opt.save or opt.source:
        folder = audit.run_path(name) if opt.save else ROOT/".local/recognition-016/runs"/name
        data = base(folder)
    else:
        with (here/"base.tsv").open(encoding="utf8",newline="") as f:
            data = list(csv.DictReader(f,delimiter="\t"))
    est = forecast(data,SIZES[name],price)
    audit.compare(here,{"base.tsv":audit.tsv(data),"calls.tsv":audit.tsv(est)},save=opt.save)
    per = Counter((x["model"],x["branch"]) for x in est)
    print(name,dict(per),"estimated attempt seconds",round(sum(x["seconds"] for x in est),2))
    if opt.observed:
        all_rows = audit.from_table(TABLES/FOLDERS[name]/"tasks.tsv")
        require(all(x["run"]==name for x in all_rows),"wrong observed run")
        counts,secs = observed(est,all_rows)
        print("matched observed",dict(counts),"reply seconds",round(secs,2))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("names",nargs="+",choices=tuple(SIZES))
    g = cli.add_mutually_exclusive_group()
    g.add_argument("--save",action="store_true",help="maintainer only, read previous stage")
    g.add_argument("--source",action="store_true",help="compare with released base records")
    cli.add_argument("--observed",action="store_true",help="test against the full verification reports")
    options = cli.parse_args()
    for k in options.names:
        check(k,options)
