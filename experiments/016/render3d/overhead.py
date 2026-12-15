"""An extra shot into each warehouse bin after the two original views, at T2 only."""
import argparse
from collections import Counter
from pathlib import Path
import sys
import subprocess
from time import perf_counter
import json
from generate import require,save,HERE,ROOT,EXP,BLENDER,rows,verify,lock,write,read,sha,digest,packed,utc

PARENT=EXP/".local/render3d-v2"
PLAN="c7ef8f3b05087eb4d2ae6ca5e5a651715c49087b6db8cf9909e3715828519de5"


def jobs():
    require(digest(read(PARENT/"plan.json"))==PLAN,"changed parent")
    for m,s in rows():
        if m["scene"]!=5 or m["phase"]!=2 or m["view"]!=0:
            continue
        require(digest(s)==digest(read(PARENT/(m["id"]+".json"))),"geometry differs")
        bins=[]
        for o in s["inventory"]:
            if o["category"]=="box" and o["parent"].startswith("level"):
                require(o["closed"] is False,"cannot look through lid")
                floor=next(p for p in s["parts"] if p[1]==o["index"])
                x,y,z=floor[2]
                bins.append((z,x,y,o["id"]))
        require(len(bins)==6,"unexpected rack")
        for j,(z,x,y,b) in enumerate(sorted(bins)):
            shot=dict(s,view=2+j,camera=[(x,y-.001,z+1.46),(x,y,z),13.0],size=[832,832])
            cid=m["clip_id"]
            meta=dict(m,id=f"{cid}_{6+j:08d}",frame_id=f"{cid}:{6+j:08d}",view=2+j,
                      t_ms=121400+j*700,inspected=b)
            yield meta,shot


def prepare(path):
    todo=list(jobs())
    plan=dict(parent=PLAN,code={p.name:sha(p) for p in (Path(__file__),HERE/"draw.py",HERE/"layout.py",
              HERE/"generate.py",BLENDER)},change="6 overhead shots of open bins after T2, sorted by level then x",
              grade="exploration only. Do not include in pre-existing answers",
              inputs={r["id"]:digest(s) for r,s in todo},frames=[r for r,s in todo])
    save(path/"plan.json",plan)
    for m,s in todo:
        save(path/(m["id"]+".json"),s)
    return todo


def run(path):
    todo=prepare(path)
    received=[]
    for m,s in todo:
        key=m["id"]
        dest=path/(key+".receipt.json")
        start=perf_counter()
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
        inside={o["id"] for o in s["inventory"] if o["parent"]==m["inspected"]}
        vis=[(o["id"],o["pixels"]) for o in r["visible"] if o["id"] in inside]
        print(key,m["inspected"],len(inside),sum(p>0 for k,p in vis),round(perf_counter()-start,2),flush=True)
        received.append(r)
    require(len(received)==18,"incomplete")
    out=path/"receipts.jsonl"
    blob=b"".join(packed(r)+b"\n" for r in received)
    if not out.exists():
        write(out,blob)
    require(out.read_bytes()==blob,"changed records")
    save(path/"complete.json",dict(receipts=sha(out),plan=sha(path/"plan.json"),total=18))


def measure(path):
    receipt=path/"receipts.jsonl"
    require(sha(receipt)==read(path/"complete.json")["receipts"],"changed extra receipts")
    checks=[]
    for cid in ("r16","r17","r18"):
        truth=read(PARENT/(cid+"_00000004.json"))["inventory"]
        original=[read(PARENT/(cid+f"_{j:08d}.receipt.json")) for j in (4,5)]
        extra=[r for r in map(json.loads,receipt.read_bytes().splitlines()) if r["clip_id"]==cid]
        require(len(extra)==6 and min(r["t_ms"] for r in extra)>original[-1]["t_ms"],"wrong order")
        for obj in truth:
            if obj["parent"] and obj["parent"].startswith("bin"):
                def support(records):
                    return [(r["frame_id"],p["pixels"]) for r in records for p in r["visible"]
                            if p["id"]==obj["id"] and p["pixels"]>0]
                a,b=support(original),support(extra)
                checks.append(dict(clip=cid,object=obj["id"],category=obj["category"],parent=obj["parent"],
                    before=a,after=b,gain=not a and bool(b)))
    data=dict(note="T2 only. Physical objects directly under six bins. No recognition or absence attestation.",
              n=len(checks),before=sum(bool(c["before"]) for c in checks),
              with_extra=sum(bool(c["before"] or c["after"]) for c in checks),
              extra_only=sum(bool(c["after"]) for c in checks),seal=sha(path/"complete.json"),items=checks)
    print({k:v for k,v in data.items() if k!="items"})
    save(EXP/"measurements"/(path.name+".json"),data)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["run","measure","plan"])
    folder=EXP/".local/overhead-v1"
    folder.mkdir(parents=True,exist_ok=True)
    with lock(folder/"writer.lock"):
        {"run":run,"measure":measure,"plan":prepare}[parser.parse_args().action](folder)
