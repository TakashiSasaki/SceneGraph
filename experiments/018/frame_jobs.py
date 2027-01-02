"""Cross-reference the frozen direct, staged and detector inputs and CPU search prerequisites."""
import argparse
import csv
import gzip
import io
import json
from collections import defaultdict

from capture import HERE, ROOT, require, read, sha
from stage_assess import NEEDS, PHASE

EXP = ROOT / "experiments/016"
REG = EXP / "frame_one/registration"
INDEX = HERE / "paired/frame-jobs.tsv"
PREVIOUS = {"box-k2-v1": 462, "tum-k2-v1": 472, "ego-k2-v1": 477, "box-gap-v1": 482}


def tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def digest(values):
    return sha(json.dumps(values, separators=(",", ":"), ensure_ascii=False).encode())


def inputs():
    """K3 covers disjoint k2/equal/rest blocks. K4 is a separate order of K2."""
    path = REG / "schedules.tsv.gz"
    require(sha(path.read_bytes()) == read(REG / "summary.json")["matrix_sha256"], "registration changed")
    rows = defaultdict(list)
    with gzip.open(path, "rt", encoding="utf8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            split, stage, method, rec, arm, _, _ = r["condition_id"].split("/")
            if not arm.endswith("-one-global") or method not in ("K3", "K4"):
                continue
            m, kind = arm.split("-", 1)
            ds, clip, part = r["dataset"], r["clip_id"], r["block"]
            ident = r["frame_id"].replace(":", "_")
            require((split, stage, rec, kind) == ("development", "record", "R1", "one-global")
                    and (part == "shuffle") == (method == "K4") and m in ("Q", "G")
                    and r["task_id"] == f"R1-{m}/{ident}", "wrong direct task")
            rows[ds, clip, part, m].append((r["run"], ident, r["image_sha256"]))
    for ds, clip, part, model in rows:
        data = rows[ds, clip, part, model]
        require(len({x[0] for x in data}) == 1 and len({x[1] for x in data}) == len(data),
                "inconsistent run name or duplicate frame")
        other = rows.get((ds, clip, part, "Q" if model == "G" else "G"), [])
        require([v[1:] for v in data] == [v[1:] for v in other], "different Q/G inputs")
        if part == "shuffle":
            before = rows[ds, clip, "k2", model]
            require(sorted(x[1:] for x in data) == sorted(x[1:] for x in before)
                    and data[0][0] != before[0][0], "invalid K2/K4 control")
    return rows


def registration(q):
    commands = {r["command"]: n for n, r in q.items()}
    dino = {(r["dataset"], r["clip"], r["part"]): r for r in tsv(EXP / "frame_dino/plan/runs.tsv")}
    staged = {(r["dataset"], r["clip_id"], r["part"], r["model"]): r
              for r in tsv(EXP / "frame_stage/plan/runs.tsv")}
    rows = inputs()
    require(len(dino) == 56 and len(staged) == 112 and rows.keys() == staged.keys(), "coverage")
    index = {}
    for key, data in rows.items():
        ds, clip, part, model = key
        s, d = staged[key], dino[key[:3]]
        order = digest([x[1] for x in data])
        require(order == s["ordered_ids"] == d["ordered_ids"] and
                len(data) == int(s["frames"]) == int(d["frames"]), "different method inputs")
        run = data[0][0]
        selector = f"{ds} {clip} {part} {model}"
        if run.startswith("frame_one/runs/"):
            require(run == "frame_one/runs/fo-v1-" + selector.replace(" ", "-"), "wrong direct folder")
            direct = commands["016/frame_one/run_one.py run " + selector]
        else:
            require(run.startswith("runs/"), "wrong reused folder")
            direct = PREVIOUS[run.removeprefix("runs/")]
        stage = commands["016/frame_stage/run_stage.py run " + selector]
        require(commands["016/frame_stage/run_stage.py verify " + selector] == stage + 1, "verify id")
        verify_d = commands[f"016/frame_dino/run_dino.py verify {ds} {clip} {part}"]
        phase = PHASE[part]
        base = f"016/frame_one/assess.py {ds} {clip} {phase} {model}"
        searches = []
        for suffix in ("", " --kind staged-global", " --kind staged-local"):
            job = commands[base + suffix + " --save"]
            require(commands[base + suffix] == job + 1, "missing replay")
            searches.append(job)
        require(searches[1:] == [stage + 2, stage + 4], "wrong staged search")
        index[key] = dict(dataset=ds, clip=clip, part=part, model=model, frames=len(data),
                          direct=direct, direct_run=run, staged=stage, dino_verify=verify_d,
                          phase=phase, direct_search=searches[0], global_search=searches[1],
                          local_search=searches[2], ordered_ids=order,
                          ordered_png=digest([r[2] for r in data]))
    for (ds, clip, part, model), r in index.items():
        parents = [index[ds, clip, block, model] for block in NEEDS[r["phase"]]]
        for key in ("direct", "staged"):
            r[key + "_needs"] = ",".join(str(n) for n in dict.fromkeys(p[key] for p in parents))
    require(sum(x["frames"] for x in index.values()) == 37924 and
            len({x["direct"] for x in index.values() if x["direct"] > 482}) == 80 and
            sum(x["frames"] for x in index.values() if x["direct"] > 482) == 32704,
            "wrong workload")
    return sorted(index.values(), key=lambda x: x["direct_search"])


def ready(rows, done):
    """List eligible *searches*, never issue a GPU request or replace a missing output."""
    for r in rows:
        for col in ("direct_search", "global_search", "local_search"):
            start = r[col]
            source = "direct" if col == "direct_search" else "staged"
            needs = {int(n) for n in r[source + "_needs"].split(",")}
            if source == "staged":
                needs |= {n + 1 for n in needs}
            if needs <= done and not {start, start + 1} & done:
                yield start, start + 1, r["clip"], r["phase"], r["model"], col


def table(q, write=False):
    data = registration(q)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(data[0]), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    raw = buf.getvalue().encode()
    if write:
        INDEX.write_bytes(raw)
    require(INDEX.read_bytes() == raw, "frame task table differs")
    return data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--ready", action="store_true", help="show unrecorded CPU searches with completed inputs")
    args = cli.parse_args()
    queue = {int(r["number"]): r for r in tsv(ROOT / "catalog/queue.tsv")}
    matrix = table(queue, args.write)
    print("verified", len(matrix), "partitions and", len(matrix) * 6, "search and replay commands")
    if args.ready:
        done = set(range(1, 473)) | {int(r["number"]) for r in tsv(HERE / "completed.tsv")}
        pending = list(ready(matrix, done))
        print("eligible search pairs", len(pending))
        for item in pending:
            print(*item)
