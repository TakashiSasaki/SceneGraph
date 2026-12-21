"""Reconstruct study 015 graphs with frozen candidates and independently repeated relation calls."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from types import SimpleNamespace

import cpu_fixed as f
from cpu_still import scores
from cpu_fixed import g, log, require


class Overlay:
    """Use the original task IDs and metadata. Recompute every graph, including verification."""
    def __init__(self, source, links):
        self.source = source
        self.tasks = source.tasks
        self.links = links
        self.used = set()
        self.graphs = {}

    def result(self, tid):
        if tid.startswith("graph/"):
            return self.graphs[tid]
        if tid.startswith("link/"):
            self.used.add(tid)
            if self.links is not None:
                return self.links[tid]   # Never fall back to a GPU answer for a missing CPU reply.
        return self.source.result(tid, False)

    def build(self, condition, ident, pools):
        name = "graph/"+condition["condition_id"]+"/"+ident
        require(name not in self.graphs, "repeated graph")
        parents, result = g.summarize(self, condition, ident, pools)
        require(result is not None and set(parents) <= self.tasks.keys(), "missing parent")
        self.graphs[name] = result
        return name, result


def measure(graph, gt):
    det = scores.detect(gt, graph["nodes"])
    hits, rev, _, _ = scores.match(gt, det, graph["edges"])
    return dict(endpoints=det["endpoints"], both=det["both"], hit=bool(hits), reverse=bool(rev),
                e=len(graph["edges"]), issues=len(graph["issues"]), failed=len(graph["failed"]),
                verification=len(graph["verification"]), graph_sha256=log.digest(graph))


def compare(old, new):
    require(old["nodes"] == new["nodes"], "candidate change in fixed trial")
    keys = [{g.edge_key(edge) for edge in x["edges"]} for x in (old,new)]
    a,b = keys
    require(len(a)==len(old["edges"]) and len(b)==len(new["edges"]), "duplicate relation")
    if old["failed"] or new["failed"]:
        outcome = "incomplete"
    elif not (a or b):
        outcome = "both_empty"
    elif a==b:
        outcome = "same_nonempty"
    elif not b:
        outcome = "gpu_only"
    elif not a:
        outcome = "cpu_only"
    else:
        outcome = "both_nonempty_different"
    return dict(outcome=outcome, common=len(a & b),
                removed=[list(x) for x in sorted(a-b)], added=[list(x) for x in sorted(b-a)])


def reconstruct(folder):
    """Use only after cpu_fixed.run(..., verify=True) checked requests, raw outputs and metadata."""
    source = scores.Snapshot(f.SOURCE)
    # The normal scorer only indexes final graphs and candidate sources.
    # Add the original response records to this in-memory snapshot so that
    # Snapshot.load also validates the selected attempt and hash of every link.
    for art in log.stream_rows(f.SOURCE/"artifacts.jsonl"):
        tid = art["task_id"]
        if tid.startswith("link/") and art["artifact_id"]==source.tasks[tid]["response_artifact_id"]:
            source.artifacts[art["artifact_id"]] = art
    (gt,),_ = scores.targets(source)
    photo = gt["id"]
    conditions = [x for x in source.config["conditions"] if x["scope"]=="core"]
    original = log.read(f.EX/"015/measurements/smoke-v1.json")["selected"]["rows"]
    cpu = {x["task_id"]:x for x in log.stream_rows(folder/"tasks.jsonl")}
    require(len(cpu)==966 and set(cpu)=={t for t in source.tasks if t.startswith("link/")}, "coverage")
    replies = {tid:log.read(f.selected(folder,x)/"output.json")["result"] if x["outcome"]=="ok" else None
               for tid,x in cpu.items()}
    gpu, fixed = Overlay(source,None), Overlay(source,replies)
    pools = g.pools(gpu,photo)
    results, counts = {}, Counter()
    for c in sorted(conditions,key=lambda row: row["method"]=="verify"):
        cid = c["condition_id"]
        tid, old = gpu.build(c, photo, pools)
        _, new = fixed.build(c, photo, pools)
        require(old==source.result(tid, False), "original reconstruction "+cid)
        earlier = measure(old,gt)
        row, = original[cid]
        require(all(earlier[k]==row[k] for k in ("endpoints","both","hit","reverse","e")), "score "+cid)
        frozen = c["method"]=="joint"
        if frozen:
            require(old==new, "changed joint-only method")
        diff = compare(old,new)
        if not frozen:
            counts[diff["outcome"]]+=1
        results[cid] = dict(pool=c["nodes"], method=c["method"], frozen=frozen,
                            gpu=earlier, fixed=measure(new,gt), comparison=diff)
    require(gpu.used==fixed.used==set(cpu) and len(results)==36 and sum(counts.values())==34, "scope")
    detail = log.read(folder/"comparison.json")
    return dict(image=photo, gpu=source.fp, cpu=detail["config_sha256"], requests=detail["groups"],
                comparison_sha256=log.digest(detail), conditions=results, counts=dict(counts))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--output",type=Path)
    cli.add_argument("--compare",type=Path)
    args = cli.parse_args()
    require(re.fullmatch("[A-Za-z0-9_-]{1,32}",args.label), "invalid label")
    folder = f.OUTPUT/("cpu-"+args.label)
    require(folder.resolve()==folder and (folder/"manifest.json").is_file(),"wrong trial")
    f.run(folder,SimpleNamespace(verify=True))
    data = reconstruct(folder)
    if args.compare:
        require(log.read(args.compare)==data,"comparison changed")
    if args.output:
        with args.output.open("x",encoding="utf8",newline="\n") as handle:
            json.dump(data,handle,ensure_ascii=False,indent=2,sort_keys=True)
            handle.write("\n")
    print("34 relation methods; 2 joint-only controls excluded", data["counts"])
    print("comparison",log.digest(data))


if __name__=="__main__":
    main()
