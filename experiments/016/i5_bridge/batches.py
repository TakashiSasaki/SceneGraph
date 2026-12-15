"""Summarize equal request sequences while preserving distinct source histories. No result sharing."""
from collections import defaultdict
import gzip
import json
import sys

from plan import ARMS, HERE, digest, require, rq
from survey import validate, table


def batches(root):
    summary = validate(root)
    windows = {w["key"]:w for w in rq.stream_rows(root/"windows.jsonl")}
    requests = defaultdict(list)
    with gzip.open(root/"requests.jsonl.gz","rt",encoding="utf8") as f:
        for raw in f:
            row = json.loads(raw)
            key = row["source_arm"]+"/"+row["query_id"]
            requests[key].append([row["frame_id"],row["method"],row["request_digest"]])
    require(set(requests)==set(windows),"unknown or missing I5 window")
    groups = defaultdict(list)
    for key,ordered in requests.items():
        groups[digest(ordered)].append(key)
    records = []
    for signature,keys in groups.items():
        ids = {windows[k]["question"]["query_id"] for k in keys}
        require(len(ids)==1,"unexpected cross-question reuse")
        arms = [v for v in ARMS if v+"/"+next(iter(ids)) in keys]
        q = windows[keys[0]]["question"]
        frames = windows[keys[0]]["frame_ids"]
        require(len(arms)==len(keys) and len(requests[keys[0]])==2*len(set(frames)),"bad group")
        records.append(dict(clip=q["segment"],question_id=q["query_id"],text=q["text"],
            from_frame=frames[0],to_frame=frames[-1],frames=len(frames),i5_requests=len(frames)*2,
            origins=",".join(arms),first_in_design=arms[0],ordered_digest=signature))
    require(sum(r["i5_requests"] for r in records)==summary["distinct_requests"],"partially overlapping windows")
    return sorted(records,key=lambda r:r["question_id"])


if __name__=="__main__":
    rows = batches(HERE/"reports/pilot-v1")
    target = HERE/"batches.tsv"
    data = table(rows)
    if sys.argv[1:]==["--create"]:
        with target.open("xb") as f:
            f.write(data)
    else:
        require(not sys.argv[1:],"expected --create or no arguments")
    require(data==target.read_bytes(),"sequence comparison changed")
    print(len(rows),"distinct question windows")
