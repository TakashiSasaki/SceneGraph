"""Continuous K2 primary input or an explicitly registered subsample. One clip per run."""
import argparse
from pathlib import Path
import sys
import re
import recognition as base
from sg_log import read,write,digest,sha,stream_rows,ROOT

HERE=Path(__file__).resolve().parent


def subset(name,cid,sampling):
    rows=[r for r in stream_rows(HERE/"inputs"/(name+".jsonl")) if r["clip_id"]==cid]
    if not rows or len(set(r["frame_id"] for r in rows))!=len(rows):
        raise ValueError("unknown or duplicate frames")
    if rows!=sorted(rows,key=lambda r:(r["t_ms"],r["frame_id"])):
        raise ValueError("input chronology")
    if sampling=="anchor":
        rows=[rows[i] for i in sorted({round(k*(len(rows)-1)/7) for k in range(8)})]
    elif sampling!="K2":
        raise ValueError("unknown schedule")
    for r in rows:
        path=(ROOT/r["path"]).resolve()
        if not path.is_relative_to(ROOT) or sha(path)!=r["sha256"]:
            raise ValueError("invalid image")
    return rows


def run(args):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",args.run):
        raise ValueError("run name")
    rows=subset(args.dataset,args.clip,args.sampling)
    dest=HERE/"runs"/args.run/"trajectory.json"
    settings=dict(dataset=args.dataset,clip=args.clip,sampling=args.sampling,code=sha(Path(__file__)),
                  count=len(rows),inputs=digest(rows),start=rows[0]["t_ms"],end=rows[-1]["t_ms"])
    if dest.exists():
        if read(dest)!=settings:
            raise ValueError("run drift")
    else:
        write(dest,settings)
    args.selection=args.sampling+"-"+args.clip
    base.sources=lambda dataset,selection: rows
    base.run(args)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("dataset",choices=["tum","ego"])
    p.add_argument("clip")
    p.add_argument("sampling",choices=["anchor","K2"])
    p.add_argument("stages",nargs="+",choices=["prepare","Q","G","D","verifyQ","verifyG"])
    run(p.parse_args())
