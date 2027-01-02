"""Export only selected 018 evidence. No owner names, auth data, signed URLs or raw platform metadata."""
import argparse
import ast
import gzip
import hashlib
import json
from pathlib import Path
import re

from prepare import BASE, HERE, ROOT, WORK
from cpu import JOBS

RECORDS=HERE/"records"
GROUPS={"pc-cpu-a1":"checks","pc-base-a1":"base","pc-frozen-a1":"frozen","pc-frozen-a2":"frozen",
        "pc-r5-a1":"r5","pc-ego-local-a1":"ego-local","pc-box-equal-a1":"box-equal"}
PREPARED={609:"box-k2-local-v1",612:"tum-k2-local-v1",617:"ego-k2-local-v1"}
R5_REGISTRY=ROOT/"experiments/016/stage_lookup/registered.json"
R5_SHA="cbeab46011f827ccb15b797479a6284b7dba56610376edbf4fe11a3ece1b406b"
def require(ok,why):
    if not ok:raise ValueError(why)
def read(p):return json.loads(p.read_bytes())
def sha(data):return hashlib.sha256(data).hexdigest()
def packed(obj):return (json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n").encode()
def safe(data):
    if re.search(rb"(?i)(?:\\users\\|\b[a-z]:\\(?![nrt] )|x-goog-signature=|x-amz-signature=|authorization:\s*bearer|gh[pousr]_[a-z0-9]{28}|kaggle_(?:key|api_token)=)",data):
        raise ValueError("review before exporting")
def put(p,data,compress=False):
    safe(data)
    if p.exists():
        old=p.read_bytes()
        require((gzip.decompress(old) if compress else old)==data,"immutable record "+str(p))
        return
    p.parent.mkdir(exist_ok=True,parents=True)
    with p.open("xb") as f:f.write(gzip.compress(data,compresslevel=6,mtime=0) if compress else data)
def cpu(folder):
    src=WORK/folder
    dest=RECORDS/folder
    rows=[json.loads(x) for x in (src/"events.jsonl").read_bytes().splitlines()]
    require(tuple(r["number"] for r in rows)==JOBS[GROUPS[folder]],"unexpected jobs")
    files={}
    for r in rows:
        n=r["number"]
        logs=(src/f"{n}.log").read_bytes()
        require(sha(logs)==r["log_sha256"],"changed stdout")
        if folder=="pc-frozen-a1":
            require(r["exit"]!=0 and b"FileNotFoundError" in logs and b"conditions.tsv" in logs,"unexpected error")
            r.update(failure="Missing experiments/015/conditions.tsv in temporary tree before inference",
                     log_withheld="Traceback contains machine-specific absolute paths")
        else:
            require(r["exit"]==0,"failed job")
            files[f"{n}.stdout"]=logs
        if n==1102:
            require(sha(R5_REGISTRY.read_bytes())==R5_SHA, "changed R5 registry")
            for name,info in read(R5_REGISTRY).items():
                for filename,digest in info["files"].items():
                    raw=(ROOT/"experiments/016/runs"/name/filename).read_bytes()
                    require(sha(raw)==digest, "changed R5 input")
                    files[f"{n}/{name}/{filename}.gz"]=raw
        if n in PREPARED:
            path=ROOT/"experiments/016/runs"/PREPARED[n]
            subset=["manifest.json","conditions.jsonl","pools.jsonl","requests.jsonl","sources.jsonl"]
            r["prepared"]={}
            for name in subset:
                raw=(path/name).read_bytes()
                r["prepared"][name]=sha(raw)
                files[f"{n}/{name}.gz"]=raw
    for name,raw in files.items():put(dest/name,raw,name.endswith(".gz"))
    put(dest/"events.jsonl",b"".join(map(packed,rows)))
    print(folder,len(rows),"exit zero",sum(r["exit"]==0 for r in rows))

def kaggle(rid):
    require(re.fullmatch(r"sg018-[a-z0-9-]+",rid),"bad run id")
    src=WORK/rid
    dest=RECORDS/rid
    req=read(src/"request.json")
    rec=read(src/"receipt.json")
    code=(src/"source.py").read_bytes()
    spec=ast.literal_eval(code.splitlines()[0].decode().removeprefix("SPEC = "))
    require(spec["base"]==BASE and req["run_id"]==rec["run_id"]==spec["run_id"]==rid,"wrong run")
    require(spec=={k:v for k,v in req.items() if k not in {"owner","kernel_sources","code_bytes","code_sha256"}},"wrong spec")
    require(sha(code)==req["code_sha256"]==rec["source_sha256"] and len(code)==req["code_bytes"],"source mismatch")
    if rec["state"]=="save_error":
        slot=read(src/"slot.json")
        require(slot["problem"]==rec["problem"]=="batch_gpu_session_limit" and
                slot["code_sha256"]==sha(code) and req["owner"].encode() not in code and
                slot["run_id"]==rid and slot["version_number"] is None and slot["verified_outputs"]==0,
                "check scheduling failure")
        dest=RECORDS/"unsubmitted"/rid
        put(dest/"source.py.gz",code,True)
        put(dest/"observation.json",packed(slot))
        print(rid,"no accepted version in this receipt")
        return
    meta=read(src/"kernel-metadata.json")
    require(req["owner"].encode() not in code and meta["is_private"] and bool(meta["docker_image"]),"check metadata")
    require(len(req["kernel_sources"])==len(meta["kernel_sources"]) and
            sorted(x.rsplit("/",1)[0] for x in req["kernel_sources"])==
            sorted(x if x.count("/")==1 else x.rsplit("/",1)[0] for x in meta["kernel_sources"]),"input mismatch")
    submission={"spec":spec,"code_sha256":sha(code),"code_bytes":len(code),
                "accepted":rec["created_at"],"version":rec["version_number"],
                "inputs_sha256":rec["inputs_sha256"],"input_count":len(req["kernel_sources"]),
                "saved":{k:meta.get(k) for k in ("machine_shape","enable_gpu","enable_internet","docker_image")}}
    put(dest/"source.py.gz",code,True)
    put(dest/"submission.json",packed(submission))
    end=next((src/p for p in ("terminal.json","failure.json") if (src/p).exists()),None)
    if not end:
        print(rid,"recorded submission only")
        return
    state=read(end)
    r=state["report"]
    data=packed(r)
    require(r["run_id"]==rid and r["base"]==BASE and len(data)==state["bytes"] and sha(data)==state["sha256"],
            "result mismatch")
    require(state["scheduler"] in {"COMPLETE","ERROR","CANCEL_ACKNOWLEDGED"},"not terminal")
    require(req["owner"].encode() not in data,"redact private paths first")
    put(dest/"result.json",data)
    put(dest/"outcome.json",packed({k:state[k] for k in ("scheduler","bytes","sha256")}))
    print(rid,state["scheduler"],r["success"],state["sha256"][:12])

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids",nargs="+")
    for rid in parser.parse_args().ids:
        if rid in GROUPS:cpu(rid)
        else:kaggle(rid)
