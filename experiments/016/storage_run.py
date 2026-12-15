"""Development-only head and wrist camera samples. Never pass queries or labels to recognition."""
import argparse
from collections import Counter
from pathlib import Path
import re

import recognition as base
from recognition import HERE,ROOT,sha,stream_rows,read,write,digest

DATA=HERE/"storage_media"
TABLES={"head":("inputs.jsonl",44,"a0032402426a65425d1c5af5e35f6b58082c72db593d94f32f5f408986a13362"),
        "wrist":("wrist_inputs.jsonl",10,"5aa581c39d52ddd4a189d38fd1f2d178fbbe8a61ee17cb04617178ffd772217d")}


def checked():
    catalog=list(stream_rows(DATA/"sample_frames.jsonl"))
    refs={x["frame_id"]:x for x in catalog}
    if len(catalog)!=len(refs):
        raise ValueError("ambiguous frame ID")
    groups={}
    for camera,(name,n,expected) in TABLES.items():
        src=DATA/name
        rows=list(stream_rows(src))
        if sha(src)!=expected or len(rows)!=n:
            raise ValueError("input group changed")
        for item in rows:
            ref=refs[item["frame_id"]]
            path=(ROOT/item["path"]).resolve()
            if (not path.is_relative_to((DATA/".local/frames").resolve()) or sha(path)!=item["sha256"]
                or (ref["camera_id"]=="head")!=(camera=="head")
                or set(item)!={"id","frame_id","clip_id","t_ms","time_s","path","sha256"}
                or any(ref[k]!=v for k,v in item.items())
                or abs(item["t_ms"]-ref["pts_us"]/1000)>.501):
                raise ValueError("camera, clock or pixels changed: "+item["id"])
        groups[camera]=rows
    data=groups["head"]+groups["wrist"]
    if len({r["id"] for r in data})!=len(data):
        raise ValueError("ID collision")
    return sorted(data,key=lambda r:(r["clip_id"],r["t_ms"],r["frame_id"]))


def run(args):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",args.run):
        raise ValueError("name")
    rows=checked()
    print(Counter(r["clip_id"] for r in rows),flush=True)
    if not args.stages:
        return
    dest=HERE/"runs"/args.run/"sampling.json"
    cfg=dict(stage="development",design="targeted samples",code=sha(Path(__file__)),
             cameras=sorted(TABLES),sources=digest(rows),frames=sha(DATA/"sample_frames.jsonl"),
             head=sha(DATA/"sources.json"),wrist=sha(DATA/"wrist_sources.json"))
    if dest.exists():
        if read(dest)!=cfg:
            raise ValueError("different sources")
    else:
        write(dest,cfg)
    args.dataset="storage"
    args.selection="targeted_"+digest(cfg)[:16]
    base.sources=lambda dataset,selection: rows
    base.run(args)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("stages",nargs="*")
    args=p.parse_args()
    if set(args.stages)-{"prepare","D","Q","G","verifyQ","verifyG"}:
        raise ValueError("invalid stages")
    run(args)
