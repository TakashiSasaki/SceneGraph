"""Anonymous, bounded HTTP Range reads of the original BOP redistribution. No whole video archive."""
from __future__ import annotations

from hashlib import sha256
import io
import json
from pathlib import Path
import re
import time
from zipfile import ZipFile

import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = ROOT/".local/data/household016"
SOURCES = DATA/"sources"
RANGES = DATA/"ranges"
HF = "5c2c4aa229800355648cd268040aa814f8dc94f0"
AUTHOR = "d08b645d406b93a988087fea42a5f6ac7330933c"
REPO = "https://huggingface.co/datasets/bop-benchmark/ycbv/resolve/"+HF+"/"
ORIGIN = "https://raw.githubusercontent.com/yuxng/YCB_Video_toolbox/"+AUTHOR+"/"
VIDEO = "ycbv_test_all.zip"
SIZE = 14969383039
REMOTE_HASH = "fea2ab5f18aba1857acd320827cec10d9dbf258e4940ea4b52f5dd51cb2356a7"
SMALL = "ycbv_base.zip"
SMALL_HASH = "98440f8bd403100b21cf11a6729fabe8b3d5ce714472edc57a18b7f1fcd4bb18"
URLS = {"LICENSE":ORIGIN+"LICENSE","README.md":ORIGIN+"README.md","classes.txt":ORIGIN+"classes.txt",
        "bop_readme.md":REPO+"README.md",SMALL:REPO+SMALL}


def require(test,message):
    if not test:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def packed(obj):
    return (json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n").encode()


def save(path,raw):
    if path.exists():
        require(path.read_bytes()==raw,"source drift "+path.name)
    else:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)


def get(url,interval=None):
    headers = {"Accept-Encoding":"identity"}
    cap = 512*1024
    if interval:
        begin,stop = interval
        require(0<=begin<stop<=SIZE and stop-begin<=32*1024**2,"interval too large")
        headers["Range"] = f"bytes={begin}-{stop-1}"
        cap = stop-begin
    for attempt in range(3):
        try:
            with requests.get(url,headers=headers,stream=True,timeout=(10,60),auth=lambda r:r) as r:
                if r.status_code>=500 or r.status_code==429:
                    raise requests.ConnectionError("temporary host error")
                require(r.status_code==(206 if interval else 200),"HTTP error "+str(r.status_code))
                if interval:
                    require(r.headers.get("Content-Range")==f"bytes {begin}-{stop-1}/{SIZE}",
                            "server did not return the requested interval")
                require(int(r.headers.get("Content-Length",0))<=cap,"oversized response")
                data = bytearray()
                for chunk in r.iter_content(65536):
                    data.extend(chunk)
                    require(len(data)<=cap,"oversized body")
                require(data and (not interval or len(data)==cap),"incomplete response")
                return bytes(data)
        except requests.RequestException:
            if attempt==2:
                raise RuntimeError("failed to fetch public data") from None
            time.sleep(2**attempt)


def provenance(offline=False):
    for name,url in URLS.items():
        path = SOURCES/name
        if not path.is_file():
            require(not offline,"source snapshot unavailable")
            save(path,get(url))
    require(b"MIT License" in (SOURCES/"LICENSE").read_bytes()
            and b"Copyright (c) 2017 Yu Xiang" in (SOURCES/"LICENSE").read_bytes()
            and b"dataset is released under the MIT License" in (SOURCES/"README.md").read_bytes()
            and b"license: mit" in (SOURCES/"bop_readme.md").read_bytes(),"check license")
    small = (SOURCES/SMALL).read_bytes()
    require(digest(small)==SMALL_HASH,"changed base archive")
    with ZipFile(io.BytesIO(small)) as f:
        info = f.read("ycbv/dataset_info.md")
    require(b"Copyright (c) 2017 Robotics and State Estimation Lab at The University of Washington" in info,
            "missing second copyright")
    if offline:
        require((SOURCES/"dataset_info.md").read_bytes()==info,"base notice changed")
    else:
        save(SOURCES/"dataset_info.md",info)
    classes = (SOURCES/"classes.txt").read_text(encoding="utf8").splitlines()
    pairs = {int(i):name for i,name in re.findall(r"Object (\d+) \(([^)]+)\):",info.decode())}
    require(len(classes)==21 and pairs==dict(enumerate(classes,1)),"object ID mapping changed")
    return pairs


class Remote(io.RawIOBase):
    """zipfile sees the original offsets. Only preload selected members and the central directory."""
    def __init__(self,offline=False):
        super().__init__()
        self.position = 0
        self.start = -1
        self.buffer = b""
        self.offline = offline
        self.cache = {}

    def seekable(self):
        return True

    def seek(self,offset,whence=0):
        self.position = offset+(0,self.position,SIZE)[whence]
        if self.position<0:
            raise OSError("seek before first byte")
        return self.position

    def tell(self):
        return self.position

    def prefetch(self,start,end):
        if self.start<=start and end<=self.start+len(self.buffer):
            return
        if start>=SIZE-65536:
            start,end = SIZE-65536,SIZE
        key = f"{start:011}-{end:011}.bin"
        path = RANGES/key
        if not path.exists():
            require(not self.offline,"missing range")
            require(sum(v["size"] for v in self.cache.values())+end-start<350_000_000,"download ceiling")
            save(path,get(REPO+VIDEO,(start,end)))
        data = path.read_bytes()
        require(len(data)==end-start,"changed range size")
        self.cache[key] = dict(start=start,stop=end,size=len(data),sha256=digest(data))
        self.buffer,self.start = data,start

    def read(self,n=-1):
        left = self.position
        stop = SIZE if n<0 else min(SIZE,left+n)
        if stop<=left:
            return b""
        self.prefetch(left,stop)
        self.position = stop
        return self.buffer[left-self.start:stop-self.start]


def grouped(archive,files):
    entries = sorted((archive.getinfo(k) for k in files),key=lambda e:e.header_offset)
    blocks = []
    for item in entries:
        start = item.header_offset
        # Accommodate a ZIP64 local header. No writes using archive-provided filenames.
        end = min(SIZE,start+item.compress_size+256+len(item.filename))
        require(item.file_size<=16*1024**2 and end-start<=16*1024**2,"unexpected member size")
        if not blocks or start>blocks[-1][1]+32768 or end>blocks[-1][0]+16*1024**2:
            blocks.append([start,end,[]])
        blocks[-1][1] = max(end,blocks[-1][1])
        blocks[-1][2].append(item)
    return blocks


def entries(archive,files):
    for start,end,items in grouped(archive,files):
        archive.fp.prefetch(start,end)
        for item in items:
            body = archive.read(item)
            yield item.filename,body,dict(sha256=digest(body),bytes=len(body),header=item.header_offset,
                                         crc32=f"{item.CRC:08x}",compressed=item.compress_size)
