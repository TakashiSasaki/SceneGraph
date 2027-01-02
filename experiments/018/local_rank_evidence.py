"""Preserve the K2 local ranking reports, CPU vectors, request logs and replay evidence."""
import argparse
from collections import Counter
from datetime import datetime
import gzip
import json
import re
from pathlib import Path
import tempfile
import zipfile

from archives import file_sha
from capture import ROOT, WORK, RECORDS, read, require, safe, put, sha, packed
from direct import pack
from local_rank import RUNS, ARMS, K2, recipe, script_jobs

REPORTS={"registry.json","observations.jsonl.gz","groups.jsonl.gz","plan.json.gz","vectors.npz","ranks.jsonl.gz"}
LEDGER={"manifest.json","tasks.jsonl","attempts.jsonl","artifacts.jsonl","load.jsonl"}
METHODS={"e5","siglip","fusion","lexical"}


def evidence(name):
    """Restrict the ZIP to receipt files and the exact three artifacts per encoder attempt."""
    report=K2/"reports"/name
    runs=K2/".local/runs"/name
    receipt=read(report/"receipt.json")
    require(receipt["name"]==name and receipt["tasks"]==receipt["attempts"]>0
            and set(receipt["files"])==REPORTS and set(receipt["ledger"])==LEDGER,"wrong rank receipt")
    yield f"reports/{name}/receipt.json",report/"receipt.json"
    for prefix,folder,key in (("reports",report,"files"),("runs",runs,"ledger")):
        for k,h in sorted(receipt[key].items()):
            require(file_sha(folder/k)==h,"rank receipt mismatch "+k)
            yield f"{prefix}/{name}/{k}",folder/k
    for key,a in artifacts(name,(runs/"artifacts.jsonl").read_bytes(),receipt["attempts"]):
        p=runs/key
        require(not p.is_symlink() and p.resolve().is_relative_to(runs.resolve()) and p.stat().st_size==a["size"]
                and file_sha(p)==a["sha256"],"changed encoder raw file")
        yield f"runs/{name}/{key}",p


def artifacts(name,data,count):
    attempts=Counter()
    seen=set()
    for a in map(json.loads,data.splitlines()):
        aid=a["attempt_id"]
        filename={"request":"input.json","response":"output.json","raw":"embeddings.npy"}[a["kind"]]
        key=f"raw/{aid[:2]}/{aid}/{filename}"
        require(re.fullmatch("[0-9a-f]{32}",aid) and a["path"]==key and key not in seen
                and a["run_id"]==name,"invalid raw reference")
        attempts[aid]+=1
        seen.add(key)
        yield key,a
    require(len(attempts)==count and set(attempts.values())=={3},"missing raw data")


def verify_zip(path,receipt):
    """Verify the receipt, reports, ledger and every vector artifact without extracting the ZIP."""
    name=receipt["name"]
    require(re.fullmatch("[a-z0-9-]+",name) and set(receipt["files"])==REPORTS
            and set(receipt["ledger"])==LEDGER and receipt["tasks"]==receipt["attempts"]>0,
            "wrong rank receipt")
    with zipfile.ZipFile(path) as z:
        names=set(z.namelist())
        require(len(names)==len(z.infolist()),"duplicate member")
        key=f"reports/{name}/receipt.json"
        require(key in names and json.loads(z.read(key))==receipt,"wrong archived receipt")
        names.remove(key)
        for root,k in (("reports","files"),("runs","ledger")):
            for leaf,digest in receipt[k].items():
                key=f"{root}/{name}/{leaf}"
                require(key in names and sha(z.read(key))==digest,"changed report or ledger")
                names.remove(key)
        log=z.read(f"runs/{name}/artifacts.jsonl")
        for leaf,a in artifacts(name,log,receipt["attempts"]):
            key=f"runs/{name}/{leaf}"
            require(key in names and z.getinfo(key).file_size==a["size"] and sha(z.read(key))==a["sha256"],
                    "changed encoder raw file")
            names.remove(key)
        require(not names,"unexpected archive member")
        return len(z.infolist())


def archive(name,dest):
    files=dict(evidence(name))
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=dest.parent) as d:
            tmp=Path(d)/dest.name
            with zipfile.ZipFile(tmp,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for key,p in sorted(files.items()):
                    if key.endswith((".json",".jsonl")):safe(p.read_bytes())
                    if key.endswith(".gz"):safe(gzip.decompress(p.read_bytes()))
                    z.write(p,key)
            require(not dest.exists(),"existing archive")
            tmp.rename(dest)
    with zipfile.ZipFile(dest) as z:
        require(len(z.namelist())==len(files) and set(z.namelist())==files.keys(),"rank archive members")
        for key,p in files.items():
            require(sha(z.read(key))==file_sha(p),"changed archived file")
    return dict(name=dest.name,bytes=dest.stat().st_size,sha256=file_sha(dest),files=len(files))


def check_ranks(cfg,rows):
    """Check question coverage and time boundaries without treating a returned item as correct."""
    pr=cfg["provenance"]
    by_id={q["query_id"]:q for q in pr["questions"]}
    frames={f["frame_id"]:f for f in pr["frames"].values()}
    todo={(a,q,l) for a in pr["conditions"] for q in by_id for l in ("I2","I4")}
    require(len(todo)==len(rows)>0 and len(by_id)==len(pr["questions"]),"wrong question coverage")
    for row in rows:
        key=row["condition"],row["id"],row["level"]
        require(key in todo,"duplicate or unknown rank")
        todo.remove(key)
        q=by_id[row["id"]]
        require((row["clip"],row["query"],row["at_ms"])==(q["segment"],q["text"],q["at_ms"])
                and set(row["method"])==set(row["orders"])==METHODS,"rank query or methods")
        size=len(row["e5"])
        require(len(row["siglip"])==len(row["fusion"])==size,"missing scores")
        valid=set(range(size))
        for k,m in row["method"].items():
            ids=row["orders"][k]
            require(len(set(ids))==len(ids)==m["returned"] and set(ids)<=valid and
                    (k=="lexical" or len(ids)==size) and m["top"]==(ids[0] if ids else None),"wrong top candidate")
            if ids:
                f=frames[m["frame"]]
                require(f["clip_id"]==row["clip"] and f["t_ms"]==m["t_ms"]<=row["at_ms"],"future result")
    require(not todo,"missing question")


def check(plan,receipt,cfg,data,events,logs):
    n,name=plan["number"],plan["name"]
    parent=read(RECORDS/f"pc-{n-2}"/"closed"/"receipt.json")
    pr=cfg["provenance"]
    expected=sorted(a+s for a in ARMS for s in ("","-global-group","-local"))
    require(cfg["args"]==dict(source=plan["source"],local=plan["local"],conditions=list(ARMS),
                            midpoint=False,require_full=True) and cfg["cpu"] and not cfg["ground_truth"]
            and cfg["split"]=="development" and pr["conditions"]==expected and pr["complete_set"]
            and pr["dataset"]==plan["dataset"] and len(pr["frames"])==pr["catalog_count"]==plan["frames"]
            and len(pr["questions"])==plan["questions"] and parent["config"]==plan["config"]
            and pr["source_pins"][plan["local"]]["predictions.jsonl"]==parent["predictions"],"wrong source")
    require(receipt["name"]==name and receipt["config_sha256"]==sha(pack(cfg))
            and receipt["files"]["ranks.jsonl.gz"]==sha(data) and receipt["tasks"]==receipt["attempts"]>0
            and set(receipt["files"])==REPORTS and set(receipt["ledger"])==LEDGER,"changed ranking")
    rows=[json.loads(r) for r in gzip.decompress(data).splitlines()]
    require(receipt["rows"]==len(rows)==24*plan["questions"],"rank count")
    check_ranks(cfg,rows)
    previous=datetime.fromisoformat(parent["steps"][-1]["end"])
    for i,(e,cmd,log) in enumerate(zip(events,plan["commands"],logs,strict=True)):
        start,end=map(datetime.fromisoformat,[e["started_utc"],e["finished_utc"]])
        require(e["number"]==n+i and e["command"]==" ".join(cmd) and e["script_sha256"]==plan["script_sha256"]
                and e["exit"]==0 and previous<=start<end and e["seconds"]>0
                and abs((end-start).total_seconds()-e["seconds"])<1 and sha(log)==e["log_sha256"],
                "unconfirmed rank command")
        if i==0:
            require(start<=datetime.fromisoformat(receipt["utc"])<=end and
                    log.strip().endswith(f'completed {name} {len(rows)} {receipt["tasks"]}'.encode()),"rank build")
        else:
            parts=len(expected)*len({(x["segment"],x["at_ms"]) for x in pr["questions"]})
            require(log.strip().endswith(f"verified {name} {parts} {len(rows)}".encode()),"rank replay")
        previous=end


def put_ranks(path, blob):
    """Scan the JSON, not arbitrary deflate bytes. Match the original metadata-free gzip."""
    data=gzip.decompress(blob)
    safe(data)
    require(gzip.compress(data,compresslevel=9,mtime=0)==blob,"different rank gzip encoding")
    if path.exists():
        require(path.read_bytes()==blob,"immutable rank artifact")
        return
    with path.open("xb") as f:f.write(blob)


def capture(n):
    plan=recipe(n,script_jobs())
    src=WORK/f"pc-{n}"
    dest=RECORDS/src.name
    name=plan["name"]
    report=K2/"reports"/name
    raw=(src/"events.jsonl").read_bytes()
    events=list(map(json.loads,raw.splitlines()))
    logs=[(src/f"{i}.log").read_bytes() for i in (n,n+1)]
    registry=(report/"registry.json").read_bytes()
    receipt=read(report/"receipt.json")
    ranks=(report/"ranks.jsonl.gz").read_bytes()
    check(plan,receipt,json.loads(registry),ranks,events,logs)
    item=archive(name,src/(name+".zip"))
    put(dest/"events.jsonl",raw)
    for e,b in zip(events,logs):put(dest/(str(e["number"])+".log.gz"),b,True)
    put(dest/"registry.json.gz",registry,True)
    put_ranks(dest/"ranks.jsonl.gz",ranks)
    put(dest/"receipt.json",packed(dict(plan=plan,archive=item,events_sha256=sha(raw),ranking=receipt)))
    print(item)


def collect(q):
    for n in RUNS:
        rid=f"pc-{n}"
        dest=RECORDS/rid
        path=dest/"receipt.json"
        if not path.exists():continue
        r=read(path)
        plan=recipe(n,q)
        a=r["archive"]
        reg=gzip.decompress((dest/"registry.json.gz").read_bytes())
        raw=(dest/"events.jsonl").read_bytes()
        require(r["plan"]==plan and sha(raw)==r["events_sha256"] and
                r["ranking"]["files"]["registry.json"]==sha(reg) and a["name"]==plan["name"]+".zip"
                and a["bytes"]>0 and a["files"]==len(REPORTS)+1+len(LEDGER)+3*r["ranking"]["attempts"]
                and re.fullmatch("[0-9a-f]{64}",a["sha256"]),"changed ranking metadata")
        events=list(map(json.loads,raw.splitlines()))
        logs=[gzip.decompress((dest/f"{i}.log.gz").read_bytes()) for i in (n,n+1)]
        check(plan,r["ranking"],json.loads(reg),(dest/"ranks.jsonl.gz").read_bytes(),events,logs)
        for e in events:yield e["number"],rid,e["seconds"],path


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("number",type=int,choices=RUNS)
    cli.add_argument("--capture",action="store_true")
    opt=cli.parse_args()
    if opt.capture:capture(opt.number)
    jobs=list(collect(script_jobs()))
    require({opt.number,opt.number+1}<={x[0] for x in jobs},"no verified search evidence")
    print("verified",opt.number,opt.number+1)
