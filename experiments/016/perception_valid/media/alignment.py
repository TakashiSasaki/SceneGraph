"""Check decoded clocks after blind extraction. Never print individual annotation values."""
import argparse
from fractions import Fraction
import json

from decode import HERE,DATA,av,source,digest,pack,store,manifest,require,frames

FIELDS = {"id","clip","frame","pts","time_base","t_us","detection","path","sha256","rgb_sha256",
          "width","height"}


def check_clock(rows,samples,clip,n,size):
    require(len(rows)==n and n>0,"timeline length "+clip)
    origin = previous = None
    expected = set()
    for i,row in enumerate(rows):
        term = Fraction(row["time_base"])
        stamp = row["pts"]*term
        if origin is None:
            origin = stamp
        require(term>0 and row["frame"]==i and (previous is None or stamp>previous)
                and round((stamp-origin)*1_000_000)==row["t_us"],"wrong PTS "+clip)
        previous = stamp
        sample = samples.get((clip,i))
        if i%15==0 or i==n-1:
            expected.add((clip,i))
            ident = f"{clip}_{i:06d}"
            require(sample is not None and set(sample)==FIELDS and
                    sample==dict(clip=clip,detection=(i%30==0 or i==n-1),**row)
                    and type(sample["detection"]) is bool and row["id"]==ident and
                    row["path"]==".local/frames/"+ident+".jpg" and [row["height"],row["width"]]==size,
                    "wrong sample "+clip)
        else:
            require(sample is None and set(row)=={"frame","pts","time_base","t_us"},
                    "unexpected intervening sample "+clip)
    return expected


def compare(rows,timeline,clip):
    count = max_error = 0
    last = -1
    for row in rows:
        require(len(row["frame_ids"])==len(row["timestamps"]),"unpaired marks "+clip)
        for frame,stamp in zip(row["frame_ids"],row["timestamps"],strict=True):
            require(type(frame) is int and 0<=frame<len(timeline),"out-of-range mark "+clip)
            last = max(last,frame)
            max_error = max(max_error,abs(timeline[frame]["t_us"]-stamp))
            count += 1
    require(count>0 and max_error<15000,"missing marks or clock drift "+clip)
    return count,last,max_error


def verify(save=False):
    raw = (HERE/"inputs.jsonl").read_bytes()
    samples = list(map(json.loads,raw.splitlines()))
    reproduction = json.loads((HERE/"reproduction.json").read_bytes())
    annotations = (HERE/".local/reference.jsonl").read_bytes()
    selection = json.loads((HERE/"sampling.json").read_bytes())
    names = frames.digest(HERE/"selected_ids.txt")
    require(selection["split"]=="valid" and selection["reference"]==digest(annotations) and selection["video_ids"]==names and
            reproduction["selected_ids"]==names and reproduction["inputs"]==digest(raw) and
            reproduction["fetch_receipt"]==frames.digest(HERE/"fetch_receipt.json") and
            reproduction["overlap"]==frames.digest(HERE/"overlap.json"),"changed registration")
    truth = list(map(json.loads,annotations.splitlines()))
    db = {x["video"]:x for x in truth}
    videos = manifest()
    require(set(db)=={v["id"] for v in videos}==set(reproduction["clips"]) and
            len(truth)==len(db),"different video lists")
    retained = {(v["clip"],v["frame"]):v for v in samples}
    require(len(retained)==len(samples)==reproduction["count"] and
            sum(x["detection"] for x in samples)==reproduction["detection"],"duplicate or missing input")
    output,exceptions = {},{}
    ordered = []
    for v in videos:
        clip = v["id"]
        metadata = db[clip]["metadata"]
        stats = reproduction["clips"][clip]
        path = source(v,DATA)
        timeline = (HERE/".local/pts"/(clip+".jsonl")).read_bytes()
        require(digest(timeline)==stats["timeline"] and stats["source"]==v["sha256"],
                "changed clip or timeline "+clip)
        rows = list(map(json.loads,timeline.splitlines()))
        with av.open(str(path)) as media:
            stream = media.streams.video[0]
            size = [stream.codec_context.height,stream.codec_context.width]
            n = stream.frames
        require(n==stats["frames"] and size==metadata["resolution"],"count or orientation "+clip)
        keys = sorted(check_clock(rows,retained,clip,n,size))
        require(len(keys)==stats["saved"] and sum(retained[k]["detection"] for k in keys)==stats["detection"]
                and stats["last_us"]==rows[-1]["t_us"],"incorrect sample count "+clip)
        for k in keys:
            sample = retained[k]
            require(frames.digest(HERE/sample["path"])==sample["sha256"],"JPEG changed "+clip)
        ordered.extend(keys)
        count,last,err = compare(db[clip]["object_tracking"],rows,clip)
        actions,_,err_a = compare([a for a in db[clip]["action_localisation"]
                                   if a["label_id"] in (38,46,53)],rows,clip)
        if metadata["num_frames"]!=n:
            exceptions[clip] = dict(public=metadata["num_frames"],decoded=n,mp4_samples=n,
                                   last_track_frame=last,max_track_error_us=err)
        output[clip] = dict(mp4=n,public=metadata["num_frames"],track_marks=count,max_track_error_us=err,
                            action_marks=actions,max_action_error_us=err_a)
    require(ordered==list(retained),"changed input order")
    summary = {k:(max if k.startswith("max") else sum)(r[k] for r in output.values())
               for k in next(iter(output.values()))}
    require(summary["mp4"]==reproduction["decoded"],"wrong decoded total")
    store(HERE/"frame_exceptions.json",pack(exceptions),save)
    store(HERE/"alignment.json",pack(dict(summary=summary,clips=output,exceptions=exceptions)),save)
    print("verified",summary,"frame exception IDs",sorted(exceptions))
    return output


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    verify(p.parse_args().save)
