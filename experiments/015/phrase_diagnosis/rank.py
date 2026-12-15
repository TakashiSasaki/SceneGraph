"""CPU replay of the original V03 requests and proposal-only alternatives on dev40."""
import argparse
from collections import Counter
import gzip
import itertools
import json
import math
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
OUT = HERE / "reports"
EXP = HERE.parent
RUN = EXP / "runs/dev40-v1"
sys.path.insert(0, str(EXP))
import detector as d
import detector_extras as dx
from evaluate_core import Snapshot, prefix
from sg_log import ROOT, digest, packed, read, sha

RANKS = ("hash", "score", "center", "gap", "cover", "neighbor", "mix", "different", "label", "spatial")


def require(b, msg):
    if not b:
        raise ValueError(msg)


def key(a, b):
    return ":".join(sorted([a, b]))


def edge_key(e):
    return key(e["subject_id"], e["object_id"])


def order(ident, nodes, rules):
    """All ranks are based on D00 and fixed rules. No image-specific labels or annotations."""
    pairs = {}
    for a, b in itertools.combinations(nodes, 2):
        u, v = a["bbox"], b["bbox"]
        gap = [max(0., u[k] - v[k+2], v[k] - u[k+2]) for k in (0, 1)]
        center = math.dist(dx._center(u), dx._center(v))
        pairs[key(a["id"], b["id"])] = dict(
            ids=[a["id"], b["id"]], same=a["label"] == b["label"],
            hash=digest([ident, sorted([[n["label"], n["bbox"]] for n in (a,b)])]),
            score=min(a["score"], b["score"]), center=center, gap=math.hypot(*gap),
            cover=d._intersection(u, v)/min(d._area(u), d._area(v)))
    near = {}
    for n in nodes:
        i = n["id"]
        eligible = [k for k, p in pairs.items() if i in p["ids"]]
        near[i] = {k: j for j, k in enumerate(
            sorted(eligible, key=lambda k: (pairs[k]["center"], pairs[k]["hash"])), 1)}
    for k, p in pairs.items():
        p["near"] = [near[i][k] for i in p["ids"]]
    flags = {m: {edge_key(e) for e in rules[m]["edges"]} for m in ("V01", "V02")}
    rank = {}

    def put(name, fn):
        rank[name] = sorted(pairs, key=lambda k: (fn(k, pairs[k]), pairs[k]["hash"]))

    put("hash", lambda k, p: 0)
    require(rank["hash"][:6] == [key(a["id"], b["id"]) for a,b in dx.fixed_pairs(ident, nodes)],
            "different original selection")
    put("score", lambda k, p: -p["score"])
    put("center", lambda k, p: p["center"])
    put("gap", lambda k, p: (p["gap"], p["center"]))
    put("cover", lambda k, p: (-p["cover"], p["gap"], p["center"]))
    put("neighbor", lambda k, p: (max(p["near"]), sum(p["near"]), p["center"]))
    mix = Counter()
    for channel in ("score", "cover", "neighbor"):
        for j, k in enumerate(rank[channel], 1):
            mix[k] += j
    put("mix", lambda k, p: mix[k])
    put("different", lambda k, p: (p["same"], mix[k]))
    put("label", lambda k, p: (k not in flags["V01"], p["same"], mix[k]))
    put("spatial", lambda k, p: (k not in flags["V02"], p["same"], mix[k]))
    require(tuple(rank) == RANKS, "unexpected rankers")
    return rank, pairs


def small(score):
    """Keep the alternatives responsible for a bottleneck tie, not all 900 raw rows."""
    value = score["score"]
    eligible = score.get("eligible", [[], []])
    row_sets = [[v["index"] for v in group if value is not None and v["score"] >= value]
                for group in eligible]
    count = len(row_sets[0])*len(row_sets[1]) - len(set(row_sets[0]) & set(row_sets[1]))
    require(count == score.get("best_count", 0), "unexplained noun assignment")
    return dict(status=score["status"], score=value, alternatives=count, rows=row_sets,
                key=score["key"], query=score["query"], raw_sha256=score["raw_sha256"])


def raw(s, tid, data, query):
    task = s.tasks[tid]
    owner = task.get("reused_from", tid)
    request = s.load(tid, request=True)
    prediction = s.result(tid, True)
    image = digest(data)
    require(request["image_sha256"] == image == task["meta"]["image_sha256"] and
            request["query"] == query == task["meta"]["query"] and prediction, "request mismatch")
    arts = [s.artifacts[k] for k in task["output_artifact_ids"]]
    require(all(a["task_id"] == owner and a["attempt_id"] == task["selected_attempt_id"] for a in arts),
            "foreign artifact")
    paths = {Path(a["path"]).name: (s.folder/a["path"]).resolve() for a in arts}
    require(all(p.is_relative_to(s.folder) for p in paths.values()), "path outside run")
    for a in arts:
        name = Path(a["path"]).name
        if name == "crop.jpg":
            require(a["sha256"] == sha(paths[name]) == image, "crop mismatch")
        if name == "raw.npz":
            require(a["sha256"] == prediction["raw_sha256"], "wrong saved array")
    require("crop.jpg" in paths and "raw.npz" in paths, "missing files")
    return prediction, paths["raw.npz"]


def replay_one(s, source):
    ident = source["id"]
    picture = (ROOT / source["path"]).read_bytes()
    require(digest(picture) == source["sha256"], "original image")
    base = f"D00/{ident}"
    queries = [f"{base}/{i}" for i in range(10)]
    require(s.tasks[base]["parent_task_ids"] == queries, "D00 dependencies")
    results = [s.result(t, True) for t in queries]
    selection = d.baseline(results)
    require(selection == s.result(base, True) and selection["status"] == "ok"
            and all(r["image_sha256"] == source["sha256"] for r in results), "D00 mismatch")
    nodes = selection["nodes"]
    rules = {m: v for m, v in dx.rules(nodes).items() if m != "V00"}
    rank, pairs = order(ident, nodes, rules)
    tid = f"V03/{ident}"
    proof = [base]

    def fetch(task_key, crop, query):
        task = tid + "/" + task_key.split("-", 1)[1]
        proof.append(task)
        require(s.tasks[task]["parent_task_ids"] == [base], "V03 source")
        return raw(s, task, crop, query)

    replay = dx.v03(ident, picture, nodes, fetch)
    require(proof == s.tasks[tid]["parent_task_ids"] and replay == s.result(tid, True), "V03 drift")
    subset = {}
    for k, group in zip(rank["hash"][:6], replay["pairs"], strict=True):
        require([n["id"] for n in group["local"]] == pairs[k]["ids"], "wrong proposal")
        subset[k] = {**group, "scores": [{k: small(v) for k, v in direction.items()}
                                        for direction in group["scores"]]}
    return dict(id=ident, nodes=nodes, pairs=pairs, rank=rank, rules=rules, subset=subset,
                edges=replay["edges"], source=source["sha256"], result=digest(replay))


def save_or_check(files, save):
    if save:
        OUT.mkdir(exist_ok=True)
        require(not any((OUT/k).exists() for k in files), "refuse overwrite")
    for name, data in files.items():
        if save:
            with (OUT/name).open("xb") as f:
                f.write(data)
        require((OUT/name).read_bytes() == data, "report differs " + name)


def run(save):
    s = Snapshot(RUN)
    require(s.config["phase"] == "dev40" and len(s.config["sources"]) == 40, "dev40 only")
    jobs = {k: t for k, t in s.tasks.items() if t["condition_id"] in ("D00", "V03")
            and t["stage"] in ("dino_query", "dino_postprocess")}
    require(all(s.status(t, True) == "ok" and len(s.history[r.get("reused_from", t)]) == 1
                for t, r in jobs.items()), "non-original attempt")
    for a in prefix(s.folder/"artifacts.jsonl"):
        if a["task_id"] in jobs:
            s.artifacts[a["artifact_id"]] = a
    data = [replay_one(s, source) for source in s.config["sources"]]
    blob = gzip.compress(b"".join(packed(r)+b"\n" for r in data), mtime=0)
    files = [Path(__file__), EXP/"detector.py", EXP/"detector_extras.py", EXP/"evaluate_core.py",
             EXP/"sg_log.py"]
    info = dict(run=s.run_id, phase=s.config["phase"], config=s.fp, tasks=digest(jobs),
                images=len(data), ranks=digest(blob), code={p.name: sha(p) for p in files},
                cost=s.cost([k for k, t in jobs.items() if t["condition_id"] == "V03"]))
    save_or_check({"ranks.jsonl.gz": blob, "frozen.json": packed(info)+b"\n"}, save)
    print(info)


def load():
    meta = read(OUT/"frozen.json")
    blob = (OUT/"ranks.jsonl.gz").read_bytes()
    require(digest(blob) == meta["ranks"] and meta["phase"] == "dev40", "changed rank")
    return meta, list(map(json.loads, gzip.decompress(blob).splitlines()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    run(p.parse_args().save)
