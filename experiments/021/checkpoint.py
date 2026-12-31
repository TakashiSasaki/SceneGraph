"""Check a live snapshot against its recorded log entry and the last verified parent.
The in-progress predictions file can predate the journal. This never closes a job.
"""
import argparse
import gzip
import json
from pathlib import Path
import re
import zipfile

import collect_colab as colab
import make
import stage_archive as a
from capture import RECORDS, require, read, sha
from direct import pack


def check(folder,step,byte_count,digest):
    req=read(folder/"request.json")
    number=req["number"]
    prev=req["previous"]
    require(req["run_id"]==folder.name and colab.ID.fullmatch(folder.name),"run identity")
    source,rebuilt=make.build(folder.name,number,req["accelerator"],req["work_s"],req["reserve"],
                              prev,req.get("reuse"),req.get("checkpoint_every",10),"fallback_specs" in req)
    require(req==rebuilt and source==(folder/"source.py").read_bytes(),"changed source")
    require(0<step<=req["frames"]-req["prior_frames"] and step%req.get("checkpoint_every",10)==0,
            "bad snapshot number")
    name=req["name"]
    require(a.NAME.fullmatch(name) and re.fullmatch("[a-f0-9]{64}",digest),"file identity")
    directory=folder/f"checkpoint-{step:04d}"
    path=directory/name
    receipt=dict(name=name,bytes=byte_count,sha256=digest)
    require(path.is_file() and path.stat().st_size==byte_count and a.archives.file_sha(path)==digest,
            "snapshot bytes")
    if (directory/"receipt.json").is_file():
        require(read(directory/"receipt.json")==receipt,"different receipt")
    _,job,pins=a.pin(prev,number)
    parent=RECORDS/prev
    old=gzip.decompress((parent/f"calls-{number:04d}.tsv.gz").read_bytes())
    with zipfile.ZipFile(path) as z:
        files=z.namelist()
        require(len(files)==len({n.casefold() for n in files}) and z.testzip() is None,"CRC or names")
        for n in files:a.archives.valid_name(n)
        man=json.loads(z.read("manifest.json"))
        cfg=man["config"]
        require(sha(pack(cfg))==man["config_sha256"]==read(parent/f"archive-{number:04d}.json")["config"]
                and man["run_id"]==path.stem and cfg["weights"]==pins and not cfg["mock"],"config")
        for source,h in cfg["code"].items():
            require(sha(z.read("recipe/"+source))==h,"recipe hash")
        ids=[r["id"] for r in cfg["sources"]]
        completed=list(a.rows(z,"completed"))
        n=req["prior_frames"]+step
        require(len(set(ids))==len(ids)==req["frames"] and sha(pack(ids))==job["order"]
                and [s["id"] for s in completed]==ids[:n],"completed prefix")
        expected={f"R1-{cfg['model']}-staged-{mode}" for mode in ("global","local")}
        require(all(s["run_id"]==path.stem and set(s["outcomes"])==expected
                    for s in completed),"missing arm")
        tasks={row["task_id"]:row for row in a.rows(z,"tasks")}
        require(all(row["config_sha256"]==man["config_sha256"] and row["run_id"]==path.stem
                    for row in tasks.values()),"task ID or configuration")
        for art in a.rows(z,"artifacts"):
            k=art["path"]
            require(a.RAW.fullmatch(k) and k.split("/")[2]==art["attempt_id"],"artifact path")
            b=z.read(k)
            require(len(b)==art["size"] and sha(b)==art["sha256"],"artifact hash")
        calls,rows=a.timing(z,tasks)
        require(calls.startswith(old) and len(calls)>len(old),"changed predecessor or no progress")
        return dict(run=folder.name,number=number,prior=prev,step=step,completed=n,
                    verified_calls=len(rows),new_calls=len(rows)-len(old.splitlines())+1,
                    files=len(files),snapshot=receipt)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("step",type=int)
    parser.add_argument("size",type=int)
    parser.add_argument("sha256")
    args=parser.parse_args()
    print(json.dumps(check(args.folder,args.step,args.size,args.sha256)))
