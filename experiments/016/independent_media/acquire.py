"""Fetch and check held-out source candidates. No labels or model calls."""
import argparse
from hashlib import sha1, sha256
from html import escape
import io
import json
import os
from pathlib import Path
import sys
from urllib.parse import quote

import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import frames
import av

MEDIA = HERE.parents[2] / ".local/data/independent016"
MAX_BYTES = 1_000_000_000
SCOPE = "relative to this source file only; editing and gaps possible"
LOCK = HERE / "attribution.jsonl"
HEADERS = {"User-Agent": "SceneGraphVideoSample/1.0 (storage research; Python requests)"}


def size():
    return sum(p.stat().st_size for p in MEDIA.rglob("*") if p.is_file())


def put(path, raw, check):
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("Artifact differs from locked version: " + str(path))
    elif check:
        raise FileNotFoundError(path)
    else:
        if path.is_relative_to(MEDIA) and size()+len(raw) > MAX_BYTES:
            raise ValueError("Local media limit")
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as out:
            out.write(raw)


def persist(name, data, check, many=False):
    content = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True, allow_nan=False)+"\n"
                      for row in (data if many else [data]))
    put(HERE/name, content.encode(), check)


def source(record, check):
    path = MEDIA/record["file"]
    if path.resolve().parent != MEDIA or path.name != record["file"]:
        raise ValueError("Invalid source path")
    origin = "https://archive.org/download/"+record["item"]+"/"+quote(record["filename"])
    if origin != record["url"]:
        raise ValueError("Invalid source URL")
    if not path.exists() and not check:
        if size()+record["bytes"] > MAX_BYTES:
            raise ValueError("Source would exceed media limit")
        buf = bytearray()
        with requests.get(origin, timeout=90, headers=HEADERS, stream=True) as response:
            response.raise_for_status()
            for chunk in response.iter_content(1 << 18):
                buf.extend(chunk)
                if len(buf) > record["bytes"]:
                    raise ValueError("Source changed: " + record["item"])
        if (len(buf) != record["bytes"] or sha256(buf).hexdigest() != record["sha256"]
                or sha1(buf).hexdigest() != record["sha1_archive"]):
            raise ValueError("Unverified source: " + record["item"])
        put(path, buf, check)
    if (path.stat().st_size != record["bytes"] or frames.digest(path) != record["sha256"]
            or sha1(path.read_bytes()).hexdigest() != record["sha1_archive"]):
        raise ValueError("Local checksum mismatch: " + record["clip_id"])
    return path


def relative(path):
    return os.path.relpath(path, HERE).replace("\\", "/")


def extract(record, path, check, seen):
    pending = record["sample_ms"].copy()
    samples = []
    pts_hash = sha256()
    previous = -1
    first = None
    with av.open(str(path)) as container:
        container.streams.video[0].cctx.thread_count = 2
        for number, frame in enumerate(container.decode(video=0)):
            if frame.pts is None or not frame.time_base or frame.rotation:
                raise ValueError("Missing timestamp or unexpected rotation")
            moment = frame.pts*frame.time_base
            if first is None:
                first = moment
            t = round((moment-first)*1000)
            if t < previous:
                raise ValueError(f"Non-monotonic clock at {path}, frame {number}")
            previous = t
            pts_hash.update(f"{number} {frame.pts} {frame.time_base} {t}\n".encode())
            if not pending or t < pending[0]:
                continue
            img = frame.to_image()
            if img.size != (record["width"], record["height"]):
                raise ValueError("Unexpected frame size")
            rgb = sha256(img.tobytes()).hexdigest()
            if rgb in seen:
                raise ValueError(f"Repeated RGB frame {path} at {t} ms")
            seen.add(rgb)
            output = io.BytesIO()
            img.save(output, format="PNG", compress_level=4)
            fname = MEDIA / "samples" / f'{record["clip_id"]}_{number:08d}.png'
            put(fname, output.getvalue(), check)
            samples.append(dict(path=relative(fname), sha256=frames.digest(fname), rgb_sha256=rgb,
                                relative_ms=t, requested_ms=pending.pop(0), source_frame=number,
                                pts=frame.pts, time_base=str(frame.time_base)))
    if pending or abs(record["duration_ms"]-previous) > 1000:
        raise ValueError(f"Missing frames at {path} through {previous} ms")
    return samples, dict(clip_id=record["clip_id"], frame_count=number+1, first=str(first),
                         last_relative_ms=previous, pts_sha256=pts_hash.hexdigest())


def development():
    media, rgb, sources = set(), set(), []
    for name in ("tum_frames.jsonl", "ego_frames.jsonl", "public_media/still_frames.jsonl"):
        manifest = HERE.parent / name
        clips, count = set(), 0
        for f in frames.lines(manifest):
            clips.add(f["clip_id"])
            rgb.add(f["rgb_sha256"])
            media.add(f.get("video_sha256") or f["photo_sha256"])
            count += 1
        sources.append(dict(file=name, sha256=frames.digest(manifest), clips=len(clips), frames=count))
    return media, rgb, sources


def gallery(records, clips, sparse):
    doc = ["""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>016 公開映像の点検</title><style>
body{font:16px/1.55 system-ui;background:#f5f6f8;color:#1b2636;margin:2rem auto;max-width:1200px;padding:0 1rem}
a{color:#174f70}article{padding:1rem;background:white;border:1px solid #ddd;margin:1rem 0}
h2{font-size:1.1rem;margin:0}.shots{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.shots a{flex:1 1 208px;font-variant-numeric:tabular-nums}
img{display:block;width:100%;aspect-ratio:16/10;object-fit:contain;background:#161c29}</style>
<h1>016 公開映像の点検</h1>
<p>画像を開くと元解像度のPNGを表示。時刻は各動画の先頭基準。別の動画と時間は共有しない。
同じグループはまとめて扱う。各画像は下記の出典映像からRGBで抜き出した。
掲載順は撮影日時の順を保証しない。<a href="README.md">対象と制約</a></p>"""]
    for r, clip, group in zip(records, clips, sparse, strict=True):
        lic = escape(r["license_url"])
        doc.append(f'<article><h2>{r["group_id"]} / {r["clip_id"]}　'
                   f'<a href="{escape(r["item_url"])}">{escape(r["title"])}</a></h2>'
                   f'{escape(r["creator"])} ｜ <a href="{lic}">{lic}</a> ｜ '
                   f'<a href="{escape(clip["path"])}">保存した動画</a><div class="shots">')
        for shot in group["photos"]:
            path = escape(shot["path"])
            doc.append(f'<a href="{path}"><img loading="lazy" alt="{r["clip_id"]}" src="{path}">'
                       f'{shot["relative_ms"]/1000:.3f} 秒　#{shot["source_frame"]}</a>')
        doc.append("</div></article>")
    return ("\n".join(doc)+"\n</html>\n").encode()


def run(check):
    records = list(frames.lines(LOCK))
    if size() > MAX_BYTES or sum(r["bytes"] for r in records) > MAX_BYTES:
        raise ValueError("Local media limit")
    seen_media, seen_rgb, dev = development()
    clips, sparse, clocks = [], [], []
    for r in records:
        if r["sha256"] in seen_media:
            raise ValueError("Already used media file: " + r["file"])
        seen_media.add(r["sha256"])
        path = source(r, check)
        cid = r["clip_id"]
        fields = dict(clip_id=cid, scene_id=r["group_id"], session_id=cid, camera_id="unknown",
                      offset_ms=0, time_scope=SCOPE)
        photos, clock = extract(r, path, check, seen_rgb)
        clips.append(dict(**fields, kind="video", path=relative(path),
                          sha256=r["sha256"], bytes=r["bytes"]))
        sparse.append(dict(**fields, kind="photos", photos=photos))
        clocks.append(clock)
        print(cid, clock["frame_count"], "frames,", len(photos), "samples", flush=True)
    header = dict(split="independent_candidates", attribution="attribution.jsonl",
                  attribution_sha256=frames.digest(LOCK))
    persist("sources.json", dict(**header, clips=clips), check)
    persist("sample_sources.json", dict(**header, clips=sparse), check)
    # This is an alternative representation of the same clips, never concatenate.
    rows = list(frames.catalog(HERE/"sample_sources.json"))
    expected = [p["rgb_sha256"] for clip in sparse for p in clip["photos"]]
    if expected != [row["rgb_sha256"] for row in rows]:
        raise ValueError("Sample RGB replay mismatch")
    persist("sample_frames.jsonl", rows, check, many=True)
    put(HERE/"gallery.html", gallery(records, clips, sparse), check)
    persist("verification.json", dict(decoder="PyAV "+av.__version__, videos=clocks,
            source_bytes=sum(r["bytes"] for r in records),
            samples=len(rows), sample_bytes=sum((HERE/p["path"]).stat().st_size for c in sparse for p in c["photos"]),
            reference_manifests=dev, exact_file_duplicates=0, exact_sample_rgb_duplicates=0,
            full_video_rgb_overlap_checked=False, physical_independence_verified=False), check)
    print(len(clips), "sources,", len(rows), "samples,", size(), "local bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify existing files offline, with no writes")
    run(parser.parse_args().check)
