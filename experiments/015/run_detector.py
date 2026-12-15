"""Run the 015 detector stages under the caller's existing, single-writer journal."""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

import detector as d
import detector_extras as dx
import sg_log


def _read(record):
    data = (sg_log.ROOT / record["path"]).read_bytes()
    if sg_log.digest(data) != record["sha256"]:
        raise ValueError(f"Image hash changed: {record['id']}")
    return data


def _base_plan(journal, record):
    ident = record["id"]
    meta = {"image_sha256": record["sha256"], "path": str(record["path"])}
    keys = []
    for j, query in enumerate(d.QUERIES):
        key = f"D00/{ident}/{j}"
        journal.plan(key, "D00", "dino_query", ident, meta={**meta, "query": query})
        keys.append(key)
    return keys


def _raw_path(journal, tid):
    row = journal.tasks[tid]
    paths = [journal.folder / journal.artifacts[aid]["path"]
             for aid in row["output_artifact_ids"]]
    result, = [path for path in paths if path.name == "raw.npz"]
    return result


def _query(journal, get_model, tid, data, query, *, crop=False):
    req = dict(model="Grounding DINO Tiny", query=query, image_sha256=sg_log.digest(data),
               weights_manifest_sha256=sg_log.sha(d.ASSETS), detector_format=1)

    def predict(folder):
        if crop:
            sg_log.write(folder / "crop.jpg", data)
        return get_model().predict(data, query, folder / "raw.npz")

    return journal.execute(tid, req, predict)


def _reduce(journal, condition, ident, parents, function, meta=None):
    tid = f"{condition}/{ident}"
    journal.plan(tid, condition, "dino_postprocess", ident, parents=parents, meta=meta)
    if any(journal.tasks[k].get("outcome") != "ok" for k in parents):
        journal.skip(tid, "one or more required DINO requests failed")
        return None
    req = dict(condition=condition, tasks=parents, meta=meta or {},
               responses=[journal.tasks[k]["response_artifact_id"] for k in parents])

    def compute(folder):
        result = function()
        if result.get("status") == "invalid":
            result["_outcome"] = "invalid"
        return result

    return journal.execute(tid, req, compute, cacheable=False)


def _jobs(ident, data, nodes):
    """Expand all dependent requests before performing the first additional forward."""
    yield "D01-forward", data, " ".join(d.QUERIES), {}
    yield "D01-reverse", data, " ".join(reversed(d.QUERIES)), {}
    for i, name in enumerate(d.CLASSES):
        yield f"D02-bare-{i}", data, f"{name}.", {}
    for name in ("bike", "mug"):
        yield f"D02-{name}", data, f"a {name}.", {}
    with Image.open(io.BytesIO(data)) as source:
        image = source.convert("RGB")
    for i, rect in enumerate(dx.tile_rectangles(image.size)):
        tile = dx._region(image, rect)
        for j, query in enumerate(d.QUERIES):
            yield f"D07-{i}-{j}", tile, query, {"rect": list(rect)}
    for j, node in enumerate(nodes[:4]):
        rect = dx.crop_rectangle(image.size, [node["bbox"]], .20)
        yield f"D08-{j}", dx._region(image, rect), f"a {node['label']}.", {
            "rect": list(rect), "node": node["id"]}
    for k, pair in enumerate(dx.fixed_pairs(ident, nodes)):
        rect = dx.crop_rectangle(image.size, [n["bbox"] for n in pair], .05)
        tile = dx._region(image, rect)
        for direction in (0, 1):
            a, b = pair[direction], pair[1-direction]
            for pred in (*dx.PREDICATES, "and"):
                key = f"V03-{k}-{direction}-{pred}"
                query = f"a {a['label']} {pred} a {b['label']}."
                yield key, tile, query, {"rect": list(rect), "pair": [a["id"], b["id"]]}


def _extras(journal, get_model, record):
    ident = record["id"]
    parent = f"D00/{ident}"
    base = journal.result(parent)
    if base is None:
        for name in ("D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08", "V03"):
            journal.plan(f"{name}/{ident}", name, "dino_postprocess", ident, parents=[parent])
            journal.skip(f"{name}/{ident}", "D00 candidate set unavailable")
        return
    data = _read(record)
    nodes = base["nodes"]
    preds = [journal.result(tid) for tid in journal.tasks[parent]["parent_task_ids"]]
    jobs = list(_jobs(ident, data, nodes))
    keys = {}
    for key, raw, query, meta in jobs:
        group, suffix = key.split("-", 1)
        tid = f"{group}/{ident}/{suffix}"
        keys[key] = tid
        journal.plan(tid, group, "dino_query", ident, parents=[parent],
                     meta=dict(meta, image_sha256=sg_log.digest(raw), query=query))
    for key, raw, query, meta in jobs:
        _query(journal, get_model, keys[key], raw, query, crop="rect" in meta)

    def lookup(key, raw, query):
        return dx._checked_prediction(journal.result(keys[key]), raw, query)

    def npz_lookup(key, raw, query):
        return lookup(key, raw, query), _raw_path(journal, keys[key])

    def save(group, function, *, groups=None):
        ids = [tid for key, tid in keys.items() if key[:3] in (groups or [group])]
        return _reduce(journal, group, ident, [parent, *ids], function,
                       {"expected_queries": len(ids)})

    # D01 and D02 share one joint-text query for the text threshold comparison.
    def joint():
        return {key: d.select([journal.result(keys[key])], [None])
                for key in ("D01-forward", "D01-reverse")}

    save("D01", joint)
    save("D02", lambda: {k: v for k, v in dx.text_variants(data, preds, lookup).items()
                         if k.startswith("D02-")}, groups=["D01", "D02"])
    sweeps = None

    def filters(group):
        nonlocal sweeps
        if sweeps is None:
            sweeps = dx.sweeps(preds)
        return {k: v for k, v in sweeps.items() if k.startswith(group + "-")}

    for group in ("D03", "D04", "D05", "D06"):
        save(group, lambda g=group: filters(g))
    save("D07", lambda: dx.tile_variants(data, preds, lookup))
    save("D08", lambda: dx.recheck(data, preds, lookup))
    save("V03", lambda: dx.v03(ident, data, nodes, npz_lookup))


def run(journal, sources, extras=False):
    """D00 for every input, then optionally D01-D08 and V03. No annotation access."""
    sources = list(sources)
    if len({s["id"] for s in sources}) != len(sources):
        raise ValueError("Duplicate DINO input IDs")
    model = None

    def get_model():
        nonlocal model
        if model is None:
            model = d.Detector()
            journal.append("detector_environment", **model.environment)
        return model

    plans = [_base_plan(journal, s) for s in sources]
    for i, (record, tids) in enumerate(zip(sources, plans, strict=True), start=1):
        ident = record["id"]
        data = _read(record)
        results = [_query(journal, get_model, tid, data, query)
                   for tid, query in zip(tids, d.QUERIES, strict=True)]
        base = _reduce(journal, "D00", ident, tids, lambda: d.baseline(results))
        journal.snapshot()
        print("D00", i, len(sources), ident, len(base["nodes"]) if base else "failed", flush=True)
    if extras:
        for i, record in enumerate(sources, start=1):
            _extras(journal, get_model, record)
            journal.snapshot()
            print("D01-D08/V03", i, len(sources), record["id"], flush=True)
    return journal.snapshot()
