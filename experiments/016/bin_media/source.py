"""Shared source integrity tools. No model imports."""
from pathlib import Path
import io
import json
import sys
import numpy as np
import requests
from PIL import Image

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parents[1]
BASE = ROOT/".local/data/bin016"
sys.path.insert(0,str(EXP.parent/"015"))
from sg_log import digest,sha,read,packed


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def lines(rows):
    return b"".join(packed(row)+b"\n" for row in rows)


def store(path,data,save):
    need(path.resolve()==path and (path.is_relative_to(HERE) or path.is_relative_to(BASE)),"unexpected destination")
    if save and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    need(path.is_file() and sha(path)==digest(data),"missing or changed file "+str(path))


def obtain(path,url,size,checksum,download,offset=None,total=None):
    need(path.parent==BASE and path==path.resolve(),"unsafe output")
    if download and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        headers = {}
        if offset is not None:
            headers["Range"] = f"bytes={offset}-{offset+size-1}"
        with requests.get(url,headers=headers,timeout=120,stream=True) as r:
            r.raise_for_status()
            need(r.url.startswith("https://"),"insecure redirect")
            if offset is not None:
                need(r.status_code==206 and r.headers.get("Content-Range")==f"bytes {offset}-{offset+size-1}/{total}",
                     "different byte range")
            from tempfile import NamedTemporaryFile
            with NamedTemporaryFile(dir=BASE,delete=False,suffix=".partial") as f:
                for chunk in r.iter_content(1<<20):
                    need(f.tell()+len(chunk)<=size,"unexpected length")
                    f.write(chunk)
            partial = Path(f.name)
            need(partial.stat().st_size==size and sha(partial)==checksum,"download checksum mismatch")
            partial.rename(path)
    need(path.stat().st_size==size and sha(path)==checksum,"wrong release "+path.name)
    return path


def rect(mask):
    y,x = np.where(mask)
    need(x.size>0,"empty object")
    return [int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]


def obj(key,box,width,height,**extra):
    x,y,r,b = box
    need(0<=x<r<=width and 0<=y<b<=height,"outside image")
    return dict(id=key,rect=box,bbox=[x/width,y/height,r/width,b/height],**extra)


def iou(a,b):
    x,y,r,d = a
    l,t,u,v = b
    area = max(0,min(r,u)-max(x,l))*max(0,min(d,v)-max(y,t))
    return area/((r-x)*(d-y)+(u-l)*(v-t)-area)


def overlap(objects):
    values = [iou(x["bbox"],y["bbox"]) for i,x in enumerate(objects) for y in objects[i+1:]]
    return dict(pairs=sum(x>0 for x in values),pairs_10=sum(x>=.10 for x in values),max_iou=max(values,default=0.))


def publish(tag,examples,source,save):
    # No count, resolution, scene name, release index or other annotation appears in inputs.
    inputs,truth = [],[]
    for raw,ext,row in examples:
        with Image.open(io.BytesIO(raw)) as image:
            need(list(image.size)==[row["width"],row["height"]] and image.mode=="RGB" and
                 image.format=={"jpg":"JPEG","png":"PNG"}[ext],"image metadata")
            image.load()
        checksum = digest(raw)
        ident = "b"+digest(["016/bin",checksum])[:16]
        file = BASE/"rgb"/(ident+"."+ext)
        store(file,raw,save)
        record = dict(id=ident,frame_id=ident+":00000000",clip_id=ident,t_ms=0,time_s=0.,sha256=checksum,
                      path=file.relative_to(ROOT).as_posix())
        inputs.append(record)
        need(len(row["objects"])==len({o["id"] for o in row["objects"]})>0,"missing or duplicate object")
        truth.append(dict(record,**row,quantity=len(row["objects"]),overlap=overlap(row["objects"])))
    need(len(inputs)==len({r["id"] for r in inputs})==len({r["sha256"] for r in inputs}),"duplicate raw image")
    seq = lambda rows:sorted(rows,key=lambda r:r["id"])
    blind = lines(seq(inputs))
    refs = lines(seq(truth))
    store(HERE/"inputs"/(tag+".jsonl"),blind,save)
    store(HERE/"reference"/(tag+".jsonl"),refs,save)
    meta = dict(source,scope="development only",images=len(inputs),input_sha256=digest(blind),
                reference_sha256=digest(refs),instance_observations=sum(r["quantity"] for r in truth),
                by_view={v:sum(r["quantity"] for r in truth if r["view"]==v) for v in sorted({r["view"] for r in truth})})
    store(HERE/"reference"/(tag+".json"),(json.dumps(meta,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode(),save)
    print(tag,len(inputs),meta["input_sha256"],meta["by_view"],flush=True)
