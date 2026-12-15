"""Standalone R1 verifier. Isolate the frame_stage module namespace from stage_audit/replay."""
from pathlib import Path
import sys

EXP = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(EXP))
from i5_frame.adapter import FrameArchive, require, stage
from recognition import packed


def collect(name):
    src = FrameArchive(name)
    require(src.audit["all_complete"] and src.audit["unverified_records"]==0
            and src.audit["tasks_total"]==src.audit["tasks_replayed"], "partial staged origin")
    require(name==stage.run_name(src.cfg["dataset"],src.cfg["clip_id"],"k2",src.cfg["model"]),
            "wrong R1 run")
    result = dict(name=name,proof=src.audit,pin=src.pin,weights=src.cfg["weights"],
                  sources=src.cfg["sources"],records=[src.row(t) for t in sorted(src.pred)])
    src.check_pin()
    return result


if __name__=="__main__":
    name, = sys.argv[1:]
    sys.stdout.buffer.write(packed(collect(name))+b"\n")
