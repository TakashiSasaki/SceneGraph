"""Replay four independent detector queries from experiment 002 in an isolated, new 015 diagnostic."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from audit import Trial,require,run_dir
from ledger import EXP,ROOT,LEGACY,digest,read,sha
import detector
import sg_log as log

IMAGE_ID="71c3ba0d76771bd1"
IMAGE=EXP.parent/"001/images/openimages"/(IMAGE_ID+".jpg")
IMAGE_HASH="b3b81df93445a1c319d4a69daedc4cf433670df83db8ec29da20174210c0e204"
ANNOTATION=EXP.parent/"001/core_real_manifest.json"
PROMPTS=("a woman. a dog. a horse. a bottle. a table.","a dog.","a woman.","a horse.")
SCRIPTS=("coverage_plan/legacy.py","coverage_plan/audit.py","coverage_plan/ledger.py",
         "sg_log.py","catalog.py","run_core.py","detector.py")


def plan():
    require(sha(IMAGE)==IMAGE_HASH,"Unexpected source")
    with Image.open(IMAGE) as image:
        require(image.size==(1024,683),"Unexpected image size")
    for asset in read(detector.ASSETS)["files"]:
        require(sha(detector.WEIGHTS/asset["name"])==asset["sha256"],"Detector asset changed")
    require(sha(LEGACY)=="bdec63490d91f4a2a16471db1ee1d418675bc0f6dd82d142b327352c17f67a36",
            "Historical reference changed")
    return dict(kind="legacy",phase="legacy",protocol="diagnostic-only",training=False,
                normal_condition=False,response_cache=False,box_threshold=.25,text_threshold=.25,
                sources=[dict(id=IMAGE_ID,path=IMAGE.relative_to(ROOT).as_posix(),sha256=IMAGE_HASH)],
                code={p:sha(EXP/p) for p in SCRIPTS},comparison_sha256=sha(LEGACY),
                annotation_sha256=sha(ANNOTATION),weights_manifest_sha256=sha(detector.ASSETS),
                versions={m:importlib.metadata.version(m) for m in ("torch","transformers","numpy","pillow")},
                prompts=list(PROMPTS),order="002 original",nms=False)


def jobs(config):
    for n,q in enumerate(PROMPTS):
        code=f"REPLAY-DOG-{n}"
        spec=dict(model="Grounding DINO Tiny",query=q,image_sha256=IMAGE_HASH,detector_format=1,
                  weights_manifest_sha256=config["weights_manifest_sha256"])
        yield code+"/"+IMAGE_ID,code,spec


def schedule(j,cfg):
    for tid,code,spec in jobs(cfg):
        j.plan(tid,code,"dino_query",IMAGE_ID,inputs=[IMAGE_HASH],meta=dict(query=spec["query"]))
    j.snapshot()


def infer(j,cfg,model):
    raw=IMAGE.read_bytes()
    require(digest(raw)==IMAGE_HASH,"Source changed")
    for tid,_,spec in jobs(cfg):
        j.execute(tid,spec,lambda path:model.predict(raw,spec["query"],path/"raw.npz"),cacheable=False)
    j.snapshot()


def verify_raw(path,obj):
    with np.load(path,allow_pickle=False) as a:
        require(str(a["query"])==obj["query"] and str(a["image_sha256"])==IMAGE_HASH
                and a["image_size_wh"].tolist()==[obj["width"],obj["height"]]==[1024,683]
                and a["input_ids"].tolist()==obj["input_ids"]
                and a["offset_mapping"].tolist()==obj["offset_mapping"],"Raw input alignment")
        boxes=a["pred_boxes"].astype("float64")
        logits=a["logits"].astype("float64")
    require(logits.ndim==2 and boxes.shape==(len(logits),4) and not np.isnan(logits).any()
            and np.isfinite(boxes).all(),"Raw output shape")
    scores=1/(1+np.exp(-np.clip(logits.max(axis=1),-100,100)))
    seen=set()
    for row in obj["rows"]:
        idx=row["index"]
        require(0<=idx<len(scores) and idx not in seen,"Duplicate or invalid detector index")
        cx,cy,w,h=boxes[idx]
        px=np.array([cx-w/2,cy-h/2,cx+w/2,cy+h/2])*[1024,683,1024,683]
        require(abs(scores[idx]-row["score"])<=1e-5 and np.allclose(px,row["xyxy"],rtol=0,atol=.01),
                "Saved detector boxes/scores disagree with raw arrays")
        seen.add(idx)
    require(set(np.flatnonzero(scores>.20001))<=seen,"Unrecorded proposal")


def compare(old,obj,target):
    """The historical score cutoff is strictly greater than 0.25. No ranking, NMS or cap."""
    kept=[r for r in obj["rows"] if r["score"]>.25]
    reference=old["native"]
    same=(len(kept)==len(reference["scores"]) and
          [r["decoded"]["0.25"] for r in kept]==reference["text_labels"] and
          np.allclose([r["score"] for r in kept],reference["scores"],rtol=0,atol=1e-5) and
          np.allclose([r["xyxy"] for r in kept],reference["boxes"],rtol=0,atol=.01))
    rows=[]
    for r in kept:
        rect=[x/size for x,size in zip(r["xyxy"],(1024,683,1024,683),strict=True)]
        rows.append(dict(label=r["decoded"]["0.25"],score=r["score"],index=r["index"],bbox=rect,
                         dog_iou=detector.iou(rect,target)))
    top=max(rows,key=lambda r:r["dog_iou"],default=None)
    return dict(matches_reference=bool(same),old_count=len(reference["scores"]),count=len(rows),
                dog_best=top,detections=rows)


def evaluate(folder):
    s=Trial(folder)
    cfg=s.cfg
    require(cfg["kind"]=="legacy" and not cfg["normal_condition"] and not cfg["response_cache"]
            and not cfg["training"] and cfg["annotation_sha256"]==sha(ANNOTATION)
            and cfg["comparison_sha256"]==sha(LEGACY) and cfg["prompts"]==list(PROMPTS)
            and cfg["box_threshold"]==cfg["text_threshold"]==.25 and not cfg["nms"],"Recipe mismatch")
    require(len(s.tasks)==4 and all(t["state"]=="finished" and not t["cacheable"] for t in s.tasks.values()),
            "Incomplete diagnostic")
    source=read(LEGACY)
    require(source["image_id"]==IMAGE_ID and source["image_sha256"]==IMAGE_HASH,"Historical input mismatch")
    rec,=[r for r in read(ANNOTATION)["records"] if r["id"]==IMAGE_ID]
    relation=rec["relations"][0]
    require(rec["sha256"]==IMAGE_HASH and relation["LabelName2"]=="/m/0bt9lr","Changed object reference")
    target=[float(relation[k+"2"]) for k in ("XMin","YMin","XMax","YMax")]
    def view(first):
        rows=[]
        for (tid,_,spec),old in zip(jobs(cfg),source["runs"],strict=True):
            require(old["prompt"]==spec["query"] and old["threshold"]==old["text_threshold"]==.25,
                    "Historical query mismatch")
            event=s.tasks[tid]
            aid=s.first[tid] if first else event["selected_attempt_id"]
            end=s.ends[aid]
            files={Path(s.art[k]["path"]).name:s.path/s.art[k]["path"] for k in end["output_artifact_ids"]}
            require(read(files["input.json"])==spec and end["request_sha256"]==digest([s.fp,spec]),
                    "Unbound historical query")
            row=dict(task_id=tid,prompt=spec["query"],attempt_id=aid,state=end["outcome"],
                     response_artifact_id=end["response_artifact_id"],duration_s=end["duration_s"])
            if end["outcome"]=="ok":
                obj=read(files["output.json"])["result"]
                require(obj["query"]==spec["query"] and obj["raw_sha256"]==sha(files["raw.npz"])
                        and obj["image_sha256"]==IMAGE_HASH and obj["min_box_threshold"]==.20,
                        "Changed prediction")
                verify_raw(files["raw.npz"],obj)
                row.update(compare(old,obj,target))
            rows.append(row)
        return rows
    return dict(schema_version=1,kind="legacy",phase="legacy",diagnostic_only=True,
                run_id=folder.name,config_sha256=s.fp,event_seq=s.seq,image_id=IMAGE_ID,
                first=view(True),selected=view(False),source_sha256=source["image_sha256"],
                historical_sha256=cfg["comparison_sha256"],annotation_sha256=cfg["annotation_sha256"],
                report_code=sha(Path(__file__)),attempts=s.report["attempts"],retries=s.report["retries"],
                caveat="One historical image. Scores, coordinates and text are compared in output order. "
                       "Not an independent relation test or a detector performance estimate.")


def run(folder,cfg,resume):
    from run_core import monitor
    fp=digest(cfg)
    if resume:
        require((folder/"manifest.json").is_file() and not (folder/"report.json").exists(),
                "Resume only an unfinished diagnostic")
    else:
        folder.mkdir(parents=True,exist_ok=False)
    with log.lock(folder/"writer.lock"):
        require(not (folder/"report.json").exists(),"Completed run")
        if resume:
            info=read(folder/"manifest.json")
            require(info["config"]==cfg and info["config_sha256"]==fp and info["run_id"]==folder.name,
                    "Changed inputs, weights or code")
        else:
            log.write(folder/"manifest.json",dict(schema_version=1,run_id=folder.name,config=cfg,
                      experiment="015-legacy",config_sha256=fp,created=log.utc(),argv=sys.argv))
        for name,expected in cfg["code"].items():
            path=folder/"recipe"/name
            if not path.exists():
                raw=(EXP/name).read_bytes()
                require(digest(raw)==expected,"Changed code")
                log.write(path,raw)
            require(sha(path)==expected,"Changed recipe")
        j=log.Journal(folder,fp)
        j.append("checks",event="start",stage="D",resume=resume)
        try:
            schedule(j,cfg)
            if any(t["state"] in ("running","planned") for t in j.tasks.values()):
                with monitor(j,"D"):
                    model=detector.Detector()
                    j.append("detector_environment",**model.environment)
                    infer(j,cfg,model)
            result=evaluate(folder)
            log.write(folder/"report.json",result)
            j.append("checks",event="end",stage="D",report_sha256=sha(folder/"report.json"))
            return result
        except BaseException as exc:
            j.append("checks",event="error",stage="D",message=str(exc))
            raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--plan-only",action="store_true")
    mode.add_argument("--report-only",action="store_true")
    mode.add_argument("--resume",action="store_true")
    args=parser.parse_args()
    folder=run_dir("legacy",args.run_id).resolve()
    require(folder.parent==(EXP/"diagnostics/legacy").resolve() and folder.name==args.run_id and
            folder.is_relative_to(EXP.resolve()),"Unsafe diagnostic directory")
    if args.report_only:
        report=evaluate(folder)
        require(report==read(folder/"report.json"),"Different report")
    elif args.plan_only:
        cfg=plan()
        print(json.dumps(dict(config_sha256=digest(cfg),destination=str(folder),jobs=list(jobs(cfg))),indent=2))
        return
    else:
        cfg=plan()
        with log.lock(ROOT/".local/scenegraph.gpu.lock"):
            report=run(folder,cfg,args.resume)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
