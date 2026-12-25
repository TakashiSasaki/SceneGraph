"""Compare the measured R5 relationship work and candidate coverage at both DINO thresholds."""
import argparse
from collections import defaultdict
import csv
import gzip
import io
import json
import math
from pathlib import Path
import re

from check_items import GRID, group, load, read, records, require, sha, summaries, table

REPORT = Path(__file__).resolve().parent / "results/threshold-calls.tsv"
NAME = re.compile(r"r5-(global|local)/relationships/(\d+)((?:\.[01])*)/(r22_\d{8})")


def initial(events, name, sizes):
    calls = {"global": {}, "local": {}}
    splits, seen = [], set()
    total = 0
    for r in events:
        total += 1
        require(r["run"] == name, "wrong run")
        if r["stage"] != "relationships" or not r["task"].startswith("r5-"):
            continue
        match = NAME.fullmatch(r["task"])
        require(match and r["id"] == match[4] and r["id"] in sizes and r["state"] == "finished"
                and r["outcome"] in ("ok", "invalid", "truncated") and r["attempt"] and r["reused_from"] is None
                and r["task"] not in seen and 0 < r["seconds"] < math.inf, "invalid R5 call " + r["task"])
        seen.add(r["task"])
        view, k, branch, ident = match.groups()
        if branch:
            splits.append(r)
        else:
            key = ident, int(k)
            require(key not in calls[view], "repeated initial group")
            calls[view][key] = r
    a, b = calls["global"], calls["local"]
    # Two Qwen frames have zero proposals under both thresholds. They still count as images.
    expected = {(i, j) for i, size in sizes.items() for j in range((size+11)//12)}
    require(a.keys() == b.keys() == expected, "different views or frames")
    for r in splits:
        m = NAME.fullmatch(r["task"])
        parent = r["task"].rsplit(".", 1)[0] + "/" + m[4]
        require(parent in seen and (m[4], int(m[2])) in calls[m[1]], "unmatched split")
    return total, a, b, splits


def measure(name, info, items):
    path = GRID / "reports" / name
    receipt = read(path / "receipt.json")
    events = path / "events.jsonl.gz"
    require(sha(events) == receipt["hashes"][events.name], "changed events " + name)
    frames = {u["image"] for u in info}
    require(len(frames) == 6 and len(info) == 12, "unexpected R5 panel")
    sizes = {}
    for r in records(path / "results.jsonl.gz"):
        if r["mode"].startswith("r5-"):
            require(sizes.setdefault(r["id"], r["counts"]["pooled"]) == r["counts"]["pooled"],
                    "different shared pool")
    require(sizes.keys() == frames and all(n >= 0 for n in sizes.values()), "missing frame")
    with gzip.open(events, "rb") as stream:
        n, a, b, splits = initial(map(json.loads, stream), name, sizes)
    require(n == receipt["tasks"], "different event count " + name)
    primary = [*a.values(), *b.values()]
    (model, tiles, depth, cutoff), = {(u["model"], u["tiles"], u["max_depth"], u["box"]) for u in info}
    summaries_by_view = items[name]
    require(len(summaries_by_view) == 2 and summaries_by_view["global"]["pool_typed"]
            == summaries_by_view["local"]["pool_typed"], "candidate pool differs")
    def good(x):
        return {k for k, v in x.items() if v["outcome"] == "ok"}
    ga, gb = good(a), good(b)
    frames_scored = [r for r in table(GRID / "checkpoints" / name / "summary.tsv") if r["mode"].startswith("r5-")]
    require(len(frames_scored) == 2 and sum(int(r["images"]) for r in frames_scored) == 12, "wrong denominator")
    return dict(model=model, tiles=tiles, depth=depth, threshold=cutoff,
                empty_pools=sum(n == 0 for n in sizes.values()), groups=len(a), first_calls=len(primary), split_calls=len(splits),
                initial_s=f"{math.fsum(r['seconds'] for r in primary):.3f}",
                total_s=f"{math.fsum(r['seconds'] for r in primary + splits):.3f}",
                global_ok=len(ga), local_ok=len(gb), both_ok=len(ga & gb),
                only_global_ok=len(ga-gb), only_local_ok=len(gb-ga),
                neither_ok=len(a.keys() - ga - gb),
                global_edges=sum(v["edges"] > 0 for v in a.values() if v["outcome"] == "ok"),
                local_edges=sum(v["edges"] > 0 for v in b.values() if v["outcome"] == "ok"),
                item_pool_typed=summaries_by_view["global"]["pool_typed"],
                complete=sum(int(r["ok"]) for r in frames_scored),
                direct_hits=sum(int(r["hits"]) for r in frames_scored), run=name)


def compute():
    groups = defaultdict(list)
    for unit in table(GRID / "registration/units.tsv"):
        if unit["mode"] in ("r5-global", "r5-local"):
            groups[unit["run_id"]].append(unit)
    items = defaultdict(dict)
    for entry in summaries(group(load())):
        if entry["method"] == "r5":
            items[entry["run"]][entry["view"]] = entry
    rows = [measure(k, g, items) for k, g in groups.items()]
    keys = {(r["model"], r["tiles"], r["depth"], r["threshold"]) for r in rows}
    require(len(keys) == len(rows) == 24 and keys == {(m,t,d,b) for m in "QG" for t in "01"
            for d in "012" for b in ("0.20","0.30")}, "incomplete design")
    return rows


def render(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="create the table if absent")
    args = parser.parse_args()
    rows = compute()
    b = render(rows)
    if args.save and not REPORT.exists():
        with REPORT.open("xb") as stream:
            stream.write(b)
    require(REPORT.read_bytes() == b, "threshold table changed")
    for model in "QG":
        for cut in ("0.20", "0.30"):
            found = [r for r in rows if r["model"] == model and r["threshold"] == cut]
            print(model, cut, "first", sum(r["first_calls"] for r in found), "splits",
                  sum(r["split_calls"] for r in found), "seconds", round(sum(float(r["total_s"]) for r in found), 3),
                  "graphs", sum(r["complete"] for r in found), "/ 72", "hits", sum(r["direct_hits"] for r in found))
    print(len(rows), "verified runs", sha(REPORT))
