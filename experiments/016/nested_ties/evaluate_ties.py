"""Score sealed rankings on the exact annotated frame IDs. Unknown cases get no correctness flags."""
from collections import defaultdict
from pathlib import Path
import argparse
import csv
import io
from inputs import (HERE,REPORT,LOCAL,METRICS,POLICIES,LIMIT,D,CONDITIONS,v,old,read,require,sha,digest,
                    gzrows,fixed)
import ties


def unique(hits):
    return list(dict.fromkeys(h["frame_id"] for h in hits))


def join(row,parent,baseline):
    hits=parent["hits"]
    order=[hits[i] for i in row["order"]]
    ids=unique(order)
    original=unique(hits)
    refs=baseline["refs"]
    group=baseline["group"].split("/")[-1]
    flags=baseline["flags"]
    require(bool(refs)==(group!="unknown"),"unknown labels leaked")
    slot=unique([hits[i] for i in row["possible"]])
    size=len(row["values"])
    require(not ids or ids[0] in slot,"outside top group")
    first=order[0] if order else {}
    tied=sum(row["values"][i]==row["values"][row["order"][0]] for i in row["possible"]) if order else 0
    out=dict(condition=row["condition"],policy=row["policy"],method=row["method"],id=row["id"],group=group,
             candidates=len(order),frames=len(ids),top_hits=size,top_frames=len(unique(hits[:size])),
             can_be_first=len(slot),metric_top_ties=tied,top3="|".join(ids[:3]) or "-",
             first_object=first.get("object_id","-"),label=first.get("label","-"),
             changed_object=int(bool(ids) and row["order"][0]!=0),
             changed_frame=int(ids[:1]!=original[:1]),changed_top3=int(ids[:3]!=original[:3]),
             id_top3="|".join(original[:3]) or "-",reachable="|".join(slot) or "-",
             references="|".join(refs) or "-")
    if refs:
        where=next((i for i,k in enumerate(ids,1) if k in refs),None)
        out["rank"]=where or "-"
        out["reachable_hit"]=int(bool(set(slot)&set(refs)))
        for k in (1,3):
            out[f"hit{k}"]=int(bool(set(ids[:k]) & set(refs)))
            out[f"delta{k}"]=out[f"hit{k}"]-flags[f"top{k}"]
        require(out["hit1"]<=out["reachable_hit"],"impossible top result")
        if row["method"]=="id":
            require(where==baseline["rank"] and ids[:3]==baseline["top"] and
                    out["delta1"]==out["delta3"]==0,"ID ordering changed")
    require(int(bool(ids))==flags["returned"] and int(out["top_frames"]>1)==flags["tied"],"set changed")
    return out


def group(rows):
    groups=defaultdict(list)
    for row in rows:
        key=row["condition"],row["policy"],row["method"]
        groups[(*key,row["group"])].append(row)
        if row["group"]!="unknown":
            groups[(*key,"scored")].append(row)
    grouped=[]
    for (c,policy,method,status),items in groups.items():
        require(len(items)==dict(visible=6,parent_only=3,scored=9,unknown=3)[status],"missing questions")
        summary=dict(condition=c,policy=policy,method=method,group=status,n=len(items),
                     returned=sum(bool(x["frames"]) for x in items),
                     tied=sum(x["top_frames"]>1 for x in items),
                     movable=sum(x["can_be_first"]>1 for x in items),
                     metric_tie=sum(x["metric_top_ties"]>1 for x in items),
                     new_object=sum(x["changed_object"] for x in items),
                     new_frame=sum(x["changed_frame"] for x in items),
                     new_top3=sum(x["changed_top3"] for x in items))
        if status!="unknown":
            summary["reachable"]=sum(x["reachable_hit"] for x in items)
            for k in (1,3):
                summary[f"top{k}"]=sum(x[f"hit{k}"] for x in items)
                for reason,delta in (("gain",1),("loss",-1)):
                    ids=[x["id"] for x in items if x[f"delta{k}"]==delta]
                    summary[f"{reason}{k}"]=len(ids)
                    summary[f"{reason}{k}_ids"]="|".join(ids) or "-"
        grouped.append(summary)
    require(len(grouped)==len(CONDITIONS)*len(POLICIES)*len(METRICS)*4,"incomplete groups")
    return grouped


def tsv(rows):
    fh=io.StringIO()
    fields=list(dict.fromkeys(k for row in rows for k in row))
    writer=csv.DictWriter(fh,fieldnames=fields,delimiter="\t",lineterminator="\n",restval="-")
    writer.writeheader()
    writer.writerows(rows)
    return fh.getvalue().encode()


def calculate(raw=False):
    ranks,source=ties.verify(False)
    if raw:
        old.run("d","score",False)
    base=gzrows(D/"cases.jsonl.gz")
    metrics,again=old.score(gzrows(D/"rankings.jsonl.gz"))
    require(again==base and metrics==read(D/"summary.json")["metrics"],"baseline assessment changed")
    lookup={(r["group"].split("/")[1],r["id"]):r for r in base
            if r["group"].startswith("library/") and "/container/text/" in r["group"]}
    require(len(lookup)==48,"previous baselines")
    records=[join(r,source[r["parent"]],lookup[r["condition"],r["id"]]) for r in ranks]
    require(len(records)==len({(r["condition"],r["policy"],r["method"],r["id"]) for r in records})==LIMIT,
            "duplicate case")
    groups=group(records)
    outputs={"cases.tsv":tsv(records),"summary.tsv":tsv(groups),
             "scored.tsv":tsv([r for r in groups if r["group"]=="scored"])}
    proof=dict(seal=sha(REPORT/"sealed.json"),baseline=sha(D/"cases.jsonl.gz"),original=sha(D/"summary.json"),
               questions=sha(old.MEDIA/"queries.jsonl"),program=sha(Path(__file__)),
               files={k:digest(b) for k,b in outputs.items()},ground_truth="AI frame cues; no physical answers")
    return outputs,proof


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("save","verify"))
    cli.add_argument("--raw",action="store_true")
    args=cli.parse_args()
    results,proof=calculate(args.raw)
    if args.action=="save":
        with v.lock(LOCAL/"writer.lock"):
            for k,data in results.items():
                fixed(REPORT/k,data)
            fixed(REPORT/"proof.json",proof)
    require(read(REPORT/"proof.json")==proof and all((REPORT/k).read_bytes()==v for k,v in results.items()),
            "different evaluation")
    print("checked",LIMIT,"rows against 48 exact ID baselines")
