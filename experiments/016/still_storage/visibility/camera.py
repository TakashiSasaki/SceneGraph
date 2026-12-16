"""Measure visibility from same-camera solo Cycles object-index passes, without altering original frames."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from panel import ROOT, EXP, save_or_check, require, index, packed, sha, digest
from compare import refs, as_tsv

sys.path.insert(0,str(EXP/".local/exr"))
import OpenEXR
from sg_log import lock
BLENDER=Path("C:/Program Files/Blender Foundation/Blender 5.2/blender.exe")
CACHE=HERE.parent/".local/visibility-v1"
SOURCE=EXP/".local/render3d-v2"


def layer(path,shape,maximum):
    artifact=OpenEXR.File(str(path),separate_channels=True)
    key="ViewLayer.Object Index.X"
    x,=[p.channels[key].pixels for p in artifact.parts if key in p.channels]
    require(x.shape==shape and x.min()>=0 and x.max()<=maximum and
            np.array_equal(x,x.astype("<u2")),"unexpected pass "+path.name)
    return x.astype("<u2").tobytes()


def render(tag,spec_path,spec):
    w,h=spec["size"]
    frames=["scene"]+["solo"+str(i) for i in range(1,len(spec["inventory"])+1)]
    with TemporaryDirectory(prefix=tag+"-",dir=CACHE) as tmp:
        d=Path(tmp)
        cmd=[str(BLENDER),"--background","--factory-startup","--disable-autoexec","--python-exit-code","7",
             "--python",str(HERE/"masks.py"),"--",str(spec_path),str(d),"0"]
        with (CACHE/(d.name+".log")).open("xb") as log:
            subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,
                           creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        blobs=[layer(d/(name+".exr"),(h,w),len(spec["parts"])) for name in frames]
        return gzip.compress(b"".join(blobs),compresslevel=5,mtime=0)


def observations(tag,spec,blob,original,ref):
    w,h=spec["size"]
    inv=spec["inventory"]
    require([n["index"] for n in inv]==list(range(1,len(inv)+1)),"object ids")
    require(len({n["id"] for n in inv})==len(inv) and
            {n["id"] for n in inv}==set(ref["nodes"])|{n["id"] for n in ref["hidden"]},"inventory")
    data=np.frombuffer(gzip.decompress(blob),dtype="<u2").reshape((len(inv)+1,h,w))
    owner=np.asarray([0]+[p[1] for p in spec["parts"]])
    is_text=np.asarray([False]+[p[0]=="text" for p in spec["parts"]])
    scene=data[0]
    require(np.array_equal(owner[scene],original),"full scene and original mask differ "+tag)
    out=[]
    for n in inv:
        ix,k=n["index"],n["id"]
        solo=data[ix]
        require(np.all((solo==0)|(owner[solo]==ix)),"different object in solo image")
        region=(original==ix)
        vis=int(region.sum())
        full=int((solo>0).sum())
        expected=ref["nodes"].get(k,{}).get("pixels",0)
        require(vis==expected and not (region & (solo==0)).any(),"unverified visibility "+tag+"/"+k)
        require(all(p[-1]==n["code"] for p in spec["parts"] if p[0]=="text" and p[1]==ix),
                "text and inventory differ")
        text=int(is_text[scene[region]].sum())
        solo_text=int(is_text[solo].sum())
        out.append(dict(image=tag,scene=ref["scene"],id=k,idx=ix,category=n["category"],visible_px=vis,
            solo_px=full,occluded_px=full-vis,frame_px=w*h,
            visibility=round(vis/full,8) if full else "-",code=n["code"] or "-",
            visible_text_px=text,solo_text_px=solo_text,part_difference=int((scene[region]!=solo[region]).sum()),
            hidden=next((r["reason"] for r in ref["hidden"] if r["id"]==k),"-")))
    return out


def collect(save):
    records,_=refs()
    panel=index("still_storage/panel/catalog")
    images=index("still_storage/panel/inputs")
    versions={p.name:sha(p) for p in (BLENDER,HERE/"masks.py",EXP/"render3d/draw.py")}
    rows=[]
    sealed={}
    for tag,r in sorted(records.items()):
        if r["medium"]!="synthetic":
            continue
        stem=panel[tag]["source"]
        spec_path=SOURCE/(stem+".json")
        spec=json.loads(spec_path.read_bytes())
        receipt=SOURCE/(stem+".receipt.json")
        proof=json.loads(receipt.read_bytes())
        original=SOURCE/(stem+".mask.png")
        require(proof["spec"]==sha(spec_path) and proof["mask"]==sha(original)
                and proof["sha256"]==images[tag]["sha256"]==sha(ROOT/images[tag]["path"])
                and proof["id"]==stem,"changed camera or image "+tag)
        path=CACHE/(tag+".u16.gz")
        stamp=CACHE/(tag+".json")
        source=dict(versions=versions,image=tag,spec=proof["spec"],source=sha(receipt),
                    shape=[1+len(spec["inventory"]),*reversed(spec["size"])],format="little endian uint16")
        if save and not path.exists():
            require(not stamp.exists(),"missing sealed mask "+tag)
            blob=render(tag,spec_path,spec)
            with Image.open(original) as im:
                observations(tag,spec,blob,np.asarray(im),r)
            save_or_check(path,blob,True)
        blob=path.read_bytes()
        seal=dict(**source,sha256=digest(blob))
        with Image.open(original) as im:
            values=observations(tag,spec,blob,np.asarray(im),r)
        save_or_check(stamp,packed(seal)+b"\n",save)
        rows.extend(values)
        sealed[tag]=seal
        print(tag,len(values),"visible",sum(x["visible_px"]>0 for x in values),seal["sha256"][:10],flush=True)
    require(len(sealed)==8 and len(rows)==218 and sum(x["visible_px"]>0 for x in rows)==191,"wrong scene panel")
    tsv=as_tsv(rows)
    receipt=dict(version=1,code=sha(Path(__file__)),panels=sealed,table=digest(tsv),
                 reference=sha(HERE.parent/"evaluation/lock.json"),blender=str(BLENDER.name))
    save_or_check(HERE/"pixels.tsv",tsv,save)
    save_or_check(HERE/"camera.json",packed(receipt)+b"\n",save)
    print(len(rows),receipt["table"])


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    opt=cli.parse_args()
    CACHE.mkdir(exist_ok=True,parents=True)
    with lock(CACHE/"writer.lock"):
        collect(opt.save)
