"""Optional full Finder video replay. Fetch only the pinned public sources, one MCAP at a time."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory

from finder_replay import EXP, ROOT, checked, clips
from restore import fetch, require, valid

STORAGE = EXP / "storage_media"
EGO = ROOT / ".local/data/ego016"
TUM = ROOT / ".local/data/tum016"
HUB = "humaidtech/EgoViz-120"
WORK = ROOT / ".local/finder-work"


def output(path):
    require(path.resolve() == path and path.is_relative_to(ROOT) and not path.is_symlink(),
            "redirected output: " + str(path))
    return path


def missing(path, size, key):
    if output(path).exists():
        require(valid(path, size, key), "existing data differ: " + str(path))
        return False
    return True


def targets(folder, clip):
    file = (folder / clip["path"]).resolve()
    if folder == EXP:
        expect = EGO / (clip["original"] + ".mp4")
    else:
        name = clip["clip_id"].split("_")[0] + "-" + clip["camera_id"]
        require(re.fullmatch(r"u0[1-5]-(?:head|left|right)", name), "unknown camera")
        expect = STORAGE / ".local/media" / (name + ".mp4")
    require(file == expect, "video location")
    return [(output(expect), clip["bytes"], clip["sha256"]),
            (output(expect.with_suffix(".jsonl")), None, clip["timeline_sha256"])]


def get_tum(download):
    total = 0
    for clip in clips("tum_sources.json"):
        path = TUM / Path(clip["path"]).name
        require((EXP / clip["path"]).resolve() == output(path) and path.suffix == ".avi" and
                clip["url"].startswith("https://webshare.cvg.cit.tum.de/g/rgbd/dataset/"), "TUM input")
        fetch(clip["url"], path, clip["bytes"], clip["sha256"], offline=not download)
        print("verified", path.name, flush=True)
        total += 1
    require(total == 6, "TUM count")
    return total


def sources(group):
    if group == "ego":
        info = checked(EXP / "ego_attribution.json", "29c582054c5fc0037eaaaa915a9ee7f426301c9dce2adf2d8b044bcdbd91e7df")
        by_id = {row["chunk_id"]: row for row in json.loads(info)["files"]}
        for clip in clips("ego_sources.json"):
            key = clip["original"]
            row = by_id[key]
            yield key, row["path"], row["bytes"], row["sha256"], [clip]
    else:
        info = checked(STORAGE / "attribution.jsonl", "e19350630717bd84c2b1359185a89b7ae51fb3cf7c9e42ab0b23f84f93d171cc")
        all_views = clips("storage_media/sources.json") + clips("storage_media/wrist_sources.json")
        for row in map(json.loads, info.splitlines()):
            key = row["id"]
            views = [c for c in all_views if c["clip_id"].split("_")[0] == key]
            require(len(views) == 3, "expected three cameras")
            yield key, row["mcap_path"], row["mcap_bytes"], row["mcap_sha256"], views


def remux(group, key, src, temp):
    # The two original remuxers write sidecars. Stage these in a private directory,
    # including any partially generated outputs, before checking all file hashes.
    sys.path[:0] = [str(EXP), str(STORAGE)]
    if group == "ego":
        import ego_video
        ego_video.LOCAL = temp
        ego_video.remux(key)
        return temp
    import prepare
    prepare.WORK = temp
    prepare.remux(key, src)
    return temp / "media"


def get_ego(group, download):
    total = 0
    for key, remote, size, expected, views in sources(group):
        targets_for_clip = [item for c in views for item in targets(EXP if group == "ego" else STORAGE, c)]
        needed = [item for item in targets_for_clip if missing(*item)]
        if needed:
            require(download, "missing local movie or timeline, use --download: " + key)
            output(WORK).mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=WORK, prefix="source-") as scratch:
                import huggingface_hub as hf
                temp = Path(scratch)
                source = temp / (key + ".mcap")
                print(group, key, "downloading", size, "bytes", flush=True)
                hf.download_bucket_files(HUB, [(remote, source)], raise_on_missing_files=True, token=False)
                require(valid(source, size, expected), "MCAP hash: " + key)
                folder = remux(group, key, source, temp)
                require(all(valid(folder / p.name, n, h) for p, n, h in targets_for_clip), "remux mismatch: " + key)
                for p, _, _ in needed:
                    p.parent.mkdir(parents=True, exist_ok=True)
                    with (folder / p.name).open("rb") as old, output(p).open("xb") as new:
                        shutil.copyfileobj(old, new, 1024 * 1024)
        require(all(valid(*item) for item in targets_for_clip), "movie or timeline: " + key)
        total += len(views)
        print("verified", key, len(views), "camera(s)", flush=True)
    require(total == (8 if group == "ego" else 15), "EgoViz count")
    return total


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--download", action="store_true", help="retrieve missing media. Default is local verification only")
    cli.add_argument("--group", choices=["tum", "ego", "storage"], help="retrieve or verify only this subset")
    args = cli.parse_args()
    os.environ.update(HF_HOME=str(output(WORK / "hub")), HF_HUB_DISABLE_TELEMETRY="1",
                      HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_XET_CHUNK_CACHE_SIZE_BYTES="0",
                      HF_HUB_DISABLE_PROGRESS_BARS="1", CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="1")
    total = 0
    for g in ([args.group] if args.group else ["tum", "ego", "storage"]):
        total += get_tum(args.download) if g == "tum" else get_ego(g, args.download)
    print("movie files verified:", total)


if __name__ == "__main__":
    main()
