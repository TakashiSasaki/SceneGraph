"""Verify sample references by decoding the original video streams on CPU."""
import argparse
from hashlib import sha1, sha256, file_digest
import json
from pathlib import Path
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.path.insert(0, str(SOURCE.parent / ".local/video"))
import av


def rows(name):
    return [json.loads(line) for line in (SOURCE/name).read_bytes().splitlines()]


def read(name):
    return json.loads((SOURCE/name).read_bytes())


def digest(path, algo=sha256):
    with path.open("rb") as f:
        return file_digest(f, algo).hexdigest()


def require(condition, item):
    if not condition:
        raise ValueError(f"Source verification failure at {item}")


def verify():
    names = ["attribution.jsonl", "sources.json", "sample_sources.json", "sample_frames.jsonl", "verification.json"]
    hashes = {n: digest(SOURCE/n) for n in names}
    media, photos = read("sources.json"), read("sample_sources.json")
    for config in (media, photos):
        require(config["split"] == "independent_candidates"
                and config["attribution_sha256"] == hashes["attribution.jsonl"], "split")
    samples = rows("sample_frames.jsonl")
    lookup = {f["frame_id"]: f for f in samples}
    require(len(lookup) == len(samples) == 36, "sample size")
    out, videos = [], []
    for r, movie, group, check in zip(rows("attribution.jsonl"), media["clips"], photos["clips"],
                                       read("verification.json")["videos"], strict=True):
        cid = r["clip_id"]
        path = SOURCE/movie["path"]
        require(cid == movie["clip_id"] == group["clip_id"] == check["clip_id"], cid)
        require(movie["scene_id"] == group["scene_id"] == r["group_id"], cid)
        require(movie["offset_ms"] == group["offset_ms"] == 0, cid)
        require(path.name == r["file"] and path.stat().st_size == r["bytes"] == movie["bytes"]
                and digest(path) == movie["sha256"] == r["sha256"]
                and digest(path, sha1) == r["sha1_archive"], cid)
        selected = {p["source_frame"]: (i, p) for i, p in enumerate(group["photos"])}
        require(len(selected) == len(r["sample_ms"]) == len(group["photos"]), cid)
        clock = sha256()
        prev = -1
        with av.open(str(path)) as container:
            container.streams.video[0].cctx.thread_count = 2
            for n, frame in enumerate(container.decode(video=0)):
                require(frame.pts is not None and frame.time_base and not frame.rotation, (cid, n))
                time = frame.pts * frame.time_base
                if not n:
                    first = time
                ms = round(1000*(time-first))
                require(ms >= prev, (cid, n))
                clock.update(f"{n} {frame.pts} {frame.time_base} {ms}\n".encode())
                if n in selected:
                    i, photo = selected.pop(n)
                    key = f"{cid}:{i:08d}"
                    row = lookup.pop(key)
                    requested = r["sample_ms"][i]
                    require(photo["requested_ms"] == requested and prev < requested <= ms, key)
                    require(photo["time_base"] == str(frame.time_base) and photo["pts"] == frame.pts, key)
                    require(row["number"] == i and row["t_ms"] == photo["relative_ms"] == ms
                            and row["split"] == photos["split"] and row["clip_id"] == cid
                            and row["sources_sha256"] == hashes["sample_sources.json"], key)
                    png = SOURCE/photo["path"]
                    require(digest(png) == photo["sha256"] == row["photo_sha256"], key)
                    rgb = frame.to_ndarray(format="rgb24").tobytes()
                    with Image.open(png) as image:
                        require(image.size == (frame.width, frame.height) == tuple(row["size"])
                                and image.convert("RGB").tobytes() == rgb, key)
                    require(sha256(rgb).hexdigest() == photo["rgb_sha256"] == row["rgb_sha256"], key)
                    out.append(dict(frame_id=key, clip_id=cid, group_id=r["group_id"], source_frame=n,
                                    requested_ms=requested, prior_ms=prev, t_ms=ms, shift_ms=ms-requested,
                                    pts=frame.pts, time_base=str(frame.time_base), size=row["size"],
                                    photo_sha256=photo["sha256"], rgb_sha256=row["rgb_sha256"],
                                    rgb_byte_match=True, first_frame_at_or_after_requested_ms=True))
                prev = ms
        require(not selected and check["frame_count"] == n+1 and check["first"] == str(first)
                and check["pts_sha256"] == clock.hexdigest() and check["last_relative_ms"] == prev, cid)
        videos.append(dict(**check, video_sha256=r["sha256"], verified_samples=len(group["photos"])))
        print(cid, n+1, len(group["photos"]), flush=True)
    require(not lookup and len(videos) == 11, "complete video set")
    require(hashes == {n: digest(SOURCE/n) for n in names}, "source immutability")
    return dict(schema_version=1, code_sha256=digest(Path(__file__)), inputs=hashes, decoder=av.__version__,
                clips=videos, frames=out, samples=len(out), video_frames=sum(v["frame_count"] for v in videos),
                max_shift_ms=max(r["shift_ms"] for r in out), rgb_byte_matches=len(out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = verify()
    data = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
    path = HERE/"audit.json"
    if args.check:
        require(path.read_bytes() == data, "saved audit")
    else:
        with path.open("xb") as stream:
            stream.write(data)
    print(report["samples"], "sampled frames matched", report["max_shift_ms"], "ms max rounding offset")
