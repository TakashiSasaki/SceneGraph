"""Observed CPU time inside locate only. Replay results, never demand identical wall-clock times."""
from collections import defaultdict
from datetime import datetime,timezone
import argparse
import gzip
import json
import math
import platform
import random
import time

from outcomes import HERE, ARCHIVE, csv_bytes, packed, inputs, lr, read, require, save, sha, digest

TRIALS = 3
SEED = 16042
OUT = HERE/"reports/locate-v1"


def stats(data,ranks):
    require(len(data)==len(ranks) and len(data)==19200,"unexpected timing sample")
    groups = defaultdict(list)
    for index,(samples,r) in enumerate(zip(data,ranks,strict=True)):
        require(len(samples)==TRIALS and all(type(t) is int and t>0 for t in samples),"invalid timing")
        key = r["condition"],r["form"],r["level"]
        groups[key].append(sorted(samples)[TRIALS//2])
    out = []
    for (c,form,level),values in sorted(groups.items()):
        require(len(values)==240,"wrong per-group timing size")
        v = sorted(values)
        out.append(dict(condition=c,form=form,level=level,n=len(v),
                        median_us=round((v[119]+v[120])/2000,3),p95_us=round(v[math.ceil(.95*len(v))-1]/1000,3),
                        sum_medians_ms=round(sum(v)/1e6,6)))
    return csv_bytes(out)


def measure(views,ranks):
    # inputs() has already replayed the same answers and checked the prefix for each question.
    order = list(range(len(ranks)))
    samples = [[] for _ in order]
    randomizer = random.Random(SEED)
    for _ in range(TRIALS):
        randomizer.shuffle(order)
        for i in order:
            row = ranks[i]
            scenes = views[row["condition"]][row["clip"]]
            text,at,level = row["text"],row["at_ms"],row["level"]
            start = time.perf_counter_ns()
            answer = lr.find_history.locate(scenes,text,at,level)
            elapsed = time.perf_counter_ns()-start
            require(all(row[k]==v for k,v in answer.items()),"timed answer diverged")
            samples[i].append(elapsed)
    return samples


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    args = p.parse_args()
    views,ranks = inputs()
    manifest = OUT/"manifest.json"
    raw = OUT/"samples.json.gz"
    table = OUT/"latency.csv"
    settings = dict(source=sha(ARCHIVE/"frozen.json"),code=sha(__file__),seed=SEED,trials=TRIALS,
                    operation="CPU locate, scenes already in memory, no I/O or scoring",units="ns",
                    query_order="row index in lexical-v1/ranks.json.gz")
    if args.save:
        started = datetime.now(timezone.utc).isoformat()
        samples = measure(views,ranks)
        data = gzip.compress(packed(samples)+b"\n",mtime=0)
        rows = stats(samples,ranks)
        meta = dict(settings,started=started,ended=datetime.now(timezone.utc).isoformat(),
                    python=platform.python_version(),clock=time.get_clock_info("perf_counter").implementation,
                    samples=digest(data),table=digest(rows))
        save(raw,data,True)
        save(table,rows,True)
        save(manifest,packed(meta)+b"\n",True)
    meta = read(manifest)
    require(all(meta[k]==v for k,v in settings.items()) and meta["samples"]==sha(raw)
            and meta["table"]==sha(table),"timing provenance changed")
    save(table,stats(json.loads(gzip.decompress(raw.read_bytes())),ranks),False)
    print("verified timings",sha(manifest))


if __name__=="__main__":
    main()
