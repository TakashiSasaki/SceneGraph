"""Capture only the counters in published and workstation run summaries.

The public catalog can be rebuilt from these small ledgers without downloading
the archives. No server URLs, commands, model responses or absolute paths are
copied from a local job. Both a path and a digest identify a snapshot.
"""
import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HEAD = "source path utc tasks finished reused upstream_failed open attempts ok invalid truncated other sha256".split()


def tsv(keys, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=keys, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def record(path, body, source):
    data = json.loads(body)
    if not {"logical_tasks", "states", "outcomes", "utc"} <= data.keys():
        return None
    if not re.fullmatch(r"(?:experiments/01[56]/|\.local/)[A-Za-z0-9._/-]+/summary\.json", path):
        raise ValueError(path)
    if ".." in path.split("/"):
        raise ValueError(path)
    states, results, n = data["states"], data["outcomes"], data["logical_tasks"]
    if not sum(states.values()) == sum(results.values()) == n:
        raise ValueError(f"Inconsistent state counts in {path}")
    row = dict(source=source, path=path, utc=data["utc"], tasks=n, attempts=data["attempts"],
               sha256=hashlib.sha256(body).hexdigest())
    row.update({k: states.get(k, 0) for k in ("finished", "reused", "upstream_failed")})
    row.update({k: results.get(k, 0) for k in ("ok", "invalid", "truncated")})
    row["open"] = n - row["finished"] - row["reused"] - row["upstream_failed"]
    row["other"] = n - row["ok"] - row["invalid"] - row["truncated"]
    return row


def archives(directory, verify):
    assets = json.loads((ROOT / "reproduce/assets.json").read_bytes())["files"]
    receipts, runs = [], []
    for name, asset in sorted(assets.items()):
        path = directory / (name + ".zip")
        if path.stat().st_size != asset["bytes"]:
            raise ValueError(f"Wrong ZIP size for {name}")
        if verify:
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != asset["sha256"]:
                    raise ValueError(f"Wrong ZIP digest for {name}")
        count = 0
        with ZipFile(path) as archive:
            index = archive.read("index.json")
            items = json.loads(index)
            if len(items) != asset["files"] or sum(row[2] for row in items) != asset["expanded"]:
                raise ValueError(f"Index differs from assets.json for {name}")
            for rel, digest, size in items:
                if not rel.endswith("/summary.json"):
                    continue
                body = archive.read("sha256/" + digest)
                if len(body) != size or hashlib.sha256(body).hexdigest() != digest:
                    raise ValueError(rel)
                row = record(rel, body, name)
                if row:
                    runs.append(row)
                    count += 1
        receipts.append(dict(package=name, archive_sha256=asset["sha256"], files=len(items),
                             summaries=count, index_sha256=hashlib.sha256(index).hexdigest()))
    return {"extra_views.tsv": extra_views(directory, assets["016-render-views"]),
            "photo_ranges.tsv": offsets(directory, assets["panel-images"]),
            "archive_runs.tsv": tsv(HEAD, sorted(runs, key=lambda r: (r["source"], r["path"]))),
            "archive_indices.tsv": tsv(list(receipts[0]), receipts)}




def extra_views(directory, asset):
    """Read the 54 additional scene captures from the immutable image package."""
    archive = directory / "016-render-views.zip"
    images = []
    with ZipFile(archive) as z:
        if archive.stat().st_size != asset["bytes"]:
            raise ValueError(archive.name)
        for path, digest, _ in json.loads(z.read("index.json")):
            key = Path(path).stem
            if not re.fullmatch(r"r[0-9]{2}_[0-9]{8}\.png", Path(path).name):
                continue
            if hashlib.sha256(z.read("sha256/" + digest)).hexdigest() != digest:
                raise ValueError(key)
            images.append(dict(id=key, clip_id=key[:3], sha256=digest, path=path))
    if len(images) != 54 or len({x["id"] for x in images}) != 54:
        raise ValueError("extra view count")
    return tsv(["id", "clip_id", "sha256", "path"], images)


def offsets(directory, expected):
    """Map only the verified uncompressed JPEG/PNG entries in panel-images.zip."""
    import struct
    path = directory / "panel-images.zip"
    rows = []
    with ZipFile(path) as archive, path.open("rb") as f:
        if hashlib.sha256(f.read()).hexdigest() != expected["sha256"]:
            raise ValueError("Unexpected image archive")
        for info in archive.infolist():
            if not info.filename.startswith("sha256/"):
                continue
            f.seek(info.header_offset)
            head = f.read(30)
            if head[:4] != b"PK\x03\x04" or info.compress_type != 0 or info.flag_bits:
                raise ValueError("Recheck image archive layout")
            start = info.header_offset + 30 + sum(struct.unpack("<HH", head[26:30]))
            f.seek(start)
            digest = info.filename.removeprefix("sha256/")
            if hashlib.sha256(f.read(info.file_size)).hexdigest() != digest:
                raise ValueError(digest)
            rows.append(dict(sha256=digest, offset=start, length=info.file_size))
    return tsv(["sha256", "offset", "length"], rows)


def live():
    # Only monitor this project's run trees, never recursively scan the machine.
    roots = [ROOT / "experiments" / n for n in ("015", "016")]
    paths = set()
    for root in roots:
        for directory in (root, *[p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")]):
            for mask in ("runs/*", ".local/runs/*", "*/runs/*", "*/.local/runs/*",
                         "*/*/runs/*", "*/*/.local/runs/*"):
                if directory.name == "runs":
                    continue
                for path in directory.glob(mask + "/manifest.json"):
                    if path.is_file():
                        paths.add(path.parent / "summary.json")
        paths.update(root.glob("runs/budget-*/conditions/*/summary.json"))
    rows = []
    for path in sorted(paths):
        rel = path.relative_to(ROOT).as_posix()
        if not path.exists():
            rows.append(dict.fromkeys(HEAD, "-") | dict(path=rel, source="no-summary"))
            continue
        item = record(rel, path.read_bytes(), "local")
        if item:
            rows.append(item)
    if not rows:
        raise ValueError("No original run trees on this machine")
    return {"workstation_runs.tsv": tsv(HEAD, rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="Directory containing all indexed ZIPs")
    parser.add_argument("--hash-zips", action="store_true", help="Check entire ZIPs (Python 3.11+)")
    parser.add_argument("--local", action="store_true", help="Inspect local 015/016 run summaries")
    parser.add_argument("--write", action="store_true", help="Replace tables instead of comparing")
    args = parser.parse_args()
    if not (args.archives or args.local):
        parser.error("select --archives DIR or --local")
    results = archives(args.archives, args.hash_zips) if args.archives else {}
    if args.local:
        results.update(live())
    for name, content in results.items():
        target = HERE / "src" / name
        print(name, content.count(b"\n") - 1)
        if args.write:
            target.write_bytes(content)
        elif target.read_bytes().replace(b"\r\n", b"\n") != content:
            raise SystemExit(f"{name} differs")


if __name__ == "__main__":
    main()
