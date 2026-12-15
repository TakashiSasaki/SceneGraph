"""Run the original 016 development recognizer on an isolated input and output directory."""
import argparse
from collections import Counter
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
sys.path.insert(0,str(EXP))
import recognition as rec

NAME="nested-v1"
INPUT_SHA="30b6f61aa39157213131aa17d07eb218b3d0789ccc96618e2110d7c27ee53b0a"
STAGES=("prepare","D","Q","G","verifyQ","verifyG")
FIELDS={"id","clip_id","frame_id","path","sha256","time_s","t_ms"}


class Paths:
    """Keep the original 015 dependency path while directing only inputs and runs here."""
    parent=EXP.parent

    def __truediv__(self,name):
        if name not in ("inputs","runs"):
            raise ValueError("unexpected path")
        return HERE/name


def checked():
    if rec.sha(HERE/"inputs/nested.jsonl")!=INPUT_SHA:
        raise ValueError("changed images or selection")
    with patch.object(rec,"HERE",Paths()):
        items=rec.sources("nested","all")
    if Counter(x["clip_id"] for x in items)!={"n01":10,"n02":12,"n03":8} or len({x["sha256"] for x in items})!=30:
        raise ValueError("incomplete frames")
    last={}
    for x in items:
        c=x["clip_id"]
        if (set(x)!=FIELDS or x["id"]!=x["frame_id"].replace(":","_")
                or not x["id"].startswith(c+"_") or x["t_ms"]<=last.get(c,-1)
                or round(x["time_s"]*1000)!=x["t_ms"]
                or (rec.ROOT/x["path"]).resolve()!=HERE/".local/frames"/(x["id"]+".png")):
            raise ValueError("bad ID or time")
        last[c]=x["t_ms"]
    return items


def run(stages):
    if len(set(stages))!=len(stages) or set(stages)-set(STAGES) or "D" in stages[:-1]:
        raise ValueError("use each stage once and D last in each process")
    items=checked()
    print(len(items),"frames",INPUT_SHA,flush=True)
    if not stages:
        return
    if (HERE/"runs"/NAME).resolve()!=HERE/"runs"/NAME:
        raise ValueError("unexpected destination")
    args=SimpleNamespace(dataset="nested",selection="fixed_"+INPUT_SHA[:20],run=NAME,stages=stages)
    with patch.object(rec,"HERE",Paths()):
        rec.run(args)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stages",nargs="*")
    run(p.parse_args().stages)
