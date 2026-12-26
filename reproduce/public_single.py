"""CPU-only audit of 1,900 single-word detections on 38 public photos and their four reductions."""
import argparse
from collections import Counter
from pathlib import Path
import re
import sys

from PIL import Image
from restore import require, ROOT, sha
import valid_scoring

BASE = ROOT/"experiments/016"
RUN = BASE/"runs/public-single-v1"
sys.path.insert(0,str(BASE))
import extended as e
from extended import digest, read, stream_rows
import detector
sys.path.insert(0,str(BASE/"objects_replica/record"))
import reconstruct


def state():
    manifest = read(RUN/"manifest.json")
    cfg = manifest["config"]
    require(manifest["config_sha256"]==digest(cfg) and manifest["run_id"]==RUN.name and
            cfg["dataset"]=="public" and cfg["mode"]=="single" and cfg["selection"]=="all" and
            cfg["conditions"]==list(e.DSET) and cfg["vocabulary"]==list(e.VOCAB) and
            len(set(e.VOCAB))==50 and len(cfg["sources"])==len({s["id"] for s in cfg["sources"]})==38,
            "different public selection")
    scripts = [BASE/"extended.py",BASE/"recognition.py"]+[BASE.parent/"015"/f for f in
               ("sg_log.py","detector.py","detector_extras.py","run_detector.py","vision.py","run_core.py")]
    require(cfg["code"]=={p.name:sha(p) for p in scripts} and all(
            sha(RUN/"recipe"/p.name)==cfg["code"][p.name] for p in scripts),"different record or recipe")
    tasks = {t["task_id"]:t for t in stream_rows(RUN/"tasks.jsonl")}
    ends = {}
    for t in stream_rows(RUN/"attempts.jsonl"):
        if t["event"]=="end":
            require(t["run_id"]==RUN.name and t["outcome"]=="ok" and t["task_id"] not in ends,"extra attempt")
            ends[t["task_id"]]=t
    require(ends.keys()==tasks.keys() and len(ends)==2052,"incomplete run")
    artifacts = list(stream_rows(RUN/"artifacts.jsonl"))
    lookup = {a["artifact_id"]:a for a in artifacts}
    require(len(artifacts)==len(lookup)==6004,"incomplete responses")
    return cfg,tasks,ends,lookup


def verify(tid,req,parents,pin,tasks,ends,lookup):
    t,x = tasks[tid],ends[tid]
    aid = x["attempt_id"]
    require(re.fullmatch(r"[0-9a-f]{32}",aid) and t["state"]=="finished" and t["outcome"]=="ok"
            and t["config_sha256"]==pin and t["run_id"]==RUN.name and t["parent_task_ids"]==parents
            and x["parent_attempt_ids"]==[ends[k]["attempt_id"] for k in parents]
            and t["selected_attempt_id"]==aid and t["request_sha256"]==x["request_sha256"]==digest([pin,req])
            and x["output_artifact_ids"]==t["output_artifact_ids"] and
            x["response_artifact_id"]==t["response_artifact_id"],"attempt mismatch "+tid)
    folder = RUN/"raw"/aid[:2]/aid
    names = ["input.json"]+([] if parents else ["raw.npz"])+["output.json"]
    for name,key in zip(names,t["output_artifact_ids"],strict=True):
        a = lookup.pop(key)
        path = folder/name
        require(path.resolve()==path and a["run_id"]==RUN.name and a["task_id"]==tid and a["attempt_id"]==aid
                and path.relative_to(RUN).as_posix()==a["path"] and path.stat().st_size==a["size"]
                and sha(path)==a["sha256"], "changed record "+tid)
    reply = read(folder/"output.json")
    require(t["output_artifact_ids"][-1]==t["response_artifact_id"] and reply["outcome"]=="ok"
            and reply["request_sha256"]==x["request_sha256"] and read(folder/"input.json")==req,
            "response association "+tid)
    return reply["result"],folder


def replay(offline=False):
    import torch
    torch.set_num_threads(1)
    cfg,tasks,ends,lookup = state()
    pin = digest(cfg)
    valid_scoring.tokenizer_file(detector,cfg["weights"],offline)
    tok = reconstruct.native_tokenizer(detector)
    maximum = 0.
    totals,empty = Counter(),Counter()
    manifest = valid_scoring.detector_request_digest(detector.ASSETS)
    for src in cfg["sources"]:
        path = ROOT/src["path"]
        require(path.resolve()==path and path.is_relative_to(ROOT/".local/data/scene016")
                and sha(path)==src["sha256"],"changed public image")
        with Image.open(path) as im:
            wh = im.size
        preds,parents = [],[]
        for i,word in enumerate(e.VOCAB):
            tid = f'd/{src["id"]}/{i}'
            req = dict(model="Grounding DINO Tiny",query=word+".",image_sha256=src["sha256"],
                       weights_manifest_sha256=manifest,detector_format=1)
            out,folder = verify(tid,req,[],pin,tasks,ends,lookup)
            require((out["width"],out["height"])==wh,"wrong image dimensions")
            dec,stats = reconstruct.from_npz(folder/"raw.npz",out,req,tok,sha)
            maximum = max(maximum,stats["maximum_score_difference"])
            parents.append(tid)
            preds.append(dec)
        for condition in e.DSET:
            tid = condition+"/"+src["id"]
            req = dict(condition=condition,inputs=[tasks[k]["response_artifact_id"] for k in parents])
            stored,_ = verify(tid,req,parents,pin,tasks,ends,lookup)
            out = e.single_output(preds,.20 if condition.endswith("low") else .30,"fixed" in condition)
            require(out==stored,"different objects or merge "+tid)
            totals[condition]+=len(out["nodes"])
            empty[condition]+=int(not out["nodes"])
    require(not lookup,"unaccounted raw files")
    print("38 images, 1900 requests and 152 derived outputs matched. Max score difference",maximum)
    for k in e.DSET:
        print(k,totals[k],"candidates,",empty[k],"empty photos")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline",action="store_true")
    replay(p.parse_args().offline)
