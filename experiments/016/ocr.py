"""CPU-only OCR with per-word evidence and exact rotations back to original image."""
import os
os.environ["OMP_THREAD_LIMIT"]="1"
from collections import Counter
from pathlib import Path
import re
import argparse
import sys
import unicodedata
from PIL import Image
from ocr_assets import DIR,MANIFEST,HERE
sys.path.insert(0,str(HERE/".local/ocr"))
import tesserocr as t
import recognition as base
from recognition import ROOT,Journal,digest,sha,read,write,packed,lock,utc


def norm(s):
    return unicodedata.normalize("NFKC",s).casefold().strip()


def back(box,angle):
    l,y,r,b=box
    if angle==0:
        return box
    if angle==90:
        return [1-b,l,1-y,r]
    if angle==270:
        return [y,1-r,b,1-l]
    raise ValueError("unsupported orientation")


def words(tsv,w,h,angle):
    result=[]
    for raw in tsv.splitlines():
        row=raw.split("\t",11)
        if len(row)!=12 or row[0]!="5" or not row[-1].strip():
            continue
        x,y,dx,dy=map(int,row[6:10])
        if dx<=0 or dy<=0:
            continue
        bbox=back([x/w,y/h,(x+dx)/w,(y+dy)/h],angle)
        if not all(-1e-7<=v<=1.0000001 for v in bbox):
            raise ValueError("word outside image")
        result.append(dict(raw=row[-1],normalized=norm(row[-1]),bbox=bbox,
                           conf=float(row[10]),line=row[1:5],word_number=int(row[5])))
    return result


def configs():
    for name,angle,scale in (("native",0,1),("large",0,2),("left",90,2),("right",270,2)):
        yield "R0-ocr-"+name,dict(languages="jpn+eng",psm=int(t.PSM.SPARSE_TEXT),angle=angle,scale=scale)
    yield "R0-ocr-vertical",dict(languages="jpn_vert",psm=int(t.PSM.SINGLE_BLOCK_VERT_TEXT),angle=0,scale=2)


def ocr(folder,raw,spec):
    im=raw.convert("RGB")
    angle=spec["angle"]
    if angle:
        im=im.transpose(Image.Transpose.ROTATE_90 if angle==90 else Image.Transpose.ROTATE_270)
    if spec["scale"]>1:
        scale=max(1,min(spec["scale"],3600/max(im.size)))
        im=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.LANCZOS)
    with t.PyTessBaseAPI(path=str(DIR),lang=spec["languages"],psm=spec["psm"]) as api:
        api.SetImage(im)
        api.Recognize()
        tsv=api.GetTSVText(0)
        text=api.GetUTF8Text()
    write(folder/"raw.tsv",tsv.encode("utf8"))
    items=words(tsv,*im.size,angle)
    return dict(text=text,normalized=norm(text),words=items,size=list(im.size),original=list(raw.size),
                scale_after_rotation=im.width/(raw.height if angle else raw.width),
                processed_sha256=digest(im.tobytes()),nodes=[],edges=[])


def run(name,dataset,selection):
    if not re.fullmatch("[a-zA-Z0-9_-]+",name):
        raise ValueError("bad run id")
    folder=HERE/"runs"/name
    with lock(folder/"writer.lock"):
        settings=dict(configs())
        sources=base.sources(dataset,selection)
        assets=read(MANIFEST)
        for f in assets["files"]:
            if sha(DIR/f["name"])!=f["sha256"]:
                raise ValueError("wrong language file")
        config=dict(conditions=settings,dataset=dataset,selection=selection,sources=sources,
                    engine=t.tesseract_version(),binding=t.__version__,assets=assets,code=sha(Path(__file__)),
                    helper=sha(HERE/"recognition.py"),journal=sha(HERE.parent/"015/sg_log.py"))
        fp=digest(config)
        p=folder/"manifest.json"
        if not p.exists():
            write(folder/"recipe"/"ocr.py",Path(__file__).read_bytes())
            for fn,rows in (("sources",sources),("conditions",[dict(condition=k,**s) for k,s in settings.items()])):
                write(folder/(fn+".jsonl"),b"".join(packed(dict(run_id=name,schema_version=1,**r))+b"\n" for r in rows))
            write(p,dict(run_id=name,schema_version=1,experiment="016",split="development",config=config,
                         config_sha256=fp,created=utc()))
        elif read(p)["config_sha256"]!=fp:
            raise ValueError("changed OCR config")
        base.CONDITIONS=list(settings)
        j=Journal(folder,fp)
        for r in sources:
            for c,opts in settings.items():
                j.plan(c+"/"+r["id"],c,"record",r["id"],inputs=[r["sha256"]],meta=opts)
        j.append("checks",event="start",stage="OCR",pid=os.getpid(),argv=sys.argv)
        try:
            for r in sources:
                with Image.open(ROOT/r["path"]) as im:
                    for c,opts in settings.items():
                        spec=dict(image_sha256=r["sha256"],condition=c,**opts)
                        j.execute(c+"/"+r["id"],spec,lambda f:ocr(f,im,opts))
                print(r["id"],j.snapshot()["outcomes"],flush=True)
        finally:
            print(base.export(j,sources),flush=True)
        j.append("checks",event="end",stage="OCR")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("name")
    p.add_argument("dataset",choices=["public","tum","synthetic","ego"])
    p.add_argument("selection",choices=["all","walk","pilot"])
    a=p.parse_args()
    run(a.name,a.dataset,a.selection)
