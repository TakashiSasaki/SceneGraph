"""Compare count caps and direct replies with mask-derived visible references."""
import argparse
import csv
from collections import Counter
import io
import gzip
import json
import sys
import select_counts as sc
from select_counts import HERE,need

sys.path.insert(0,str(HERE.parent/"detector"))
import dense_metrics as m


def table(rows):
    out=io.StringIO()
    w=csv.DictWriter(out,list(rows[0]),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def compare(base,trial):
    need([x["id"] for x in base]==[x["id"] for x in trial],"unaligned")
    both=[(a,b) for a,b in zip(base,trial) if a["ok"] and b["ok"]]
    need(all(b["geometry"]<=a["geometry"] and b["typed"]<=a["typed"] for a,b in both),"not a subset")
    wins=[(a,b) for a,b in both if a["error"]>b["error"]]
    return dict(paired=len(both),better=len(wins),worse=sum(a["error"]<b["error"] for a,b in both),
                improved_keep_location=sum(a["geometry"]==b["geometry"] for a,b in wins),
                improved_keep_typed=sum(a["typed"]==b["typed"] for a,b in wins),
                lost_geo=sum(a["geometry"]-b["geometry"] for a,b in both),
                lost_typed=sum(a["typed"]-b["typed"] for a,b in both))


def measures(ids,docs,direct):
    summary=[]
    detail=[]
    for i in ids:
        row=docs[i]
        for method in sc.METHODS[1:]:
            answer=direct[i,method]
            p=answer["count"]
            truth=len(row["objects"])
            detail.append(dict(id=i,scene=row["scene"],band=row["band"],method=method,
                task=answer["task_id"],status=answer["outcome"],actual=truth,predicted=p if p is not None else "-",
                exact=int(p==truth),error=abs(p-truth) if p is not None else "-",
                seconds=answer["evidence"]["duration_s"]))
    for band in ["all",*sorted({row["band"] for row in detail})]:
        for method in sc.METHODS[1:]:
            rows=[r for r in detail if r["method"]==method and (band=="all" or r["band"]==band)]
            good=[r for r in rows if r["status"]=="ok"]
            summary.append(dict(band=band,method=method,n=len(rows),ok=len(good),
                    expected=sum(r["actual"] for r in rows),predicted=sum(r["predicted"] for r in good),
                    exact=sum(r["exact"] for r in good),mae=sum(r["error"] for r in good)/len(good) if good else "-",
                    under=sum(r["actual"]>r["predicted"] for r in good),
                    over=sum(r["actual"]<r["predicted"] for r in good),
                    seconds=sum(r["seconds"] for r in rows)))
    return detail,summary


def main(save=False):
    choices,direct=sc.run()
    expected=json.loads(sc.checked(sc.SOURCE.parent/"results/proof.json",
                  "475e5dfb1beb78c7bddd968bed1fc526599af6d014ffb68c43c193139ea24937"))
    archive=sc.checked(sc.SOURCE.parent/"results/images.jsonl.gz",expected["files"]["images.jsonl.gz"])
    prior={(r["condition"],r["id"]):r for r in map(json.loads,gzip.decompress(archive).splitlines())}
    raw=sc.checked(HERE.parents[1]/"dense_media/reference.jsonl",
                   "aa254aee3bd6f194250148db26be77927c94e3071b72c8fb8c21ff2dd945422e")
    docs={r["id"]:r for r in map(json.loads,raw.splitlines())}
    bykey={}
    for c in choices:
        val=m.evaluate(c,docs[c["id"]])
        if c["method"]=="none":
            old=prior[c["condition"],c["id"]]
            need(all(v==old[k] for k,v in val.items() if k not in ("suppressed","ambiguous","clipped","omitted")),
                 "baseline mismatch")
        val["method"]=c["method"]
        bykey[c["condition"],c["method"],c["id"]]=val
    need(len(bykey)==640,"incomplete")
    summary=[]
    for condition in sc.SCOPE:
        for method in sc.METHODS:
            get=lambda policy:[bykey[condition,policy,k] for k in sorted(docs)]
            result=get(method)
            measures_row=m.summarize_rows(result)
            for name in ("suppressed","ambiguous","clipped","omitted","over_cap"):
                del measures_row[name]
            summary.append(dict(condition=condition,method=method,**measures_row,**compare(get("none"),result)))
    detail,counts=measures(sorted(docs),docs,direct)
    direct_stats=json.loads((sc.DIRECT/"summary.json").read_bytes())["groups"]
    for row in counts:
        if row["band"]=="all":
            orig=direct_stats[row["method"]+"/total"]
            need(all(orig[k]==row[k] for k in ("exact","mae")) and orig["returned"]==row["ok"],"counts")
    print(sc.store("caps.tsv",table(summary),save))
    print(sc.store("images.jsonl.gz",sc.gz(bykey.values()),save))
    print(sc.store("direct.tsv",table(detail),save))
    print(sc.store("direct_by_band.tsv",table(counts),save))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--save",action="store_true")
    main(**vars(p.parse_args()))
