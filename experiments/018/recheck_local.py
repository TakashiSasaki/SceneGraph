"""Recompute plans from archived K2 runs on the original PC without using the GPU.

Run from the repository root with the environment used for experiment 016.
This is a reusable version of the two read-only commands issued on 2026-12-31.
"""
import json
import os
import sys
import time
from datetime import datetime, timezone

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.path.insert(0, "experiments/016/local_compare")
import run
from records import staged, require


def recheck(number, name):
    before = time.monotonic()
    path = staged.run_path(name)
    cfg = run.config(path)
    parent = run.reopen(cfg)
    rebuilt, pools, requests = run.freeze(parent, cfg["families"], cfg["models"], cfg["batch"],
                                         cfg["max_depth"], cfg["limit"])
    require(cfg == rebuilt, "source or settings changed")
    require(run.lines(pools) == (path / "pools.jsonl").read_bytes(), "different candidates")
    require(run.lines(requests) == (path / "requests.jsonl").read_bytes(), "different requests")
    require(all(row["state"] == "planned" for row in requests), "unexpected initial state")
    counts = {arm: values["calls_before_splits"] for arm, values in cfg["stats"].items()}
    return dict(n=number, tag=name, config=run.digest(cfg), time=datetime.now(timezone.utc).isoformat(),
                frames=len(cfg["sources"]), pools=len(pools), requests=len(requests), calls=counts,
                seconds=round(time.monotonic()-before, 2))


if __name__ == "__main__":
    for number, dataset in [(610, "box"), (613, "tum"), (618, "ego")]:
        print(json.dumps(recheck(number, dataset + "-k2-local-v1")), flush=True)
