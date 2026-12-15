"""Controlled follow-ups for the frozen first six 3D images. No labels or question text in the input."""
import argparse
import re
from pathlib import Path
import staged
import extended
import render_input as inputs
from recognition import sha,digest,HERE,read

def main():
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("mode",choices=["single","tile","repeat","Q","G"])
    p.add_argument("--tiles",action="store_true")
    p.add_argument("--max-depth",type=int,choices=[0,1,2],default=2)
    p.add_argument("--box",type=float,choices=[.20,.30],default=.20)
    a=p.parse_args()
    if not re.fullmatch("render-[a-zA-Z0-9-]+",a.run):
        raise ValueError("invalid run")
    batch=inputs.sources("pilot")
    original=read(HERE/"runs/render-pilot-v1/manifest.json")["config"]
    if batch!=original["sources"]:
        raise ValueError("mismatched pilot")
    a.dataset="render3d"
    a.selection="pilot_"+sha(Path(__file__))[:16]
    extended.base.sources=lambda d,s:batch
    if a.mode in ("Q","G"):
        a.modes=list(staged.MODES)
        a.model=a.mode
        a.limit=None
        a.batch=12
        staged.prepare(a)
        cfg=read(staged.run_path(a.run)/"manifest.json")["config"]
        if cfg["sources"]!=batch or cfg["selection"]!=a.selection:
            raise ValueError("wrong set of images")
    else:
        if a.tiles or a.max_depth!=2 or a.box!=.20:
            raise ValueError("unused settings")
        extended.run(a)

if __name__=="__main__":
    main()
