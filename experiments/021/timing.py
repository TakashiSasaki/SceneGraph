"""Account for staged GPU time from Git records only. Per-device seconds can overlap."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime
import gzip
import io
import json
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"018"))
from capture import RECORDS, read, require, sha


def stamp(s):
    t=datetime.fromisoformat(s.replace(" UTC","+00:00"))
    require(t.tzinfo is not None,"no zone")
    return t


def measure(rid,rows):
    folder=RECORDS/rid
    raw=(folder/"result.json").read_bytes()
    result=json.loads(raw)
    require(sha(raw)==read(folder/"outcome.json")["sha256"] and result["success"]
            and rid==result["run_id"],"result identity")
    out=result["outputs"]
    submission=read(folder/"submission.json")
    devices=result["device"]
    slots=len(devices)
    active={str(x["gpu"]) for x in out["staged"]}
    require(1<=len(active)<=slots and len(out["lanes"])==len(active)
            and active<={str(d["index"]) for d in out["devices"]},"lane assignment")
    grouped={x["number"]:x for x in out["staged"]}
    require(len(rows)==len(grouped)==len(out["staged"]) and
            {int(row["number"]) for row in rows}==set(grouped),"job count")
    elapsed=result["elapsed_s"]
    start,end=map(stamp,(result["started_utc"],result["finished_utc"]))
    require(elapsed>0 and abs((end-start).total_seconds()-elapsed)<1,"wall time")
    intervals=defaultdict(list)
    for row in rows:
        job=grouped[int(row["number"])]
        a,b=stamp(row["started"]),stamp(row["ended"])
        require(row["run"]==rid and start<=a<=b<=end and
                abs((b-a).total_seconds()-job["run_s"])<1 and
                abs(float(row["run_s"])-job["run_s"])<0.01 and
                float(row["load_s"])+float(row["new_request_s"])<=job["run_s"]+0.1,
                "stage timing")
        intervals[str(job["gpu"])].append((a,b))
    for spans in intervals.values():
        spans.sort()
        require(all(a[1]<=b[0] for a,b in zip(spans,spans[1:])),"overlapping jobs on one device")
    def total(field):
        return sum(float(row[field]) for row in rows)
    worker_seconds=slots*elapsed
    def sec(x):
        return round(x,3)
    colab=rid.startswith("sg021-")
    stamp0=submission["launched_utc" if colab else "accepted"]
    return dict(run=rid,platform="Colab" if colab else "Kaggle",start=result["started_utc"],
                devices=" | ".join(devices),allocated=slots,used=len(active),jobs=len(rows),
                cached=int(bool(submission.get("request",{}).get("reuse"))),
                submit_or_launch_to_start_s=sec((start-stamp(stamp0)).total_seconds()),
                worker_s=sec(elapsed),checkout_s=sec(result["checkout_s"]),prepare_s=sec(out["prepare_s"]),
                device_s=sec(worker_seconds),unused_board_s=sec((slots-len(active))*elapsed),
                startup_s=sec(total("load_s")),request_s=sec(total("new_request_s")),
                generation_s=sec(total("new_generation_s")),calls=int(total("new_calls")),
                new_frame_pairs=int(total("new_frame_pairs")),
                request_share_pct=round(100*total("new_request_s")/worker_seconds,2),
                recovery_lag_s=sec((stamp(submission["recovered_utc"])-end).total_seconds()) if colab else "-")


def first_request(row):
    """One initial request per Colab interval, keeping timeouts separate from token limits."""
    import stage_index
    folder=RECORDS/row["run"]
    spec=read(folder/"submission.json")["request"]
    n=int(row["number"])
    require(spec["number"]==n and spec["run_id"]==folder.name,"wrong continuation")
    def ledger(path):
        raw=gzip.decompress((path/f"calls-{n:04d}.tsv.gz").read_bytes())
        require(sha(raw)==read(path/f"archive-{n:04d}.json")["calls_sha256"],"changed request log")
        return raw
    before=ledger(RECORDS/spec["previous"])
    now=ledger(folder)
    require(now.startswith(before),"different predecessor requests")
    header=now.split(b"\n",1)[0]
    rows=list(csv.DictReader(io.StringIO((header+b"\n"+now[len(before):]).decode()),delimiter="\t"))
    require(len(rows)==int(row["new_calls"]) and all(
        r["model"]==row["model"] and stamp(row["started"])<=stamp(r["end_utc"])<=stamp(row["ended"])
        for r in rows),"interval requests")
    if not rows:return None
    stage_index.attempt_history(list(csv.DictReader(io.StringIO(now.decode()),delimiter="\t")))
    b=rows[0]
    cache=spec.get("reuse")
    prior=read(RECORDS/cache/"submission.json")["request"]["number"] if cache else None
    reuse="new_vm" if not cache else ("same_job" if prior==n else "other_job")
    retry=next((r for r in rows[1:] if r["task"]==b["task"]),None)
    later=[float(r["prompt_ms"])/1000 for r in rows[1:] if r["prompt_ms"]]
    def seconds(x):
        return round(float(x)/1000,3) if x else ""
    return dict(run=folder.name,number=n,model=row["model"],reuse=reuse,load_s=round(float(row["load_s"]),3),
                attempt=b["attempt"],stage=b["stage"],outcome=b["outcome"],reason=stage_index.limit_reason(
                    b,read(folder/f"context-{n:04d}.json")),request_s=round(float(b["duration_s"]),3),
                prompt_tokens=b["prompt_tokens"],prompt_s=seconds(b["prompt_ms"]),
                generated_tokens=b["generated_tokens"],generation_s=seconds(b["predicted_ms"]),
                later_timed=len(later),later_median_prompt_s=round(median(later),3) if later else "",
                retry_attempt=retry["attempt"] if retry else "-",retry_outcome=retry["outcome"] if retry else "-")


def save_table(target,data,write):
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=list(data[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    payload=buf.getvalue().encode()
    if write:target.write_bytes(payload)
    require(target.read_bytes()==payload,"stale GPU timing "+target.name)


def table(write=False):
    items=defaultdict(list)
    with (HERE.parent/"018/stage-times.tsv").open(encoding="utf8") as f:
        for row in csv.DictReader(f,delimiter="\t"):
            items[row["run"]].append(row)
    data=sorted((measure(k,v) for k,v in items.items()),key=lambda x:x["start"])
    initial=[first_request(items[r["run"]][0]) for r in data if r["platform"]=="Colab"]
    save_table(HERE/"timing.tsv",data,write)
    if any(initial):save_table(HERE/"first-requests.tsv",[b for b in initial if b],write)
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    for record in table(p.parse_args().write):
        print(record["run"],record["used"],"/",record["allocated"],record["request_share_pct"])
