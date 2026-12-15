"""One-thread A02 scan. Keep compact metadata only. Never read model outputs or references."""
import os
for _n in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
           "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","OMP_THREAD_LIMIT"):
    os.environ[_n] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import argparse
from collections import defaultdict
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import struct
import sys
import time
from unittest.mock import patch
import zlib

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parents[1]
sys.path.insert(0,str(EXP))
import frames
import av
from PIL import Image, __version__ as PILLOW

DATASETS = ("tum","ego")
METHODS = ("K0","K1","K1_equal","K2","K3","K4")
GAP = EXP/".local/complement/box-gap.json"
CACHE = HERE/".local/verified"
ORIGINAL = frames.decode


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def encode(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()


def hash_bytes(data):
    return sha256(data).hexdigest()


def write_once(path,data):
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp = path.with_suffix(path.suffix+f".{os.getpid()}.part")
        with tmp.open("xb") as f:
            f.write(data)
        tmp.rename(path)
    require(path.read_bytes()==data,"different existing file "+str(path))


def single_decode(root,clip,through=None):
    # Restrict codec workers at open, then restore the ordinary function before yielding.
    native_open = av.open
    def open_one(*args,**kwargs):
        container = native_open(*args,**kwargs)
        video = container.streams.video[0]
        video.codec_context.thread_count = 1
        require(video.codec_context.thread_count==1,"video thread limit")
        return container
    source = ORIGINAL(root,clip,through)
    try:
        with patch.object(av,"open",open_one):
            first = next(source,None)
        if first is not None:
            yield first
            yield from source
    finally:
        source.close()


def png(rgb,size):
    """RGB8 PNG with filter 0 and DEFLATE stored blocks. No resampling, EXIF or timestamps."""
    w,h = size
    require(len(rgb)==w*h*3 and w>0 and h>0,"RGB size")
    def chunk(kind,data):
        crc = zlib.crc32(data,zlib.crc32(kind))
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",crc)
    ident = chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))
    image = memoryview(rgb)
    step = 3*w
    pixels = b"\0"+b"\0".join(image[i:i+step] for i in range(0,len(image),step))
    return b"\x89PNG\r\n\x1a\n"+ident+chunk(b"IDAT",zlib.compress(pixels,0))+chunk(b"IEND",b"")


def check_png(data,reference):
    with Image.open(io.BytesIO(data)) as im:
        require(im.format=="PNG" and im.mode=="RGB" and list(im.size)==reference["size"]
                and hash_bytes(im.tobytes())==reference["rgb_sha256"],"pixel mismatch "+reference["frame_id"])


def registry(dataset):
    require(dataset in DATASETS,"dataset")
    movie = EXP/(dataset+"_sources.json")
    index = EXP/(dataset+"_frames.jsonl")
    k2 = EXP/("inputs/"+dataset+".jsonl")
    pins = {p.name:frames.digest(p) for p in (movie,index,k2,EXP/"frames.py",Path(__file__))}
    sources = frames.load(movie)
    clips = {c["clip_id"]:c for c in sources["clips"]}
    require(sources["split"]=="development" and len(clips)==len(sources["clips"]) and
            all(c["kind"]=="video" for c in clips.values()),"wrong collection")
    entries = defaultdict(list)
    for row in frames.lines(index):
        cid = row["clip_id"]
        require(row["sources_sha256"]==pins[movie.name] and row["video_sha256"]==clips[cid]["sha256"]
                and row["number"]==len(entries[cid]) and row["frame_id"]==f"{cid}:{row['number']:08d}"
                and row["through_ms"] is None and row["split"]=="development","index mismatch")
        entries[cid].append(row)
    require(set(entries)==set(clips),"clip scope")
    saved = {}
    def add(row,source,base):
        key = row["frame_id"]
        cid = row["clip_id"]
        ref = entries[cid][int(key.split(":")[1])]
        path = (ROOT/row["path"]).resolve()
        require(key not in saved and key==ref["frame_id"] and row["id"]==key.replace(":","_")
                and (source=="K2")==("K2" in ref["selected"]) and row["t_ms"]==ref["t_ms"]
                and row["time_s"]==(ref["t_ms"]-clips[cid]["offset_ms"])/1000
                and path.parent==base.resolve() and path.name==row["id"]+".png","cached manifest "+key)
        saved[key]=dict(path=row["path"],sha256=row["sha256"],storage=source)
    for row in frames.lines(k2):
        add(row,"K2",ROOT/(".local/data/"+dataset+"016/K2"))
    require(set(saved)=={r["frame_id"] for group in entries.values() for r in group if "K2" in r["selected"]},
            "K2 scope")
    if dataset=="ego":
        complement=frames.load(GAP)
        pins["box-gap.json"]=frames.digest(GAP)
        require(complement["sources"]==pins[movie.name] and complement["timeline"]==pins[index.name] and
                complement["excluded"]=="K2" and len(complement["images"])==510,"gap source")
        for row in complement["images"]:
            require(row["clip_id"]==complement["clip"],"unexpected gap clip")
            add(row,"gap",GAP.parent)
        require(all(r["frame_id"] in saved for r in entries[complement["clip"]]),"missing complement frame")
    return clips,entries,saved,pins


def verify_catalog(expected,observed,clip):
    require(len(expected)==len(observed)>0,"truncated movie")
    frames.select(observed,clip,{})
    for ref,actual in zip(expected,observed,strict=True):
        actual["size"]=list(actual["size"])
        for k,v in actual.items():
            require(ref[k]==v,"catalog mismatch "+ref["frame_id"]+" "+k)


def scan_clip(clip,entries,saved):
    result = []
    def inspect(root,source,through):
        for i,t,im,meta in single_decode(root,source,through):
            ref = entries[i]
            key = ref["frame_id"]
            require(im.mode=="RGB" and list(im.size)==ref["size"] and t==ref["t_ms"]
                    and all(ref[k]==v for k,v in meta.items()), "source frame "+key)
            if key in saved:
                info = saved[key]
                data = (ROOT/info["path"]).read_bytes()
                require(hash_bytes(data)==info["sha256"],"PNG digest "+key)
                check_png(data,ref)
            else:
                data = png(im.tobytes(),im.size)
                info = dict(path=None,sha256=hash_bytes(data),storage="stream")
                # Verify the encoder/decoder round trip for each clip at both ends and every 100 frames.
                if not any(x["storage"]=="stream" for x in result) or i%100==0 or i==len(entries)-1:
                    check_png(data,ref)
            result.append(dict(frame_id=key,bytes=len(data),**info))
            del data
            if (i+1)%400==0:
                print(key, f"{i+1}/{len(entries)}",flush=True)
            yield i,t,im,meta
    with patch.object(frames,"decode",inspect):
        observed=frames.analyze(EXP,clip,None)
    verify_catalog(entries,observed,clip)
    return result


def scan(dataset,only=None):
    clips,entries,saved,pins = registry(dataset)
    require(only is None or only in clips,"unknown clip")
    for cid,clip in clips.items():
        if only and cid!=only:
            continue
        dst = CACHE/(cid+".json.gz")
        spec = dict(dataset=dataset,clip=cid,hashes=pins,pyav=av.__version__,pillow=PILLOW,
                    zlib=zlib.ZLIB_RUNTIME_VERSION,threads=1)
        if dst.exists():
            receipt = json.loads(gzip.decompress(dst.read_bytes()))
            require(receipt["spec"]==spec and len(receipt["inputs"])==len(entries[cid]),"stale scan "+cid)
            print(cid,"existing receipt",len(receipt["inputs"]),flush=True)
            continue
        start = time.monotonic()
        records = scan_clip(clip,entries[cid],saved)
        receipt = dict(spec=spec,inputs=records,digest=hash_bytes(encode(records)))
        write_once(dst,gzip.compress(encode(receipt),mtime=0))
        print(cid,"verified",len(records),round(time.monotonic()-start,1),"seconds",flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dataset",choices=(*DATASETS,"all"))
    ap.add_argument("--clip")
    a=ap.parse_args()
    require(not a.clip or a.dataset!="all","specify one dataset with --clip")
    for name in (DATASETS if a.dataset=="all" else [a.dataset]):
        scan(name,a.clip)
