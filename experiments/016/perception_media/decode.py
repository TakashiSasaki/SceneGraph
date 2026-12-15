"""Blind uniform sampling by decoded frame number. Never open the public annotations here."""
import argparse
from collections import Counter
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

from PIL import Image
from pick import HERE, ROOT, DATA, pack, digest, store
EXP=HERE.parent
sys.path.insert(0,str(EXP))
import frames
import av

FILES=["tum_frames.jsonl","ego_frames.jsonl","public_media/still_frames.jsonl",
       "independent_media/attribution.jsonl","independent_media/sample_frames.jsonl",
       "nested_media/attribution.jsonl","nested_media/sample_frames.jsonl",
       "storage_media/attribution.jsonl","storage_media/sample_frames.jsonl","storage_media/inputs.jsonl",
       "storage_media/wrist_inputs.jsonl","household_media/inputs.jsonl","books_media/inputs.jsonl",
       "rack_media/inputs.jsonl","bin_media/inputs/armbench.jsonl","bin_media/inputs/wisdom.jsonl",
       "bin_counts/holdout/inputs.jsonl","objects_media/images.jsonl","../015/dataset/images.jsonl",
       "../015/dataset/dev40.jsonl"]
STILLS={"storage_media/inputs.jsonl","storage_media/wrist_inputs.jsonl","household_media/inputs.jsonl",
        "rack_media/inputs.jsonl","bin_media/inputs/armbench.jsonl","bin_media/inputs/wisdom.jsonl",
        "bin_counts/holdout/inputs.jsonl","objects_media/images.jsonl","../015/dataset/images.jsonl",
        "../015/dataset/dev40.jsonl"}


def previous():
    sources,rgb,files=set(),set(),{}
    for name in FILES:
        p=EXP/name
        files[name]=frames.digest(p)
        for row in frames.lines(p):
            for key in ("sha256","video_sha256","mcap_sha256","photo_sha256","source_sha256"):
                if row.get(key):
                    sources.add(row[key])
            if row.get("rgb_sha256"):
                rgb.add(row["rgb_sha256"])
            if name in STILLS:
                path=(p.parent if name.startswith(("objects_media/","../015/")) else ROOT)/row["path"]
                if frames.digest(path)!=row["sha256"]:
                    raise ValueError("prior image changed "+str(path))
                with Image.open(path) as im:
                    rgb.add(digest(im.convert("RGB").tobytes()))
    return sources,rgb,files


def manifest():
    src=json.loads((HERE/"fetch_receipt.json").read_bytes())["videos"]
    names=(HERE/"selected_ids.txt").read_text().splitlines()
    if sorted(v["id"] for v in src)!=sorted(names) or len(set(v["sha256"] for v in src))!=len(names):
        raise ValueError("video list mismatch or duplicate")
    return src


def jpeg(im):
    buf=io.BytesIO()
    im.save(buf,format="JPEG",quality=95,subsampling=0)
    return buf.getvalue()


def sample(rec,save,old,seen,dups):
    vid=rec["id"]
    path=DATA/"videos"/(vid+".mp4")
    if frames.digest(path)!=rec["sha256"]:
        raise ValueError("mp4 changed "+vid)
    rows=[]
    with av.open(str(path)) as container:
        for i,f in enumerate(container.decode(video=0)):
            if f.pts is None or not f.time_base or int(getattr(f,"rotation",0))%360:
                raise ValueError("timestamp or rotation "+vid)
            ts=f.pts*f.time_base
            if i==0:
                t0=ts
            if i and ts<=prev:
                raise ValueError("frame order "+vid)
            prev=ts
            rows.append(dict(frame=i,pts=f.pts,time_base=str(f.time_base),t_us=round(1000000*(ts-t0))))
            if i%15==0:
                encode(vid,f,rows[-1],save,old,seen,dups)
        if not rows:
            raise ValueError("empty "+vid)
        if "sha256" not in rows[-1]:
            encode(vid,f,rows[-1],save,old,seen,dups)
    return rows


def encode(vid,f,r,save,old,seen,dups):
    im=f.to_image()
    code=digest(im.tobytes())
    idx=f'{vid}_{r["frame"]:06d}'
    if code in old:
        raise ValueError("exact earlier sample duplicate "+idx)
    if code in seen:
        dups.append([idx,seen[code]])
    seen[code]=idx
    path=HERE/".local"/"frames"/(idx+".jpg")
    b=jpeg(im)
    store(path,b,save)
    r.update(id=idx,path=path.relative_to(HERE).as_posix(),sha256=digest(b),
             rgb_sha256=code,width=im.width,height=im.height)


def main(save):
    videos=manifest()
    previous_files,prior,pins=previous()
    if previous_files.intersection(v["sha256"] for v in videos):
        raise ValueError("video overlap")
    receipts,items,seen,dups={},[],{},[]
    for v in videos:
        vid=v["id"]
        rows=sample(v,save,prior,seen,dups)
        pts=b"".join(pack(r) for r in rows)
        store(HERE/".local"/"pts"/(vid+".jsonl"),pts,save)
        sampled=[dict(clip=vid,**r,detection=(r["frame"]%30==0 or r==rows[-1])) for r in rows if "sha256" in r]
        items.extend(sampled)
        receipts[vid]=dict(source=v["sha256"],frames=len(rows),last_us=rows[-1]["t_us"],
                           timeline=digest(pts),saved=len(sampled),detection=sum(r["detection"] for r in sampled))
        print(vid,len(rows),len(sampled),flush=True)
    encoded=b"".join(map(pack,items))
    stats=dict(sources=pins,prior_files=len(previous_files),prior_rgb=len(prior),collisions=0,within=dups,
               av=av.__version__,pillow=Image.__version__,decoded=sum(r["frames"] for r in receipts.values()),
               clips=receipts,inputs=digest(encoded),count=len(items),detection=sum(r["detection"] for r in items))
    store(HERE/"inputs.jsonl",encoded,save)
    store(HERE/"reproduction.json",pack(stats),save)
    print("verified",stats["decoded"],stats["count"],stats["detection"],"repeats",len(dups),digest(encoded))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--save",action="store_true")
    main(p.parse_args().save)
