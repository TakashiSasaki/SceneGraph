"""Replay registered EgoViz R1 searches from a complete clip of the sealed PC checkpoint."""
import argparse
import csv
from datetime import datetime
import gzip
import json
from pathlib import Path
import tempfile

import direct
import stage_assess as assess
from capture import ROOT, WORK, packed, put, read, require, sha
from archives import file_sha

JOBS=range(650,678,2)
BASE=direct.DEST/"manifest.json.gz"

def plan(q,n):
    require(n in JOBS,"expected the save job number for direct EgoViz K2")
    script,ds,clip,phase,model,save=q[n]["command"].split()
    require((script,ds,phase,save)==("016/frame_one/assess.py","ego","base","--save") and
            clip!="ego_7115c084e3af" and model in ("Q","G"),"unexpected registration")
    for i in (0,1):
        args=[script,ds,clip,phase,model]+([] if i else [save])
        entry=q[n+i]
        require(entry["command"]==" ".join(args) and entry["script"]=="experiments/"+script and
                file_sha(ROOT/entry["script"])==entry["script_sha256"],"changed assessment")
        yield n+i,args,assess.DEST/clip/("R1-"+model)/phase

def blocks(q,n):
    _,args,_=next(plan(q,n))
    clip,model=args[2],args[4]
    sources=direct.manifest(gzip.decompress(BASE.read_bytes()))
    expected={i for i,r in enumerate(sources) if r["clip_id"]==clip}
    require(expected,"unknown clip")
    seen=set()
    files=[]
    for path in sorted(direct.DEST.glob(model+"-*.jsonl.gz")):
        _,a,b=path.stem.split(".")[0].split("-")
        indices=set(range(int(a)-1,int(b))) & expected
        if not indices:continue
        require(not (indices & seen),"overlapping checkpoint")
        seen.update(indices)
        files.append((path,int(a)-1,int(b)))
    return files if seen==expected else []

def receipt(n):return direct.DEST/f"assessment-{n:04d}.json"

def pins(files):return {p.name:file_sha(p) for p in [BASE]+[p for p,_,_ in files]}

def extract(q,n,files,wd,record):
    """Isolate the exact R1 journal subset without touching the live writer."""
    _,args,_=next(plan(q,n))
    clip,cond=args[2],"R1-"+args[4]
    m=gzip.decompress(BASE.read_bytes())
    sources=direct.manifest(m)
    dst=wd/assess.EXP/"runs"/"ego-k2-v1"
    require(not dst.exists() and dst.resolve()==dst,"unexpected destination")
    dst.mkdir(parents=True)
    (dst/"manifest.json").write_bytes(m)
    tasks=[]
    artifacts=[]
    pred=[]
    for path,a,b in files:
        with gzip.open(path,"rb") as f:
            for i in range(a,b):
                src=sources[i]
                raw0=f.readline()
                raw=f.readline()
                require(raw0.endswith(b"\n") and raw.endswith(b"\n"),"open checkpoint")
                if src["clip_id"]!=clip:continue
                r=json.loads(raw)
                tid=cond+"/"+src["id"]
                direct.examine(r,src,tid)
                t=r["task"]
                require(t["unit_id"]==src["id"] and t["condition_id"]==cond and
                        not t["parent_task_ids"],"wrong direct condition")
                tasks.append(t)
                result=None
                for item in r["trials"][-1]["artifacts"]:
                    meta=item["metadata"]
                    artifacts.append(meta)
                    p=dst/meta["path"]
                    require(p.resolve().is_relative_to(dst/"raw"),"unexpected path")
                    p.parent.mkdir(parents=True,exist_ok=True)
                    with p.open("xb") as out:out.write(item["text"].encode())
                    if t["response_artifact_id"]==meta["artifact_id"]:
                        require(p.name=="output.json","missing output")
                        ref=meta["path"]
                        result=json.loads(item["text"])["result"] or {}
                require(result is not None,"missing graph response")
                # Mirror recognition.export and check against the unmodified native export on capture.
                pred.append({k:src[k] for k in ("id","clip_id","frame_id","time_s","t_ms","sha256")} |
                            dict(run_id=t["run_id"],schema_version=t["schema_version"],condition=cond,
                                 task_id=tid,outcome=t["outcome"],source_ref=ref,text="",
                                 nodes=result.get("nodes",[]),edges=result.get("edges",[])))
            require(not f.read(1),"excess checkpoint rows")
    require([p["id"] for p in pred]==[x["id"] for x in sources if x["clip_id"]==clip],"missing clip rows")
    if record:
        live=[r for r in direct.lines(direct.LIVE/"predictions.jsonl")
              if r["condition"]==cond and r["clip_id"]==clip]
        require(len(live)==len(pred),f"native export has {len(live)}/{len(pred)} frames, wait for the next export")
        require(pred==live,"native export differs from verified checkpoint")
    for name,rows in [("tasks",tasks),("artifacts",artifacts),("predictions",pred)]:
        (dst/(name+".jsonl")).write_bytes(b"".join(direct.pack(x)+b"\n" for x in rows))
    return dict(clip=clip,condition=cond,frames=len(pred),predictions=file_sha(dst/"predictions.jsonl"),
                blocks=pins(files))

def collect(q):
    for n in JOBS:
        p=receipt(n)
        if not p.exists():continue
        files=blocks(q,n)
        r=read(p)
        evidence=r["source"]
        _,args,_=next(plan(q,n))
        src=direct.manifest(gzip.decompress(BASE.read_bytes()))
        require(files and evidence["blocks"]==pins(files) and evidence["clip"]==args[2]
                and evidence["condition"]=="R1-"+args[4] and len(evidence["predictions"])==64 and
                evidence["frames"]==sum(row["clip_id"]==args[2] for row in src),"wrong source")
        for (num,_,folder),e in zip(plan(q,n),r["events"],strict=True):
            require(num==e["number"] and e["command"]==q[num]["command"] and e["exit"]==0 and
                    e["script_sha256"]==q[num]["script_sha256"] and e["seconds"]>0 and
                    datetime.fromisoformat(e["start"])<=datetime.fromisoformat(e["end"]) and
                    e["files"]==assess.result_hashes(ROOT,folder,"ego") and
                    sha(e["output"].encode())==e["output_sha256"]==r["events"][0]["output_sha256"],
                    "wrong search evidence")
            yield num,"pc-477-direct",e["seconds"],p

def run(q,n,record=False):
    files=blocks(q,n)
    require(files,"incomplete clip")
    target=receipt(n)
    require(target.exists()!=record,"already recorded or missing replay target")
    WORK.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=WORK,prefix="direct-") as temp:
        wd=Path(temp).resolve()
        require(wd.parent==WORK.resolve(),"wrong checkout")
        assess.checkout(wd)
        source=extract(q,n,files,wd,record)
        if not record:require(read(target)["source"]==source,"changed source")
        events=assess.calculate(q,n,wd,plan)
        assess.store_reports(q,n,wd,events,record,plan,None if record else read(target))
        if record:put(target,packed(dict(source=source,events=events)))

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("number",type=int,nargs="*",choices=JOBS)
    cli.add_argument("--record",action="store_true",help="maintainer: check native export and save results")
    a=cli.parse_args()
    with (ROOT/"catalog/queue.tsv").open(encoding="utf-8-sig",newline="") as f:
        q={int(row["number"]):row for row in csv.DictReader(f,delimiter="\t")}
    if not a.number:
        for n in JOBS:
            if blocks(q,n):print(n,"recorded" if receipt(n).exists() else "ready",q[n]["command"])
    for n in a.number:run(q,n,a.record)
