"""Audit the four EgoViz search jobs using the version-pinned TUM scoring logic from 017."""
import argparse
from datetime import datetime
import gzip
import json
from pathlib import Path
import shutil

from archives import fetch,RELEASES,tag
from capture import HERE,RECORDS,WORK,packed,put,read,require,sha
from prepare import PREV,exact
from pc_archive import FULL,script_jobs

def inspector():
    path=PREV/"inspect_tum.py"
    data=path.read_bytes()
    require(sha(data)=="68c272194fb0faaa1ba9c98c8265a6177fb40f8f693d96d0d27d5126076aee61",
            "inspect_tum.py differs from the audited version")
    source=data.decode().split("def main():")[0]
    source=source.replace("tum-all-v1","ego-all-v1").replace("tum-all-vlm-v1","ego-all-vlm-v1")
    # Keep the reciprocal rank constant (60 + position) intact.
    for old,new in [
        ("from verify import HERE, read, sha, verify, check",""),
        ('    check(verify(folder)=="verified","rank not verified")','    check_run(folder,script_jobs())'),
        ("queries/tum.jsonl","queries/ego.jsonl"),("tum-k2-v1","ego-k2-v1"),
        ("len(rows)==60","len(rows)==80"),('[10]*6,"60 questions"','[10]*8,"80 questions"'),
        ('t["questions"]==60','t["questions"]==80'),('r["n"]==60','r["n"]==80'),
        ("len(keys)==12000","len(keys)==16000"),("len(keys)==1920","len(keys)==2560"),
        ("len(pools)==96","len(pools)==128")]:
        source=exact(source,old,new)
    scope=dict(HERE=HERE,read=read,sha=sha,check=require,check_run=check_run,script_jobs=script_jobs)
    exec(compile(source,"017-inspect-ego","exec"),scope)
    return scope

def check_run(path,q):
    res=read(path/"result.json")
    end=read(path/"outcome.json")
    submission=read(path/"submission.json")
    spec=submission["spec"]
    pc=read(FULL/"receipt.json")
    out=res["outputs"]
    require(res["success"] and end["scheduler"]=="COMPLETE" and end["sha256"]==sha((path/"result.json").read_bytes())
            and path.name==res["run_id"]==spec["run_id"] and spec["machine_shape"]=="None" and
            res["device"]=="cpu" and spec["stage"]=="rank-ego" and spec["dataset"]=="ego" and
            submission["saved"]["enable_gpu"] is False and submission["input_count"]==1 and
            spec["receipt_sha256"]==sha((FULL/"receipt.json").read_bytes()),"unconfirmed ranking")
    require(set(spec["closed"])=={"archive","config","prior_files","prior_index_sha256","files",
                                   "prediction_sha256","detector_zip"}
            and all(pc[k]==v for k,v in spec["closed"].items())
            and out["restoration"]==dict(delta_sha256=pc["archive"]["sha256"],
                  **{k:pc[k] for k in ("config","detector_zip","prior_files","files","prediction_sha256")})
            and out["media_sha256"]==spec["media_sha256"] and out["frames"]==915 and
            "REPLAY 915" in out["decode_log"] and out["encoder_files"]==15,"wrong source for ranking")
    idx=out["index"]
    rank=out["rank"]
    require((idx["images"],idx["partitions"],idx["rows"])==(915,448,16000) and rank["rows"]==2560 and
            rank["tasks"]==rank["attempts"]>0 and set(out["files"])=={"rank.zip","evidence.zip","index.zip"},
            "wrong index or rank totals")
    require([r["number"] for r in out["phases"]]==list(range(478,482)),"unregistered phases")
    for r in out["phases"]:
        j=q[r["number"]]
        require(r["command"]==j["command"] and r["exit"]==0 and r["seconds"]>0 and
                sha((HERE.parents[1]/j["script"]).read_bytes())==j["script_sha256"] and
                datetime.fromisoformat(r["started"])<=datetime.fromisoformat(r["finished"]),"bad job receipt")
    return out

def products(scope,index,ranks,summary):
    require(len(index)==len({tuple(x[k] for k in ("condition","level","sample","query_id")) for x in index})
            ==16000 and len(ranks)==len({tuple(x[k] for k in ("condition","level","query_id")) for x in ranks})
            ==2560,"duplicate or missing answers")
    require(set(scope["questions"]())=={r["query_id"] for r in index}=={r["query_id"] for r in ranks},
            "unidentified question")
    merged=scope["summarize"](index,ranks)
    require(all(summary[k]==v for k,v in merged.items()),"wrong summary")
    result=scope["tables"](index,ranks)
    result["rank-summary.json"]=packed(summary)
    for name,rows in [("index",index),("ranks",ranks)]:
        result[name+".jsonl.gz"]=b"".join(scope["packed"](x)+b"\n" for x in rows)
    return result

def collect(path,q):
    out=check_run(path,q)
    dest=path/"verified.json"
    if not dest.exists():return []
    meta=read(dest)
    rows=[list(map(json.loads,gzip.decompress((path/(name+".jsonl.gz")).read_bytes()).splitlines()))
          for name in ("index","ranks")]
    summary=read(path/"rank-summary.json")
    require(summary["encoder"]["batches"]==out["rank"]["attempts"],"wrong batch count")
    blobs=products(inspector(),*rows,summary)
    require(meta==dict(files=out["files"],products={k:sha(v) for k,v in blobs.items()}),"wrong result links")
    for k,v in blobs.items():
        if not k.endswith(".gz"):require((path/k).read_bytes()==v,"changed rank audit")
    return [(r["number"],path.name,r["seconds"],dest) for r in out["phases"]]

def run(rid,cache=None,record=False,offline=False):
    release=tag(rid)
    path=RECORDS/rid
    out=check_run(path,script_jobs())
    folder=cache or WORK/rid/"remote"
    folder.mkdir(exist_ok=True,parents=True)
    for name,info in out["files"].items():
        dst=folder/name
        if not dst.is_file():require(shutil.disk_usage(folder).free>info["size"]+5*2**30,"disk reserve")
        fetch(f"{RELEASES}/{release}/{name}",dst,info["size"],info["sha256"],offline)
    scope=inspector()
    result=scope["inspect"](folder,path)
    files=products(scope,**result)
    files["verified.json"]=packed(dict(files=out["files"],products={k:sha(v) for k,v in files.items()}))
    for name,data in files.items():
        dest=path/name
        if record:put(dest,data,name.endswith(".gz"))
        stored=dest.read_bytes()
        require((gzip.decompress(stored) if name.endswith(".gz") else stored)==data,"different ranking "+name)
    print(len(result["index"]),"index rows",len(result["ranks"]),"rank rows",out["rank"]["attempts"],"batches")

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run_id")
    cli.add_argument("--cache",type=Path)
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--record",action="store_true")
    args=cli.parse_args()
    run(args.run_id,args.cache,args.record,args.offline)
