"""Uniform presentation-order frames. No labels, model inference, queue or network access."""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import sys
import time

sys.dont_write_bytecode = True
for _name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[_name] = "1"
HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
ROOT = EXP.parents[1]
DATA = ROOT/".local/data/perception_valid016"
OLD = EXP/"perception_media"
TRAIN = ROOT/".local/data/perception016"
sys.path.insert(0,str(EXP))
import frames
import av
from PIL import Image

PINS = {
    "fetch_receipt.json":"8b25e09fba2de05dec124eb7fba6b3f69e152abf112126cedad344c3e611eeeb",
    "reproduction.json":"29ea31daccbc536bb7fa6a3f2c382b4d8e3eb042550555e106f07cb287b51d61",
    "inputs.jsonl":"59c84c2eaac7e4d596ecfc1c24dd49d96aa6a008bf63775dbd09a8b44f50a1dc",
    "selected_ids.txt":"058b226ed854ac544290d960b9464ada319db5905ce16f233606cd93408c0af7"}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def pack(x):
    return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def digest(b):
    return sha256(b).hexdigest()


def store(path,raw,save):
    require(path.resolve()==path and path.is_relative_to(HERE),"foreign output")
    if save and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    require(path.read_bytes()==raw,"byte mismatch "+path.name)


def manifest(folder=HERE):
    entries = json.loads((folder/"fetch_receipt.json").read_bytes())["videos"]
    names = (folder/"selected_ids.txt").read_text("utf8").splitlines()
    require(0<len(names)<=25 and len(set(names))==len(names) and
            all(re.fullmatch("video_[0-9]+",v) for v in names) and
            sorted(v["id"] for v in entries)==sorted(names),"video list mismatch")
    return entries


def available(wait):
    """Allow prior entries to decode while the acquisition worker publishes later receipt rows."""
    if not wait:
        yield from manifest()
        return
    names = (HERE/"selected_ids.txt").read_text("utf8").splitlines()
    require(0<len(names)<=25 and len(set(names))==len(names)
            and all(re.fullmatch("video_[0-9]+",v) for v in names),"unexpected ID list")
    path = HERE/"fetch_receipt.json"
    done = []
    expires = time.monotonic()+wait
    while len(done)<len(names):
        entries = json.loads(path.read_bytes())["videos"] if path.is_file() else []
        require([v["id"] for v in entries]==names[:len(entries)] and entries[:len(done)]==done,
                "changed receipt prefix")
        if len(entries)>len(done):
            for row in entries[len(done):]:
                done.append(row)
                yield row
            expires = time.monotonic()+wait
        else:
            require(time.monotonic()<expires,"timed out waiting for video acquisition")
            time.sleep(5)
    require(done==manifest(),"final receipt drift")


def source(rec,where):
    path = where/"videos"/(rec["id"]+".mp4")
    require(path.resolve()==path and frames.digest(path)==rec["sha256"],"video changed "+rec["id"])
    return path


def payload(path):
    """Fingerprint all compressed video packets independent of audio and MP4 metadata."""
    h = sha256()
    n = 0
    with av.open(str(path)) as media:
        require(len(media.streams.video)==1,"expected a single video stream")
        for packet in media.demux(video=0):
            if packet.size:
                h.update(packet.size.to_bytes(8,"little"))
                h.update(bytes(packet))
                n += 1
    require(n>0,"empty video payload")
    return dict(sha256=h.hexdigest(),packets=n)


def previous():
    for name,key in PINS.items():
        require(frames.digest(OLD/name)==key,"changed train "+name)
    old = json.loads((OLD/"reproduction.json").read_bytes())
    items = list(frames.lines(OLD/"inputs.jsonl"))
    videos = manifest(OLD)
    require(old["inputs"]==PINS["inputs.jsonl"] and len(old["clips"])==len(videos)==25 and
            len(items)==old["count"]==1204 and len({r["id"] for r in items})==len(items) and
            sum(r["detection"] for r in items)==old["detection"]==620,"wrong train cohort")
    streams = {}
    for v in videos:
        require(v["sha256"]==old["clips"][v["id"]]["source"],"train source mismatch")
        streams[v["id"]] = payload(source(v,TRAIN))
    return videos,items,streams


def jpeg(im):
    buf = io.BytesIO()
    im.save(buf,format="JPEG",quality=95,subsampling=0)
    return buf.getvalue()


def encode(vid,frame,row,save):
    image = frame.to_image()
    require(image.mode=="RGB","different raw pixel format")
    ident = f'{vid}_{row["frame"]:06d}'
    path = HERE/".local/frames"/(ident+".jpg")
    raw = jpeg(image)
    store(path,raw,save)
    row.update(id=ident,path=path.relative_to(HERE).as_posix(),sha256=digest(raw),
               rgb_sha256=digest(image.tobytes()),width=image.width,height=image.height)


def sample(vid,path,save):
    rows = []
    with av.open(str(path)) as media:
        require(len(media.streams.video)==1,"multiple video streams")
        stream = media.streams.video[0]
        stream.codec_context.thread_count = 1
        for i,f in enumerate(media.decode(video=0)):
            require(f.pts is not None and f.time_base and not int(getattr(f,"rotation",0))%360,
                    "missing PTS or rotated frame "+vid)
            ts = f.pts*f.time_base
            if not i:
                t0 = ts
            else:
                require(ts>last,"non-increasing PTS "+vid)
            last = ts
            rows.append(dict(frame=i,pts=f.pts,time_base=str(f.time_base),t_us=round((ts-t0)*1000000)))
            if i%15==0:
                encode(vid,f,rows[-1],save)
        require(rows and len(rows)==stream.frames,"empty or incomplete decode "+vid)
        if "id" not in rows[-1]:
            encode(vid,f,rows[-1],save)
    return rows


def selected(vid,rows):
    return [dict(clip=vid,**r,detection=r["frame"]%30==0 or r["frame"]==len(rows)-1)
            for r in rows if "id" in r]


def main(save=False,wait=0):
    videos = []
    train,prior,train_payload = previous()
    train_ids = {v["id"] for v in train}
    receipts,streams,items = {},{},[]
    for v in available(wait):
        vid = v["id"]
        require(vid not in train_ids,"overlap: "+vid)
        videos.append(v)
        path = source(v,DATA)
        streams[vid] = payload(path)
        rows = sample(vid,path,save)
        pts = b"".join(map(pack,rows))
        store(HERE/".local/pts"/(vid+".jsonl"),pts,save)
        samples = selected(vid,rows)
        items.extend(samples)
        receipts[vid] = dict(source=v["sha256"],frames=len(rows),last_us=rows[-1]["t_us"],
                             timeline=digest(pts),saved=len(samples),detection=sum(r["detection"] for r in samples))
        print(vid,len(rows),len(samples),flush=True)
    from overlap import compare
    comparison,repeats = compare(train,prior,train_payload,videos,items,streams)
    encoded = b"".join(map(pack,items))
    stats = dict(sources={"perception_media/"+n:x for n,x in PINS.items()},
                 prior_files=len(train),prior_rgb=len({r["rgb_sha256"] for r in prior}),
                 collisions=comparison["cross"]["raw_rgb"],within=repeats,
                 av=av.__version__,pillow=Image.__version__,decoded=sum(r["frames"] for r in receipts.values()),
                 clips=receipts,inputs=digest(encoded),count=len(items),detection=sum(r["detection"] for r in items),
                 fetch_receipt=frames.digest(HERE/"fetch_receipt.json"),
                 selected_ids=frames.digest(HERE/"selected_ids.txt"),overlap=digest(pack(comparison)))
    store(HERE/"overlap.json",pack(comparison),save)
    store(HERE/"inputs.jsonl",encoded,save)
    store(HERE/"reproduction.json",pack(stats),save)
    print("verified",stats["decoded"],stats["count"],stats["detection"],"within repeats",len(repeats),digest(encoded))
    if comparison["candidate_ids"]:
        print("review IDs",comparison["candidate_ids"])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--wait-seconds",type=int,default=0,help="wait up to this interval between acquisition rows")
    args = p.parse_args()
    if args.wait_seconds<0:
        p.error("wait must be nonnegative")
    main(args.save,args.wait_seconds)
