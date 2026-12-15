"""Select committed detector rows only. No model creation, generated descriptions or answer tables."""
import argparse
import gzip
import json
import math
import os
from pathlib import Path
import sys
import time

os.environ.update(OMP_THREAD_LIMIT="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",
                  CUDA_VISIBLE_DEVICES="")
HERE=Path(__file__).resolve().parent
EXP=HERE.parent
sys.path.insert(0,str(EXP))
import book_regions as regions
import book_crops as legacy
from book_regions import MEDIA, ROOT, packed, digest, sha, read, require, rows

PRIOR=EXP/".local/book-regions-v1"
CROPS=EXP/".local/book-crops-v2"
ITEMS=("book","book spine","magazine","dvd case","cd case")
ANGLES=(0,90,270)
SCALE=3
RAW=HERE/"raw"


def keep(path, data, create):
    if create and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    require(path.is_file() and path.read_bytes()==data,"changed or missing "+str(path))


def zipdata(path, data, create):
    if create and not path.exists():
        keep(path,gzip.compress(data,mtime=0),True)
    require(path.exists() and gzip.decompress(path.read_bytes())==data,"invalid "+str(path))


def unzip(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def detector_group(group,condition):
    # frames uses records.Archive, verifies each D request / export, and rejects a changing snapshot.
    for attempt in range(5):
        try:
            return regions.frames(group,condition)
        except (ValueError,OSError,json.JSONDecodeError) as err:
            if attempt==4 or not any(s in str(err) for s in ("source run changed","unfinished","Permission denied")):
                raise
            time.sleep(1+attempt)


def captures():
    groups={g+"/"+c:detector_group(g,c) for g in regions.GROUPS for c in regions.TRIALS}
    require(digest(groups)==read(PRIOR/"complete.json")["reference"],"fixed detector nodes differ from book_regions")
    require(sum(len(x["nodes"]) for x in groups["single/R2-low"].values())==465 and
            sum(len(x["nodes"]) for x in groups["common/R2-D"].values())==111,"incorrect D inputs")
    return groups


def rect(box, size, margin):
    x,y,r,b=box
    w,h=size
    require(0<=x<r<=1 and 0<=y<b<=1,"bad box")
    a,c=(r-x)*margin,(b-y)*margin
    return [max(0,math.floor((x-a)*w)),max(0,math.floor((y-c)*h)),
            min(w,math.ceil((r+a)*w)),min(h,math.ceil((b+c)*h))]


def area(n):
    x,y,r,b=n["bbox"]
    return (r-x)*(b-y)


def item(n):
    return area(n)<=.4 and n["label"] in ITEMS


def enumerate_rects(groups, pictures):
    # A shared crop is recognized once even across conditions. Link all candidate IDs back to it.
    index={}
    by_role={}
    for trial,images in groups.items():
        require(images.keys()==pictures.keys(),"missing photo")
        for k,rec in images.items():
            image=pictures[k]
            require(rec["input"]==image["sha256"],"different input")
            for n in rec["nodes"]:
                for m in ((0,10) if item(n) else (0,)):
                    box=rect(n["bbox"],image["size"],m/100)
                    key=k+"-"+("-".join(map(str,box)))
                    index[key]=dict(key=key,image=k,rect=box,size=image["size"])
                    name=f"{trial}/{k}/{n['id']}/{m}"
                    require(name not in by_role,"duplicate link")
                    by_role[name]=key
    tasks=[dict(ordinal=i,**index[k]) for i,k in enumerate(sorted(index))]
    return dict(tasks=tasks,by_role=by_role)


def current_photos():
    pics=rows(MEDIA/"inputs.jsonl")
    require(len(pics)==len({p["id"] for p in pics})==8,"expected eight photos")
    for p in pics:
        path=(MEDIA/p["path"]).resolve()
        require(path.parent==ROOT/".local/data/books016" and sha(path)==p["sha256"],"changed photo")
    return {p["id"]:p for p in pics}


def plan(create):
    photos=current_photos()
    groups=captures()
    spec=enumerate_rects(groups,photos)
    manifest=dict(detector=digest(groups),geometry=digest(spec),inputs=sha(MEDIA/"inputs.jsonl"),
                  source=sha(PRIOR/"complete.json"),capture=sha(__file__),angles=ANGLES,scale=SCALE,
                  photos=len(photos),crops=len(spec["tasks"]),count=len(spec["tasks"])*len(ANGLES))
    zipdata(HERE/"regions.json.gz",packed(groups),create)
    zipdata(HERE/"crops.json.gz",packed(spec),create)
    keep(HERE/"plan.json",packed(manifest)+b"\n",create)
    print(len(groups),"D conditions,",manifest["crops"],"distinct crops,",manifest["count"],"OCR passes")
    print("processed megapixels",sum((x["rect"][2]-x["rect"][0])*(x["rect"][3]-x["rect"][1])
                                       for x in spec["tasks"])*SCALE**2*len(ANGLES)/1e6)


def geometry():
    manifest=read(HERE/"plan.json")
    groups=unzip(HERE/"regions.json.gz")
    spec=unzip(HERE/"crops.json.gz")
    require(manifest["capture"]==sha(__file__) and manifest["detector"]==digest(groups)
            and manifest["geometry"]==digest(spec) and manifest["inputs"]==sha(MEDIA/"inputs.jsonl"),
            "plan mismatch")
    return groups,spec


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    plan(cli.parse_args().save)
