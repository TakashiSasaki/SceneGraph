"""Verify a Colab continuation. Use the same 018 archive and stage counters as Kaggle."""
import argparse
import ast
import csv
from collections import Counter
from datetime import datetime
import gzip
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"018"))
import stage_archive
from capture import WORK, RECORDS, put, require, safe, sha, read, packed
from gpu_choice import gpu_family
import make

ID=re.compile("sg021-[a-z0-9-]{5,44}")

def instant(s):
    stamp=datetime.fromisoformat(s.replace(" UTC","+00:00"))
    require(stamp.utcoffset() is not None,"naive timestamp")
    return stamp


def launch_order(receipt,start):
    requested,allocated,launched=(instant(receipt[k+"_utc"]) for k in ("requested","allocated","launched"))
    # Host clock records whole seconds. The VM timestamps use an independent clock.
    delta=(start-launched).total_seconds()
    host_tick=re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC",receipt["launched_utc"])
    return (requested<=allocated<=launched and allocated<=start
            and (delta>=0 or (host_tick is not None and -1<delta<0)))


def live_checks(path,request):
    """Verify a provisional call count against only this job's newly finished requests."""
    evidence=path/"live-checks.json"
    if not evidence.is_file():return
    data=read(evidence)
    q=request["request"]
    name=f"calls-{q['number']:04d}.tsv.gz"
    def rows(p):
        with gzip.open(p/name,"rt",encoding="utf8") as f:return list(csv.DictReader(f,delimiter="\t"))
    old=rows(RECORDS/q["previous"])
    all_calls=rows(path)
    require(all_calls[:len(old)]==old and data["run_id"]==path.name and
            data["archive_sha256"]==request["archive_sha256"] and data["checkpoints"],"live check provenance")
    new=all_calls[len(old):]
    last=0
    for cp in data["checkpoints"]:
        n=cp["calls"]
        require(type(n) is int and last<n<=len(new) and cp["verified_against_final"] is True and
                cp["bytes"]>0 and re.fullmatch("[a-f0-9]{64}",cp["sha256"]),"live check boundary")
        c=Counter(x["outcome"] for x in new[:n])
        at_limit=[x for x in new[:n] if x["generated_tokens"]=="4096"]
        if at_limit:
            c["at_cap"]=len(at_limit)
            c["periodic_at_cap"]=sum(int(x["repeat_period_at_limit"])>0 for x in at_limit)
        require(dict(c)==cp["counts"],"live counts differ from final")
        last=n

def validate(rid,source,receipt,log,data,files):
    require(ID.fullmatch(rid),"execution ID")
    plan=receipt["request"]
    card=plan["accelerator"]
    n=plan["number"]
    prior=plan["previous"]
    payload,request=make.build(rid,n,card,plan["work_s"],plan["reserve"],
                               prior if prior!=make.SCHEDULE[n] else None,plan.get("reuse"),
                               plan.get("checkpoint_every",10),"fallback_specs" in plan)
    require(plan==request and source==payload and receipt["upload_sha256"]==sha(source)
            and receipt["upload_bytes"]==len(source),"source or request changed")
    spec=ast.literal_eval(ast.parse(source).body[0].value)
    machine=receipt["machine"]
    require(ID.fullmatch(receipt["runtime_id"]) and receipt["exclusive"] is True and
            receipt["job_id"]==rid and receipt["exit_code"]==0 and
            machine["variant"]=="VARIANT_GPU" and machine["accelerator"] in make.CARDS and
            machine["shape"] in ("SHAPE_STANDARD","SHAPE_HIGHMEM") and
            receipt["ccu_per_hour"]>0,"allocation or exit")
    command=("cd /content && echo '"+sha(source)+"  "+rid+
             ".py' | sha256sum -c - && PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 "
             "timeout -k 45s "+str(plan["timeout_seconds"])+"s python3 -u -B "+rid+".py")
    require(receipt["command"]==command,"launch command")
    require(sha(data)==receipt["result_sha256"] and len(data)==receipt["result_bytes"]
            and sha(log)==receipt["log_sha256"],"result or log digest")
    outputs=[x for x in log.decode().splitlines() if x.startswith("RESULT ")]
    require(outputs==[f"RESULT {rid} {sha(data)} success True bytes {len(data)}"],"result marker")
    report=json.loads(data)
    require(report["success"] is True and report["run_id"]==rid and report["base"]==spec["base"] and
            report["machine_shape"]==card and len(report["device"])==1 and
            machine["accelerator"]==gpu_family(report["device"][0]),"device mismatch")
    start,end=instant(report["started_utc"]),instant(report["finished_utc"])
    require(launch_order(receipt,start) and start<=end<=instant(receipt["recovered_utc"]) and
            abs((end-start).total_seconds()-report["elapsed_s"])<2 and
            0<report["elapsed_s"]<plan["timeout_seconds"],"duration")
    out=report["outputs"]
    if plan.get("reuse"):
        supplier=read(RECORDS/plan["reuse"]/"submission.json")
        require(receipt["runtime_id"]==supplier["runtime_id"] and out.get("reused_from")==plan["reuse"]
                and out["wheels"]==spec["reuse"]["wheels"] and out["zlib_ng"]==spec["reuse"]["zlib_ng"],
                "cached input identity")
    require(out["installed"]==spec["packages"] and out["lane_sha256"]==request["lane_sha256"] and
            out["zlib_ng"]["source_sha256"]=="f9c65aa9c852eb8255b636fd9f07ce1c406f061ec19a2e7d508b318ca0c907d1"
            and out["source_libz_sha256"]==spec["media_index"]["files"]["libz.so.1"]
            and out["different_build"]==(out["source_libz_sha256"]!=out["zlib_ng"]["library_sha256"])
            and out["media_sha256"]==spec["media_sha256"],"environment or input identity")
    require(out["devices"][0]["name"]==report["device"][0] and
            out["fallback"]==(card!=gpu_family(report["device"][0])) and out["exit"]=={"0":0}
            and out["lanes"]==[[n]] and len(out["staged"])==1 and
            out["prepare_s"]>0 and report["checkout_s"]>0,"execution")
    row=out["staged"][0]
    stage=files[f"stage-{n:04d}.json"]
    require(row["number"]==n and row["previous_frames"]==request["prior_frames"] and
            row["archive"]["name"]==request["name"] and row["archive"]["sha256"]==receipt["archive_sha256"] and
            row["archive"]["bytes"]==receipt["archive_bytes"] and sha(stage)==row["receipt_sha256"] and
            sha(files["pins.json"])==out["pins_sha256"],"output receipt")
    predecessor=RECORDS/prior
    require(files["pins.json"]==(predecessor/"pins.json").read_bytes(),"changed model pins")
    job=json.loads(stage)
    require(job["continued_from"]==read(predecessor/f"stage-{n:04d}.json")["archive"]["sha256"]
            and job["archive"]==row["archive"] and job["loaded"]==job["total"]>0 and
            start<=instant(job["started"])<=instant(job["ended"])<=instant(job["sealed_utc"])<=end,
            "resume or time mismatch")
    for b in [source,packed(receipt),log,data,*files.values()]:
        safe(b)
        require(not re.search(rb"(?i)connectioninfo|[?&](?:x-amz-signature|x-goog-signature|token)=",b),
                "review private connection data")
    return spec,report

def captured(rid):
    require(ID.fullmatch(rid),"execution ID")
    path=make.WORK/rid
    dest=RECORDS/rid
    remote=WORK/rid/"remote"
    receipt=read(path/"receipt.json")
    src=(path/"source.py").read_bytes()
    log=(remote/"worker.log").read_bytes()
    data=(remote/"result.json").read_bytes()
    n=receipt["request"]["number"]
    files={k:(remote/k).read_bytes() for k in ("pins.json",f"stage-{n:04d}.json")}
    spec,result=validate(rid,src,receipt,log,data,files)
    row=json.loads(files[f"stage-{n:04d}.json"])
    archive=remote/row["archive"]["name"]
    stage_archive.inspect(archive,row,json.loads(files["pins.json"]))
    put(dest/"source.py.gz",src,True)
    put(dest/"worker.log.gz",log,True)
    put(dest/"submission.json",packed(receipt))
    put(dest/"result.json",data)
    put(dest/"outcome.json",packed(dict(scheduler="exited",bytes=len(data),sha256=sha(data))))
    for name,b in files.items():put(dest/name,b)
    stage_archive.process(rid,n,offline=True,record=True)
    return result

def submissions(only=None):
    if only is not None:require(ID.fullmatch(only),"execution ID")
    paths=[RECORDS/only] if only is not None else sorted(RECORDS.glob("sg021-*"))
    for p in paths:
        req=read(p/"submission.json")
        n=req["request"]["number"]
        files={k:(p/k).read_bytes() for k in ("pins.json",f"stage-{n:04d}.json")}
        data=(p/"result.json").read_bytes()
        log=gzip.decompress((p/"worker.log.gz").read_bytes())
        spec,report=validate(p.name,gzip.decompress((p/"source.py.gz").read_bytes()),req,log,data,files)
        live_checks(p,req)
        if (p/"vm-exit.json").is_file():
            e=read(p/"vm-exit.json")
            require(e["job_id"]==p.name and e["pid"]>0 and e["boot_id_match"] is True
                    and sha(req["command"].encode())==e["command_sha256"] and sha(log)==e["log_sha256"]
                    and sha(e["exit_text"].encode())==e["exit_sha256"]
                    and json.loads(e["exit_text"])=={"returncode":req["exit_code"]}
                    and instant(e["host_observed_utc"])<=instant(e["observed_utc"])<=instant(req["recovered_utc"]),
                    "direct VM exit")
        if (p/"transfer.json").is_file():
            t=read(p/"transfer.json")
            size=len(log)+len(data)+sum(map(len,files.values()))+req["archive_bytes"]
            start,end=instant(t["start_utc"]),instant(t["finish_utc"])
            require(t["run_id"]==p.name and t["number"]==n and t["previous"]==req["request"]["previous"]
                    and sha(data)==t["result_sha256"] and t["files"]==5 and t["recovered_bytes"]==size
                    and t["compressed_bytes"]>0 and re.fullmatch("[0-9a-f]{64}",t["compressed_sha256"])
                    and t["chunks"]>0 and start<=end<=instant(req["recovered_utc"])
                    and (end-start).total_seconds()==t["transfer_s"],"transport receipt")
        require(read(p/"outcome.json")==dict(scheduler="exited",bytes=len(data),sha256=sha(data)) and
                (p/f"archive-{n:04d}.json").exists(),"incomplete Colab record")
        yield p,spec,report

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--capture")
    a=cli.parse_args()
    if a.capture:captured(a.capture)
    for p,spec,result in submissions(a.capture):
        print(p.name,spec["jobs"][0],result["device"],result["outputs"]["counts"])
