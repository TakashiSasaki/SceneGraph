"""Build immutable release ZIPs from completed local journals. No inference or network access."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED
from evidence_layout import ALLOWED, EXTRA, PROBES, PROBE_ROOT

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"
OUT = ROOT / ".local" / "evidence"
C02 = EXP / "016/scope_grid"
STILL = ("smoke-v1", "dev8-v1", "dev40-v1", "test-v1", "test-extra-v1")
META = ("manifest.json", "requests.jsonl")
PILOT = "render-pilot-v1"
SOURCE = EXP / "016/.local/render3d-v2"
SHORT = {"graph", "objects", "joint", "dino_postprocess"}
FORBIDDEN = re.compile(
    rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|github_pat_[\w]{22,}|gh[opsur]_[\w]{25,}|"
    rb"hf_[A-Za-z0-9]{25,}|sk-[\w-]{25,}|xox[baprs]-[\w-]{12,}|AKIA[A-Z0-9]{16}|"
    rb"(?i:\bBearer [A-Za-z0-9._/+=-]{16,}|https?://[^\s/:@]+:[^/\s@]{3,}@|"
    rb"(?:api[_-]?key|password|secret[_-]?key|access[_-]?token)[\"']?\s*[:=]\s*[\"']?[\w+./=-]{12,}|"
    rb"(?:x-amz-signature|x-goog-signature|[?&]access_token|[?&]token)=[\w%+/=-]{12,}|"
    rb"data:(?:image|video)/[\w.-]+;base64,[\w+/]{80,}|[a-z]:[\\/]+Users[\\/]+)"
)


def require(value, reason):
    if not value:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def rows(path):
    with path.open("rb") as f:
        for raw in f:
            require(raw.endswith(b"\n"), f"incomplete journal {path}")
            yield json.loads(raw)


def grid():
    import csv
    with (C02/"registration/design.tsv").open(encoding="utf8") as f:
        return list(dict.fromkeys(x["run_id"] for x in csv.DictReader(f, delimiter="\t")))


def fixed_zip(z, name, data, compress=True):
    info = ZipInfo(name)
    info.compress_type = ZIP_DEFLATED if compress else ZIP_STORED
    z.writestr(info, data)


def make(name, files):
    """Index every logical path. Store each distinct payload once in this archive."""
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / (name+".zip")
    receipt = OUT / (name+".json")
    if target.is_file() and receipt.is_file():
        require(sha(target) == json.loads(receipt.read_bytes())["sha256"], f"changed ZIP {target}")
        print("verified existing", name, flush=True)
        return
    partial = target.with_suffix(".part")
    records, names, blobs = [], set(), set()
    flagged = []
    with ZipFile(partial, "x", allowZip64=True) as z:
        for p, expected, size in files:
            rel = p.relative_to(ROOT).as_posix()
            require(rel.startswith(ALLOWED) and ".." not in PurePosixPath(rel).parts and
                    "\\" not in rel and not p.is_symlink() and rel.lower() not in names, rel)
            names.add(rel.lower())
            if expected not in blobs:
                data = p.read_bytes()
                key = digest(data)
                if expected is not None:
                    require(key == expected and size == len(data), "corrupt source "+rel)
                expected, size = key, len(data)
                if key not in blobs:
                    sample = gzip.decompress(data) if p.suffix == ".gz" else data
                    if p.name=="wire.bin":
                        sample = reviewed_wire(p,data)
                    if p.suffix not in {".png", ".jpg", ".npz", ".npy", ".exr", ".mp4"} and FORBIDDEN.search(sample):
                        flagged.append(rel)
                    fixed_zip(z, "sha256/"+key, data, p.suffix not in {".jpg",".png",".npz",".gz",".mp4"})
                    blobs.add(key)
            records.append([rel, expected, size])
        require(records, "empty release asset "+name)
        fixed_zip(z, "index.json", json.dumps(records, ensure_ascii=False, separators=(",", ":")).encode())
    if flagged:
        (OUT/(name+".review")).write_text("\n".join(flagged),encoding="utf8")
        raise ValueError(f"Review {len(flagged)} files in {name} before distribution")
    require(partial.stat().st_size < 2**31, "split package "+name)
    meta = dict(files=len(records), unique=len(blobs), expanded=sum(r[2] for r in records),
                bytes=partial.stat().st_size, sha256=sha(partial))
    require(not target.exists(), "refusing to overwrite "+str(target))
    partial.rename(target)
    with receipt.open("x", encoding="utf8") as out:
        json.dump(meta, out, sort_keys=True)
    print(name, len(records), len(blobs), f"{meta['bytes']/2**20:.2f} MiB", flush=True)


def plain(paths):
    for p in paths:
        yield p, None, None


def headers(d):
    yield from plain(sorted(p for p in d.iterdir() if p.is_file() and p.name in META))
    yield from plain(sorted(p for p in (d/"recipe").rglob("*") if p.is_file() and p.suffix in {".py",".tsv",".md",".json"}))


def journals(d, omit_headers=False):
    if not omit_headers:
        yield from headers(d)
    yield from plain(sorted(p for p in d.iterdir() if p.is_file() and p.name not in META
                            and p.suffix in {".json", ".jsonl", ".gz", ".tsv"}))
    yield from plain(sorted((d/"servers").glob("*/*.json")))


def artifacts(d, keep=None):
    if not (d/"artifacts.jsonl").is_file():
        return
    for x in rows(d/"artifacts.jsonl"):
        path = x["path"]
        require(path.startswith("raw/") and not any(q in path for q in ("\\", "..", ":")), path)
        if keep is None or keep(x):
            yield d/path, x["sha256"], x["size"]


def still_slice(name, part):
    d = EXP/"015/runs"/name
    if part == "records":
        yield from journals(d)
    tasks = {x["task_id"] for x in rows(d/"tasks.jsonl") if x["stage"] in SHORT}
    def choose(x):
        path = x["path"]
        section = ("crops" if path.endswith("/crop.jpg") else
                   "records" if x["task_id"] in tasks and path.endswith(("/input.json","/output.json")) else
                   "raw")
        return section == part
    yield from artifacts(d, choose)


def scenes(group):
    if group == "render":
        yield from plain(sorted(p for p in SOURCE.iterdir() if p.suffix in {".json",".jsonl",".png"}))
    else:
        yield from plain(sorted(p for p in SOURCE.glob("*.exr") if
            ("r22" if p.name.startswith("r22_") else "a" if int(p.name[1:3]) <= 12 else "b") == group))


def images():
    for row in rows(EXP/"015/dataset/images.jsonl"):
        require(re.fullmatch(r"images/[a-f0-9]{16}\.jpg",row["path"]), "not a test image")
        yield EXP/"015/dataset"/row["path"],row["sha256"],row["bytes"]


def registrations():
    for name in [PILOT, *grid()]:
        yield from headers(EXP/"016/runs"/name)


def trial(name):
    d = EXP/"016/runs"/name
    require(name == PILOT or (C02/"reports"/name/"receipt.json").is_file(), "unscored trial "+name)
    yield from journals(d, True)
    yield from artifacts(d)


def timings(name):
    d = EXP/"015/runs"/name
    yield from journals(d)
    for child in sorted((d/"conditions").iterdir()):
        if child.is_dir():
            yield from journals(child)
            yield from artifacts(child)

# Fixed, reviewable names. Some of these registered trials stopped before inference.
SUPPLEMENT = {
    "016-inventory": """
        book-common-v1 book-shelf-v1 book-single-v1 box-gap-v1 box-k2-v1
        box-requery-v1 box-requery-v2 cpu2-book-common-v1 cpu2-book-shelf-v1
        cpu2-book-single-v1 cpu2-rack-common-v1 cpu2-rack-logistics-v1 cpu2-rack-single-v1
        cpu2-revisit-v1 extra-views-v1 rack-common-v1 rack-logistics-v1 rack-single-v1
        rack-tiles-common-v1 rack-tiles-logistics-v1 rack-tiles-single-v1
        render-single-v1 render-tile-v1 render-v1 storage-v1 synthetic-pilot-v1
    """.split(),
    "016-observations": """
        bottle-check-512-v1 bottle-check-v1 cpu-book-common-v1 cpu-book-shelf-v1 cpu-book-single-v1
        cpu-rack-common-v1 cpu-rack-logistics-v1 cpu-rack-single-v1 ego-k2-r5-G-v2 ego-k2-r5-Q-v2
        ego-pilot-v1 household-common-v1 household-kinds-v1 household-limit-v1 household-onekind-v1
        household-oneproduct-v1 household-products-v1 household-rank-solo-v1 household-recheck-v1
        household-repeat-v1 order-v1 public-ocr-v1 public-rank-v1 public-rank-v2 public-text-v1
        public-v1 region-ocr-v1 region-read-v1 translate-long-v1 translate-probe-v1 tum-crop-v1
        tum-k2-r5-G-v2 tum-k2-r5-Q-v2 tum-local-v1 tum-ocr-v1 tum-pilot-v1
    """.split(),
}


def supplement(names):
    for name in names:
        d = EXP/"016/runs"/name
        require((d/"manifest.json").is_file(), "missing manifest "+name)
        yield from journals(d)
        def include(row):
            if row["path"].endswith("/crop.jpg"):
                return name == "render-tile-v1"
            require(Path(row["path"]).name in {"input.json", "output.json", "raw.npz", "response.bin",
                    "embeddings.npy", "scores.jsonl.gz", "wire.json", "raw.tsv", "ranks.jsonl"},
                    "unreviewed artifact in "+name)
            return True
        yield from artifacts(d,include)


def static_images(additional=False):
    items = [
        ("objects_replica/media/images",EXP/"016/objects_replica/media",60),
        ("dense_media/inputs",ROOT,32),
    ] if additional else [
        ("inputs/public", ROOT, 38), ("books_media/inputs", EXP/"016/books_media", 8),
        ("rack_media/inputs", ROOT, 6), ("bin_media/inputs/wisdom", ROOT, 24),
        ("bin_media/inputs/armbench", ROOT, 6), ("bin_counts/holdout/inputs",ROOT,40),
        ("objects_media/images",EXP/"016/objects_media",56),
    ]
    for manifest, base, n in items:
        selected = list(rows(EXP/"016"/(manifest+".jsonl")))
        require(len(selected)==n, manifest+" changed")
        for r in selected:
            p = (base/r["path"]).resolve()
            require(p.relative_to(ROOT).as_posix().startswith(ALLOWED) and p.suffix in {".jpg",".png"},str(p))
            yield p, r["sha256"], p.stat().st_size


def ancillary(d):
    yield from journals(d)
    def known(row):
        name = Path(row["path"]).name
        # Reviewed video panels are distributed separately in 016-history.
        if name=="panel.jpg":
            return False
        require(name in {"input.json", "output.json", "response.bin", "crop.jpg", "raw.npz",
                         "wire.json", "wire.bin", "embeddings.npy"}, "unreviewed "+name)
        return True
    yield from artifacts(d,known)


def extended(names):
    for name in names:
        yield from ancillary(EXP/name)


def probes():
    for name in PROBES:
        d = EXP/PROBE_ROOT/name
        require(d.is_dir(), "missing "+name)
        yield from plain(sorted(p for p in d.rglob("*") if p.is_file() and
                        p.suffix in {".json",".jsonl",".npy"} and "thumbnails" not in p.parts))


def crop_order():
    base = ROOT/".local/crop-order-v1"
    yield base/"pairs.jsonl",None,None
    yield from ancillary(base/"inference")


def server_logs(trials):
    for d in trials:
        for p in sorted((d/"servers").glob("*/server.log")):
            if (p.parent/"stop.json").is_file():
                yield p,None,None


def logs():
    trials = [EXP/"015/runs"/n for n in STILL]
    trials += [EXP/"016/runs"/n for n in [PILOT,*grid()] if
               n==PILOT or (C02/"reports"/n/"receipt.json").is_file()]
    trials += [EXP/"016/runs"/n for names in SUPPLEMENT.values() for n in names]
    trials += [EXP/n for group,names in EXTRA.items() if group!="016-replications" for n in names]
    trials += [ROOT/".local/crop-order-v1/inference"]
    yield from server_logs(trials)
    for n in ("budget-dev8-v1", "budget-test-v1"):
        for p in sorted((EXP/"015/runs"/n/"conditions").glob("*/servers/*/server.log")):
            if (p.parent/"stop.json").is_file():
                yield p,None,None


def dispatch_snapshot():
    """Copy an immutable prefix, away from the live dispatcher and its resume cursor."""
    source = ROOT/".local/scenegraph-jobs/development-01"
    dest = ROOT/".local/replay-logs/development-01-through-349"
    chunks, sealed = [], set()
    done = 0
    with (source/"events.jsonl").open("rb") as handle:
        for raw in handle:
            r = json.loads(raw)
            chunks.append(raw)
            if "log" in r:
                require(re.fullmatch(r"[0-9]{3,4}-[a-f0-9]{10}\.log",r["log"]), "unknown log")
                sealed.add(r["log"])
            done += int(r["event"]=="done")
            if done==349:
                break
    require(done==349,"short job history")
    dest.mkdir(parents=True,exist_ok=True)
    batch = {"events.jsonl":b"".join(chunks)}
    batch.update({name:(source/name).read_bytes() for name in sorted(sealed)})
    for p in sorted((EXP/"014").glob("*.log")):
        if p.name.startswith(("analysis_queue.", "queue.", "queue_v2.", "full_image.")):
            batch["014-"+p.name] = p.read_bytes()
    for name,data in batch.items():
        path = dest/name
        if not path.exists():
            with path.open("xb") as f:
                f.write(data)
        require(path.read_bytes()==data, "changed original "+name)
        yield path,None,None


def reviewed_aux_image(p, expected):
    # Accept only the 94 original public inventory/order inputs in prior releases.
    from evidence_layout import AUX_WIRE
    if not p.relative_to(ROOT).as_posix().startswith(AUX_WIRE):
        return False
    if not hasattr(reviewed_aux_image, "approved"):
        import csv
        receipt = ROOT/"reproduce/inventory/auxiliary/images.tsv"
        require(sha(receipt)=="d65e78b2121931d19bfe0f54d6c6556cd870086de13ceb0192fceb570432a0b2",
                "different input inventory")
        with receipt.open(encoding="utf8", newline="") as f:
            source = [x for x in csv.DictReader(f, delimiter="\t")
                      if x["package"] in ("016-images", "016-household-masks")]
        require(len(source)==94 and all(sha(ROOT/x["path"])==x["image_sha256"] for x in source),
                "different public input images")
        reviewed_aux_image.approved = {x["image_sha256"] for x in source}
    return expected in reviewed_aux_image.approved


def reviewed_wire(p, data):
    # Publish only images already approved for this exact experiment.
    import base64
    if not hasattr(reviewed_wire,"approved"):
        frames = {r["sha256"] for r in rows(EXP/"003/images.jsonl")}
        frames.update(r["sha256"] for r in rows(EXP/"015/dataset/images.jsonl"))
        frames.update(r["sha256"] for r in rows(EXP/"016/still_storage/panel/inputs.jsonl"))
        reviewed_wire.approved = frames
    req = json.loads(data)
    spec = json.loads((p.parent/"input.json").read_bytes())
    require(req["model"]=="local" and len(req["messages"])==1, "wire model")
    expected = spec["image_sha256"]
    found = 0
    for part in req["messages"][0]["content"]:
        if part["type"]=="image_url":
            prefix = "data:image/jpeg;base64,"
            value = part["image_url"]["url"]
            require(value.startswith(prefix),"wire external image")
            image = base64.b64decode(value[len(prefix):],validate=True)
            require(digest(image)==expected, "wire image mismatch")
            crop = p.parent/"crop.jpg"
            # P7 uses this exact public synthetic frame, also included in Git.
            p7 = (p.relative_to(ROOT).as_posix().startswith(".local/cpu-still/cpu-order-") and
                  expected=="ecf3933fc8d5898b905fd6c7dc4fbed27039ffde0198b763db7a5818fdce625d" and
                  sha(ROOT/"reproduce/cases/box/room.png")==expected)
            require(expected in reviewed_wire.approved or p7 or (crop.is_file() and sha(crop)==expected) or
                    reviewed_aux_image(p,expected),
                    "unapproved image in "+str(p))
            part["image_url"]["url"] = "validated release image"
            found += 1
    require(found==int(expected is not None), "unexpected image count")
    return json.dumps(req,ensure_ascii=False).encode()

def storage_history():
    media = EXP/"016/storage_media"
    clips = list(rows(media/"attribution.jsonl"))
    require(len(clips)==5 and all(r["license"]=="CC BY 4.0" for r in clips), "storage credits")
    frames = list(rows(media/"sample_frames.jsonl"))
    require(len(frames)==59, "frame list changed")
    for frame in frames:
        for folder, field, key in [(ROOT,"path","sha256"),(media,"thumb","thumb_sha256")]:
            p = folder/frame[field]
            yield p,frame[key],p.stat().st_size
    for n in ("storage-qa-v1","storage-qa-v2"):
        yield from artifacts(media/".local/runs"/n,lambda r:r["path"].endswith("/panel.jpg"))
    for f in ("dino_events.jsonl","track_snapshots.jsonl","vlm_traces.jsonl"):
        yield EXP/"016/storage_history/.local"/f,None,None


def perception():
    base = EXP/"016/perception_media"
    selected = list(rows(base/"inputs.jsonl"))
    require(len(selected)==1204 and len({r["clip"] for r in selected})==25, "changed Perception Test selection")
    for r in selected:
        require(re.fullmatch(r"\.local/frames/video_[0-9]+_[0-9]+\.jpg",r["path"]), "unexpected frame")
        p = base/r["path"]
        yield p,r["sha256"],p.stat().st_size


def recordings():
    source = EXP/"016/perception_media"
    videos = json.loads((source/"fetch_receipt.json").read_bytes())["videos"]
    approved = set((source/"selected_ids.txt").read_text().splitlines())
    require(len(videos)==len(approved)==25 and {v["id"] for v in videos}==approved, "scope")
    for v in videos:
        require(v["path"]==".local/data/perception016/videos/"+v["id"]+".mp4" and
                re.fullmatch(r"video_[0-9]+",v["id"]), "bad source path")
        yield ROOT/v["path"],v["sha256"],v["uncompressed_size"]


def choose():
    yield "016-perception-video", recordings()
    yield "016-perception-frames", perception()
    yield "016-history", storage_history()
    yield "016-images", static_images()
    yield "016-replication-images", static_images(True)
    yield "015-crop-order", crop_order()
    yield "016-retrieval", probes()
    for pack, names in EXTRA.items():
        yield pack, extended(names)
    yield "server-logs", logs()
    yield "replication-logs", server_logs([EXP/n for n in EXTRA["016-replications"]])
    yield "dispatch-349", dispatch_snapshot()
    for pack, names in SUPPLEMENT.items():
        yield pack, supplement(names)
    yield "test-images", images()
    yield "grid-config", registrations()
    yield "render", scenes("render")
    yield "render-r22", scenes("r22")
    for part in ("records", "raw", "crops"):
        for name in STILL:
            yield name+"-"+part, still_slice(name, part)
    yield PILOT, trial(PILOT)
    for name in grid():
        if (C02/"reports"/name/"receipt.json").is_file():
            yield name, trial(name)
    for name in ("budget-dev8-v1", "budget-test-v1"):
        yield name, timings(name)
    for sub in ("a", "b"):
        yield "render-"+sub, scenes(sub)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("match", help="regular expression matching complete pack names")
    args = cli.parse_args()
    matches = 0
    failures = []
    for name, files in choose():
        if re.fullmatch(args.match, name):
            matches += 1
            try:
                make(name, files)
            except (ValueError, OSError) as e:
                failures.append((name,str(e)))
                print("error", name, str(e)[:180], flush=True)
    require(matches, "no matching packs")
    if failures:
        raise SystemExit(f"{len(failures)} failed packs")


if __name__ == "__main__":
    main()
