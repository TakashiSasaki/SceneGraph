"""Recreate shared candidate pools and merge votes without consulting answers."""
import argparse
from collections import Counter
import gzip
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import compare as c
from panel import digest, packed, require, save_or_check, sha
import recognition as r
import paired

POOLS = ("R3", "R6-noD", "R6-withD")
METHODS = ("solo", "union", "both", "label", "fallback")
DIRECTIONS = ("raw", "reverse")
CONDITIONS = list(product(POOLS, METHODS, "QG", DIRECTIONS))


def compact(items):
    return gzip.compress(b"".join(packed(x) + b"\n" for x in items), mtime=0)


def orient(edges, direction):
    require(direction in DIRECTIONS, "unknown orientation")
    return [dict(e, subject_id=e["object_id"], object_id=e["subject_id"])
            if direction == "reverse" and e["predicate"] in paired.PARENTS else e for e in edges]


def combine(pool, outputs, method, prefer):
    require(method in METHODS and prefer in ("Q", "G"), "unexpected method")
    if method == "solo":
        g = outputs[prefer]
        return g["outcome"], g["nodes"], g["edges"]
    good = [g for g in outputs.values() if g["outcome"] == "ok"]
    if len(good) < 2:
        if method == "fallback" and good:
            return "ok", good[0]["nodes"], good[0]["edges"]
        return "incomplete", [], []
    first, second = (outputs[m] for m in (prefer, "G" if prefer == "Q" else "Q"))
    a, b = [{n["id"]: n for n in g["nodes"]} for g in (first, second)]
    left, right = map(paired.relations, (first, second))
    if method in ("union", "fallback"):
        ids, edges = a.keys() | b.keys(), left | right
    else:
        ids, edges = a.keys() & b.keys(), left & right
        if method == "label":
            ids = {k for k in ids if paired.comparison(a[k]["label"], b[k]["label"]) == "same"}
    nodes = [a.get(n["id"]) or b[n["id"]] for n in pool if n["id"] in ids]
    require(len(nodes) == len(ids), "lost node")
    links = [dict(subject_id=x, predicate=p, object_id=y)
             for x, p, y in sorted(edges) if x in ids and y in ids]
    return "ok", nodes, links


def prepare(inputs, name):
    parents = r.upstream(name + "-Q")
    require(parents == r.upstream(name + "-G"), "pool mismatch")
    missing = [p for p in parents if inputs[p]["outcome"] != "ok"]
    outputs = {m: inputs[name + "-" + m] for m in "QG"}
    both = all(g["outcome"] == "ok" for g in outputs.values())
    require(all(bool(missing) == (g["outcome"] == "upstream_failed") for g in outputs.values()),
            "lost upstream failure")
    pool, trace = ([], []) if missing else r.merge([(k, inputs[k]["nodes"]) for k in parents])
    require(all(g["outcome"] == "ok" or not (g["nodes"] or g["edges"]) for g in outputs.values()),
            "failed response cannot contribute")
    comparison = paired.indicators(pool, outputs["Q"], outputs["G"])
    return dict(name=name, parents=parents, missing=missing, pool=pool, trace=trace,
                paired=both, sources=outputs, support=comparison if both else None)


def build(save):
    inputs, costs = c.load_base("all")
    table = {(g["id"], g["condition"]): g for g in inputs}
    require(len(table) == len(inputs) == 336, "base graph count")
    ids = sorted({k for k, name in table})
    graphs, evidence, timing = [], [], {}
    for i in ids:
        item = {name: g for (photo, name), g in table.items() if i == photo}
        image = item["R2-D"]["image"]
        require(all(x["image"] == image for x in item.values()), "mixed frames")
        prepared = {k: prepare(item, k) for k in POOLS}
        before, after = (prepared[k] for k in POOLS[1:])
        if not before["missing"]:
            for field in ("pool", "trace"):
                require(before[field] == after[field][:len(before[field])], "changed R6 prefix")
        evidence.extend(dict(id=i, image=image, **p) for p in prepared.values())
        for source, method, preferred, direction in CONDITIONS:
            name = "/".join((source, method, preferred, direction))
            pair = prepared[source]
            status, nodes, edges = combine(pair["pool"], pair["sources"], method, preferred)
            basis = [source + "-" + m for m in (preferred if method == "solo" else "QG")]
            calls = {}
            for key in basis:
                for aid, sec in costs[i, key].items():
                    require(calls.setdefault(aid, sec) == sec, "different costs for same attempt")
            timing[i, name] = calls
            graphs.append(dict(id=i, image=image, condition=name, nodes=nodes, edges=orient(edges, direction),
                               outcome=status, basis=basis, paired=pair["paired"], pool_sha256=digest(pair["pool"])))
    require(len(timing) == len(graphs) == 1440 and len(evidence) == 72, "incomplete plan")
    files = {"pairs.jsonl.gz": compact(evidence), "graphs.jsonl.gz": compact(graphs)}
    sources = [HERE / "PLAN.md", HERE / "build.py", Path(r.__file__), Path(paired.__file__),
               HERE.parent / "baseline/all/receipt.json"]
    receipt = dict(plan=CONDITIONS, images=ids, results=Counter(g["outcome"] for g in graphs),
                   inputs={p.name: sha(p) for p in sources}, hashes={k: digest(v) for k, v in files.items()})
    files["inputs.json"] = packed(receipt) + b"\n"
    for name, data in files.items():
        save_or_check(HERE / name, data, save)
    print(len(graphs), "graphs", Counter(r["name"] for r in evidence if r["paired"]))
    return graphs, timing, evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    build(parser.parse_args().save)
