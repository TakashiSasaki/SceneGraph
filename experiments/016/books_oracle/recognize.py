"""Oracle crops from geometry only, with single-thread CPU Tesseract."""
import argparse
import gzip
import hashlib
import json
import os
import sys
from contextlib import ExitStack

os.environ["OMP_THREAD_LIMIT"] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
from PIL import Image
import PIL

from design import HERE,MEDIA,ROOT,SHIFTS,need,sha,pack,rows,save,coords,conditions

DATA = HERE.parent / ".local/tessdata"


def settings(tag):
    return ("jpn+eng" if tag=="mixed" else "eng",
            10 if tag in ("char","digits") else 7 if tag=="line" else 8,
            "0123456789" if tag=="digits" else "")


def process(im, pos, tag, angle):
    box, cut = coords(pos["box"], im.size, SHIFTS.get(tag,(0,0)), .1 if tag=="margin10" else 0)
    chip = im.crop(box)
    if angle:
        chip = chip.transpose({90:Image.Transpose.ROTATE_90,180:Image.Transpose.ROTATE_180,
                               270:Image.Transpose.ROTATE_270}[angle])
    if tag != "raw1x":
        chip = chip.resize(tuple(3*d for d in chip.size), Image.Resampling.LANCZOS)
    return chip,box,cut


def call(api, im):
    api.SetImage(im)
    api.Recognize()
    text,confidence = api.GetUTF8Text(), api.MeanTextConf()
    api.Clear()
    api.ClearAdaptiveClassifier()
    return text,confidence


def config(t):
    weights = json.loads((HERE.parent/"ocr_assets.json").read_bytes())
    pinned = {r["name"]:r["sha256"] for r in weights["files"] if r["name"] in ("eng.traineddata","jpn.traineddata")}
    need(len(pinned)==2 and all(sha(DATA/n)==v for n,v in pinned.items()),"weights changed")
    return dict(weights=pinned,geometry=sha(HERE/"geometry.json"),pillow=PIL.__version__,
                binding=t.__version__,engine=t.tesseract_version(),code=sha(__file__))


def execute(create):
    sys.path.insert(0,str(HERE.parent/".local/ocr"))
    import tesserocr as t
    plan = json.loads((HERE/"geometry.json").read_bytes())
    need(plan["reference"]["inputs.jsonl"]==sha(MEDIA/"inputs.jsonl") and plan["design"]==sha(HERE/"design.py"),
         "geometry dependency changed")
    runtime = config(t)
    save(HERE/"runtime.json",pack(runtime),create)
    photos = rows(MEDIA/"inputs.jsonl")
    out = HERE/"raw"
    out.mkdir(exist_ok=True)
    seals = {}
    total = 0
    for p in photos:
        path = (MEDIA/p["path"]).resolve()
        need(path.parent==ROOT/".local/data/books016" and sha(path)==p["sha256"], "photo changed")
        with Image.open(path) as file:
            im = file.convert("RGB")
        need(list(im.size)==p["size"] and hashlib.sha256(im.tobytes()).hexdigest()==p["rgb_sha256"], "pixel drift")
        records = [r for r in plan["positions"] if r["image"] == p["id"]]
        need(records and all(set(r)=={"ann_id","image","box","angle","extra"} for r in records), "unexpected inputs")
        saved = out/(p["id"]+".jsonl.gz")
        if create and saved.exists():
            need(not (HERE/"complete.json").exists(), "already saved, omit --save for a fresh check")
            raw=gzip.decompress(saved.read_bytes())
            need([(r["ann_id"],r["tag"]) for r in map(json.loads,raw.splitlines())] ==
                 [(r["ann_id"],tag) for r in records for tag,_ in conditions(r)], "incomplete cached run")
        else:
            with ExitStack() as stack:
                apis = {}
                results = []
                for pos in records:
                    for tag,angle in conditions(pos):
                        key = settings(tag)
                        if key not in apis:
                            lang,psm,whitelist = key
                            api = stack.enter_context(t.PyTessBaseAPI(path=str(DATA), lang=lang, psm=psm))
                            if whitelist:
                                need(api.SetVariable("tessedit_char_whitelist",whitelist),"digit configuration")
                            apis[key]=api
                        patch,box,cut = process(im,pos,tag,angle)
                        text,conf = call(apis[key],patch)
                        results.append(dict(ann_id=pos["ann_id"],tag=tag,angle=angle,box=box,
                                            clipped=cut,size=list(patch.size),settings=key,
                                            raw=text,conf=conf,rgb=hashlib.sha256(patch.tobytes()).hexdigest()))
            raw=b"".join(map(pack,results))
            if create:
                save(saved,gzip.compress(raw,mtime=0),True)
            need(gzip.decompress(saved.read_bytes())==raw,"word output drift "+p["id"])
        count = len(raw.splitlines())
        total += count
        seals[saved.name] = sha(saved)
        print(p["id"],count,"complete,",total,"total",flush=True)
    need(total==9216 and len(seals)==8,"missing runs")
    save(HERE/"complete.json",pack(dict(parts=seals,total=total,runtime=sha(HERE/"runtime.json"))),create)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    execute(cli.parse_args().save)
