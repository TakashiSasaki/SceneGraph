"""Trace incomplete record pairs back to the exact calls in a cumulative ZIP."""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path
import sys
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"018"))
from capture import RECORDS, read, require, sha
from stage_archive import process, rows


def summarize(rid,offline=False):
    req=read(RECORDS/rid/"submission.json")["request"]
    n=req["number"]
    prev=RECORDS/req["previous"]
    old={json.loads(line)["task_id"] for line in gzip.open(prev/f"graphs-{n:04d}.jsonl.gz","rb")}
    archive=process(rid,n,offline=offline)
    return trace(archive,rid,n,old)


def trace(archive,rid,n,old,include_attempt=False):
    """Deduplicate a shared upstream incident across the two output graphs."""
    with zipfile.ZipFile(archive) as z:
        tasks={r["task_id"]:r for r in rows(z,"tasks")}
        found={}
        for graph in rows(z,"predictions"):
            if graph["task_id"] in old or graph["outcome"]=="ok":continue
            result=json.loads(z.read(graph["source_ref"]))["result"] or {}
            for issue in result.get("incomplete",[]):
                key=issue["task"]
                t=tasks[key]
                attempt=t["selected_attempt_id"]
                ref=f"raw/{attempt[:2]}/{attempt}/output.json"
                raw=z.read(ref)
                out=json.loads(raw)
                r=out["result"] or {}
                data=r.get("data") or {}
                d=dict(run=rid,job=n,frame=graph["id"],task=key,reason=issue["reason"],
                       outcome=out["outcome"],items=len(r.get("items",[])),more=data.get("more","-"),
                       hit_limit=r.get("hit_limit","-"),tokens=(r.get("usage") or {}).get("completion_tokens","-"),
                       output_sha256=sha(raw))
                if include_attempt:d["attempt"]=attempt
                prior=found.setdefault((graph["id"],key,issue["reason"]),(d,set()))
                require(prior[0]==d,"different root cause for one task")
                prior[1].add(graph["condition"])
    return [dict(d,arms=",".join(sorted(a))) for d,a in found.values()]


def check(rid,offline,write):
    results=summarize(rid,offline)
    target=RECORDS/rid/"incomplete-tasks.tsv"
    if results:
        buf=io.StringIO()
        writer=csv.DictWriter(buf,fieldnames=results[0],delimiter="\t",lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
        raw=buf.getvalue().encode()
        if write:
            with target.open("xb") as f:f.write(raw)
        require(target.read_bytes()==raw,"stale limit table")
    else:require(not target.exists(),"unexpected limit table")
    print(rid,"new incomplete task links",len(results),"images",len({x["frame"] for x in results}))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("run")
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--write",action="store_true")
    a=cli.parse_args()
    require(a.run.startswith("sg021-") and Path(a.run).name==a.run,"run ID")
    check(a.run,a.offline,a.write)
