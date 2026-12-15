"""Fix the block inputs, R4 methods and required evidence paths, without scheduling a GPU."""
import argparse
from collections import Counter
import csv

from run_mix import (split, HERE, EXP, sha, name, packed, digest, require, MODES, PARTS, scripts, parents)
from parents import assess


def read_rows(file):
    with file.open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def naming(dataset,clip):
    key = "box" if clip==split.BOX else dataset
    return key+"-k2-v1",key+"-k2-local-v1"


def design():
    condition_path = EXP/"conditions.tsv"
    coverage = {r["condition_id"] for r in read_rows(condition_path) if r["stage"]=="record" and
                r["split"]=="development" and r["recognition"]=="R4"}
    selections = EXP/"frame_stage/plan/methods.tsv"
    reference = {(r["dataset"],r["clip"],r["selection"]):r for r in read_rows(selections)}
    grid = EXP/"frame_stage/plan/runs.tsv"
    blocks = {(r["dataset"],r["clip_id"],r["part"],r["model"]):r for r in read_rows(grid)}
    jobs,schedules,totals = [],[],Counter()
    detector = parents.detector()
    for (ds,clip),entries in split.groups().items():
        print(ds,clip,flush=True)
        tables = {k:split.choose(ds,clip,k) for k in split.PARTS}
        for part,rows in tables.items():
            require(rows,"empty block")
            for m in "QG":
                one = split.location(ds,clip,part,m,"one-global").relative_to(EXP).as_posix()
                d = detector.location(ds,clip,part).relative_to(EXP).as_posix()
                require(one==d or part!="k2","different K2 run")
                ids = digest([r["frame_id"].replace(":","_") for r in rows])
                require(ids==blocks[ds,clip,part,m]["ordered_ids"], "noncanonical input order")
                full,local = naming(ds,clip) if part=="k2" else (name(ds,clip,part,m),)*2
                jobs.append(dict(dataset=ds,clip=clip,part=part,model=m,images=len(rows),one=one,detector=d,
                                 full=full,local=local,ordered_ids=ids,rows_hash=digest(rows)))
        for method in split.METHODS:
            selected = split.schedule(entries,method)
            origin = reference[ds,clip,method]
            require(digest([r["frame_id"] for r in selected])==origin["input_order"] and
                    digest([r["sha256"] for r in selected])==origin["ordered_png"],"selection mismatch")
            for m in "QG":
                for mode in MODES:
                    target = f"development/record/{method}/R4/{m}+D-{m}-{mode}/-/-"
                    if mode!="global-group":
                        totals[target] += len(selected)
                    else:
                        target = "paired-control"
                    schedules.append(dict(condition_id=target,arm="R4-"+m+"-"+mode,**origin))
    sums = Counter()
    for j in jobs:
        sums[j["part"]] += j["images"]
    require(totals.keys()==coverage and len(coverage)==24 and len(jobs)==112 and len(schedules)==504 and
            sums==dict(k2=4200,equal=2800,rest=26724,shuffle=4200),"missing conditions")
    files = {"blocks.tsv":assess.encode(jobs),"methods.tsv":assess.encode(schedules)}
    audit = dict(parts=dict(sums),new_blocks=sum(j["part"] in PARTS for j in jobs),
                 new_records=3*sum(j["images"] for j in jobs if j["part"] in PARTS),
                 totals=dict(totals),order={k:digest(v) for k,v in files.items()},
                 inputs={p.relative_to(EXP).as_posix():sha(p) for p in (condition_path,selections,grid)})
    files["summary.json"] = packed(audit)+b"\n"
    return files


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    a = p.parse_args()
    for k,v in design().items():
        split.save_or_compare(HERE/"plan"/k,v,a.save)
        print(k,digest(v))
