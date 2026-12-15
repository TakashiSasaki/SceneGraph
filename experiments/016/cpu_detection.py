"""CPU FP32 development pass. Separate cache, manifests and device marker for numerical comparison."""
import os
os.environ.update(CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", TOKENIZERS_PARALLELISM="false")
import argparse
import hashlib
import io
import json
import math
import sys
import time
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

import book_run
import rack_run
import recognition as r
from recognition import HERE,ROOT,Journal,lock,write,sha,read,digest,packed,utc
from detector import ASSETS,WEIGHTS,_digest,_save_arrays
from render_search import require


class CpuDetector:
    """CPU replay of the Tiny architecture using the same thresholds as 015. Use one instance for the full series of queries."""
    def __init__(self):
        import torch
        import transformers
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

        torch.set_num_threads(2)
        if torch.cuda.is_initialized():
            raise RuntimeError("CPU comparison cannot use CUDA")
        asset = json.loads(ASSETS.read_text(encoding="utf8"))
        for record in asset["files"]:
            path = WEIGHTS / record["name"]
            if _digest(path) != record["sha256"]:
                raise ValueError(f"Model hash mismatch: {path.name}")
        start = time.perf_counter()
        self.processor = AutoProcessor.from_pretrained(WEIGHTS, local_files_only=True)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(
            WEIGHTS, local_files_only=True).eval().to("cpu")
        self.load_seconds = time.perf_counter() - start
        self.environment = {"asset": asset, "load_seconds": self.load_seconds,
                            "torch": torch.__version__, "transformers": transformers.__version__,
                            "cuda": torch.version.cuda, "device": "cpu", "threads": torch.get_num_threads(),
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
        inputs = inputs.to("cpu")
        ready = time.perf_counter()
        with torch.inference_mode():
            output = self.model(**inputs)
        done = time.perf_counter()
        if output.logits.device.type != "cpu" or torch.cuda.is_initialized():
            raise RuntimeError("Unexpected accelerator")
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
                "peak_allocated_bytes": None,
                "peak_reserved_bytes": None}


def cpu_query(j, model, tid, raw, query):
    req=dict(model="Grounding DINO Tiny", query=query, image_sha256=digest(raw), device="cpu",
             weights_manifest_sha256=sha(ASSETS), detector_format=1)
    result=j.execute(tid,req,lambda folder:model().predict(raw,query,folder/"raw.npz"))
    require(j.tasks[tid].get("outcome")=="ok","failed request "+tid)
    return result


def run(name, package, group, prepare, model):
    plan=package.sampling(group)
    require(read(HERE/"measurements"/f"{name}-plan-{group}.json")==plan,"unscheduled group")
    run_id="cpu2-"+package.run_id(group)
    folder=HERE/"runs"/run_id
    code_files=[Path(__file__),Path(r.__file__),Path(package.__file__),
                HERE.parent/"015"/"sg_log.py",HERE.parent/"015"/"detector.py"]
    config=dict(dataset=name+"s",selection="fixed_"+digest(plan)[:20],sources=plan["photos"],
                conditions=package.D,queries=plan["queries"],assets=sha(ASSETS),device="cpu",threads=2,
                code={f.name:sha(f) for f in code_files})
    fp=digest(config)
    with lock(folder/"writer.lock"),patch.object(r,"VOCAB",config["queries"]),\
        patch.object(r,"CONDITIONS",config["conditions"]),patch.object(r,"Detector",model),\
        patch.object(r,"_query",cpu_query):
        manifest=folder/"manifest.json"
        if manifest.exists():
            old=read(manifest)
            require(old["config_sha256"]==fp==digest(old["config"]) and old["run_id"]==run_id,"configuration drift")
        else:
            require(prepare,"prepare all groups first")
            for tag,rows in (("sources",config["sources"]),("conditions",[dict(condition=c) for c in package.D])):
                write(folder/(tag+".jsonl"),b"".join(packed(dict(schema_version=1,run_id=run_id,**v))+b"\n" for v in rows))
            for p in code_files:
                write(folder/"recipe"/p.name,p.read_bytes())
            write(manifest,dict(run_id=run_id,experiment="016",schema_version=1,split="development",
                                config=config,config_sha256=fp,created=utc()))
        j=Journal(folder,fp)
        r.plan(j,config["sources"])
        if not prepare:
            j.append("checks",stage="D",event="start",pid=os.getpid(),argv=sys.argv)
            try:
                r.process(j,config["sources"],"D")
            except BaseException as exc:
                j.append("checks",stage="D",event="error",message=str(exc))
                raise
            else:
                j.append("checks",stage="D",event="end")
            finally:
                info=r.export(j,config["sources"])
        else:
            info=r.export(j,config["sources"])
        print(run_id,info["outcomes"],flush=True)
        if not prepare:
            require(info["outcomes"]=={"ok":info["logical_tasks"]},"unresolved D tasks")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("phase",choices=["plan","run"])
    args=parser.parse_args()
    models=[]
    def model():
        if not models:
            models.append(CpuDetector())
        return models[0]
    with lock(HERE/"runs"/"cpu-detection.lock"):
        for name,pkg in (("rack",rack_run),("book",book_run)):
            for group in pkg.GROUPS:
                run(name,pkg,group,args.phase=="plan",model)


if __name__=="__main__":
    main()
