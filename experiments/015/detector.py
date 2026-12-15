"""Experiment 015. Importing this module does not load a detector or read annotations."""
from __future__ import annotations

import hashlib
import io
import itertools
import json
import math
import os
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
WEIGHTS = ROOT / ".local/weights/grounding-dino-tiny"
ASSETS = ROOT / "experiments/001/results/dino-smoke/model.json"
CLASSES = ("person", "dog", "bicycle", "horse", "chair", "table", "bottle",
           "cup", "wine glass", "hat")
QUERIES = tuple(f"a {name}." for name in CLASSES)


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _save_arrays(path, arrays):
    """The caller owns retries. Never replace data from a previous attempt."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".",
                                     suffix=".tmp", delete=False) as stream:
        tmp = Path(stream.name)
        np.savez_compressed(stream, **arrays)
    with np.load(tmp, allow_pickle=False) as check:
        if set(check.files) != set(arrays) or any(
                not np.array_equal(check[key], arr) for key, arr in arrays.items()):
            raise IOError(f"NPZ validation failed: {tmp}")
    digest = _digest(tmp)
    os.link(tmp, path)
    tmp.unlink()
    return digest


class Detector:
    """CUDA inference only. Use one instance for the full series of queries."""
    def __init__(self):
        import torch
        import transformers
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

        if not torch.cuda.is_available():
            raise RuntimeError("Grounding DINO requires CUDA for this experiment")
        asset = json.loads(ASSETS.read_text(encoding="utf8"))
        for record in asset["files"]:
            path = WEIGHTS / record["name"]
            if _digest(path) != record["sha256"]:
                raise ValueError(f"Model hash mismatch: {path.name}")
        start = time.perf_counter()
        self.processor = AutoProcessor.from_pretrained(WEIGHTS, local_files_only=True)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(
            WEIGHTS, local_files_only=True).eval().to("cuda")
        torch.cuda.synchronize()
        self.load_seconds = time.perf_counter() - start
        self.environment = {"asset": asset, "load_seconds": self.load_seconds,
                            "torch": torch.__version__, "transformers": transformers.__version__,
                            "cuda": torch.version.cuda, "device": torch.cuda.get_device_name(0),
                            "processor": type(self.processor.image_processor).__name__,
                            "tokenizer": type(self.processor.tokenizer).__name__}

    def predict(self, image_bytes: bytes, query: str, raw_path: Path) -> dict:
        """One actual forward, retaining threshold-free outputs and all input offsets."""
        import torch

        if Path(raw_path).exists():
            raise FileExistsError(raw_path)
        start = time.perf_counter()
        with Image.open(io.BytesIO(image_bytes)) as source:
            image = source.convert("RGB")
        width, height = image.size
        inputs = self.processor(images=image, text=query, return_tensors="pt")
        tokenized = self.processor.tokenizer(query, return_offsets_mapping=True)
        ids = inputs.input_ids[0].tolist()
        if tokenized["input_ids"] != ids:
            raise ValueError("Token span alignment failed")
        offsets = tokenized["offset_mapping"]
        torch.cuda.reset_peak_memory_stats()
        inputs = inputs.to("cuda")
        torch.cuda.synchronize()
        ready = time.perf_counter()
        with torch.inference_mode():
            output = self.model(**inputs)
        torch.cuda.synchronize()
        done = time.perf_counter()
        probs = output.logits[0].sigmoid()
        scores = probs.amax(dim=-1)
        indices = (scores > 0.20).nonzero(as_tuple=True)[0].tolist()
        native = self.processor.post_process_grounded_object_detection(
            output, inputs.input_ids, threshold=0.20, text_threshold=0.25,
            target_sizes=[(height, width)])[0]
        boxes, score_list = native["boxes"].tolist(), native["scores"].tolist()
        decoded = {"0.25": native["text_labels"]}
        if query.count(".") > 1:
            for threshold in (0.15, 0.35):
                decoded[str(threshold)] = self.processor.post_process_grounded_object_detection(
                    output, inputs.input_ids, threshold=0.20, text_threshold=threshold,
                    target_sizes=[(height, width)])[0]["text_labels"]
        rows = [{"index": index, "score": score, "xyxy": box,
                 "decoded": {key: values[j] for key, values in decoded.items()}}
                for j, (index, score, box) in enumerate(
                    zip(indices, score_list, boxes, strict=True))]
        if not all(math.isfinite(x) for row in rows for x in row["xyxy"]):
            raise ValueError("Non-finite pixel coordinates in detector output")
        image_sha = hashlib.sha256(image_bytes).hexdigest()
        arrays = {"logits": output.logits[0].detach().cpu().numpy(),
                  "pred_boxes": output.pred_boxes[0].detach().cpu().numpy(),
                  "input_ids": np.asarray(ids), "offset_mapping": np.asarray(offsets),
                  "query": np.asarray(query), "image_sha256": np.asarray(image_sha),
                  "image_size_wh": np.array([width, height])}
        for name in ("attention_mask", "token_type_ids"):
            if name in inputs:
                arrays[name] = inputs[name][0].detach().cpu().numpy()
        if np.isnan(arrays["logits"]).any() or not np.isfinite(arrays["pred_boxes"]).all():
            raise ValueError("Invalid detector output")
        computed = time.perf_counter()
        digest = _save_arrays(raw_path, arrays)
        end = time.perf_counter()
        return {"query": query, "image_sha256": image_sha, "width": width, "height": height,
                "input_shapes": {k: list(v.shape) for k, v in inputs.items()},
                "input_ids": ids, "offset_mapping": [list(pair) for pair in offsets],
                "pred_boxes_format": "normalized cxcywh", "rows": rows,
                "rows_format": "pixel xyxy", "min_box_threshold": 0.20,
                "raw_sha256": digest, "raw_bytes": Path(raw_path).stat().st_size,
                "preprocess_s": ready - start, "forward_s": done - ready,
                "postprocess_s": computed - done, "save_s": end - computed,
                "elapsed_seconds": end - start,
                "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
                "peak_reserved_bytes": torch.cuda.max_memory_reserved()}


def _area(box):
    return max(0, box[2] - box[0]) * max(0, box[3] - box[1])


def _intersection(a, b):
    return _area([max(a[0], b[0]), max(a[1], b[1]),
                  min(a[2], b[2]), min(a[3], b[3])])


def iou(a, b):
    inter = _intersection(a, b)
    union = _area(a) + _area(b) - inter
    return inter / union if union > 0 else 0.0


def _normalized(box, width, height):
    norm = [x / scale for x, scale in zip(box, (width, height, width, height), strict=True)]
    if not all(-1e-4 <= x <= 1.0001 for x in norm):
        return None
    clipped = [min(1., max(0., x)) for x in norm]
    return clipped if _area(clipped) > 0 else None


def _order(row):
    return (-row["score"], row["label"], row["xyxy"], row["index"])


def _result(rows, cap):
    """Rows are in ranking order and retain the pixel boxes and raw query references."""
    nodes = []
    invalid = []
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank
        if cap is not None and rank > cap:
            row["state"] = "over_cap"
        elif row["bbox"] is None:
            row["state"] = "invalid_coordinate"
            invalid.append(row["source"])
        else:
            row["id"] = f"n{rank}"
            row["state"] = "accepted"
            nodes.append({k: row[k] for k in ("id", "label", "bbox", "score")})
    return {"status": "invalid" if invalid else "ok", "invalid": invalid,
            "nodes": [] if invalid else nodes, "before_cap": len(rows)}


def select(predictions, labels, *, box=0.30, text=0.25, nms=0.50, cap=12,
           cross=None, balanced=False):
    """Apply one postprocessing condition. Use None instead of a label for joint text."""
    from torchvision.ops import nms as suppress
    import torch

    predictions = list(predictions)
    if not predictions or len({(p["image_sha256"], p["width"], p["height"])
                               for p in predictions}) != 1:
        raise ValueError("Need nonempty predictions from one image")
    detail = []
    groups = {}
    for qid, (p, label) in enumerate(zip(predictions, labels, strict=True)):
        if box < p["min_box_threshold"]:
            raise ValueError("Re-export the required threshold from raw logits")
        for candidate in p["rows"]:
            xy = candidate["xyxy"]
            name = label
            decoded = candidate["decoded"][str(text)]
            if name is None:
                name = " ".join(decoded.lower().replace(".", " ").split()).removeprefix("a ")
            row = dict(candidate, source=[qid, candidate["index"]], label=name,
                       bbox=_normalized(xy, p["width"], p["height"]))
            detail.append(row)
            if candidate["score"] <= float(np.float32(box)):
                row["state"] = "below_threshold"
            elif name not in CLASSES:
                row["state"] = "ambiguous_or_unknown"
            elif _area(xy) == 0:
                row["state"] = "bad_area"
            else:
                groups.setdefault(name, []).append(row)
    survivors = []
    for group in groups.values():
        group.sort(key=_order)
        if nms is None:
            survivors.extend(group)
            continue
        boxes = torch.tensor([x["xyxy"] for x in group], dtype=torch.float32)
        scores = torch.tensor([x["score"] for x in group], dtype=torch.float32)
        indices = suppress(boxes, scores, nms).tolist()
        kept = [group[i] for i in indices]
        survivors.extend(kept)
        selected = set(indices)
        for j, row in enumerate(group):
            if j not in selected:
                winner = next((other for other in kept
                               if iou(row["xyxy"], other["xyxy"]) > nms), None)
                row.update(state="nms", suppressed_by=winner["source"] if winner else None,
                           overlap=iou(row["xyxy"], winner["xyxy"]) if winner else None)
    survivors.sort(key=_order)
    kept = []
    for row in survivors:
        if cross:
            matches = [{"source": x["source"], "iou": iou(x["xyxy"], row["xyxy"])}
                       for x in kept if x["label"] != row["label"]
                       and iou(x["xyxy"], row["xyxy"]) >= 0.80]
            if matches:
                row["conflicts"] = matches
                if cross == "suppress":
                    row["state"] = "cross_nms"
                    continue
        kept.append(row)
    if balanced:
        first = {}
        for x in kept:
            first.setdefault(x["label"], x)
        kept = list(first.values()) + [x for x in kept if x is not first[x["label"]]]
    return {**_result(kept, cap), "trace": detail,
            "settings": {"box": box, "text": text, "nms": nms, "cap": cap,
                         "cross": cross, "balanced": balanced}}


def baseline(predictions):
    predictions = list(predictions)
    if tuple(p["query"] for p in predictions) != QUERIES:
        raise ValueError(f"Expected exactly {QUERIES} in D00 order")
    return select(predictions, CLASSES)


def d00(predictions):
    result = baseline(predictions)
    if result["status"] != "ok":
        raise ValueError(f"D00 out-of-range boxes at {result['invalid']}")
    return result["nodes"]
