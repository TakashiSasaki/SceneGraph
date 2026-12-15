"""D01-D08 and V00-V03. All actual inference is delegated to a caller-owned task logger."""
from __future__ import annotations

import hashlib
import io
import itertools
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from detector import (CLASSES, QUERIES, _area, _digest, _intersection, _result,
                      baseline, iou, select)


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _checked_prediction(p, data, query):
    if p["query"] != query or p["image_sha256"] != _hash(data):
        raise ValueError("Wrong query/image supplied to DINO postprocessing")
    return p


def _region(image, rect):
    output = io.BytesIO()
    image.crop(rect).save(output, format="JPEG", quality=95, subsampling=0)
    return output.getvalue()


def tile_rectangles(size):
    w, h = size
    tw, th = (3 * w + 4) // 5, (3 * h + 4) // 5
    return [(x, y, x + tw, y + th) for y in (0, h - th) for x in (0, w - tw)]


def crop_rectangle(size, boxes, margin):
    width, height = size
    left, top = min(x[0] for x in boxes), min(x[1] for x in boxes)
    right, bottom = max(x[2] for x in boxes), max(x[3] for x in boxes)
    mx, my = margin * (right - left), margin * (bottom - top)
    return (max(0, math.floor((left - mx) * width)), max(0, math.floor((top - my) * height)),
            min(width, math.ceil((right + mx) * width)), min(height, math.ceil((bottom + my) * height)))


def _mapped(box, rect, size):
    x, y, right, bottom = rect
    w, h = size
    return [(x + box[0] * (right - x)) / w, (y + box[1] * (bottom - y)) / h,
            (x + box[2] * (right - x)) / w, (y + box[3] * (bottom - y)) / h]


def _ranked(trace):
    return sorted((r for r in trace if "rank" in r), key=lambda r: r["rank"])


def merge_tiles(regions, size):
    """regions is a list of (region_id, rectangle, selection). No cap before merging."""
    accepted, log = [], []
    for region, rect, selected in regions:
        earlier = accepted.copy()
        for row in _ranked(selected["trace"]):
            source = [region, *row["source"]]
            box = _mapped(row["bbox"], rect, size) if row["bbox"] is not None else None
            candidate = dict(source=source, rect=list(rect), label=row["label"],
                             bbox=box, score=row["score"], region_rank=row["rank"])
            log.append(candidate)
            duplicate = next((prev for prev in earlier if prev["label"] == row["label"]
                              and prev["bbox"] is not None and box is not None
                              and iou(prev["bbox"], box) >= 0.80), None)
            if duplicate is None:
                accepted.append(candidate)
            else:
                candidate.update(state="tile_duplicate", suppressed_by=duplicate["source"],
                                 overlap=iou(duplicate["bbox"], box))
    return {**_result(accepted, 12), "trace": log}


def sweeps(predictions):
    """D00 and D03-D06 from one 10-query pass. No new model calls."""
    predictions = list(predictions)
    result = {"D00": baseline(predictions)}
    variants = {
        "D03-020": {"box": .20}, "D03-040": {"box": .40}, "D03-050": {"box": .50},
        "D04-030": {"nms": .30}, "D04-070": {"nms": .70}, "D04-off": {"nms": None},
        "D05-suppress": {"cross": "suppress"}, "D05-flag": {"cross": "flag"},
        "D06-02": {"cap": 2}, "D06-04": {"cap": 4}, "D06-06": {"cap": 6},
        "D06-all": {"cap": None}, "D06-balanced": {"balanced": True},
    }
    for name, params in variants.items():
        result[name] = select(predictions, CLASSES, **params)
    return result


def text_variants(image_bytes, predictions, infer):
    """D01 and D02. infer(task_key, image_bytes, query) returns Detector.predict output."""
    predictions = list(predictions)
    for p, query in zip(predictions, QUERIES, strict=True):
        _checked_prediction(p, image_bytes, query)
    def request(name, query):
        return _checked_prediction(infer(name, image_bytes, query), image_bytes, query)
    regular = request("D01-forward", " ".join(QUERIES))
    reverse = request("D01-reverse", " ".join(reversed(QUERIES)))
    result = {
        "D01-forward": select([regular], [None]), "D01-reverse": select([reverse], [None]),
        "D02-text015": select([regular], [None], text=.15),
        "D02-text035": select([regular], [None], text=.35),
        "D02-no-article": select([request(f"D02-bare-{i}", f"{name}.")
                                  for i, name in enumerate(CLASSES)], CLASSES),
    }
    for name, other in (("bicycle", "bike"), ("cup", "mug")):
        rows = predictions.copy()
        rows[CLASSES.index(name)] = request(f"D02-{other}", f"a {other}.")
        result[f"D02-{other}"] = select(rows, CLASSES)
    return result


def tile_variants(image_bytes, predictions, infer):
    """D07. Save each source's pre-suppression evidence in addition to the merged lists."""
    predictions = list(predictions)
    for p, query in zip(predictions, QUERIES, strict=True):
        _checked_prediction(p, image_bytes, query)
    with Image.open(io.BytesIO(image_bytes)) as src:
        image = src.convert("RGB")
    sources, regions = [], []
    for i, rect in enumerate(tile_rectangles(image.size)):
        data = _region(image, rect)
        outputs = [_checked_prediction(infer(f"D07-{i}-{j}", data, query), data, query)
                   for j, query in enumerate(QUERIES)]
        selected = select(outputs, CLASSES, cap=None)
        regions.append((f"tile{i}", rect, selected))
        sources.append(dict(rect=list(rect), sha256=_hash(data), selection=selected))
    full = ("full", (0, 0, *image.size), select(predictions, CLASSES, cap=None))
    return {"D07-tiles": merge_tiles(regions, image.size),
            "D07-full-tiles": merge_tiles([full, *regions], image.size),
            "D07-sources": sources}


def recheck(image_bytes, predictions, infer):
    """D08. Diagnostic only. The original D00 boxes are never edited."""
    predictions = list(predictions)
    for p, query in zip(predictions, QUERIES, strict=True):
        _checked_prediction(p, image_bytes, query)
    base = baseline(predictions)
    if base["status"] != "ok":
        return {"status": "upstream_failed", "invalid": base["invalid"]}
    ranked = _ranked(base["trace"])
    leaders = {}
    for row in ranked:
        leaders.setdefault(row["label"], row)
    collisions = []
    for name, row in leaders.items():
        matches = [{"source": r["source"], "label": r["label"], "score": r["score"],
                    "iou": iou(row["xyxy"], r["xyxy"])}
                   for r in ranked if r["label"] != name
                   and iou(row["xyxy"], r["xyxy"]) >= .80]
        collisions.append(dict(label=name, leader=row["source"], conflicts=matches))
    with Image.open(io.BytesIO(image_bytes)) as src:
        image = src.convert("RGB")
    crops = []
    for j, node in enumerate(base["nodes"][:4]):
        rect = crop_rectangle(image.size, [node["bbox"]], .20)
        data = _region(image, rect)
        query = f"a {node['label']}."
        p = _checked_prediction(infer(f"D08-{j}", data, query), data, query)
        selected = select([p], [node["label"]], cap=None)
        comparisons = []
        for n in selected["nodes"]:
            mapped = _mapped(n["bbox"], rect, image.size)
            comparisons.append(dict(local_id=n["id"], mapped=mapped, score=n["score"],
                                    iou=iou(node["bbox"], mapped)))
        crops.append(dict(original=node, rect=list(rect), sha256=_hash(data), selection=selected,
                          comparisons=comparisons))
    return dict(status="ok" if all(r["selection"]["status"] == "ok" for r in crops)
                else "invalid", leaders=collisions, details=crops)

def _edge(a, pred, b):
    return dict(subject_id=a["id"], predicate=pred, object_id=b["id"])


def _center(box):
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def _predicate(subject, obj):
    portable = {"bottle", "cup", "wine glass"}
    if subject == "person":
        if obj in portable:
            return "holding"
        return {"hat": "wearing", "horse": "riding", "bicycle": "riding", "chair": "on"}.get(obj)
    if subject in portable and obj == "table":
        return "on"
    return None


def _position_test(a, pred, b):
    x, y = _center(b)
    if pred == "wearing":
        return a[0] <= x <= a[2] and a[1] <= y <= a[1] + (a[3] - a[1]) / 3
    if pred == "holding":
        return _intersection(a, b) > 0
    return (_center(a)[1] < y and min(a[2], b[2]) > max(a[0], b[0])
            and b[1] - a[3] <= .05)


def rules(nodes):
    """V00-V02 for any one normalized source pool, including OQ and OG."""
    if len({n["id"] for n in nodes}) != len(nodes):
        raise ValueError("Node IDs must be unique")
    if any(_area(n["bbox"]) <= 0 or not all(0 <= x <= 1 for x in n["bbox"]) for n in nodes):
        raise ValueError("Expected normalized xyxy")
    geometry, label_edges, filtered_edges = [], [], []
    for a, b in itertools.permutations(nodes, 2):
        x, y = a["bbox"], b["bbox"]
        cx, cy = _center(x)
        dx, dy = _center(y)
        overlap = _intersection(x, y)
        geometry.append({"subject_id": a["id"], "object_id": b["id"],
                         "horizontal": "left" if cx < dx else "right" if cx > dx else "aligned",
                         "vertical": "above" if cy < dy else "below" if cy > dy else "aligned",
                         "intersects": overlap > 0, "covered_fraction": overlap / _area(x),
                         "covered_90pct": overlap >= .90 * _area(x)})
        pred = _predicate(a["label"], b["label"])
        if pred:
            label_edges.append(_edge(a, pred, b))
            if _position_test(x, pred, y):
                filtered_edges.append(_edge(a, pred, b))
    return {"V00": {"geometry": geometry}, "V01": {"edges": label_edges},
            "V02": {"edges": filtered_edges}}


def _assignment(first, second):
    """Maximum bottleneck assignment to distinct DINO rows, including ties."""
    # A primary winner for one noun rules out at most one row for the other noun.
    left = sorted(first, key=lambda x: (-first[x], x))[:2]
    right = sorted(second, key=lambda x: (-second[x], x))[:2]
    possibilities = [(min(first[i], second[j]), i, j) for i in left for j in right if i != j]
    if not possibilities:
        return dict(status="no_match", score=0., best_count=0)
    score, i, j = max(possibilities)
    a = {k for k, v in first.items() if v >= score}
    b = {k for k, v in second.items() if v >= score}
    count = len(a) * len(b) - len(a & b)
    return dict(status="matched" if count == 1 else "ambiguous", score=score, best_count=count,
                example_rows=[i, j], noun_scores=[first[i], second[j]])


def _span_indices(offsets, start, stop):
    return [i for i, (left, right) in enumerate(offsets)
            if left < right and right > start and left < stop]


def phrase_score(path, prediction, subject, predicate, obj):
    """Score a V03 query against *crop-relative* nodes. No thresholded boxes used."""
    query = f"a {subject['label']} {predicate} a {obj['label']}."
    if _digest(Path(path)) != prediction["raw_sha256"]:
        raise ValueError("Raw data hash mismatch")
    with np.load(path, allow_pickle=False) as data:
        if (str(data["query"]) != query or prediction["query"] != query
                or str(data["image_sha256"]) != prediction["image_sha256"]):
            raise ValueError("Incorrect V03 raw query or image")
        offsets = data["offset_mapping"].tolist()
        logits = data["logits"].astype(np.float64)
        boxes = data["pred_boxes"].astype(np.float64)
    if len(boxes) != len(logits) or len(offsets) > logits.shape[1]:
        raise ValueError("Malformed V03 arrays")
    stop = 2 + len(subject["label"])
    spans = [_span_indices(offsets, 2, stop),
             _span_indices(offsets, len(query) - 1 - len(obj["label"]), len(query) - 1)]
    if not all(spans):
        return dict(status="unaligned", score=None, spans=spans)
    # Convert pre-threshold normalized center boxes without relying on decoded phrases.
    xyxy = np.column_stack((boxes[:, :2] - boxes[:, 2:] / 2,
                            boxes[:, :2] + boxes[:, 2:] / 2))
    matches, details = [], []
    for node, tokens in zip([subject, obj], spans, strict=True):
        scores = np.exp(-np.logaddexp(0., -np.max(logits[:, tokens], axis=1)))
        candidates, eligible = {}, []
        for i, box in enumerate(xyxy.tolist()):
            overlap = iou(box, node["bbox"])
            if overlap >= .50:
                candidates[i] = float(scores[i])
                eligible.append(dict(index=i, bbox=box, iou=overlap, score=float(scores[i])))
        matches.append(candidates)
        details.append(eligible)
    return {**_assignment(*matches), "spans": spans, "eligible": details}


PREDICATES = ("holding", "wearing", "riding", "on")


def _v03_decision(pair, scores):
    decisions, edges = [], []
    for d in (0, 1):
        for pred in PREDICATES:
            test, nouns, reverse = scores[d][pred], scores[d]["and"], scores[1 - d][pred]
            row = _edge(pair[d], pred, pair[1 - d])
            decision = dict(row)
            if pair[0]["label"] == pair[1]["label"]:
                reason = "same_class"
            elif any(s["status"] in ("unaligned", "ambiguous") for s in (test, nouns, reverse)):
                reason = "ambiguous_or_unaligned"
            elif test["status"] == "no_match":
                reason = "no_match"
            else:
                against_nouns = test["score"] - nouns["score"]
                against_reverse = test["score"] - reverse["score"]
                decision.update(against_nouns=against_nouns, against_reverse=against_reverse)
                if test["score"] <= .30:
                    reason = "weak"
                elif min(against_nouns, against_reverse) < .05:
                    reason = "margin"
                else:
                    reason = "accepted"
                    edges.append(row)
            decisions.append({**decision, "reason": reason})
    return decisions, edges


def fixed_pairs(image_id, nodes):
    """Deterministic diagnostic subset, independent of annotations and scores."""
    def rank(pair):
        records = sorted([[n["label"], n["bbox"]] for n in pair])
        return _hash(json.dumps([image_id, records], sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                                allow_nan=False).encode())
    return sorted(itertools.combinations(nodes, 2), key=rank)[:6]


def v03(image_id, image_bytes, nodes, infer_raw, pairs=None):
    """infer_raw(task_key, image_bytes, query) returns (prediction, npz_path)."""
    if pairs is None:
        pairs = fixed_pairs(image_id, nodes)
    with Image.open(io.BytesIO(image_bytes)) as src:
        image = src.convert("RGB")
    w, h = image.size
    items, edges = [], []
    for k, pair in enumerate(pairs):
        rect = crop_rectangle(image.size, [x["bbox"] for x in pair], .05)
        data = _region(image, rect)
        left, top, right, bottom = rect
        local = []
        for node in pair:
            x1, y1, x2, y2 = node["bbox"]
            box = [(x1*w-left)/(right-left), (y1*h-top)/(bottom-top),
                   (x2*w-left)/(right-left), (y2*h-top)/(bottom-top)]
            local.append(dict(id=node["id"], label=node["label"], bbox=box))
        scores = [{}, {}]
        for direction in (0, 1):
            subject, obj = local[direction], local[1 - direction]
            for pred in (*PREDICATES, "and"):
                query = f"a {subject['label']} {pred} a {obj['label']}."
                key = f"V03-{k}-{direction}-{pred}"
                output, path = infer_raw(key, data, query)
                _checked_prediction(output, data, query)
                result = phrase_score(path, output, subject, pred, obj)
                scores[direction][pred] = {**result, "key": key, "query": query,
                                           "raw_sha256": output["raw_sha256"]}
        decisions, accepted = _v03_decision(pair, scores)
        items.append(dict(rect=list(rect), sha256=_hash(data), local=local,
                          scores=scores, decisions=decisions))
        edges.extend(accepted)
    return dict(image_id=image_id, pairs=items, edges=edges)
