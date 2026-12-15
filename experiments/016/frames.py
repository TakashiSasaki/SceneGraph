"""Decode in presentation order. Construct the K0-K4 frame manifest without labels."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / ".local/video"))


def digest(path):
    h = sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def lines(path):
    with Path(path).open(encoding="utf-8-sig") as source:
        for line in source:
            if line.strip():
                yield json.loads(line)


def save(path, value, many=False):
    path = Path(path)
    if path.exists():
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("x", encoding="utf8", newline="\n") as out:
        for obj in value if many else [value]:
            json.dump(obj, out, ensure_ascii=False, sort_keys=True, allow_nan=False)
            out.write("\n")
    tmp.rename(path)


def checked(root, ref):
    path = (root / ref["path"]).resolve()
    if digest(path) != ref["sha256"]:
        raise ValueError(f"Source hash mismatch: {path}")
    return path


def decode(root, clip, through=None):
    """Times are integer milliseconds from a shared recording epoch, PTS is retained."""
    base = clip["offset_ms"]
    if through is not None and base > through:
        return
    if clip["kind"] == "photos":
        for i, item in enumerate(clip["photos"]):
            t = item["relative_ms"] + base
            if through is not None and t > through:
                break
            with Image.open(checked(root, item)) as im:
                image = ImageOps.exif_transpose(im).convert("RGB")
                yield i, t, image, dict(photo_sha256=item["sha256"],
                                       exif_orientation=im.getexif().get(274))
        return
    if clip["kind"] != "video":
        raise ValueError(clip["kind"])
    import av
    with av.open(str(checked(root, clip))) as stream:
        for i, frame in enumerate(stream.decode(video=0)):
            if frame.pts is None or frame.time_base is None:
                raise ValueError("Missing PTS/time base. Supply timestamps before selection.")
            ts = frame.pts * frame.time_base
            if i == 0:
                start = ts
            t = base + round(1000 * (ts - start))
            if through is not None and t > through:
                break
            angle = clip.get("rotate_ccw", frame.rotation)
            if angle % 90:
                raise ValueError("Rotation must be a multiple of 90 degrees")
            image = frame.to_image().rotate(angle, expand=True)
            yield i, t, image, dict(pts=frame.pts, time_base=str(frame.time_base),
                                    rotation_ccw=angle, video_sha256=clip["sha256"],
                                    decoder="PyAV " + av.__version__)


def analyze(root, clip, through):
    prev = None
    rows = []
    for i, t, image, meta in decode(root, clip, through):
        if rows and t < rows[-1]["t_ms"]:
            raise ValueError("Timestamps must be nondecreasing within each clip")
        size = tuple(round(x * 160 / min(image.size)) for x in image.size)
        gray = np.asarray(image.convert("L").resize(size, Image.Resampling.BILINEAR), np.float32)
        delta = None if prev is None or prev.shape != gray.shape else float(np.abs(gray - prev).mean())
        lap = (gray[1:-1, :-2] + gray[1:-1, 2:] + gray[:-2, 1:-1] +
               gray[2:, 1:-1] - 4 * gray[1:-1, 1:-1])
        prev = gray
        rows.append(dict(frame_id=f"{clip['clip_id']}:{i:08d}", number=i, t_ms=t,
                         size=image.size, rgb_sha256=sha256(image.tobytes()).hexdigest(),
                         difference=delta, sharpness=float(lap.var()), **meta,
                         **{k: clip[k] for k in ("scene_id","session_id","camera_id","clip_id")}))
    return rows


def select(rows, clip, triggers):
    if not rows:
        return
    times = [x["t_ms"] for x in rows]
    n = len(rows)
    photos = clip["kind"] == "photos"
    if photos:
        baseline = set(range(0, n, 5))
    else:
        baseline = {i for i, t in enumerate(times)
                    if i == 0 or (t-times[0])//1000 != (times[i-1]-times[0])//1000}
    changed = sorted((i for i, x in enumerate(rows) if x["difference"]),
                     key=lambda i: (-rows[i]["difference"], i))[:math.ceil((n-1)/10)]
    anchors = set(changed) | {0, n-1}
    for cut in clip.get("cuts", []):
        if 0 < cut < n:
            anchors.update([cut-1, cut])
    for i in range(1, n):
        if rows[i]["difference"] is None:
            anchors.update([i-1, i])
    if photos:
        key = {j for i in anchors for j in range(max(0,i-2), min(n,i+3))}
    else:
        bins = defaultdict(list)
        ts = np.array(times)
        centers = ts[sorted(anchors)]
        nearest = np.searchsorted(centers, ts)
        for i, pos in enumerate(nearest):
            if min(abs(t - times[i]) for t in centers[max(pos-1,0):pos+1]) <= 1000:
                bins[(times[i]-times[0])//250].append(i)
        key = {max(group, key=lambda i: rows[i]["sharpness"]) for group in bins.values()}
        # Keep actual first/last frames and each side of an explicit cut, too.
        key.update(anchors.difference(changed))
        key.update([0,n-1])
        for cut in clip.get("cuts", []):
            if 0 < cut < n:
                key.update([cut-1,cut])
    common = key | baseline
    equal = set(np.linspace(0, n-1, len(key)).round().astype(int))
    shuffled = sorted(common, key=lambda i: sha256(rows[i]["frame_id"].encode()).digest())
    order = {i: j for j, i in enumerate(shuffled)}
    extra = set()
    for i, entry in enumerate(rows):
        if entry["frame_id"] in triggers:
            if i not in common:
                raise ValueError("K2 additions must be triggered by a common K2 frame")
            extra.update(range(max(0,i-2),min(i+3,n)) if photos else
                         (j for j,t in enumerate(times) if abs(t-times[i]) <= 1000))
    middle = (times[0]+times[-1])/2
    for i, entry in enumerate(rows):
        t = times[i]
        window = (photos or t < times[0]+10000 or t > times[-1]-10000 or
                  abs(t-middle) <= 5000 or any(a <= t <= b for a,b in clip.get("windows_ms",[])))
        flags = {"K0":i in baseline, "K1":i in key, "K1_equal":i in equal,
                 "K2":i in common, "K2_extra":i in extra-common, "K3":True,
                 "K3_window":window, "K2_window":window and i in common, "K4":i in common}
        entry.update(selected=[k for k,v in flags.items() if v], k4_order=order.get(i),
                     anchor=i in anchors, change_top10=i in changed,
                     trigger=triggers.get(entry["frame_id"]))


def catalog(manifest, through=None, triggers=None):
    config = load(manifest)
    source_hash = digest(manifest)
    seen = set()
    pending = set(triggers or {})
    for clip in config["clips"]:
        cid = clip["clip_id"]
        if cid in seen or not re.fullmatch(r"[a-zA-Z0-9_-]+", cid):
            raise ValueError(f"Invalid or duplicate clip_id {cid}")
        seen.add(cid)
        if clip["kind"] == "photos":
            times = [x["relative_ms"] for x in clip["photos"]]
            if not times or times != sorted(times) or times[0] < 0:
                raise ValueError("Empty photo series or invalid timestamps")
        rows = analyze(manifest.parent, clip, through)
        if not rows and through is None:
            raise ValueError(f"No readable frames in {cid}")
        select(rows, clip, triggers or {})
        for entry in rows:
            pending.discard(entry["frame_id"])
            entry.update(split=config["split"], through_ms=through,
                         time_scope=clip.get("time_scope","shared"), sources_sha256=source_hash)
            yield entry
    if pending:
        raise ValueError(f"Unknown trigger(s) {sorted(pending)}")


def replay(manifest, frames, ids, out=None):
    """Verify requested evidence by decoding original media, never from cached crops."""
    selected = {r["frame_id"]:r for r in frames if r["frame_id"] in ids}
    manifest_hash = digest(manifest)
    seen = set()
    if out is not None:
        out.mkdir(parents=True, exist_ok=True)
    for clip in load(manifest)["clips"]:
        needed = {k for k,r in selected.items() if r["clip_id"] == clip["clip_id"]}
        if not needed:
            continue
        for i,t,im,meta in decode(manifest.parent, clip, max(selected[k]["t_ms"] for k in needed)):
            key = f"{clip['clip_id']}:{i:08d}"
            if key not in needed:
                continue
            ref = selected[key]
            if (ref["sources_sha256"] != manifest_hash or ref["t_ms"] != t or
                ref["rgb_sha256"] != sha256(im.tobytes()).hexdigest() or
                tuple(ref["size"]) != im.size or any(ref[k] != v for k,v in meta.items())):
                raise ValueError(f"Cannot reproduce evidence {key}")
            if out is not None:
                dst = out / f"{clip['clip_id']}_{i:08d}.png"
                with dst.open("xb") as fp:
                    im.save(fp, format="PNG")
            seen.add(key)
    if seen != set(ids):
        raise ValueError(f"Missing frame(s): {set(ids)-seen}")
    return len(seen)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sources", type=Path)
    parser.add_argument("frames", type=Path)
    parser.add_argument("--through-ms", type=int)
    parser.add_argument("--triggers", type=Path)
    parser.add_argument("--export", type=Path)
    parser.add_argument("--condition", default="K2")
    args = parser.parse_args()
    save(args.frames, catalog(args.sources, args.through_ms,
                              load(args.triggers) if args.triggers else None), many=True)
    if args.export:
        ids = {r["frame_id"] for r in lines(args.frames) if args.condition in r["selected"]}
        print("Exported frames", replay(args.sources, lines(args.frames), ids, args.export))
