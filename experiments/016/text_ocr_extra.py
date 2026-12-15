"""OCR-only post-hoc orientation controls. Keep proposals isolated from all VLM prompts."""
from pathlib import Path
from collections import Counter
import io
import argparse
import re
from PIL import Image
import text_orientation as t
from text_orientation_score import metrics

PARENT=t.HERE/"runs/region-read-v1"
PSM=t.ocr.t.PSM
CONFIGS=[("eng",int(PSM.SINGLE_BLOCK)),("jpn+eng",int(PSM.SINGLE_LINE)),
         ("eng",int(PSM.SINGLE_LINE)),("eng",int(PSM.SINGLE_WORD)),("eng",int(PSM.SPARSE_TEXT))]


def process(folder):
    with t.lock(folder/"writer.lock"):
        items,labels=t.references()
        pos=t.read(PARENT/"manifest.json")
        if pos["config"]["media"]!=items or t.digest(pos["config"])!=pos["config_sha256"]:
            raise ValueError("changed sample")
        if any(t.sha(t.ocr.DIR/f["name"])!=f["sha256"] for f in pos["config"]["ocr"]["files"]):
            raise ValueError("OCR assets")
        cfg=dict(items=items,config=[list(c) for c in CONFIGS],steps=[list(c) for c in t.STEPS],
                 parent=pos["config_sha256"],engine=t.ocr.t.tesseract_version(),
                 code={x.name:t.sha(x) for x in (Path(__file__),Path(t.__file__),Path(t.ocr.__file__),
                                      t.HERE/"text_orientation_score.py",t.HERE.parent/"015/sg_log.py")})
        fp=t.digest(cfg)
        manifest=folder/"manifest.json"
        if manifest.exists():
            if t.read(manifest)["config"]!=cfg:
                raise ValueError("changed data")
        else:
            t.write(manifest,dict(run_id=folder.name,experiment="016",split="posthoc-diagnostic",
                                  created=t.utc(),config=cfg,config_sha256=fp))
        j=t.Journal(folder,fp)
        images={}
        for r in items:
            for z,a in t.STEPS:
                data=t.sample(r,z,a)
                key=t.digest(data)
                if t.sha(PARENT/"images"/(key+".jpg"))!=key:
                    raise ValueError("different image")
                for lang,psm in CONFIGS:
                    condition=f"{lang}-{psm}"
                    tid=t.tag(condition,r["id"],z,a)
                    j.plan(tid,f"{condition}-x{z}-r{a}","OCR",r["id"],inputs=[key],
                           meta=dict(angle=a,scale=z,source=r["sha256"],rect=r["rect"]))
                    images[tid]=(data,dict(languages=lang,angle=0,scale=1,psm=psm))
        j.snapshot()
        for tid,(data,spec) in images.items():
            def execute(path):
                with Image.open(io.BytesIO(data)) as im:
                    return t.ocr.ocr(path,im,spec)
            j.execute(tid,dict(image_sha256=t.digest(data),ocr=spec),execute,cacheable=False)
        print(j.snapshot()["outcomes"])
        rows=[]
        for tid,task in j.tasks.items():
            j.verify(task)
            r=labels[task["unit_id"]]
            val=j.result(tid)
            text=val["text"] if val else ""
            rows.append(dict(id=r["id"],expected=r["label"],method=tid.split("/")[0],view=tid.split("/")[-1],
                             outcome=task["outcome"],actual=text,**metrics(text,r["label"])))
        summary={}
        for method in sorted({r["method"] for r in rows}):
            current=[r for r in rows if r["method"]==method]
            summary[method]=dict(exact=Counter(r["view"] for r in current if r["exact"]),
                 word=Counter(r["view"] for r in current if r["word"]),
                 any_exact=sorted({r["expected"] for r in current if r["exact"]}))
            print(method,summary[method])
        output=dict(diagnostic=True,run=folder.name,config=fp,summary=summary,rows=rows)
        path=t.HERE/"measurements"/(folder.name+".json")
        if path.exists():
            if t.read(path)!=output:
                raise ValueError("replay differs")
        else:
            t.write(path,output)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    name=p.parse_args().run
    if not re.fullmatch("[A-Za-z0-9_-]+",name):
        raise ValueError("name")
    folder=t.HERE/"runs"/name
    folder.mkdir(parents=True,exist_ok=True)
    process(folder)
