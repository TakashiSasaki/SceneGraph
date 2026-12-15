"""Run a single, isolated BUD3 timing campaign. See BUD3.md.

    python -B experiments/015/run_budget.py dev8-v1 budget-v1 dev8 primary
    python -B experiments/015/run_budget.py test-v1 budget-test-v1 test --development budget-v1

The source run supplies a manifest only. No task, graph, cache or annotation is
read from it. Each measured condition has a fresh process and private journal.
"""
from __future__ import annotations

import argparse
from collections import Counter
import contextlib
import importlib.metadata
import json
import multiprocessing
import os
from pathlib import Path
import platform
import re
import sys
from time import perf_counter_ns
import traceback

from catalog import FIXED
from combinations import budget3
import graphs as g
import run_core
import run_detector
import sg_log as log
import vision as v


RUNS = log.HERE/"runs"
CONDITIONS = {c["condition_id"]:c for c in FIXED}
PRIMARY = [f"A-{pool}-P{m}" for m in "QG" for pool in ("O"+m, "D", "O"+m+"D")]
SOLO = [k for k,c in CONDITIONS.items() if c["models"] in ("Q","G")]
SCRIPTS = ("run_budget.py", "run_core.py", "sg_log.py", "catalog.py", "graphs.py", "vision.py",
           "conditions.tsv", "combinations.py", "detector.py", "detector_extras.py", "run_detector.py")


class FreshJournal(log.Journal):
    def execute(self, tid, request, function, cacheable=False):
        if self.tasks[tid]["state"] != "planned":
            raise ValueError("BUD3 forbids replay " + tid)
        if request.get("settings",{}).get("cache_prompt"):
            raise ValueError("prompt cache enabled")
        return super().execute(tid,request,function,cacheable=False)


def source_stages(condition):
    stages = []
    for name in condition["nodes"].split("+"):
        if name != "D":
            stages.append((name[1],"objects" if name[0]=="O" else "joint"))
    if condition["method"] == "text":
        stages.append((condition["relation_model"],"description"))
    return stages


def route(condition):
    ordered = ["D"] if "D" in condition["nodes"].split("+") else []
    ordered += [model for model,stage in source_stages(condition)]
    ordered.append(condition["relation_model"])
    return list(dict.fromkeys(ordered))


def graph_key(c, ident):
    return f"graph/{c['condition_id']}/{ident}"


def plan(j, sources, c):
    stages = source_stages(c)
    products = [c]
    if c["method"]=="verify":
        m = c["relation_model"]
        products.insert(0,CONDITIONS[f"A-O{m}-F{m}"])
    for r in sources:
        ident = r["id"]
        for model,stage in stages:
            j.plan(f"{model}/{stage}/{ident}",model+"-"+stage,stage,ident,inputs=[r["sha256"]])
        for item in products:
            j.plan(graph_key(item,ident),item["condition_id"],"graph",ident,inputs=[r["sha256"]],
                   meta=dict(nodes=item["nodes"],method=item["method"]))


def generate(j, sources, c, m, server):
    for record in sources:
        for model,stage in source_stages(c):
            if model != m:
                continue
            raw = run_detector._read(record)
            text,schema = (v.DESC,None) if stage=="description" else v.detection(m,stage=="joint")
            req = v.request(m,text,raw,schema)
            tid = f"{m}/{stage}/{record['id']}"
            j.execute(tid,req,lambda folder:server.call(folder,req,raw,stage))


def pools(j, name, ident):
    """Construct exactly the pool for this route, using regular 015 IDs and NMS."""
    ps = {}
    for label,tid in zip(name.split("+"),g.source_ids(name,ident),strict=True):
        result = j.result(tid)
        ps[label] = None if result is None else [
            dict(n,origin=label,uid=label+"/"+n["id"]) for n in result["nodes"]]
    if "+" in name:
        ps[name] = None if None in ps.values() else g.merge(*ps.values())[0]
    return ps


def assemble(j, c, ident, ps):
    tid = graph_key(c,ident)
    parents,output = g.summarize(j,c,ident,ps)
    dependencies = [g.dependency(j,k) for k in parents]
    if output is None:
        j.skip(tid,dependencies)
        return
    if any(x["outcome"] in {"planned","running"} for x in dependencies):
        raise ValueError("incomplete input " + tid)
    # Preserve failed dependencies and surviving edges as in core assembly.
    j.execute(tid,dict(condition=c,dependencies=dependencies),lambda folder:output)


def verify_groups(j, c, ident):
    """S7 rechecks just the distinct pairs proposed by S2, blinded to edges."""
    m = c["relation_model"]
    base = f"graph/A-O{m}-F{m}/{ident}"
    source = j.result(base)
    if source is None:
        return
    lookup = {n["uid"]:n for n in source["nodes"]}
    seen = set()
    for edge in source["edges"]:
        pair = [lookup[edge[k]] for k in ("subject_id","object_id")]
        tid = g.link_id(m,"P",ident,c["nodes"],pair)
        if tid not in seen:
            seen.add(tid)
            yield tid,pair


def predict(j, c, record, server, raw, ps):
    m,name,method = c["relation_model"],c["nodes"],c["method"]
    ident = record["id"]
    if method == "verify":
        predict(j,CONDITIONS[f"A-O{m}-F{m}"],record,server,raw,ps)
    nodes = ps[name]
    tasks = []
    if nodes is not None:
        jobs = verify_groups(j,c,ident) if method=="verify" else g.jobs(c,ident,nodes)
        mode = "P" if method=="verify" else method
        for tid,group in jobs:
            parents = g.source_ids(name,ident)
            description = None
            if method=="verify":
                parents.append(f"graph/A-O{m}-F{m}/{ident}")
            if mode=="text":
                parents.append(f"{m}/description/{ident}")
                answer = j.result(parents[-1])
                if answer is None:
                    j.plan(tid,c["condition_id"],mode,ident,parents,[record["sha256"]])
                    j.skip(tid,"description unavailable")
                    continue
                description = answer["text"]
            spec,image,meta = g.scoped_request(m,ident,raw,group,mode,description)
            j.plan(tid,c["condition_id"],mode,ident,parents,[record["sha256"]],meta)
            tasks.append((tid,spec,image,mode))
    j.append("checks",event="expand",unit_id=ident,condition_id=c["condition_id"],
             nodes=None if nodes is None else len(nodes),calls=len(tasks),children=[x[0] for x in tasks])
    for tid,spec,image,mode in tasks:
        def call(folder):
            if mode=="P":
                log.write(folder/"crop.jpg",image)
            return server.call(folder,spec,image,mode)
        j.execute(tid,spec,call)
    assemble(j,c,ident,ps)


def _spawn(target,*args):
    """On Windows spawn a fresh interpreter and wait for its actual exit."""
    process = multiprocessing.get_context("spawn").Process(target=target,args=args)
    process.start()
    process.join()
    if process.exitcode != 0:
        raise RuntimeError(f"{target.__name__} exited with {process.exitcode}")
    return process.pid


def dino_process(folder, fingerprint, sources):
    # Exiting this process releases the CUDA context before llama-server starts.
    with (folder/"dino.log").open("x",encoding="utf8") as f, contextlib.redirect_stdout(f), \
            contextlib.redirect_stderr(f):
        try:
            j = FreshJournal(folder,fingerprint)
            run_detector.run(j,sources,extras=False)
        except BaseException:
            traceback.print_exc()
            raise


def run_stages(folder, fingerprint, sources, c):
    j = FreshJournal(folder,fingerprint)
    if j.tasks:
        raise ValueError("expected a fresh timing journal")
    plan(j,sources,c)
    stages = []
    for m in route(c):
        start = perf_counter_ns()
        j.append("checks",event="start",stage=m)
        if m=="D":
            pid = _spawn(dino_process,folder,fingerprint,sources)
            j = FreshJournal(folder,fingerprint)
            info = dict(process=pid)
        else:
            with v.Server(m,folder).running() as server:
                ready = perf_counter_ns()
                generate(j,sources,c,m,server)
                detected = perf_counter_ns()
                if c["relation_model"]==m:
                    for r in sources:
                        raw = run_detector._read(r)
                        ps = pools(j,c["nodes"],r["id"])
                        predict(j,c,r,server,raw,ps)
                assembled = perf_counter_ns()
            info = dict(startup_s=(ready-start)/1e9,source_s=(detected-ready)/1e9,
                        relations_and_save_s=(assembled-detected)/1e9,shutdown_s=(perf_counter_ns()-assembled)/1e9)
        elapsed = (perf_counter_ns()-start)/1e9
        stages.append(dict(stage=m,seconds=elapsed,**info))
        j.append("checks",event="end",**stages[-1])
    if any(t["state"] in {"reused","running","planned"} or t.get("cacheable",False) for t in j.tasks.values()):
        raise ValueError("non-isolated or unfinished timing run")
    totals = j.snapshot()
    graphs = [j.result(graph_key(c,r["id"])) for r in sources]
    bad = {tid:t.get("outcome",t["state"]) for tid,t in j.tasks.items() if t.get("outcome")!="ok"}
    if not bad and any(x is None or x["failed"] for x in graphs):
        raise ValueError("missing graph without recorded failure")
    stats = dict(stages=stages,totals=totals,failures=bad,
                 valid_for_comparison=not bad,successful_graphs=sum(x is not None for x in graphs),
                 complete_graphs=sum(x is not None and not x["failed"] for x in graphs),
                 candidates=sum(len(x["nodes"]) for x in graphs if x),
                 edges=sum(len(x["edges"]) for x in graphs if x),
                 issues=sum(len(x["issues"]) for x in graphs if x),
                 attempts_by_stage=Counter(j.tasks[a["task_id"]]["stage"] for a in j.done.values()),
                 retries=sum(max(0,len(attempts)-1) for attempts in j.tries.values()))
    log.write(folder/"result.json",stats)
    return stats


def measure_process(folder, config):
    with (folder/"worker.log").open("x",encoding="utf8") as f, contextlib.redirect_stdout(f), \
            contextlib.redirect_stderr(f):
        try:
            fingerprint = log.digest(config)
            log.write(folder/"manifest.json",dict(schema_version=1,experiment="015-BUD3",
                      run_id=folder.name,config=config,config_sha256=fingerprint,created=log.utc()))
            run_stages(folder,fingerprint,config["sources"],config["condition"])
        except BaseException:
            traceback.print_exc()
            raise


def run_folder(name):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",name):
        raise ValueError("invalid run ID")
    folder = (RUNS/name).resolve()
    if folder.parent != RUNS.resolve() or folder.name != name:
        raise ValueError("unexpected run path")
    return folder


def manifest(folder):
    data = log.read(folder/"manifest.json")
    if data["run_id"]!=folder.name or data["config_sha256"]!=log.digest(data["config"]):
        raise ValueError("manifest mismatch " + folder.name)
    return data


def reference(m):
    return f"A-O{m}-P{m}"


def development_selection(folder, weights, code):
    data = manifest(folder)
    config = data["config"]
    if (data["experiment"]!="015-BUD3" or config["phase"]!="dev8"
            or config["weights"]!=weights or config["code"]!=code):
        raise ValueError("incompatible development timing run")
    summary = log.read(folder/"summary.json")
    if (summary["config_sha256"]!=data["config_sha256"] or not summary["finished"]
            or any(log.sha(folder/key)!=summary["sha256"][key]
                   for key in ("timings.json","comparison.json","all_times.json"))):
        raise ValueError("incomplete or changed development timing run")
    ids = [r["id"] for r in run_core.select("dev8")]
    valid = log.read(folder/"timings.json")
    comparison = {m:budget3(valid,ids,m) for m in "QG"}
    if comparison != log.read(folder/"comparison.json"):
        raise ValueError("changed development selection")
    selected = []
    for m,table in comparison.items():
        if table["within_20pct"]:
            selected += [reference(m),*table["within_20pct"]]
    if not selected:
        raise ValueError("no eligible BUD3 comparison in development")
    return selected,dict(run_id=folder.name,summary_sha256=log.sha(folder/"summary.json"),
                         selected=selected,comparison=comparison)


def prepare(source, phase, methods, development=None):
    """No source Journal or lock creation. Check the read-only source manifest."""
    folder = run_folder(source)
    original = manifest(folder)
    config = original["config"]
    allowed = {"dev8":{"dev8","dev40"},"test":{"test"}}
    if original["experiment"]!="015" or config["phase"] not in allowed[phase]:
        raise ValueError("incorrect source type or phase")
    if phase=="test" and not (log.HERE/"dataset/evaluation/freeze.json").is_file():
        raise ValueError("independent test decisions not frozen")
    sources = run_core.select(phase)
    available = {r["id"]:r for r in config["sources"]}
    if len(available)!=len(config["sources"]) or any(available.get(r["id"])!=r for r in sources):
        raise ValueError("source images differ")
    if [row for row in config["conditions"] if row["scope"]=="core"] != [
            dict(c,scope="core",replicate=0) for c in FIXED]:
        raise ValueError("source conditions changed")
    code = {f:log.sha(log.HERE/f) for f in SCRIPTS}
    if any(code.get(k)!=v for k,v in config["code"].items()):
        raise ValueError("source implementation changed")
    for stage in ("D","DX","linksQ","linksG","assemble"):
        for script in (folder/"recipe"/stage).glob("*.py"):
            if script.name in code and log.sha(script)!=code[script.name]:
                raise ValueError("stage implementation changed " + script.name)
    if any(importlib.metadata.version(k)!=v for k,v in config["versions"].items()):
        raise ValueError("source libraries changed")
    if run_core.check_model_files()!=config["weights"]:
        raise ValueError("source weights or runtime changed")
    selection = None
    if phase=="test":
        if not development or methods:
            raise ValueError("test requires --development and no manual selection")
        methods,selection = development_selection(run_folder(development),config["weights"],code)
    elif development:
        raise ValueError("development selection only applies to test")
    elif not methods:
        methods = PRIMARY
    elif len(methods)==1:
        methods = {"primary":PRIMARY,"core":list(CONDITIONS),"solo":SOLO}.get(methods[0],methods)
    if len(set(methods))!=len(methods) or not set(methods)<=set(CONDITIONS):
        raise ValueError("duplicate or unknown method")
    conditions = [CONDITIONS[name] for name in methods]
    if not all(reference(c["relation_model"]) in methods for c in conditions):
        raise ValueError("include each relation model's S3 timing reference")
    return dict(phase=phase,sources=sources,conditions=conditions,weights=config["weights"],
                code=code,versions=config["versions"],source_run=source,selection=selection,
                source_manifest_sha256=log.sha(folder/"manifest.json"),source_config_sha256=original["config_sha256"],
                settings=v.SETTINGS,route_by_condition={c["condition_id"]:route(c) for c in conditions})


def measure(root, j, config, c):
    code = c["condition_id"]
    # Short unique names leave room for temporary raw outputs on Windows.
    folder = root/"conditions"/(log.digest(root.name)[:12]+"-"+code)
    folder.mkdir(parents=True,exist_ok=False)
    local = dict(campaign=root.name,campaign_sha256=j.fingerprint,condition=c,sources=config["sources"],
                 settings=config["settings"],route=route(c),phase=config["phase"])
    j.append("checks",event="start",stage=code,route=route(c),folder=folder.relative_to(root).as_posix())
    try:
        with run_core.monitor(j,code):
            before = log.utc()
            start = perf_counter_ns()
            pid = _spawn(measure_process,folder,local)
            seconds = (perf_counter_ns()-start)/1e9
            after = log.utc()
        stats = log.read(folder/"result.json")
        if manifest(folder)["config"]!=local or stats["totals"]["states"].get("reused"):
            raise ValueError("unexpected worker manifest or cached result")
        memory = [int(x["values"].split(",")[0]) for x in log.stream_rows(root/"gpu.jsonl")
                  if x["stage"]==code and "values" in x and x["values"].split(",")[0].strip().isdigit()]
        item = dict(condition_id=code,model=c["relation_model"],seconds=seconds,
                    isolated=True,includes_startup=True,includes_shutdown=True,includes_save=True,
                    uses_cache=False,ids=[r["id"] for r in config["sources"]],worker_pid=pid,
                    started=before,ended=after,phase=config["phase"],run_id=folder.name,
                    directory=folder.relative_to(root).as_posix(),sampled_device_peak_mib=max(memory,default=None),
                    bytes=sum(path.stat().st_size for path in folder.rglob("*") if path.is_file()),
                    result_sha256=log.sha(folder/"result.json"),**stats)
        log.write(folder/"measurement.json",item)
        j.append("checks",event="end",stage=code,measurement_sha256=log.sha(folder/"measurement.json"),
                 seconds=seconds,valid_for_comparison=item["valid_for_comparison"])
        return item
    except BaseException as exc:
        j.append("checks",event="error",stage=code,message=str(exc))
        raise


def compare(config, valid):
    if config["phase"]=="dev8":
        ids = [r["id"] for r in config["sources"]]
        return {m:budget3(valid,ids,m) for m in "QG"}
    # The eligibility band was fixed on dev8. Never re-select based on test times.
    results = {}
    for m in "QG":
        ref = reference(m)
        planned = [c["condition_id"] for c in config["conditions"] if c["relation_model"]==m]
        times = {x["condition_id"]:x["seconds"] for x in valid if x["model"]==m}
        results[m] = dict(reference=ref,planned=planned,missing=[key for key in planned if key not in times],
                          seconds=times,ratio={k:v/times[ref] for k,v in times.items()} if ref in times else None)
    return results


def campaign(folder, config):
    folder.mkdir(parents=True,exist_ok=False)
    fp = log.digest(config)
    with log.lock(folder/"writer.lock"):
        log.write(folder/"manifest.json",dict(schema_version=1,experiment="015-BUD3",
                  run_id=folder.name,created=log.utc(),config=config,config_sha256=fp,
                  argv=sys.argv,python=platform.python_version(),platform=platform.platform()))
        for name,value in config["code"].items():
            data = (log.HERE/name).read_bytes()
            if log.digest(data)!=value:
                raise ValueError("changed implementation " + name)
            log.write(folder/"recipe"/name,data)
        j = log.Journal(folder,fp)
        times = []
        for c in config["conditions"]:
            if any(log.sha(log.HERE/k)!=v for k,v in config["code"].items()):
                raise ValueError("timing implementation changed")
            print("BUD3 start",c["condition_id"],route(c),flush=True)
            item = measure(folder,j,config,c)
            times.append(item)
            print("BUD3 end",c["condition_id"],item["seconds"],item["valid_for_comparison"],flush=True)
        valid = [x for x in times if x["valid_for_comparison"]]
        comparison = compare(config,valid)
        outputs = {"all_times.json":times,"timings.json":valid,"comparison.json":comparison}
        for name,value in outputs.items():
            log.write(folder/name,value)
        summary = dict(schema_version=1,run_id=folder.name,config_sha256=fp,finished=True,
                       conditions=len(times),valid_measurements=len(valid),
                       excluded=[x["condition_id"] for x in times if not x["valid_for_comparison"]],
                       sha256={name:log.sha(folder/name) for name in outputs},ended=log.utc())
        log.write(folder/"summary.json",summary)
        return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_run")
    parser.add_argument("new_run")
    parser.add_argument("phase",choices=("dev8","test"))
    parser.add_argument("methods",nargs="*",help="primary (default), solo, core, or exact core IDs")
    parser.add_argument("--development",help="completed BUD3 development campaign for test")
    parser.add_argument("--plan-only",action="store_true",help="read-only validation without GPU use")
    args = parser.parse_args()
    destination = run_folder(args.new_run)
    if destination.exists():
        raise FileExistsError("choose a new timing run ID")
    def make_plan():
        return prepare(args.source_run,args.phase,args.methods,args.development)
    if args.plan_only:
        plan = make_plan()
        print(json.dumps(dict(config_sha256=log.digest(plan),phase=plan["phase"],
                              images=len(plan["sources"]),routes=plan["route_by_condition"]),indent=2))
        return
    with log.lock(log.ROOT/".local/scenegraph.gpu.lock"):
        print(json.dumps(campaign(destination,make_plan()),indent=2))


if __name__=="__main__":
    main()
