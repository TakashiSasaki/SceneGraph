"""New CPU run of all 36 core methods in study 015, isolated from published and GPU runs."""
import argparse
from collections import Counter
from contextlib import ExitStack, nullcontext
import importlib.metadata
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from unittest.mock import patch

from cpu_probe import ROOT, EX, d, v, g, models, setup, server
from restore import require, sha
import run_core as core
import evaluate_core as scores
import sg_log as log

HERE = Path(__file__).resolve().parent
OUTPUT = ROOT/".local/cpu-still"
PHASES = ["smoke", "dev8", "dev40", "test"]


class CpuServers:
    """Share one running CPU server across consecutive stages using the same model."""
    def __init__(self, folder, threads, stack):
        self.folder = folder
        self.threads = threads
        self.stack = stack
        self.active = None
        self.model = None

    def __call__(self, model, folder):
        require(folder==self.folder and model in ("Q", "G"), "wrong server context")
        if model!=self.model:
            self.stack.close()
            self.active = self.stack.enter_context(server(model, folder, self.threads))
            self.model = model
            print("loaded", model, self.active.folder.name, flush=True)
        return self

    def running(self):
        return nullcontext(self.active)


def code_paths():
    return [HERE/s for s in ("cpu_still.py","cpu_probe.py","cpu_dino.py","models.py",
                             "restore.py","cpu-files.json")] + [
        EX/"015"/s for s in ("run_core.py","sg_log.py","vision.py","graphs.py","detector.py",
                            "run_detector.py","catalog.py","conditions.tsv","evaluate_core.py")]


def prepare(folder, phase, threads):
    # No new downloads during a trial. A different device or code gets a separate manifest.
    setup({"Q","G","D","cpu"},offline=True)
    if phase=="test":
        require((EX/"015/dataset/evaluation/freeze.json").is_file(), "test evaluation not frozen")
    sources = core.select(phase)
    files = {p.relative_to(ROOT).as_posix():sha(p) for p in code_paths()}
    weights = {p.relative_to(ROOT).as_posix():info["sha256"]
               for m,p,info in models() if m in ("Q","G","D")}
    conditions = [c for c in core.catalog() if c["scope"]=="core"]
    require(len(conditions)==36 and len(sources)==dict(smoke=1, dev8=8, dev40=40, test=60)[phase],
            "unexpected image or condition set")
    versions = {n:importlib.metadata.version(n) for n in
                ("torch","torchvision","pillow","numpy","scipy","transformers","tokenizers","requests")}
    config = dict(phase=phase, device="cpu", threads=threads, sources=sources,
                  conditions=conditions, weights=weights, runtime=log.read(HERE/"cpu-files.json"),
                  code=files, versions=versions, python=platform.python_version(),
                  order=["D","Q","G","linksG","linksQ","assemble"])
    fp = log.digest(config)
    head = dict(schema_version=1, run_id=folder.name)
    manifest = folder/"manifest.json"
    if manifest.exists():
        existing = log.read(manifest)
        require(existing["experiment"]=="015-cpu" and existing["run_id"]==folder.name
                and existing["config_sha256"]==fp and existing["config"]==config,
                "configuration changed, use another label")
    else:
        require(not any(p.name!="writer.lock" for p in folder.iterdir()), "nonempty run folder")
        log.write(manifest, dict(**head, experiment="015-cpu", created=log.utc(),
                  os=platform.platform(), processor=platform.processor(), config=config, config_sha256=fp))
    for name, rows in (("conditions",conditions),("sources",sources)):
        path = folder/(name+".jsonl")
        expected = b"".join(log.packed(dict(**head,**row))+b"\n" for row in rows)
        if not path.exists():
            log.write(path,expected)
        require(path.read_bytes()==expected, "input journal changed")
    journal = log.Journal(folder, fp)
    for task in journal.tasks.values():
        if task["state"] in ("finished","reused"):
            journal.verify(task)
    core.plan_sources(journal,sources)
    print("run", folder, phase, len(sources), "images", len(conditions), "methods", fp, flush=True)
    return journal,sources


def execute(journal, stage, fn):
    journal.append("checks", stage=stage, event="start", device="cpu", pid=os.getpid())
    try:
        fn()
    except BaseException as exc:
        journal.append("checks",stage=stage,event="error",message=str(exc))
        raise
    else:
        journal.append("checks",stage=stage,event="end")
    finally:
        result = journal.snapshot()
        print(stage, result["outcomes"], flush=True)


def calculate(folder, save):
    manifest = log.read(folder/"manifest.json")
    require(manifest["experiment"]=="015-cpu" and manifest["config"]["device"]=="cpu",
            "not an 015 CPU run")
    result = scores.evaluate(folder)
    require(result["complete"] and result["pending_graphs"]==0
            and result["planned_graphs"]==36*len(manifest["config"]["sources"]),
            "unfinished run")
    target = folder/"repeat-score.json"
    if save and not target.exists():
        log.write(target,result)
    require(log.read(target)==result, "score changed")
    outcomes = Counter(row["state"] for values in result["selected"]["rows"].values() for row in values)
    print("verified", result["planned_graphs"], "scores", dict(outcomes), target, flush=True)


def run(folder, args):
    if args.verify:
        cfg = log.read(folder/"manifest.json")["config"]
        require(cfg["sources"]==core.select(cfg["phase"]), "different input images")
        checked = 0
        for item in log.stream_rows(folder/"artifacts.jsonl"):
            path = (folder/item["path"]).resolve()
            require(path.is_relative_to(folder) and path.stat().st_size==item["size"]
                    and sha(path)==item["sha256"], "missing or changed artifact "+item["path"])
            checked += 1
        require(checked>0, "empty evidence")
        print("verified", checked, "artifacts", flush=True)
        calculate(folder, False)
        return
    require(shutil.disk_usage(ROOT).free>5*1024**3,"less than 5 GiB available")
    journal,sources = prepare(folder,args.phase,args.threads)
    if args.prepare_only:
        print(journal.snapshot())
        return
    if args.step=="D":
        from cpu_dino import CpuDetector
        import run_detector
        with patch.object(d,"Detector",lambda: CpuDetector(args.threads)):
            execute(journal, "D", lambda: run_detector.run(journal, sources))
        return
    require(args.step=="graphs", "unexpected CPU stage")
    for row in sources:
        t = journal.tasks.get("D00/"+row["id"])
        require(t and t["state"] not in ("planned","running"), "unfinished D00")
    # Preserve all prompt, pair, graph and scoring code. Only change the transport and device.
    with ExitStack() as stack:
        cpu = CpuServers(folder,args.threads,stack)
        with patch.object(core,"Server",cpu), patch.object(v,"Server",cpu):
            for name in ("Q","G"):
                execute(journal, name, lambda m=name: core.generate(journal,sources,m))
            for name in ("G","Q"):
                execute(journal, "links"+name, lambda m=name: g.infer(journal,sources,m))
    execute(journal, "assemble", lambda: g.assemble(journal,sources))
    calculate(folder,True)


def status(folder):
    # A read-only view of the last complete journal event, safe during a long relation stage.
    tasks = {}
    latest = None
    for entry in log.stream_rows(folder/"tasks.jsonl"):
        tasks[entry["task_id"]] = entry
        latest = entry
    require(latest, "no tasks yet")
    print(latest["utc"], latest["event_seq"], "events", len(tasks), "registered tasks")
    print("outcomes", dict(Counter(row.get("outcome",row["state"]) for row in tasks.values())))
    for group in ("D00","Q","G","link/G","link/Q","graph"):
        subset = [row for k,row in tasks.items() if k.startswith(group+"/")]
        if not subset:
            continue
        ended = sum(r["state"] not in ("planned","running") for r in subset)
        print(group, ended, "/", len(subset), *(r["task_id"] for r in subset if r["state"]=="running"))
    print("score available", (folder/"repeat-score.json").is_file())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--threads",type=int,default=4)
    cli.add_argument("--phase",choices=PHASES,default="smoke")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only",action="store_true")
    mode.add_argument("--verify",action="store_true")
    mode.add_argument("--status",action="store_true")
    mode.add_argument("--step",choices=["D","graphs"],help=argparse.SUPPRESS)
    args = cli.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}",args.label) or args.threads<1:
        cli.error("use an alphanumeric label up to 32 characters and a positive thread count")
    folder = OUTPUT/("cpu-"+args.label)
    require(folder.resolve()==folder,"redirected trial path")
    if args.status:
        status(folder)
        return
    if args.verify:
        require((folder/"manifest.json").is_file(),"missing CPU trial")
    if args.verify or args.prepare_only or args.step:
        with log.lock(folder/"writer.lock"):
            run(folder,args)
    else:
        # Free the detector before loading a language model.
        with log.lock(OUTPUT/"runner.lock"):
            for step in ("D","graphs"):
                subprocess.run([sys.executable,"-B","-X","utf8","-u",str(Path(__file__).resolve()),
                                *sys.argv[1:],"--step",step], cwd=ROOT, check=True)


if __name__=="__main__":
    main()
