"""Validate the two manifests and make a deterministic sequence for the dispatcher."""
import argparse
import csv
import gzip
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
EXP = FOLDER.parent
ROOT = EXP.parent
BOX = "ego_7115c084e3af"
WORKER = "016/frame_stage/run_stage.py"
SINGLE = "016/frame_one/run_one.py"
REPLAY = "016/frame_one/assess.py"


def planned():
    with (EXP/"frame_stage/plan/runs.tsv").open(encoding="utf-8", newline="") as fp:
        rows = list(csv.DictReader(fp, delimiter="\t"))
    stages = {r["run"]:set() for r in rows}
    single = set()
    with gzip.open(FOLDER/"registration/schedules.tsv.gz","rt",encoding="utf-8",newline="") as fp:
        for x in csv.DictReader(fp,delimiter="\t"):
            name = Path(x["run"]).name
            if x["run"].startswith("frame_stage/runs/"):
                stages[name].add(x["task_id"])
            elif x["run"].startswith("frame_one/runs/"):
                single.add(name)
            elif name not in ("box-gap-v1","box-k2-v1","tum-k2-v1","ego-k2-v1"):
                raise ValueError("unexpected provenance")
    if not all(len(stages[r["run"]])==int(r["planned_records"]) for r in rows):
        raise ValueError("two registration tables disagree")
    if len(stages)!=112 or len(single)!=80:
        raise ValueError("unexpected number of executions")
    return rows, single


def plans():
    rows, remaining = planned()
    first = []
    jobs = []
    def assessment(ds,cid,phase,model,kind="one-global"):
        job = f"{REPLAY} {ds} {cid} {phase} {model}"
        if kind!="one-global":
            job += " --kind "+kind
        jobs.extend([job+" --save",job])

    for model in "QG":
        s = f"ego {BOX} k2 {model}"
        first.extend([f"{WORKER} run {s} --next 1", f"{WORKER} verify {s} --partial"])
    clips = list(dict.fromkeys((r["dataset"],r["clip_id"]) for r in rows))
    clips.sort(key=lambda dc:dc[1]!=BOX)
    for ds,cid in clips:
        for model in "QG":
            assessment(ds,cid,"base",model)
    for part in ["shuffle","equal","rest"]:
        for ds,cid in clips:
            for model in "QG":
                name = f"fo-v1-{ds}-{cid}-{part}-{model}"
                if name in remaining:
                    remaining.remove(name)
                    jobs.append(f"{SINGLE} run {ds} {cid} {part} {model}")
                elif not (cid==BOX and part in ("equal","rest")):
                    raise ValueError("unaccounted one-pass source")
                assessment(ds,cid,dict(shuffle="shuffle",equal="equal",rest="all")[part],model)
    if remaining:
        raise ValueError("unused one-pass jobs")
    for part in ["k2","shuffle","equal","rest"]:
        for ds,cid in clips:
            for model in "QG":
                name, = [r["run"] for r in rows if (r["dataset"],r["clip_id"],r["part"],r["model"])==
                         (ds,cid,part,model)]
                if name != f"fs-v1-{ds}-{cid}-{part}-{model}":
                    raise ValueError("bad staged name")
                s = f"{ds} {cid} {part} {model}"
                jobs.extend([f"{WORKER} run {s}", f"{WORKER} verify {s}"])
                phase = dict(k2="base",shuffle="shuffle",equal="equal",rest="all")[part]
                for kind in ("staged-global","staged-local"):
                    assessment(ds,cid,phase,model,kind)
    if len(set(jobs+first))!=len(jobs)+len(first):
        raise ValueError("repeated job")
    return first,jobs


def check(lines):
    first, jobs = plans()
    subset = set(first+jobs)
    if [x for x in lines if x in subset] != first+jobs:
        raise ValueError("check sampling stages")
    before = lines[:lines.index(jobs[0])]
    for word in ("box-k2-v1","tum-k2-v1","ego-k2-v1","box-gap-v1"):
        if not any(word in r.split() and "Q" in r.split() and "G" in r.split() for r in before):
            raise ValueError("missing upstream "+word)
    if any(not (ROOT/r.split()[0]).is_file() for r in subset):
        raise ValueError("missing script")
    print(len(first),len(jobs),len(subset),"unique stages")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--emit", choices=["first","jobs"])
    a = p.parse_args()
    if a.emit:
        print("\n".join(plans()[int(a.emit=="jobs")]))
    else:
        check((ROOT/"development-01.txt").read_text(encoding="utf-8").splitlines())
