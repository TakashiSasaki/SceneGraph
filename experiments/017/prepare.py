"""Freeze one private Kaggle submission locally, without contacting the scheduler."""
import argparse
import hashlib
import json
import re
from pathlib import Path

BASE="11aa2981e1d88035c622c7130c95bafbed791b61"
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
WORK=ROOT/".local/017"
STAGES={"cpu":("None",1200),"assets":("None",3600),"gpu":("NvidiaTeslaT4",18000),
        "rank":("None",10800),"speed":("NvidiaTeslaT4",1800),"cache":("NvidiaTeslaT4",1800)}


def prepare(stage, run_id, owner, parent=None):
    if not re.fullmatch(r"sg017-[a-z0-9-]{5,46}",run_id):
        raise ValueError(run_id)
    shape,seconds=STAGES[stage]
    spec=dict(run_id=run_id,stage=stage,base=BASE,machine_shape=shape,
              timeout_seconds=seconds,enable_internet=True)
    if bool(parent) != (stage in ("gpu","speed","cache")):
        raise ValueError("GPU needs exactly one verified asset notebook version")
    if parent and not re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+/[1-9][0-9]*",parent):
        raise ValueError("pin the input notebook version")
    common=""
    if stage in ("assets","gpu","speed","cache"):
        common=(HERE/"artifacts.py").read_text(encoding="utf8")+"\n"
    if stage in ("gpu","speed","cache"):
        common+=(HERE/"gpu_common.py").read_text(encoding="utf8").rstrip()+"\n\n\n"
    if stage=="cache":
        common+=(HERE/"cache.py").read_text(encoding="utf8")+"\n"
    entry="speed" if stage=="cache" else stage
    code=("SPEC = "+repr(spec)+"\n\n"+(HERE/"worker.py").read_text(encoding="utf8")+
          "\n"+common+(HERE/(entry+".py")).read_text(encoding="utf8")+
          '\nif __name__ == "__main__":\n    launch()\n')
    compile(code,run_id,"exec")
    spec.update(code_sha256=hashlib.sha256(code.encode()).hexdigest(),code_bytes=len(code.encode()))
    folder=WORK/run_id
    folder.mkdir(parents=True,exist_ok=False)
    (folder/"source.py").write_bytes(code.encode())
    (folder/"request.json").write_text(json.dumps(dict(owner=owner,kernel_sources=[parent] if parent else [],**spec),indent=2)+"\n",encoding="utf8")
    print(json.dumps(spec))
    return folder


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=list(STAGES))
    p.add_argument("run_id")
    p.add_argument("--owner",required=True)
    p.add_argument("--parent")
    args=p.parse_args()
    prepare(**vars(args))
