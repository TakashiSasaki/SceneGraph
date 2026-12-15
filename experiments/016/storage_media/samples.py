"""Inspect time-aligned RGB evidence. Do not copy action labels into input manifests."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from PIL import Image

from prepare import HERE, ROOT, WORK, CLIPS, av, data, digest, save, timeline


# Requested times are milliseconds from the head camera's first image.
# Auxiliary wrist views are evidence for inspection only.
TARGETS = {
    "u01":[1200,4300,6600,13300,16500,19000,19450,21800],
    "u02":[0,1300,2100,8000,12000,14500,16200,17900],
    "u03":[24500,30900,32700,34700,37600,39200,40700,43500],
    "u04":[3500,7600,10300,16000,17400,27900,32700,37700,42500,50800],
    "u05":[8000,10800,13500,15600,16400,17700,20800,22200,22900,24000],
    "u01_left":[19000,19450],
    "u02_left":[16200],
    "u03_right":[24500,39800,40600,41600,42200],
    "u04_right":[12700,31100,37800],
    "u04_left":[34500,50800],
    "u05_right":[13500,17700],
}

INPUT_COLUMNS = ("id","clip_id","frame_id","t_ms","time_s","path","sha256")


def save_inputs(records):
    primary = [r for r in records if r["camera_id"]=="head"]
    auxiliary = [r for r in records if r["clip_id"] in ("u03_right","u04_left","u04_right")]
    if len(primary)!=44 or len(auxiliary)!=10:
        raise ValueError("unexpected head or auxiliary sample count")
    for name,rows in (("inputs.jsonl",primary),("wrist_inputs.jsonl",auxiliary)):
        save(HERE/name,[{k:r[k] for k in INPUT_COLUMNS} for r in rows],True)


def image_digest(image):
    return hashlib.sha256(image.tobytes()).hexdigest()


def export(clip):
    cid = clip["clip_id"]
    times = TARGETS.get(cid,[])
    if not times:
        return []
    parent = cid.split("_")[0]
    origin = timeline(parent,"head")[0]["timestamp_ns"]
    camera = clip["camera_id"]
    rows = timeline(parent,camera)
    path = HERE/clip["path"]
    if (digest(path)!=clip["sha256"] or digest(path.with_suffix(".jsonl"))!=clip["timeline_sha256"]
            or len(rows)!=clip["frames"]):
        raise ValueError("source drift " + cid)
    chosen = {}
    for ms in times:
        n = min(range(len(rows)),key=lambda i:abs(rows[i]["timestamp_ns"]-origin-ms*10**6))
        if n in chosen or abs(rows[n]["timestamp_ns"]-origin-ms*10**6)>40_000_000:
            raise ValueError("unmatched time " + cid)
        chosen[n] = ms
    output = []
    with av.open(str(path)) as movie:
        movie.streams.video[0].codec_context.thread_count = 2
        for i,frame in enumerate(movie.decode(video=0)):
            if i not in chosen:
                continue
            original = rows[i]
            pts = round(frame.pts*frame.time_base*10**6)
            if i!=original["number"] or pts!=original["pts_us"]:
                raise ValueError("timeline changed " + cid)
            ident = f"{cid}_{i:08d}"
            path_png = WORK/"frames"/(ident+".png")
            im = frame.to_image().convert("RGB")
            rgb = image_digest(im)
            if not path_png.exists():
                path_png.parent.mkdir(parents=True,exist_ok=True)
                with path_png.open("xb") as file:
                    im.save(file,format="PNG",compress_level=1)
            with Image.open(path_png) as stored:
                if stored.mode!="RGB" or image_digest(stored)!=rgb or list(stored.size)!=clip["size"]:
                    raise ValueError("PNG pixels changed " + ident)
            thumb = WORK/"thumbs"/(ident+".jpg")
            if not thumb.exists():
                thumb.parent.mkdir(parents=True,exist_ok=True)
                im.thumbnail((480,300))
                with thumb.open("xb") as file:
                    im.save(file,format="JPEG",quality=90,subsampling=0)
            delta = original["timestamp_ns"]-origin
            output.append(dict(id=ident,clip_id=cid,camera_id=camera,number=i,frame_id=f"{cid}:{i:08d}",
                         requested_head_ms=chosen[i],head_relative_ns=delta,head_error_ns=delta-chosen[i]*10**6,
                         timestamp_ns=original["timestamp_ns"],pts_us=pts,pts=frame.pts,time_base=str(frame.time_base),
                         t_ms=round(pts/1000),time_s=pts/1e6,source_sha256=clip["sha256"],rgb_sha256=rgb,
                         path=path_png.relative_to(ROOT).as_posix(),sha256=digest(path_png),
                         thumb=thumb.relative_to(HERE).as_posix(),thumb_sha256=digest(thumb)))
            if len(output)==len(times):
                break
    if [r["requested_head_ms"] for r in output]!=times:
        raise ValueError("incomplete sample " + cid)
    print(cid,len(output),"RGB frames verified",flush=True)
    return output


def main():
    heads = data(HERE/"sources.json")
    wrists = data(HERE/"wrist_sources.json")
    for cfg in (heads,wrists):
        if digest(HERE/cfg["attribution"])!=cfg["attribution_sha256"]:
            raise ValueError("credit record changed")
    records = []
    all_clips = heads["clips"]+wrists["clips"]
    for clip in all_clips:
        records.extend(export(clip))
    if len(records)!=sum(map(len,TARGETS.values())) or len({r["id"] for r in records})!=len(records):
        raise ValueError("unexpected input inventory")
    ordered = [r for r in records if r["camera_id"]=="head"]
    save(HERE/"sample_frames.jsonl",records,True)
    save_inputs(records)
    photos = []
    for clip in heads["clips"]:
        frames = [r for r in ordered if r["clip_id"]==clip["clip_id"]]
        metadata = {k:clip[k] for k in ("scene_id","session_id","camera_id","clip_id","offset_ms","time_scope")}
        photos.append(dict(**metadata,kind="photos",photos=[
            dict(path=(ROOT/f["path"]).relative_to(HERE).as_posix(),sha256=f["sha256"],
                 relative_ms=f["t_ms"],rgb_sha256=f["rgb_sha256"],source_frame=f["frame_id"])
            for f in frames]))
    save(HERE/"sample_sources.json",dict(heads,clips=photos))
    save(HERE/"verification.json",dict(clips=len(CLIPS),views=len(all_clips),review_status="AI_needs_review",
         independent_sessions_confirmed=0,physical_ground_truth=False,decoder="PyAV "+av.__version__,
         streams_sha256={f:digest(HERE/f) for f in ("sources.json","wrist_sources.json","attribution.jsonl")},
         samples_sha256={f:digest(HERE/f) for f in ("sample_sources.json","inputs.jsonl","sample_frames.jsonl")},
         decoded_frames=sum(c["frames"] for c in all_clips),head_frames=sum(c["frames"] for c in heads["clips"]),
         source_bytes=sum(item["mcap_bytes"] for item in map(json.loads,
                          (HERE/"attribution.jsonl").read_bytes().splitlines())),
         mp4_bytes=sum(c["bytes"] for c in all_clips),images=len(records),head_samples=len(ordered),
         samples_by_camera=Counter(r["camera_id"] for r in records),
         verified_png_bytes=sum((ROOT/f["path"]).stat().st_size for f in records),
         max_abs_error_ms=max(abs(r["head_error_ns"]) for r in records)/1e6))


if __name__=="__main__":
    main()
