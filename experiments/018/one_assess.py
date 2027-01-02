"""Record direct R1 searches when all selected parts have been verified. CPU only."""
import argparse
from datetime import datetime
import gzip
import re

from archives import file_sha
from capture import HERE, RECORDS, ROOT, packed, put, read, require, sha, safe
import frame_jobs
from pc_archive import script_jobs
import stage_assess as stage


def searches():
    rows = frame_jobs.tsv(frame_jobs.INDEX)
    index = {int(r["direct_search"]): r for r in rows}
    require(len(index) == len(rows) == 112, "missing or duplicate search")
    return index


def needs(row):
    return [int(n) for n in row["direct_needs"].split(",")]


def receipt(n, row):
    require(n == int(row["direct_search"]) and max(needs(row)) > 482, "use the original K2 or box receipt")
    return RECORDS / f"pc-one-{max(needs(row))}" / f"assessment-{n:04d}.json"


def plan(q, n):
    row = searches()[n]
    ds, clip, phase, model = (row[k] for k in ("dataset", "clip", "phase", "model"))
    for i in (0, 1):
        entry = q[n + i]
        args = ["016/frame_one/assess.py", ds, clip, phase, model] + ([] if i else ["--save"])
        require(entry["command"] == " ".join(args) and entry["script"] == "experiments/" + args[0]
                and file_sha(ROOT / entry["script"]) == entry["script_sha256"], "unregistered direct search")
        yield n + i, args, stage.DEST / clip / ("R1-" + model) / phase


def snapshot(n):
    """Path and SHA-256 over the exact uncompressed predictions.jsonl."""
    inv = ROOT / "reproduce/inventory"
    if n == 462:
        return inv / "box-history/predictions.jsonl.gz", "8fc3569baf413ebe5fc29657b7ce0db182ba506ee66d5b7626895d339392029f"
    if n == 472:
        return inv / "direct-replies/tum/closed/predictions.jsonl.gz", "d59a142dbd3a103b8959b40231f27df70ec5d9955029360fcb628e9f20b45ec6"
    if n in (477, 482):
        folder = RECORDS / f"pc-{n}/closed"
        pin = read(folder / "receipt.json")["prediction_sha256"]
    else:
        folder = RECORDS / f"pc-one-{n}"
        obj = read(folder / "receipt.json")
        require(obj["number"] == n, "wrong direct receipt")
        pin = obj["graphs_sha256"]
    require(re.fullmatch("[a-f0-9]{64}", pin), "invalid prediction hash")
    return folder / "predictions.jsonl.gz", pin


def sources(row):
    return [dict(number=n, predictions=snapshot(n)[1]) for n in needs(row)]


def checked_events(q, n, item):
    require(item["sources"] == sources(searches()[n]) and len(item["events"]) == 2, "wrong input group")
    original = item["events"][0]
    require(datetime.fromisoformat(original["end"]) <= datetime.fromisoformat(item["events"][1]["start"]),
            "replay precedes save")
    for (num, args, folder), e in zip(plan(q, n), item["events"], strict=True):
        require(num == e["number"] and e["command"] == q[num]["command"]
                and e["script_sha256"] == q[num]["script_sha256"] and e["exit"] == 0
                and e["seconds"] > 0 and datetime.fromisoformat(e["start"]) <= datetime.fromisoformat(e["end"])
                and e["files"] == stage.result_hashes(ROOT, folder, args[1]) == original["files"]
                and sha(e["output"].encode()) == e["output_sha256"] == original["output_sha256"],
                "bad direct search event or replay")
        yield e


def collect(q, complete):
    table = searches()
    for file in sorted(RECORDS.glob("pc-one-*/assessment-*.json")):
        n = int(file.stem.split("-")[1])
        row = table[n]
        require(receipt(n, row) == file and set(needs(row)) <= complete, "unverified direct inputs")
        for e in checked_events(q, n, read(file)):
            yield e["number"], file.parent.name + "-pc", e["seconds"], file


def ready(q):
    done = set(range(1, 473)) | {int(r["number"]) for r in frame_jobs.tsv(HERE / "completed.tsv")}
    for n, row in searches().items():
        if max(needs(row)) <= 482 or not set(needs(row)) <= done:
            continue
        if {n, n + 1} & done:
            require({n, n + 1} <= done and receipt(n, row).is_file(), "incomplete search evidence")
            continue
        list(plan(q, n))
        yield n


def run(q, n):
    row = searches()[n]
    target = receipt(n, row)
    require(not target.exists() and n in set(ready(q)), "not ready or already recorded")
    active = {int(r["direct"]): r["direct_run"] for r in searches().values()}
    for job in needs(row):
        src = frame_jobs.EXP / active[job] / "predictions.jsonl"
        require(src.resolve().is_relative_to(frame_jobs.EXP.resolve())
                and file_sha(src) == snapshot(job)[1], "unrecognized native predictions")
    # The original assessor verifies the on-disk task journal, prompts and all response hashes.
    # Its --save operation compares existing files instead of replacing them.
    events = stage.calculate(q, n, ROOT, plan)
    item = dict(sources=sources(row), events=events)
    list(checked_events(q, n, item))
    _, _, folder = next(plan(q, n))
    for name in events[0]["files"]:
        data = (ROOT / folder / name).read_bytes()
        safe(gzip.decompress(data) if name.endswith(".gz") else data)
    from replay_one import check
    check(q, n, frame_jobs.inputs())
    put(target, packed(item))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--record", type=int, nargs="+", help="maintainer only, search job numbers from --save")
    args = cli.parse_args()
    queue = script_jobs()
    if args.record:
        for number in args.record:
            run(queue, number)
    else:
        for number in ready(queue):
            print(number, number + 1, queue[number]["command"])
