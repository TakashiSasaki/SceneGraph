"""The ten single-label Grounding DINO queries used by the 015 core on a CPU."""
import io
import math
from pathlib import Path
import time

import numpy as np
from PIL import Image

from sg_log import digest, read
import detector as d


class CpuDetector:
    """Load once per stage. The caller checks the pinned weights before this step."""
    def __init__(self, threads):
        import torch
        import transformers
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
        torch.set_num_threads(threads)
        started = time.perf_counter()
        self.processor = AutoProcessor.from_pretrained(d.WEIGHTS, local_files_only=True)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(
            d.WEIGHTS, local_files_only=True).eval().cpu()
        self.environment = dict(asset=read(d.ASSETS), load_seconds=time.perf_counter()-started,
            torch=torch.__version__, transformers=transformers.__version__, device="cpu",
            threads=threads, processor=type(self.processor.image_processor).__name__,
            tokenizer=type(self.processor.tokenizer).__name__)

    def predict(self, image_bytes, query, raw_path):
        import torch
        if query not in d.QUERIES:
            raise ValueError("Only the ten single-label D00 queries are supported")
        if Path(raw_path).exists():
            raise FileExistsError(raw_path)
        started = time.perf_counter()
        with Image.open(io.BytesIO(image_bytes)) as source:
            image = source.convert("RGB")
        inputs = self.processor(images=image, text=query, return_tensors="pt")
        tokens = self.processor.tokenizer(query, return_offsets_mapping=True)
        ids = inputs.input_ids[0].tolist()
        if tokens["input_ids"] != ids:
            raise ValueError("different token spans")
        ready = time.perf_counter()
        with torch.inference_mode():
            out = self.model(**inputs)
        done = time.perf_counter()
        scores = out.logits[0].sigmoid().amax(dim=-1)
        indices = (scores > 0.20).nonzero(as_tuple=True)[0].tolist()
        native = self.processor.post_process_grounded_object_detection(
            out, inputs.input_ids, threshold=.20, text_threshold=.25,
            target_sizes=[(image.height,image.width)])[0]
        rows = [dict(index=i, score=score, xyxy=box, decoded={"0.25":label})
                for i,score,box,label in zip(indices, native["scores"].tolist(),
                    native["boxes"].tolist(), native["text_labels"], strict=True)]
        if not all(math.isfinite(x) for row in rows for x in row["xyxy"]):
            raise ValueError("non-finite pixel coordinates")
        key = digest(image_bytes)
        arrays = dict(logits=out.logits[0].detach().numpy(), pred_boxes=out.pred_boxes[0].detach().numpy(),
                      query=np.asarray(query), image_sha256=np.asarray(key), image_size_wh=np.asarray(image.size),
                      offset_mapping=np.asarray(tokens["offset_mapping"]))
        for name in ("input_ids","attention_mask","token_type_ids"):
            if name in inputs:
                arrays[name] = inputs[name][0].numpy()
        if np.isnan(arrays["logits"]).any() or not np.isfinite(arrays["pred_boxes"]).all():
            raise ValueError("invalid detector output")
        computed = time.perf_counter()
        checksum = d._save_arrays(raw_path,arrays)
        end = time.perf_counter()
        return dict(query=query, rows=rows, min_box_threshold=.20, width=image.width, height=image.height,
                    image_sha256=key, raw_sha256=checksum, raw_bytes=Path(raw_path).stat().st_size,
                    input_shapes={k:list(v.shape) for k,v in inputs.items()}, input_ids=ids,
                    offset_mapping=[list(x) for x in tokens["offset_mapping"]],
                    pred_boxes_format="normalized cxcywh", rows_format="pixel xyxy",
                    preprocess_s=ready-started, forward_s=done-ready, postprocess_s=computed-done,
                    save_s=end-computed, seconds=end-started)
