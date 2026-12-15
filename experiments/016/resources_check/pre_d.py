"""Read-only R5 check after propose and before D. Does not launch the detector."""
import sys
sys.dont_write_bytecode = True
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import io
import json
import math
from pathlib import Path
import re
import shutil
from statistics import mean

from measure import (ROOT,EXP,RUNS,GIB,END,WARNINGS,check,digest,packed,read,lines,task_rows,allocated)

R5 = [f"{d}-k2-r5-{m}-v2" for d in ("tum","ego") for m in "QG"]
EXTRA = 32*1024  # Sensitivity allowance per call for requests, outputs, journal, and pool.


def cluster_size():
    if sys.platform=="win32":
        import ctypes as c
        x,y,free,n = [c.c_uint32() for _ in range(4)]
        ok = c.windll.kernel32.GetDiskFreeSpaceW(c.c_wchar_p(ROOT.anchor),
            *[c.byref(v) for v in (x,y,free,n)])
        if ok and x.value and y.value:
            return x.value*y.value
    WARNINGS.append("allocation unit unavailable; using 4096 bytes for estimates")
    return 4096


def config(name):
    check(name in R5,"expected K2 R5 run")
    folder = RUNS/name
    man = read(folder/"manifest.json")
    cfg = man["config"]
    check(man["program"]=="staged" and man["split"]=="exploratory" and man["run_id"]==name
          and not cfg["mock"] and cfg["modes"]==["r5-global","r5-local"] and not cfg["tiles"]
          and cfg["max_depth"]==2 and cfg["batch"]==12 and cfg["box"]==.20
          and digest(packed(cfg))==man["config_sha256"], "not the registered R5 modes")
    check(cfg["sources"]==[r for r,_ in lines(EXP/"inputs"/(cfg["dataset"]+".jsonl"))],"source drift")
    for file in ("staged.py","stage_v2.py","detector.py","detector_extras.py","run_detector.py","sg_log.py"):
        path = EXP/file if file.startswith("stage") else EXP.parent/"015"/file
        check(digest(path.read_bytes())==cfg["code"][file],"code drift "+file)
    return cfg


def npz_cost(cluster):
    """Read actual compressed NPZ sizes by token count. Prefer stage_v2 whenever available."""
    import numpy as np
    buckets = defaultdict(list)
    pilots = defaultdict(list)
    summary = {}
    detector = digest((EXP.parent/"015/detector.py").read_bytes())
    request = digest((EXP.parent/"015/run_detector.py").read_bytes())
    runs = [EXP/"objects_transfer/.local/runs/objects-v1",EXP/"objects_transfer/batches/.local/runs/groups-v1",
            RUNS/"box-k2-v1"]
    stage = [RUNS/name for name in [*(f"{k}-{m}-v2" for k in ("render-stage","tum-staged") for m in "QG"),*R5]]
    for folder in runs+stage:
        if not (folder/"artifacts.jsonl").is_file():
            continue
        code = read(folder/"manifest.json")["config"]["code"]
        check((code["detector.py"],code["run_detector.py"])==(detector,request),"different detector")
        samples = []
        for entry,_ in lines(folder/"artifacts.jsonl"):
            if not entry["path"].endswith("/raw.npz"):
                continue
            if folder in stage and not entry["task_id"].startswith("dino/"):
                continue
            path = (folder/entry["path"]).resolve()
            check(path.is_relative_to(folder.resolve()/"raw"),"unknown raw path")
            data = path.read_bytes()
            check(len(data)==entry["size"] and digest(data)==entry["sha256"],"changed NPZ")
            with np.load(io.BytesIO(data),allow_pickle=False) as z:
                size = len(z["input_ids"])
            samples.append(len(data))
            (pilots if folder in stage else buckets)[size].append(allocated(len(data),cluster))
            if len(samples)>=512:
                break
        if samples:
            summary[folder.name] = dict(n=len(samples),minimum=min(samples),mean=mean(samples),maximum=max(samples))
    check(buckets,"missing NPZ calibration")
    estimates = {}
    for n in sorted(set(buckets)|set(pilots)):
        sample = pilots[n] or buckets[n]
        estimates[n] = dict(n=len(sample),mean=mean(sample),high=max(sample),
                            source="R5" if pilots[n] else "same_detector")
    return estimates,summary


def quote(tokens,prices):
    # Next sampled length if missing. Extrapolate beyond it at one 4096-byte allowance per token.
    level = min((n for n in prices if n>=tokens),default=max(prices))
    base = prices[level]
    extra = max(0,tokens-level)*4096
    return base["mean"]+extra,base["high"]+extra,level


def inspect_frame(image,words,completed,encode,prices,cluster):
    """No image output. Repeat measured compressed crop size once per remaining name."""
    w,h = image.size
    rects,names = words["rects"],words["names"]
    check(rects[0]==[0,0,w,h] and len(set(names))==len(names) and
          len(set(map(tuple,rects)))==len(rects), "roots or names changed")
    bill = Counter(frames=1,names=len(names),rects=len(rects),initial=len(names)*len(rects))
    token_counts = Counter()
    quoted = [quote(encode(n+"."),prices) for n in names]
    for i,box in enumerate(rects):
        x,y,r,b = box
        check(all(type(u) is int for u in box) and 0<=x<r<=w and 0<=y<b<=h,"invalid R5 area")
        pending = [k for k in range(len(names)) if (i,k) not in completed]
        if not pending:
            continue
        bill["remaining"] += len(pending)
        if i:
            f = io.BytesIO()
            image.crop(tuple(box)).save(f,format="JPEG",quality=95,subsampling=0)
            size = f.tell()
            bill["local"] += len(pending)
            bill["jpeg_bytes"] += size*len(pending)
            bill["jpeg_rounded"] += allocated(size,cluster)*len(pending)
        for k in pending:
            avg,high,level = quoted[k]
            bill["npz_mean"] += avg
            bill["npz_high"] += high
            token_counts[level] += 1
    return bill,token_counts


def inspect_run(name,cfg,prices,cluster):
    from tokenizers import Tokenizer
    from PIL import Image, __version__
    check(__version__==cfg["packages"]["pillow"],"Pillow version changed")
    folder = RUNS/name
    tasks = task_rows(folder)
    fingerprint = digest(packed(cfg))
    missing = [s["id"] for s in cfg["sources"] if tasks.get("proposed/"+s["id"],{}).get("outcome")!="ok"
               or tasks.get("r5-words/"+s["id"],{}).get("outcome")!="ok"]
    check(not missing,f"propose incomplete for {len(missing)} frames, first {missing[:1]}")
    art = {r["artifact_id"]:r for r,_ in lines(folder/"artifacts.jsonl") if r["task_id"].startswith("r5-words/")}
    weights = ROOT/".local/weights/grounding-dino-tiny/tokenizer.json"
    check(digest(weights.read_bytes())==cfg["weights"]["grounding-dino-tiny/tokenizer.json"],"tokenizer drift")
    tok = Tokenizer.from_file(str(weights))
    complete = defaultdict(set)
    for tid,task in tasks.items():
        if tid.startswith("dino/") and task["state"] in END:
            _,i,k,uid = tid.split("/")
            if "." not in k:
                complete[uid].add((int(i),int(k)))
    total,buckets = Counter(),Counter()
    for src in cfg["sources"]:
        uid = src["id"]
        row = tasks["r5-words/"+uid]
        rec = art[row["response_artifact_id"]]
        path = (folder/rec["path"]).resolve()
        check(path.is_relative_to(folder.resolve()/"raw") and rec["task_id"]==row["task_id"]
              and rec["attempt_id"]==row["selected_attempt_id"] and row["config_sha256"]==fingerprint
              and src["sha256"] in row["input_artifact_ids"],"r5-words source mismatch")
        data = path.read_bytes()
        check(digest(data)==rec["sha256"],"changed words")
        out = json.loads(data)
        check(out["outcome"]=="ok" and out["request_sha256"]==row["request_sha256"],"incomplete list")
        p = (ROOT/src["path"]).resolve()
        check(p.is_relative_to(ROOT),"foreign PNG")
        raw = p.read_bytes()
        check(digest(raw)==src["sha256"],"image mismatch")
        with Image.open(io.BytesIO(raw)) as im:
            bill,counts = inspect_frame(im.convert("RGB"),out["result"],complete[uid],
                                        lambda text:len(tok.encode(text).ids),prices,cluster)
        total.update(bill)
        buckets.update(counts)
    return total,buckets


def budget(bill,free,reserve,margin):
    base = bill["jpeg_rounded"]+bill["npz_high"]+EXTRA*bill["remaining"]
    need = math.ceil(base*margin)
    return dict(free_bytes=free,base_estimate_bytes=base,budget_bytes=need,reserve_bytes=reserve,
                margin=margin,status="insufficient" if free<reserve+need else "within_scenario")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run",choices=R5)
    p.add_argument("--reserve-gib",type=float,default=20)
    p.add_argument("--margin",type=float,default=1.5)
    a = p.parse_args()
    if not math.isfinite(a.reserve_gib) or a.reserve_gib<0 or not math.isfinite(a.margin) or a.margin<1:
        p.error("invalid reserve or multiplier")
    cfg = config(a.run)
    cluster = cluster_size()
    prices,sample = npz_cost(cluster)
    bill,counts = inspect_run(a.run,cfg,prices,cluster)
    check(not any("partial line" in s for s in WARNINGS),"partial source log")
    advice = budget(bill,shutil.disk_usage(ROOT).free,math.ceil(a.reserve_gib*GIB),a.margin)
    print(json.dumps(dict(checked=datetime.now().astimezone().isoformat(),run=a.run,measurements=sample,
                          npz_rounded=prices,priced_by_length=counts,bill=bill,policy=advice,warnings=WARNINGS),
                     sort_keys=True))
    print("R5",a.run,"remaining initial calls",bill["remaining"],
          "budget GiB",round(advice["budget_bytes"]/GIB,2),"free GiB",round(advice["free_bytes"]/GIB,2),
          "reserve GiB",a.reserve_gib,advice["status"],flush=True)
    return 2 if advice["status"]=="insufficient" else 0


if __name__=="__main__":
    sys.exit(main())
