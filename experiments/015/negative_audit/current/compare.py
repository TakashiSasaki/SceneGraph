"""Replay current development object outputs. Reuse the sealed class annotations, not the old predictions."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from archive_current import (CLASSES, HERE, METHODS, MODELS, PREV, PRIOR_HASH, PROGRAMS, RUNS,
                             TYPES, core, digest, hashed, outputs, packed, pending, pinned,
                             references, require, rows, sha, snapshot, tabulate)

REPORTS = HERE / "reports"
PAIRS = [("D00", m) for m in METHODS if m != "D00"] + [
    ("OQ", "JQ"), ("OG", "JG"), ("OQ", "OG"), ("JQ", "JG")]


def cells(i, method, task, refs):
    ok = task["status"] == "ok"
    data = task["data"]
    require(ok == (data is not None), "unusable output")
    nodes = data["nodes"] if ok else []
    require(len({n["id"] for n in nodes}) == len(nodes)
            and all(n["label"] in CLASSES for n in nodes), "invalid object identifiers or vocabulary")
    for k in CLASSES:
        ref = refs[i, k]
        selected = [n for n in nodes if core.norm(n["label"]) == k]
        yield dict(image=i, method=method, label=k, status=task["status"], task=task["task"],
                   state=ref["state"], direct=ref["direct"], class_row=ref["line"],
                   count=len(selected) if ok else None, nodes=selected if ok else None,
                   negative_lines=ref["negative_lines"], positive_lines=ref["positive_lines"])


def summarize(method, data, view="state"):
    n = len(data)//len(CLASSES)
    valid = [r for r in data if r["status"] == "ok"]
    successful = {r["image"] for r in valid}
    detected = {r["image"] for r in valid if r["count"]}
    require(len(valid) == len(CLASSES)*len(successful)
            and n*len(CLASSES) == len({(r["image"], r["label"]) for r in data}) == len(data),
            "incomplete method")
    out = dict(method=method, planned=n, processed=len(successful), failed=n-len(successful),
               empty=len(successful-detected), candidates=sum(r["count"] for r in valid))
    for state in TYPES:
        group = [r for r in data if r[view] == state]
        used = [r for r in group if r["status"] == "ok"]
        out["planned_"+state] = len(group)
        out["eligible_"+state] = len(used)
        out["emitted_"+state] = sum(r["count"] > 0 for r in used)
        out["nodes_"+state] = sum(r["count"] for r in used)
        out[state+"_images"] = len({r["image"] for r in used if r["count"]})
    require(sum(out["nodes_"+k] for k in TYPES) == out["candidates"]
            and sum(out["eligible_"+k] for k in TYPES) == len(valid), "unaccounted class")
    return out


def by_class(method, data):
    for k in CLASSES:
        group = [r for r in data if r["label"] == k]
        for state in TYPES:
            subset = [r for r in group if r["state"] == state]
            eligible = [r for r in subset if r["status"] == "ok"]
            yield dict(method=method, label=k, state=state, planned=len(subset), eligible=len(eligible),
                       emitted=sum(r["count"] > 0 for r in eligible), nodes=sum(r["count"] for r in eligible))


def contrast(a, b):
    left, right = a[0]["method"], b[0]["method"]
    counters = {k: Counter() for k in TYPES}
    for x, y in zip(a, b, strict=True):
        require(all(x[k] == y[k] for k in ("image", "label", "state")), "different pairing")
        c = counters[x["state"]]
        if x["count"] is None or y["count"] is None:
            c["unpaired"] += 1
            continue
        c["paired"] += 1
        c["new"] += int(not x["count"] and y["count"] > 0)
        c["gone"] += int(x["count"] > 0 and not y["count"])
        c["both"] += int(bool(x["count"]) and bool(y["count"]))
        c["neither"] += int(not x["count"] and not y["count"])
        c["boxes_before"] += x["count"]
        c["boxes_after"] += y["count"]
    for state, c in counters.items():
        require(c["paired"] == sum(c[k] for k in ("new", "gone", "both", "neither")), "pair count")
        yield dict(before=left, after=right, state=state, **{
            k: c[k] for k in ("paired", "unpaired", "new", "gone", "both", "neither", "boxes_before", "boxes_after")})


def crops(i, tasks, refs):
    """A D08 observation is conditional on a D00 hit, never an image-class negative."""
    base, follow = tasks["D00"], tasks["D08"]
    if base["status"] != "ok":
        require(follow["status"] != "ok", "D08 available without D00")
        return []
    seeds = base["data"]["nodes"][:4]
    passed = follow["status"] == "ok"
    entries = follow["data"]["details"] if passed else [None] * len(seeds)
    output = []
    for seed, patch in zip(seeds, entries, strict=True):
        k = seed["label"]
        ref = refs[i, k]
        ok = patch is not None
        if ok:
            require(seed == patch["original"] and patch["selection"]["status"] == "ok"
                    and all(w["label"] == k for w in patch["selection"]["nodes"]), "changed D08 seed")
        items = patch["comparisons"] if ok else None
        peak = max((x["iou"] for x in items), default=0.) if ok else None
        output.append(dict(image=i, seed=seed, label=k, state=ref["state"], direct=ref["direct"],
                           class_row=ref["line"], task=follow["task"], status=follow["status"],
                           rect=patch["rect"] if ok else None, candidates=items, peak=peak,
                           repeated=peak >= .5 if ok else None))
    return output


def crop_summary(data):
    for view in ("state", "direct"):
        for k in TYPES:
            group = [r for r in data if r[view] == k]
            valid = [r for r in group if r["status"] == "ok"]
            yield dict(view=view, state=k, seeds=len(group), usable=len(valid), failed=len(group)-len(valid),
                       unique_image_classes=len({(r["image"], r["label"]) for r in valid}),
                       any_box=sum(bool(r["candidates"]) for r in valid),
                       boxes=sum(len(r["candidates"]) for r in valid),
                       repeated=sum(r["repeated"] for r in valid))


def verify_dev8(primary, cells_by_method):
    old = {r["method"]: r for r in rows("summary.tsv") if r["split"] == "dev8"}
    for item in primary:
        match = old[item["method"]]
        for k, v in item.items():
            if k in match:
                require(str(v) == match[k], "prior dev8 aggregate changed " + item["method"] + "/" + k)
    expected = {(r["method"], r["image"], r["node"]): (r["label"], r["state"], json.loads(r["bbox"]),
                                                        float(r["score"]) if r["score"] else None)
                for r in rows("nodes.tsv") if r["split"] == "dev8" and r["method"] in METHODS}
    actual = {(m, r["image"], (m if m in MODELS else "D") + "/" + n["id"]):
              (r["label"], r["state"], n["bbox"], n.get("score"))
              for m, group in cells_by_method.items() for r in group for n in r["nodes"] or []}
    require(expected == actual and len(actual) == sum(x["candidates"] for x in primary), "prior dev8 nodes differ")
    return len(actual)


def analyze(run, results, refs):
    matrix = {m: [r for i, d in results.items() for r in cells(i, m, d[m], refs)] for m in METHODS}
    primary = [summarize(k, v) for k, v in matrix.items()]
    checked = verify_dev8(primary, matrix) if run == "dev8-v1" else None
    negative = []
    for group in matrix.values():
        for r in group:
            if r["state"] == "absent":
                negative.append(dict(method=r["method"], image=r["image"], label=r["label"],
                                     status=r["status"], count=r["count"] if r["count"] is not None else "NA",
                                     negative_lines=r["negative_lines"], nodes=r["nodes"] or [], task=r["task"]))
    per_crop = [r for i, d in results.items() for r in crops(i, d, refs)]
    per_image = [dict(image=i, status=d["D08"]["status"], seed_status=d["D00"]["status"],
                      seeds=min(4, len(d["D00"]["data"]["nodes"])) if d["D00"]["data"] is not None else "NA")
                 for i, d in results.items()]
    tables = {"summary.tsv": primary, "verification_only.tsv": [summarize(k, v, "direct") for k, v in matrix.items()],
              "by_class.tsv": [row for k, data in matrix.items() for row in by_class(k, data)],
              "paired.tsv": [row for a, b in PAIRS for row in contrast(matrix[a], matrix[b])],
              "absences.tsv": negative, "d08.tsv": list(crop_summary(per_crop)), "d08_images.tsv": per_image,
              "d08_crops.jsonl.gz": per_crop, "cells.jsonl.gz": [r for group in matrix.values() for r in group]}
    return tables, checked


def publish(folder, data, save):
    require(folder.resolve() == folder, "redirected output")
    if save and not folder.exists():
        folder.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=folder.parent) as tmp:
            stage = Path(tmp)/"report"
            stage.mkdir()
            for k, v in data.items():
                (stage/k).write_bytes(gzip.compress(v, mtime=0) if k.endswith(".gz") else v)
            stage.rename(folder)
    require(folder.is_dir() and {f.name for f in folder.iterdir()} == set(data), "missing or extra output")
    for k, expected in data.items():
        raw = (folder/k).read_bytes()
        require((gzip.decompress(raw) if k.endswith(".gz") else raw) == expected, "report drift " + k)


def run(name, action):
    pinned()
    s, images = snapshot(name)
    missing = pending(s, images)
    if action == "status":
        print(name, "pending", sum(missing.values()), dict(missing))
        return 2 if missing else 0
    require(not missing, "pending, no partial scores written " + str(dict(missing)))
    code = hashed(PROGRAMS)
    results, proof = outputs(s, images)
    # All CPU parsing/replay above precedes the public label join.
    refs = references(images)
    tables, matched = analyze(name, results, refs)
    tables["evidence.jsonl.gz"] = [dict(task=t, **v) for t, v in proof.items()]
    contents = {f: (tabulate(data) if f.endswith(".tsv") else b"".join(packed(x)+b"\n" for x in data))
                for f, data in tables.items()}
    pinned()
    require(code == hashed(PROGRAMS), "code changed")
    receipt = dict(run=name, config=s.fp, input_photos=s.config["sources"], first_attempt=True,
                   dev8_nodes_checked=matched, prior_receipt=PRIOR_HASH, code=code,
                   states=Counter(r["state"] for r in refs.values()),
                   verification_only=Counter(r["direct"] for r in refs.values()),
                   jobs=digest({t: s.tasks[t] for t in proof}), methods=METHODS,
                   class_file=PREV.relative_to(HERE.parents[3]).as_posix()+"/classes.tsv",
                   rows={k: len(v) for k, v in tables.items()}, decoded_sha256={k: digest(v) for k, v in contents.items()})
    contents["receipt.json"] = packed(receipt)+b"\n"
    publish(REPORTS / name, contents, action == "save")
    print("verified", name, receipt["rows"], receipt["states"])
    print("method processed failed absent/human absent boxes presence unknown")
    for r in tables["summary.tsv"]:
        print(r["method"], r["processed"], r["failed"],
              f"{r['emitted_absent']}/{r['eligible_absent']}", r["nodes_absent"],
              r["emitted_presence_evidence"], r["emitted_unknown"])
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", choices=tuple(RUNS))
    group = p.add_mutually_exclusive_group(required=True)
    for flag in ("save", "check", "status"):
        group.add_argument("--"+flag, action="store_const", const=flag, dest="action")
    args = p.parse_args()
    raise SystemExit(run(args.run, args.action))
