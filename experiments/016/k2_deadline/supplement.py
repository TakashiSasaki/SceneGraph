"""Prepare only the off-K2 delta. Only the explicit D command is a future GPU step."""
from collections import defaultdict
from contextlib import nullcontext
import argparse
import os
from types import SimpleNamespace
import sys
from unittest.mock import patch

GPU_CLI = __name__=="__main__" and sys.argv[1:2]==["D"]
# scan_inputs and the CPU ranker disable CUDA. Preserve the caller's environment only
# when the future D process is deliberately invoked.
with patch.dict(os.environ,{}) if GPU_CLI else nullcontext():
    from selection import HERE,LOCAL,EXP,ROOT,BOX,inputs,require,packets,digest,read,sha,packed
    from retrieval import Archive,by_frame,base,D,detector,execute,rank,check_png
    from register import PLAN

COUNTS = {"tum":63,"ego":114}


class Paths:
    parent = EXP.parent

    def __truediv__(self,name):
        require(name=="runs","unexpected recognition access")
        return LOCAL/name


def name(ds):
    require(ds in COUNTS,"unknown dataset")
    return "deadline-gap-"+ds+"-v1"


def delta(ds):
    clips,_,_,index = inputs()
    reg = read(PLAN/"registry.json")
    requested = rank.rows_from(PLAN/"inputs.jsonl.gz")
    require(reg["inputs"]==digest(requested) and reg["scope"]==list(D)
            and reg["catalog"]==sha(EXP/"frame_inputs/reports/lock.json"), "registration changed")
    grouped = defaultdict(list)
    for item in requested:
        if item["dataset"]!=ds or item["mode"]!="additional" or item["source"]:
            continue
        f = index[item["frame_id"]]
        require(all(item[k]==f[k] for k in ("dataset","clip_id","sha256","rgb_sha256","t_ms"))
                and f["clip_id"]!=BOX and f["storage"]=="stream" and "K2" not in f["selected"]
                and any(k=="causal" for k,q in item["selected"]), "invalid delta frame")
        grouped[f["clip_id"]].append(f)
    ids = {f["frame_id"] for rows in grouped.values() for f in rows}
    require(len(ids)==sum(map(len,grouped.values()))==COUNTS[ds],"incorrect supplement size")
    return [(clips[cid],rows) for cid,rows in grouped.items()]


def records(ds,action):
    data = []
    for clip,rows in delta(ds):
        if action=="extract":
            for meta,raw in packets(clip,rows,pixels=True):
                rank.frozen(LOCAL/"frames"/(meta["id"]+".png"),raw)
        for row in rows:
            ident = row["frame_id"].replace(":","_")
            path = LOCAL/"frames"/(ident+".png")
            if action!="plan":
                require(path.resolve()==path and sha(path)==row["sha256"],"restore the registered input first")
                check_png(path.read_bytes(),row)
            data.append(dict(id=ident,frame_id=row["frame_id"],clip_id=row["clip_id"],t_ms=row["t_ms"],
                             time_s=(row["t_ms"]-row["offset_ms"])/1000,sha256=row["sha256"],
                             path=path.relative_to(ROOT).as_posix()))
    target = PLAN/(name(ds)+".jsonl")
    blob = b"".join(packed(r)+b"\n" for r in data)
    if action=="extract":
        rank.frozen(target,blob)
    if action!="plan":
        require(target.read_bytes()==blob,"different supplement order")
    return data


def launch(ds,rows):
    require(GPU_CLI and (LOCAL/"runs"/name(ds)).resolve()==LOCAL/"runs"/name(ds),
            "use the dedicated D process")
    args = SimpleNamespace(dataset=ds,run=name(ds),selection="fixed_"+digest(rows)[:20],stages=["D"])
    with patch.multiple(base,HERE=Paths(),CONDITIONS=list(D),sources=lambda dataset,selection:rows):
        base.run(args)


def verified(ds,rows):
    src = Archive(LOCAL/"runs"/name(ds))
    require(src.cfg["queries"]==base.VOCAB and src.cfg["conditions"]==list(D) and
            read(src.folder/"manifest.json")["split"]=="development" and
            src.cfg["selection"]=="fixed_"+digest(rows)[:20] and
            src.cfg["sources"]==rows and src.cfg["dataset"]==ds, "different detector run")
    for row in rows:
        for c in D:
            detector(src,row["id"],c)
    src.check_pin()
    return src


def combined(ds,src,action,only=None):
    full = Archive(EXP/"runs"/(ds+"-k2-v1"))
    require(full.cfg["dataset"]==ds and full.cfg["queries"]==base.VOCAB and
            read(full.folder/"manifest.json")["split"]=="development","different full K2 detector")
    _,_,jobs,index = inputs()
    table = by_frame([src,full], index)
    desired = {f["frame_id"] for f in index.values()
               if f["dataset"]==ds and f["clip_id"]!=BOX and "K2" in f["selected"]}
    require(desired<=table.keys(),"missing standard K2 inputs")
    clips = sorted({index[k]["clip_id"] for k in desired})
    require(only is None or only in clips,"unregistered supplemental clip")
    for cid in clips:
        if only and only!=cid:
            continue
        for job in jobs[cid]:
            for variant in ("causal","control") if job["cut"]<4 else ("causal",):
                trial,parts,rows,_ = execute(job,variant,table,action)
                print(trial,len(rows),"ranks verified",flush=True)
    full.check_pin()
    src.check_pin()


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("plan","extract","check","D","verify","build","replay"))
    p.add_argument("dataset",choices=COUNTS)
    p.add_argument("--clip",help="single clip for build/replay")
    a = p.parse_args()
    require(not a.clip or a.action in ("build","replay"),"clip only applies to ranker")
    rows = records(a.dataset,a.action)
    print(a.dataset,len(rows),"frames",len(rows)*len(base.VOCAB),"planned calls",digest(rows),flush=True)
    if a.action=="D":
        launch(a.dataset,rows)
    if a.action in ("verify","build","replay"):
        src = verified(a.dataset,rows)
        if a.action in ("build","replay"):
            combined(a.dataset,src,a.action,a.clip)
