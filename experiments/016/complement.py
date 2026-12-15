"""Complete the detector sample for one clip. Keep the existing K2 outputs as a separate run."""
import argparse
import io
import os
import re
import sys
from PIL import Image
from pathlib import Path
from frames import decode,lines,load
import recognition as r
from recognition import HERE,ROOT,sha,digest,write,read,lock

DATA=HERE/".local/complement"
MOVIES=HERE/"ego_sources.json"
INDEX=HERE/"ego_frames.jsonl"
CLIP="ego_7115c084e3af"


def frozen():
    clip,=[x for x in load(MOVIES)["clips"] if x["clip_id"]==CLIP]
    ref=[x for x in lines(INDEX) if x["clip_id"]==CLIP]
    if len(ref)!=570 or any(x["number"]!=i or x["video_sha256"]!=clip["sha256"] for i,x in enumerate(ref)):
        raise ValueError("unexpected clock")
    return clip,ref


def expand():
    clip,ref=frozen()
    frames=[]
    with lock(DATA/"writer.lock"):
        for i,t,im,meta in decode(HERE,clip):
            f=ref[i]
            if (meta["pts"]!=f["pts"] or meta["time_base"]!=f["time_base"] or t!=f["t_ms"]
                    or digest(im.tobytes())!=f["rgb_sha256"]):
                raise ValueError("original pixels or PTS changed")
            if "K2" in f["selected"]:
                continue
            ident=f"{CLIP}_{i:08d}"
            path=DATA/(ident+".png")
            if not path.exists():
                out=io.BytesIO()
                im.save(out,format="PNG",compress_level=1)
                write(path,out.getvalue())
            with Image.open(path) as verify:
                if verify.size!=im.size or verify.tobytes()!=im.tobytes():
                    raise ValueError("different RGB")
            frames.append(dict(id=ident,path=path.relative_to(ROOT).as_posix(),sha256=sha(path),
                               clip_id=CLIP,frame_id=f["frame_id"],time_s=t/1000,t_ms=t))
            if len(frames)%50==0:
                print("Verified",len(frames),flush=True)
        if len(frames)!=510 or i+1!=len(ref):
            raise ValueError("incomplete source")
        target=DATA/"box-gap.json"
        result=dict(clip=CLIP,sources=sha(MOVIES),timeline=sha(INDEX),images=frames,excluded="K2")
        if target.exists():
            if result!=read(target):
                raise ValueError("changed output")
        else:
            write(target,result)


def checked():
    clip,ref=frozen()
    batch=read(DATA/"box-gap.json")
    if batch["sources"]!=sha(MOVIES) or batch["timeline"]!=sha(INDEX):
        raise ValueError("changed configuration")
    rows=batch["images"]
    if len(rows)!=510:
        raise ValueError("missing input")
    for x,f in zip(rows,[q for q in ref if "K2" not in q["selected"]],strict=True):
        path=ROOT/x["path"]
        if (x["frame_id"]!=f["frame_id"] or x["t_ms"]!=f["t_ms"] or x["clip_id"]!=CLIP
            or path.resolve().parent!=DATA or sha(path)!=x["sha256"]):
            raise ValueError("frame identity error")
    return rows


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("stages",nargs="+",choices=["extract","prepare","D","Q","G","verifyQ","verifyG"])
    args=parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",args.run):
        raise ValueError("bad name")
    DATA.mkdir(parents=True,exist_ok=True)
    if args.stages==["extract"]:
        expand()
    elif "extract" in args.stages:
        raise ValueError("extract separately")
    else:
        rows=checked()
        args.dataset="ego"
        args.selection="complement-"+sha(Path(__file__))[:16]
        r.sources=lambda name,selection:rows
        r.run(args)
