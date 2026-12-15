"""I5 adapter for the independent per-frame staged R1 K2 ledgers."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP / "i5_bridge"), str(EXP / "frame_stage")]
# Import the CLI first: plan also adds local_compare to sys.path, which has another run.py.
import run as bridge_cli
import run_stage as stage
import stage_audit
from plan import Archive, Segment, require, sha

plan = bridge_cli.plan
ARMS = {arm: plan.ARMS[arm] for arm in ("Q-staged", "G-staged")}
PIN_EXTRA = ("sources.jsonl", "conditions.jsonl", "requests.jsonl", "intake.jsonl",
             "record_status.json")


def coverage(dataset, clip_id, deadline=None):
    """Compare the video prefix selection to available *inputs*, not prediction counts."""
    clip, parts = stage.capture(dataset, clip_id)
    seg = Segment(dataset, clip_id, deadline)
    require(clip == seg.clip, "wrong source video")
    rows = {r["frame_id"]: r for r in parts["k2"]}
    available = [fid for fid in seg.required if fid in rows]
    require(all(all(rows[fid][key] == seg.required[fid][key] for key in plan.EVIDENCE)
                for fid in available), "K2 clocks or pixels differ")
    return dict(dataset=dataset, clip=clip_id, through_ms=seg.questions[0]["at_ms"],
                required=len(seg.required), registered_frames=len(rows), shared=len(available),
                missing=[fid for fid in seg.required if fid not in rows],
                unused=len(rows)-len(available), required_ids_sha256=stage.digest(list(seg.required)),
                runs=[stage.run_name(dataset, clip_id, "k2", m) for m in ("Q", "G")])


class FrameArchive(Archive):
    """Replay the original HTTP bytes and reducers before trusting staged graph exports."""
    def __init__(self, name):
        folder = stage.location(name)
        require((folder / "predictions.jsonl").is_file(), "no exported K2 predictions: " + name)
        super().__init__(folder)
        cfg = self.cfg
        require(cfg["worker"] == stage.WORKER and not cfg["mock"] and cfg["selection"] == "k2",
                "expected a non-mock frame_stage k2 run")
        require(cfg["dataset"] in stage.ri.DATASETS, "unexpected dataset")
        self.pin.update({f: sha(folder / f) for f in PIN_EXTRA})
        self.clip, blocks = stage.capture(cfg["dataset"], cfg["clip_id"])
        rows = blocks["k2"]
        self.by_id = {stage.source(r)["id"]: r for r in rows}
        base = stage.design(cfg["dataset"], self.clip, "k2", cfg["model"], rows)
        full = len(self.pred) == len(rows) * len(stage.MODES)
        with stage.recipe():
            require(stage.open_config(folder, base) == cfg, "changed upstream manifest")
            self.audit = stage_audit.verify(folder, cfg, self.clip, rows, partial=not full)
        self.check_pin()

    def check_pin(self):
        require(self.pin == {f: sha(self.folder / f) for f in self.pin}, "source changed during read")

    def raw(self, ident):
        # K2 has cached paths. If absent, reproduce the exact registered PNG in memory.
        row = self.by_id[ident]
        (_, png, _), = stage.entries(self.clip, [row])
        return png


def configure(src, seg, arm, view, questions, pilot, methods):
    require(src.clip == seg.clip and arm == src.cfg["model"] + "-staged" and arm in ARMS,
            "R1 clip or model mismatch")
    require(plan.eligible(arm, view)[0] in src.cfg["conditions"], "wrong R1 view")
    cfg = plan.configure(src, seg, arm, view, questions, pilot, methods)
    cfg["bridge"].update(source_path=src.folder.relative_to(EXP).as_posix(),
                         upstream_audit=src.audit)
    return cfg


@contextmanager
def connected():
    """Only alter this CLI process. Leave downstream checks, dispatch and ranking intact."""
    require(Path(bridge_cli.__file__).resolve() == EXP/"i5_bridge/run.py", "wrong CLI")
    scripts = [*plan.rq.PROGRAM, HERE/"adapter.py", Path(stage_audit.__file__)]
    require(len(scripts) == len({p.name for p in scripts}), "recipe collision")
    with patch.object(bridge_cli, "HERE", HERE), patch.object(bridge_cli, "ARMS", ARMS), \
            patch.object(bridge_cli, "archive", FrameArchive), \
            patch.object(bridge_cli, "configure", configure), patch.object(plan.rq, "PROGRAM", scripts):
        yield bridge_cli


def catalog(args):
    parser = argparse.ArgumentParser(description="Check K2 input coverage with no model outputs.")
    parser.add_argument("--dataset", choices=stage.ri.DATASETS)
    parser.add_argument("--clip")
    parser.add_argument("--through-ms", type=int)
    a = parser.parse_args(args)
    require(a.through_ms is None or a.clip, "choose just one clip for a custom deadline")
    found = 0
    for dataset in [a.dataset] if a.dataset else stage.ri.DATASETS:
        for clip in stage.read(EXP/(dataset+"_sources.json"))["clips"]:
            if a.clip and a.clip != clip["clip_id"]:
                continue
            record = coverage(dataset, clip["clip_id"], a.through_ms)
            print(stage.s.packed(record).decode(), flush=True)
            found += 1
    require(found, "no such clip")


def inspect_source(args):
    parser = argparse.ArgumentParser(description="Check both views, even when I5 would reject a failed seed.")
    parser.add_argument("source", help="name under frame_stage/runs")
    parser.add_argument("--through-ms", type=int)
    a = parser.parse_args(args)
    src = FrameArchive(a.source)
    seg = Segment(src.cfg["dataset"], src.clip["clip_id"], a.through_ms)
    arm = src.cfg["model"] + "-staged"
    results = []
    for view in ("global", "local"):
        _, meta = plan.seed(src, seg, arm, view)
        results.append({k: meta[k] for k in ("run", "condition", "view", "status", "required",
                                             "usable", "missing", "failed", "issues")})
    src.check_pin()
    print(stage.s.packed(dict(through_ms=seg.questions[0]["at_ms"], views=results)).decode())


if __name__ == "__main__":
    if sys.argv[1:2] == ["catalog"]:
        catalog(sys.argv[2:])
    elif sys.argv[1:2] == ["inspect"]:
        inspect_source(sys.argv[2:])
    else:
        if any(k in sys.argv for k in ("--help", "-h")):
            print("Adapter commands: catalog, inspect. For prepare, override the legacy source root below:")
            print("source = NAME under 016/frame_stage/runs, output = NAME under 016/i5_frame/.local/runs")
        with connected() as cli:
            cli.cli()
