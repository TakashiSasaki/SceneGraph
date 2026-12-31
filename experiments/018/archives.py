"""List, download, inspect or install a single verified DINO partition. Python 3.12, no GPU."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tempfile
import zipfile

from capture import RECORDS, WORK, ROOT, put, read, require, sha, packed
sys.path.insert(0,str(ROOT/"reproduce"))
from restore import BASE as RELEASES, fetch

def tag(run):
    require(re.fullmatch("sg(?:018|021)-[a-z0-9-]+",run),"bad batch identifier")
    return "evidence-"+run.removeprefix("sg")

def file_sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def jobs(rid):
    tag(rid)
    path=RECORDS/rid
    if not (path/"result.json").is_file():return []
    r=read(path/"result.json")
    require(r["run_id"]==rid and file_sha(path/"result.json")==read(path/"outcome.json")["sha256"],
            "batch receipt mismatch")
    return r["outputs"].get("parts",[]) if r["success"] else []

def pin(rid,number):
    row,=[a for a in jobs(rid) if a["number"]==number]
    dest=RECORDS/rid/f"job-{number:04d}.json"
    if not dest.exists():
        raw=WORK/rid/"remote"/dest.name
        obj=read(raw)
        data=packed(obj)
        require(sha(data)==row["receipt_sha256"],"wrong receipt")
        put(dest,data)
    entry=read(dest)
    require(file_sha(dest)==row["receipt_sha256"] and entry["number"]==number,"bad receipt")
    return row,entry

def valid_name(name):
    p=PurePosixPath(name)
    require(p.as_posix()==name and not p.is_absolute() and ".." not in p.parts and
            re.fullmatch(r"[A-Za-z0-9_./-]+",name),"invalid archive entry")
    return p

def inspect(path,row,entry):
    a=row["archive"]
    require(path.name==a["name"] and path.stat().st_size==a["bytes"] and file_sha(path)==a["sha256"],
            "wrong DINO archive")
    audit=entry["audit"]
    require(audit["deep"] and audit["run"]==path.stem and entry["archive"]==a,"not a verified partition")
    with zipfile.ZipFile(path) as z:
        files=z.namelist()
        require(len(files)==len(set(x.casefold() for x in files)),"duplicate file")
        for name in files:
            valid_name(name)
        manifest=json.loads(z.read("manifest.json"))
        require(manifest["config_sha256"]==audit["config"] and manifest["run_id"]==path.stem and
                not manifest["config"]["cacheable"] and manifest["config"]["dataset"]==entry["args"][0],
                "run configuration")
        require(json.loads(z.read("summary.json"))==entry["summary"],"wrong summary")
        require(sha(z.read("predictions.jsonl"))==audit["predictions"],"wrong predictions")
        code={"recipe/"+k:v for k,v in manifest["config"]["code"].items()}
        for p,h in code.items():
            require(sha(z.read(p))==h,"recipe mismatch "+p)
        raw={}
        with z.open("artifacts.jsonl") as f:
            for line in f:
                item=json.loads(line)
                name=item["path"]
                require(name not in raw and re.fullmatch(
                    r"raw/[a-f0-9]{2}/[a-f0-9]{32}/(?:input\.json|output\.json|raw\.npz)",name),
                    "unexpected raw file")
                raw[name]=(item["size"],item["sha256"])
        root_files=set(files)-raw.keys()-code.keys()
        require(root_files<={"manifest.json","checks.jsonl","tasks.jsonl","model.jsonl","sources.jsonl",
                "predictions.jsonl","gpu.jsonl","summary.json","attempts.jsonl","artifacts.jsonl",
                "record_status.json"},"unexpected top-level fields "+str(sorted(root_files)))
        require(sum(k.endswith(".npz") for k in raw)>=audit.get("arrays",0),"missing arrays")
        sig=re.compile(rb"(?i)(?:\\users\\|/kaggle/input/|/root/\.kaggle|x-goog-signature=|x-amz-signature=|authorization:\s*bearer|gh[pousr]_[0-9a-z]{28}|kaggle_(?:key|api_token)=|github_pat_|api\.kaggle\.com)")
        for name in root_files:
            with z.open(name) as f:
                for line in f:require(not sig.search(line),"private environment in "+name)
        for name,(n,h) in raw.items():
            data=z.read(name)
            require(len(data)==n and sha(data)==h,"artifact checksum "+name)
            if not name.endswith(".npz"):require(not sig.search(data),"check artifact "+name)
        require(len(raw)+len(code)+len(root_files)==len(files),"entry count")
    return dict(number=row["number"],archive=a,files=len(files),artifacts=len(raw),
                npz=sum(name.endswith(".npz") for name in raw),predictions=audit["predictions"])

def attempt_table(artifacts,attempts):
    pins={}
    for line in artifacts:
        a=json.loads(line)
        if a["task_id"].startswith("D/") and a["kind"] in ("request","raw"):
            pins[a["attempt_id"],a["kind"]]=a["sha256"]
    data=["task\tattempt\tnumber\toutcome\tend_utc\tseconds\trequest_sha256\tarray_sha256"]
    for line in attempts:
        a=json.loads(line)
        if a["event"]!="end" or not a["task_id"].startswith("D/"):continue
        i=a["attempt_id"]
        data.append("\t".join(map(str,[a["task_id"],i,a["attempt_no"],a["outcome"],a["utc"],
                    a["duration_s"],pins[i,"request"],pins.get((i,"raw"),"-")])))
    return ("\n".join(data)+"\n").encode()

def timing(path,dest):
    with zipfile.ZipFile(path) as z,z.open("artifacts.jsonl") as a,z.open("attempts.jsonl") as b:
        put(dest,attempt_table(a,b),True)

def install(p):
    parent=ROOT/"experiments/016/frame_dino/runs"
    dest=parent/p.stem
    require(not dest.exists() and dest.resolve()==dest,"new destination required")
    parent.mkdir(exist_ok=True,parents=True)
    with zipfile.ZipFile(p) as z:
        require(shutil.disk_usage(parent).free>sum(x.file_size for x in z.infolist())+5*2**30,"disk reserve")
        with tempfile.TemporaryDirectory(dir=parent,prefix="install-") as tmp:
            wd=Path(tmp).resolve()
            require(wd.parent==parent,"wrong destination")
            for name in z.namelist():
                out=wd/"payload"/valid_name(name)
                require(out.resolve()==out and not out.exists(),"bad path")
                out.parent.mkdir(exist_ok=True,parents=True)
                with z.open(name) as src,out.open("xb") as f:shutil.copyfileobj(src,f)
            require(not dest.exists(),"existing run")
            (wd/"payload").rename(dest)
    print("installed",dest.relative_to(ROOT))

def process(rid,n,cache=None,offline=False,install_run=False,record=False):
    row,entry=pin(rid,n)
    a=row["archive"]
    require(re.fullmatch(r"fd-v1-(?:tum|ego)-[a-z0-9_]+-(?:rest|equal|shuffle)\.zip",a["name"]),
            "unexpected archive name")
    path=(cache or WORK/rid/"remote")/a["name"]
    if not offline and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        require(shutil.disk_usage(path.parent).free>a["bytes"]+5*2**30,"disk reserve")
    fetch(f"{RELEASES}/{tag(rid)}/{a['name']}",path,a["bytes"],a["sha256"],offline)
    result=inspect(path,row,entry)
    if record:
        timing(path,RECORDS/rid/f"times-{n:04d}.tsv.gz")
        put(RECORDS/rid/f"archive-{n:04d}.json",packed(result))
    print(n,a["name"],result["files"],"files",result["npz"],"arrays",a["sha256"])
    if install_run:install(path)
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number",type=int,nargs="*")
    parser.add_argument("--cache",type=Path)
    parser.add_argument("--offline",action="store_true")
    parser.add_argument("--install",action="store_true")
    parser.add_argument("--record",action="store_true",help="maintainer: save a verified inspection summary")
    args=parser.parse_args()
    runs={r["number"]:(p.name,r["archive"]) for p in sorted(RECORDS.glob("sg018-*"))
          for r in jobs(p.name) if r.get("archive",{}).get("name","").startswith("fd-v1-")}
    if not args.number:
        for n,(rid,a) in sorted(runs.items()):
            print(n,a["name"],a["bytes"],a["sha256"],tag(rid))
    for n in args.number:
        process(runs[n][0],n,args.cache,args.offline,args.install,args.record)
