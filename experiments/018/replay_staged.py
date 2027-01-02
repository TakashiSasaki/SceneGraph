"""Recompute published staged searches from Git snapshots. No GPU, network or raw ZIPs."""
import argparse
from collections import Counter
import gzip
import json
import re

from capture import HERE, RECORDS, ROOT, read, require, sha
from frame_jobs import inputs, tsv
from pc_archive import script_jobs
from replay_search import EXP, assess
import stage_assess as stage


def linked(p, ref, run, arm, clock, png, *, prefix="frame_stage/runs/"):
    """The output digest is a reference. Only a raw ZIP can verify its original bytes."""
    fid = p["frame_id"]
    unit = fid.replace(":", "_")
    task, path, digest, state = ref
    require(p["run_id"] == run and p["id"] == unit and p["condition"] == arm
            and p["task_id"] == task == arm + "/" + unit and p["outcome"] == state
            and p["t_ms"] == clock and p["sha256"] == png, "wrong frame, clock, task or input")
    require(path == prefix + run + "/" + p["source_ref"]
            and re.fullmatch(r"raw/([0-9a-f]{2})/\1[0-9a-f]{30}/output\.json", p["source_ref"])
            and re.fullmatch("[0-9a-f]{64}", digest), "wrong response reference")
    require(state == "ok" or not (p["nodes"] or p["edges"]), "graph from a failed record")
    return dict(p, source_ref=path, output_sha256=digest)


def graphs(group, arm, schedule, refs, clocks):
    data = {False: {}, True: {}}
    require(set(refs) == {"False", "True"}, "missing source groups")
    for rid, job in group:
        n, run = job["number"], job["name"]
        ds, clip, part, model = job["args"]
        fresh = part == "shuffle"
        dest = data[fresh]
        folder = RECORDS / rid
        meta = read(folder / f"archive-{n:04d}.json")
        raw = gzip.decompress((folder / f"graphs-{n:04d}.jsonl.gz").read_bytes())
        require(sha(raw) == meta["predictions"] and meta["number"] == n
                and meta["archive"] == job["archive"] and meta["archive"]["name"] == run + ".zip"
                and run == f"fs-v1-{ds}-{clip}-{part}-{model}", "snapshot mismatch")
        selected = schedule[tuple(job["args"])]
        by_id = {unit: h for _, unit, h in selected}
        records = list(map(json.loads, raw.splitlines()))
        require(len(records) == job["audit"]["records"] == 2 * len(by_id)
                and len({p["task_id"] for p in records}) == len(records)
                and Counter(p["outcome"] for p in records) == job["audit"]["outcomes"], "wrong coverage")
        seen = set()
        for p in records:
            if p["condition"] != arm:
                continue
            fid = p["frame_id"]
            require(p["clip_id"] == clip and fid in clocks and fid not in dest and p["id"] in by_id,
                    "duplicate or misplaced observation")
            ref = refs[str(fresh)][fid]
            dest[fid] = linked(p, ref, run, arm, clocks[fid], by_id[p["id"]])
            seen.add(p["id"])
        require(seen == by_id.keys(), "missing records")
    for fresh, rows in data.items():
        require(rows.keys() == refs[str(fresh)].keys(), "wrong set of source frames")
    return data


def replay(folder, data, frames, questions):
    stats, answers, times = [], {}, []
    for method in assess.PHASES[folder.name]:
        modes = ("independent",) if method == "K4" else ("features", "independent")
        for mode in modes:
            row, group = assess.analyze(frames, data[method == "K4"], method, mode, questions)
            stats.append(row)
            answers[method + "/" + mode] = group
            times.append(dict(method=method, association=mode,
                              **{q["query_id"]: a["ranked"][0]["last_seen_ms"] if a["ranked"] else "-"
                                 for q, a in zip(questions, group, strict=True)}))
    require(assess.encode(stats) == (folder / "metrics.tsv").read_bytes()
            and assess.encode(times) == (folder / "last_ms.tsv").read_bytes()
            and assess.packed(answers) == gzip.decompress((folder / "answers.json.gz").read_bytes()),
            "changed metrics, last observation time or answer")
    if "K4" in assess.PHASES[folder.name]:
        repeats = []
        for fid, after in sorted(data[True].items()):
            before = data[False][fid]
            repeats.append(dict(frame_id=fid, k2=before["outcome"], k4=after["outcome"],
                                nodes_same=before["nodes"] == after["nodes"],
                                edges_same=before["edges"] == after["edges"],
                                both_valid=before["outcome"] == after["outcome"] == "ok"))
        require(assess.encode(repeats) == (folder / "repeat.tsv").read_bytes(), "changed K4 control")
    return sum(map(len, answers.values()))


def verify(numbers=()):
    q = script_jobs()
    ready = stage.inventory()
    completed = {int(r["number"]) for r in tsv(HERE / "completed.tsv")}
    observed = {r["number"] for _, r in ready.values() if stage.receipt_path(ready, r["number"]).exists()}
    expected = {int(r["staged"]) for r in tsv(HERE / "paired/frame-jobs.tsv")
                if int(r["global_search"]) in completed or int(r["local_search"]) in completed}
    require(observed == expected and observed and set(numbers) <= observed, "missing or unrecorded search")
    schedule = inputs()
    total = 0
    jobs = sorted(set(numbers) or observed)
    for n in jobs:
        group = stage.sources(q, n, ready)
        receipt = read(stage.receipt_path(ready, n))
        require(group and receipt["sources"] == stage.refs(group) and len(receipt["events"]) == 4
                and set(range(n, n + 6)) <= completed, "unconfirmed search")
        ds, clip = q[n]["command"].split()[2:4]
        frames = [f for f in assess.stream_rows(EXP / (ds + "_frames.jsonl")) if f["clip_id"] == clip]
        clocks = {f["frame_id"]: f["t_ms"] for f in frames}
        questions = [r for r in assess.stream_rows(EXP / "queries" / (ds + ".jsonl")) if r["segment"] == clip]
        require(len(clocks) == len(frames) and len({q["query_id"] for q in questions}) == len(questions) == 10,
                "wrong questions or clocks")
        count = 0
        for (num, args, path), event in zip(stage.plan(q, n), receipt["events"], strict=True):
            require(num == event["number"] and event["exit"] == 0 and event["command"] == q[num]["command"]
                    and event["files"] == stage.result_hashes(ROOT, path, ds), "unverified report")
            if args[-1] == "--save":
                continue
            folder = ROOT / path
            refs = json.loads(gzip.decompress((folder / "sources.json.gz").read_bytes()))
            data = graphs(group, path.parent.name, schedule, refs, clocks)
            count += replay(folder, data, frames, questions)
        print(n, clip, path.name, count, "answers matched")
        total += count
    print(len(jobs), "partitions,", 2 * len(jobs), "reports,", total, "answers verified")
    return total


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("numbers", type=int, nargs="*", help="recognition job numbers, default all recorded searches")
    verify(cli.parse_args().numbers)
