"""Verify the five published RGB frames. Optionally compare the original n02 recording."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

EXP = Path(__file__).resolve().parents[1] / "experiments/016"
INDEX = EXP / "nested_video/index"
TIMES = (148000, 217000, 375000, 379000, 422000)


def check(value, message):
    if not value:
        raise ValueError(message)


def digest(body):
    return sha256(body).hexdigest()


def verify(movie=None):
    source, = (row for row in map(json.loads, (EXP / "nested_media/attribution.jsonl").read_bytes().splitlines())
               if row["clip_id"] == "n02")
    anchor = json.loads((INDEX / "complete.json").read_bytes())
    content = (INDEX / "frames.json.gz").read_bytes()
    check(digest(content) == anchor["files"]["frames.json.gz"], "changed timeline")
    timeline = json.loads(gzip.decompress(content))
    rows = [r for r in timeline if r["clip_id"] == "n02" and r["target_ms"] in TIMES]
    check(len(timeline) == anchor["count"] == 1353 and tuple(r["t_ms"] for r in rows) == TIMES, "timeline")
    for row in rows:
        path = EXP / "nested_cues/frames" / (str(row["t_ms"]) + ".png")
        check(row["key"] == digest(f"{source['sha256']}|{row['number']}".encode()), "video source")
        with Image.open(path) as image:
            check(image.size == (row["width"], row["height"]) and image.mode == "RGB" and
                  image.format == "PNG" and digest(image.tobytes()) == row["rgb_sha256"], str(path))
    print("Verified RGB and recording IDs", len(rows))
    if movie is None:
        return
    import av
    check(movie.stat().st_size == source["bytes"] and digest(movie.read_bytes()) == source["sha256"],
          "original recording changed")
    wanted = {r["number"]: r for r in rows}
    high = -1
    with av.open(str(movie)) as data:
        data.streams.video[0].codec_context.thread_count = 2
        for i, frame in enumerate(data.decode(video=0)):
            when = frame.pts * frame.time_base
            if not i:
                begin = when
            ms = round(1000 * (when - begin))
            if i in wanted:
                r = wanted.pop(i)
                check(high == r["prev_max_ms"] < r["target_ms"] <= ms == r["t_ms"]
                      and r["pts"] == frame.pts and r["time_base"] == str(frame.time_base)
                      and (frame.width, frame.height) == (r["width"], r["height"])
                      and digest(frame.to_ndarray(format="rgb24").tobytes()) == r["rgb_sha256"],
                      "recording differs at " + str(i))
                if not wanted:
                    break
            high = max(high, ms)
    check(not wanted, "incomplete recording")
    print("Replayed all five frames from source", source["sha256"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--movie", type=Path)
    verify(cli.parse_args().movie)
