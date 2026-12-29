"""Rebuild and check the omitted TUM crop inputs without a model or a network."""
import argparse
import io
import json
from pathlib import Path
import re

from PIL import Image

from audit import Archive, HERE, digest, read, require, table, unique


def run(folder, images, destination=None):
    entry, = [r for r in read(HERE / "runs.tsv") if r["run"] == "tum-local-v1"]
    name = entry["result_zip"]
    spec, = [r for r in table("packages") if r["package"] == name]
    base = entry["config"].rsplit("/", 1)[0] + "/"
    archive = Archive(folder / (name + ".zip"), spec["sha256"])
    if destination is not None:
        destination.mkdir(parents=True, exist_ok=False)
    seen = set()
    try:
        cfg = archive.data(entry["config"], entry["registration_sha256"])["config"]
        sources = unique(cfg["sources"], "id")
        frames = {}
        for ident, row in sources.items():
            require(re.fullmatch(r"freiburg[a-z0-9_]+_\d{8}", ident), "frame ID")
            raw = (images / (ident + ".png")).read_bytes()
            require(digest(raw) == row["sha256"], "different frame " + ident)
            with Image.open(io.BytesIO(raw)) as frame:
                frames[ident] = frame.convert("RGB")
        for line in archive.fetch(base + "artifacts.jsonl").splitlines():
            item = json.loads(line)
            if not item["path"].endswith("/crop.jpg"):
                continue
            aid = item["attempt_id"]
            require(re.fullmatch("[0-9a-f]{32}", aid) and aid not in seen
                    and item["path"] == f"raw/{aid[:2]}/{aid}/crop.jpg", "crop ID")
            seen.add(aid)
            ident = item["task_id"].rsplit("/", 1)[1]
            request = archive.data(base + item["path"].removesuffix("crop.jpg") + "input.json")
            rect = request["rect"]
            image = frames[ident]
            require(0 <= rect[0] < rect[2] <= image.width and 0 <= rect[1] < rect[3] <= image.height,
                    "crop outside image")
            data = io.BytesIO()
            image.crop(rect).save(data, format="JPEG", quality=95, subsampling=0)
            jpg = data.getvalue()
            require(len(jpg) == item["size"] and
                    digest(jpg) == item["sha256"] == request["image_sha256"], "different crop " + aid)
            if destination:
                with (destination / (aid + ".jpg")).open("xb") as f:
                    f.write(jpg)
        require(len(frames) == 6 and len(seen) == 68, "incomplete TUM crop coverage")
        print("TUM source frames", len(frames), "JPEGs", len(seen), "all SHA-256 values match")
    finally:
        archive.z.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives", type=Path, required=True)
    p.add_argument("--images", type=Path, default=HERE.parents[1]/".local/data/tum016/K2")
    p.add_argument("--copy-to", type=Path, help="a new folder, filenames use the attempt ID")
    args = p.parse_args()
    run(args.archives, args.images, args.copy_to)
