"""Framewise Grounding DINO. Only run can enter the GPU lock or construct a model."""
import argparse
from collections import Counter
import csv
from contextlib import closing
from pathlib import Path
import os
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
RUNS = HERE/"runs"
PLAN = HERE/"plan"
sys.path[:0] = [str(EXP/"frame_one"), str(EXP/"objects_replica/record"), str(HERE)]
import split as s
from split import ROOT, BOX, PARTS, metadata, digest, packed, read, sha, write
import replay_inputs as ri
import recognition as r
import detector as d
from sg_log import Journal, lock, utc, stream_rows
import reconstruct as replay

ARMS = {"R2-D": "D-base", "R2-geo": "D-geometry-base"}
PENDING = ("planned", "running")
BOX_CONFIG = {"box-k2-v1": "dc16daa17fdcbf4fd70352dc465c724d7660748156df69121caa2bc24175ec0f",
              "box-gap-v1": "018dc0726fb6687b4d5250b2859046d921a2645b6c8db0b68ba57cbf7913d7d3"}
FIELDS = ("id", "clip_id", "frame_id", "time_s", "t_ms", "sha256")
check = ri.require


def location(dataset, clip, block):
    check((dataset, clip) in s.groups() and block in PARTS, "unknown clip or part")
    if block == "k2":
        return EXP/"runs"/("box-k2-v1" if clip == BOX else dataset+"-k2-v1")
    if clip == BOX and block != "shuffle":
        return EXP/"runs"/"box-gap-v1"
    return RUNS/f"fd-v1-{dataset}-{clip}-{block}"


def scripts():
    return [HERE/"run_dino.py", HERE/"verify_dino.py", HERE/"schedule_dino.py", Path(s.__file__),
            EXP/"recognition.py", EXP/"frames.py", Path(replay.__file__),
            *(EXP/"frame_inputs"/n for n in ("replay_inputs.py", "scan_inputs.py", "frame_catalog.py")),
            *(EXP.parent/"015"/n for n in ("detector.py", "sg_log.py", "run_core.py", "run_detector.py", "vision.py"))]


def assets():
    return {"grounding-dino-tiny/"+x["name"]: x["sha256"] for x in read(d.ASSETS)["files"]}


def partition(dataset, clip, block):
    rows = s.choose(dataset, clip, block)
    path = location(dataset, clip, block)
    check(rows and path.resolve() == path, "empty part or redirected run")
    manifest = read(PLAN/"lock.json")
    for name, fp in manifest["dependencies"].items():
        check(sha(EXP/name) == fp, "changed dependency "+name)
    check(sha(PLAN/"runs.tsv") == manifest["runs"] and sha(PLAN/"methods.tsv") == manifest["methods"],
          "changed runs or schedules")
    with (PLAN/"runs.tsv").open(encoding="utf8", newline="") as file:
        match, = [z for z in csv.DictReader(file, delimiter="\t")
                  if (z["dataset"], z["clip"], z["part"]) == (dataset, clip, block)]
    check(path.relative_to(EXP).as_posix() == match["path"] and len(rows) == int(match["frames"])
          and digest(rows) == match["rows_sha256"], "different input order or metadata")
    return path, rows


def settings(dataset, clip, block, rows):
    return dict(dataset=dataset, clip=clip, block=block, selection=block, sources=[metadata(x) for x in rows],
                asset_manifest=sha(d.ASSETS), assets=assets(), video_sha256=s.video(dataset, clip)["sha256"],
                rows_sha256=digest(rows), registration=sha(PLAN/"lock.json"), queries=r.VOCAB,
                conditions=list(ARMS), code={x.name: sha(x) for x in scripts()}, cacheable=False)


def lines(rows):
    return b"".join(packed(x)+b"\n" for x in rows)


def ids(i):
    return [f"D/{i}/{k}" for k in range(len(r.VOCAB))]


def register(folder, cfg):
    check(folder.parent == RUNS and folder.resolve() == folder, "foreign destination")
    path = folder/"manifest.json"
    fp = digest(cfg)
    sources = lines(cfg["sources"])
    if not path.exists():
        check(not (folder/"tasks.jsonl").exists(), "orphaned tasks")
        for file in scripts():
            write(folder/"recipe"/file.name, file.read_bytes())
        write(folder/"sources.jsonl", sources)
        write(path, dict(schema_version=1, run_id=folder.name, experiment="016", split="development",
                         created=utc(), config=cfg, config_sha256=fp))
    old = read(path)
    check(old["run_id"] == folder.name and old["config"] == cfg and old["config_sha256"] == fp
          and (folder/"sources.jsonl").read_bytes() == sources, "run changed")
    for name, code in cfg["code"].items():
        check(sha(folder/"recipe"/name) == code, "changed run recipe "+name)
    j = Journal(folder, fp)
    for x in cfg["sources"]:
        i, inputs = x["id"], [x["sha256"]]
        for tid, q in zip(ids(i), r.VOCAB, strict=True):
            j.plan(tid, "R2-D", "detection", i, inputs=inputs, meta=dict(query=q))
        for cond in ARMS:
            j.plan(cond+"/"+i, cond, "record", i, parents=ids(i), inputs=inputs)
    check(len(j.tasks) == len(cfg["sources"])*(len(ARMS)+len(r.VOCAB)), "unexpected tasks")
    return j


def packets(clip, rows):
    with patch.object(ri, "HERE", HERE), closing(ri.packets(clip, rows, False, True)) as stream:
        for row, (meta, raw) in zip(rows, stream, strict=True):
            check(metadata(row) == dict(meta, path=row["path"]) and meta["path"] in (None, row["path"])
                  and digest(raw) == row["sha256"], "wrong image or clock")
            yield meta, raw


def spec(cond, artifacts):
    return dict(condition=cond, threshold=.30, cap=None, inputs=artifacts)


def post(cond, predictions):
    nodes, trace = r.detector_nodes(predictions, threshold=.30, cap=None)
    return dict(nodes=nodes, trace=trace, edges=r.geometry(nodes) if cond == "R2-geo" else [])


class NoCache:
    """Keep the native _query byte for byte, disable cross-task reuse in the journal."""
    def __init__(self, j):
        self.j = j

    def execute(self, tid, request, callback):
        return self.j.execute(tid, request, callback, cacheable=False)


def process(j, stream, factory):
    model = None

    def engine():
        nonlocal model
        if model is None:
            model = factory()
            j.append("model", model="Grounding DINO Tiny", environment=model.environment)
        return model

    for pos, (meta, raw) in enumerate(stream, 1):
        i = meta["id"]
        check(meta["sha256"] == digest(raw), "wrong frame bytes")
        for tid, query in zip(ids(i), r.VOCAB, strict=True):
            check(j.tasks[tid]["input_artifact_ids"] == [meta["sha256"]], "wrong planned image")
            r._query(NoCache(j), engine, tid, raw, query)
        for cond in ARMS:
            tid = cond+"/"+i
            if j.tasks[tid]["state"] not in PENDING:
                continue
            parents = [j.tasks[t] for t in ids(i)]
            if any(t.get("outcome") != "ok" for t in parents):
                j.skip(tid, "input unavailable")
                continue
            request = spec(cond, [t["response_artifact_id"] for t in parents])
            j.execute(tid, request, lambda _: post(cond, [j.result(t) for t in ids(i)]), cacheable=False)
        if pos == 1 or pos % 25 == 0:
            print(pos, meta["frame_id"], j.tasks["R2-D/"+i].get("outcome"), flush=True)


def prediction(folder, meta, task, result, ref):
    return dict(schema_version=1, run_id=folder.name, **{k: meta[k] for k in FIELDS},
                task_id=task["task_id"], condition=task["condition_id"], source_ref=ref,
                outcome=task.get("outcome", task["state"]), nodes=(result or {}).get("nodes", []),
                edges=(result or {}).get("edges", []), text="")


def export(j, cfg):
    records = []
    for x in cfg["sources"]:
        for cond in ARMS:
            tid = cond+"/"+x["id"]
            t = j.tasks[tid]
            if t["state"] not in PENDING:
                ref = j.artifacts[t["response_artifact_id"]]["path"] if "response_artifact_id" in t else None
                records.append(prediction(j.folder, x, t, j.result(tid), ref))
    records.sort(key=lambda x: (x["t_ms"], x["frame_id"], x["condition"]))
    write(j.folder/"predictions.jsonl", lines(records))
    return j.snapshot()


def run(mode, dataset, clip, block, limit=None):
    folder, rows = partition(dataset, clip, block)
    check(folder.parent == RUNS, "reused source, verify only")
    cfg = settings(dataset, clip, block, rows)
    with lock(folder/"writer.lock"):
        j = register(folder, cfg)
        pending = [x for x in rows if any(j.tasks[c+"/"+metadata(x)["id"]]["state"] in PENDING for c in ARMS)]
        if mode == "run" and pending:
            selected = pending[:limit]
            clip_meta = s.video(dataset, clip)
            movie = (EXP/clip_meta["path"]).resolve()
            check(movie.is_relative_to(ROOT) and sha(movie) == cfg["video_sha256"], "changed movie")
            with lock(ROOT/".local/scenegraph.gpu.lock"):
                j.append("checks", stage="D", event="start", count=len(selected), pid=os.getpid(), argv=sys.argv)
                try:
                    with r.monitor(j, "D"), closing(packets(clip_meta, selected)) as stream:
                        process(j, stream, d.Detector)
                except BaseException as exc:
                    j.append("checks", stage="D", event="error", message=str(exc))
                    raise
                else:
                    j.append("checks", stage="D", event="end")
                finally:
                    print(export(j, cfg))
        else:
            print(export(j, cfg))


def verified(dataset, clip, block, *, deep=False):
    """Return all records by frame_id and condition in input order, never silently dropping errors."""
    import verify_dino
    return verify_dino.audit(dataset, clip, block, deep=deep)[0]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("plan", "prepare", "run", "verify"))
    cli.add_argument("dataset", choices=("tum", "ego"))
    cli.add_argument("clip")
    cli.add_argument("block", choices=PARTS)
    cli.add_argument("--next", type=int, dest="limit")
    cli.add_argument("--partial", action="store_true")
    args = cli.parse_args()
    if args.limit is not None and (args.limit <= 0 or args.mode != "run"):
        cli.error("--next requires run and a positive integer")
    if args.partial and args.mode != "verify":
        cli.error("--partial requires verify")
    data = args.dataset, args.clip, args.block
    if args.mode == "plan":
        path, rows = partition(*data)
        print(path.relative_to(EXP), len(rows), digest(rows), "new" if path.parent == RUNS else "verify-only")
    elif args.mode == "verify":
        import verify_dino
        print(verify_dino.audit(*data, deep=True, partial=args.partial)[1])
    else:
        run(args.mode, *data, args.limit)


if __name__ == "__main__":
    sys.modules["run_dino"] = sys.modules[__name__]
    main()
