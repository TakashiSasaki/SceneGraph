"""Elapsed waits between verified Gemma intervals on Colab, grouped by actual VM reuse."""
import argparse
from collections import defaultdict
import csv
import gzip
from statistics import median
import sys

from timing import HERE, RECORDS, read, require, stamp, table


def observations(through=None, number=944):
    data = table()
    with (HERE / "first-requests.tsv").open(encoding="utf8") as f:
        first = {r["run"]: r for r in csv.DictReader(f, delimiter="\t")}
    counts = defaultdict(int)
    prev = None
    for item in data:
        rid = item["run"]
        if rid not in first or int(first[rid]["number"]) != number:
            continue
        root = RECORDS / rid
        job = read(root / "submission.json")
        vm = job["runtime_id"]
        row = first[rid]
        require(job["exclusive"] and row["model"] == "G" and item["platform"] == "Colab", "wrong sample")
        counts[vm] += 1
        kind = row["reuse"]
        if prev is not None:
            require(job["request"]["previous"] == prev["run"], "missing interval")
            prior = read(RECORDS / prev["run"] / "submission.json")
            require((prior["runtime_id"] == vm) == (kind == "same_job"), "VM identity")
            require(stamp(prior["recovered_utc"]) <= stamp(job["launched_utc"]), "overlapping intervals")
        if kind == "same_job":
            require(counts[vm] >= 2, "unexpected first job")
            kind = "second" if counts[vm] == 2 else "third_or_later"
        with gzip.open(root / f"calls-{number:04d}.tsv.gz", "rt", encoding="utf8") as f:
            trial = next(r for r in csv.DictReader(f, delimiter="\t") if r["attempt"] == row["attempt"])
        request = float(trial["duration_s"])
        require(abs(request - float(row["request_s"])) < .001, "first request seconds")
        first_end = stamp(trial["end_utc"])
        start = stamp(item["start"])
        delta = (first_end - start).total_seconds()
        require(delta >= request - .01 and delta <= float(item["worker_s"]) + .01,
                "first attempt timing")
        gap = None
        if prev is not None:
            gap = (start - stamp(prev["start"])).total_seconds() - float(prev["worker_s"])
            require(gap >= -1, "negative handoff")
        yield dict(run=rid, group=kind, device=item["devices"], load_s=float(row["load_s"]),
                   first_s=request, ready_s=delta-request, gap_s=gap,
                   handoff_s=None if gap is None else gap+delta-request,
                   failed=int(row["outcome"] == "failed"), retried=int(row["retry_attempt"] != "-"),
                   retry_truncated=int(row["retry_outcome"] == "truncated"))
        prev = item
        if rid == through:
            return
    require(through is None, "unknown end of window")


def summarize(items):
    groups = defaultdict(list)
    for row in items:
        groups[row["device"], row["group"]].append(row)
    require(groups, "no measurements")
    for (device, kind), rows in sorted(groups.items()):
        out = dict(device=device, group=kind, intervals=len(rows))
        for key in ("load_s", "first_s", "ready_s", "gap_s", "handoff_s"):
            x = [r[key] for r in rows if r[key] is not None]
            out["median_" + key] = round(median(x), 3) if x else "-"
        for key in ("failed", "retried", "retry_truncated"):
            out[key] = sum(r[key] for r in rows)
        yield out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--through", help="include this Colab run and stop there")
    cli.add_argument("--number", type=int, choices=(944, 1076), default=944)
    cli.add_argument("--details", action="store_true")
    args = cli.parse_args()
    rows = list(observations(args.through, args.number))
    result = rows if args.details else list(summarize(rows))
    require(result, "empty window")
    writer = csv.DictWriter(sys.stdout, fieldnames=list(result[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(result)
