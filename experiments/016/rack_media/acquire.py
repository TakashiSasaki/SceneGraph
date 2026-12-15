"""Fetch exactly six JPEG members of the CC0 LOCO dataset with public byte ranges."""
from collections import Counter,defaultdict
from hashlib import sha256
import argparse
import io
import json
from pathlib import Path
import struct
import zipfile
import zlib

import requests
from PIL import Image

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parents[1]
CACHE = ROOT/".local/data/rack016"
REV = "b460ab8c37f09162f0613c7546948c496e1b1628"
PROJECT = "https://github.com/tum-fml/loco"
RAW = "https://raw.githubusercontent.com/tum-fml/loco/"+REV+"/"
ARCHIVE = "https://go.mytum.de/239870"
TOTAL,OFFSET = 769055500,768296578
INPUTS = {
    "directory.bin":"3c89ae0b7187ea95bdad20dee2ffb69e97bbba193af1a4b6cf1e4d29523819df",
    "LICENSE":"a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499",
    "README.md":"48df5953cb660f1b9ec5ecb6baa8a594c79833da8cdc524ba27b3f0064e15606",
    "loco-sub2-v1-train.json":"938f9b5915852df43d0c27c79dd059856ebb9e6cc27ea67378b6b9bb25c9b33d",
    "loco-sub3-v1-train.json":"456db71791f356e929125ba636673769bda78fb4a8b77c0293bad4fceab8fa52",
    "loco-sub4-v1-val.json":"e9e076f08cecba205c70cec9752e7415e73689aed04a64584c4f8428db5c73da",
    "loco-sub5-v1-train.json":"88a374a39f4ed5ae125223fb6111522672ae70337a29b97570cdcb8c3b0daf23",
}
IDS = [15299,15105,18061,18385,24594,24448]


def require(valid,msg):
    if not valid:
        raise ValueError(msg)


def digest(raw):
    return sha256(raw).hexdigest()


def save_once(p,raw):
    p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():
        with p.open("xb") as fp:
            fp.write(raw)
    require(p.read_bytes()==raw,"refuse to replace "+p.name)


def get_range(start,stop):
    require(0<=start<stop<=TOTAL and stop-start<1_000_000,"oversized request")
    headers = {"Range":f"bytes={start}-{stop-1}","Accept-Encoding":"identity"}
    with requests.get(ARCHIVE,headers=headers,stream=True,timeout=45) as r:
        expected = f"bytes {start}-{stop-1}/{TOTAL}"
        require(r.status_code==206 and r.headers.get("Content-Range")==expected,"server range mismatch")
        raw = r.content
        require(len(raw)==stop-start,"short read")
        return raw


def metadata(download):
    for filename,expected in INPUTS.items():
        path = CACHE/filename
        if download and not path.exists():
            if filename=="directory.bin":
                data = get_range(OFFSET,TOTAL)
            else:
                url = RAW+("rgb/" if filename.endswith(".json") else "")+filename
                response = requests.get(url,timeout=60)
                response.raise_for_status()
                data = response.content
            require(digest(data)==expected,"changed download "+filename)
            save_once(path,data)
        require(digest(path.read_bytes())==expected,"changed metadata "+filename)


def score(frame,marks):
    # Projected alignment is only a deterministic sampling heuristic, never a physical relation.
    if any(a["category_id"] in (5,11) for a in marks):
        return 0
    pairs = 0
    for a in marks:
        if a["category_id"]!=3:
            continue
        x,y,w,h = a["bbox"]
        for p in marks:
            if p["category_id"]!=7:
                continue
            l,t,u,v = p["bbox"]
            if u>v*1.3 and u>=w>=frame["width"]*.05 and l<x+w/2<l+u and abs(y+h-t)<v*.8:
                pairs += 1
    return pairs


def select(filename):
    doc = json.loads((CACHE/filename).read_bytes())
    categories = {r["id"]:r["name"] for r in doc["categories"]}
    require(categories=={3:"small_load_carrier",5:"forklift",7:"pallet",10:"stillage",11:"pallet_truck"},
            "wrong vocabulary")
    groups = defaultdict(list)
    for a in doc["annotations"]:
        groups[a["image_id"]].append(a)
    candidates = []
    for image in doc["images"]:
        idx = image["id"]
        marks = groups[idx]
        points = score(image,marks)
        if points:
            candidates.append((-points,idx,image,marks))
    selected,seen = [],set()
    for neg,idx,img,marks in sorted(candidates):
        folder = img["path"].split("/")[3]
        if folder in seen:
            continue
        seen.add(folder)
        selected.append(dict(filename=filename,entry=img["path"].lstrip("/"),group=folder,points=-neg,
            image=img,annotations=marks,categories=categories))
        if len(selected)==2:
            break
    return dict(images=len(doc["images"]),annotations=len(doc["annotations"]),score_positive=len(candidates),
                selected=[i["image"]["id"] for i in selected]),selected


def extract(packet,info):
    sig,version,flags,codec,tm,date,crc,packed,size,name_len,extra = struct.unpack_from("<4s5H3I2H",packet)
    require(sig==b"PK\x03\x04" and not (flags & 1) and codec==info.compress_type==8,"unexpected ZIP member")
    require(packet[30:30+name_len].decode()==info.filename,"wrong ZIP member")
    n = 30+name_len+extra
    payload = packet[n:n+info.compress_size]
    require(len(payload)==info.compress_size and info.file_size<2_000_000,"unexpected length")
    data = zlib.decompress(payload,-15)
    require(len(data)==info.file_size and zlib.crc32(data)==info.CRC,"bad CRC")
    return data,n+len(payload)


def acquire(download=False):
    metadata(download)
    groups = {}
    chosen = []
    for filename in INPUTS:
        if filename.endswith(".json"):
            groups[filename],selection = select(filename)
            chosen += selection
    require([x["image"]["id"] for x in chosen]==IDS,"selection drift")
    with zipfile.ZipFile(CACHE/"directory.bin") as archive:
        require(len(archive.infolist())==5689,"ZIP records")
        for n,source in enumerate(chosen,1):
            key = f"rack{n:02d}"
            info = archive.getinfo(source["entry"])
            start = OFFSET+info.header_offset  # ZipFile sees only the tail of the archive.
            stop = start+info.compress_size+512
            packet = CACHE/"members"/(key+".bin")
            if download and not packet.exists():
                body = get_range(start,stop)
                extract(body,info)
                save_once(packet,body)
            data,used = extract(packet.read_bytes(),info)
            image = source["image"]
            with Image.open(io.BytesIO(data)) as im:
                require(im.format=="JPEG" and im.size==(image["width"],image["height"]),"image dimensions")
                im.load()
                pixels = digest(im.convert("RGB").tobytes())
            path = CACHE/"rgb"/(key+".jpg")
            if download:
                save_once(path,data)
            require(path.read_bytes()==data,"JPEG not byte-identical")
            source.update(id=key,path=path.relative_to(ROOT).as_posix(),sha256=digest(data),pixels=pixels,
                bytes=len(data),start=start,last=stop-1,used_bytes=used,crc32=f"{info.CRC:08x}")
    return groups,chosen


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch",action="store_true")
    doc,images = acquire(p.parse_args().fetch)
    print(doc)
    for row in images:
        print(row["id"],row["image"]["id"],row["group"],Counter(a["category_id"] for a in row["annotations"]))
