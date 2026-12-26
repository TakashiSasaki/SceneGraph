"""Freeze completed stages 371–398 only. Build the separate action and validation archives."""
from collections import Counter
import json
from pathlib import Path
import re

from build_evidence import EXP, ROOT, digest, journals, require, rows, sha

DEV = EXP/"016/perception_eval"
VALID = EXP/"016/perception_valid"
ACT = {"solo":DEV,"augmented":DEV,"individual":DEV/"individual"}


def read(path):
    return json.loads(path.read_bytes())


def pin(value):
    return digest(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode())


def verified(run,total,config=None):
    manifest = read(run/"manifest.json")
    cfg = manifest["config"]
    info = read(run/"summary.json")
    require(manifest["run_id"]==info["run_id"]==run.name and manifest["config_sha256"]==pin(cfg)
            and (config is None or cfg==config) and info["logical_tasks"]==total and
            info["states"]=={"finished":total} and info["outcomes"]=={"ok":total} and
            info["attempts"]==info["attempt_ends"]==total and info["first_open"] is None, "unfinished "+run.name)
    require(all(sha(run/"recipe"/Path(k).name)==v for k,v in cfg["code"].items()),"recipe drift")
    finished = {r["attempt_id"]:r["task_id"] for r in rows(run/"attempts.jsonl")
                if r["event"]=="end" and r["outcome"]=="ok" and r["run_id"]==run.name}
    require(len(finished)==len(set(finished.values()))==total, "inconsistent attempts")
    yield from journals(run)
    counts = Counter()
    seen = set()
    for rec in rows(run/"artifacts.jsonl"):
        aid = rec["attempt_id"]
        name = Path(rec["path"]).name
        require(re.fullmatch("[0-9a-f]{32}",aid) and rec["path"]==f"raw/{aid[:2]}/{aid}/{name}"
                and name in ("input.json","output.json","response.bin","raw.npz")
                and (aid,name) not in seen and rec["run_id"]==run.name and finished.get(aid)==rec["task_id"],
                "invalid attempt attachment")
        counts[name] += 1
        seen.add((aid,name))
        path = run/rec["path"]
        require(path.resolve()==path and path.stat().st_size==rec["size"],"redirected or incomplete")
        yield path,rec["sha256"],rec["size"]
    require(counts["input.json"]==counts["output.json"]==total, "partial inputs or outputs")
    if run.name=="public-single-v1":
        require(counts["raw.npz"]==1900 and not counts["response.bin"],"public image array count")
    elif run.name=="detector-valid-v1":
        require(counts["raw.npz"]==7040 and not counts["response.bin"],"validation array count")
    else:
        require(counts["response.bin"]==408 and not counts["raw.npz"],"interaction response count")


def videos():
    p = VALID/"media"
    ids = (p/"selected_ids.txt").read_text().splitlines()
    catalog = read(p/"fetch_receipt.json")["videos"]
    require(len(ids)==len(set(ids))==len(catalog)==25 and sorted(v["id"] for v in catalog)==ids,"valid IDs")
    for v in catalog:
        require(re.fullmatch("video_[0-9]+",v["id"]) and
                v["path"]==".local/data/perception_valid016/videos/"+v["id"]+".mp4","source path")
        yield ROOT/v["path"],v["sha256"],v["uncompressed_size"]


def frames():
    p = VALID/"media"
    reg = read(p/"reproduction.json")
    data = list(rows(p/"inputs.jsonl"))
    require(sha(p/"inputs.jsonl")==reg["inputs"] and len(data)==reg["count"]==1237 and
            sum(r["detection"] for r in data)==640 and {r["clip"] for r in data}==set(reg["clips"]),"frame scope")
    for rec in data:
        require(re.fullmatch(r"\.local/frames/video_[0-9]+_[0-9]{6}\.jpg",rec["path"]) and
                rec["path"]==".local/frames/"+rec["id"]+".jpg","frame name")
        path = p/rec["path"]
        yield path,rec["sha256"],path.stat().st_size


def actions(logs=False):
    from extend_evidence import closed_logs
    score = read(DEV/"individual/assessment/all/summary.json")
    for k,parent in ACT.items():
        cfg = read(parent/"registration"/k/"config.json")
        d = parent/".local/runs"/("interactions-"+k+"-v1")
        receipt = parent/"predictions"/k/"receipt.json"
        require(cfg["scope"]==k and cfg["run"]==d.name and len(cfg["sources"])==204 and
                pin(cfg)==read(receipt)["job"] and sha(receipt)==score["sources"][k] and
                len(list((d/"servers").glob("*/stop.json")))==2, "different action journal")
        yield from (closed_logs(d) if logs else verified(d,408,cfg))


def detector():
    p = VALID/"detector"
    cfg = read(p/"registration/config.json")
    require(pin(cfg)==read(p/"predictions/receipt.json")["job"] and len(cfg["sources"])==640
            and cfg["run"]=="detector-valid-v1","wrong detector scope")
    yield from verified(p/".local/runs/detector-valid-v1",7040,cfg)


def public():
    p = EXP/"016/runs/public-single-v1"
    cfg = read(p/"manifest.json")["config"]
    require(cfg["mode"]=="single" and cfg["dataset"]=="public" and len(cfg["vocabulary"])==50
            and len(cfg["conditions"])==4 and len(cfg["sources"])==38 and
            all(sha(ROOT/v["path"])==v["sha256"] for v in cfg["sources"]),"public input drift")
    yield from verified(p,2052)


def packages(prior):
    from extend_evidence import dispatch_slice
    require("dispatch-367-370" in prior["files"], "publish first retry before public videos")
    yield "perception-actions-v1",actions(),["perception-actions"]
    yield "perception-actions-v1-logs",actions(True),["logs"]
    yield "perception-valid-video",videos(),["perception-valid-media"]
    yield "perception-valid-frames",frames(),["perception-valid-media"]
    yield "perception-valid-dino",detector(),["perception-valid-raw"]
    yield "dispatch-371-397",dispatch_slice(371,397,["016/perception_valid/search/score_valid.py"]),["logs"]
    yield "public-single-v1",public(),["public-single"]
    yield "dispatch-398-398",dispatch_slice(398,398,["extended","public-single-v1","public","all","single"]),["logs"]
