"""Replay the 25-video validation scores using frozen detections. --arrays also checks raw DINO tensors."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
from contextlib import redirect_stdout
from unittest.mock import patch

from restore import ROOT, fetch, require, sha

BASE = ROOT/"experiments/016"
VALID = BASE/"perception_valid"
MEDIA = VALID/"media"
DATA = ROOT/"reproduce/valid-inputs.json.gz"


def read(path):
    return json.loads(path.read_bytes())


def files():
    meta = read(MEDIA/"sampling.json")
    clips = read(MEDIA/"reproduction.json")["clips"]
    ids = MEDIA/"selected_ids.txt"
    require(meta["split"]=="valid" and len(clips)==25 and sum(x["frames"] for x in clips.values())==18062
            and sorted(clips)==ids.read_text().splitlines() and sha(ids)==meta["video_ids"], "different valid split")
    for key,v in sorted(clips.items()):
        require(re.fullmatch("video_[0-9]+",key),"unrecognized recording")
        yield "pts/"+key+".jsonl",v["timeline"]
    yield "reference.jsonl",meta["reference"]
    yield "selection_audit.json",meta["selection_audit_sha256"]


def prepare(create=False):
    hashes = dict(files())
    dest = MEDIA/".local"
    if create:
        payload = {name:(dest/name).read_bytes().decode() for name in hashes}
        require(all(hashlib.sha256(payload[k].encode()).hexdigest()==h for k,h in hashes.items()),"wrong sources")
        buf = json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()
        if not DATA.exists():
            with DATA.open("xb") as f:
                f.write(gzip.compress(buf,mtime=0))
        require(gzip.decompress(DATA.read_bytes())==buf,"existing validation data differ")
    values = json.loads(gzip.decompress(DATA.read_bytes()))
    require(values.keys()==hashes.keys(),"wrong timeline files")
    todo = {}
    for key,h in hashes.items():
        p = dest/key
        data = values[key].encode()
        require(p.resolve()==p and not p.is_symlink() and hashlib.sha256(data).hexdigest()==h,"changed "+key)
        if p.exists():
            require(sha(p)==h,"existing file differs "+key)
        else:
            todo[p] = data
    for p,buf in todo.items():
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open("xb") as f:
            f.write(buf)
    print("Verified 25 validation timelines (18,062 frames), selection and reference hashes",flush=True)


def registration(det):
    """Rebuild requests from registered frame IDs. No claims on JPEG bytes or installed weights."""
    reg = det.HERE/"registration"
    cfg = read(reg/"config.json")
    jobs = list(det.stream_rows(reg/"tasks.jsonl"))
    units = list(det.stream_rows(reg/"predictions.jsonl"))
    refs = read(det.DEV/"registration/config.json")
    control = read(det.DEV/"five/registration/config.json")
    frames = MEDIA/"inputs.jsonl"
    src = [r for r in det.stream_rows(frames) if r["detection"]]
    require(cfg["queries"]==det.QUERIES and refs["queries"]==det.old.QUERIES and
            control["queries"]==det.five.QUERIES and cfg["cuts"]==refs["cuts"]==control["cuts"]==[30,20]
            and cfg["versions"]==refs["versions"]==control["versions"] and cfg["run"]==det.RUN.name,
            "detector settings")
    require(cfg["source"]==sha(frames) and cfg["sources"]==src and len(src)==len({r["id"] for r in src})==640
            and not {s["sha256"] for s in src}.intersection(s["sha256"] for s in refs["sources"]),
            "frame manifest")
    with det.environment():
        require(cfg["code"]=={p.relative_to(ROOT).as_posix():sha(p) for p in det.RECIPE}
                and jobs==list(det.old.schedule(src)) and det.digest(jobs)==cfg["requests"]
                and cfg["n"]==len(jobs)==len({j["task_id"] for j in jobs})==7040, "detector requests")
    require(units==[dict(id=s["id"],condition=k) for s in src for k in det.ARMS]
            and len(units)==cfg["outputs"]==3840 and det.digest(units)==cfg["units"], "detector conditions")
    return cfg,jobs


def detector_request_digest(path):
    """Match only the two known checkouts of the original DINO request manifest."""
    # Existing clones can retain a clean LF file when a new .gitattributes is pulled.
    crlf = "3fec8603d1027bd9a3e3b74746a6a56cac74999446ba1658b5c56e1736c377f7"
    lf = "ef307f990fe4d79db471f9faabbdf5d5a8305f74acb86fd4e0cbc246eb232415"
    content = path.read_bytes()
    found = hashlib.sha256(content).hexdigest()
    if found==lf:
        found = hashlib.sha256(content.replace(b"\n",b"\r\n")).hexdigest()
    require(found==crlf,"unregistered DINO model manifest")
    return found


def tokenizer_file(detector,versions,offline):
    meta = read(BASE.parent/"001/results/dino-smoke/model.json")
    spec, = [x for x in meta["files"] if x["name"]=="tokenizer.json"]
    require(meta["repo"]=="IDEA-Research/grounding-dino-tiny" and
            meta["revision"]=="a2bb814dd30d776dcf7e30523b00659f4f141c71" and
            versions["grounding-dino-tiny/tokenizer.json"]==spec["sha256"],"tokenizer registration")
    path = Path(detector.WEIGHTS)/"tokenizer.json"
    require(path.resolve()==path and path.is_relative_to(ROOT/".local/weights"),"tokenizer destination")
    url = "https://huggingface.co/"+meta["repo"]+"/resolve/"+meta["revision"]+"/tokenizer.json"
    fetch(url,path,spec["bytes"],spec["sha256"],offline=offline)


def run(arrays=False,offline=False):
    sys.path.insert(0,str(VALID/"search"))
    import score_valid as s
    det = s.v.det
    cfg,jobs = registration(det)
    if arrays:
        tokenizer_file(det.base.d,cfg["versions"],offline)
        # Only the archived fingerprint table is used. The original config() still checks every input JPEG.
        with patch.object(det.old.r,"check_model_files",return_value=cfg["versions"]):
            require((cfg,jobs)==det.config(False), "different on-disk registration")
        with det.environment():
            det.derive(cfg,jobs,False)
        print("7,040 arrays and 640 detector input JPEGs verified",flush=True)
    with patch.object(det,"config",return_value=(cfg,jobs)), redirect_stdout(io.StringIO()):
        s.score(False)
    print("Validated 3,840 outputs, 1,500 + 500 question rankings and all 23 scoring tables")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create",action="store_true",help="maintainer only, pack previously extracted official metadata")
    p.add_argument("--arrays",action="store_true",help="requires the validation detector and frame ZIPs")
    p.add_argument("--offline",action="store_true",help="never download the tokenizer")
    args = p.parse_args()
    prepare(args.create)
    run(args.arrays,args.offline)
