"""Build or audit silent, all-intra previews. No search inputs are produced."""
import argparse
from collections import deque
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parents[2] / "nested_media"
LOCAL = HERE / ".local"
INDEX = HERE / "index.jsonl"
TICK = Fraction(1, 1000)
LOWER_MS = {"n01": 0, "n02": 0, "n03": 83363}
CHANGES = "該当コマ前後を抜粋。音声を除き、元の画面サイズで H.264 に再圧縮。同時刻の重複は先頭のみ。"

os.environ.update(CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="1",
                  OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
sys.path.insert(0, str(MEDIA))
from acquire import ROOT, av, Image, original, packed, require, rows, sha
import numpy as np


def windows(src, samples):
    """Decode once. Keep enough for the next window when excerpts overlap."""
    pending = deque(samples)
    buf = deque()
    floor = LOWER_MS[samples[0]["clip_id"]]
    previous = -1
    for number, frame in enumerate(src.decode(video=0)):
        require(frame.pts is not None and not frame.rotation, "invalid source timing")
        now = frame.pts * frame.time_base
        if not number:
            first = now
        relative = (now - first) * 1000
        ms = round(relative)
        require(ms >= previous, "regression within extracted prefix")
        previous = ms
        if relative < floor:
            continue
        while ms >= pending[0]["t_ms"] + 1500:
            sample = pending.popleft()
            require(buf and str(first) == sample["first"], "empty or shifted source")
            yield sample, list(buf), ms
            if not pending:
                return
            while buf and buf[0][1] < pending[0]["t_ms"] - 1500:
                buf.popleft()
        if ms >= pending[0]["t_ms"] - 1500:
            require(frame.format.name == "yuv420p", "source pixel format")
            buf.append((number, ms, frame))
    raise ValueError("unexpected end of source")


def distinct(buf):
    kept, skipped = [], []
    for item in buf:
        if kept and kept[-1][1] == item[1]:
            skipped.append(item[0])
        else:
            kept.append(item)
    return kept, skipped


def anchor(sample, frames):
    pos, = (i for i, (num, _, _) in enumerate(frames) if num == sample["number"])
    num, ms, f = frames[pos]
    name = f'{sample["clip_id"]}_{num:08d}'
    png = MEDIA / ".local/frames" / (name + ".png")
    require(name == sample["id"] and name.replace("_", ":") == sample["frame_id"]
            and png == ROOT / sample["path"] and sha(png) == sample["sha256"], "PNG identity")
    require(ms == sample["t_ms"] and f.pts == sample["pts"]
            and str(f.time_base) == sample["time_base"]
            and float(f.pts * f.time_base - Fraction(sample["first"])) == sample["time_s"],
            "different source frame")
    rgb = f.to_image().tobytes()
    with Image.open(png) as image:
        require(image.size == (sample["width"], sample["height"]) == (f.width, f.height)
                and image.mode == "RGB" and rgb == image.tobytes()
                and sha256(rgb).hexdigest() == sample["rgb_sha256"], "different source pixels")
    return pos


def encode(frames, durations, rate):
    out = BytesIO()
    with av.open(out, "w", format="mp4", options={"video_track_timescale": "1000"}) as mp4:
        stream = mp4.add_stream("libx264", rate=rate)
        cc = stream.codec_context
        initial = frames[0][2]
        cc.width, cc.height, cc.pix_fmt = initial.width, initial.height, "yuv420p"
        cc.thread_count, cc.gop_size, cc.max_b_frames = 1, 1, 0
        cc.time_base = stream.time_base = TICK
        cc.options = {"preset": "veryfast", "crf": "17", "x264-params":
                      "keyint=1:min-keyint=1:scenecut=0:threads=1:lookahead-threads=1"}

        def write(frame):
            for packet in stream.encode(frame):
                require(packet.time_base == TICK and packet.pts == packet.dts, "encoder PTS")
                packet.duration = durations[packet.pts]
                mp4.mux(packet)

        for _, ms, f in frames:
            # Detach from the shared rolling source window before changing timing.
            copy = av.VideoFrame.from_ndarray(f.to_ndarray(), format="yuv420p")
            copy.time_base, copy.pts = TICK, ms - frames[0][1]
            write(copy)
        write(None)
    return out.getvalue()


def audit(data, frames, pos, durations):
    """Check every decoded frame including overlaps against the original YUV planes."""
    src, dst = sha256(), sha256()
    max_error = 0
    with av.open(BytesIO(data)) as mp4:
        require(len(mp4.streams) == len(mp4.streams.video) == 1, "unexpected stream")
        stream = mp4.streams.video[0]
        stream.codec_context.thread_count = 1
        require(stream.codec_context.name == "h264" and stream.time_base == TICK
                and stream.duration == sum(durations.values()), "wrong format or duration")
        for i, ((_, ms, f), decoded) in enumerate(zip(frames, mp4.decode(video=0), strict=True)):
            pts = ms - frames[0][1]
            require(decoded.key_frame and decoded.pict_type == av.video.frame.PictureType.I
                    and decoded.format.name == "yuv420p" and not decoded.rotation
                    and (f.width, f.height) == (decoded.width, decoded.height)
                    and decoded.pts == pts and decoded.duration == durations[pts], "preview alignment")
            x, y = f.to_ndarray(), decoded.to_ndarray()
            src.update(x.tobytes())
            dst.update(y.tobytes())
            error = np.abs(x.astype(np.int16) - y).mean()
            require(error <= 5, "large change in preview YUV values")
            max_error = max(max_error, float(error))
            if i == pos:
                preview_rgb = sha256(decoded.to_image().tobytes()).hexdigest()
    return dict(source_yuv_sha256=src.hexdigest(), preview_yuv_sha256=dst.hexdigest(),
                preview_anchor_rgb_sha256=preview_rgb, max_frame_yuv_mae=round(max_error, 6))


def process(record, sample, buf, end_ms, rate, build, expected):
    frames, skipped = distinct(buf)
    pos = anchor(sample, frames)
    start_ms = frames[0][1]
    offsets = [ms - start_ms for _, ms, _ in frames]
    duration_ms = end_ms - start_ms
    durations = {a: b-a for a, b in zip(offsets, offsets[1:] + [duration_ms])}
    require(min(durations.values()) > 0 and start_ms >= LOWER_MS[record["clip_id"]]
            and sample["video_sha256"] == record["sha256"], "source or interval mismatch")
    path = LOCAL / (sample["id"] + ".mp4")
    require(path.resolve() == path, "unexpected path")
    data = encode(frames, durations, rate) if build else path.read_bytes()
    proof = audit(data, frames, pos, durations)
    url = record["licenseurl"].replace("http:", "https:")
    row = dict(frame_id=sample["frame_id"], id=sample["id"], clip_id=record["clip_id"],
               path=path.relative_to(HERE.parent).as_posix(), start_ms=start_ms,
               source_ms=sample["t_ms"], anchor_ms=offsets[pos], duration_ms=duration_ms,
               sha256=sha256(data).hexdigest(), bytes=len(data), frames=len(frames),
               width=sample["width"], height=sample["height"], anchor_index=pos,
               first_number=frames[0][0], last_number=buf[-1][0], skipped_numbers=skipped,
               source_pts=[f.pts for _, _, f in frames], source_time_base=sample["time_base"],
               output_pts_ms=offsets, source_sha256=record["sha256"], png_sha256=sample["sha256"],
               source_anchor_rgb_sha256=sample["rgb_sha256"], page=record["page"],
               creator=record["creator"], title=record["title"], licenseurl=url,
               license="CC0 1.0" if "/zero/" in url else "CC BY 3.0", changes=CHANGES, **proof)
    if expected is not None:
        require(row == expected[row["id"]], "different preview or source: " + row["id"])
    if build and not path.exists():
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as out:
            out.write(data)
    require(sha(path) == row["sha256"], "changed MP4: " + str(path))
    return row


def main(build):
    proof = json.loads((MEDIA / "verification.json").read_bytes())
    require(av.__version__ == proof["decoder"] == "19.1.0", "unexpected PyAV version")
    for key, name in [("schedule", "sample_frames.jsonl"), ("inputs", "inputs/nested.jsonl"),
                      ("sources", "attribution.jsonl")]:
        require(sha(MEDIA / name) == proof[key], "changed " + name)
    samples = rows(MEDIA / "sample_frames.jsonl")
    require(len(samples) == len({s["id"] for s in samples}) == 30, "sample inventory")
    for a, b in zip(samples, rows(MEDIA / "inputs/nested.jsonl"), strict=True):
        require({k: a[k] for k in b} == b and a["split"] == "development", "input mismatch")
    expected = None
    if INDEX.exists() or not build:
        expected = {r["id"]: r for r in rows(INDEX)}
    output = []
    for record in rows(MEDIA / "attribution.jsonl"):
        # True invokes read-only verification, including metadata, hash and original license.
        path = original(record, check=True)
        group = [s for s in samples if s["clip_id"] == record["clip_id"]]
        with av.open(str(path)) as src:
            stream = src.streams.video[0]
            stream.codec_context.thread_count = 1
            for sample, buf, end_ms in windows(src, group):
                output.append(process(record, sample, buf, end_ms, stream.average_rate, build, expected))
        print(record["clip_id"], len(group), "excerpts", flush=True)
    require([r["id"] for r in output] == [s["id"] for s in samples]
            and {r["clip_id"] for r in output} == set(LOWER_MS)
            and {p.stem for p in LOCAL.glob("*.mp4")} == {s["id"] for s in samples}, "inventory")
    manifest = b"".join(packed(r) for r in output)
    if build and not INDEX.exists():
        with INDEX.open("xb") as f:
            f.write(manifest)
    require(INDEX.read_bytes() == manifest, "different index")
    print("verified", len(output), "MP4 files,", sum(r["frames"] for r in output),
          "keyframes,", sum(r["bytes"] for r in output), "bytes, index", sha(INDEX))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["build", "verify"])
    main(parser.parse_args().mode == "build")
