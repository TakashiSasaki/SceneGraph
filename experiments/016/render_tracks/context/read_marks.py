"""Prepare and execute CPU OCR over fixed, prediction-only crops. Never load inventory here."""
import os
os.environ["OMP_THREAD_LIMIT"] = "1"
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import itertools
from contextlib import nullcontext
import json
from pathlib import Path
import sys
import time

from PIL import Image, __version__ as PIL_VERSION

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import predict as pd
from predict import EXP, ROOT, digest, packed, read, require, sha, tracking
import ocr

PIN = {"all-d-v1": "17ab94bda9120baa18da30dbdf6614ca556b5863d771d237c219ac7784c4a5d0",
       "all-low-v1": "b8d5ab85723876663ea83a7f5de52439085f747f0e8c535c6cc02f708fe60368"}
MODES = ("off", "scene", "crop", "both")
FEATURES = ("text", "appearance", "parent", "combined")
FULL = ((0, 1), (0, 3), (90, 3), (270, 3))
OUT = HERE / "raw"
LOG = OUT / "attempts.jsonl"


def stable(path, blob, save):
    if save and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(blob)
    require(path.read_bytes() == blob, "changed " + str(path))


def rect(box):
    l, y, r, b = [round(v*m) for v, m in zip(box, (960, 640, 960, 640), strict=True)]
    l, y = max(0, min(959, l)), max(0, min(639, y))
    return (l, y, min(960, max(l+1, r)), min(640, max(y+1, b)))


def image_file(frame):
    return EXP / ".local/render3d-v2" / (frame + ".png")


def register(save=False):
    sources, photos, tasks, ids = {}, {}, [], {}
    for name, fp in PIN.items():
        db = read(pd.folder(name)/"blind.json")
        require(db["scope"] == "all" and len(db["clips"]) == 24 and digest(db) == fp, "input drift")
        sources[name] = db
        for cid, crew in db["clips"].items():
            require(len(crew["frames"]) == 6, "six frames")
            for f in crew["frames"]:
                key = f["id"]
                require(f["clip_id"] == cid and f["sha256"] == photos.setdefault(key, f["sha256"]),
                        "different frames")
                require(all(not x["text"] and not x["parent"] for x in f["nodes"]), "unexpected hints")
    require(len(photos) == 144, "frame count")
    for key, h in sorted(photos.items()):
        require(sha(image_file(key)) == h, key)
        with Image.open(image_file(key)) as im:
            require(im.size == (960, 640), "unexpected frame size")
        def add(kind, angle=0, scale=3, region=None):
            job = dict(frame=key, sha256=h, kind=kind, angle=angle, scale=scale, rect=region)
            tasks.append(dict(id=f"ocr-{len(tasks):05d}", **job))
            return tasks[-1]["id"]
        for angle, scale in FULL:
            add("scene", angle, scale)
        region_ids = {}
        for name, db in sources.items():
            f, = (v for v in db["clips"][key.split("_")[0]]["frames"] if v["id"] == key)
            for n in f["nodes"]:
                box = rect(n["bbox"])
                if box not in region_ids:
                    region_ids[box] = add("crop", region=box)
                node = name + "/" + n["uid"]
                require(node not in ids, "repeated id")
                ids[node] = region_ids[box]
    require(len(ids) == 5427 and len(tasks) > 576, "missing boxes")
    cells = [dict(detector=d, ocr=m, mode=p) for d, m, p in itertools.product(PIN, MODES, FEATURES)]
    files = {"conditions.jsonl": b"".join(packed(x)+b"\n" for x in cells),
             "requests.jsonl.gz": gzip.compress(b"".join(packed(x)+b"\n" for x in tasks), mtime=0),
             "regions.json.gz": gzip.compress(packed(ids), mtime=0)}
    eng, = (q for q in read(ocr.MANIFEST)["files"] if q["name"] == "eng.traineddata")
    require(sha(ocr.DIR / eng["name"]) == eng["sha256"], "OCR assets")
    meta = dict(conditions=len(cells), detections=len(ids), images=len(photos), archives=PIN,
                requests=len(tasks), kinds=Counter(t["kind"] for t in tasks),
                engine=ocr.t.tesseract_version(), binding=ocr.t.__version__, pil=PIL_VERSION,
                model=eng, language="eng", psm=int(ocr.t.PSM.SPARSE_TEXT),
                code={p.relative_to(ROOT).as_posix(): sha(p) for p in
                      (Path(__file__), HERE/"PROTOCOL.md", Path(ocr.__file__), Path(tracking.__file__),
                       Path(pd.base.__file__), Path(pd.__file__))},
                files={k: digest(v) for k, v in files.items()})
    files["registration.json"] = packed(meta)+b"\n"
    for k, v in files.items():
        stable(HERE/k, v, save)
    return sources, cells, tasks, ids, digest(meta)


def recognize(image, job):
    thumb = image.crop(job["rect"]) if job["rect"] else image
    if job["angle"]:
        thumb = thumb.transpose(Image.Transpose.ROTATE_90 if job["angle"] == 90 else Image.Transpose.ROTATE_270)
    w, h = thumb.size
    scale = job["scale"]
    if scale > 1:
        thumb = thumb.resize((w*scale, h*scale), Image.Resampling.LANCZOS)
    with ocr.t.PyTessBaseAPI(path=str(ocr.DIR), lang="eng", psm=ocr.t.PSM.SPARSE_TEXT) as api:
        api.SetImage(thumb)
        api.Recognize()
        tsv, text = api.GetTSVText(0), api.GetUTF8Text()
    return dict(size=list(thumb.size), processed=digest(thumb.tobytes()), raw=tsv, text=text,
                words=ocr.words(tsv, *thumb.size, job["angle"]))


def restore(tasks, fp):
    expected = {t["id"]: digest(t) for t in tasks}
    running, counts, done = {}, Counter(), {}
    if LOG.exists():
        with LOG.open("rb") as stream:
            for line in stream:
                require(line.endswith(b"\n"), "incomplete journal line")
                entry = json.loads(line)
                i = entry["id"]
                require(i not in done and entry["config"] == fp and entry["request"] == expected[i],
                        "stale or repeated completion")
                if entry["state"] == "start":
                    require(not running and entry["n"] == counts[i]+1, "overlap")
                    counts[i] += 1
                    running[i] = entry["n"]
                else:
                    require(running.pop(i) == entry["n"] and entry["state"] in ("ok","failed","interrupted"),
                            "attempt mismatch")
                    if entry["state"] == "ok":
                        require(entry["result_hash"] == digest(entry["result"]), "invalid output")
                        done[i] = entry["result"]
    return running, counts, done


def append(task, fp, n, state, **values):
    row = dict(id=task["id"], request=digest(task), config=fp, n=n, state=state,
               at=datetime.now(timezone.utc).isoformat(), **values)
    OUT.mkdir(exist_ok=True)
    with LOG.open("ab") as stream:
        stream.write(packed(row) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def execute(tasks, fp, action):
    running, counts, done = restore(tasks, fp)
    if action == "status":
        print(len(done), len(tasks), sum(counts.values()), running)
        return
    if action != "run":
        require(not running and len(done) == len(tasks), "unfinished requests")
    frame, image = None, None
    for j, job in enumerate(tasks, 1):
        i = job["id"]
        if i in done and action != "replay":
            continue
        if frame != job["frame"]:
            frame = job["frame"]
            path = image_file(frame)
            require(sha(path) == job["sha256"], "changed pixels")
            with Image.open(path) as im:
                image = im.convert("RGB")
        if action == "replay":
            require(packed(recognize(image, job)) == packed(done[i]), "OCR mismatch " + i)
        else:
            if i in running:
                append(job, fp, running.pop(i), "interrupted")
            n = counts[i]+1
            append(job, fp, n, "start")
            tic = time.perf_counter()
            try:
                result = recognize(image, job)
            except Exception as exc:
                append(job, fp, n, "failed", error=repr(exc), seconds=time.perf_counter()-tic)
                raise
            append(job, fp, n, "ok", result=result, result_hash=digest(result), seconds=time.perf_counter()-tic)
        if j % 400 == 0:
            print(action, j, len(tasks), flush=True)
    active, counts, data = restore(tasks, fp)
    require(not active and len(data) == len(tasks), "incomplete OCR")
    seal = dict(config=fp, requests=len(data), attempts=sum(counts.values()), journal=sha(LOG),
                output=digest(data))
    stable(OUT/"receipt.json", packed(seal)+b"\n", action == "run")
    print(action, len(data), digest(seal), flush=True)


def checked():
    sources, cells, tasks, regions, fp = register()
    active, counts, data = restore(tasks, fp)
    require(not active and len(data) == len(tasks), "unfinished OCR")
    require(read(OUT/"receipt.json") == dict(config=fp, requests=len(data), attempts=sum(counts.values()),
            journal=sha(LOG), output=digest(data)), "OCR drift")
    return sources, cells, tasks, regions, data


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("register", "run", "status", "check", "replay"))
    args = cli.parse_args()
    with pd.base.lock(HERE/".local/writer.lock") if args.action in ("register","run") else nullcontext():
        _, cells, tasks, ids, fp = register(args.action == "register")
        if args.action == "register":
            print(len(cells), len(tasks), len(ids), fp)
        else:
            execute(tasks, fp, args.action)
