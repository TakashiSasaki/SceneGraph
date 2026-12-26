"""Verify or restore the 2,100 K2 PNGs and 177 extra deadline inputs directly from 14 video files."""
import argparse
from collections import Counter,defaultdict
import re
import sys

from restore import ROOT, require, sha

EX=ROOT/"experiments/016"
GAP=EX/"k2_deadline"
sys.path.insert(0,str(EX/"frame_inputs"))
import replay_inputs as decoder
import frames

COUNTS={"tum":(1185,63),"ego":(915,114)}


def sources(ds):
    meta=frames.load(EX/(ds+"_sources.json"))
    require(meta["license"]=="CC BY 4.0" and len(meta["clips"])==dict(tum=6,ego=8)[ds],"source list")
    return meta["clips"]


def video(clip,ds):
    name=clip["clip_id"]+".avi" if ds=="tum" else clip["original"]+".mp4"
    require(re.fullmatch(r"freiburg[123]_[a-z0-9_]+\.avi"if ds=="tum"else r"[a-f0-9]{32}\.mp4",name),
            "movie name")
    path=ROOT/(".local/data/"+ds+"016")/name
    require(path==path.resolve()==(EX/clip["path"]).resolve() and path.is_file() and not path.is_symlink()
            and path.stat().st_size==clip["bytes"] and sha(path)==clip["sha256"],"movie "+name)
    return path


def inputs(ds):
    return (list(frames.lines(EX/("inputs/"+ds+".jsonl"))),
            list(frames.lines(GAP/("plan/deadline-gap-"+ds+"-v1.jsonl"))))


def group(ds,table):
    records=inputs(ds)
    require(tuple(map(len,records))==COUNTS[ds],"selection size")
    chosen=defaultdict(dict)
    for i,batch in enumerate(records):
        for r in batch:
            k=r["frame_id"]
            ref=table[k]
            require(ref["dataset"]==ds and ref["clip_id"]==r["clip_id"] and
                    ref["storage"]==("K2" if not i else "stream") and
                    ref["t_ms"]==r["t_ms"] and ref["sha256"]==r["sha256"] and
                    (("K2"in ref["selected"])== (not i)) and k.replace(":","_")==r["id"],
                    "unregistered frame "+k)
            ident=r["id"]
            require(re.fullmatch(r"(?:freiburg[123]_[a-z0-9_]+|ego_[0-9a-f]{12})_[0-9]{8}",ident),
                    "unsafe frame name")
            directory=GAP/".local/frames" if i else ROOT/(".local/data/"+ds+"016/K2")
            path=directory/(ident+".png")
            require(path==ROOT/r["path"] and path==path.resolve() and path.is_relative_to(ROOT)
                    and not path.is_symlink(),"pixel path "+ident)
            by_number=chosen[r["clip_id"]]
            require(ref["number"]not in by_number,"duplicate frame")
            by_number[ref["number"]]=(ref,path)
    require(set(chosen)=={v["clip_id"]for v in sources(ds)},"clip coverage")
    return chosen


def check_frame(path,data,ref,store):
    require(decoder.hash_bytes(data)==ref["sha256"] and len(data)==ref["bytes"],"bad packet "+ref["frame_id"])
    if not path.exists()and store:
        path.parent.mkdir(exist_ok=True,parents=True)
        require(path.resolve()==path and not path.is_symlink(),"redirected destination")
        with path.open("xb") as f:
            f.write(data)
    if path.exists():
        require(path.is_file() and sha(path)==ref["sha256"],"stored input does not match "+str(path))


def replay(ds,*,store=False,subset=None):
    _,items=decoder.catalog()
    table={x["frame_id"]:x for x in items}
    require(len(items)==len(table)==16862,"frame universe")
    chosen=group(ds,table)
    require(subset is None or subset in chosen,"unknown clip")
    count=Counter()
    size=0
    for clip in sources(ds):
        cid=clip["clip_id"]
        if subset and cid!=subset:
            continue
        video(clip,ds)
        by=chosen[cid]
        pending={n:pair[0]for n,pair in sorted(by.items())}
        seen=set()
        for n,data in decoder.regenerated(clip,pending,pixels=True):
            ref,path=by[n]
            require(n not in seen,"duplicate image")
            seen.add(n)
            check_frame(path,data,ref,store)
            count[ref["storage"]]+=1
            size+=len(data)
        require(seen==by.keys(),"missing "+cid)
        print(cid,len(seen),"frames verified",flush=True)
    if not subset:
        require((count["K2"],count["stream"])==COUNTS[ds],"wrong counts")
    print(ds,dict(count),size,"bytes",flush=True)
    return count,size


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset",choices=[*COUNTS,"all"])
    p.add_argument("--clip",help="one clip of the selected dataset")
    p.add_argument("--store",action="store_true",help="create only missing registered PNG files")
    args=p.parse_args()
    require(not args.clip or args.dataset!="all","choose a dataset for one clip")
    for dataset in COUNTS if args.dataset=="all" else [args.dataset]:
        replay(dataset,store=args.store,subset=args.clip)
