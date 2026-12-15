"""Replay selected native PNG inputs. No tracking, image inference or queue access."""
import argparse
from contextlib import ExitStack
from functools import lru_cache
import io
from pathlib import Path
import tempfile

from frame_catalog import read_catalog, schedule
from scan_inputs import (DATASETS, EXP, HERE, METHODS, ROOT, check_png, encode, frames,
                         hash_bytes, png, require, single_decode, write_once)


@lru_cache(maxsize=1)
def catalog():
    return read_catalog()


def validated(data, row, pixels=False):
    require(len(data)==row["bytes"] and hash_bytes(data)==row["sha256"],"content mismatch "+row["frame_id"])
    if pixels:
        check_png(data,row)
    return data


def rebuild(image, row):
    """Recover archived encodings with their original compression. Fail on even one changed byte."""
    rgb=image.tobytes()
    require(image.mode=="RGB" and list(image.size)==row["size"] and hash_bytes(rgb)==row["rgb_sha256"],
            "RGB mismatch "+row["frame_id"])
    if row["storage"]=="stream":
        return png(rgb,image.size)
    out=io.BytesIO()
    level = 6 if row["dataset"]=="tum" else 1
    image.save(out,format="PNG",compress_level=level)
    return out.getvalue()


def regenerated(clip, wanted, pixels=False):
    if not wanted:
        return
    missing=set(wanted)
    through = max(r["t_ms"] for r in wanted.values())
    for i,t,im,meta in single_decode(EXP,clip,through):
        if i not in wanted:
            continue
        row=wanted[i]
        require(row["clip_id"]==clip["clip_id"] and t==row["t_ms"] and
                all(meta[k]==row[k] for k in ("pts","time_base","rotation_ccw")),
                "restored clock changed "+row["frame_id"])
        missing.remove(i)
        yield i,validated(rebuild(im,row),row,pixels)
    require(not missing,"missing frames "+str(sorted(missing)[:3]))


def saved_file(row):
    if row["path"] is None:
        return None
    p=(ROOT/row["path"]).resolve()
    require(p.is_relative_to(ROOT) and p.name==row["frame_id"].replace(":","_")+".png","saved path")
    return p if p.is_file() else None


def packets(clip, ordered, force=False, pixels=False):
    """Read each requested frame once per traversal. A missing K4 cache is spooled one clip at a time."""
    paths={r["number"]:None if force else saved_file(r) for r in ordered}
    wanted={r["number"]:r for r in ordered if not paths[r["number"]]}
    restore=regenerated(clip,wanted,pixels)
    with ExitStack() as stack:
        stack.callback(restore.close)
        if list(wanted)!=sorted(wanted):
            require(sum(v["bytes"] for v in wanted.values())<5_000_000_000,"oversized shuffle")
            base=HERE/".local"
            base.mkdir(exist_ok=True)
            temp=Path(stack.enter_context(tempfile.TemporaryDirectory(dir=base)))
            for i,data in restore:
                file=temp/(str(i)+".png")
                write_once(file,data)
                paths[i]=file
        for row in ordered:
            index=row["number"]
            if paths[index]:
                data=validated(paths[index].read_bytes(),row,pixels)
            else:
                i,data=next(restore)
                require(i==index,"wrong display order "+row["frame_id"])
            # Never supply a stale path if a cached input was recovered in memory.
            location = row["path"] if paths[index] and not force and paths[index]==saved_file(row) else None
            yield dict(id=row["frame_id"].replace(":","_"),frame_id=row["frame_id"],clip_id=row["clip_id"],
                       t_ms=row["t_ms"],time_s=(row["t_ms"]-row["offset_ms"])/1000,path=location,
                       sha256=row["sha256"]),data
        require(next(restore,None) is None,"unexpected extra frame")


def iter_inputs(dataset, method, clip=None, *, frame_id=None, force=False, pixels=False):
    """Yield (metadata, original-size PNG bytes). For K4 use independent() to restore time after inference."""
    require(dataset in DATASETS and method in METHODS,"dataset or method")
    meta,table = catalog()
    clips = frames.load(EXP/(dataset+"_sources.json"))["clips"]
    n = 0
    for video in clips:
        cid = video["clip_id"]
        if clip and clip!=cid:
            continue
        require(meta["clips"][cid]["sha256"]==video["sha256"], "wrong video")
        group = [r for r in table if r["clip_id"]==cid and (not frame_id or r["frame_id"]==frame_id)]
        chosen = schedule(group,method)
        if not chosen:
            continue
        for record,data in packets(video,chosen,force,pixels):
            n+=1
            yield record,data
    require(n>0 and (not frame_id or n==1),"no such selection "+str(frame_id or clip))


def independent(dataset, predict, clip=None):
    """K4. The supplied function sees only one image per call. Return to time order per video."""
    require(dataset in DATASETS,"wrong dataset")
    seen=set()
    for video in frames.load(EXP/(dataset+"_sources.json"))["clips"]:
        cid=video["clip_id"]
        if clip and clip!=cid:
            continue
        batch=[]
        for record,data in iter_inputs(dataset,"K4",cid):
            require(record["frame_id"] not in seen,"repeated K4 input")
            seen.add(record["frame_id"])
            batch.append((record,predict(data)))
        yield from sorted(batch,key=lambda p:(p[0]["t_ms"],p[0]["frame_id"]))
    require(seen,"empty K4")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dataset",choices=DATASETS)
    ap.add_argument("method",choices=METHODS)
    ap.add_argument("--clip")
    ap.add_argument("--frame-id")
    ap.add_argument("--original",action="store_true",help="decode from source even for a cached frame")
    ap.add_argument("--pixels",action="store_true",help="also decode every PNG and verify RGB")
    ap.add_argument("--export",action="store_true",help="export a single selected frame under .local/exports")
    a=ap.parse_args()
    require(not a.export or a.frame_id,"single-frame export requires --frame-id")
    stream = iter_inputs(a.dataset,a.method,a.clip,frame_id=a.frame_id,force=a.original,pixels=a.pixels)
    ids,hashes=[],[]
    for record,data in stream:
        ids.append(record["frame_id"])
        hashes.append(record["sha256"])
        if a.frame_id:
            print(encode(record).decode())
        if a.export:
            output = HERE/".local/exports"/(record["id"]+".png")
            write_once(output,data)
            print(output)
    print(a.dataset,a.method,len(ids),"ordered IDs",hash_bytes(encode(ids)),"ordered PNG",hash_bytes(encode(hashes)))


if __name__=="__main__":
    main()
