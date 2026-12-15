"""Check all exports against source frame records and write a per-clip receipt."""
import argparse
from collections import defaultdict, Counter
from hashlib import sha256
from pathlib import Path

from PIL import Image
from frames import checked, digest, lines, load, save


def check(manifest, records, folder):
    by_clip=defaultdict(list)
    src=digest(manifest)
    for f in lines(records):
        if f["sources_sha256"]!=src:
            raise ValueError("Changed sources file")
        by_clip[f["clip_id"]].append(f)
    report={}
    expected=set()
    for clip in load(manifest)["clips"]:
        if clip["kind"]=="video":
            checked(manifest.parent,clip)
        else:
            for photo in clip["photos"]:
                checked(manifest.parent,photo)
        clip_id=clip["clip_id"]
        fs=by_clip.pop(clip_id)
        counts=Counter(k for f in fs for k in f["selected"])
        order=[]
        for i,f in enumerate(fs):
            keys=set(f["selected"])
            if f["number"]!=i or (i and f["t_ms"]<fs[i-1]["t_ms"]):
                raise ValueError(f["frame_id"])
            if ("K3" not in keys or ("K2" in keys)!=("K0" in keys or "K1" in keys)
                    or ("K2" in keys)!=("K4" in keys)):
                raise ValueError(f"Selection mismatch {f['frame_id']}")
            if "K2" in keys:
                order.append(f["k4_order"])
                image=folder/f"{clip_id}_{i:08d}.png"
                expected.add(image.name)
                with Image.open(image) as im:
                    if tuple(f["size"])!=im.size or sha256(im.convert("RGB").tobytes()).hexdigest()!=f["rgb_sha256"]:
                        raise ValueError(f"RGB mismatch {image}")
        if counts["K1"]!=counts["K1_equal"] or sorted(order)!=list(range(len(order))):
            raise ValueError(f"Control count/order mismatch {clip_id}")
        report[clip_id]=dict(counts=dict(counts),first_ms=fs[0]["t_ms"],last_ms=fs[-1]["t_ms"],
                            time_scope=clip.get("time_scope","shared"),decoder=fs[0].get("decoder"))
    if by_clip or expected!={p.name for p in folder.glob("*.png")}:
        raise ValueError("Unexpected files or clips")
    return dict(sources_sha256=src, frames_sha256=digest(records), clips=report,
                total=dict(sum((Counter(x["counts"]) for x in report.values()),Counter())),
                png_rgb_verified=len(expected))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for key in ("manifest","frames","folder","receipt"):
        cli.add_argument(key,type=Path)
    a=cli.parse_args()
    value=check(a.manifest,a.frames,a.folder)
    if a.receipt.exists():
        if load(a.receipt)!=value:
            raise ValueError("Existing receipt differs")
    else:
        save(a.receipt,value)
    print(value["total"])
