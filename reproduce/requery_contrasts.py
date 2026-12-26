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

def windows(frames):
    """Separate the shared I5 window from the earlier part of the same EgoViz video."""
    inside = set(frames["I5-Q"])
    entire = set(frames["I6-Q"])
    outside = entire-inside
    require(inside==set(frames["I5-G"]) and len(inside)==150 and len(outside)==420 and
            inside<entire and all(set(records)==entire for method,records in frames.items()
                                  if method.startswith("I6-")),"different time windows")
    require(max(frames["I6-Q"][i]["time"] for i in outside)<14000==
            min(frames["I6-Q"][i]["time"] for i in inside),"wrong window boundary")
    parts, checks = [], []
    for method in sorted(frames):
        for label,ids in [("before",outside),("shared",inside)]:
            if label=="before" and method.startswith("I5-"):
                continue
            records = [frames[method][i] for i in sorted(ids)]
            states = Counter(r["status"] for r in records)
            parts.append(dict(method=method,window=label,frames=len(records),
                              first_ms=min(r["time"] for r in records),last_ms=max(r["time"] for r in records),
                              valid=states["ok"],invalid=states["invalid"],truncated=states["truncated"],
                              nonempty=sum(r["observations"]>0 for r in records),
                              with_parent=sum(r["parents"]>0 for r in records),
                              unknown_with_parent=sum(r["unknown_with_parent"]>0 for r in records),
                              seconds=round(math.fsum(r["seconds"] for r in records),3)))
    for m in "QG":
        same = Counter()
        for i in sorted(inside):
            a,b = frames["I5-"+m][i],frames["I6-"+m][i]
            require(a["wire"]==b["wire"] and a["attempt"]!=b["attempt"] and a["time"]==b["time"],
                    "not a repeat request")
            ok = a["status"]==b["status"]=="ok"
            same.update(dict(text_equal=a["text"]==b["text"],state_equal=a["status"]==b["status"],
                             both_ok=ok,same_list=ok and a["normalized"]==b["normalized"],
                             only_i5=a["status"]=="ok" and not ok,only_i6=b["status"]=="ok" and not ok))
        checks.append(dict(model=m,total=len(inside),**same))
    return parts,checks


def parent_fields(items):
    """Describe literal placeholders in the original response. Never alter or rescore it."""
    parents = {x["parent"].strip().casefold() for x in items if x["parent"].strip()}
    if not parents:
        return "unnamed"
    if parents!={"unknown"}:
        return "other_text"
    if any(x["predicate"]!="unknown" for x in items):
        return "literal_with_relation"
    if any(x["parent_bbox"]!=[0,0,0,0] for x in items):
        return "literal_with_box"
    return "literal_zero_unknown"


def literal_report(group,folder,plan,frames,original,save):
    import hashlib
    import re
    from diagnose_recognition import ROOT
    source = (ROOT/("experiments/016/runs" if group=="box" else "experiments/016/i5_bridge/.local/runs")
              if original else ROOT/".local/recognition-016/runs")/plan["run"]
    require(source==source.resolve() and hashlib.sha256((source/"manifest.json").read_bytes()).hexdigest()==
            plan["manifest"],"wrong archived run")
    totals = []
    for method in plan["methods"]:
        tally = Counter()
        invalid = 0
        for x in frames[method].values():
            if x["status"]!="invalid":
                continue
            invalid += 1
            aid = x["attempt"]
            require(re.fullmatch("[0-9a-f]{32}",aid),"invalid attempt ID")
            path = source/"raw"/aid[:2]/aid/"response.bin"
            require(path.resolve()==path,"untrusted response path")
            data = path.read_bytes()
            require(hashlib.sha256(data).hexdigest()==x["response"],"changed raw response")
            choice, = json.loads(data)["choices"]
            text = choice["message"]["content"]
            require(hashlib.sha256(text.encode()).hexdigest()==x["text"],"different model text")
            if x["list_decoded"]:
                items = json.loads(text)["items"]
                require(isinstance(items,list) and len(items)==x["listed"] and
                        sum(bool(o["parent"].strip()) for o in items)==x["named_parent"],"different item list")
                tally[parent_fields(items)] += 1
            else:
                tally["undecoded"] += 1
        require(sum(tally.values())==invalid,"incomplete invalid-response partition")
        totals.append(dict(method=method,invalid=invalid,**{k:tally[k] for k in (
            "literal_zero_unknown","literal_with_box","literal_with_relation","other_text","unnamed","undecoded")}))
    compare(folder,{"parent_fields.tsv":tsv(totals)},save)
    print(group,sum(x["invalid"] for x in totals),"invalid outputs checked for literal parent fields")


def summaries(group,save,raw=False,original=False):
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
    reports = {"method_pairs.tsv":tsv(pairs),"overlap.tsv":tsv(positions),"formats.tsv":tsv(errors)}
    if group=="box":
        parts, checks = windows(frames)
        reports.update({"windows.tsv":tsv(parts),"repeat.tsv":tsv(checks)})
    compare(folder,reports,save)
    if raw:
        literal_report(group,folder,plan,frames,original,save)
    print(group,len(pairs),"contrasts,",len(positions),"box comparisons,",len(errors),"format groups")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups",nargs="+",choices=("box","desk"))
    parser.add_argument("--save",action="store_true")
    parser.add_argument("--raw",action="store_true",help="also verify the parent fields against raw responses")
    parser.add_argument("--original",action="store_true",help="use the original run tree for --raw")
    opt = parser.parse_args()
    require(not opt.original or opt.raw,"use --raw for the original trial")
    for group in opt.groups:
        summaries(group,opt.save,opt.raw,opt.original)
