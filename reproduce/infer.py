"""Rerun 015 core or one C02 threshold pair under new IDs on an idle Windows NVIDIA host."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch

from models import EX, ROOT, RUNTIME, models
from restore import require, sha

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
sys.path.insert(0,str(EX/"015"))
import run_core as core
import vision
import sg_log as log


def portable():
    """Preserve the accepted file identities, replacing only historical absolute paths."""
    spec = [(p,info) for m,p,info in models() if m in ("Q","G")]
    require(vision.BINARY == RUNTIME/"llama-server.exe", "runtime path")
    for current,(p,info) in zip(vision.WEIGHTS,spec,strict=True):
        require(current["expected"] == info["sha256"] == current["actual"], "model pin")
        current["path"] = str(p)
    require(core.WEIGHTS is vision.WEIGHTS, "two weight tables")
    runtime = log.read(Path(__file__).with_name("runtime-files.json"))
    require({p.name for p in RUNTIME.iterdir() if p.suffix.lower()==".dll" or p==vision.BINARY}
            == set(runtime), "install the pinned CUDA runtime with models.py runtime")
    for name,expected in runtime.items():
        require(sha(RUNTIME/name)==expected, "changed binary "+name)


def report(folder,data):
    target = folder/"repeat-score.json"
    with log.lock(folder/"writer.lock"):
        if target.exists():
            require(log.read(target)==data, "score changed, inspect the previous run")
        else:
            log.write(target,data)
    print("score",target,flush=True)


def still(name,phase,step):
    import evaluate_core as metric
    folder = core.HERE/"runs"/name
    stages = {"prepare":["prepare"],
              "inputs":["Q","G","DX" if phase in ("dev8","dev40") else "D"],
              "links":["linksQ","linksG","assemble"]}
    with patch.object(sys,"argv",[core.__file__,name,phase,*stages[step]]):
        core.main()
    if step=="links":
        result = metric.evaluate(folder)
        require(result["complete"] and result["pending_graphs"]==0, "unfinished graph set")
        report(folder,result)


def score_grid(folder, config, score):
    # No annotations have been passed to propose / D / verify.
    state = log.read(folder/"record_status.json")
    require(state["pending_records"]==0, "unfinished output")
    refs = score.references()
    expected = {(r["id"],c) for r in config["sources"] for c in config["conditions"]}
    results = []
    for row in log.stream_rows(folder/"predictions.jsonl"):
        key = row["id"],row["condition"]
        require(key in expected and refs[row["id"]]["sha256"]==row["sha256"], "wrong prediction")
        expected.remove(key)
        results.append(dict(condition=row["condition"],image=row["id"],
                            assessment=score.metric.score(row,refs[row["id"]],[])))
    require(not expected, "missing predictions")
    report(folder,dict(status=state,scores=results))


def project_from(parent, child, config, project, s):
    """Reuse the paired .20 raw detections, with the published subset and reduction code."""
    with s.lock(parent/"writer.lock"), s.lock(child/"writer.lock"):
        arc = project.Archive(parent)
        require(s.read(parent/"record_status.json")["pending_records"]==0, "incomplete .20 run")
        j = s.Journal(child,s.digest(config))
        if all(j.tasks.get("r5-pool/"+r["id"],{}).get("outcome")=="ok" for r in config["sources"]):
            require(not s.pending(j,config,"D"),"inconsistent projection")
            return
        j.append("checks",stage="project",event="start",parent=arc.name)
        try:
            reused = 0
            for row in config["sources"]:
                frame = s.Frame(j,config,row,arc.raw(row["id"]))
                reused += project.derive(frame,arc)
            arc.check_pin()
            require(not s.pending(j,config,"D"), "incomplete projection")
        except BaseException as exc:
            j.append("checks",stage="project",event="error",message=str(exc))
            raise
        j.append("checks",stage="project",event="end",queries_reused=reused)
        print("projected",reused,s.export(j,config),flush=True)


def grid(name, model, tiles, depth, step):
    sys.path.insert(0,str(EX/"016/scope_grid"))
    import design
    import score
    import project
    s = design.s
    rows = design.render_input.sources("pilot")
    require([r["id"] for r in rows]==design.FRAME_IDS, "pilot images")
    with design.stage_v2.inventory_mode():
        runtime = s.runtime_hashes()
        folders = [s.run_path(name+"-b"+str(t)) for t in (20,30)]
        configs = []
        for threshold,folder in zip((20,30),folders,strict=True):
            trial = design.Trial(model,bool(tiles),depth,threshold)
            config = {**design.base(trial,rows),**runtime}
            if threshold==30:
                config.update(parent_config=s.digest(configs[0]),projection=s.sha(design.HERE/"project.py"))
            configs.append(config)
            with s.lock(folder/"writer.lock"):
                if not (folder/"manifest.json").exists():
                    require(step=="prepare","missing registration")
                    s.register(folder,config)
                actual = s.read(folder/"manifest.json")
                require(actual["run_id"]==folder.name and actual["config"]==config and
                        actual["config_sha256"]==s.digest(config), "different configuration")
        first,second = folders
        if step=="prepare":
            print("registered",first,second,flush=True)
        elif step=="inputs":
            s.execute(first.name,"propose")
            s.execute(first.name,"D")
        elif step=="links":
            s.execute(first.name,"verify")
            score_grid(first,configs[0],score)
            project_from(first,second,configs[1],project,s)
            s.execute(second.name,"verify")
            score_grid(second,configs[1],score)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study",choices=["015","016"])
    parser.add_argument("label",help="A new label of 1 to 32 letters, digits, underscores or dashes")
    parser.add_argument("--phase",choices=["smoke","dev8","dev40","test"])
    parser.add_argument("--model",choices=["Q","G"])
    parser.add_argument("--tiles",type=int,choices=[0,1])
    parser.add_argument("--depth",type=int,choices=[0,1,2])
    parser.add_argument("--prepare-only",action="store_true",help="Register inputs, no model inference")
    parser.add_argument("--step",choices=["prepare","inputs","links"],help=argparse.SUPPRESS)
    a = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", a.label):
        parser.error("unsafe label")
    options = [a.model,a.tiles,a.depth]
    if a.study=="015":
        if a.phase is None or any(x is not None for x in options):
            parser.error("015 takes --phase")
    elif a.phase is not None or None in options:
        parser.error("016 takes --model, --tiles and --depth")
    name = "repeat-"+a.label
    if a.step is None:
        if not a.prepare_only:
            import torch
            require(torch.cuda.is_available(), "need CUDA-enabled PyTorch for the GPU benchmark")
        # Exit the DINO process before loading the language models again.
        for step in (["prepare"] if a.prepare_only else ["prepare","inputs","links"]):
            subprocess.run([sys.executable,"-B","-X","utf8","-u",str(Path(__file__).resolve()),
                            *sys.argv[1:],"--step",step],cwd=ROOT,check=True)
        return
    portable()
    if a.study=="015":
        still(name,a.phase,a.step)
    else:
        grid(name,a.model,a.tiles,a.depth,a.step)


if __name__ == "__main__":
    main()
