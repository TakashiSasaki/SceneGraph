"""K4 order and representative independent restoration checks, without any inference."""
import argparse
from collections import Counter

from frame_catalog import schedule, OUT
from replay_inputs import catalog, independent, iter_inputs
from scan_inputs import DATASETS, EXP, HERE, encode, frames, hash_bytes, require, write_once


def check_k4(dataset):
    _,table=catalog()
    selected = [r for r in table if r["dataset"]==dataset and "K2" in r["selected"]]
    order = []
    for cid in dict.fromkeys(r["clip_id"] for r in selected):
        order.extend(schedule([r for r in selected if r["clip_id"]==cid],"K4"))
    presented=[]
    def callback(data):
        # Sole argument is an image. It carries neither time nor previous predictions.
        presented.append(hash_bytes(data))
        return presented[-1]
    restored=list(independent(dataset,callback))
    require(presented==[r["sha256"] for r in order],"not shuffled within clips")
    require([(r["frame_id"],h) for r,h in restored]==[(r["frame_id"],r["sha256"]) for r in selected],
            "not restored to K2 timeline")
    for (current,_),frozen in zip(restored,frames.lines(EXP/f"inputs/{dataset}.jsonl"),strict=True):
        require(current == (dict(frozen,path=None) if current["path"] is None else frozen),
                "K4 independent metadata differs from original K2 "+current["frame_id"])
    return dict(count=len(order),moved=sum(a["frame_id"]!=b["frame_id"] for a,b in zip(order,selected,strict=True)),
                presented_digest=hash_bytes(encode(presented)),restored_digest=hash_bytes(encode([h for _,h in restored])))


def checks():
    meta,table=catalog()
    probes=[]
    for cid,clip in meta["clips"].items():
        group=[r for r in table if r["clip_id"]==cid]
        # Each video has an archived K2 plus at least one frame outside K2.
        # If the first outside frame is in the EgoViz complement, verify that encoding as well.
        for row in (group[0],next(r for r in group if r["storage"]!="K2")):
            fid=row["frame_id"]
            (r,bytes_),=iter_inputs(clip["dataset"],"K3",cid,frame_id=fid,force=True,pixels=True)
            require(hash_bytes(bytes_)==row["sha256"]==r["sha256"] and r["path"] is None,
                    "original restoration "+fid)
            probes.append(dict(frame_id=fid,storage=row["storage"],t_ms=r["t_ms"],sha256=row["sha256"],
                               rgb_sha256=row["rgb_sha256"]))
    print("Original restoration",len(probes),flush=True)
    k4={dataset:check_k4(dataset) for dataset in DATASETS}
    return dict(code=frames.digest(HERE/"replay_controls.py"),catalog=frames.digest(OUT/"lock.json"),
                mode="PNG SHA-256 callback only",K4=k4,restored=probes,
                samples=Counter(r["storage"] for r in probes),inference_runs=0)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save",action="store_true")
    a=ap.parse_args()
    result=checks()
    file=OUT/"replay.json"
    blob=encode(result)+b"\n"
    if a.save:
        write_once(file,blob)
    require(file.read_bytes()==blob,"different controls")
    print("Independent K4",result["K4"],"restoration",result["samples"])
