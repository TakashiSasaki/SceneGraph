"""Verify Internet Archive originals and decode presentation timestamps on CPU."""
import argparse
from hashlib import sha1,sha256
import io
import json
from pathlib import Path
import sys
from urllib.parse import quote

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
LOCAL=HERE/".local"
sys.path.insert(0,str(HERE.parent/".local/video"))
import av
from PIL import Image


def require(ok,message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as f:
        import hashlib
        return hashlib.file_digest(f,"sha256").hexdigest()


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def packed(v):
    return (json.dumps(v,ensure_ascii=False,sort_keys=True,allow_nan=False)+"\n").encode()


def put(path,data,check):
    require(path.resolve()==path and path.is_relative_to(HERE),"unexpected output path")
    if not check and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    require(path.read_bytes()==data,"changed "+str(path))


def fetch(path,url,limit,check,expected=None):
    if not check and not path.exists():
        import requests
        buf=bytearray()
        with requests.get(url,stream=True,timeout=120,
                          headers={"User-Agent":"SceneGraphStorageResearch/1.0 (development samples)"}) as response:
            response.raise_for_status()
            for chunk in response.iter_content(1<<18):
                buf.extend(chunk)
                require(len(buf)<=limit,"download too large")
        if expected:
            require(sha1(buf).hexdigest()==expected,"new upstream file")
        put(path,bytes(buf),False)
    require(path.resolve()==path and path.parent==LOCAL and path.stat().st_size<=limit,"source outside limit")
    if expected:
        require(sha1(path.read_bytes()).hexdigest()==expected,"source hash")


def original(r,check):
    root="https://archive.org/"
    ident=r["item"]
    cid=r["clip_id"]
    url=root+"download/"+ident+"/"
    require(r["split"]=="development" and r["page"]==root+"details/"+ident
            and r["url"]==url+quote(r["filename"]) and r["metadata"]==root+"metadata/"+ident
            and r["licenseurl"].replace("http:","https:") in
            ("https://creativecommons.org/publicdomain/zero/1.0/","https://creativecommons.org/licenses/by/3.0/"),
            "bad source")
    desc=LOCAL/(cid+".json")
    fetch(desc,r["metadata"],1_000_000,check)
    obj=json.loads(desc.read_bytes())
    m=obj["metadata"]
    entry,=(f for f in obj["files"] if f["name"]==r["filename"])
    require(m["identifier"]==ident and all(m[k]==r[k] for k in ("creator","licenseurl","title"))
            and m.get("originalurl")==r["original_page"] and entry["source"]==r["ia_source"]=="original"
            and entry["sha1"]==r["sha1"] and int(entry["size"])==r["bytes"],"distribution metadata drift")
    if r["original_page"]:
        info=r["origin_license"]
        src,=(f for f in obj["files"] if f["name"].endswith(".info.json"))
        require(info["url"]==url+quote(src["name"]) and info["sha1"]==src["sha1"],"missing license record")
        path=LOCAL/(cid+".info.json")
        fetch(path,info["url"],1_000_000,check,info["sha1"])
        values=json.loads(path.read_bytes())
        require(values["license"]==info["value"]=="Creative Commons Attribution license (reuse allowed)"
                and values["uploader"]==m["creator"] and values["id"]==ident.removeprefix("youtube-"),
                "inconsistent attribution")
    path=LOCAL/r["file"]
    fetch(path,r["url"],r["bytes"],check,r["sha1"])
    require(path.stat().st_size==r["bytes"] and sha(path)==r["sha256"],"wrong original")
    return path


def extract(record,check,used):
    path=original(record,check)
    cid=record["clip_id"]
    times=record["sample_ms"][:]
    require(6<=len(times)<=12 and times==sorted(set(times)),"bad sampling")
    first=None
    last=-1
    samples=[]
    regressions=[]
    trace=sha256()
    with av.open(str(path)) as src:
        src.streams.video[0].codec_context.thread_count=2
        for i,frame in enumerate(src.decode(video=0)):
            require(frame.pts is not None and not frame.rotation,"missing timestamp or unexpected rotation")
            now=frame.pts*frame.time_base
            if first is None:
                first=now
            ms=round((now-first)*1000)
            if ms<last:
                require(not times and ms>record["sample_ms"][-1],"decreasing timestamp in sampled interval")
                regressions.append(dict(frame=i,previous_ms=last,current_ms=ms))
            last=ms
            trace.update(f"{i} {frame.pts} {frame.time_base} {ms}\n".encode())
            if not times or ms<times[0]:
                continue
            target=times.pop(0)
            image=frame.to_image()
            rgb=sha256(image.tobytes()).hexdigest()
            require(rgb not in used and ms-target<150,"repeated frame or gap")
            used.add(rgb)
            name=f"{cid}_{i:08d}"
            output=LOCAL/"frames"/(name+".png")
            buf=io.BytesIO()
            image.save(buf,format="PNG",compress_level=4)
            put(output,buf.getvalue(),check)
            with Image.open(output) as actual:
                require(actual.mode=="RGB" and sha256(actual.tobytes()).hexdigest()==rgb,"RGB mismatch")
            samples.append(dict(id=name,clip_id=cid,frame_id=name.replace("_",":"),t_ms=ms,
                           time_s=float(now-first),sha256=sha(output),path=output.relative_to(ROOT).as_posix(),
                           number=i,pts=frame.pts,time_base=str(frame.time_base),first=str(first),requested_ms=target,
                           rgb_sha256=rgb,width=image.width,height=image.height,split="development",
                           video_sha256=record["sha256"]))
    require(not times,"missing samples")
    return samples,dict(clip_id=cid,frames=i+1,first=str(first),last_ms=last,clock_sha256=trace.hexdigest(),
                        regressions_after_samples=regressions)


def main(check):
    sources=rows(HERE/"attribution.jsonl")
    other=HERE.parent/"independent_media"
    prior=rows(other/"attribution.jsonl")
    old=rows(other/"sample_frames.jsonl")
    require(len(prior)==11 and len(old)==36 and len(sources)==3 and sum(r["bytes"] for r in sources)<500_000_000,
            "unexpected media inventory")
    for key in ("creator","item","sha256"):
        keys={r[key].casefold() for r in sources}
        require(len(keys)==len(sources) and not keys.intersection(r[key].casefold() for r in prior),"overlap "+key)
    used={x["rgb_sha256"] for x in old}
    items=[]
    clocks=[]
    for r in sources:
        data,clock=extract(r,check,used)
        items.extend(data)
        clocks.append(clock)
        print(clock["clip_id"],clock["frames"],len(data),flush=True)
    require(len(items)==30,"frame count")
    put(HERE/"sample_frames.jsonl",b"".join(packed(x) for x in items),check)
    keys=("id","frame_id","clip_id","t_ms","time_s","sha256","path")
    put(HERE/"inputs/nested.jsonl",b"".join(packed({k:x[k] for k in keys}) for x in items),check)
    report=dict(split="development",media_bytes=sum(r["bytes"] for r in sources),
                png_bytes=sum((ROOT/x["path"]).stat().st_size for x in items),
                videos=clocks,inputs=sha(HERE/"inputs/nested.jsonl"),schedule=sha(HERE/"sample_frames.jsonl"),
                sources=sha(HERE/"attribution.jsonl"),prior_attribution=sha(other/"attribution.jsonl"),
                prior_samples=sha(other/"sample_frames.jsonl"),exact_media_overlap=0,exact_sample_rgb_overlap=0,
                prior_files=len(prior),prior_images=len(old),decoder=av.__version__)
    put(HERE/"verification.json",packed(report),check)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    main(parser.parse_args().check)
