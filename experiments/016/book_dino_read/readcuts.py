"""One CPU thread. Tesseract sees pixels of each selected rectangle, without query text or ground truth."""
import argparse
import io
import sys
import time
from contextlib import nullcontext
from PIL import Image, __version__ as pillow

from capture import (HERE,MEDIA,RAW,ANGLES,SCALE,legacy,geometry,current_photos,
                     sha,read,digest,packed,require,keep,zipdata,unzip)

CHUNK=25
ENGINE=legacy.ocr.t
LANG="eng"
PSM=11


def config():
    eng=next(a for a in read(legacy.ocr.MANIFEST)["files"] if a["name"]=="eng.traineddata")
    require(sha(legacy.ocr.DIR/eng["name"])==eng["sha256"],"OCR weights")
    return dict(code=sha(__file__),plan=sha(HERE/"plan.json"),language=LANG,psm=PSM,chunk=CHUNK,
                angles=ANGLES,scale=SCALE,threads=1,engine=ENGINE.tesseract_version(),
                binding=ENGINE.__version__,weights=eng["sha256"],pillow=pillow,
                restore={p.name:sha(p) for p in (legacy.HERE/"book_crops.py",legacy.HERE/"ocr.py")})


def rotated(piece,angle):
    if angle:
        piece=piece.transpose({90:Image.Transpose.ROTATE_90,270:Image.Transpose.ROTATE_270}[angle])
    return piece.resize(tuple(n*SCALE for n in piece.size), Image.Resampling.LANCZOS)


def perform(api,pic,task):
    chip=pic.crop(task["rect"])
    outputs=[]
    for a in ANGLES:
        patch=rotated(chip,a)
        api.SetImage(patch)
        api.Recognize()
        tsv=api.GetTSVText(0)
        require(isinstance(tsv,str),"OCR failed")
        outputs.append(dict(angle=a,size=list(patch.size),pixels=digest(patch.tobytes()),tsv=tsv))
        api.Clear()
        api.ClearAdaptiveClassifier()
    return dict(key=task["key"],ordinal=task["ordinal"],passes=outputs)


def restore(task,receipt):
    require(receipt["key"]==task["key"] and receipt["ordinal"]==task["ordinal"]
            and tuple(x["angle"] for x in receipt["passes"])==ANGLES,"unmatched crop")
    x,y,r,b=task["rect"]
    combined=[]
    for a,p in enumerate(receipt["passes"]):
        width,height=(r-x)*SCALE,(b-y)*SCALE
        require(p["size"]==([height,width] if p["angle"] else [width,height]),"OCR dimensions")
        meta=dict(ordinal=task["ordinal"]*len(ANGLES)+a,family="cut",name=task["key"],
                  image=task["image"],rect=task["rect"],size=task["size"],processed=p["size"],angle=p["angle"])
        for w in legacy.restore(p["tsv"],meta):
            w.update(angle=p["angle"])
            combined.append(w)
    return combined


def words(create=False,repeat=False):
    _,spec=geometry()
    pics=current_photos()
    keep(HERE/"runtime.json",packed(config())+b"\n",create)
    tasks=spec["tasks"]
    seen={}
    groups=[]
    outputs=[]
    dur=0.
    timer=time.perf_counter()
    ctx=ENGINE.PyTessBaseAPI(path=str(legacy.ocr.DIR),lang=LANG,psm=PSM) if create or repeat else nullcontext()
    with ctx as api:
        for first in range(0,len(tasks),CHUNK):
            todo=tasks[first:first+CHUNK]
            path=RAW/f"{first:04d}.json.gz"
            if repeat or (create and not path.exists()):
                batch=[]
                for task in todo:
                    k=task["image"]
                    if k not in seen:
                        p=pics[k]
                        with Image.open(MEDIA/p["path"]) as f:
                            rgb=f.convert("RGB")
                        require(list(rgb.size)==p["size"] and digest(rgb.tobytes())==p["rgb_sha256"],"pixel drift")
                        seen[k]=rgb
                    s=time.perf_counter()
                    batch.append(perform(api,seen[k],task))
                    dur+=time.perf_counter()-s
                zipdata(path,packed(batch),create)
            batch=unzip(path)
            groups.append(dict(file=path.name,sha256=sha(path),n=len(batch)))
            for t,r in zip(todo,batch,strict=True):
                outputs.extend(restore(t,r))
            if create or repeat:
                print(first+len(batch),"/",len(tasks),"crops",len(outputs),"word candidates",round(dur,1),"s",flush=True)
    require(len(tasks)==sum(g["n"] for g in groups),"missing crop")
    zipdata(HERE/"words.json.gz",packed(outputs),create)
    seal=dict(config=sha(HERE/"runtime.json"),total=len(outputs),receipts=groups,
              word_hash=sha(HERE/"words.json.gz"),passes=len(tasks)*len(ANGLES))
    keep(HERE/"ocr-lock.json",packed(seal)+b"\n",create)
    print("verified",seal["passes"],"passes",len(outputs),"words",round(time.perf_counter()-timer,1),"s")
    return outputs


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--repeat",action="store_true",help="fresh OCR replay, no file changes")
    args=cli.parse_args()
    words(args.save,args.repeat)
