"""Account for staged GPU time from Git records only. Per-device seconds can overlap."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime
import io
import json
from pathlib import Path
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


def table(write=False):
    items=defaultdict(list)
    with (HERE.parent/"018/stage-times.tsv").open(encoding="utf8") as f:
        for row in csv.DictReader(f,delimiter="\t"):
            items[row["run"]].append(row)
    data=sorted((measure(k,v) for k,v in items.items()),key=lambda x:x["start"])
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=list(data[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    target=HERE/"timing.tsv"
    payload=buf.getvalue().encode()
    if write:target.write_bytes(payload)
    require(target.read_bytes()==payload,"stale GPU timing")
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    for record in table(p.parse_args().write):
        print(record["run"],record["used"],"/",record["allocated"],record["request_share_pct"])
