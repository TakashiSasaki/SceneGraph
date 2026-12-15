"""Exploratory OCR of detected regions, never reference labels, at twelve fixed angles."""
from collections import defaultdict
from pathlib import Path
import math
import sys
import re
import argparse
import os
import ocr
from ocr import HERE,ROOT,Journal,read,digest,sha,write,lock,packed,t,utc
from sg_log import stream_rows
from PIL import Image

ANGLES=list(range(0,360,30))
MODES=["R1-Q","R1-G","R2-D"]


def inventory(source):
    run=HERE/"runs"/source
    frames={r["id"]:r for r in stream_rows(run/"sources.jsonl")}
    rows=[]
    seen=set()
    for r in stream_rows(run/"predictions.jsonl"):
        if r["condition"] not in MODES:
            continue
        case=(r["id"],r["condition"])
        if case in seen:
            raise ValueError("duplicate frame")
        seen.add(case)
        ref=run/r["source_ref"]
        answer=read(ref)
        if answer["outcome"]!=r["outcome"]:
            raise ValueError("outcome mismatch")
        if r["outcome"]!="ok":
            continue
        if r["nodes"]!=answer["result"]["nodes"]:
            raise ValueError("not original detections")
        for n in r["nodes"]:
            rows.append(dict(id=r["id"],model=r["condition"],node_id=n["id"],bbox=n["bbox"],
                             response_sha256=sha(ref),source_ref=r["source_ref"]))
    if len(seen)!=len(frames)*len(MODES):
        raise ValueError("wait until all base passes finish")
    return frames,rows


def clipped(im,box):
    w,h=im.size
    x,y,r,s=box
    mx,my=(r-x)*.05,(s-y)*.05
    rect=[max(0,math.floor((x-mx)*w)),max(0,math.floor((y-my)*h)),
          min(w,math.ceil((r+mx)*w)),min(h,math.ceil((s+my)*h))]
    crop=im.crop(rect).convert("RGB")
    scale=min(3,1440/max(crop.size))
    return rect,crop.resize(tuple(max(1,round(i*scale)) for i in crop.size),Image.Resampling.LANCZOS)


def perform(folder,crop,angle,rect,api):
    im=crop.rotate(angle,resample=Image.Resampling.BICUBIC,expand=True,fillcolor="white")
    api.ClearAdaptiveClassifier()
    api.SetImage(im)
    api.Recognize()
    tsv=api.GetTSVText(0)
    text=api.GetUTF8Text()
    words=ocr.words(tsv,*im.size,0)
    write(folder/"raw.tsv",tsv.encode("utf8"))
    return dict(text=text,normalized=ocr.norm(text),rotated_words=words,angle_ccw=angle,original_crop=rect,
                pre_rotate=list(crop.size),rotated=list(im.size),image_sha256=digest(im.tobytes()))


def run(name,source):
    if not all(re.fullmatch("[a-zA-Z0-9_-]+",s) for s in (name,source)):
        raise ValueError("unsafe run name")
    folder=HERE/"runs"/name
    with lock(folder/"writer.lock"):
        frames,regions=inventory(source)
        models=read(ocr.MANIFEST)
        if any(sha(ocr.DIR/r["name"])!=r["sha256"] for r in models["files"]):
            raise ValueError("different OCR files")
        config=dict(source=source,sources=list(frames.values()),regions=regions,angles=ANGLES,models=models,
                    langs="jpn+eng",mode=int(t.PSM.SPARSE_TEXT),engine=t.tesseract_version(),
                    code=sha(Path(__file__)),helper=sha(HERE/"ocr.py"))
        fp=digest(config)
        m=folder/"manifest.json"
        if not m.exists():
            write(m,dict(run_id=name,schema_version=1,config=config,config_sha256=fp,created=utc(),
                         experiment="016",split="posthoc development"))
            write(folder/"recipe"/"ocr_regions.py",Path(__file__).read_bytes())
        elif read(m)["config_sha256"]!=fp:
            raise ValueError("changed recipe")
        j=Journal(folder,fp)
        for i,r in enumerate(regions):
            for angle in ANGLES:
                j.plan(f"region/{i}/{angle}",r["model"]+"-ocr-"+str(angle),"read",r["id"],
                       inputs=[r["response_sha256"],frames[r["id"]]["sha256"]],meta=r)
        j.append("checks",event="start",stage="OCR-regions",pid=os.getpid(),argv=sys.argv)
        print(len(regions),j.snapshot(),flush=True)
        with t.PyTessBaseAPI(path=str(ocr.DIR),lang=config["langs"],psm=config["mode"]) as api:
            for i,r in enumerate(regions):
                ref=frames[r["id"]]
                path=ROOT/ref["path"]
                if sha(path)!=ref["sha256"]:
                    raise ValueError("source changed")
                with Image.open(path) as im:
                    rect,crop=clipped(im,r["bbox"])
                for angle in ANGLES:
                    tid=f"region/{i}/{angle}"
                    req=dict(frame=ref["sha256"],rect=rect,angle=angle)
                    j.execute(tid,req,lambda f:perform(f,crop,angle,rect,api))
                if i%10==0:
                    print(i,j.snapshot()["outcomes"],flush=True)
        j.append("checks",event="end",stage="OCR-regions")
        out=[]
        for i,r in enumerate(regions):
            for a in ANGLES:
                tid=f"region/{i}/{a}"
                result=j.result(tid)
                out.append(dict(**j.base,**r,angle=a,task_id=tid,outcome=j.tasks[tid]["outcome"],
                                text=result["text"] if result else None))
        write(folder/"readings.jsonl",b"".join(packed(row)+b"\n" for row in out))
        print(j.snapshot())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("source")
    a=p.parse_args()
    run(a.name,a.source)
