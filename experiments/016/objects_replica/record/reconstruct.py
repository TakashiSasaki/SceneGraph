"""Replay Grounding DINO Tiny arrays without loading model weights or evaluating labels."""
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def native_tokenizer(detector):
    return Tokenizer.from_file(str(Path(detector.WEIGHTS)/"tokenizer.json"))


def from_npz(path, saved, request, tokenizer, sha):
    """Regenerate native labels, row selection and pixel boxes, verifying CUDA score rounding."""
    import torch
    require(sha(path) == saved["raw_sha256"] and path.stat().st_size == saved["raw_bytes"],
            "NPZ hash or size changed")
    query = request["query"]
    encoded = tokenizer.encode(query)
    n = len(encoded.ids)
    width, height = saved["width"], saved["height"]
    require(2 < n < 256 and saved["query"] == query and saved["image_sha256"] == request["image_sha256"]
            and saved["input_ids"] == encoded.ids and saved["offset_mapping"] == [list(t) for t in encoded.offsets]
            and saved["min_box_threshold"] == .20 and saved["pred_boxes_format"] == "normalized cxcywh"
            and saved["rows_format"] == "pixel xyxy", "prompt, tokenizer or layout changed")
    with np.load(path,allow_pickle=False) as data:
        require(str(data["query"]) == query and str(data["image_sha256"]) == request["image_sha256"]
                and data["image_size_wh"].tolist() == [width,height]
                and data["input_ids"].tolist() == encoded.ids
                and data["offset_mapping"].tolist() == saved["offset_mapping"]
                and data["attention_mask"].tolist() == encoded.attention_mask
                and data["token_type_ids"].tolist() == encoded.type_ids, "token or image mismatch")
        logits, boxes = data["logits"],data["pred_boxes"]
    require(logits.shape == (900,256) and boxes.shape == (900,4)
            and logits.dtype == boxes.dtype == np.float32
            and np.isfinite(boxes).all() and np.isfinite(logits[:,:n]).all()
            and np.isneginf(logits[:,n:]).all(), "unexpected tensor shape, dtype or padding")
    probs = torch.from_numpy(logits[:,:n]).sigmoid().numpy()
    scores = probs.max(axis=1)
    indices = np.flatnonzero(scores>np.float32(.20)).tolist()
    require(indices == [x["index"] for x in saved["rows"]], "CPU row selection differs")
    centers, half = boxes[:,:2], boxes[:,2:]*np.float32(.5)
    xy = np.concatenate([centers-half,centers+half],axis=1)*np.array([width,height,width,height],np.float32)
    thresholds = [.25] if query.count(".")==1 else [.15,.25,.35]
    # HF GroundingDinoProcessor removes positions 0 and 255. Positions n..255 are -inf.
    words = np.asarray(encoded.ids)
    rows, deltas = [], []
    for i, native in zip(indices,saved["rows"],strict=True):
        prob = probs[i].copy()
        prob[0] = 0
        labels = {str(t):tokenizer.decode(words[prob>np.float32(t)].tolist(),skip_special_tokens=False)
                  for t in thresholds}
        score = float(scores[i])
        delta = abs(score-native["score"])
        require(delta <= 1e-6 and
                (score > float(np.float32(.30))) == (native["score"] > float(np.float32(.30))),
                "raw score or 0.30 decision differs")
        # Retain the original GPU fp32 score for tie order, after checking both strict cuts.
        row = dict(index=i,score=native["score"],xyxy=xy[i].tolist(),decoded=labels)
        require(row == native, f"decoded phrases or box disagree for row {i}: {row!r} != {native!r}")
        rows.append(row)
        deltas.append(delta)
    result = dict(width=width,height=height,query=query,image_sha256=request["image_sha256"],
                  min_box_threshold=.20,rows=rows)
    return result,dict(sha256=saved["raw_sha256"],rows=len(rows),score_differences=sum(v>0 for v in deltas),
                       maximum_score_difference=max(deltas,default=0.))
