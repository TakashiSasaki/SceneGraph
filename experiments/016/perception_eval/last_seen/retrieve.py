"""Rank only frozen detector rows and visual timestamps, without consulting action or tracking labels."""
from collections import defaultdict
from pathlib import Path
import argparse
import gzip
import json
import math
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP))
from detect import MEDIA, sha, read, digest, packed, stream_rows, replay, job_id, QUERIES, CUTS

WORDS = {"book":"本","bag":"かばん","box":"箱","bottle":"ボトル","pen":"ペン"}
RULES = ("latest","moments","score")
CONDITIONS = [f"{group}-{cut}" for group in QUERIES for cut in CUTS]
DEADLINES = ("full","mid")


def check(test,msg):
    if not test:
        raise ValueError(msg)


def times():
    out = {}
    for clip,info in sorted(read(MEDIA/"reproduction.json")["clips"].items()):
        p = MEDIA/".local/pts"/(clip+".jsonl")
        check(sha(p)==info["timeline"],"changed PTS")
        rows = list(stream_rows(p))
        ts = [r["t_us"] for r in rows]
        check([r["frame"] for r in rows]==list(range(info["frames"])) and
              len(set(ts))==len(ts) and ts==sorted(ts) and ts[0]==0,"ambiguous time")
        out[clip] = ts
    return out


def rank(nodes,rule):
    if rule=="score":
        return sorted(nodes,key=lambda v:(-v["score"],-v["t_us"],v["node"]))
    check(rule in ("latest","moments"),"ranking")
    items = sorted(nodes,key=lambda v:(-v["t_us"],-v["score"],v["node"]))
    if rule=="latest":
        return items
    seen = set()
    out = []
    for x in items:
        if x["frame"] not in seen:
            out.append(x)
            seen.add(x["frame"])
    return out


def project(clip,ts,limit,condition,rows):
    through = len(ts)-1 if limit=="full" else (len(ts)-1)//2
    index = defaultdict(list)
    group = condition.split("-")[0]
    used = []
    failures = []
    for row in rows:
        f = row["frame"]
        if f>through:
            continue
        check(row["clip"]==clip and row["condition"]==condition and ts[f]==row["t_us"] and
              row["id"]==f"{clip}_{f:06d}" and row["requests"]==
              [job_id(row,group,i) for i in range(len(QUERIES[group]))], "wrong detector source")
        used.append(f)
        if row["status"]!="ok":
            failures.append(f)
            check(not row["nodes"],"invalid prediction used")
        for n in row["nodes"]:
            if n["label"] not in WORDS:
                continue
            query,raw = n["raw_index"]
            check(0<=query<len(row["requests"]) and raw>=0 and math.isfinite(n["score"])
                  and 0<=n["score"]<=1, "raw provenance")
            index[n["label"]].append(dict(frame=f,t_us=ts[f],node=n["id"],image=row["id"],
                bbox=n["bbox"],score=n["score"],request=row["requests"][query],raw=raw))
    check(len(used)==len(set(used)) and used, "frame coverage")
    for label,word in WORDS.items():
        candidates = index[label]
        orders = {k:rank(candidates,k) for k in RULES}
        yield dict(clip=clip,condition=condition,limit=limit,end_frame=through,at_us=ts[through],
                   selected=sorted(used),failures=sorted(failures),label=label,question=word+"を最後に見たコマと位置は？",
                   orders=orders)


def inputs():
    pred = EXP/"predictions"
    cfg = read(EXP/"registration/config.json")
    proof = read(pred/"receipt.json")
    check(digest(cfg)==proof["job"] and cfg["queries"]==QUERIES and cfg["cuts"]==list(CUTS)
          and all(sha(pred/k)==v for k,v in proof["hashes"].items()), "registration or predictions")
    with gzip.open(pred/"candidates.jsonl.gz") as f:
        rows = list(map(json.loads,f))
    check(digest([dict(id=r["id"],condition=r["condition"]) for r in rows])==cfg["units"], "run order")
    return proof,rows


def run(save=False):
    proof,rows = inputs()
    clock = times()
    groups = defaultdict(list)
    for row in rows:
        groups[row["clip"],row["condition"]].append(row)
    questions = [q for v,ts in clock.items() for condition in CONDITIONS for limit in DEADLINES
                 for q in project(v,ts,limit,condition,groups[v,condition])]
    check(len(clock)==25 and len(groups)==100 and len(questions)==1000,"query count")
    out = replay.compress(questions)
    receipt = dict(detector=digest(proof),timing=sha(MEDIA/"reproduction.json"),rules=list(RULES),
                   queries=len(questions),script=sha(Path(__file__)),plan=sha(HERE/"PLAN.md"),ranks=digest(out))
    replay.store({"orders.jsonl.gz":out,"retrieval.json":packed(receipt)+b"\n"},HERE/"tables",save)
    print("ranked",len(questions),receipt["ranks"])
    return rows,questions,receipt


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    run(p.parse_args().save)
