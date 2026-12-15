"""Download selected EgoViz-120 clips and losslessly remux three RGB streams on CPU.

All media, including the original MCAPs, stay in storage_media/.local/.
Run from the repository root with the experiment's Python, using -B.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
WORK = HERE/".local"
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent/".local/video"), str(HERE.parent/".local/mcap")]
import av
from mcap.reader import make_reader
from mcap_protobuf.decoder import DecoderFactory
import pyarrow.parquet as pq

BUCKET = "humaidtech/EgoViz-120"
INDEX_HASH = "c83126637cc24a7ac2b3600724b50cf9c53966b9b098acc57d5534e14ade1074"
CLIPS = {"u01":"58a3001e","u02":"880a7a86","u03":"026bd022","u04":"886cf366","u05":"db49277c"}
TOPICS = {"head":"/ego/zed_head/left/image/compressed",
          "left":"/wrist_left/image/compressed","right":"/wrist_right/image/compressed"}
LICENSE = dict(credit="Humaid Tech Inc., EgoViz-120 (2026)",
               source="https://huggingface.co/datasets/humaidtech/EgoViz-120",
               bucket="hf://buckets/"+BUCKET,license="CC BY 4.0",
               license_url="https://creativecommons.org/licenses/by/4.0/",
               changes="Extracted three RGB streams as separate MP4 files without re-encoding. "
                       "Times relative to each camera's first frame, with nanosecond cross-camera offsets. "
                       "Selected frames saved as RGB PNG for inspection. No action labels in model input.")


def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def data(path):
    return json.loads(path.read_bytes())


def encoded(obj):
    return (json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n").encode()


def save(path, obj, many=False):
    content = b"".join(map(encoded,obj)) if many else encoded(obj)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_bytes()!=content:
            raise ValueError("existing record differs " + str(path))
    else:
        with path.open("xb") as f:
            f.write(content)


def fetch(key, path):
    os.environ["HF_HOME"] = str(WORK/"hub")
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_XET_CHUNK_CACHE_SIZE_BYTES"] = "0"
    import huggingface_hub as hf
    if not path.exists():
        part = path.with_suffix(path.suffix+".partial")
        hf.download_bucket_files(BUCKET,[(key,part)],raise_on_missing_files=True,token=False)
        part.rename(path)


def index(download=False):
    path = ROOT/".local/data/ego016/index.parquet"
    if not path.exists():
        path = WORK/"index.parquet"
        if download:
            fetch("index.parquet",path)
    if digest(path)!=INDEX_HASH:
        raise ValueError("EgoViz-120 index changed")
    rows = pq.read_table(path).to_pylist()
    existing = data(HERE.parent/"ego_attribution.json")["files"]
    old = {item["group_id"] for item in existing}
    chosen = {}
    for key,prefix in CLIPS.items():
        row, = [r for r in rows if r["chunk_id"].startswith(prefix)]
        if row["group_id"] in old:
            raise ValueError("existing development session " + key)
        chosen[key] = row
    return chosen


def source(key, row, download=False):
    path = WORK/(CLIPS[key]+".mcap")
    if download:
        fetch(row["mcap_path"],path)
    if path.stat().st_size!=row["mcap_bytes"]:
        raise ValueError("incomplete source " + str(path))
    record = {field:row[field] for field in ("chunk_id","group_id","sequence_id","index",
              "mcap_path","mcap_bytes","start_ts_ms","end_ts_ms","n_frames","duration_s","title")}
    record.update(id=key,mcap_sha256=digest(path),index_sha256=INDEX_HASH,
                  path=path.relative_to(HERE).as_posix(),**LICENSE)
    references = HERE/"attribution.jsonl"
    if references.exists():
        expected = {r["id"]:r for r in map(json.loads,references.read_text(encoding="utf8").splitlines())}
        if expected[key]!=record:
            raise ValueError("changed source or attribution " + key)
    return path,record


def remux(key, path):
    """Preserve per-stream H.264 payloads and packet time offsets, one file per camera."""
    out = WORK/"media"
    out.mkdir(parents=True,exist_ok=True)
    files = {cam:out/f"{key}-{cam}.mp4" for cam in TOPICS}
    timeline = {cam:out/f"{key}-{cam}.jsonl" for cam in TOPICS}
    skip = {cam for cam in TOPICS if files[cam].exists() and timeline[cam].exists()}
    if len(skip)==len(TOPICS):
        return
    rows = {cam:[] for cam in TOPICS}
    streams = {}
    base = Fraction(1,1_000_000)
    topics = {topic:cam for cam,topic in TOPICS.items() if cam not in skip}
    with path.open("rb") as raw, ExitStack() as stack:
        reader = make_reader(raw,validate_crcs=True,decoder_factories=[DecoderFactory()])
        for msg in reader.iter_decoded_messages(topics=list(topics)):
            cam = topics[msg.channel.topic]
            v = msg.decoded_message
            if v.format!="h264":
                raise ValueError("unexpected video format")
            stamp = v.timestamp.seconds*10**9+v.timestamp.nanos
            records = rows[cam]
            if not records:
                mov = stack.enter_context(av.open(str(files[cam].with_suffix(".partial.mp4")),"w"))
                with av.open(io.BytesIO(v.data),format="h264") as sample:
                    stream = mov.add_stream_from_template(sample.streams.video[0])
                    stream.time_base = base
                streams[cam] = mov,stream
            mov,stream = streams[cam]
            pts = round((stamp-records[0]["timestamp_ns"])/1000) if records else 0
            if records and pts<=records[-1]["pts_us"]:
                raise ValueError("non-monotone video time " + key + cam)
            records.append(dict(number=len(records),timestamp_ns=stamp,log_time_ns=msg.message.log_time,
                                pts_us=pts,packet_sha256=hashlib.sha256(v.data).hexdigest()))
            packet = av.Packet(v.data)
            packet.pts = packet.dts = pts
            packet.stream,packet.time_base = stream,base
            mov.mux(packet)
    for cam in TOPICS:
        if cam in skip:
            continue
        if not rows[cam]:
            raise ValueError("empty camera " + cam)
        save(timeline[cam],rows[cam],many=True)
        files[cam].with_suffix(".partial.mp4").rename(files[cam])


def timeline(key,cam):
    path = WORK/"media"/f"{key}-{cam}.jsonl"
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def inspect(key, camera, record):
    path = WORK/"media"/f"{key}-{camera}.mp4"
    track = timeline(key,camera)
    expected = [r["pts_us"] for r in track]
    with av.open(str(path)) as file:
        video = file.streams.video[0]
        video.codec_context.thread_count = 2
        decoded = [round(f.pts*f.time_base*10**6) for f in file.decode(video=0)]
        size = [video.codec_context.width,video.codec_context.height]
    if decoded!=expected or len(decoded)<2 or any(a>=b for a,b in zip(decoded,decoded[1:])):
        raise ValueError("frame count or time mismatch " + key + camera)
    first = track[0]["timestamp_ns"]
    origin = timeline(key,"head")[0]["timestamp_ns"]
    gaps = [b-a for a,b in zip(decoded,decoded[1:])]
    return dict(clip_id=key if camera=="head" else f"{key}_{camera}",kind="video",
                path=path.relative_to(HERE).as_posix(),sha256=digest(path),bytes=path.stat().st_size,
                timeline_sha256=digest(path.with_suffix(".jsonl")),scene_id=record["group_id"],
                session_id=record["sequence_id"],camera_id=camera,topic=TOPICS[camera],
                offset_ms=0,head_offset_ns=first-origin,time_scope="relative to this camera in this clip only",
                frames=len(decoded),size=size,last_pts_us=decoded[-1],max_gap_us=max(gaps),
                gap_over_50ms=sum(x>50000 for x in gaps))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download",action="store_true",help="fetch missing MCAPs anonymously")
    parser.add_argument("--only",nargs="+",choices=list(CLIPS),help="remux specified streams, no final manifests")
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True)
    records = index(args.download)
    attribution,heads,wrists = [],[],[]
    for key in args.only or CLIPS:
        path,record = source(key,records[key],args.download)
        remux(key,path)
        print("remux",key,flush=True)
        if args.only:
            continue
        attribution.append(record)
        for cam in TOPICS:
            clip = inspect(key,cam,record)
            if cam=="head" and clip["frames"]!=record["n_frames"]:
                raise ValueError("unexpected head frame count " + key)
            (heads if cam=="head" else wrists).append(clip)
            print("verified",key,cam,clip["frames"],clip["max_gap_us"],flush=True)
    if not args.only:
        save(HERE/"attribution.jsonl",attribution,many=True)
        common = dict(split="development_storage",attribution="attribution.jsonl",
                      attribution_sha256=digest(HERE/"attribution.jsonl"),**LICENSE)
        save(HERE/"sources.json",dict(clips=heads,**common))
        save(HERE/"wrist_sources.json",dict(clips=wrists,**common))
        print("RGB streams",len(heads),len(wrists),"bytes",sum(c["bytes"] for c in heads+wrists))


if __name__=="__main__":
    main()
