"""Rebuild 32 selected ZereData v1.2 synthetic bins, preserving original RGB and visible masks."""
import argparse
from collections import Counter
from hashlib import sha256
import io
import json
from pathlib import Path
import struct
import zipfile
import zlib

from PIL import Image
import requests

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
CACHE=ROOT/".local/data/dense016"
REV="fbfb41afc10857945fcdb7f7457488e7b69ed1aa"
URL="https://huggingface.co/datasets/zeredata/bin-picking/resolve/"+REV+"/"
ARCHIVE="bin_picking_val_bop.zip"
SIZE=1747090398
OFFSET=0x67ed536c
TABLE="31bfc2389c7bbdf49700fefec37ce9575c4708ded6cb5eb2fb22e6c46e553d4c"
FILES={"bin_picking_coco.zip":"31630a9020206ef5a7dcc6b3790cb0d5eab6ff206d036da60931076a69ec39a7",
       "LICENSE":"d148ef684d37c476cd706b92b1daf386f4032afb37b4e7c9cfeb9b7df9519433",
       "metadata.json":"e29bd298c603cd7e259f2792042a44106c38d3310980c268bbea5f06109ba5cf"}
BANDS=[(3,7),(20,24),(25,29),(30,33)]
W,H=1280,720


def need(ok,message):
    if not ok:
        raise ValueError(message)


def sha(b):
    return sha256(b).hexdigest()


def write(file,b,save):
    if save and not file.exists():
        file.parent.mkdir(exist_ok=True,parents=True)
        with file.open("xb") as f:
            f.write(b)
    need(file.read_bytes()==b,"changed file "+str(file))
    return sha(b)


def source(name,download,first=None,last=None,expected=None):
    path=CACHE/(name if first is None else f"val-{first}-{last}.bin")
    if not path.exists() and download:
        headers={"Accept-Encoding":"identity"}
        if first is not None:
            headers["Range"]=f"bytes={first}-{last}"
        with requests.get(URL+name,headers=headers,stream=True,timeout=45) as r:
            if first is not None:
                need(r.status_code==206 and r.headers["Content-Range"]==f"bytes {first}-{last}/{SIZE}","range")
            else:
                need(r.status_code==200,"file status")
            data=r.content
        need((expected is None or sha(data)==expected) and
             (first is None or len(data)==last-first+1),"wrong download")
        write(path,data,True)
    data=path.read_bytes()
    if expected:
        need(sha(data)==expected,"file digest")
    if first is not None:
        need(len(data)==last-first+1,"range length")
    return data


def scene(directory,i,download,expected):
    prefix=f"data/val/{i:06}/"
    entries=[e for e in directory if e.filename.startswith(prefix)]
    start=min(e.header_offset+OFFSET for e in entries)
    stop=max(e.header_offset+OFFSET+30+len(e.filename)+e.compress_size for e in entries)
    need(0<=start<stop<=OFFSET,"members")
    data=source(ARCHIVE,download,start,stop-1,expected)
    result={}
    for entry in entries:
        pos=entry.header_offset+OFFSET-start
        n=len(entry.filename)
        header=struct.unpack_from("<I5H3I2H",data,pos)
        need(header[0]==0x04034b50 and header[2:4]==(0,8) and
             header[6:]==(entry.CRC,entry.compress_size,entry.file_size,n,0) and
             data[pos+30:pos+30+n].decode()==entry.filename and entry.file_size<8000000,"local header")
        b=zlib.decompress(data[pos+30+n:pos+30+n+entry.compress_size],-15)
        need(len(b)==entry.file_size and zlib.crc32(b)==entry.CRC,"zip member")
        key=entry.filename.removeprefix(prefix)
        need(key not in result,"duplicate entry")
        result[key]=b
    return result,dict(start=start,end=stop-1,sha256=sha(data),members=len(result))


def reference(i,r,annotations):
    camera,pose,info=(json.loads(r[x+".json"]) for x in ("scene_camera","scene_gt","scene_gt_info"))
    need(len(camera)==1 and camera.keys()==pose.keys()==info.keys(),"frame ID")
    frame=next(iter(camera))
    objects=[]
    hidden=[]
    for j,(p,g,c) in enumerate(zip(pose[frame],info[frame],annotations,strict=True)):
        label={1:"bottle",2:"box",3:"can",4:"pouch"}[c["category_id"]]
        oid=p["obj_id"]
        need((1<=oid<=12 if label=="bottle" else 13<=oid<=18 if label=="box"
              else 19<=oid<=23 if label=="can" else oid==24),"object class")
        f=f"mask/000000_{j:06}.png"
        item=dict(index=j,label=label,model=oid,visible_fraction=g["visib_fract"],
                  pixels=g["px_count_visib"],coco_id=c["id"],coco_xywh=c["bbox"],
                  bop_xywh=g["bbox_visib"],bop_full=g["bbox_obj"])
        if g["px_count_visib"]==0:
            need(f not in r and g["bbox_visib"]==[-1]*4 and g["visib_fract"]==0,"hidden")
            hidden.append(item)
            continue
        with Image.open(io.BytesIO(r[f])) as mask:
            need(mask.size==(W,H) and mask.mode=="1","mask")
            rect=mask.getbbox()
            count=W*H-mask.histogram()[0]
            need(count==g["px_count_visib"] and rect is not None,"mask pixels")
        x,y,u,v=rect
        need([x,y,u-x-1,v-y-1]==g["bbox_visib"],"mask bounds")
        item.update(bbox=[x/W,y/H,u/W,v/H],mask=f,mask_sha256=sha(r[f]))
        objects.append(item)
    need(len(objects)==sum(s.startswith("mask/") for s in r),"mask coverage")
    return dict(scene=i,frame=frame,objects=objects,hidden=hidden)


def lines(values):
    return b"".join((json.dumps(x,sort_keys=True)+"\n").encode() for x in values)


def build(save=False,download=False):
    sources={n:source(n,download,expected=h) for n,h in FILES.items()}
    meta=json.loads(sources["metadata.json"])
    need(meta["version"]=="1.2.0" and meta["author"]=="Umit Kavala","metadata")
    with zipfile.ZipFile(io.BytesIO(sources["bin_picking_coco.zip"])) as z:
        coco=json.loads(z.read("annotations/coco_val.json"))
    n=Counter(x["image_id"] for x in coco["annotations"])
    need(len(n)==len(coco["images"])==2000 and sum(n.values())==32323,"composition")
    table=source(ARCHIVE,download,OFFSET,SIZE-1,TABLE)
    with zipfile.ZipFile(io.BytesIO(table)) as z:
        directory=z.infolist()
    proof=HERE/"provenance.json"
    prior=json.loads(proof.read_bytes())["ranges"] if proof.is_file() else {}
    cases=[]
    refs=[]
    ranges={}
    for lo,hi in BANDS:
        order=sorted((i for i,k in n.items() if lo<=k<=hi),key=lambda i:sha(f"sg016-dense-dev1/{i}".encode()))
        for i in order[:8]:
            r,part=scene(directory,i,download,prior.get(str(i),{}).get("sha256"))
            ranges[i]=part
            raw=r["rgb/000000.png"]
            key="z"+sha(raw)[:16]
            path=CACHE/"images"/(key+".png")
            with Image.open(io.BytesIO(raw)) as im:
                im.load()
                need(im.size==(W,H) and im.format=="PNG","image shape")
            photo,=[x for x in coco["images"] if x["id"]==i]
            need(photo["file_name"]==f"data/val/{i:06}/rgb/000000.png" and
                 (photo["width"],photo["height"])==(W,H),"input path")
            obs=reference(i,r,[a for a in coco["annotations"] if a["image_id"]==i])
            refs.append(dict(id=key,band=f"{lo}-{hi}",origin=photo["file_name"],**obs))
            cases.append(dict(id=key,path=path.relative_to(ROOT).as_posix(),width=W,height=H,
                              sha256=write(path,raw,save)))
    need(len({x["id"] for x in cases})==32,"duplicate PNG")
    key=lambda r:r["id"]
    inputs=write(HERE/"inputs.jsonl",lines(sorted(cases,key=key)),save)
    truth=write(HERE/"reference.jsonl",lines(sorted(refs,key=key)),save)
    items=[o for v in refs for o in v["objects"]]
    res=dict(author=meta["author"],revision=REV,license="CC BY 4.0",landing=URL,files=FILES,
             archive=ARCHIVE,archive_size=SIZE,provider_sha256="fd7a5eb5142a9aa3a104895557253ad5827bdbfd5de49d147d8ffbae88da08f5",
             full_download=False,table=dict(start=OFFSET,end=SIZE-1,sha256=TABLE),ranges=ranges,
             range_bytes=len(table)+sum(x["end"]-x["start"]+1 for x in ranges.values()),
             inputs=inputs,reference=truth,photos=len(refs),visible=len(items),
             categories=Counter(o["label"] for o in items),hidden=sum(len(x["hidden"]) for x in refs),
             bbox_difference=sum(o["coco_xywh"]!=o["bop_xywh"] for o in items),
             conditions=Counter(x["band"] for x in refs))
    write(proof,(json.dumps(res,sort_keys=True,indent=2)+"\n").encode(),save)
    print({k:v for k,v in res.items() if k not in ("ranges","files")})


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    parser.add_argument("--save",action="store_true")
    build(**vars(parser.parse_args()))
