"""Freeze a private Kaggle worker and its immutable input list; this does not submit."""
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/"017"
ROOT=HERE.parents[1]
WORK=ROOT/".local/018"
BASE="89ca9dfaa62dc8f3375539816b03364e0fa189ae"
SHAPES=("None","NvidiaL4X1","NvidiaL4","NvidiaTeslaT4")

def exact(text,old,new):
    if text.count(old)!=1:
        raise ValueError("expected one occurrence of "+old)
    return text.replace(old,new)

def reference():
    """128 measured calls on GPU 0. Keep both models warm, including on a single L4."""
    text=(PREV/"speed.py").read_text(encoding="utf8")
    for old,new in [
        ('A counterbalanced dual T4 crossover','Single-device L4 reference'),
        ('modes=["serial","parallel"]','modes=["serial"]'),
        ('for m in ("warmup","serial","parallel")','for m in ("warmup","serial")'),
        ('len(blocks)==17 and len(trace)==258','len(blocks)==9 and len(trace)==130'),
        ('require(count==2 and all("T4" in n for n in names),"two T4s required")',
         'require(count>=1 and all("L4" in n.split() for n in names),"expected L4 hardware")'),
        ('for index,m in enumerate("QG"):','for index,m in [(0,"Q"),(0,"G")]:'),
        ('require(loaded>0 and "CUDA" in log','require(loaded==total and loaded>0 and "CUDA" in log')]:
        text=exact(text,old,new)
    return text

def freeze(spec,code,owner,parents):
    rid=spec["run_id"]
    if not re.fullmatch(r"sg018-[a-z0-9-]{4,46}",rid) or spec["machine_shape"] not in SHAPES:
        raise ValueError("bad run ID or machine")
    for src in parents:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+/[1-9][0-9]*",src):
            raise ValueError("pin an exact notebook version")
    full=("SPEC = "+repr(spec)+"\n\n"+(PREV/"worker.py").read_text(encoding="utf8")+
          "\n"+code.strip()+'\n\nif __name__ == "__main__":\n    launch()\n')
    compile(full,rid,"exec")
    payload=full.encode()
    request=dict(owner=owner,kernel_sources=parents,**spec,code_sha256=hashlib.sha256(payload).hexdigest(),code_bytes=len(payload))
    folder=WORK/rid
    folder.mkdir(parents=True,exist_ok=False)
    (folder/"source.py").write_bytes(payload)
    (folder/"request.json").write_text(json.dumps(request,indent=2)+"\n",encoding="utf8")
    print(json.dumps(request))
    return folder

def prepare(stage,run_id,owner,shape,parent,media_run=None,media_sha256=None,detector=None):
    spec=dict(run_id=run_id,stage=stage,base=BASE,machine_shape=shape,enable_internet=True)
    if stage=="speed":
        if shape not in ("NvidiaL4X1","NvidiaL4") or len(parent)!=1:
            raise ValueError("L4 with one verified assets notebook required")
        spec["timeout_seconds"]=1800
        code="\n".join((PREV/(f+".py")).read_text(encoding="utf8") for f in ("artifacts","gpu_common"))+"\n"+reference()
    elif stage in ("media","media-ego"):
        if shape!="None" or parent:
            raise ValueError("prepare input material on CPU")
        spec["dataset"]="ego" if stage=="media-ego" else "tum"
        spec["timeout_seconds"]=7200 if stage=="media-ego" else 5400
        helper=(PREV/"rank.py").read_text(encoding="utf8")
        code=helper[helper.index("ZNG_SHA="):helper.index("DECODER =")]+(HERE/"inputs.py").read_text(encoding="utf8")
    elif stage in ("lookup-tum","lookup-ego"):
        dataset=stage.split("-")[-1]
        detectors=dict(item.split("=",1) for item in detector or [])
        if (shape!="None" or len(parent)!=3 or len(detectors)!=2 or
                not re.fullmatch("sg018-"+dataset+"-inputs-[a-z0-9-]+",media_run or "") or
                not re.fullmatch("[a-f0-9]{64}",media_sha256 or "") or
                any(not re.fullmatch("sg018-"+dataset+"-[a-z0-9-]+",rid) or
                    not re.fullmatch("[a-f0-9]{64}",h) for rid,h in detectors.items())):
            raise ValueError("lookup requires verified media plus two completed DINO batches")
        spec.update(dataset=dataset,media_run=media_run,media_sha256=media_sha256,
                    detectors=detectors,timeout_seconds=14400)
        code=(HERE/"inputs.py").read_text(encoding="utf8").split("VERIFY=r")[0]+"\n"
        code+=(HERE/"lookup.py").read_text(encoding="utf8")
    elif stage in ("dino-sample","dino-rest","ego-dino-sample","ego-dino-rest"):
        if (shape not in ("NvidiaL4X1","NvidiaL4","NvidiaTeslaT4") or len(parent)!=2
                or not re.fullmatch("sg018-[a-z0-9-]+",media_run or "")
                or not re.fullmatch("[a-f0-9]{64}",media_sha256 or "")):
            raise ValueError("DINO requires two pinned sources and verified input digest")
        dataset="ego" if stage.startswith("ego-") else "tum"
        if not media_run.startswith("sg018-"+dataset+"-inputs-"):
            raise ValueError("wrong video selection")
        spec.update(media_run=media_run,media_sha256=media_sha256,dataset=dataset,
                    parts=["shuffle","equal"] if stage.endswith("-sample") else ["rest"],
                    timeout_seconds=18000 if stage.endswith("-sample") else 40500)
        lane=(HERE/"dino_lane.py").read_text(encoding="utf8")
        compile(lane,"dino_lane.py","exec")
        prelude=(HERE/"inputs.py").read_text(encoding="utf8").split("VERIFY=r")[0]
        code=prelude+"\nLANE = "+repr(lane)+"\n\n"+(HERE/"dino.py").read_text(encoding="utf8")
    else:
        raise ValueError(stage)
    return freeze(spec,code,owner,parent)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage")
    p.add_argument("run_id")
    p.add_argument("--owner",required=True)
    p.add_argument("--shape",required=True,choices=SHAPES)
    p.add_argument("--parent",action="append",default=[])
    p.add_argument("--media-run")
    p.add_argument("--media-sha256")
    p.add_argument("--detector",action="append",help="DINO run ID=result SHA-256")
    prepare(**vars(p.parse_args()))
