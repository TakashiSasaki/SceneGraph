"""Describe cross-label concentration without discarding any predictions."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
from record import HERE,sha,read,stream_rows,packed,digest,d
from replay import TRUTH,store


def rates(seq,ref,cut):
    nodes=seq["nodes"]
    def matches(n):
        return [q for q in nodes if d.iou(q["bbox"],n["bbox"])>=cut]
    best=max(nodes,key=lambda n:len({m["label"] for m in matches(n)}),default=None)
    near=matches(best) if best else []
    negative=[n for n in nodes if n["label"] in ref["absent"]]
    overlap=sum(any(d.iou(n["bbox"],q["bbox"])>=.5 for q in ref["boxes"]) for n in negative)
    return dict(id=seq["id"],condition=seq["method"],iou=f"{cut:.2f}",status=seq["status"],
                candidate=best["id"] if best else "-",anchor_label=best["label"] if best else "-",
                classes=len({x["label"] for x in near}),negative=len(negative),negative_on_known=overlap,
                ids="|".join(n["id"] for n in near) or "-",labels="|".join(n["label"] for n in near) or "-",
                overlaps="|".join(f'{d.iou(n["bbox"],best["bbox"]):.6f}' for n in near) or "-")


def main(scope,save):
    path=HERE/("reports/detector" if scope=="detector" else "batches/reports")
    receipt=read(path/"receipt.json")
    records=path/"records.jsonl.gz"
    if sha(records)!=receipt["files"][records.name] or receipt["truth"]!=sha(TRUTH):
        raise ValueError("different archive")
    refs={r["id"]:r for r in stream_rows(TRUTH)}
    with gzip.open(records) as f:
        pred=list(map(json.loads,f))
    arms=sorted({p["method"] for p in pred})
    if len(pred)!=len(refs)*len(arms) or len({(p["method"],p["id"]) for p in pred})!=len(pred):
        raise ValueError("incomplete predictions")
    rows=[rates(seq,refs[seq["id"]],t) for seq in pred for t in (.8,.95)]
    dest=io.StringIO()
    writer=csv.DictWriter(dest,list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    result=dest.getvalue().encode()
    by={}
    for arm in arms:
        by[arm]={}
        for t in ("0.80","0.95"):
            obs=[x for x in rows if x["condition"]==arm and x["iou"]==t]
            by[arm][t]=dict(classes=Counter(x["classes"] for x in obs),at_least_five=sum(x["classes"]>=5 for x in obs),
                             failed=sum(x["status"]!="ok" for x in obs),negative=sum(x["negative"] for x in obs),
                             negative_on_known=sum(x["negative_on_known"] for x in obs))
        print(arm,by[arm]["0.95"]["at_least_five"])
    out=packed(dict(receipt=sha(path/"receipt.json"),observations=digest(result),counts=by))+b"\n"
    store({"observations.tsv":result,"summary.json":out},HERE/"overlap"/scope,save)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("scope",choices=("detector","batches"))
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    main(a.scope,a.save)
