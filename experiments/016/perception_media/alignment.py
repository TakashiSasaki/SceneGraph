"""After blind extraction, verify PTS, all track annotations and target intervals by frame number."""
from fractions import Fraction
import json
import argparse

from pick import HERE,DATA,pack,digest,store
from decode import manifest,frames,av


def verify(save=False):
    samples=(HERE/"inputs.jsonl").read_bytes()
    stats=json.loads((HERE/"reproduction.json").read_bytes())
    limits=json.loads((HERE/"frame_exceptions.json").read_bytes())
    annotations=(HERE/".local/reference.jsonl").read_bytes()
    source=json.loads((HERE/"sampling.json").read_bytes())
    if digest(annotations)!=source["reference"] or stats["inputs"]!=digest(samples):
        raise ValueError("foreign annotations or inputs")
    db={v["video"]:v for v in map(json.loads,annotations.splitlines())}
    retained={(x["clip"],x["frame"]):x for x in map(json.loads,samples.splitlines())}
    if len(retained)!=stats["count"]:
        raise ValueError("duplicate input")
    discrepancy={}
    output={}
    for v in manifest():
        clip=v["id"]
        x=db[clip]
        m=x["metadata"]
        data=stats["clips"][clip]
        path=DATA/"videos"/(clip+".mp4")
        times=(HERE/".local/pts"/(clip+".jsonl")).read_bytes()
        if digest(times)!=data["timeline"] or frames.digest(path)!=v["sha256"] or v["sha256"]!=data["source"]:
            raise ValueError("timeline or video "+clip)
        timeline=list(map(json.loads,times.splitlines()))
        with av.open(str(path)) as media:
            stream=media.streams.video[0]
            n=stream.frames
            size=[stream.codec_context.height,stream.codec_context.width]
        if n!=len(timeline) or data["frames"]!=n or size!=m["resolution"]:
            raise ValueError("frame count or orientation "+clip)
        for i,t in enumerate(timeline):
            current=t["pts"]*Fraction(t["time_base"])
            if i==0:
                t0=current
            if t["frame"]!=i or round((current-t0)*1000000)!=t["t_us"]:
                raise ValueError("PTS "+clip)
            sample=retained.get((clip,i))
            if i%15==0 or i==n-1:
                if sample!=dict(clip=clip,detection=i%30==0 or i==n-1,**t):
                    raise ValueError("wrong sample")
            elif sample:
                raise ValueError("intervening sample")
        def compare(rows):
            marks=[(f,t) for row in rows for f,t in zip(row["frame_ids"],row["timestamps"],strict=True)]
            if any(f<0 or f>=n for f,t in marks):
                raise ValueError("annotation out of range "+clip)
            return len(marks),max(f for f,t in marks),max(abs(timeline[f]["t_us"]-t) for f,t in marks)
        count,last,err=compare(x["object_tracking"])
        actions,_,err_a=compare([a for a in x["action_localisation"] if a["label_id"] in (38,46,53)])
        if max(err,err_a)>=15000:
            raise ValueError("time drift > half a frame "+clip)
        if m["num_frames"]!=n:
            discrepancy[clip]=dict(public=m["num_frames"],decoded=n,mp4_samples=n,last_track_frame=last,max_track_error_us=err)
        output[clip]=dict(mp4=n,public=m["num_frames"],track_marks=count,max_track_error_us=err,
                          action_marks=actions,max_action_error_us=err_a)
    if discrepancy!=limits or db.keys()!=output.keys():
        raise ValueError("unexpected exceptions "+str(discrepancy))
    total={k:(max if k.startswith("max") else sum)(o[k] for o in output.values()) for k in next(iter(output.values()))}
    store(HERE/"alignment.json",pack(dict(summary=total,clips=output,exceptions=discrepancy)),save)
    print(total,discrepancy)
    return output


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--save",action="store_true")
    verify(p.parse_args().save)
