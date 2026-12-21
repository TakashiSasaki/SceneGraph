"""Build immutable release ZIPs from completed local journals. No inference or network access."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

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
            require(rel.startswith("experiments/") and ".." not in PurePosixPath(rel).parts and
                    "\\" not in rel and not p.is_symlink() and rel.lower() not in names, rel)
            names.add(rel.lower())
            if expected not in blobs:
                data = p.read_bytes()
                key = digest(data)
                if expected is not None:
                    require(key == expected and size == len(data), "corrupt source "+rel)
                expected, size = key, len(data)
                if key not in blobs:
                    if p.suffix not in {".png", ".jpg", ".npz", ".npy", ".exr", ".gz"} and FORBIDDEN.search(data):
                        flagged.append(rel)
                    fixed_zip(z, "sha256/"+key, data, p.suffix not in {".jpg",".png",".npz",".gz"})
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

def choose():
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
