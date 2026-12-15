"""Recreate requests and cache keys before dispatch. Never write to either run."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import io
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluate_core import Snapshot, HERE, prefix, targets, pools
from graphs import expand, ROOT, FIXED
from sg_log import digest, packed, sha

DEST = Path(__file__).resolve().parent/"reports/workload"


class Preview:
    def __init__(self, snapshot):
        self.s = snapshot
        self.tasks = snapshot.tasks
        self.plans = {}
        self.omitted = set()
        for a in prefix(snapshot.folder/"artifacts.jsonl"):
            if a["task_id"].startswith(("Q/description/", "G/description/")):
                snapshot.artifacts[a["artifact_id"]] = a

    def result(self, tid):
        return self.s.result(tid, True)

    def plan(self, tid, cond, method, ident, parents, files, meta=None):
        if tid in self.plans:
            raise ValueError("duplicate plan")
        self.plans[tid] = (method, ident, cond)

    def skip(self, tid, reason):
        if reason != "description unavailable":
            raise ValueError("unknown skip")
        self.omitted.add(tid)


def simulate(name, verify):
    s = Snapshot(HERE/"runs"/name)
    if s.config["phase"] not in ("dev8","dev40"):
        raise ValueError("wrong phase")
    check = Preview(s)
    gts, labels = targets(s)
    stats = []
    calls = {}
    unique = {}
    counts = defaultdict(Counter)
    fixed = [(r["condition_id"], r["method"], r["nodes"]) for r in FIXED]
    if len(fixed)!=36:
        raise ValueError("fixed arms")
    for gt, frame in zip(gts, s.config["sources"], strict=True):
        if sha(ROOT/frame["path"]) != frame["sha256"] or frame["id"]!=gt["id"]:
            raise ValueError("image mismatch")
        for group, x in pools(s,gt,True)[1].items():
            stats.append([gt["id"],gt["group"],group,x["status"],x["n"],x["p"],x["endpoints"],
                          int(x["both"]),x["suppressed"]])
        for model in "QG":
            jobs, _ = expand(check,frame,model)
            for tid, (spec, _, method, _) in jobs.items():
                key = digest([s.fp, spec])
                calls[tid] = (key,unique.setdefault(key,tid))
                r = counts[model,method]
                r["actual_inputs"] += 1
                r["distinct"] += int(unique[key]==tid)
                r["bytes_without_image"] += len(packed(spec))+1
        print(name, gt["id"],len(calls),flush=True)
    if set(check.plans) != set(calls)|check.omitted:
        raise ValueError("missing plan")
    out = []
    for tid,(method,ident,cond) in check.plans.items():
        key, first = calls.get(tid, ("-", "-"))
        out.append([tid,cond,method,key,first])
        model = tid.split("/")[1]
        counts[model,method]["omitted"] += int(tid in check.omitted)
    if verify:
        actual = {k:t for k,t in s.tasks.items() if k.startswith("link/")}
        if actual.keys()!=check.plans.keys():
            raise ValueError("actual task set differs")
        for tid, task in actual.items():
            if tid in check.omitted:
                if task["state"]!="upstream_failed":
                    raise ValueError("wrong skip")
            elif task["state"] not in ("finished","reused") or task["request_sha256"]!=calls[tid][0]:
                raise ValueError("wrong request "+tid)
        print("Verified",len(actual),"keys and omissions",name)
    info = dict(run=name, config=s.fp, annotations=labels, methods=fixed,
                code={x.name:sha(x) for x in (Path(__file__), HERE/"graphs.py", HERE/"vision.py",
                                               HERE/"evaluate_core.py",HERE/"conditions.tsv")},
                workloads={m+"-"+k:dict(v) for (m,k),v in counts.items()})
    return out,stats,info


def tab(rows):
    out = io.StringIO()
    csv.writer(out,delimiter="\t",lineterminator="\n").writerows(rows)
    return out.getvalue().encode()


def publish(name, save, verify):
    jobs, stats, info = simulate(name,verify or name=="dev8-v1")
    b = io.BytesIO()
    with gzip.GzipFile(fileobj=b,mode="wb",mtime=0,compresslevel=4) as z:
        z.write(tab([["task","origin_condition","method","request_sha256","first_identical"]]+jobs))
    data = {"links.tsv.gz":b.getvalue(),
            "pools.tsv":tab([["id","group","pool","state","n","pairs","endpoints","both","suppressed"]]+stats)}
    data["estimate.json"] = packed(dict(**info,files={n:digest(x) for n,x in data.items()}))+b"\n"
    root = DEST/name
    if save:
        root.mkdir(parents=True, exist_ok=True)
    for k,v in data.items():
        p=root/k
        if save and not p.is_file():
            with p.open("xb") as f:
                f.write(v)
        if p.read_bytes()!=v:
            raise ValueError("output drift "+k)
    print(name,info["workloads"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name",choices=["dev8-v1","dev40-v1"])
    p.add_argument("--save",action="store_true")
    p.add_argument("--verify-actual",action="store_true")
    a=p.parse_args()
    publish(a.name,a.save,a.verify_actual)
