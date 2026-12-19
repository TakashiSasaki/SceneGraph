"""Test conservative minimum visible lengths after observing false alarms."""
from collections import defaultdict
import gzip
import json
import statistics
import argparse

from audit import HERE, TRIALS, publish, require, s, tsv

FLOORS = (0, 1024, 2048, 3072, 4096, 6144, 8192)
RULES = ("length_only", "early", "main", "strict", "words_or_edge")


def trigger(r, rule, floor):
    """First flag and visible-length gate must both have been reached."""
    at = 1 if rule == "length_only" else r["flags"].get(rule)
    if at is not None and max(floor, at) <= r["chars"]:
        return max(floor, at)
    return None


def check(model, save):
    d = HERE / "summary" / model
    seal = s.read(d / "proof.json")
    rows = defaultdict(list)
    seen = set()
    for t in TRIALS:
        if t.model != model:
            continue
        p = HERE / "reports" / t.name
        require(s.sha(p / "proof.json") == seal["sources"][t.name], "trial drift")
        f = p / "calls.jsonl.gz"
        require(s.sha(f) == s.read(p / "proof.json")["hashes"][f.name], "event drift")
        with gzip.open(f, "rb") as fp:
            for line in fp:
                r = json.loads(line)
                require(r["attempt"] not in seen, "duplicated generation")
                seen.add(r["attempt"])
                for tag in ("all", "tiles" if t.tiles else "no_tiles"):
                    rows[tag, r["outcome"]].append(r)
    results = []
    for (tag, outcome), group in sorted(rows.items()):
        for rule in RULES:
            for floor in FLOORS:
                if rule == "length_only" and floor == 0:
                    continue
                eligible = [(r, at) for r in group if (at := trigger(r, rule, floor)) is not None]
                tails = [(r["chars"]-at)/r["chars"] for r, at in eligible]
                results.append(dict(sample=tag, rule=rule, floor=floor, outcome=outcome, n=len(group),
                                    flags=len(tails), chars_after=sum(r["chars"]-at for r, at in eligible),
                                    nonempty=sum(k > 0 for k in tails),
                                    median_after=round(statistics.median(tails), 6) if tails else "NA"))
    raw = tsv(results)
    publish(d / "delay.tsv", raw, save)
    publish(d / "delay.json", s.packed(dict(script=s.sha(HERE / "delay.py"), source=s.sha(d / "proof.json"),
                                           sha256=s.digest(raw), responses=len(seen))) + b"\n", save)
    for floor in FLOORS:
        values = {r["outcome"]: r for r in results if r["floor"] == floor and r["sample"] == "all"
                  and r["rule"] == "main"}
        print(model, floor, {k: v["flags"] for k, v in values.items()}, values["truncated"]["median_after"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=("G", "Q"))
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    check(args.model, args.save)
