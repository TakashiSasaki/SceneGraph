"""An extra survey of all open nested boxes at T0/T2 plus warehouse T0. No change to original clocks."""
import argparse
from generate import HERE,ROOT,EXP,BLENDER,rows,read,write,packed,digest,require,save,verify,lock,sha,utc
from overhead import PARENT,PLAN
from pathlib import Path
import subprocess
import json
from time import perf_counter


def prepare(path):
    require(digest(read(PARENT/"plan.json"))==PLAN,"changed source")
    todo=[]
    for m,s in rows():
        if m["view"]!=0 or (m["scene"],m["phase"]) not in ((5,0),(7,0),(7,2)):
            continue
        require(digest(s)==digest(read(PARENT/(m["id"]+".json"))),"unmatched geometry")
        bins=[]
        for o in s["inventory"]:
            if (o["category"]=="box" and o["id"].startswith("bin") and not o["closed"]):
                pos=next(part[2] for part in s["parts"] if part[1]==o["index"])
                x,y,z=pos
                bins.append((z,x,y,o["id"]))
        for j,(z,x,y,b) in enumerate(sorted(bins)):
            rise=1.46 if m["scene"]==5 else 2.12
            lens=13 if m["scene"]==5 else 22
            shot=dict(s,view=2+j,camera=[(x,y-.001,z+rise),(x,y,z),lens],size=[832,832])
            cid=m["clip_id"]
            fid=12+6*m["phase"]+j
            meta=dict(m,id=f"{cid}_{fid:08d}",frame_id=f"{cid}:{fid:08d}",view=2+j,
                      t_ms=m["t_ms"]+1400+j*700,inspected=b)
            todo.append((meta,shot))
    require(len(todo)==36,"unexpected layout")
    save(path/"plan.json",dict(parent=PLAN,code={f.name:sha(f) for f in (Path(__file__),
         HERE/"generate.py",HERE/"draw.py",HERE/"layout.py",BLENDER)},frames=[m for m,s in todo],
         inputs={m["id"]:digest(s) for m,s in todo},scope="supplement; original question cutoffs unchanged"))
    for m,s in todo:
        save(path/(m["id"]+".json"),s)
    return todo


def run(path):
    todo=prepare(path)
    received=[]
    for m,s in todo:
        key=m["id"]
        dest=path/(key+".receipt.json")
        if not dest.exists():
            cmd=[str(BLENDER),"--background","--factory-startup","--disable-autoexec","--python-exit-code","2",
                 "--python",str(HERE/"draw.py"),"--",str(path/(key+".json"))]
            with (path/"render.log").open("ab") as log:
                log.write(packed(dict(utc=utc(),cmd=cmd))+b"\n")
                log.flush()
                subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,
                               creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        r=verify(path,m,s)
        save(dest,r)
        received.append(r)
        print(key,m["inspected"],len(received),utc(),flush=True)
    blob=b"".join(packed(r)+b"\n" for r in received)
    out=path/"receipts.jsonl"
    if not out.exists():
        write(out,blob)
    require(out.read_bytes()==blob,"changed records")
    save(path/"complete.json",dict(receipts=sha(out),plan=sha(path/"plan.json"),total=len(received)))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["plan","run"])
    target=EXP/".local/second-pass-v1"
    target.mkdir(exist_ok=True,parents=True)
    with lock(target/"writer.lock"):
        {"plan":prepare,"run":run}[parser.parse_args().action](target)
