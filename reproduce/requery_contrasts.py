"""Recount unassisted and candidate-guided replies on the same frames. No identity labels."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
from itertools import combinations
import json
import math

from diagnose_recognition import compare, require, tsv
import requery_inputs as reg

ISSUES = ("parent_zero","unknown_with_parent","uncoupled_parent","missing_label","zero_child")


def flags(response):
    ok = response["status"]=="ok"
    return dict(accepted=ok,nonempty=ok and bool(response["observations"]),
                parent=ok and bool(response["parents"]),invalid=response["status"]=="invalid",
                truncated=response["status"]=="truncated",parent_zero=bool(response["parent_zero"]))


def overlap(a,b):
    def area(x):
        return max(x[2]-x[0],0)*max(x[3]-x[1],0)
    inter = area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])])
    return inter/(area(a)+area(b)-inter) if inter else 0.


def agreement(left,right):
    common = [(a,b) for a in left for b in right if overlap(a["bbox"],b["bbox"])>=.5]
    parent = [(a,b) for a,b in common if a["parent_bbox"] and b["parent_bbox"]
              and a["predicate"]==b["predicate"] and overlap(a["parent_bbox"],b["parent_bbox"])>=.5]
    return dict(both_nonempty=int(bool(left) and bool(right)),
                shared_box=int(bool(common)),shared_relation=int(bool(parent)))


def paired(a,b,records,items):
    ids = set(records[a]) & set(records[b])
    require(ids and set(records[a])==set(records[b]),"mismatched time scopes")
    totals = Counter()
    outcomes = defaultdict(Counter)
    for fid in sorted(ids):
        ra,rb = records[a][fid],records[b][fid]
        left,right = flags(ra),flags(rb)
        require(ra["time"]==rb["time"] and ra["attempt"]!=rb["attempt"],"shared or displaced reply")
        for key,hit in left.items():
            outcomes[key][hit,right[key]] += 1
        totals.update(agreement(items[a,fid],items[b,fid]))
    for k,counts in outcomes.items():
        yield dict(a=a,b=b,metric=k,n=len(ids),both=counts[True,True],only_a=counts[True,False],
                   only_b=counts[False,True],neither=counts[False,False])
    yield dict(a=a,b=b,n=len(ids),**totals)


def validate_register(group):
    plan,data = reg.inputs(group)
    reg.verify(group,plan,data)
    folder = reg.DEST/group
    with gzip.open(folder/"answers.jsonl.gz","rt",encoding="utf8") as f:
        answers = [json.loads(line) for line in f]
    require([a["method"] for a in answers]==plan["methods"] and all(
        a["question"]==plan["question"] and a["run_id"]==plan["run"] for a in answers),"wrong answers")
    frames = {}
    index = {}
    targets = {k["task"]:k for k in data if not k["task"].startswith("D/")}
    with gzip.open(folder/"responses.tsv.gz","rt",newline="",encoding="utf8") as f:
        for x in csv.DictReader(f,delimiter="\t"):
            for key in ("time","overflow","observations","parents","list_decoded","listed",
                        "named_parent","tokens",*ISSUES):
                x[key] = int(x[key])
            x["seconds"] = float(x["seconds"])
            index_id = x["method"]+"/"+plan["question"]["query_id"]+"/"+x["frame"]
            require(index_id in targets and index_id not in index,"foreign or repeated response")
            spec = targets[index_id]
            require(x["wire"]==spec["wire"] and x["time"]==spec["milliseconds"] and
                    x["status"] in ("ok","invalid","truncated") and x["overflow"] in (0,1)
                    and 0<=x["parents"]<=x["observations"]<=x["listed"]
                    and 0<=x["named_parent"]<=x["listed"] and x["list_decoded"] in (0,1)
                    and (x["list_decoded"] or not x["listed"]) and
                    all(0<=x[key]<=x["listed"] for key in ISSUES) and
                    (x["status"]=="ok" or not (x["observations"] or x["overflow"])) and
                    (x["status"]!="ok" or x["observations"]==x["listed"]) and
                    math.isfinite(x["seconds"]) and x["seconds"]>=0,"bad counts or input digest")
            frames.setdefault(x["method"],{})[x["frame"]] = x
            index[index_id] = x
    require(index.keys()==targets.keys() and len({x["attempt"] for x in index.values()})==len(index),
            "incomplete or reused trials")
    return folder,plan,answers,frames


def answer_items(plan,answers,frames):
    items = defaultdict(list)
    used = set()
    for a in answers:
        method = a["method"]
        records = frames[method]
        require(len(records)==a["scope_frames"] and len(a["failed_seed_frames"])==plan["missing_seed_frames"],
                "wrong number of records or missing seeds")
        bad = {x["method"]+"/"+plan["question"]["query_id"]+"/"+x["frame"] for x in records.values()
               if x["status"]!="ok" or x["overflow"]}
        require(bad==set(a["failed_or_limited"]) and (not (bad or a["failed_seed_frames"]) or
                a["state"]=="incomplete"),"failures disappeared")
        for track in a["ranked"]:
            evidence = track["evidence"]
            require(evidence and track["last"]==evidence[-1] and track["sightings"]==len(evidence),
                    "unexpected track")
            for o in evidence:
                k = o["frame_id"]
                ref = records[k]
                require(ref["status"]=="ok" and ref["time"]==o["t_ms"] and
                        o["task_id"]==method+"/"+plan["question"]["query_id"]+"/"+k and
                        o["source_ref"]=="raw/"+ref["attempt"][:2]+"/"+ref["attempt"]+"/output.json" and
                        (method,k,o["id"]) not in used,"untraceable observation")
                used.add((method,k,o["id"]))
                for rect in [o["bbox"]]+([o["parent_bbox"]] if o["parent_bbox"] is not None else []):
                    l,t,r,b = rect
                    require(0<=l<r<=1 and 0<=t<b<=1,"invalid output coordinates")
                items[method,k].append(o)
        for f,row in records.items():
            observed = items[method,f]
            require(len(observed)==row["observations"] and sum(bool(x["parent"]) for x in observed)==row["parents"],
                    "wrong accepted output count")
    return items

def summaries(group,save):
    folder,plan,answers,frames = validate_register(group)
    items = answer_items(plan,answers,frames)
    pairs,positions,errors = [],[],[]
    for a,b in combinations(plan["methods"],2):
        if a.startswith("I5-")!=b.startswith("I5-"):
            continue
        *values,shared = paired(a,b,frames,items)
        pairs.extend(values)
        positions.append(shared)
    for method in plan["methods"]:
        grouped = defaultdict(list)
        for row in frames[method].values():
            grouped[row["status"],row["error"] or "NA"].append(row)
        for (state,error),lst in sorted(grouped.items()):
            errors.append(dict(method=method,state=state,error=error,n=len(lst),
                               lists=sum(x["list_decoded"] for x in lst),
                               **{k:sum(x[k]>0 for x in lst) for k in ISSUES}))
    require(len(positions)==(7 if group=="box" else 1) and len(pairs)==6*len(positions),"missing comparison")
    compare(folder,{"method_pairs.tsv":tsv(pairs),"overlap.tsv":tsv(positions),"formats.tsv":tsv(errors)},save)
    print(group,len(pairs),"contrasts,",len(positions),"box comparisons,",len(errors),"format groups")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups",nargs="+",choices=("box","desk"))
    parser.add_argument("--save",action="store_true")
    opt = parser.parse_args()
    for group in opt.groups:
        summaries(group,opt.save)
