"""Reproduce dev40-v1 D08 from actual saved D00/D08 outputs, including failed image bundles."""
import gzip
import io
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
CURRENT = HERE.parent / "current"
sys.path.insert(0, str(CURRENT))

import archive_current as audit
from archive_current import (DEV, ROOT, core, detector, digest, dx, packed, read, require, sha)
from sources import OI

NAME = "dev40-v1"
PRIOR = CURRENT / "reports" / NAME
PIN = "a7b580b9e0aa92645d1fd2035f38651af303ff52fac73fa0050a503e9364f5e0"
FOCUS = "86463a5a7dcb1a69"


def prior():
    require(sha(PRIOR / "receipt.json") == PIN, "different parent measurement")
    lock = read(PRIOR / "receipt.json")
    require(lock["run"] == NAME and lock["config"] == audit.RUNS[NAME]
            and lock["first_attempt"] and lock["prior_receipt"] == audit.PRIOR_HASH, "different run")
    for name, h in lock["code"].items():
        require(sha(ROOT / name) == h, "upstream script changed " + name)

    def load(f):
        raw = (PRIOR / f).read_bytes()
        if f.endswith(".gz"):
            raw = gzip.decompress(raw)
        require(digest(raw) == lock["decoded_sha256"][f], "parent output changed " + f)
        return raw

    records = [json.loads(x) for x in load("d08_crops.jsonl.gz").splitlines()]
    evidence = [json.loads(x) for x in load("evidence.jsonl.gz").splitlines()]
    tasks = {r["task"]: r for r in evidence if r["task"].startswith(("D00/", "D08/"))}
    crops = {(r["image"], r["seed"]["id"]): r for r in records}
    require(len(tasks) == 640 and len(crops) == len(records) == 160, "scope")
    return tasks, crops, load("d08.tsv"), load("d08_images.tsv")


def decode(path, pred):
    raw = path.read_bytes()
    require(digest(raw) == pred["raw_sha256"], "raw tensor hash")
    with np.load(io.BytesIO(raw), allow_pickle=False) as arrays:
        size = [pred["width"], pred["height"]]
        require(arrays["image_size_wh"].tolist() == size and arrays["query"].item() == pred["query"]
                and arrays["image_sha256"].item() == pred["image_sha256"], "raw tensor identity")
        boxes = arrays["pred_boxes"]
        logits = arrays["logits"]
        require(boxes.dtype == np.float32 and boxes.shape == (900, 4)
                and logits.shape[0] == len(boxes) and np.isfinite(boxes).all(), "tensor shape")
        with np.errstate(over="ignore"):
            probs = 1 / (1 + np.exp(-logits.max(axis=1)))
    indices = np.flatnonzero(probs > np.float32(pred["min_box_threshold"])).tolist()
    require(indices == [r["index"] for r in pred["rows"]], "raw score export")
    corners = np.c_[boxes[:, :2] - boxes[:, 2:]/2, boxes[:, :2] + boxes[:, 2:]/2]
    pixels = corners * np.asarray(size*2, dtype=np.float32)
    records = {}
    for r in pred["rows"]:
        j = r["index"]
        require(r["xyxy"] == pixels[j].tolist() and abs(r["score"]-float(probs[j])) <= 2e-7,
                "raw coordinates or score changed")
        records[j] = dict(cxcywh=boxes[j].tolist(), corners=corners[j].tolist(), xyxy=r["xyxy"],
                          score=r["score"], score_error=abs(r["score"]-float(probs[j])))
    return records


def geometry(pixels, rect, size):
    w, h = rect[2]-rect[0], rect[3]-rect[1]
    local = [v / s for v, s in zip(pixels, [w, h, w, h], strict=True)]
    over = [max(0, -pixels[0]), max(0, -pixels[1]), max(0, pixels[2]-w), max(0, pixels[3]-h)]
    projected = dx._mapped(local, rect, size)
    strict = detector._normalized(pixels, w, h)
    clipped = [min(1., max(0., v)) for v in local]
    # Exploratory only. Cap AFTER NMS, with a strict subpixel guard, never change a source response.
    eligible = strict is None and max(over) < 1. and detector._area(clipped) > 0
    return dict(local=local, over_px=over, tolerance_px=[w*1e-4, h*1e-4, w*1e-4, h*1e-4],
                outside=[k for k, v in zip(("left", "top", "right", "bottom"), over) if v],
                projected=projected, outside_photo=any(x < 0 or x > 1 for x in projected),
                strict=strict, alternative=dx._mapped(clipped, rect, size) if eligible else None)


def diagnose(p, index, base, record, patch, arrays, query, seed_query):
    i, size = p["id"], (p["width"], p["height"])
    seed, rect, selection = patch["original"], patch["rect"], patch["selection"]
    require(seed == base["nodes"][index] == record["seed"] and query["image_sha256"] == patch["sha256"]
            and query["query"] == "a " + seed["label"] + ".", "wrong crop")
    require([query["width"], query["height"]] == [rect[2]-rect[0], rect[3]-rect[1]], "crop dimensions")
    require(record["label"] == seed["label"], "wrong seed class")
    full = rect == [0, 0, *size]
    if record["status"] == "ok":
        require(record["rect"] == rect and record["candidates"] == patch["comparisons"], "official crop drift")
    else:
        require(record["status"] == "invalid" and record["repeated"] is None, "wrong missing result")
    traces = []
    for tr in selection["trace"]:
        j = tr["index"]
        decoded = arrays[j]
        geom = geometry(decoded["xyxy"], rect, size)
        require(geom["strict"] == tr["bbox"] and tr["xyxy"] == decoded["xyxy"], "decoding changed")
        invalid = tr["state"] == "invalid_coordinate"
        if invalid:
            require(geom["strict"] is None and [0, j] in selection["invalid"], "not a coordinate error")
        traces.append(dict(index=j, stage=tr["state"], decoded=decoded, geometry=geom,
                           rank=tr.get("rank"), text=tr["decoded"]["0.25"]))
    require(len(traces) == len(arrays), "missing export")
    mapped = patch["comparisons"]
    best = max(mapped, key=lambda r: r["iou"], default=None)
    extra = []
    if selection["status"] == "invalid":
        for tr in traces:
            g = tr["geometry"]
            if tr["stage"] not in ("accepted", "invalid_coordinate"):
                continue
            box = dx._mapped(g["strict"], rect, size) if g["strict"] else g["alternative"]
            require(box is not None, "outside the subpixel diagnostic scope")
            extra.append(dict(local_id="n"+str(tr["rank"]), mapped=box, score=tr["decoded"]["score"],
                              iou=detector.iou(box, seed["bbox"])))
    proposed = max(extra, key=lambda r: r["iou"], default=best)
    neighbors = [dict(id=n["id"], label=n["label"], score=n["score"], iou=detector.iou(seed["bbox"], n["bbox"]))
                 for n in base["nodes"] if n["label"] != seed["label"]]
    return dict(image=i, task=f"D08/{i}/{index}", seed_task=seed_query, size=size,
                image_sha256=p["sha256"], crop_sha256=patch["sha256"], raw_sha256=query["raw_sha256"],
                rect=rect, full=full, area_ratio=(rect[2]-rect[0])*(rect[3]-rect[1])/(size[0]*size[1]),
                seed=seed, state=record["state"], direct=record["direct"], class_row=record["class_row"],
                parent=record["status"], local=selection["status"], comparisons=mapped, best=best,
                diagnostic=proposed, traces=traces, neighbors=neighbors)


def replay():
    import torch
    torch.set_num_threads(1)
    audit.pinned()
    tasks, seeds, d08, image_results = prior()
    snap, images = audit.snapshot(NAME)
    require(set(tasks) == {k for k in snap.tasks if k.startswith(("D00/", "D08/"))}, "new D00/D08 tasks")
    wanted = {a for tid in tasks for a in snap.tasks[tid]["output_artifact_ids"]}
    for meta in core.prefix(snap.folder / "artifacts.jsonl"):
        if meta["artifact_id"] in wanted:
            snap.artifacts[meta["artifact_id"]] = meta
    outputs = {}
    for p in images:
        i = p["id"]
        for tid, row in tasks.items():
            if tid.split("/")[1] != i:
                continue
            t = snap.tasks[tid]
            a = snap.artifacts[t["response_artifact_id"]]
            require(snap.status(tid, True) == row["status"] == row["final"]
                    and row["response"] == a["path"] and row["sha256"] == a["sha256"]
                    and row["request"] == t["request_sha256"] and row["event"] == t["event_seq"]
                    and row["parents"] == t["parent_task_ids"] and row["attempt"] == t["selected_attempt_id"],
                    "parent evidence mismatch " + tid)
            result = audit.request(snap, tid, p, tid[:3] if tid.count("/") == 1 else None)
            if result is None:
                require(tid == "D08/"+i and row["status"] == "invalid", "unexpected source failure")
                # Read the intact failed output for diagnosis only. Never change its status.
                result = snap.load(tid)
                require(result["_outcome"] == result["status"] == "invalid", "invalid response drift")
            outputs[tid] = result
    details, verified = [], []
    for p in images:
        i = p["id"]
        raw = (DEV / p["path"]).read_bytes()
        base = outputs["D00/"+i]
        preds = [outputs[f"D00/{i}/{j}"] for j in range(10)]
        require(detector.baseline(preds) == base, "D00 replay drift")

        def lookup(key, data, text):
            return dx._checked_prediction(outputs[f"D08/{i}/{key.split('-')[1]}"], data, text)

        replayed = dx.recheck(raw, preds, lookup)
        saved = outputs["D08/"+i]
        require(replayed == {k: v for k, v in saved.items() if k != "_outcome"}, "D08 replay drift")
        verified.append(dict(image=i, status=saved["status"], seed_status=base["status"],
                             seeds=len(replayed["details"])))
        for j, patch in enumerate(replayed["details"]):
            tid = f"D08/{i}/{j}"
            pred = outputs[tid]
            path = (snap.folder/tasks[tid]["response"]).with_name("raw.npz")
            array_rows = decode(path, pred)
            key = patch["original"]["id"]
            source, = [x["source"] for x in base["trace"] if x.get("id") == key]
            seed_task = f"D00/{i}/{source[0]}"
            diag = diagnose(p, j, base, seeds[i, key], patch, array_rows, pred, seed_task)
            diag.update(seed_index=source[1], seed_response=tasks[seed_task]["response"],
                        response=tasks[tid]["response"], bundle=tasks["D08/"+i]["response"])
            details.append(diag)
    require(audit.tabulate(verified) == image_results and len(details) == 160, "parent image statuses")
    return details, images, d08
