"""Rebuild the 015 field-order graphs from saved HTTP replies; never start a model."""
import argparse
from collections import Counter
import gzip
import os
from pathlib import Path
import re
import tempfile

from check_order import DATA, ORDER, PHASES, original, plan, read, sha, digest, packed, require

DERIVED = ("wire.bin", "crop.jpg")


def verify_plan():
    """Regenerate the complete study design from the public parent trial alone."""
    cfg, tickets, cells = plan.build()
    require(packed(cfg) + b"\n" == plan.CONFIG.read_bytes() and cells == plan.LEDGER.read_bytes()
            and digest(tickets) == cfg["requests"] and len(tickets.splitlines()) == cfg["total"],
            "plan drift")
    print("plan matched:", cfg["cells"], "paired graphs,", cfg["total"], "registered requests,",
          cfg["missing"], "unavailable source; no responses generated")


def registration():
    # Inference checks the versions of Torch and Transformers. Reading archived
    # responses uses neither; keep every data and source check independent of them.
    cfg = read(plan.CONFIG)
    require(cfg["ledger"] == sha(plan.LEDGER) and cfg["code"] == plan.inputs()
            and cfg["requests"] == sha(plan.JOBS) and cfg["images"] == plan.select("dev40"),
            "changed plan, photos, code or jobs")
    jobs = list(plan.stream_rows(plan.JOBS))
    require(len(jobs) == len({j["task_id"] for j in jobs}) == cfg["total"], "registration size")
    return cfg, jobs


def material_path(root, row):
    key = row["attempt_id"]
    name = Path(row["path"]).name
    require(name in DERIVED and re.fullmatch("[a-f0-9]{32}", key)
            and row["path"] == f"raw/{key[:2]}/{key}/{name}", "unexpected derived path")
    path = root / row["path"]
    require(path.resolve() == path and not path.is_symlink() and path.parent.is_dir(), "redirected or missing trial")
    return path


def restore_one(path, data, row):
    """Publish a complete verified file or leave the existing file untouched."""
    require(data is not None and len(data) == row["size"] and digest(data) == row["sha256"],
            "derived data differs from recorded digest: " + str(path))
    if path.exists():
        require(sha(path) == row["sha256"], "existing input differs: " + str(path))
        return 0
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.close()
            if os.name == "nt":
                tmp.rename(path)
            else:
                os.link(tmp, path)
        finally:
            f.close()
            tmp.unlink(missing_ok=True)
    return 1


def restore_inputs(cfg, jobs, origins):
    """Only wire bytes and crops are derivable. Never synthesize a server response."""
    run = original.RUN
    lookup = {j["task_id"]: j for j in jobs}
    paths = {v["id"]: plan.ROOT / v["path"] for v in cfg["images"]}
    require(run.resolve() == run and origins <= lookup.keys(), "invalid evidence root or unknown request")
    last = None
    written = Counter()
    counts = Counter()
    for row in plan.stream_rows(run / "artifacts.jsonl"):
        task = row["task_id"]
        if task not in origins or Path(row["path"]).name not in DERIVED:
            continue
        path = material_path(run, row)
        if task != last:
            _, crop, wire = original.material(cfg, lookup[task], paths)
            last = task
        written[path.name] += restore_one(path, wire if path.name == "wire.bin" else crop, row)
        counts[path.name] += 1
        if sum(counts.values()) % 5000 == 0:
            print("checked derived inputs", dict(counts), flush=True)
    print("derived input hashes matched", dict(counts), "created", dict(written), flush=True)


def graph_check(phase, parent, responses, index, keys):
    scores, rows = original.compute(parent, phase, responses)
    report = read(ORDER / "reports" / phase / "summary.json")
    blobs = {"graph": ("graphs.jsonl", b"".join(packed(r)+b"\n" for r in rows)),
             "index": ("index.json", packed({k: index[k] for k in keys}) + b"\n")}
    require(packed(scores) == packed(report["scores"]) and report["cells"] == len(rows)
            and report["requests"] == len(keys), "score differs " + phase)
    for kind, (name, b) in blobs.items():
        require(digest(b) == report[kind + "_sha256"] and
                b == gzip.decompress((DATA / phase / (name + ".gz")).read_bytes())
                == (plan.BASE / phase / name).read_bytes(), "reassembly differs " + phase + "/" + name)
    print(phase, len(rows), "graphs rebuilt from saved responses,", len(keys),
          "registered requests; graph, attempt index and all paired scores matched", flush=True)


def run(phases, restore):
    cfg, jobs = registration()
    parent = plan.source()
    require(parent.seq == cfg["parent_seq"] and parent.fp == cfg["parent_fp"], "wrong parent snapshot")
    selected = {p: original.required(parent, p) for p in phases}
    keys = set().union(*selected.values())
    tasks = {v["task_id"]: v for v in plan.stream_rows(original.RUN / "tasks.jsonl") if v["task_id"] in keys}
    require(tasks.keys() == keys and all(t["state"] in ("finished", "reused", "upstream_failed")
            for t in tasks.values()), "missing or pending calls")
    origins = {v.get("reused_from", k) for k, v in tasks.items() if v["state"] != "upstream_failed"}
    require(len(phases) != len(PHASES) or len(keys) == cfg["total"], "incomplete coverage")
    print(len(keys), "unique registered requests,", len(origins), "executed requests", flush=True)
    if restore:
        restore_inputs(cfg, jobs, origins)
    # Use the archived protocol's own verifier and graph builder unchanged. A
    # request shared across phases is checked once, then assigned to both panels.
    responses, index = original.replay(cfg, jobs, keys)
    require({v["origin"] for v in index.values() if "origin" in v} == origins, "different executed subset")
    for phase in phases:
        graph_check(phase, parent, responses, index, selected[phase])
    print("recorded attempt IDs:", len({a["id"] for v in index.values() for a in v.get("trials", [])}))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phases", nargs="*", metavar="PHASE", help="main, dino or relay; default all three")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--verify-plan", action="store_true",
                       help="rebuild the 1760 planned comparisons using dev40-v1-records only")
    modes.add_argument("--restore-inputs", action="store_true",
                     help="restore only missing crops and wire bodies from the parent trial after SHA-256 checks")
    options = cli.parse_args()
    chosen = options.phases or PHASES
    require(set(chosen) <= set(PHASES) and len(set(chosen)) == len(chosen), "unknown or repeated phase")
    if options.verify_plan:
        require(not options.phases, "--verify-plan always covers the full design")
        verify_plan()
    else:
        run(chosen, options.restore_inputs)
