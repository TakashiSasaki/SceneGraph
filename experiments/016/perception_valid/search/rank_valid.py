"""Build every rank from frozen detector rows and PTS only."""
import argparse
from collections import defaultdict
from fractions import Fraction
import gzip
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"detector"))
import validate_detector as det
from validate_detector import MEDIA,DEV,ARMS,QUERIES,digest,sha,packed,read,stream_rows,replay,check
sys.path.insert(0,str(DEV/"credible"))
import credible as c
from credible import r,s


def clock(media):
    stats = read(media/"reproduction.json")
    sources = read(media/"fetch_receipt.json")["videos"]
    expected = {x["id"]:x["sha256"] for x in sources}
    check(len(expected)==len(sources) and set(expected)==set(stats["clips"]) and
          stats["inputs"]==sha(media/"inputs.jsonl"),"video cohort")
    inputs = list(stream_rows(media/"inputs.jsonl"))
    index = {(x["clip"],x["frame"]):x for x in inputs}
    check(len(index)==len(inputs),"duplicate sample")
    pts = {}
    for video,record in sorted(stats["clips"].items()):
        path = media/".local/pts"/(video+".jsonl")
        check(sha(path)==record["timeline"] and expected[video]==record["source"],"video or PTS")
        times = {}
        keep = s.grid(record["frames"])
        for i,row in enumerate(stream_rows(path)):
            t = row["pts"]*Fraction(row["time_base"])
            if not i:
                start = t
            us = round((t-start)*1_000_000)
            check(row["frame"]==i and row["t_us"]==us and (not i or times[i-1]<us),"clock")
            times[i] = us
            if "id" in row or i in keep:
                check(index.pop((video,i),None)==dict(row,clip=video,detection=i in keep) and
                      row.get("id")==f"{video}_{i:06d}","frame or sampling")
        check(len(times)==record["frames"] and times[len(times)-1]==record["last_us"] and
              len(keep)==record["detection"],"clock length")
        pts[video] = times
    check(not index and stats["detection"]==sum(len(s.grid(len(v))) for v in pts.values()),"cohort size")
    return pts


def read_rows():
    cfg,jobs = det.config(False)
    path = det.HERE/"predictions"
    receipt = read(path/"receipt.json")
    check(digest(cfg)==receipt["job"] and
          set(receipt["hashes"])=={"attempts.jsonl.gz","candidates.jsonl.gz"} and
          all(sha(path/k)==v for k,v in receipt["hashes"].items()),"candidate manifest")
    with gzip.open(path/"candidates.jsonl.gz") as f:
        data = list(map(json.loads,f))
    check(len(data)==cfg["outputs"] and
          digest([dict(id=x["id"],condition=x["condition"]) for x in data])==cfg["units"],
          "candidate order")
    return data,receipt


def generate(data,times):
    pool = defaultdict(dict)
    by_arm = defaultdict(list)
    needed = {(v,k,f) for v,t in times.items() for k in ARMS for f in s.grid(len(t))}
    for row in data:
        s.verify_prediction(row)
        video,k,f = row["clip"],row["condition"],row["frame"]
        check(type(f) is int and (video,k,f) in needed and type(row["t_us"]) is int and
              times[video][f]==row["t_us"],"frame, identity or time")
        needed.remove((video,k,f))
        by_arm[video,k].append(row)
        mode,cut = k.split("-")
        if mode!="single":
            pool[video,cut][mode,f] = row["nodes"]
    check(not needed,"missing predictions")
    with patch.dict(r.QUERIES,QUERIES):
        queries = [q for v,t in sorted(times.items()) for k in ARMS for end in r.DEADLINES
                   for q in r.project(v,t,end,k,by_arm[v,k])]
    controls = [c.rank(q,pool[q["clip"],q["condition"].split("-")[1]]) for q in queries
                if q["condition"].startswith("single-")]
    check(len(queries)==60*len(times) and len(controls)==20*len(times),"question count")
    return queries,controls


def rank(save):
    data,proof = read_rows()
    times = clock(MEDIA)
    queries,controls = generate(data,times)
    files = {"orders.jsonl.gz":replay.compress(queries),"controls.jsonl.gz":replay.compress(controls)}
    receipt = dict(source=digest(proof),time=sha(MEDIA/"reproduction.json"),plan=sha(HERE.parent/"PLAN.md"),
                   queries=len(queries),controls=len(controls),methods=c.MODES,
                   scripts={m.__name__:sha(Path(m.__file__)) for m in (c,r,s,det)
                            },entry=sha(Path(__file__)),
                   hashes={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    replay.store(files,HERE/"rankings",save)
    print("ranked",len(queries),len(controls),digest(receipt))
    return data,times,queries,controls,receipt


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    rank(parser.parse_args().save)
