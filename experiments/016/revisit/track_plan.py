"""Register the 54 CPU-only tracking conditions for the same 24 sequences."""
import argparse
from collections import defaultdict
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP/"render_tracks"))
import predict as tracker
from predict import require, sha, read, digest, packed

BASE = EXP/"measurements/revisit-plan-v1.json"
DESIGN = HERE/"track_plan.json"
STREAMS = ("all","wide","close")
CUTS = ("reject_rgb","reject_gap","reject_either")
MODES = tracker.MODES + CUTS


def groups(photos):
    by_clip=defaultdict(list)
    for src in photos:
        by_clip[src["clip_id"]].append(src)
    require(len(by_clip)==24 and len(photos)==160, "wrong sample count")
    for clip,frames in by_clip.items():
        batches=[]
        for f in frames:
            if not batches or f["t_ms"]-batches[-1][-1]["t_ms"]>tracker.tracking.WINDOW:
                batches.append([])
            batches[-1].append(f)
        require(len(batches) in (3,4) and all(len(b)==2 and b[1]["t_ms"]-b[0]["t_ms"]==700
                                             for b in batches), "unexpected timing")
        yield clip,batches


def registration():
    base=read(BASE)
    require(base["run"]=="cpu2-revisit-v1" and base["split"]=="synthetic_development", "wrong run")
    require(tracker.tracking.WINDOW==1500 and tracker.tracking.Params["appearance_min"]==.92,
            "changed thresholds")
    files=tracker.SCRIPTS+[Path(__file__), HERE/"ASSOCIATION.md", BASE]
    selections={}
    for clip,batches in groups(base["photos"]):
        selections[clip]=dict(all=[p["id"] for b in batches for p in b],
                              wide=[b[0]["id"] for b in batches],close=[b[1]["id"] for b in batches])
    rules=[dict(detector=c,stream=w,mode=m) for c in tracker.CONDITIONS for w in STREAMS for m in MODES]
    tasks=[dict(clip=clip,**rule) for clip in selections for rule in rules]
    require(len(rules)==54 and len(tasks)==len(set(digest(t) for t in tasks))==1296, "wrong design")
    return dict(conditions=rules,selections=selections,tasks=tasks,
                files={p.resolve().relative_to(EXP).as_posix():sha(p) for p in files})


def check_plan(save=False):
    plan=registration()
    if save:
        with DESIGN.open("xb") as f:
            f.write(packed(plan)+b"\n")
    require(DESIGN.read_bytes()==packed(plan)+b"\n", "registration mismatch")
    return plan


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    result=check_plan(parser.parse_args().save)
    print(len(result["conditions"]),len(result["tasks"]),sha(DESIGN))
