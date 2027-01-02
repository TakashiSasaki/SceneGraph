"""Retrieve and verify a staged R1 recording. Partial and final archives are distinct."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import re
import shutil
import zipfile

import archives
from capture import RECORDS, ROOT, WORK, read, put, packed, require, sha
from direct import repeat, pack

NAME=re.compile(r"fs-v1-(?:tum|ego)-[a-z0-9_]+-(?:k2|shuffle|equal|rest)-[QG]\.zip")
RAW=re.compile(r"raw/[0-9a-f]{2}/[0-9a-f]{32}/(?:input\.json|output\.json|crop\.json|response\.bin)")
SERVER=re.compile(r"servers/([QG]-[0-9a-f]{12})/(start.json|ready.json|props.json|server.log|stop.json)")
SENSITIVE=re.compile(rb"(?i)(?:\\users\\|/kaggle/input/|/root/\.kaggle|x-goog-signature=|x-amz-signature=|authorization:\s*bearer|gh[pousr]_[0-9a-z]{28}|kaggle_(?:key|api_token)=|github_pat_|api\.kaggle\.com)")
ROOT_FILES={"artifacts.jsonl","attempts.jsonl","checks.jsonl","completed.jsonl","conditions.jsonl",
            "gpu.jsonl","intake.jsonl","manifest.json","predictions.jsonl","record_status.json",
            "requests.jsonl","sources.jsonl","summary.json","tasks.jsonl"}

def jobs(rid):
    archives.tag(rid)
    path=RECORDS/rid
    if not (path/"result.json").exists():return []
    res=read(path/"result.json")
    require(res["run_id"]==rid and archives.file_sha(path/"result.json")==read(path/"outcome.json")["sha256"],
            "wrong staged result")
    return res["outputs"].get("staged",[]) if res["success"] else []

def receipt(rid,name,expected):
    p=RECORDS/rid/name
    if not p.exists():
        data=packed(read(WORK/rid/"remote"/name))
        require(sha(data)==expected,"receipt hash "+name)
        put(p,data)
    require(archives.file_sha(p)==expected,"receipt changed "+name)
    return read(p)

def pin(rid,n):
    row,=[j for j in jobs(rid) if j["number"]==n]
    j=receipt(rid,f"stage-{n:04d}.json",row["receipt_sha256"])
    pins=receipt(rid,"pins.json",read(RECORDS/rid/"result.json")["outputs"]["pins_sha256"])
    require(j["number"]==n and j["archive"]==row["archive"] and j["run_exit"]==j["verify_exit"]==0,
            "failed stage job")
    return row,j,pins

def rows(z,name):
    with z.open(name+".jsonl") as f:
        for line in f:yield json.loads(line)

def private_check(raw,name):
    require(not SENSITIVE.search(raw),"review private path or credential in "+name)

def timing(z,tasks):
    records=[]
    for a in rows(z,"attempts"):
        if a["event"]!="end":continue
        tid=a["task_id"]
        t=tasks[tid]
        p=a["log_ref"]+"/"
        request=json.loads(z.read(p+"input.json"))
        if "operator" in request:continue
        out=json.loads(z.read(p+"output.json"))
        r=out["result"] or {}
        require(a["outcome"]==out["outcome"] and a["request_sha256"]==out["request_sha256"]==
                sha(pack([t["config_sha256"],request])),"attempt identity")
        require(request["settings"]==dict(temperature=0,seed=20261208,max_tokens=4096,
                    cache_prompt=False,repeat_penalty=1.0),"different decoding settings")
        reasons,ms,pred_ms,toks,prompt,period="-",None,None,None,None,0
        if "response_sha256" in r:
            raw=z.read(p+"response.bin")
            require(sha(raw)==r["response_sha256"],"altered HTTP payload")
            reasons=r.get("finish_reason","-")
            toks=(r.get("usage") or {}).get("completion_tokens")
            prompt=(r.get("usage") or {}).get("prompt_tokens")
            if toks==4096:period=repeat(r.get("text") or "")
            if reasons!="-":
                timings=json.loads(raw).get("timings",{})
                ms=timings.get("prompt_ms")
                pred_ms=timings.get("predicted_ms")
        records.append(dict(attempt=a["attempt_id"],task=tid,frame=t["unit_id"],stage=t["stage"],
                            model=request["model"],number=a["attempt_no"],end_utc=a["utc"],
                            outcome=a["outcome"],finish=reasons,duration_s=a["duration_s"],http_s=r.get("seconds"),
                            prompt_tokens=prompt,generated_tokens=toks,prompt_ms=ms,predicted_ms=pred_ms,
                            repeat_period_at_limit=period,server=r.get("server","-"),request_sha256=a["request_sha256"],
                            response_sha256=r.get("response_sha256","-")))
    require(records and len({v["attempt"] for v in records})==len(records),"unidentified attempts")
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=records[0].keys(),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(records)
    return buf.getvalue().encode(),records

def inspect(path,j,pins):
    a=j["archive"]
    require(NAME.fullmatch(a["name"]) and a["name"]==path.name and path.stat().st_size==a["bytes"]
            and archives.file_sha(path)==a["sha256"],"wrong staged archive")
    audit=j["audit"]
    with zipfile.ZipFile(path) as z:
        files=z.namelist()
        require(len(files)==len(set(n.casefold() for n in files)),"duplicate path")
        for n in files:archives.valid_name(n)
        man=json.loads(z.read("manifest.json"))
        cfg=man["config"]
        require(man["config_sha256"]==sha(pack(cfg)) and man["run_id"]==path.stem==audit["run"]
                and man["program"]=="staged" and not cfg["mock"] and cfg["weights"]==pins,
                "staged configuration")
        require([cfg[k] for k in ("dataset","clip_id","selection","model")]==j["args"] and
                cfg["source_order_sha256"]==audit["order"]==j["order"]==sha(pack([v["id"] for v in cfg["sources"]]))
                and not cfg["inference_cache"] and not cfg["tracking"] and len(cfg["sources"])==j["frames"],
                "not the registered selection")
        code={"recipe/"+k:v for k,v in cfg["code"].items()}
        for name,h in code.items():
            require(sha(z.read(name))==h and re.fullmatch(r"recipe/[a-z0-9_]+\.py",name),"recipe "+name)
        raw={}
        for art in rows(z,"artifacts"):
            f=art["path"]
            require(RAW.fullmatch(f) and f not in raw and f.split("/")[2]==art["attempt_id"],"artifact path")
            raw[f]=(art["size"],art["sha256"])
        servers={k for k in files if SERVER.fullmatch(k)}
        require(set(files)==ROOT_FILES|raw.keys()|code.keys()|servers,"unrecognized staged files")
        for name in ROOT_FILES|servers:
            with z.open(name) as f:
                for line in f:private_check(line,name)
        for name,(size,h) in raw.items():
            data=z.read(name)
            require(len(data)==size and sha(data)==h,"altered artifact "+name)
            private_check(data,name)
        folder=j["server_folder"]
        prefix="servers/"+folder+"/"
        require(json.loads(z.read(prefix+"ready.json"))==j["startup"],"server startup")
        log=z.read(prefix+"server.log")
        loaded,total=re.findall(rb"offloaded\s+(\d+)/(\d+)\s+layers",log)[-1]
        require(b"CUDA" in log and int(loaded)==j["loaded"]==int(total)==j["total"]>0,"incomplete offload")
        tasks={t["task_id"]:t for t in rows(z,"tasks")}
        require(len(tasks)==audit["tasks_total"] and all(t["config_sha256"]==man["config_sha256"]
                and not t.get("cacheable") and t["state"]!="reused" for t in tasks.values()),"task count or reuse")
        preds=z.read("predictions.jsonl")
        p=[json.loads(l) for l in preds.splitlines()]
        require(len(p)==len({x["task_id"] for x in p})==audit["records"] and
                Counter(x["outcome"] for x in p)==audit["outcomes"] and
                json.loads(z.read("record_status.json"))["exported_records"]==len(p),"predictions")
        sources={s["id"]:s for s in cfg["sources"]}
        for v in p:
            t=tasks[v["task_id"]]
            response=json.loads(z.read(v["source_ref"]))
            require(t["state"]=="finished" and t["outcome"]==response["outcome"]==v["outcome"] and
                    t["request_sha256"]==response["request_sha256"] and
                    v["sha256"]==sources[v["id"]]["sha256"] and v["condition"] in cfg["conditions"],
                    "bad prediction link")
            for k in ("nodes","edges"):
                require(v[k]==((response["result"] or {}).get(k,[]) if v["outcome"]=="ok" else []),
                        "wrong record graph")
        times,calls=timing(z,tasks)
        new=[c for c in calls if c["server"]==folder]
        summary=dict(number=j["number"],archive=a,config=man["config_sha256"],files=len(files),
                     artifacts=len(raw),predictions=sha(preds),calls_sha256=sha(times),calls=len(calls),
                     http_in_last_server=len(new),at_limit=sum(c["generated_tokens"]==4096 for c in calls),
                     periodic=sum(bool(c["repeat_period_at_limit"]) for c in calls),
                     servers=len({SERVER.fullmatch(s)[1] for s in servers}))
    return summary,preds,times

def context_evidence(path,times):
    """Pin actual HTTP failures and slot sizes without republishing response text."""
    slots={}
    errors={}
    with zipfile.ZipFile(path) as z:
        for k in z.namelist():
            if not (SERVER.fullmatch(k) and k.endswith("/props.json")):continue
            props=json.loads(z.read(k))
            slots[k.split("/")[1]]=props["default_generation_settings"]["n_ctx"]
            require(props["total_slots"]==1 and slots[k.split("/")[1]]==8192,"changed slot configuration")
        require(slots,"missing context sizes")
        for r in csv.DictReader(io.StringIO(times.decode()),delimiter="\t"):
            if r["outcome"]!="http_error":continue
            key=r["attempt"]
            require(re.fullmatch("[0-9a-f]{32}",key),"bad attempt id")
            prefix="raw/"+key[:2]+"/"+key+"/"
            data=json.loads(z.read(prefix+"output.json"))["result"] or {}
            error={}
            if r["response_sha256"]!="-":
                raw=z.read(prefix+"response.bin")
                require(sha(raw)==r["response_sha256"],"bad HTTP reference")
                try:error=json.loads(raw).get("error",{})
                except (ValueError,AttributeError):pass
                if not isinstance(error,dict):error={}
            fields={k:error[k] for k in ("n_ctx","n_prompt_tokens") if type(error.get(k)) is int}
            errors[key]=dict(status=data.get("http_status"),response=r["response_sha256"],**fields)
    return dict(slots=slots,http_errors=errors)

DEFAULT_RESERVE_MIB=5120


def check_space(folder,sizes,reserve_mib):
    """Budget a 4 KiB allowance per file in addition to the selected free margin."""
    require(type(reserve_mib) is int and reserve_mib>=0,"invalid disk reserve")
    required=reserve_mib*2**20
    for size in sizes:
        require(type(size) is int and size>=0,"invalid size")
        required+=size+4096
    free=shutil.disk_usage(folder).free
    require(free>=required,f"disk reserve: need {required} bytes including margin, have {free}")


def process(rid,n,cache=None,offline=False,record=False,*,reserve_mib=DEFAULT_RESERVE_MIB):
    require(type(reserve_mib) is int and reserve_mib>=0,"invalid disk reserve")
    row,j,pins=pin(rid,n)
    a=j["archive"]
    require(NAME.fullmatch(a["name"]),"bad staged filename")
    dest=cache or WORK/rid/"remote"
    p=dest/a["name"]
    if not offline and not p.exists():
        dest.mkdir(exist_ok=True,parents=True)
        check_space(dest,[a["bytes"]],reserve_mib)
    archives.fetch(f"{archives.RELEASES}/{archives.tag(rid)}/{a['name']}",p,a["bytes"],a["sha256"],offline)
    summary,preds,times=inspect(p,j,pins)
    for name,data in [(f"graphs-{n:04d}.jsonl.gz",preds),(f"calls-{n:04d}.tsv.gz",times),
                      (f"context-{n:04d}.json",packed(context_evidence(p,times))),
                      (f"archive-{n:04d}.json",packed(summary))]:
        f=RECORDS/rid/name
        if record:put(f,data,f.suffix==".gz")
        if f.exists():
            require((gzip.decompress(f.read_bytes()) if f.suffix==".gz" else f.read_bytes())==data,
                    "public record differs "+name)
    print(n,p.name,summary["calls"],"calls",j["audit"]["records"],"records",a["sha256"])
    return p

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("number",type=int,nargs="*")
    cli.add_argument("--run",help="choose a batch explicitly when there are continuations")
    cli.add_argument("--cache",type=Path)
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--record",action="store_true")
    cli.add_argument("--reserve-mib",type=int,default=DEFAULT_RESERVE_MIB,help="free margin after each new ZIP download, in MiB (default 5120)")
    a=cli.parse_args()
    candidates=[(r["number"],p.name,r) for prefix in ("sg018-","sg021-") for p in sorted(RECORDS.glob(prefix+"*"))
                if not a.run or a.run==p.name for r in jobs(p.name)]
    if not a.number:
        for n,rid,r in sorted(candidates):
            z=r["archive"]
            print(n,rid,r["records"],r["all_complete"],z["bytes"],z["sha256"],z["name"])
    for n in a.number:
        rid,=[k for i,k,r in candidates if i==n and (a.run or r["all_complete"])]
        process(rid,n,a.cache,a.offline,a.record,reserve_mib=a.reserve_mib)
