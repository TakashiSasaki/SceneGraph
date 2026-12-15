"""C02: independently run each depth and tile setting. Pair thresholds on identical raw detections."""
from dataclasses import dataclass
import csv
import io
from itertools import product
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REG = HERE / "registration"
EXP = HERE.parent
sys.path.insert(0, str(EXP))
from stage_v2 import staged as s
import render_input
import stage_v2

PILOT = "render-pilot-v1"
PIN = {
    PILOT: "c4dffa97f544f3d8769d7138589d7ac71584b52c922c22b7fbf6d06b281cdde5",
    "render-stage-Q-v2": "227c5be91e95fefe073ebfbe03a57cd2c5ffb7b8a039246dee5a31002180d1fb",
    "render-stage-G-v2": "ee287f32a2176d31e1a3c1e5c2c56697f4117eb4062d78e15d43a3d888acf5bd",
}
MODES = ("r1-global", "r1-local", "r5-global", "r5-local")
FRAME_IDS = [f"r22_{i:08d}" for i in range(6)]


def require(test, detail):
    if not test:
        raise ValueError(detail)


@dataclass(frozen=True)
class Trial:
    model: str
    tiles: bool
    max_depth: int
    threshold: int

    @property
    def reused(self):
        return (self.tiles, self.max_depth, self.threshold) == (False, 2, 20)

    @property
    def name(self):
        if self.reused:
            return f"render-stage-{self.model}-v2"
        return f"scope-grid-{self.model}-t{int(self.tiles)}-d{self.max_depth}-b{self.threshold}-v1"

    @property
    def modes(self):
        return list(MODES if self.threshold == 20 else MODES[2:])

    @property
    def conditions(self):
        return [s.condition(self.model, mode) for mode in self.modes]

    @property
    def folder(self):
        path = s.run_path(self.name)
        require(path.resolve() == path and path.parent == EXP / "runs", "invalid run folder")
        return path

    def parameters(self):
        return dict(run_id=self.name, model=self.model, tiles=int(self.tiles),
                    max_depth=self.max_depth, box=f"0.{self.threshold}")


TRIALS = [Trial(*params) for params in product("QG", (False, True), (0, 1, 2), (20, 30))]
BY_ID = {x.name: x for x in TRIALS}
NEW = [x for x in TRIALS if not x.reused]


def tsv(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def matrix():
    return [dict(**x.parameters(), mode=mode, condition=condition, reused=int(x.reused), frames=6)
            for x in TRIALS for mode, condition in zip(x.modes, x.conditions, strict=True)]


def pinned(name):
    manifest = s.read(s.run_path(name) / "manifest.json")
    require(manifest["run_id"] == name and manifest["config_sha256"] == PIN[name] ==
            s.digest(manifest["config"]), "pilot registration changed " + name)
    return manifest["config"]


def sources():
    rows = render_input.sources("pilot")
    require([r["id"] for r in rows] == FRAME_IDS and
            rows == pinned(PILOT)["sources"] and len({r["sha256"] for r in rows}) == 6, "pilot selection")
    return rows


def base(trial, rows):
    return dict(sources=rows, dataset="render3d", selection="pilot_" + s.sha(EXP / "render_variants.py")[:16],
                model=trial.model, modes=trial.modes, conditions=trial.conditions, steps=s.steps(trial.modes),
                tiles=trial.tiles, max_depth=trial.max_depth, box=trial.threshold / 100,
                batch=12, limit=None, method="single-phrase DINO with assigned category", mock=False)


def check_reference(trial, rows):
    require(trial.reused, "not a reference")
    cfg = pinned(trial.name)
    expected = base(trial, rows)
    expected.update(modes=list(s.MODES), conditions=[s.condition(trial.model, m) for m in s.MODES])
    require(all(cfg[k] == v for k, v in expected.items()), "nonmatching reference")
    require(cfg["weights"] == pinned(PILOT)["assets"], "different model assets")
    return cfg


def queue():
    jobs = ["016/scope_grid/grid.py check"]
    for x in TRIALS:
        phases = (["propose", "D", "verify"] if x.threshold == 20 else ["project", "verify"])
        if not x.reused:
            jobs.extend(f"016/scope_grid/grid.py {phase} {x.name}" for phase in phases)
        jobs.append(f"016/scope_grid/score.py {x.name} --save")
    jobs.extend(["016/scope_grid/score.py all --save", "016/scope_grid/score.py all"])
    return ("\n".join(jobs)+"\n").encode()
