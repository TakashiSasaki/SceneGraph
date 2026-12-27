"""Rebuild candidates, requests and exported predictions from raw files on CPU."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

from PIL import Image
import diagnose_recognition as audit
from restore import ROOT, sha, require
from replay_recognition import r, message
from build_evidence import rows
from sg_log import read, digest
import detector
import valid_scoring

sys.path.insert(0,str(audit.BASE/"objects_replica/record"))
import reconstruct

SNAPSHOTS = ROOT/".local/recognition-016/runs"
RUNS = {"scene-v1":("independent",36), "storage-v1":("storage",54),
        "household-common-v1":("ycb-video",24), "render-pilot-v1":("render3d",6)}
EARLIER = {"tum-pilot-v1":("tum",6), "book-common-v1":("books",8), "rack-common-v1":("racks",6),
           "nested-v1":("nested",30)}
BASE_RUNS = {"render-v1":("render3d",138), "extra-views-v1":("render3d-extra",54)}
PILOTS = {"synthetic-pilot-v1":("synthetic",8), "ego-pilot-v1":("ego",8), "box-anchor-v1":("ego",8)}
KNOWN = {**EARLIER,**RUNS,**BASE_RUNS,**PILOTS,"public-v1":("public",38),"box-k2-v1":("ego",60)}
DINO = [c for c in r.BASE if c.startswith("R2")]
K2 = {"tum-k2-v1":("tum",1185), "ego-k2-v1":("ego",915),
      "deadline-gap-ego-v1":("ego",114), "deadline-gap-tum-v1":("tum",63)}
GAPS = {k for k in K2 if k.startswith("deadline-gap-")}
EXPORTED = ("id","clip_id","frame_id","time_s","t_ms","sha256")


def input_for(condition,source,parents):
    """Use only successful parents. Rebuild the full trace, including suppressed candidates."""
    if any(p is None for name,p in parents):
        return None
    if condition in DINO:
        return dict(condition=condition,threshold=.20 if condition=="R2-low" else .30,
                    cap=12 if condition=="R2-cap12" else None)
    pool = None
    if parents:
        pool,trace = r.merge([(name.split("/")[0],p["nodes"]) for name,p in parents])
        if not pool:
            return dict(no_candidates=True,parents=[name for name,p in parents])
    model = condition[-1]
    spec = (r.v.request(model,r.DESCRIBE) if condition.startswith("R0") else
            r.graph_request(model,None,pool))
    if parents:
        spec.update(source_scope=r.upstream(condition),trace=trace)
    return dict(spec,image_sha256=source["sha256"])


def journal(folder,base,checkpoint=None):
    name = folder.name
    meta = read(folder/"manifest.json")
    cfg = meta["config"]
    images = cfg["sources"]
    count = len(images)
    expected_settings = KNOWN.get(name) if checkpoint is None else checkpoint
    conditions = ["R2-D","R2-geo"] if name in GAPS else r.CONDITIONS
    require(meta["run_id"]==name and (cfg["dataset"],count)==expected_settings
            and len({x["id"] for x in images})==count and digest(cfg)==meta["config_sha256"]
            and cfg["conditions"]==conditions and cfg["queries"]==r.VOCAB,"wrong selection or settings")
    common = dict(run_id=name,schema_version=meta["schema_version"])
    require([dict(i,**common) for i in images]==list(rows(folder/"sources.jsonl")),"different sources")
    if name=="scene-v1":
        import scene_search as scene
        require(cfg["plan_sha256"]==sha(scene.plan.PLAN) and images==scene.metadata()[0],
                "changed scene manifest")
        if not base:
            scene.plan.verify_frozen(folder)
    else:
        require(cfg["code"]["recognition.py"]==sha(audit.BASE/"recognition.py")==
                sha(folder/"recipe/recognition.py"),"changed recognition code")
    history = list(rows(folder/"tasks.jsonl"))
    tasks = {t["task_id"]:t for t in history}
    require([x["event_seq"] for x in history]==list(range(1,len(history)+1)) and
            all(x["run_id"]==name and x["config_sha256"]==meta["config_sha256"] for x in history),"task history")
    expected = {c+"/"+x["id"] for c in conditions for x in images}
    expected.update(f"D/{x['id']}/{k}" for k in range(len(r.VOCAB)) for x in images)
    require(expected==tasks.keys() and len(tasks)==(len(conditions)+len(r.VOCAB))*count,"task coverage")
    ends,files = closed_attempts(folder,tasks,history)
    if not base:
        require(read(folder/"summary.json")["first_open"] is None,"unfinished recognition")
    return common,cfg,tasks,ends,files


def closed_attempts(folder,tasks,history):
    """Check complete request attempts and attachments at any sealed stage boundary."""
    name = folder.name
    starts,ends,files = {},{},defaultdict(dict)
    for row in rows(folder/"attempts.jsonl"):
        k = row["attempt_id"]
        require(re.fullmatch("[0-9a-f]{32}",k) and row["run_id"]==name and row["task_id"] in tasks,
                "bad attempt key")
        if row["event"]=="start":
            require(k not in starts,"duplicate start")
            starts[k] = row
        else:
            require(row["event"]=="end" and k not in ends and k in starts and
                    all(row[f]==v for f,v in starts[k].items() if f not in ("event","utc")),"attempt mismatch")
            ends[k] = row
    for row in rows(folder/"artifacts.jsonl"):
        k = row["attempt_id"]
        f = Path(row["path"]).name
        require(k in ends and row["run_id"]==name and row["task_id"]==ends[k]["task_id"]
                and f in ("input.json","output.json","response.bin","raw.npz")
                and row["path"]==f"raw/{k[:2]}/{k}/{f}" and f not in files[k],"unexpected attachment")
        files[k][f]=row
    summary = read(folder/"summary.json")
    require(starts.keys()==ends.keys()==files.keys() and summary["attempts"]==summary["attempt_ends"]==
            len(ends) and summary["events"]==len(history) and summary["logical_tasks"]==len(tasks) and
            summary["states"]==dict(Counter(t["state"] for t in tasks.values())) and
            summary["outcomes"]==dict(Counter(t.get("outcome","pending") for t in tasks.values())),
            "open or inconsistent journal")
    return ends,files


def attempt(folder,task,req,ends,files,tasks):
    k = task["selected_attempt_id"]
    end = ends[k]
    key = digest([task["config_sha256"],req])
    source = task.get("reused_from",task["task_id"])
    require(task["state"] in ("finished","reused") and end["task_id"]==source
            and key==task["request_sha256"]==end["request_sha256"] and
            task["response_artifact_id"]==end["response_artifact_id"]==files[k]["output.json"]["artifact_id"]
            and end["outcome"]==task["outcome"] and
            set(task["output_artifact_ids"])=={x["artifact_id"] for x in files[k].values()}
            and task["output_artifact_ids"]==end["output_artifact_ids"]
            and end["parent_attempt_ids"]==[tasks[p]["selected_attempt_id"] for p in tasks[source]["parent_task_ids"]],
            "inconsistent attempt "+task["task_id"])
    for a in files[k].values():
        path = folder/a["path"]
        require(path.resolve()==path and path.stat().st_size==a["size"] and sha(path)==a["sha256"],
                "attachment hash "+a["path"])
    base = folder/"raw"/k[:2]/k
    out = read(base/"output.json")
    require(req==read(base/"input.json") and out["request_sha256"]==key and
            out["outcome"]==end["outcome"] and out["duration_s"]==end["duration_s"],"request mismatch")
    return out["result"],base


def visual(path,req,stored,outcome):
    if req.get("no_candidates"):
        require(outcome=="ok" and stored==dict(nodes=[],edges=[],trace=[]) and
                not (path/"response.bin").exists(),"wrong empty result")
        return stored
    body = read(path/"response.bin")
    metrics = message(req,body)
    require(metrics["outcome"]==outcome and stored["response_sha256"]==sha(path/"response.bin") and
            stored["text"]==body["choices"][0]["message"]["content"],"wrong VLM response")
    if outcome!="ok":
        return None
    if req["schema"] is None:
        return dict(text=stored["text"])
    pool = None
    if "source_scope" in req:
        pool = json.loads(req["prompt"].split("Input boxes use xyxy at 0..1. ",1)[1])
    decoded = r.decode(req["model"],json.loads(stored["text"]),pool)
    require(all(stored[k]==v for k,v in decoded.items()),"different graph decoding")
    return decoded

def replay(folder,base=False,pixels=False,offline=False,*,checkpoint=None,only_detector=False):
    require(folder.resolve()==folder and folder.is_relative_to(ROOT),"untrusted path")
    if folder.name in K2:
        require(only_detector and base and checkpoint==K2[folder.name],"wrong K2 checkpoint")
    else:
        require(not only_detector or (checkpoint==("synthetic",288) and base), "invalid detector-only selection")
    common,cfg,tasks,ends,files = journal(folder,base,checkpoint)
    import torch
    torch.set_num_threads(1)
    valid_scoring.tokenizer_file(detector,cfg["assets"],offline)
    tok = reconstruct.native_tokenizer(detector)
    if pixels and folder.name=="scene-v1":
        import scene_search
        require(scene_search.plan.verified(copy=True)==cfg["sources"],"wrong scene images")
    selected = DINO if only_detector else r.BASE if base else r.CONDITIONS
    if folder.name in GAPS:
        selected = cfg["conditions"]
    actual = list(rows(folder/"predictions.jsonl"))
    require(len(actual)==len({x["task_id"] for x in actual}),"duplicate export")
    predictions = {x["task_id"]:x for x in actual if x["condition"] in selected}
    audit_rows = [] if only_detector else list(audit.inspect(folder,"base" if base else "all",strict=True,pixels=pixels))
    counts = Counter(x["kind"] for x in audit_rows)
    seen = set()
    maximum = 0.
    weights = valid_scoring.detector_request_digest(detector.ASSETS)
    for src in cfg["sources"]:
        if pixels:
            im = ROOT/src["path"]
            require(im.resolve()==im and im.is_relative_to(ROOT) and sha(im)==src["sha256"],"wrong input")
            with Image.open(im) as image:
                size = image.size
        uid = src["id"]
        results,det = {},[]
        for k,query in enumerate(r.VOCAB):
            tid = f"D/{uid}/{k}"
            task = tasks[tid]
            req = dict(model="Grounding DINO Tiny",query=query,image_sha256=src["sha256"],
                       weights_manifest_sha256=weights,detector_format=1)
            require(task["stage"]=="detection" and task["condition_id"]=="R2-D" and
                    task["unit_id"]==uid and task["meta"]==dict(query=query) and
                    task["input_artifact_ids"]==[src["sha256"]] and not task["parent_task_ids"],"detection scope")
            stored,path = attempt(folder,task,req,ends,files,tasks)
            require(task["outcome"]=="ok" and (not pixels or (stored["width"],stored["height"])==size),
                    "bad detector outcome or dimensions")
            results[tid],stats = reconstruct.from_npz(path/"raw.npz",stored,req,tok,sha)
            maximum = max(maximum,stats["maximum_score_difference"])
            det.append(tid)
            seen.add(task["selected_attempt_id"])
        for c in selected:
            tid = c+"/"+uid
            t = tasks[tid]
            keys = det if c in DINO else [p+"/"+uid for p in r.upstream(c)] if c in r.REFINE else []
            require(t["stage"]=="record" and t["condition_id"]==c and t["unit_id"]==uid
                    and t["input_artifact_ids"]==[src["sha256"]] and t["parent_task_ids"]==keys,
                    "wrong upstream tasks "+tid)
            parents = [(k,results[k]) for k in keys]
            req = input_for(c,src,parents)
            if req is None:
                require(t["state"]=="upstream_failed" and "selected_attempt_id" not in t and
                        "response_artifact_id" not in t and "outcome" not in t,"unavailable parent "+tid)
                result,ref = None,None
            else:
                if c in DINO:
                    req["inputs"] = [tasks[k]["response_artifact_id"] for k in det]
                stored,path = attempt(folder,t,req,ends,files,tasks)
                seen.add(t["selected_attempt_id"])
                ref = files[t["selected_attempt_id"]]["output.json"]["path"]
                if c in DINO:
                    nodes,trace = r.detector_nodes([v for key,v in parents],req["threshold"],req["cap"])
                    result = dict(nodes=nodes,trace=trace,edges=r.geometry(nodes) if c=="R2-geo" else [])
                    require(stored==result and t["outcome"]=="ok","different DINO reduction")
                else:
                    result = visual(path,req,stored,t["outcome"])
            results[tid] = result
            data = result or {}
            expected = dict(common,**{k:src[k] for k in EXPORTED},condition=c,task_id=tid,source_ref=ref,
                            outcome=t.get("outcome",t["state"]),nodes=data.get("nodes",[]),
                            edges=data.get("edges",[]),text=data.get("text","") if c.startswith("R0") else "")
            require(predictions.pop(tid)==expected,"prediction drift "+tid)
    require(not predictions and (base or (len(actual)==16*len(cfg["sources"]) and seen==ends.keys())),
            "unaccounted prediction or attempt")
    if checkpoint is not None:
        require(len(actual)==len(selected)*len(cfg["sources"]) and seen==ends.keys(),
                "checkpoint includes unexamined attempts or exports")
    print(folder.name,len(cfg["sources"]),"images",len(cfg["sources"])*5,"arrays",
          len(cfg["sources"])*len(selected),"records",dict(counts),"max difference",maximum)
    return audit_rows


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("runs",nargs="+",choices=tuple(KNOWN))
    cli.add_argument("--offline",action="store_true",help="require cached detector tokenizer")
    cli.add_argument("--pixels",action="store_true",help="also reconstruct serialized image requests")
    cli.add_argument("--original",action="store_true",help="use the original local journals")
    cli.add_argument("--base-only",action="store_true",help="only DINO and individual model stages")
    opts = cli.parse_args()
    for name in opts.runs:
        replay(audit.run_path(name) if opts.original or name in EARLIER else SNAPSHOTS/name,
               opts.base_only,opts.pixels,opts.offline)
