"""Replay the dev40 coordinate rules on the fixed test outputs without touching the trials."""
import argparse
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import evaluate_core as ec
from detector_transfer import boundary as b
from sg_log import read, stream_rows, packed, sha, digest

SAVED = ec.HERE/"measurements/test-extra-v1.json"
RUNS = ROOT/"reports/extra/receipt.json"
PUBLIC = ROOT/"public_audit/references/receipt.json"
CLASSES = PUBLIC.parent/"classes.tsv"
OUT = ROOT/"reports/tile-replay"
VARIANTS = ("D00", "D07-full-tiles")


def verify(path, expected):
    if sha(path) != expected:
        raise ValueError("checksum mismatch " + str(path))


def records(name, key, expected):
    folder = ec.HERE/"runs"/name
    for file, value in expected.items():
        verify(folder/file, value)
    src = ec.Snapshot(folder)
    data = {}
    for item in src.config["sources"]:
        image = item["id"]
        tid = key + "/" + image
        inputs = ([f"{tid}/{i}" for i in range(10)] if key == "D00" else
                  ["D00/"+image] + [f"{tid}/{t}-{i}" for t in range(4) for i in range(10)])
        if (src.tasks[tid]["parent_task_ids"] != inputs
                or len(src.history[tid]) != 1 or src.tasks[tid]["outcome"] != "ok"):
            raise ValueError("unexpected attempts or sources " + tid)
        src.load(tid, request=True)
        data[image] = (src.load(tid), src.tasks[tid]["selected_attempt_id"])
    return src.config, data


def regions(full, tiles, size, rule, image, log):
    common = b.clean(full, "full", size, rule, image, log)
    inputs = [("full", (0, 0, *size), common)]
    for i, (cur, rect) in enumerate(zip(tiles["D07-sources"], b.tile_rectangles(size), strict=True)):
        if cur["rect"] != list(rect):
            raise ValueError("different tile")
        name = "tile" + str(i)
        wh = (rect[2]-rect[0], rect[3]-rect[1])
        inputs.append((name, rect, b.clean(cur["selection"], name, wh, rule, image, log)))
    return {"D00": common, "D07-full-tiles": b.merge_tiles(inputs, size)}


def compare(row, baseline):
    fields = {"image": "id", "boxes": "n", "targets": "endpoints", "both": "both", "pairs": "p"}
    if (any(row[k] != baseline[v] for k, v in fields.items())
            or baseline["state"] != ("ok" if row["ok"] else "invalid_coordinate")
            or row["strict"] != baseline["sensitivity"]["0.7"]):
        raise ValueError("changed published score " + row["image"])


def summarize(rows, ref, name):
    summary = b.summarize(rows, ref, name)
    summary["strict"] = sum(r["strict"] for r in rows)
    summary["recovered"] = sum(x["ok"] > y["ok"] for x, y in zip(rows, ref, strict=True))
    return summary


def calculate():
    verify(RUNS, "fae911b14cc9c25aa9e7575014d8386710c3a8a9b1651a629ea1e9482b7634c2")
    verify(PUBLIC, "eb6136ddf5bbdb46a7dce5ccb376a1c07918fb6a0f811c6a95f5d2b9fbaaf002")
    verify(CLASSES, read(PUBLIC)["outputs"]["classes.tsv"])
    seal = read(RUNS)
    verify(SAVED, seal["report"])
    saved = read(SAVED)
    pc, parent = records("test-v1", "D00", seal["parent"])
    cc, child = records("test-extra-v1", "D07", seal["child"])
    labels = ec.HERE/"dataset/evaluation/annotations.jsonl"
    verify(labels, saved["annotation_sha256"])
    gts = {g["id"]: g for g in stream_rows(labels)}
    images = {r["id"]: r for r in stream_rows(ec.HERE/"dataset/images.jsonl")}
    if (cc["source_config_sha256"] != digest(pc) or pc["sources"] != cc["sources"]
            or digest(cc) != saved["config_sha256"] or len(gts) != 60
            or not gts.keys() == parent.keys() == child.keys() == images.keys()):
        raise ValueError("different cohort")
    with CLASSES.open(encoding="utf8") as fh:
        absent = {(r["image"], r["category"]) for r in csv.DictReader(fh, delimiter="\t")
                  if r["state"] == "absent"}
    old = {k: {r["id"]: r for r in v} for k, v in saved["first"]["detector"]["rows"].items()}
    cells, changes = {}, []
    for ident, g in sorted(gts.items()):
        img = images[ident]
        verify(ec.HERE/"dataset"/img["path"], img["sha256"])
        size = (img["width"], img["height"])
        full, full_id = parent[ident]
        tiles, tile_id = child[ident]
        originals = {"D00": full, "D07-full-tiles": tiles["D07-full-tiles"]}
        for rule in b.RULES:
            variants = regions(full, tiles, size, rule, ident, changes)
            for v in VARIANTS:
                for cap in b.CAPS:
                    cand = b.rescore(variants[v], cap)
                    scored = b.score(g, cand, {c for i,c in absent if i == ident})
                    nodes = [dict(n, uid=n["id"]) for n in cand["nodes"]]
                    row = dict(variant=v, rule=rule, cap=cap or "all", **scored,
                               strict=int(ec.detect(g, nodes, threshold=.7)["both"]),
                               full_attempt=full_id, tile_attempt=tile_id if v != "D00" else "-")
                    if rule == "original" and cap == 12:
                        b.check_original(cand, originals[v])
                        compare(row, old[v][ident])
                    cells.setdefault((v, rule, cap), []).append(row)
    groups = []
    for (v, rule, cap), rows in cells.items():
        groups.append(summarize(rows, cells[v, "original", 12], "same_original12"))
        if v != "D00":
            groups.append(summarize(rows, cells["D00", rule, cap], "D00_matched"))
    return groups, [r for values in cells.values() for r in values], changes


def run(save):
    counts, rows, changes = calculate()
    files = {"counts.tsv": b.tsv(counts), "images.tsv": b.tsv(rows), "changes.tsv": b.tsv(changes)}
    paths = [Path(__file__), Path(b.__file__), RUNS, PUBLIC, SAVED, ec.HERE/"dataset/images.jsonl",
             ec.HERE/"detector.py", ec.HERE/"detector_extras.py", ec.HERE/"evaluate_core.py"]
    files["receipt.json"] = packed(dict(
        inputs={p.relative_to(ec.HERE).as_posix(): sha(p) for p in paths},
        outputs={k: digest(v) for k, v in files.items()}, rows=len(rows))) + b"\n"
    if save:
        OUT.mkdir(exist_ok=True, parents=True)
    for name, content in files.items():
        dest = OUT/name
        if save and not dest.exists():
            with dest.open("xb") as f:
                f.write(content)
        verify(dest, digest(content))
    print("verified", len(rows), "rows", sha(OUT/"receipt.json"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    run(cli.parse_args().save)
