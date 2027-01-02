"""Update the timing tables for one open Colab job against an already verified index."""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path

import collect_colab as colab
from capture import RECORDS, read, require, sha
import continuations
from pc_archive import script_jobs
import stage_index
import stage_pairs
import timing

HERE = Path(__file__).resolve().parent
STAGES = HERE.parent / "018/stage-times.tsv"


def rows(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def extend(path, entry, write, *, by_number=False):
    """Preserve the existing rows byte for byte, including groups sorted after this one."""
    raw = path.read_bytes()
    old = rows(path)
    require(old and list(old[0]) == list(entry), "table columns changed")
    matches = [i for i, r in enumerate(old) if r["run"] == entry["run"]]
    start = len(old)
    if by_number:
        start = next((i for i, r in enumerate(old) if int(r["number"]) > int(entry["number"])), start)
    out = io.StringIO()
    csv.DictWriter(out, list(entry), delimiter="\t", lineterminator="\n").writerow(entry)
    line = out.getvalue().encode()
    lines = raw.splitlines(keepends=True)
    require(len(lines) == len(old) + 1 and raw.endswith(b"\n"), "malformed table")
    if matches:
        require(matches == [start - 1] and lines[start] == line, "conflicting interval")
    else:
        require(write, "missing interval " + entry["run"])
        lines.insert(start + 1, line)
        path.write_bytes(b"".join(lines))


def previous_state(n, previous):
    folder = RECORDS / previous
    info = read(folder / f"archive-{n:04d}.json")
    raw = gzip.decompress((folder / f"graphs-{n:04d}.jsonl.gz").read_bytes())
    stage = read(folder / f"stage-{n:04d}.json")
    require(sha(raw) == info["predictions"] and info["number"] == n
            and info["archive"] == stage["archive"] and not stage["audit"]["all_complete"],
            "wrong predecessor snapshot")
    done = continuations.pairs(map(json.loads, raw.splitlines()), stage["args"][-1])
    return {n: (done, info["archive"]["sha256"], info["calls"])}


def update(rid, write=False):
    (path, spec, report), = colab.submissions(rid)
    n, = spec["jobs"]
    old = [r for r in rows(STAGES) if r["run"] != rid]
    before = [r for r in old if int(r["number"]) == n]
    prev = read(path / "submission.json")["request"]["previous"]
    require(before and prev == before[-1]["run"] and before[-1]["full"] == "False"
            and all(int(r["number"]) not in (n, n + 1) for r in rows(STAGES.with_name("completed.tsv"))),
            "unknown or out-of-order predecessor")
    require(timing.stamp(report["started_utc"]) >= timing.stamp(
        read(RECORDS / old[-1]["run"] / "result.json")["started_utc"]), "rebuild index for overlapping batches")
    closed, stats = stage_index.measure([(path, spec, report)], script_jobs(), parents={n: RECORDS / prev})
    require(not closed and len(stats) == 1 and stats[0]["new_calls"] > 0
            and stats[0]["number"] == n and not stats[0]["full"], "expected one unfinished measurement")
    t = {k: str(v) for k, v in stats[0].items()}
    prior = previous_state(n, prev)
    require(sum(int(r["new_calls"]) for r in before) == prior[n][2]
            and sum(int(r["new_frame_pairs"]) for r in before) == len(prior[n][0]), "stale baseline")
    pair = continuations.interval(t, prior)
    metric = timing.measure(rid, [t])
    first = timing.first_request(t)
    require(first and first["run"] == rid and pair["run"] == rid, "missing new requests")
    extend(STAGES, stats[0], write)
    extend(HERE / "timing.tsv", metric, write)
    extend(HERE / "first-requests.tsv", first, write)
    extend(HERE / "continuations.tsv", pair, write, by_number=True)
    stage_pairs.table(write)
    print(rid, n, pair["sealed"], "frames,", t["new_calls"], "new calls, no new completed jobs")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run")
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    update(args.run, args.write)
