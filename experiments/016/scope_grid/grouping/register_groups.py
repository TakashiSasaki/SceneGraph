"""Seal all 2,160 grouping variants before computing any simulated input."""
from pathlib import Path
import argparse
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from design import TRIALS,FRAME_IDS,s,require
from grid import publish
import alternate_ids as alt
import arrange
import parent_context

PLAN=HERE/"design.json"


def jobs(t):
    return ["/".join((mode.split("-")[0],image,order,extra))
            for mode in t.modes if mode.endswith("global") for image in FRAME_IDS
            for order in arrange.ORDERS for extra in arrange.EXTRAS]


def plan(save=False):
    tasks={t.name:jobs(t) for t in TRIALS}
    require(len(tasks)==24 and sum(len(v) for v in tasks.values())==2160 and
            all(len(set(v))==len(v) for v in tasks.values()),"missing comparisons")
    src=[Path(__file__),HERE/"PLAN.md",HERE/"evaluate_groups.py",Path(arrange.__file__),
         Path(alt.__file__),Path(parent_context.__file__),Path(s.__file__),
         *[HERE.parent/f for f in ("design.py","grid_pairs.py","opportunity.py","checkpoint.py","score.py")]]
    data=dict(tasks=tasks,code={p.relative_to(HERE.parents[1]).as_posix():s.sha(p) for p in src})
    publish(PLAN,s.packed(data)+b"\n",save)
    return data


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--save",action="store_true")
    data=plan(cli.parse_args().save)
    print(len(data["tasks"]),sum(map(len,data["tasks"].values())),s.sha(PLAN))
