"""Measure PC/Kaggle overlap and estimate PC work equivalents with distinct calibration models."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime
import gzip
import io
import json

from capture import HERE,RECORDS,read,require
from direct import EGO, GAP
from matched import compare

def tab(name):
    with (HERE/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))

def seconds(b,e):return (e-b).total_seconds()
def instant(s):return datetime.fromisoformat(s)

def pc_intervals(source):
    intervals=[]
    for path in sorted(source.dest.glob("[QG]-*.jsonl.gz")):
        with gzip.open(path,"rb") as f:
            for row in map(json.loads,f):
                for trial in row["trials"]:
                    begin=instant(trial["start"]["utc"])
                    end=instant(trial["end"]["utc"])
                    duration=trial["end"]["duration_s"]
                    require(begin<=end and duration>=0,"negative PC call")
                    intervals.append((begin,end,duration))
    # Later GPU batches overlap the refinement stages. Use the definitive journal
    # after closure, and otherwise only contiguous, verified checkpoints.
    closed=source.dest/"closed/calls.tsv.gz"
    if closed.exists():
        with gzip.open(closed,"rt",encoding="utf-8",newline="") as f:
            for r in csv.DictReader(f,delimiter="\t"):
                if r["stage"] in ("verifyQ","verifyG") and r["finish"]!="no_candidates":
                    intervals.append((instant(r["start_utc"]),instant(r["end_utc"]),float(r["seconds"])))
    else:
        for model in "QG":
            through=0
            for path in sorted((source.dest/"refinement").glob("verify"+model+"-*.jsonl.gz")):
                with gzip.open(path,"rb") as f:
                    header=json.loads(next(f))
                    require(header.get("first",1)==through+1,"missing PC frames")
                    through=header["through"]
                    for row in map(json.loads,f):
                        events=row["events"]
                        if not events:continue
                        request,=[a for a in row["artifacts"] if a["metadata"]["kind"]=="request"]
                        if json.loads(request["text"]).get("no_candidates"):continue
                        intervals.append((instant(events["start"]["utc"]),instant(events["end"]["utc"]),
                                          events["end"]["duration_s"]))
            if through!=source.frames:break
    return intervals

def pc():
    intervals=sorted(pc_intervals(EGO)+pc_intervals(GAP))
    require(all(prev[1]<=nxt[0] for prev,nxt in zip(intervals,intervals[1:])),"overlap of PC calls")
    return intervals

def exposure(calls,begin,end):
    """Prorate calls at either boundary. Retain idle time in the wall clock."""
    require(end>begin,"nonpositive window")
    used=0
    count=0
    for a,b,duration in calls:
        if a>=end or b<=begin:continue
        count+=begin<b<=end
        if a<b:used+=duration*seconds(max(begin,a),min(end,b))/seconds(a,b)
    return (count,used,bool(calls and calls[0][0]<=begin and calls[-1][1]>=end))

def service(batches):
    """Integrate concurrent script counts without charging the elapsed time twice."""
    cuts=sorted({x for b in batches for x in (b["begin"],b["end"])})
    counts=defaultdict(float)
    for t,u in zip(cuts,cuts[1:]):
        k=sum(batch["begin"]<=t<batch["end"] for batch in batches)
        counts[k]+=seconds(t,u)
    require(max(counts)<=2 and seconds(cuts[0],cuts[-1])>0,"invalid script timeline")
    return cuts[0],cuts[-1],counts

def rates():
    index=tab("forecast/calls.tsv")
    data={}
    for model in "QG":
        rows=[x for x in index if x["model"]==model and x["mode"]=="staged"]
        tokens=sum(int(x["tokens"]) for x in rows)
        gen=sum(float(x["generation_s"]) for x in rows)
        gross=sum(float(x["seconds"]) for x in rows)
        require(tokens>0 and 0<gen<gross,"bad timing calibration")
        data[model]=(gen/tokens,(gross-gen)/len(rows))
    return data

def batch(rid,method,counts,unit_s,alt_s):
    r=read(RECORDS/rid/"result.json")
    require(r["success"] and r["run_id"]==rid and unit_s>0 and alt_s>0,"bad batch")
    return dict(run=rid,method=method,begin=instant(r["started_utc"]),end=instant(r["finished_utc"]),
                calls=counts,pc_eq_s=unit_s,alt_pc_eq_s=alt_s)

def batches():
    rates_pc=rates()
    hours={int(x["number"]):float(x["base_h"]) for x in tab("forecast/engineering-hours.tsv") if x["kind"]=="det"}
    rates_d={}
    for r in tab("throughput.tsv"):
        ds=r["dataset"]
        if ds not in rates_d:
            stats=compare(ds)
            rates_d[ds]=stats["pc"]["total_s"]/stats["requests"]
        rid=r["run"]
        n=int(r["queries"])
        parts=read(RECORDS/rid/"result.json")["outputs"]["parts"]
        yield batch(rid,"dino",n,rates_d[ds]*n,3600*sum(hours[x["number"]] for x in parts))
    if not (HERE/"stage-times.tsv").exists():return
    grouped=defaultdict(list)
    for row in tab("stage-times.tsv"):
        # This historical comparison uses Kaggle batch start/finish and GPU counts.
        if row["run"].startswith("sg018-"):grouped[row["run"]].append(row)
    for rid,rows in grouped.items():
        # Do not attribute all elapsed batch time until every job has passed archive inspection.
        staged=read(RECORDS/rid/"result.json")["outputs"]["staged"]
        if {x["number"] for x in staged}!={int(r["number"]) for r in rows}:continue
        count=0
        gen=other=0
        for r in rows:
            n=int(r["new_calls"])
            per_token,per_call=rates_pc[r["model"]]
            count+=n
            gen+=int(r["new_tokens"])*per_token
            other+=n*per_call
        yield batch(rid,"stage",count,gen+other,gen)

def stats(label,group,calls):
    a,b,spans=service(group)
    elapsed=seconds(a,b)
    n,used,covered=exposure(calls,a,b)
    est=sum(r["pc_eq_s"] for r in group)
    alt=sum(r["alt_pc_eq_s"] for r in group)
    def factor(v):return round((used+v)/elapsed,4) if covered else "-"
    return dict(group=label,observed_scripts=len(group),begin_utc=a.isoformat(),end_utc=b.isoformat(),
                wall_s=round(elapsed,3),one_script_s=round(spans[1],3),two_scripts_s=round(spans[2],3),
                gap_s=round(spans[0],3),pc_covered=covered,pc_requests_ended=n,pc_request_s=round(used,3),
                auxiliary_calls=sum(r["calls"] for r in group),estimated_pc_s=round(est,3),
                alternative_pc_s=round(alt,3),combined_equivalent=factor(est),alternative_equivalent=factor(alt))

def table(write=False):
    calls=pc()
    data=list(batches())
    rows=[]
    for key in ("dino","stage","all"):
        group=[r for r in data if key=="all" or r["method"]==key]
        if not group or (key=="all" and len({x["method"] for x in group})<2):continue
        rows.append(stats(key,group,calls))
        if key!="all":
            for r in group:rows.append(stats(r["run"],[r],calls))
    if not rows:return []
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=rows[0].keys(),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    dest=HERE/"parallel.tsv"
    if write:dest.write_bytes(buf.getvalue().encode())
    require(dest.read_bytes()==buf.getvalue().encode(),"stale parallel.tsv")
    return rows

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    for r in table(cli.parse_args().write):
        if r["group"] in ("stage","dino","all"):print(r)
