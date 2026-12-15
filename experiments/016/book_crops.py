"""Further CPU runs on the eight development photographs. Crop by geometry only."""
from pathlib import Path
import os
import argparse
import time
from datetime import datetime,timezone
import sys
import gzip
import json
from collections import Counter,defaultdict
from unittest.mock import patch
from PIL import Image
os.environ["OMP_THREAD_LIMIT"]="1"
os.environ["CUDA_VISIBLE_DEVICES"]=""
import ocr
from recognition import ROOT,HERE,packed,read,digest,sha,write
from render_search import require,stored
MEDIA=HERE/"books_media"
sys.path.insert(0,str(MEDIA))
from common import rows,questions
import rank
import score

OUT=HERE/".local/book-crops-v2"
FAMILIES=[("jp3","jpn+eng",3,11,False),("en2","eng",2,11,False),("en3","eng",3,11,False),
          ("block","eng",3,6,False),("tile","eng",3,11,True)]
ANGLES=[0,90,270]


def cuts(w,h,tiled):
    if not tiled:
        return [[0,0,w,h]]
    return [[x,y,x+wd,y+ht] for wd,ht in [(round(.6*w),round(.6*h))]
            for x in [0,w-wd] for y in [0,h-ht]]


def spec():
    files=[Path(__file__),MEDIA/"inputs.jsonl",MEDIA/"questions.tsv",MEDIA/"ocr.json.gz",
           MEDIA/"rank.py",MEDIA/"common.py",MEDIA/"score.py",HERE/"ocr.py",ocr.MANIFEST]
    models={x["name"]:x["sha256"] for x in read(ocr.MANIFEST)["files"] if x["name"] in ("eng.traineddata","jpn.traineddata")}
    require(len(models)==2 and all(sha(ocr.DIR/k)==v for k,v in models.items()),"OCR assets")
    return dict(code={p.name:sha(p) for p in files},weights=models,angles=ANGLES,methods=FAMILIES,
                engine=ocr.t.tesseract_version().splitlines()[0],rotations="before resizing, normalized back to whole photo")


def normalize(local,rect,size):
    x,y,r,b=rect
    w,h=size
    return [(x+local[0]*(r-x))/w,(y+local[1]*(b-y))/h,
            (x+local[2]*(r-x))/w,(y+local[3]*(b-y))/h]


def restore(tsv,meta):
    out=[]
    for i,row in enumerate(ocr.words(tsv,*meta["processed"],meta["angle"])):
        bbox=normalize(row["bbox"],meta["rect"],meta["size"])
        require(0<=bbox[0]<bbox[2]<=1 and 0<=bbox[1]<bbox[3]<=1,"bad coordinates")
        out.append({"pass":meta["family"],"image":meta["image"],"index":meta["ordinal"]*100000+i,
                    "bbox":bbox,"raw":row["raw"],"conf":row["conf"],"source":meta["name"]})
    return out


def log(meta,event,**more):
    stamp=datetime.now(timezone.utc).isoformat()
    with (OUT/"attempts.jsonl").open("ab") as stream:
        stream.write(packed(dict(utc=stamp,request=meta["name"],event=event,**more))+b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def passes(run):
    plans=[]
    for f in rows(MEDIA/"inputs.jsonl"):
        path=(MEDIA/f["path"]).resolve()
        require(path.parent==ROOT/".local/data/books016" and sha(path)==f["sha256"],"wrong photo")
        with Image.open(path) as original:
            im=original.convert("RGB")
        require(list(im.size)==f["size"] and digest(im.tobytes())==f["rgb_sha256"],"source image")
        for family,lang,scale,psm,tiled in FAMILIES:
            for angle in ANGLES:
                for i,rect in enumerate(cuts(*im.size,tiled)):
                    key=f"{f['id']}_{family}_a{angle}_{i}"
                    piece=im.crop(rect)
                    if angle:
                        piece=piece.transpose(Image.Transpose.ROTATE_90 if angle==90 else Image.Transpose.ROTATE_270)
                    piece=piece.resize(tuple(dim*scale for dim in piece.size),Image.Resampling.LANCZOS)
                    plans.append(dict(ordinal=len(plans),name=key,image=f["id"],family=family,
                             language=lang,psm=psm,angle=angle,scale=scale,size=list(im.size),rect=rect,
                             processed=list(piece.size),sha256=digest(piece.tobytes())))
    require(len(plans)==len({m["name"] for m in plans})==192,"incomplete grid")
    blob=packed(dict(protocol=spec(),tasks=plans))+b"\n"
    if run:
        stored(OUT/"tasks.json",blob)
    else:
        require((OUT/"tasks.json").read_bytes()==blob,"config drift")
    pictures={f["id"]:MEDIA/f["path"] for f in rows(MEDIA/"inputs.jsonl")}
    complete={}
    words=[]
    for meta in plans:
        path=OUT/"tsv"/(meta["name"]+".tsv")
        if run and not path.exists():
            with Image.open(pictures[meta["image"]]) as src:
                piece=src.convert("RGB").crop(meta["rect"])
            if meta["angle"]:
                piece=piece.transpose(Image.Transpose.ROTATE_90 if meta["angle"]==90 else Image.Transpose.ROTATE_270)
            piece=piece.resize(meta["processed"],Image.Resampling.LANCZOS)
            require(digest(piece.tobytes())==meta["sha256"],"pixel drift")
            log(meta,"start",pixels=meta["sha256"])
            start=time.perf_counter()
            try:
                with ocr.t.PyTessBaseAPI(path=str(ocr.DIR),lang=meta["language"],psm=meta["psm"]) as api:
                    api.SetImage(piece)
                    api.Recognize()
                    text=api.GetTSVText(0)
                stored(path,text.encode("utf-8"))
            except Exception as exc:
                log(meta,"error",reason=repr(exc),seconds=time.perf_counter()-start)
                raise
            log(meta,"end",tsv=sha(path),seconds=time.perf_counter()-start)
        complete[path.name]=sha(path)
        words.extend(restore(path.read_bytes().decode("utf-8"),meta))
        if len(complete)%24==0:
            print("OCR",len(complete),len(words),flush=True)
    ends={r["request"]+".tsv":r["tsv"] for r in rows(OUT/"attempts.jsonl") if r["event"]=="end"}
    require(ends==complete,"incomplete receipts")
    return words,complete


def execute(step):
    run=step=="rank"
    new,raw=passes(run)
    fixed=json.loads(gzip.decompress((MEDIA/"ocr.json.gz").read_bytes()))
    require(sha(MEDIA/"ocr.json.gz")==read(MEDIA/"frozen.json")["ocr.json.gz"],"original OCR changed")
    words=fixed["words"]+new
    groups={**rank.BRANCHES,**{x[0]:(x[0],) for x in FAMILIES}}
    groups.update(all_en=("en2","en3","block","tile"),union=groups["all"]+tuple(x[0] for x in FAMILIES))
    items=[dict(id=k,method=method,ranked=rank.rank(words,t,passes_used))
           for method,passes_used in groups.items() for k,t in questions().items()]
    blob=b"".join(packed(r)+b"\n" for r in items)
    seal=packed(dict(tasks=sha(OUT/"tasks.json"),raw=raw,words=digest(words),rankings=digest(blob)))+b"\n"
    if run:
        stored(OUT/"ranks.jsonl",blob)
        stored(OUT/"complete.json",seal)
        print("ranked",len(items))
        return
    require((OUT/"ranks.jsonl").read_bytes()==blob and (OUT/"complete.json").read_bytes()==seal,
            "changed ranking")
    require([r for r in items if r["method"] in rank.BRANCHES]==rows(MEDIA/"ranks.jsonl"),"baseline drift")
    truth={r["id"]:r for r in rows(MEDIA/"truth.jsonl")}
    with patch.object(score,"BRANCHES",groups):
        details=score.evidence(words)
    totals=defaultdict(Counter)
    decisions=[]
    for r in items:
        ref=truth[r["id"]]
        s=score.grade(r["ranked"],ref)
        decisions.append(dict(id=r["id"],method=r["method"],kind=ref["kind"],**s))
        c=totals[r["method"]]
        c.update({k:int(v) for k,v in s.items() if k!="outcome"})
        c["volume"]+=int(ref["kind"]=="volume" and s["word1"])
        c["queries"]+=1
    base=read(MEDIA/"summary.json")
    require(all(details[k]==v for k,v in base["words"].items()),"word scoring drift")
    summary=dict(seal=digest(seal),truth=sha(MEDIA/"truth.jsonl"),annotation=sha(MEDIA/"words.jsonl"),
                 words=details,results=decisions,total=totals)
    summary["timings"]=sha(OUT/"attempts.jsonl")
    summary["scorer"]=sha(MEDIA/"score.py")
    stored(HERE/"measurements/book-crops-v2.json",packed(summary)+b"\n")
    for k,t in totals.items():
        print(k,t,details[k]["total"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=["rank","score"])
    execute(p.parse_args().step)
