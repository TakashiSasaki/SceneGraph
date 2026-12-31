"""Freeze a private Kaggle worker and its immutable input list; this does not submit."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from gpu_choice import KAGGLE_GPU,selection

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/"017"
ROOT=HERE.parents[1]
WORK=ROOT/".local/018"
BASE="89ca9dfaa62dc8f3375539816b03364e0fa189ae"
SHAPES=("None",*KAGGLE_GPU)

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

def rank_code():
    # Keep 017's encoder downloads, commands and output archive layout, with the EgoViz plan.
    raw=(PREV/"rank.py").read_bytes()
    if hashlib.sha256(raw).hexdigest()!="e42b23059723b86fad4c75c2a3252737ac72e956fe976e53389e912745cb56e7":
        raise ValueError("rank.py differs from the audited version")
    code=raw.decode("utf8")
    code=code[code.index("def models_for_rank("):]
    for before,after in [("enumerate(JOBS,473)","enumerate(JOBS,478)"),
                         ("tum-all-","ego-all-"),("i==474","i==479"),("i==475","i==480"),("i==476","i==481"),
                         ("==1185","==915"),("==336","==448"),("==12000","==16000"),("==1920","==2560")]:
        if before not in code:raise ValueError("rank adapter mismatch "+before)
        code=code.replace(before,after)
    code=exact(code,"timeout=6600","timeout=12600")
    return ((HERE/"inputs.py").read_text(encoding="utf8").split("VERIFY=r")[0]+
            "\ndef read(path):return json.loads(path.read_bytes())\n"+
            (HERE/"rank_ego.py").read_text(encoding="utf8")+"\n"+code)

def prepare(stage,run_id,owner,shape,parent,media_run=None,media_sha256=None,detector=None,
            jobs=None,work_s=None,reserve_s=2400,continuation=None,short_resume=False,tail_resume=False):
    shape=selection(stage,shape)
    spec=dict(run_id=run_id,stage=stage,base=BASE,machine_shape=shape,enable_internet=True)
    if tail_resume:
        if short_resume or len(jobs or [])!=1 or len(continuation or [])!=1:
            raise ValueError("tail resume is for one unfinished job with one predecessor")
        short_resume=True
    if short_resume and stage not in ("stage-tum","stage-ego"):
        raise ValueError("short execution requires a staged continuation")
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
    elif stage=="rank-ego":
        if (shape!="None" or len(parent)!=1 or not re.fullmatch("sg018-ego-inputs-[a-z0-9-]+",media_run or "")
                or not re.fullmatch("[a-f0-9]{64}",media_sha256 or "")):
            raise ValueError("rank needs one verified EgoViz source on CPU")
        receipt=(HERE/"records/pc-477/closed/receipt.json").read_bytes()
        pc=json.loads(receipt)
        if pc["exit"]!=0 or pc["frames"]!=915 or pc["run"]!="ego-k2-v1":raise ValueError("477 is incomplete")
        keys=("archive","config","prior_files","prior_index_sha256","files","prediction_sha256","detector_zip")
        spec.update(dataset="ego",media_run=media_run,media_sha256=media_sha256,timeout_seconds=21600,
                    receipt_sha256=hashlib.sha256(receipt).hexdigest(),closed={k:pc[k] for k in keys})
        code=rank_code()
    elif stage in ("stage-tum","stage-ego"):
        dataset=stage.split("-")[-1]
        # Guarded at journal entries. A tail run allows one T4 response in flight,
        # verification and export (270 s following the final call boundary).
        if short_resume:
            if not continuation or work_s is not None or reserve_s!=2400:
                raise ValueError("use the fixed short resume timing with a predecessor")
            work_s,reserve_s=(290,70) if tail_resume else (480,120)
        if (shape not in KAGGLE_GPU or len(parent)!=2+len(continuation or [])
                or not re.fullmatch("sg018-"+dataset+"-inputs-[a-z0-9-]+",media_run or "")
                or not re.fullmatch("[a-f0-9]{64}",media_sha256 or "")
                or not jobs or len(jobs)!=len(set(jobs)) or any(n<926 or n>1850 for n in jobs)
                or not work_s or (not short_resume and (work_s<600 or reserve_s<900)) or work_s+reserve_s+1200>41400):
            raise ValueError("staged job needs two verified inputs, a job list and a shutdown reserve")
        resume={}
        continued=[]
        for rid in continuation or []:
            if not re.fullmatch("sg018-[a-z0-9-]+",rid) or rid in resume:raise ValueError("bad continuation")
            data=(HERE/"records"/rid/"result.json").read_bytes()
            result=json.loads(data)
            if not result["success"] or result["run_id"]!=rid:raise ValueError("unverified predecessor")
            pending=[x["number"] for x in result["outputs"]["staged"] if not x["all_complete"] and x["number"] in jobs]
            if not pending:raise ValueError("no continuation in job list")
            if short_resume and any(x["records"]<2 for x in result["outputs"]["staged"] if x["number"] in pending):
                raise ValueError("short resume requires a verified frame pair")
            continued.extend(pending)
            resume[rid]=hashlib.sha256(data).hexdigest()
        if len(continued)!=len(set(continued)):raise ValueError("duplicate continuation")
        if short_resume and (set(continued)!=set(jobs) or len(jobs)>2):
            raise ValueError("only one or two previously started jobs can use short resume")
        assets=json.loads((PREV/"records/sg017-assets-20261230-a1/result.json").read_bytes())["outputs"]
        finish_s=270 if tail_resume else (600 if short_resume else 1200)
        spec.update(dataset=dataset,media_run=media_run,media_sha256=media_sha256,jobs=jobs,
                    work_s=work_s,reserve_s=reserve_s,timeout_seconds=work_s+reserve_s+finish_s,
                    assets_sha256=assets["manifest_sha256"],server_sha256=assets["binary_sha256"],
                    resume=resume,continuations=continued)
        lane=(HERE/"stage_lane.py").read_text(encoding="utf8")
        compile(lane,"stage_lane.py","exec")
        bind=(PREV/"gpu_common.py").read_text(encoding="utf8")
        code=(PREV/"artifacts.py").read_text(encoding="utf8")+"\n"
        code+=bind[bind.index("def load_json"):bind.index("def adapt")]+"\n"
        code+=(HERE/"inputs.py").read_text(encoding="utf8").split("VERIFY=r")[0]+"\n"
        code+="LANE = "+repr(lane)+"\n\n"+(HERE/"stage.py").read_text(encoding="utf8")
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
        if (shape not in KAGGLE_GPU or len(parent)!=2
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
    if shape in KAGGLE_GPU and stage!="speed":
        code=(HERE/"gpu_choice.py").read_text(encoding="utf8")+"\n"+code
    return freeze(spec,code,owner,parent)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage")
    p.add_argument("run_id")
    p.add_argument("--owner",required=True)
    p.add_argument("--shape",choices=SHAPES,help="default T4 for staged/DINO work and CPU for preparation")
    p.add_argument("--parent",action="append",default=[])
    p.add_argument("--media-run")
    p.add_argument("--media-sha256")
    p.add_argument("--detector",action="append",help="DINO run ID=result SHA-256")
    p.add_argument("--jobs",nargs="+",type=int,help="ordered staged inference job numbers")
    p.add_argument("--work-s",type=int,help="stop starting new frames after this many seconds")
    p.add_argument("--reserve-s",type=int,default=2400,help="allow current frame to finish")
    p.add_argument("--continuation",action="append",help="earlier verified partial batch ID")
    p.add_argument("--short-resume",action="store_true",help="1200 s total, only for verified partial runs")
    p.add_argument("--tail-resume",action="store_true",help="630 s total for a single previously verified partial run")
    prepare(**vars(p.parse_args()))
