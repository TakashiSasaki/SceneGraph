"""List the supplemental comparisons without reading responses or masks."""
from pathlib import Path
import argparse
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from design import TRIALS,FRAME_IDS,BY_ID,require,s
from grid import publish
import opportunity as op

POLICIES=("registered","partial","drop","collapse","unique")
PLAN=HERE/"design.json"


def stages(mode):
    return ("relationships","review") if mode.startswith("r1") else ("relationships",)


def tasks(t):
    for mode in t.modes:
        for image in FRAME_IDS:
            for stage in stages(mode):
                final=stage==stages(mode)[-1]
                for policy in POLICIES if final else POLICIES[1:]:
                    yield "/".join([mode,image,stage,policy])


def plan(save=False):
    jobs={t.name:list(tasks(t)) for t in TRIALS}
    require(len(jobs)==24 and all(len(x)==len(set(x)) for x in jobs.values()) and
            sum(map(len,jobs.values()))==72*6*5+12*2*6*4,"missing comparisons")
    src=[Path(__file__),HERE/"PLAN.md",Path(op.__file__),Path(s.__file__),Path(s.base.__file__),
         HERE.parent/"checkpoint.py",HERE.parent/"score.py",HERE.parent/"design.py",HERE.parent/"grid_pairs.py"]
    data=dict(inputs={p.relative_to(HERE.parents[1]).as_posix():s.sha(p) for p in src},tasks=jobs)
    publish(PLAN,s.packed(data)+b"\n",save)
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--save",action="store_true")
    entries=plan(p.parse_args().save)
    print(len(entries["tasks"]),sum(map(len,entries["tasks"].values())),s.sha(PLAN))
