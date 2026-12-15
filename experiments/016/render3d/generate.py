"""Render independent views offline, saving native object IDs even for partially visible objects."""
from pathlib import Path
import subprocess
import argparse
from time import perf_counter
from collections import Counter
import json
import sys

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
ROOT=EXP.parent.parent
sys.path[:0]=[str(EXP/".local/exr"),str(EXP.parent/"015")]
from sg_log import sha,lock,read,write,digest,packed,utc
from layout import make
from PIL import Image
import numpy as np
import OpenEXR
import re

BLENDER=Path("C:/Program Files/Blender Foundation/Blender 5.2/blender.exe")


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def save(path,obj):
    if not path.exists():
        write(path,obj)
    require(read(path)==json.loads(packed(obj)),"existing file differs: "+str(path))


def containment(spec):
    inv={q["id"]:q for q in spec["inventory"]}
    solid={k:[] for k in inv}
    keys={q["index"]:q["id"] for q in inv.values()}
    for kind,index,loc,dim,col,rot,extra in spec["parts"]:
        if kind=="text" or not index:
            continue
        require(not any(rot) or kind=="ring","unexpected rotated geometry")
        dims=np.asarray(dim)[[0,2,1]] if kind=="ring" else np.asarray(dim)
        solid[keys[index]].append((np.array(loc)-dims/2,np.array(loc)+dims/2))
    for item in inv.values():
        if item["relation"]!="inside":
            continue
        parent=item["parent"]
        base=solid[parent][0]
        walls=solid[parent][1:5]
        require(len(walls)==4,"expected four walls")
        bottom=np.r_[base[0][:2]+.045,base[1][2]]
        top=np.r_[base[1][:2]-.045,min(wall[1][2] for wall in walls)]
        for a,b in solid[item["id"]]:
            require(np.all(bottom-1e-6<=a) and np.all(b<=top+1e-6),
                    "item crosses parent: "+str((spec["scene"],item["id"],parent,a,b,bottom,top)))


def rows():
    # First render a complete example for each scene family, then both additional layouts.
    for v in range(3):
        for s in (7,1,4,5,0,2,3,6):
            clip=f"r{s*3+v+1:02d}"
            original=None
            for t in range(3):
                for i in range(2):
                    idx=t*2+i
                    frame=f"{clip}_{idx:08d}"
                    spec=make(s,v,t,i)
                    containment(spec)
                    inv=spec["inventory"]
                    physical={q["id"]:(q["name"],q["code"],q["category"]) for q in inv}
                    require(len(physical)==len(inv) and "focus" in physical,"duplicate or missing ID")
                    if original is None:
                        original=physical
                    require(physical==original,"changed physical object "+frame)
                    for item in inv:
                        require(item["parent"] is None or item["parent"] in physical,"orphan")
                    if i:
                        require(prev==inv,"view affected state")
                    prev=inv
                    yield dict(id=frame,frame_id=f"{clip}:{idx:08d}",clip_id=clip,scene=s,
                            variant=v,phase=t,view=i,t_ms=60000*t+i*700),spec


def verify(path,meta,spec):
    key=meta["id"]
    source=path/(key+".json")
    img=path/(key+".png")
    geometry=path/(key+".exr")
    mask=path/(key+".mask.png")
    with Image.open(img) as image:
        image.load()
        require(list(image.size)==spec["size"] and image.mode=="RGB","wrong RGB")
        rgb=digest(image.tobytes())
    passes=OpenEXR.File(str(geometry),separate_channels=True).parts
    layer,=[part.channels["ViewLayer.Object Index.X"].pixels for part in passes if
                          "ViewLayer.Object Index.X" in part.channels]
    z=layer.astype(np.uint16)
    require(z.shape==tuple(reversed(spec["size"])) and np.array_equal(z,layer)
            and z.max()<=len(spec["inventory"]),"object-index pass")
    if not mask.exists():
        Image.fromarray(z).save(mask)
    with Image.open(mask) as im:
        require(np.array_equal(np.array(im),z),"different mask")
    stats=[]
    for item in spec["inventory"]:
        y,x=np.where(z==item["index"])
        bbox=list(map(int,[x.min(),y.min(),x.max()+1,y.max()+1])) if len(x) else None
        stats.append(dict(id=item["id"],pixels=len(x),bbox=bbox))
    ids={q["id"]:q for q in spec["inventory"]}
    for stat in stats:
        node=ids[stat["id"]]
        while node["parent"] is not None:
            node=ids[node["parent"]]
            require(not (node["closed"] and stat["pixels"]>0),"closed container leaked "+key)
    require(sum(q["pixels"] for q in stats)==int((z>0).sum()),"unaccounted pixels")
    return dict(**meta,visible=stats,sha256=sha(img),rgb=rgb,mask=sha(mask),exr=sha(geometry),
                spec=sha(source),path=img.relative_to(ROOT).as_posix())


def generate(path,check=False):
    todo=list(rows())
    specs={m["id"]:digest(s) for m,s in todo}
    generator={p.name:sha(p) for p in [Path(__file__),HERE/"layout.py",HERE/"draw.py",BLENDER]}
    plan=dict(program=generator,exr=OpenEXR.__version__,settings="Cycles CPU 4 threads / 6 samples",
              inputs=specs,frames=[m for m,s in todo],status="synthetic only; three discontinuous scans")
    save(path/"plan.json",plan)
    print("Planned",len(todo),digest(plan),flush=True)
    for m,s in todo:
        save(path/(m["id"]+".json"),s)
    receipts=[]
    pending=[]
    def take(meta,spec):
        r=verify(path,meta,spec)
        save(path/(meta["id"]+".receipt.json"),r)
        return r
    for m,s in todo:
        file=path/(m["id"]+".receipt.json")
        if file.exists():
            receipts.append(take(m,s))
        else:
            pending.append((m,s))
    if check and pending:
        raise ValueError(f"still missing {len(pending)} receipts")
    for pos in range(0,len(pending),3):
        group=pending[pos:pos+3]
        start=perf_counter()
        cmd=[str(BLENDER),"--background","--factory-startup","--disable-autoexec","--python-exit-code",
             "2","--python",str(HERE/"draw.py"),"--"]+[str(path/(m["id"]+".json")) for m,s in group]
        with (path/"render.log").open("ab") as log:
            log.write(packed(dict(utc=utc(),cmd=cmd)))
            log.flush()
            subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,
                           creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        for m,s in group:
            receipts.append(take(m,s))
        print(utc(),len(receipts),m["id"],round(perf_counter()-start,2),flush=True)
    receipts.sort(key=lambda r:r["id"])
    require(len({r["id"] for r in receipts})==144,"incomplete")
    source=[]
    for r in receipts:
        src={k:r[k] for k in ("id","frame_id","clip_id","t_ms","sha256","path")}
        source.append(dict(**src,time_s=r["t_ms"]/1000))
    for name,lines in [("receipts",receipts),("inputs",source)]:
        blob=b"".join(map(packed,lines))
        dest=path/(name+".jsonl")
        if not dest.exists():
            with dest.open("xb") as file:
                file.write(blob)
        require(dest.read_bytes()==blob,"changed "+name)
    save(path/"complete.json",dict(plan=sha(path/"plan.json"),receipts=sha(path/"receipts.jsonl"),
                                  inputs=sha(path/"inputs.jsonl"),total=len(receipts)))
    print("Verified",len(receipts),sha(path/"complete.json"))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--verify",action="store_true")
    p=parser.parse_args()
    require(re.fullmatch("render3d-[a-zA-Z0-9-]+",p.name),"run ID")
    path=EXP/".local"/p.name
    path.mkdir(exist_ok=True,parents=True)
    with lock(path/"writer.lock"):
        generate(path,p.verify)
