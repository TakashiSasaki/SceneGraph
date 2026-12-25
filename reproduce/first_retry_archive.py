"""Publish the six frozen baseline calls without restoring the unfinished 120-graph run."""
import hashlib
import json
from pathlib import Path
import re

from build_evidence import ROOT, EXP, journals, artifacts, server_logs, sha, require

STAGE = EXP / "016/frame_stage"
HERE = STAGE / "first_retry"
ORIGINAL = STAGE / "runs/fs-v1-ego-ego_7115c084e3af-k2-G"
RUN = HERE / ".local/repetition-g-v1"
COPY = ROOT / ".local/replay-frames/runs"
PREFIX_SHA = "c2cc7ed2937fd0de6258b746c0207d375e1b8c6ef176c0f039f63a1226e4f5c6"


def read(path):
    return json.loads(path.read_bytes())


def seal(path, data, expected=None):
    require(path.is_relative_to(COPY) and path.resolve() == path and not path.is_symlink(), "snapshot path")
    digest = hashlib.sha256(data).hexdigest()
    require(expected is None or digest == expected, "input hash " + path.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
    require(sha(path) == digest, "changed snapshot " + path.name)
    return path, digest, len(data)


def prefix(path, image):
    lines = []
    with path.open("rb") as f:
        for raw in f:
            require(raw.endswith(b"\n"), "unfinished source record")
            item = json.loads(raw)
            lines.append(raw)
            if item["task_id"] == "R1-G-staged-local/" + image and item["state"] == "finished":
                return b"".join(lines)
    raise ValueError("first image not complete")


def baseline():
    cfg = read(HERE / "registration/config.json")
    frame = cfg["frame"]
    image = ROOT / ".local/data/ego016/K2/ego_7115c084e3af_00000000.png"
    require(image == ROOT / frame["path"] and sha(image) == frame["sha256"], "wrong first frame")
    yield image, frame["sha256"], image.stat().st_size
    dest = COPY / ORIGINAL.name
    yield seal(dest / "manifest.json", (ORIGINAL / "manifest.json").read_bytes(), cfg["source"])
    yield seal(dest / "tasks.jsonl", prefix(ORIGINAL / "tasks.jsonl", frame["id"]), PREFIX_SHA)
    require(len(cfg["baseline"]) == len({v["attempt"] for v in cfg["baseline"]}) == 6, "six controls")
    for original in cfg["baseline"]:
        key = original["attempt"]
        require(re.fullmatch(r"[0-9a-f]{32}", key), "bad attempt")
        raw = Path("raw") / key[:2] / key
        folder = ORIGINAL / raw
        require(read(folder / "input.json") == original["spec"], "different source request")
        yield seal(dest / raw / "input.json", (folder / "input.json").read_bytes())
        yield seal(dest / raw / "output.json", (folder / "output.json").read_bytes(), original["output"])
        response = read(folder / "output.json")["result"]["response_sha256"]
        yield seal(dest / raw / "response.bin", (folder / "response.bin").read_bytes(), response)


def completed(logs=False):
    report = HERE / "reports"
    receipt = read(report / "receipt.json")
    require(receipt["attempts"] >= 18 and receipt["code"] == sha(HERE / "replay.py")
            and all(receipt[k] == sha(report / (k + ".tsv")) for k in ("summary", "rows"))
            and receipt["source"] == read(RUN / "manifest.json")["config_sha256"]
            and set(receipt["journal"]) == {"tasks", "attempts", "artifacts"}
            and all(sha(RUN / (k + ".jsonl")) == v for k, v in receipt["journal"].items()),
            "first retry is incomplete or changed")
    servers = list((RUN / "servers").glob("*/start.json"))
    require(servers and all((p.parent / "stop.json").is_file() and (p.parent / "server.log").is_file()
                            for p in servers), "missing server shutdown")
    files = server_logs([RUN]) if logs else (*journals(RUN), *artifacts(RUN))
    for p, expected, size in files:
        require(p.resolve() == p and p.is_relative_to(RUN), "redirected evidence")
        payload = p.read_bytes()
        require(size is None or size == len(payload), "wrong file length")
        yield seal(COPY / RUN.name / p.relative_to(RUN), payload, expected)
