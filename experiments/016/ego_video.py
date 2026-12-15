"""Remux only the left RGB H.264 frames from a source MCAP, preserve original timing."""
from fractions import Fraction
import io
import os
import sys
import argparse
from pathlib import Path
from collections import Counter
from frames import HERE,save,digest,load,catalog,lines,decode
sys.path.insert(0,str(HERE/".local/mcap"))
from mcap.reader import make_reader
from mcap_protobuf.decoder import DecoderFactory
import av
from ego_media import CLIPS, LOCAL

TOPIC="/ego/zed_head/left/image/compressed"
ROOT=HERE.parents[1]


def packets(path):
    with path.open("rb") as stream:
        reader=make_reader(stream,validate_crcs=True,decoder_factories=[DecoderFactory()])
        for msg in reader.iter_decoded_messages(topics=[TOPIC]):
            v=msg.decoded_message
            t=v.timestamp.seconds*10**9+v.timestamp.nanos
            if v.format!="h264" or msg.channel.topic!=TOPIC:
                raise ValueError("unexpected stream")
            yield t,msg.message.log_time,v.data


def persist(path,rows):
    if path.exists():
        if list(lines(path))!=rows:
            raise ValueError("different rows "+str(path))
    else:
        save(path,rows,many=True)


def remux(cid):
    source=LOCAL/(cid+".mcap")
    out=LOCAL/(cid+".mp4")
    timeline=LOCAL/(cid+".jsonl")
    temp=out.with_suffix(".part.mp4")
    rows=[]
    base=Fraction(1,10**6)
    if not out.exists():
        with av.open(str(temp),"w") as mov:
            for i,(stamp,logged,data) in enumerate(packets(source)):
                if not i:
                    start=stamp
                    with av.open(io.BytesIO(data),format="h264") as sample:
                        track=mov.add_stream_from_template(sample.streams.video[0])
                        track.time_base=base
                pts=round((stamp-start)/1000)
                if rows and pts<=rows[-1]["pts_us"]:
                    raise ValueError(f"nonmonotonic camera timestamps: {i}")
                row=dict(number=i,pts_us=pts,timestamp_ns=stamp,log_time_ns=logged)
                packet=av.Packet(data)
                packet.pts=pts
                packet.dts=pts
                packet.time_base=base
                packet.stream=track
                mov.mux(packet)
                rows.append(row)
        persist(timeline,rows)
        os.replace(temp,out)
    rows=list(lines(timeline))
    with av.open(str(out)) as sample:
        pts=[round(f.pts*f.time_base*1000000) for f in sample.decode(video=0)]
    if not pts or pts!=[r["pts_us"] for r in rows]:
        raise ValueError(f"decoding/timestamp mismatch: {len(pts)}, {len(rows)}")
    print(cid,len(pts),pts[-1],flush=True)
    return dict(camera_id="head_left",kind="video",offset_ms=0,clip_id="ego_"+cid[:12],
        path=os.path.relpath(out,HERE).replace("\\","/"),sha256=digest(out),bytes=out.stat().st_size,
        original=cid,topic=TOPIC,timeline_sha256=digest(timeline),time_scope="relative to this clip only")


def prepare():
    records=load(HERE/"ego_attribution.json")
    clips=[]
    for r in records["files"]:
        cid=r["chunk_id"]
        if digest(LOCAL/(cid+".mcap"))!=r["sha256"]:
            raise ValueError("different source "+cid)
        clip=remux(cid)
        clip.update(scene_id=r["group_id"],session_id=r["sequence_id"])
        clips.append(clip)
    config=dict(split="development",clips=clips,credit=records["credit"],license=records["license"],
        attribution_source=records["source"],license_url=records["license_url"],modifications=records["changes"])
    p=HERE/"ego_sources.json"
    if not p.exists():
        save(p,config)
    if load(p)!=config:
        raise ValueError("different manifest")
    rows=[dict(f,size=list(f["size"])) for f in catalog(p)]
    persist(HERE/"ego_frames.jsonl",rows)
    inputs=[]
    target=LOCAL/"K2"
    target.mkdir(exist_ok=True)
    for clip in clips:
        cid=clip["clip_id"]
        byid={f["number"]:f for f in rows if f["clip_id"]==cid and "K2" in f["selected"]}
        for n,t,im,_ in decode(HERE,clip):
            if n not in byid:
                continue
            import hashlib
            r=byid[n]
            if hashlib.sha256(im.tobytes()).hexdigest()!=r["rgb_sha256"] or t!=r["t_ms"]:
                raise ValueError("wrong frame")
            ident=f"{cid}_{n:08d}"
            file=target/(ident+".png")
            if not file.exists():
                tmp=file.with_suffix(".part")
                im.save(tmp,format="PNG",compress_level=1)
                os.replace(tmp,file)
            from PIL import Image
            with Image.open(file) as img:
                if img.tobytes()!=im.tobytes():
                    raise ValueError("different PNG data")
            inputs.append(dict(id=ident,sha256=digest(file),path=file.relative_to(ROOT).as_posix(),
                            clip_id=cid,frame_id=r["frame_id"],time_s=t/1000,t_ms=t))
        print("export",cid,len(byid),flush=True)
    persist(HERE/"inputs/ego.jsonl",inputs)
    print(Counter(k for r in rows for k in r["selected"]),len(inputs))


if __name__=="__main__":
    if "first" in sys.argv[1:]:
        remux(CLIPS[0])
    else:
        prepare()
