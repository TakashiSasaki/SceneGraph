"""Capture published image references and counters from run summaries.

The public catalog can be rebuilt from these small ledgers without downloading
the archives. No server URLs, commands, model responses or absolute paths are
copied from a local job. Both a path and a digest identify a snapshot.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
from pathlib import Path
from zipfile import ZipFile

import ledgers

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
    receipts, runs, kept = [], [], {}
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
            ledgers.retain(kept, name, items)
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
    anchors, extra = ledgers.details(directory, kept, runs)
    return {"archive_registrations.tsv": tsv(list(anchors[0]), anchors),
            "archive_other.tsv": tsv(list(extra[0]), extra),
            "video_frames.tsv": video_frames(directory, assets["016-retrieval"]),
            "retakes.tsv": retakes(directory, assets["016-inventory"]),
            "extra_views.tsv": extra_views(directory, assets["016-render-views"]),
            "photo_ranges.tsv": offsets(directory, assets["panel-images"]),
            "test_ranges.tsv": offsets(directory, assets["test-images"], "test-images"),
            "archive_runs.tsv": tsv(HEAD, sorted(runs, key=lambda r: (r["source"], r["path"]))),
            "archive_indices.tsv": tsv(list(receipts[0]), receipts)}


def video_frames(directory, asset):
    """The two published retrieval runs use the same list of decoded frames."""
    archive = directory / "016-retrieval.zip"
    if archive.stat().st_size != asset["bytes"]:
        raise ValueError(archive.name)
    root = "experiments/016/independent_media/probe_eval/runs/"
    with ZipFile(archive) as z:
        hashes = {p: h for p, h, _ in json.loads(z.read("index.json"))}
        digest = hashes[root + "video-search-v1/frames.json"]
        body = z.read("sha256/" + digest)
        if hashes[root + "video-search-long-v1/frames.json"] != digest or hashlib.sha256(body).hexdigest() != digest:
            raise ValueError("video-search input archives")
    frames = json.loads(body)
    if len(frames) != 3089 or len({x["key"] for x in frames}) != 3089:
        raise ValueError("video-search")
    cols = ["key", "clip_id", "number", "rgb_sha256", "t_ms"]
    return tsv(cols, [{k: r[k] for k in cols} for r in frames])


def retakes(directory, asset):
    """Keep the input identities in the public 160-image retake run."""
    name = "016-inventory"
    path = "experiments/016/runs/cpu2-revisit-v1/manifest.json"
    archive = directory / (name + ".zip")
    if archive.stat().st_size != asset["bytes"]:
        raise ValueError(archive.name)
    with ZipFile(archive) as z:
        matches = [r for r in json.loads(z.read("index.json")) if r[0] == path]
        if len(matches) != 1:
            raise ValueError(path)
        digest = matches[0][1]
        data = z.read("sha256/" + digest)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(path)
        inputs = json.loads(data)["config"]["sources"]
    if len(inputs) != 160 or len({x["id"] for x in inputs}) != 160:
        raise ValueError("retakes")
    cols = ["id", "sha256", "clip_id", "frame_id", "t_ms"]
    return tsv(cols + ["manifest_sha256"],
               [dict({c: x[c] for c in cols}, manifest_sha256=digest) for x in inputs])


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


def offsets(directory, expected, name="panel-images"):
    # Each member is independently verified after checking the archive.
    import struct
    path = directory / (name+".zip")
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


def summary_candidates(roots):
    """Include diagnostic journals next to reports, as well as standard run trees."""
    ignored = {"raw", "recipe", "servers", "__pycache__", ".git", ".venv",
               "node_modules", "site-packages", "weights", "traineddata"}

    def fail(exc):
        raise exc

    for root in roots:
        for dirpath, dirs, files in os.walk(root, onerror=fail):
            folder = Path(dirpath)
            dirs[:] = [n for n in dirs if n not in ignored and
                       (folder/n).resolve() == folder/n]
            names = set(files)
            registered = bool(names & {"manifest.json", "config.json"})
            if not registered:
                continue
            normal = folder.parent.name == "runs" and "manifest.json" in names
            if normal or "summary.json" in names or {"tasks.jsonl", "attempts.jsonl"} <= names:
                yield folder / "summary.json"


def live():
    # Only monitor this project's run trees, never recursively scan the machine.
    roots = [ROOT / "experiments" / n for n in ("015", "016")]
    paths = set(summary_candidates(roots))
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
    anchors = []
    for x in rows:
        manifest = (ROOT / x["path"]).with_name("manifest.json")
        if not manifest.exists():
            manifest = manifest.with_name("config.json")
        if manifest != manifest.resolve() or not manifest.is_relative_to(ROOT):
            raise ValueError(manifest)
        anchors.append(dict(root=manifest.parent.relative_to(ROOT).as_posix(),
                            sha256=hashlib.sha256(manifest.read_bytes()).hexdigest()))
    return {"workstation_runs.tsv": tsv(HEAD, rows), "workstation_registrations.tsv": tsv(["root","sha256"], anchors)}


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
