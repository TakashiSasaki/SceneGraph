"""Repeat the frozen 015 field-order comparison without writing into the archived trial."""
import argparse
from collections import Counter
from contextlib import contextmanager, ExitStack
import re
from unittest.mock import patch

from check import require
from run_versions import check_versions
from replay_order import plan, original, registration
import send_order as sender
from sg_log import lock, packed, digest, sha


def location(label):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", label):
        raise ValueError("choose a short alphanumeric label, hyphens and underscores allowed")
    where = plan.ROOT / ".local" / ("repeat-order-" + label) / "field-order-v1"
    require(where.name == plan.BASE.name and where.resolve() == where and where != plan.BASE,
            "the repeat must use a separate directory")
    return where


@contextmanager
def isolated(where):
    """Keep all pinned code and reference paths intact. Change the destinations only."""
    run = where / "inference"
    overrides = [(plan, "BASE", where), (plan, "JOBS", where / "requests.jsonl"),
                 (sender, "BASE", where), (sender, "RUN", run),
                 (original, "BASE", where), (original, "RUN", run), (original, "HERE", where)]
    with ExitStack() as stack:
        for module, key, value in overrides:
            require(value.resolve() == value and value.is_relative_to(where), "redirected destination")
            stack.enter_context(patch.object(module, key, value))
        yield


def check_material(cfg, jobs, full):
    """Sample every phase/model/stage/arm, or compare all available original requests."""
    sources = {p["id"]: plan.ROOT / p["path"] for p in cfg["images"]}
    require(len(sources) == 40 and all(sha(sources[p["id"]]) == p["sha256"] for p in cfg["images"]),
            "different photos")
    visited = set()
    counts = Counter()
    for t in jobs:
        if not t["attempt"]:
            counts["missing"] += 1
            continue
        key = tuple(t[k] for k in ("phase", "model", "stage", "arm"))
        if not full and key in visited:
            continue
        request, _, wire = sender.material(cfg, t, sources)
        require(digest(wire) == request["transport"]["wire_sha256"], "transport changed")
        visited.add(key)
        counts["checked"] += 1
    require(len(visited) > 0 and counts["missing"] == cfg["missing"] and
            (not full or counts["checked"] + counts["missing"] == cfg["total"]), "incomplete material check")
    print("prepared", counts["checked"], "inputs in", len(visited), "groups,",
          counts["missing"], "source unavailable; no model started")


def prepare(full):
    cfg, tickets, ledger = plan.build()
    require(plan.CONFIG.read_bytes() == packed(cfg) + b"\n" and plan.LEDGER.read_bytes() == ledger
            and digest(tickets) == cfg["requests"], "registration differs from published plan")
    plan.publish(plan.JOBS, tickets, True)
    cfg, jobs = registration()
    check_material(cfg, jobs, full)
    print(cfg["cells"], "graphs,", cfg["total"], "planned requests,", cfg["requests"])


def runtime():
    import infer
    infer.portable()
    cfg, jobs = plan.load()
    require(cfg["weights"] == sender.check_model_files(), "different model or runtime")
    print("checked versions, model and runtime files for", len(jobs), "requests; no model started")


def repeat(stage, phase, full=False):
    require(stage in ("prepare", "runtime", "run", "verify"), "unknown action")
    if stage == "prepare":
        return prepare(full)
    check_versions(plan.read(plan.CONFIG)["versions"])
    if stage == "runtime":
        return runtime()
    require(phase in plan.PHASES, "select main, dino, or relay")
    if stage == "run":
        import infer
        import torch
        require(torch.cuda.is_available(), "a CUDA GPU is needed to run the original benchmark")
        infer.portable()
        sender.launch(phase)
        original.run(phase, True)
    original.run(phase, False)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", help="use the same label to resume or a new one to start fresh")
    cli.add_argument("action", choices=["prepare", "runtime", "run", "verify"])
    cli.add_argument("--phase", choices=plan.PHASES)
    cli.add_argument("--all-inputs", action="store_true", help="prepare every original payload, not only a sample")
    args = cli.parse_args()
    if (args.action in ("run", "verify")) != bool(args.phase):
        cli.error("pass --phase for run or verify only")
    if args.all_inputs and args.action != "prepare":
        cli.error("--all-inputs is for prepare only")
    folder = location(args.label)
    if args.action != "prepare" and not (folder / "requests.jsonl").is_file():
        cli.error("run prepare with this label first")
    print("repeat", folder, flush=True)
    with isolated(folder), lock(folder / "repeat.lock"):
        repeat(args.action, args.phase, args.all_inputs)


if __name__ == "__main__":
    main()
