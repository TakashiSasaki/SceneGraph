"""Verify the first Gemma frame and 18 new inventory calls in isolated directories."""
import argparse
from contextlib import contextmanager, ExitStack
import re
import sys
from unittest.mock import patch

from check import EXP, require
from run_versions import check_versions

HERE = EXP / "016/frame_stage/first_retry"
sys.path.insert(0, str(HERE))
try:
    import probe
    import replay
except ModuleNotFoundError as exc:
    if exc.name != "av":
        raise
    raise SystemExit("PyAV missing. Use this Python to install -r reproduce/replay.txt.") from None

ROOT = EXP.parent
ARCHIVE = ROOT / ".local/replay-frames/runs"
SOURCE = ARCHIVE / probe.ORIGINAL.name
TRIAL = ARCHIVE / probe.RUN.name


def target(label):
    if label is None:
        return TRIAL
    require(re.fullmatch("[A-Za-z0-9_-]{1,32}", label), "invalid repeat label")
    return ROOT / ".local" / ("repeat-first-" + label) / "runs" / TRIAL.name


@contextmanager
def isolated(label=None):
    """A partial journal for the first image must not occupy a real frame-stage run."""
    folder = target(label)
    require(SOURCE.resolve() == SOURCE and folder.resolve() == folder and
            folder not in (probe.RUN, probe.ORIGINAL, SOURCE), "redirected folder")
    with ExitStack() as stack:
        for module in (probe, replay):
            stack.enter_context(patch.multiple(module, ORIGINAL=SOURCE, RUN=folder))
        if label is not None:
            def report(path, data, save):
                relative = path.relative_to(HERE / "reports")
                require(relative.as_posix() in ("rows.tsv", "summary.tsv", "receipt.json"), "unexpected result")
                dest = folder.parent.parent / "reports" / relative
                require(dest.resolve() == dest, "redirected report")
                probe.put(dest, data, save)
            stack.enter_context(patch.object(replay, "put", report))
        yield folder


def source():
    with probe.a.recipe():
        cfg, tasks, blobs, size = probe.config()
        baseline = replay.originals(cfg, blobs, size)
    require([r["state"] for r in baseline] == ["truncated"] * 3 + ["ok"] * 3 and
            len(tasks) == 18 and len(blobs) == 6, "unexpected source or controls")
    print("6 original responses and 18 registered requests verified")
    return cfg, tasks, blobs, size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["source", "verify", "runtime", "run"])
    parser.add_argument("--label", help="use a new output folder for GPU inference or check a named repeat")
    args = parser.parse_args()
    if args.action == "run" and args.label is None:
        parser.error("provide --label for an independent trial")
    if args.action in ("source", "runtime") and args.label is not None:
        parser.error("use --label only for run or verify")
    with isolated(args.label) as folder:
        if args.action == "source":
            source()
            return
        if args.action in ("runtime", "run"):
            check_versions(probe.read(HERE / "registration/config.json")["packages"])
            import infer
            infer.portable()
            if args.action == "runtime":
                cfg, _, _, _ = source()
                with probe.a.recipe():
                    actual = probe.a.runtime(False)
                require(probe.digest(actual["weights"]) == cfg["weights"], "model or runtime files changed")
                require(actual["code"] == cfg["scripts"], "different source code")
                require(actual["packages"] == cfg["packages"], "different package versions")
                print("model, runtime and code identities matched; no model started")
                return
            print("repeat", folder, flush=True)
            with probe.a.recipe():
                probe.run(*probe.config())
            replay.verify(True)
        replay.verify(False)


if __name__ == "__main__":
    main()
