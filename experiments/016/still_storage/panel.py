"""Select development images from acquisition metadata only. Never use scores to select images."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
import sys

from PIL import Image, ImageOps

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP))
import render_input, render_rest
from recognition import ROOT, sha, packed, digest, stream_rows

# Two different source photographs, then configuration A at the initial establishing shot.
CASES = [
    ("shelf", ("public","560df95288a192ac"), ("public","18853abb4c860a27")),
    ("crowded", ("wisdom","be33c9c2b6ad1e3d1"), ("armbench","b8fe4bde3c19c06c2")),
    ("room", ("public","2ebea253f54ba55f"), ("public","56e803d5e8c580e0")),
    ("desk", ("public","b7640a870db80373"), ("public","6261fb5e6bc208be")),
    ("books", ("books","bc360b6f437"), ("books","b1629e82d64")),
    ("warehouse", ("rack","rack01"), ("rack","rack03")),
    ("boxes", ("public","6be461921a2b69f1"), ("public","wm72563072")),
    ("nested", ("public","wm79893511"), ("public","wm106783997")),
]
CREDITS = {"public":"public_media/ATTRIBUTION.md","books":"books_media/credits.jsonl",
           "wisdom":"bin_media/README.md","armbench":"bin_media/README.md",
           "rack":"rack_media/credits.jsonl","render":"render3d/README.md"}


def require(x, detail):
    if not x:
        raise ValueError(detail)


def save_or_check(path, data, save):
    if save and not path.exists():
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open("xb") as f:
            f.write(data)
    require(path.read_bytes()==data,"different file "+str(path))


def index(rel):
    return {r["id"]:r for r in stream_rows(EXP/(rel+".jsonl"))}


def fingerprints(path):
    with Image.open(path) as im:
        require(im.getexif().get(274,1)==1,"orientation "+str(path))
        rgb = ImageOps.exif_transpose(im).convert("RGB")
        data = rgb.convert("L").resize((9,8),Image.Resampling.LANCZOS).tobytes()
        dh = sum((data[i]<data[i+1])<<i for i in range(72) if i%9!=8)
        return list(rgb.size),digest(rgb.tobytes()),dh


def make():
    registry = {"public":{i[6:-9]:r for i,r in index("inputs/public").items()},
                "books":index("books_media/inputs"),"rack":index("rack_media/inputs"),
                "render":{r["id"]:r for r in render_input.sources("pilot")+render_rest.inputs()},
                **{k:index("bin_media/inputs/"+k) for k in ("wisdom","armbench")}}
    credits = {k:index(f"{k}_media/credits") for k in ("books","rack")}
    assets = index("public_media/assets")
    forbidden = index("../015/dataset/images")
    no_sha = {x["sha256"] for x in forbidden.values()}
    hashes = {}
    meta,inputs = [],[]
    for num,(scene,*pair) in enumerate(CASES):
        for origin,uid in pair+[("render",f"r{1+3*num:02}_00000000")]:
            r = registry[origin][uid]
            prefix = EXP/"books_media" if origin=="books" else ROOT
            path = (prefix/r["path"]).resolve()
            require(path.is_relative_to(ROOT) and sha(path)==r["sha256"],"source bytes "+uid)
            orig = credits["books"][uid]["openimages_id"] if origin=="books" else uid
            require(orig not in forbidden and r["sha256"] not in no_sha,"015 overlap")
            if origin=="public":
                require(assets[uid]["sha256"]==r["sha256"],"credit mismatch")
            key = "p%02d"%(len(inputs)+1)
            size,rgb,dh = fingerprints(path)
            hashes[key] = dh
            group = (assets[uid]["author"] if origin=="public" else
                     credits[origin][uid]["capture_directory"] if origin=="rack" else
                     credits[origin][uid]["author"] if origin=="books" else
                     r["clip_id"])
            item = dict(id=key,path=path.relative_to(ROOT).as_posix(),sha256=r["sha256"])
            inputs.append(item)
            meta.append(dict(id=key,scene=scene,medium="synthetic" if origin=="render" else "real",
                             origin=origin,source=r["id"],asset=orig,group=group,
                             credits=CREDITS[origin],size=size,rgb=rgb,dhash=hex(dh)))
    require(len(inputs)==len(set(x["sha256"] for x in inputs))==len(set(x["rgb"] for x in meta))==24,
            "duplicate bytes or pixels")
    require(len(set(x["group"] for x in meta))==24 and
            Counter(x["scene"] for x in meta)=={k:3 for k,*_ in CASES},"source groups")
    closest = min(((hashes[a]^hashes[b]).bit_count(),a,b) for a,b in combinations(hashes,2))
    require(closest[0]>5,"inspect possible near duplicate "+str(closest))
    return inputs,meta,dict(count=len(inputs),real=16,synthetic=8,closest=list(closest),
                            excluded_015=len(forbidden),selection=sha(Path(__file__)),
                            inputs=digest(inputs),metadata=digest(meta))


def main(save):
    inputs,meta,report = make()
    for f,arr in [("inputs",inputs),("catalog",meta)]:
        save_or_check(HERE/"panel"/(f+".jsonl"),b"".join(packed(r)+b"\n" for r in arr),save)
    save_or_check(HERE/"panel/selection.json",packed(report)+b"\n",save)
    print(report)


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save",action="store_true")
    main(ap.parse_args().save)
