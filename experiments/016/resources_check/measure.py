"""Read-only resource accounting. No Journal, queue lock, model or GPU access."""
import csv
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import io
import json
import math
from pathlib import Path
from statistics import mean

EXP = Path(__file__).resolve().parents[1]
ROOT = EXP.parents[1]
RUNS = EXP/"runs"
GIB = 2**30
END = {"finished","reused","upstream_failed"}
WARNINGS = []


def check(ok,why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return sha256(b).hexdigest()


def packed(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()


def read(p):
    return json.loads(p.read_bytes())


def lines(p):
    """A finite prefix. Never repair or truncate partial lines of an active journal."""
    if not p.is_file():
        return
    with p.open("rb") as f:
        stop = p.stat().st_size
        while f.tell()<stop:
            line = f.readline(stop-f.tell())
            if not line.endswith(b"\n"):
                WARNINGS.append("partial line ignored: "+str(p.relative_to(ROOT) if p.is_relative_to(ROOT) else p))
                break
            yield json.loads(line),len(line)


def task_rows(folder):
    result = {}
    for n,(t,_) in enumerate(lines(folder/"tasks.jsonl"),1):
        check(t["event_seq"]==n and t["run_id"]==folder.name,"wrong task journal "+folder.name)
        result[t["task_id"]] = t
    return result


def allocated(n,cluster):
    return math.ceil(n/cluster)*cluster


def group_stats(items):
    """Each item represents a logical task. Include all completed attempts and their files."""
    result = {}
    for group,rows in items.items():
        durations = sorted(r["seconds"] for r in rows)
        result[group] = dict(n=len(rows),outcomes=dict(Counter(r["outcome"] for r in rows)),
                             attempts=sum(r["attempts"] for r in rows),
                             missing_seconds=sum(r["unknown"] for r in rows),
                             worker_seconds=sum(durations),mean_seconds=mean(durations),
                             p95_seconds=durations[math.ceil(.95*len(rows))-1],
                             artifact_bytes=sum(r["bytes"] for r in rows),
                             journal_bytes=sum(r["ledger"] for r in rows),
                             mean_bytes=mean(r["rounded"]+r["ledger"] for r in rows))
    return result


def samples(folder, classify, cluster):
    # The task log is read first. A concurrently completed task outside that prefix stays pending.
    costs = {}
    tasks = {}
    for n,(t,size) in enumerate(lines(folder/"tasks.jsonl"),1):
        check(t["event_seq"]==n and t["run_id"]==folder.name,"wrong run "+folder.name)
        key = classify(t)
        if not key:
            continue
        tid = t["task_id"]
        tasks[tid] = t
        row = costs.setdefault(tid,Counter())
        row["ledger"] += size
    for name in ("attempts","artifacts","predictions"):
        for x,size in lines(folder/(name+".jsonl")):
            tid = x["task_id"]
            if tid not in tasks or tasks[tid]["state"] not in END:
                continue
            check(x["run_id"]==folder.name,"foreign ledger "+name)
            row = costs[tid]
            row["ledger"] += size
            if name=="attempts" and x["event"]=="end":
                row["seconds"] += x["duration_s"] or 0
                row["unknown"] += int(x["duration_s"] is None)
                row["attempts"] += 1
            if name=="artifacts":
                row["bytes"] += x["size"]
                row["rounded"] += allocated(x["size"],cluster)
    by = defaultdict(list)
    for tid,t in tasks.items():
        row = costs[tid]
        if t["state"] in END:
            check(t["state"]!="finished" or row["attempts"]>0,"missing attempt "+tid)
            row["outcome"] = t.get("outcome",t["state"])
            by[classify(t)].append(row)
    return group_stats(by)


def calibrate(cluster):
    requests = {x["task_id"]:x["condition"] for x,_ in lines(
                EXP/"perception_eval/registration/tasks.jsonl")}
    def registered(t):
        check(requests[t["task_id"]]==t["condition_id"],"uniform condition mismatch")
        return t["condition_id"]
    def recognize(t):
        name = t["condition_id"]
        return "D" if t["stage"]=="detection" else "reduce" if name.startswith("R2") else name
    def old(t):
        tid = t["task_id"]
        return "fixed" if tid.startswith("D/bare/") else tid.split("/")[0] if tid.startswith(
            ("bare-two/","bare-five/","bare-ten/")) else None
    return {
        "tum-pilot-v1":samples(RUNS/"tum-pilot-v1",recognize,cluster),
        "ego-pilot-v1":samples(RUNS/"ego-pilot-v1",recognize,cluster),
        "box-k2-v1":samples(RUNS/"box-k2-v1",recognize,cluster),
        "objects-v1":samples(EXP/"objects_transfer/.local/runs/objects-v1",old,cluster),
        "groups-v1":samples(EXP/"objects_transfer/batches/.local/runs/groups-v1",old,cluster),
        "uniform-v1":samples(EXP/"perception_eval/.local/runs/uniform-v1",registered,cluster)
    }


def crop_probe(entries,cluster):
    """CPU-only I/O benchmark. Compress three rectangles in memory, never create/replace image files."""
    from PIL import Image, __version__
    sizes = []
    for s in entries:
        p = (ROOT/s["path"]).resolve()
        check(p.is_relative_to(ROOT),"outside source directory")
        b = p.read_bytes()
        check(digest(b)==s["sha256"],"changed source PNG")
        with Image.open(io.BytesIO(b)) as img:
            frame = img.convert("RGB")
        w,h = frame.size
        trials = []
        for f in (1/3,.5,.75):
            x,y = round((1-f)*w/2),round((1-f)*h/2)
            z = io.BytesIO()
            frame.crop((x,y,w-x,h-y)).save(z,format="JPEG",quality=95,subsampling=0)
            trials.append(len(z.getvalue()))
        sizes.append(dict(frame=s["frame_id"],jpeg=trials))
    return dict(pillow=__version__,cluster=cluster,probes=sizes,
                mean_rounded=[mean(allocated(x,cluster) for x in group) for group in
                              zip(*(s["jpeg"] for s in sizes),strict=True)])


def study_inputs(cluster):
    k2,bench = {},{}
    for dataset in ("tum","ego"):
        items = [i for i,_ in lines(EXP/"inputs"/(dataset+".jsonl"))]
        first = {}
        for item in items:
            first.setdefault(item["clip_id"],item)
        bench[dataset] = crop_probe(first.values(),cluster)
        k2[dataset] = items
    store = EXP/"frame_inputs/reports"
    lock = read(store/"lock.json")
    raw = (store/"inputs.jsonl.gz").read_bytes()
    check(digest(raw)==lock["files"]["inputs.jsonl.gz"],"frame catalog drift")
    frames = [json.loads(x) for x in gzip.decompress(raw).splitlines()]
    missing = [s for s in frames if s["path"] is None]
    k4 = Counter()
    for x in frames:
        if "K4" in x["selected"] and (not x["path"] or not (ROOT/x["path"]).is_file()):
            k4[x["clip_id"]] += x["bytes"]
    return k2,bench,dict(k3_frames=len(frames),stored=len(frames)-len(missing),
                         uncached=len(missing),uncached_bytes=sum(x["bytes"] for x in missing),
                         k4_spool_peak_if_missing=max(k4.values(),default=0))


def matrix():
    folder = EXP/"frame_one/registration"
    summary = read(folder/"summary.json")
    blob = (folder/"schedules.tsv.gz").read_bytes()
    check(digest(blob)==summary["matrix_sha256"] and
          digest((EXP/"frame_inputs/reports/lock.json").read_bytes())==summary["input_lock"],"schedule drift")
    out = defaultdict(dict)
    uses = Counter()
    with gzip.open(io.BytesIO(blob),"rt",encoding="utf8") as f:
        for row in csv.DictReader(f,delimiter="\t"):
            uses[row["condition_id"]] += 1
            run = row["run"]
            tid = row["task_id"]
            item = row["dataset"],row["block"],row["image_sha256"]
            check(out[run].setdefault(tid,item)==item,"changed scheduled image")
    check(uses==summary["counts"] and sum(uses.values())==summary["logical"] and
          sum(map(len,out.values()))==summary["unique_records"],"schedule totals")
    return out


def progress(matrix):
    groups = defaultdict(Counter)
    totals = Counter()
    active_stages = {}
    redundant = set()
    for name,scheduled in matrix.items():
        folder = EXP/name
        tasks = task_rows(folder)
        if name.startswith("frame_stage/") and tasks:
            active_stages[name] = stage_measured(folder,tasks)
        unique = set()
        for tid,(ds,block,sha) in scheduled.items():
            cond,unit = tid.split("/")
            model = cond.split("-")[1]
            kind = "stage" if "staged" in cond else "one"
            group = groups[ds,model,kind,block]
            group["planned_records"] += 1
            unique.add((ds,model,kind,block,unit))
            if tid in tasks:
                t = tasks[tid]
                check(t["unit_id"]==unit and sha in t["input_artifact_ids"],"task image mismatch")
                if t["state"] in END:
                    group["ended_records"] += 1
                    if t.get("outcome")!="ok":
                        group["not_ok"] += 1
            if kind=="one" and block=="k2" and name=="runs/box-k2-v1":
                redundant.add(tid)
        for ds,model,kind,block,unit in unique:
            group = groups[ds,model,kind,block]
            group["inputs"] += 1
            prefix = "R1-"+model
            targets = [prefix] if kind=="one" else [prefix+"-staged-"+k for k in ("global","local")]
            ended = sum(tasks.get(k+"/"+unit,{}).get("state") in END for k in targets)
            if ended < len(targets):
                group["remaining"] += 1
                if ended:
                    group["partial"] += 1
    for group in groups.values():
        totals.update(group)
    return groups,dict(totals),active_stages,redundant


def stage_measured(path,tasks):
    # Another view of actual activity, never added to the projected remaining bytes.
    closed = {tid for tid,r in tasks.items() if r["state"] in END}
    stages = defaultdict(Counter)
    for t in tasks.values():
        row = stages[t["stage"]]
        row["planned"] += 1
        if t["task_id"] in closed:
            row["ended"] += 1
            row["not_ok"] += int(t.get("outcome")!="ok")
    for kind in ("artifacts","attempts"):
        for entry,_ in lines(path/(kind+".jsonl")):
            tid = entry["task_id"]
            if tid not in closed:
                continue
            row = stages[tasks[tid]["stage"]]
            if kind=="artifacts":
                row["artifact_bytes"] += entry["size"]
                if entry["path"].endswith("/crop.jpg"):
                    row["crops"] += 1
                    row["crop_bytes"] += entry["size"]
                elif entry["path"].endswith("/crop.json"):
                    row["crop_receipts"] += 1
                elif entry["path"].endswith("/raw.npz"):
                    row["npz"] += 1
                    row["npz_bytes"] += entry["size"]
            elif entry["event"]=="end":
                row["attempts"] += 1
                row["seconds"] += entry["duration_s"] or 0
    return {k:dict(v) for k,v in stages.items()}


def crop_detector(cluster):
    """Independent check on past single-region calls, same weights and detector, different dataset."""
    import numpy as np
    folder = EXP.parent/"015/runs/dev40-v1"
    old = read(folder/"manifest.json")["config"]
    new = read(RUNS/"tum-k2-r5-Q-v2/manifest.json")["config"]
    keys = [k for k in new["weights"] if k.startswith("grounding-dino-tiny/")]
    check(keys and old["code"]["detector.py"]==new["code"]["detector.py"] and
          all(new["weights"][k]==old["weights"][k] for k in keys),"cropped calibration drift")
    files = defaultdict(dict)
    for item,_ in lines(folder/"artifacts.jsonl"):
        if item["task_id"].startswith(("D07/","D08/")):
            files[item["attempt_id"]][Path(item["path"]).name] = item
    buckets = defaultdict(list)
    for group in files.values():
        if "raw.npz" not in group:
            continue
        record = group["raw.npz"]
        path = (folder/record["path"]).resolve()
        check(path.is_relative_to(folder.resolve()/"raw") and "crop.jpg" in group,"not a crop")
        data = path.read_bytes()
        check(digest(data)==record["sha256"] and len(data)==record["size"],"changed NPZ")
        with np.load(io.BytesIO(data),allow_pickle=False) as z:
            tokens = len(z["input_ids"])
        key = record["task_id"].split("/")[0],tokens
        buckets[key].append((len(data),group["crop.jpg"]["size"]))
    check(buckets,"missing cropped detector observations")
    result = {}
    for (code,tokens),samples in sorted(buckets.items()):
        raw,jpeg = zip(*samples,strict=True)
        result[f"{code}/{tokens}"] = dict(n=len(raw),minimum=min(raw),mean=mean(raw),maximum=max(raw),
            high_rounded=allocated(max(raw),cluster),mean_jpeg_bytes=mean(jpeg))
    return result
