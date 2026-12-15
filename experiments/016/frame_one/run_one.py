"""Run R1 one-pass only on missing PNGs, or a fresh independent K4 pass."""
import argparse
import os
from pathlib import Path
import sys

from split import (HERE, EXP, ROOT, choose, video, metadata, packets, groups, location,
                   arm, read, sha, write, packed, digest, PARTS, BOX)
import recognition as base
from sg_log import lock, Journal, utc


def records(dataset, clip, block):
    if block == "k2" or (clip == BOX and block != "shuffle"):
        raise ValueError("already in existing recognition runs")
    rows = choose(dataset, clip, block)
    if not rows:
        raise ValueError("no work")
    return rows


def scripts():
    return [Path(__file__), HERE/"split.py", EXP/"recognition.py", EXP/"frames.py",
            *(EXP/"frame_inputs"/f for f in ("replay_inputs.py", "scan_inputs.py", "frame_catalog.py")),
            *(EXP.parent/"015"/f for f in ("vision.py", "sg_log.py", "run_core.py"))]


def config(data, clip, block, model, selected, assets):
    return dict(dataset=data, clip=clip, block=block, sources=[metadata(r) for r in selected],
                conditions=[arm(model, "one-global")], model=model, assets=assets,
                code={p.name:sha(p) for p in scripts()}, catalog=sha(EXP/"frame_inputs/reports/lock.json"),
                schedules=sha(HERE/"registration/schedules.tsv.gz"), cacheable=False)


def configure(folder, cfg):
    path = folder/"manifest.json"
    fp = digest(cfg)
    if path.exists():
        old = read(path)
        if old["run_id"] != folder.name or old["config"] != cfg or old["config_sha256"] != fp:
            raise ValueError("frozen job mismatch")
    else:
        if (folder/"tasks.jsonl").exists():
            raise ValueError("orphaned tasks")
        for p in scripts():
            write(folder/"recipe"/p.name, p.read_bytes())
        write(folder/"sources.jsonl", b"".join(packed(r)+b"\n" for r in cfg["sources"]))
        write(path, dict(schema_version=1, run_id=folder.name, experiment="016", program="frame_one",
                         split="development", created=utc(), config_sha256=fp, config=cfg))
    if (folder/"sources.jsonl").read_bytes() != b"".join(packed(r)+b"\n" for r in cfg["sources"]):
        raise ValueError("changed source list")
    j = Journal(folder, fp)
    cond, = cfg["conditions"]
    for r in cfg["sources"]:
        j.plan(cond+"/"+r["id"], cond, "record", r["id"], inputs=[r["sha256"]])
    if len(j.tasks) != len(cfg["sources"]):
        raise ValueError("unexpected tasks")
    return j


def export(j, cfg):
    out = []
    cond, = cfg["conditions"]
    for r in cfg["sources"]:
        tid = cond+"/"+r["id"]
        task = j.tasks[tid]
        if task["state"] in ("planned", "running"):
            continue
        if task["state"] != "finished":
            raise ValueError("unexpected task state")
        result = j.result(tid) or {}
        ref = j.artifacts[task["response_artifact_id"]]["path"]
        row = dict(**j.base, **{k:r[k] for k in ("id","clip_id","frame_id","time_s","t_ms","sha256")},
                   task_id=tid, condition=cond, source_ref=ref, outcome=task["outcome"],
                   nodes=result.get("nodes", []), edges=result.get("edges", []), text="")
        out.append(row)
    out.sort(key=lambda r:(r["t_ms"],r["frame_id"]))
    write(j.folder/"predictions.jsonl", b"".join(packed(x)+b"\n" for x in out))
    return j.snapshot()


def call(j, condition, server, meta, raw):
    if digest(raw) != meta["sha256"]:
        raise ValueError("input changed")
    tid = condition+"/"+meta["id"]
    spec = base.graph_request(server.m, raw)
    if spec["image_sha256"] != meta["sha256"] or condition != arm(server.m, "one-global"):
        raise ValueError("wrong task")
    j.execute(tid, spec, lambda folder:base.visual(server, folder, spec, raw, "graph"), cacheable=False)


def execute(j, cfg, pending, server, decoder=packets):
    cond, = cfg["conditions"]
    stream = decoder(video(cfg["dataset"], cfg["clip"]), pending, False, False)
    for row, (meta, raw) in zip(pending, stream, strict=True):
        if metadata(row) != dict(meta, path=row["path"]) or meta["path"] not in (None, row["path"]):
            raise ValueError("decoder order or bytes changed")
        call(j, cond, server, meta, raw)
        print(meta["frame_id"], j.tasks[cond+"/"+meta["id"]]["outcome"], flush=True)


def run(mode, dataset, clip, block, model):
    rows = records(dataset, clip, block)
    folder = location(dataset, clip, block, model, "one-global")
    if folder.parent != HERE/"runs" or not folder.resolve().is_relative_to((HERE/"runs").resolve()):
        raise ValueError("wrong destination")
    with lock(ROOT/".local/scenegraph.gpu.lock"), lock(folder/"writer.lock"):
        reg = read(HERE/"registration/summary.json")
        if (sha(HERE/"split.py") != reg["split_sha256"] or
                sha(HERE/"registration/schedules.tsv.gz") != reg["matrix_sha256"] or
                sha(EXP/"frame_inputs/reports/lock.json") != reg["input_lock"]):
            raise ValueError("different registration")
        cfg = config(dataset, clip, block, model, rows, base.check_model_files())
        j = configure(folder, cfg)
        cond, = cfg["conditions"]
        pending = [r for r in rows if j.tasks[cond+"/"+metadata(r)["id"]]["state"] in ("planned", "running")]
        if mode == "run" and pending:
            j.append("checks", stage=model, event="start", pid=os.getpid(), argv=sys.argv)
            try:
                with base.monitor(j, model), base.v.Server(model, folder).running() as server:
                    execute(j, cfg, pending, server)
            except BaseException as exc:
                j.append("checks", stage=model, event="error", message=str(exc))
                raise
            else:
                j.append("checks", stage=model, event="end")
            finally:
                print(export(j, cfg))
        else:
            print(export(j, cfg))
        if mode == "run" and any(t["state"] != "finished" for t in j.tasks.values()):
            raise ValueError("unfinished requests")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("prepare", "run"))
    p.add_argument("dataset", choices=("tum", "ego"))
    p.add_argument("clip")
    p.add_argument("block", choices=PARTS[1:])
    p.add_argument("model", choices=["Q","G"])
    args = p.parse_args()
    if (args.dataset,args.clip) not in groups():
        p.error("invalid clip")
    run(**vars(args))
