"""Pair all YCB-V methods on the same 120 observations, 15 clip queries or 10 product queries."""
import argparse
from collections import defaultdict
import csv
import gzip
import io
from itertools import combinations
import json
from pathlib import Path

from restore import ROOT, require

BASE = ROOT/"experiments/016"
OUT = ROOT/"reproduce/inventory/household-v1"
REPORT = BASE/"household_eval/reports/common-complete-v1"


def tabular(rows):
    f = io.StringIO()
    writer = csv.DictWriter(f,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue().encode("utf8")


def pairs(group,points,n):
    """All failed runs stay in the denominator. An unannotated query never enters the denominator."""
    for a,b in combinations(sorted(points),2):
        x,y = points[a],points[b]
        require(len(x)==n and x.keys()==y.keys(),"cohorts differ")
        i = {k for k,v in x.items() if v}
        j = {k for k,v in y.items() if v}
        yield dict(**group,a=a,b=b,n=n,both=len(i&j),only_a=len(i-j),only_b=len(j-i),
                   neither=n-len(i|j),b_minus_a=len(j)-len(i))


def masks():
    def table(name):
        with (REPORT/name).open(encoding="utf-8-sig",newline="") as f:
            return list(csv.DictReader(f))
    totals = {x["condition"]:x for x in table("totals.csv")}
    require(len(totals)==14,"wrong number of recognition methods")
    fields = ["matched","kind_hit","product_hit","specific_hit"]
    by = {field:defaultdict(dict) for field in fields}
    for row in table("correspondence.csv"):
        if row["status"]=="unassigned":
            continue
        require(row["status"] in ("matched","failed","missed") and int(row["visible_pixels"])>0,
                "unexpected observation")
        key = (row["frame_id"],row["object_id"])
        for field in fields:
            entries = by[field][row["condition"]]
            require(key not in entries,"duplicate observation")
            entries[key] = row["status"]=="matched" if field=="matched" else row[field]=="True"
    results = []
    for field,points in by.items():
        require(points.keys()==totals.keys() and
                all(sum(v.values())==int(totals[k][field]) for k,v in points.items()),"different mask total")
        results.extend(pairs({"metric":field},points,120))
    return tabular(results)


def names():
    with (REPORT/"correspondence.csv").open(encoding="utf-8-sig",newline="") as f:
        by = defaultdict(dict)
        for x in csv.DictReader(f):
            if x["status"]=="matched":
                by[x["condition"]][x["frame_id"],x["object_id"]] = x
    baseline = by["R2-D"]
    aligned = []
    for method in ("R3-Q","R3-G"):
        candidate = by[method]
        require(baseline.keys()==candidate.keys(),"position sets differ, compare membership first")
        for key,a in sorted(baseline.items()):
            b = candidate[key]
            require(a["gt_name"]==b["gt_name"] and a["pred_bbox"]==b["pred_bbox"],
                    "different object or coordinates")
            aligned.append(dict(condition=method,frame=key[0],object_id=key[1],truth=a["gt_name"],
                                candidate=a["pred_label"],checked=b["pred_label"],
                                changed=int(a["pred_label"]!=b["pred_label"]),before_kind=a["kind_hit"],
                                after_kind=b["kind_hit"],box_iou=a["iou"]))
    return tabular(aligned)


def details(path):
    with gzip.open(path,"rb") as f:
        for line in f:
            yield json.loads(line)


def retrieval():
    points = defaultdict(lambda:defaultdict(dict))
    def add(label,scope,metric,key,hit):
        condition,level,method,alias = label.rsplit("/",3)
        cell = points[scope,level,method,alias,metric][condition]
        require(key not in cell,"duplicate search")
        cell[key] = hit

    for split in ("solo","mix"):
        name = "household-rank-"+split+"-v1"
        def report(suffix):
            return json.loads((BASE/"measurements"/(name+suffix+".json")).read_bytes())
        local = report("")["totals"]
        glob = report("-global")["scores"]
        for x in details(BASE/"runs"/name/"assessments.jsonl.gz"):
            if x["latest_frame"] is None:
                continue
            label = "/".join(str(x[k]) for k in ("condition","level","method","alternate"))
            for rank,prefix in (("position",""),("latest_position","last_")):
                for k in (1,3):
                    add(label,"within",prefix+"top"+str(k),(x["clip"],x["q"]),0<(x[rank] or 99999)<=k)
        for x in details(BASE/".local"/(name+"-global")/"assessment.jsonl.gz"):
            label,gate = x["group"].rsplit("/",1)
            if gate=="any" and x["metrics"]["positive"]:
                for metric in ("top1","top3","top1_clip","diverse3","exact_set"):
                    add(label,"across",metric,x["q"],bool(x["metrics"][metric]))
        for label,agg in local.items():
            condition,level,method,alias = label.rsplit("/",3)
            g = glob[label+"/any"]
            require((agg["annotated"],agg["unannotated"],g["positive"],g["unknown"])==(15,48,10,11),
                    "unexpected reference counts")
            for scope,table,metrics in (
                    ("within",agg,("top1","top3","last_top1","last_top3")),
                    ("across",g,("top1","top3","top1_clip","diverse3","exact_set"))):
                for key in metrics:
                    require(sum(points[scope,level,method,alias,key][condition].values())==table[key],
                            "search total differs")
    paired,totals = [],[]
    require(len(points)==144,"missing search summary")
    for (scope,level,method,alias,metric),methods in sorted(points.items()):
        require(len(methods)==15,"missing pipeline")
        group = dict(scope=scope,level=level,method=method,alternate=alias,metric=metric)
        n = 15 if scope=="within" else 10
        for condition,data in sorted(methods.items()):
            totals.append(dict(**group,condition=condition,hits=sum(data.values()),n=n))
        paired.extend(pairs(group,methods,n))
    return tabular(totals),tabular(paired)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save",action="store_true")
    ap.add_argument("--masks-only",action="store_true",help="read Git-tracked records only")
    opt = ap.parse_args()
    tables = {"observation-pairs.tsv":masks(),"verification-labels.tsv":names()}
    if not opt.masks_only:
        counts,matched = retrieval()
        tables.update({"search.tsv":counts,"search-pairs.tsv.gz":matched})
    for name,data in tables.items():
        path = OUT/name
        if opt.save and not path.exists():
            OUT.mkdir(exist_ok=True)
            with path.open("xb") as file:
                file.write(gzip.compress(data,mtime=0) if name.endswith(".gz") else data)
        saved = path.read_bytes()
        require((gzip.decompress(saved) if name.endswith(".gz") else saved)==data,"different "+name)
        print(name,len(data.splitlines())-1,"matched")


if __name__=="__main__":
    main()
