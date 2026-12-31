"""Compute planned crop payload sizes without a GPU or writing pictures. Needs original K2 PNG files."""
import argparse
import collections
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import time

from local_plan import PLANS, load
from capture import HERE, RECORDS, ROOT, require, sha


def measure(n):
    start=time.perf_counter()
    sys.path.insert(0,str(ROOT/"experiments/015"))
    import detector_extras as dx
    from PIL import Image, __version__ as pillow
    group=RECORDS/PLANS[n]
    man=json.loads(load(group,"manifest.json"))
    cfg=man["config"]
    require(sha(Path(dx.__file__).read_bytes())==cfg["code"]["detector_extras.py"],"crop algorithm changed")
    plans=load(group,"requests.jsonl")
    require(sha(plans)==cfg["requests_sha256"],"different groups")
    jobs=collections.defaultdict(list)
    for row in map(json.loads,plans.splitlines()):
        if row["condition"].endswith("-local") and not row["missing"]:
            jobs[row["unit_id"]].extend(tuple(g["rect"]) for g in row["groups"])
    counts=collections.Counter()
    digest=hashlib.sha256()
    for f in cfg["sources"]:
        boxes=jobs[f["id"]]
        if not boxes:continue
        path=(ROOT/f["path"]).resolve()
        require(path.is_relative_to(ROOT),"not a local source")
        png=path.read_bytes()
        require(sha(png)==f["sha256"],"different PNG")
        img=Image.open(io.BytesIO(png)).convert("RGB")
        seen={}
        for rect in boxes:
            if rect==(0,0,*img.size):
                counts["fallback"]+=1
                continue
            if rect not in seen:
                jpg=dx._region(img,rect)
                seen[rect]=sha(jpg),len(jpg)
                counts["unique_rectangles"]+=1
            h,size=seen[rect]
            digest.update(str((f["id"],rect,h,size)).encode("ascii"))
            counts.update(crops=1,jpeg_bytes=size)
    require(counts["crops"]+counts["fallback"]==sum(x["groups"] for x in cfg["stats"].values()),
            "changed initial count")
    return dict(number=n,config=man["config_sha256"],pillow=pillow,**dict(counts),
                plan_digest=digest.hexdigest(),elapsed_s=round(time.perf_counter()-start,3))


def check(rows,summary=None):
    from local_plan import table
    if summary is None:summary=table()
    require([int(r["number"]) for r in rows]==list(PLANS),"expected all three runs")
    for r in rows:
        n=int(r["number"])
        ref=[v for v in summary if v["number"]==n]
        config=json.loads(load(RECORDS/PLANS[n],"manifest.json"))["config_sha256"]
        require(r["config"]==config and int(r["crops"])==sum(x["cropped"] for x in ref)
                and int(r["fallback"])==sum(x["same_rectangle"] for x in ref)
                and 0<int(r["unique_rectangles"])<=int(r["crops"]) and
                0<int(r["jpeg_bytes"]) and float(r["elapsed_s"])>0 and r["pillow"]
                and re.fullmatch("[0-9a-f]{64}",r["plan_digest"]),"crop measurement")


def recorded(summary=None):
    with (HERE/"paired/local-storage.tsv").open(encoding="utf8") as f:
        check(list(csv.DictReader(f,delimiter="\t")),summary)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--compute",action="store_true",help="requires local K2 images and the experiment 016 environment")
    cli.add_argument("--save",type=Path,help="save a new measured TSV without overwriting an existing record")
    a=cli.parse_args()
    ref=HERE/"paired/local-storage.tsv"
    if a.compute:
        rows=[]
        for n in PLANS:
            rows.append(measure(n))
            print(rows[-1],flush=True)
        check(rows)
        if a.save:
            with a.save.open("x",encoding="utf8",newline="") as f:
                writer=csv.DictWriter(f,list(rows[0]),delimiter="\t",lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
        else:
            with ref.open(encoding="utf8") as f:matched=list(csv.DictReader(f,delimiter="\t"))
            require(len(matched)==len(rows) and all(str(x[k])==y[k] for x,y in zip(rows,matched,strict=True)
                    for k in x if k!="elapsed_s"),"local JPEGs differ")
    else:
        if a.save:cli.error("--save needs --compute")
        recorded()
        print("verified local JPEG plan counts and configuration identities")
