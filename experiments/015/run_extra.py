"""Execute already-planned diagnostic stages after DX and core graph assembly."""
import argparse
import os
from pathlib import Path
import re
import sys
import sg_log as log
from run_core import prepare,monitor
from catalog import FIXED
import combinations as combo
import solo_extras as solo


def run(args):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}",args.run):
        raise ValueError("invalid run name")
    folder=log.HERE/"runs"/args.run
    if not (folder/"manifest.json").exists():
        raise ValueError("run_core required")
    with log.lock(log.ROOT/".local/scenegraph.gpu.lock"),log.lock(folder/"writer.lock"):
        j,sources=prepare(folder,args.phase)
        for r in sources:
            for c in FIXED:
                tid="graph/"+c["condition_id"]+"/"+r["id"]
                if j.tasks[tid]["state"] in ("planned","running"):
                    raise ValueError("pending graph "+tid)
        for i,stage in enumerate(args.stages):
            if stage=="localD" and i+1!=len(args.stages):
                raise ValueError("DINO must run last in process")
            recipe=folder/"recipe"/stage
            files=[Path(__file__),log.HERE/"graphs.py",log.HERE/"detector_extras.py",
                   log.HERE/"combinations.py",log.HERE/"run_detector.py",log.HERE/"run_core.py"]
            if stage.startswith("solo"):
                files.append(log.HERE/"solo_extras.py")
            locked={p.name:log.sha(p) for p in files}
            for p in files:
                dest=recipe/p.name
                if not dest.exists():
                    log.write(dest,p.read_bytes())
                if log.sha(dest)!=locked[p.name]:
                    raise ValueError("changed implementation "+str(p))
            for stage_id in ("DX","linksQ","linksG","assemble"):
                for src in (folder/"recipe"/stage_id).glob("*.py"):
                    if src.name in locked and locked[src.name]!=log.sha(src):
                        raise ValueError("dependency drift "+str(src))
            j.append("checks",stage=stage,event="start",pid=os.getpid(),argv=sys.argv,files=locked)
            try:
                with monitor(j,stage):
                    if stage=="localD":
                        combo.local_d(j,sources)
                    elif stage=="soloAssemble":
                        solo.assemble(j,sources)
                    elif stage=="combineAssemble":
                        combo.assemble(j,sources)
                    elif stage.startswith("solo"):
                        solo.infer(j,sources,stage[-1])
                    else:
                        combo.infer(j,sources,stage[-1])
            except BaseException as exc:
                j.append("checks",stage=stage,event="error",message=str(exc))
                raise
            else:
                j.append("checks",stage=stage,event="end")
            finally:
                print(stage,j.snapshot(),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("phase",choices=["smoke","dev8","dev40"])
    p.add_argument("stages",nargs="+",choices=["soloQ","soloG","soloAssemble","localD",
                                              "combineQ","combineG","combineAssemble"])
    run(p.parse_args())
