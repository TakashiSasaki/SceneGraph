"""Replay direct R1 searches from the Git snapshots, without a model or a downloaded ZIP."""
import argparse
from functools import lru_cache
import gzip
import json
from pathlib import Path

from capture import HERE, ROOT, read, require, sha
from frame_jobs import inputs, tsv
import one_assess as one
from replay_search import EXP, assess
from replay_staged import linked, replay


@lru_cache(maxsize=4)
def records(n):
    path, pin = one.snapshot(n)
    raw = gzip.decompress(path.read_bytes())
    require(sha(raw) == pin, "wrong predictions " + str(n))
    return [p for line in raw.splitlines() if (p := json.loads(line))["condition"] in ("R1-Q", "R1-G")]


def graphs(row, schedule, refs, clocks):
    ds, clip, phase, model = (row[k] for k in ("dataset", "clip", "phase", "model"))
    arm = "R1-" + model
    data = {False: {}, True: {}}
    require(set(refs) == {"False", "True"}, "wrong source groups")
    parents = {r["part"]: r for r in one.searches().values()
               if (r["dataset"], r["clip"], r["model"]) == (ds, clip, model)}
    jobs = []
    for part in one.stage.NEEDS[phase]:
        parent = parents[part]
        n = int(parent["direct"])
        jobs.append(n)
        run = parent["direct_run"]
        selected = schedule[ds, clip, part, model]
        expected = {unit: png for folder, unit, png in selected if folder == run}
        require(len(expected) == len(selected) == int(parent["frames"]), "wrong run or input count")
        fresh = part == "shuffle"
        group = data[fresh]
        seen = set()
        for p in records(n):
            if p["clip_id"] != clip or p["condition"] != arm or p["id"] not in expected:
                continue
            fid = p["frame_id"]
            require(fid in clocks and fid not in group and p["id"] not in seen
                    and fid in refs[str(fresh)], "missing or repeated direct record")
            group[fid] = linked(p, refs[str(fresh)][fid], Path(run).name, arm, clocks[fid],
                                expected[p["id"]], prefix=Path(run).parent.as_posix() + "/")
            seen.add(p["id"])
        require(seen == expected.keys(), "incomplete direct partition")
    require(list(dict.fromkeys(jobs)) == one.needs(row) and
            all(data[k].keys() == refs[str(k)].keys() for k in data), "unexpected inputs")
    return data


def check(q, n, schedule):
    row = one.searches()[n]
    ds, clip = row["dataset"], row["clip"]
    _, _, path = next(one.plan(q, n))
    folder = ROOT / path
    one.stage.result_hashes(ROOT, path, ds)
    frames = [f for f in assess.stream_rows(EXP / (ds + "_frames.jsonl")) if f["clip_id"] == clip]
    clocks = {f["frame_id"]: f["t_ms"] for f in frames}
    questions = [r for r in assess.stream_rows(EXP / "queries" / (ds + ".jsonl")) if r["segment"] == clip]
    require(len(frames) == len(clocks) and len(questions) == len({v["query_id"] for v in questions}) == 10,
            "wrong input coverage")
    refs = json.loads(gzip.decompress((folder / "sources.json.gz").read_bytes()))
    data = graphs(row, schedule, refs, clocks)
    count = replay(folder, data, frames, questions)
    print(n, clip, row["model"], row["phase"], count, "answers matched", flush=True)
    return count


def verify(numbers):
    q = one.script_jobs()
    done = {int(r["number"]) for r in tsv(HERE / "completed.tsv")}
    table = one.searches()
    recorded = {n for n in table if n in done or n + 1 in done}
    require(recorded and set(numbers) <= recorded, "search not yet recorded")
    schedule = inputs()
    total = 0
    jobs = sorted(set(numbers) or recorded)
    for n in jobs:
        row = table[n]
        require({n, n + 1} <= done and set(one.needs(row)) <= done | set(range(1, 473)),
                "unconfirmed search, replay or source")
        if max(one.needs(row)) > 482:
            list(one.checked_events(q, n, read(one.receipt(n, row))))
        total += check(q, n, schedule)
    print(len(jobs), "reports,", total, "answers verified")
    return total


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("numbers", type=int, nargs="*", help="first job of each save/replay pair, default all recorded")
    verify(cli.parse_args().numbers)
