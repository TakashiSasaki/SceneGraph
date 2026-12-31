"""Replay 477 or 482 candidate merges and reconstruct each sealed request without running a model."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
import sys

from capture import ROOT, require, sha, put
import refine_checkpoint as ref

sys.path.insert(0, str(ROOT / "experiments/016"))
import recognition as rec

ARMS = ("R3", "R4-Q", "R4-G", "R6-noD", "R6-withD")
PAIRS = (("R3", "R4-Q"), ("R3", "R4-G"), ("R6-noD", "R6-withD"))


def check_recipe(source=ref.EGO):
    cfg = json.loads(gzip.decompress((source.dest / "manifest.json.gz").read_bytes()))["config"]
    for name, digest in cfg["code"].items():
        folder = "016" if name == "recognition.py" else "015"
        require(sha((ROOT / "experiments" / folder / name).read_bytes()) == digest, "different recipe "+name)


def rebuild(src, parents, nodes, model, kind):
    deps = ref.dependency_names(model, src["id"], kind)
    scope = rec.upstream(kind+"-"+model)
    require([ref.group(z) for z in deps] == scope, "parent order mismatch")
    status = ref.category(parents, deps)
    if status == "upstream_failed":
        return None, None
    pool, trace = rec.merge([(ref.group(z), nodes[z]) for z in deps])
    require(bool(pool) == (status == "eligible"), "wrong eligibility after merging")
    if not pool:
        return [], dict(no_candidates=True, parents=deps)
    spec = rec.graph_request(model, None, pool)
    spec.update(image_sha256=src["sha256"], source_scope=scope, trace=trace)
    return pool, spec


def table(rows, parents, nodes, write, source=ref.EGO):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n")
    w.writerow(["frame","clip","id"] + [arm+suffix for arm in ARMS for suffix in ("_nodes","_from_D")]
               + ["same_"+a+"_"+b for a,b in PAIRS])
    counts = {b:Counter() for _,b in PAIRS}
    for pos, src in enumerate(rows, 1):
        # R3 and both R6 pools have the same input sources for either verifier.
        pools = {}
        result = [pos, src["clip_id"], src["id"]]
        for arm in ARMS:
            model, kind = (arm[-1], "R4") if arm.startswith("R4-") else ("Q", arm)
            pool, _ = rebuild(src, parents, nodes, model, kind)
            if pool is None:
                result.extend(["-", "-"])
                continue
            result.extend([len(pool), sum(n["origin"] == "R2-D" for n in pool)])
            if pool:
                pools[arm] = [{k:n[k] for k in ("id","label","bbox")} for n in pool]
        for a,b in PAIRS:
            same = int(ref.pack(pools[a]) == ref.pack(pools[b])) if a in pools and b in pools else "-"
            result.append(same)
            counts[b][same] += 1
        w.writerow(result)
    target = source.refinement / "merged.tsv"
    data = buf.getvalue().encode()
    if write:
        put(target, data)
    require(data == target.read_bytes(), "stale candidate table")
    for a,b in PAIRS:
        c = counts[b]
        print(a,b,"equal",c[1],"different",c[0],"not paired",c["-"])


def replay(raw, parents, nodes, source=ref.EGO):
    it = map(json.loads, raw.splitlines())
    header = next(it)
    model = header["model"]
    total = Counter()
    ref.require(header["config"] == source.config, "wrong source configuration")
    rows = ref.sources(source)[header.get("first",1)-1:header["through"]]
    for (k, src, _), row in zip(ref.tasks(rows, model), it, strict=True):
        require(row["task"]["task_id"] == k, "wrong task during replay")
        pool, spec = rebuild(src, parents, nodes, model, ref.group(k)[:-2])
        inputs = [a["text"] for a in row["artifacts"] if a["metadata"]["kind"] == "request"]
        if pool is None:
            require(not inputs and row["task"]["state"] == "upstream_failed", "unexpected request")
            total["skipped"] += 1
        else:
            require(len(inputs) == 1 and ref.pack(json.loads(inputs[0])) == ref.pack(spec),
                    "original and rebuilt request differ for "+k)
            total["requested" if pool else "no_candidates"] += 1
    print(header["stage"], "reconstructed", dict(total))
    return total


def inputs(source=ref.EGO):
    check_recipe(source)
    rows, nodes = ref.sources(source), {}
    parents = ref.direct_parents([r["id"] for r in rows], nodes, source) | ref.dino_parents(nodes, source)
    return rows, parents, nodes


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true", help="maintainer: save an immutable merge table")
    cli.add_argument("--number", type=int, choices=list(ref.SOURCES), default=477)
    a = cli.parse_args()
    source = ref.SOURCES[a.number]
    rows, parents, nodes = inputs(source)
    table(rows, parents, nodes, a.write, source)
    for p in sorted(source.refinement.glob("verify?-*.jsonl.gz")):
        replay(gzip.decompress(p.read_bytes()), parents, nodes, source)
