"""Geometry oracle. Strip all strings before leaving the reference preparation step."""
import argparse
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parent / "books_media"
ROOT = HERE.parents[2]
ANGLES = (0,90,180,270)
SHIFTS = {f"{axis}{pct}": (dx*pct/100,dy*pct/100) for pct in (10,25,50)
          for axis,dx,dy in (("left",-1,0),("right",1,0),("up",0,-1),("down",0,1))}
EXTRAS = ("raw1x","margin10","line","mixed","char","digits")


def need(test, msg):
    if not test:
        raise ValueError(msg)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pack(data):
    return (json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()


def rows(path):
    return [json.loads(s) for s in path.read_bytes().splitlines()]


def save(path, data, create):
    if create and not path.exists():
        with path.open("xb") as f:
            f.write(data)
    need(path.read_bytes() == data, "changed " + path.name)


def orientation(points):
    x,y,u,v = points[:4]
    need(math.hypot(v-y,u-x) > 0, "missing text direction")
    return 90 * (math.floor(math.atan2(v-y,u-x)*2/math.pi + .5) % 4)


def coords(box, size, shift=(0,0), margin=0):
    x,y,w,h = box
    x += shift[0]*w
    y += shift[1]*h
    left,top = math.floor(x-margin*w), math.floor(y-margin*h)
    right,bottom = math.ceil(x+(1+margin)*w), math.ceil(y+(1+margin)*h)
    clipped = [max(0,left),max(0,top),min(size[0],right),min(size[1],bottom)]
    need(clipped[0] < clipped[2] and clipped[1] < clipped[3], "empty crop")
    return clipped, clipped != [left,top,right,bottom]


def conditions(record):
    for theta in ANGLES:
        yield f"center{theta}", theta
    for name in SHIFTS:
        yield name, record["angle"]
    if record["extra"]:
        for name in EXTRAS:
            yield name, record["angle"]


def plan():
    pics = rows(MEDIA / "inputs.jsonl")
    images = {p["id"]:p for p in pics}
    mapping = {x["openimages_id"]:x["id"] for x in rows(MEDIA / "credits.jsonl")}
    extra = {x["ann_id"] for x in json.loads((MEDIA / "selection.json").read_bytes())}
    positions = []
    for a in rows(MEDIA / "words.jsonl"):
        if a["utf8_string"] == ".":
            continue
        image = mapping[a["image_id"]]
        need(a["id"].startswith(a["image_id"]+"_"), "source id mismatch")
        pts = a["points"]
        xs, ys = pts[::2], pts[1::2]
        expected = [min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)]
        need(max(abs(x-t) for x,t in zip(expected,a["bbox"],strict=True))<1e-6, "wrong box")
        pos = dict(ann_id=a["id"],image=image,box=a["bbox"],angle=orientation(pts),extra=a["id"] in extra)
        for name,theta in conditions(pos):
            coords(pos["box"],images[image]["size"],SHIFTS.get(name,(0,0)),.1 if name=="margin10" else 0)
        positions.append(pos)
    need(len(images)==8 and len(positions)==len({p["ann_id"] for p in positions})==567 and
         sum(p["extra"] for p in positions)==24,"unexpected labels")
    return dict(positions=positions, angles=ANGLES, shifts=SHIFTS, extras=EXTRAS,
                reference={n:sha(MEDIA/n) for n in ("inputs.jsonl","words.jsonl","selection.json","credits.jsonl")},
                design=sha(__file__))


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    result=plan()
    save(HERE/"geometry.json",pack(result),cli.parse_args().save)
    print(len(result["positions"]), "word boxes,",sum(len(list(conditions(r))) for r in result["positions"]), "OCR calls")
