"""OCR every independently sampled video frame. Keep raw three-angle results and verify on resume."""
from pathlib import Path
from time import perf_counter
from concurrent.futures import ThreadPoolExecutor
import argparse
import sys
from probe_video_index import SOURCE,chunks,p,lock,write
from probe_video_rank import images
from protocol import require,load,digest,now
from PIL import Image
sys.path.insert(0,str(p.EXP/".local/ocr"))
import tesserocr as tess


def describe(index):
    return dict(source=index.name,index=digest(index/"complete.json"),code=digest(Path(__file__)),
        support=digest(Path(p.__file__)),ocr=digest(p.OCR),languages="jpn+eng",psm="SPARSE_TEXT",
        version=tess.tesseract_version(),binding=tess.__version__,angles=list(p.ANGLES),seed=p.SEED)


def read_one(item):
    row,im=item
    evidence=[]
    for angle in p.ANGLES:
        start=perf_counter()
        view=im if angle==0 else im.transpose(
            Image.Transpose.ROTATE_90 if angle==90 else Image.Transpose.ROTATE_270)
        with tess.PyTessBaseAPI(path=str(p.EXP/".local/tessdata"),lang="jpn+eng",
                                psm=tess.PSM.SPARSE_TEXT) as api:
            api.SetImage(view)
            api.Recognize()
            text=api.GetUTF8Text() or ""
            conf=api.MeanTextConf()
        evidence.append(dict(angle=angle,text=text,mean_conf=conf,seconds=perf_counter()-start))
    return dict(key=row["key"],views=evidence,passage=p.doc(x["text"] for x in evidence))


def check(row,record):
    views=record["views"]
    require(row["key"]==record["key"] and [v["angle"] for v in views]==list(p.ANGLES)
            and all(v["seconds"]>=0 for v in views)
            and record["passage"]==p.doc(v["text"] for v in views),"misaligned OCR")


def scan(index,path):
    frames,_=images(index)
    p.check_weights()
    cfg=describe(index)
    plan=path/"plan.json"
    if not plan.exists():
        write(plan,dict(config=cfg,started=now(),tasks=[[i,r["key"],angle] for i,r in enumerate(frames)
                                                     for angle in p.ANGLES]))
    spec=load(plan)
    require(spec["config"]==cfg and spec["tasks"]==[[i,r["key"],a] for i,r in enumerate(frames)
                                                     for a in p.ANGLES],"changed OCR plan")
    refs={c["clip_id"]:c for c in load(SOURCE/"verification.json")["videos"]}
    count=positive=0
    files={}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for clip in load(SOURCE/"sources.json")["clips"]:
            cid=clip["clip_id"]
            for n,batch in enumerate(chunks(clip,refs[cid])):
                dest=path/(cid+"-"+str(n)+".json")
                require([r[0] for r in batch]==frames[count:count+len(batch)],"frame mismatch")
                if not dest.exists():
                    write(dest,list(pool.map(read_one,batch)))
                out=load(dest)
                for (f,_),row in zip(batch,out,strict=True):
                    check(f,row)
                    count+=1
                    positive+=int(bool(row["passage"]))
                files[dest.name]=digest(dest)
                if n%4==0:
                    print(cid,count,positive,now(),flush=True)
    require(count==len(frames),"incomplete inputs")
    data=dict(plan=digest(plan),files=files,total=count,nonempty=positive)
    if not (path/"complete.json").exists():
        write(path/"complete.json",data)
    require(load(path/"complete.json")==data,"changed aggregate")
    print("OCR complete",count,positive)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run")
    dest=p.run_folder(parser.parse_args().run)
    dest.mkdir(parents=True,exist_ok=True)
    with lock(dest/"writer.lock"):
        scan(p.run_folder("video-index-v1"),dest)
