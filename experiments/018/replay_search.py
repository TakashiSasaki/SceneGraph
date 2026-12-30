"""CPU-only search replay from tracked graph JSON. Never opens a movie, weight file or model server."""
import argparse
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import re
import sys
import zipfile

from capture import RECORDS,ROOT,read,put,require,sha

EXP=ROOT/"experiments/016"
REPORT=EXP/"frame_mix/reports"
BOX="ego_7115c084e3af"
ARMS=("R2-D","R2-geo")
sys.path.insert(0,str(EXP/"frame_one"))
os.environ["CUDA_VISIBLE_DEVICES"]=""
import assess

def control_snapshot(archive):
    proof=read(REPORT/"control/D/proof.json")
    with zipfile.ZipFile(archive) as z:
        index={k:h for k,h,_ in json.loads(z.read("index.json"))}
        for name,item in proof["source"].items():
            h=item["predictions.jsonl"]
            require(name in {"box-k2-v1","box-gap-v1"} and
                    index[f"experiments/016/runs/{name}/predictions.jsonl"]==h,"different box snapshot")
            data=z.read("sha256/"+h)
            require(sha(data)==h,"different archived graph")
            put(RECORDS/"graphs/ego"/(name+".jsonl.gz"),data,True)

def graphs(ds,name,expected):
    require(re.fullmatch("[a-z0-9_-]+",name),"unsafe graph name")
    p=RECORDS/"graphs"/ds/(name+".jsonl.gz")
    raw=gzip.decompress(p.read_bytes())
    require(sha(raw)==expected,"graph pin "+name)
    for line in raw.splitlines():yield json.loads(line)

def replay(ds,clip,control=False):
    require(re.fullmatch(r"[a-z0-9_]+",clip) and (not control or (ds=="ego" and clip==BOX)),"clip")
    path=REPORT/("control" if control else clip)/"D"
    proof=read(path/"proof.json")
    require((proof["dataset"],proof["clip"],proof["kind"])==(ds,clip,"D"),"wrong report")
    require(all((EXP/k).resolve().is_relative_to(EXP) and sha((EXP/k).read_bytes())==h
                for k,h in proof["inputs"].items()),"changed source code or data")
    files={k:(path/k).read_bytes() for k in {"answers.json.gz","origins.json.gz","metrics.tsv"}|
           (set() if control else {"repeat.tsv"})}
    require({k:sha(v) for k,v in files.items()}==proof["files"],"report bytes changed")
    frames=[r for r in assess.stream_rows(EXP/(ds+"_frames.jsonl")) if r["clip_id"]==clip]
    questions=[q for q in assess.stream_rows(EXP/"queries"/(ds+".jsonl")) if q["segment"]==clip]
    require(frames and questions==proof["queries"] and len(questions)==10,"queries changed")
    observed={v["frame_id"]:v for v in assess.s.groups()[ds,clip]}
    require([f["frame_id"] for f in frames]==list(observed) and
            all(f["rgb_sha256"]==observed[f["frame_id"]]["rgb_sha256"] for f in frames),"different RGB catalog")
    expected=[f["frame_id"] for f in frames if "K4" in f["selected"] and not control]
    pred={False:{},True:{}}
    origins={False:{},True:{}}
    for run,entry in proof["source"].items():
        prefix=("frame_dino/runs/" if run.startswith("fd-v1-") else "runs/")+run+"/"
        fresh=run.endswith("-shuffle")
        for row in graphs(ds,run,entry["predictions.jsonl"]):
            if row["clip_id"]!=clip or row["condition"] not in ARMS:continue
            fid=row["frame_id"]
            key=row["condition"]
            require(row["run_id"]==run and key not in pred[fresh].setdefault(fid,{}) and
                    row["task_id"]==key+"/"+fid.replace(":","_") and
                    all(row[k]==observed[fid][k] for k in ("sha256","t_ms")),"wrong image, task, or time")
            if row["source_ref"]:row["source_ref"]=prefix+row["source_ref"]
            pred[fresh][fid][key]=row
            origins[fresh].setdefault(fid,{})[key]=[run,row["task_id"],row["source_ref"],row["outcome"]]
    require(pred[False].keys()==observed.keys() and pred[True].keys()==set(expected),"missing coverage")
    require({str(k):v for k,v in origins.items()}==json.loads(gzip.decompress(files["origins.json.gz"])),
            "wrong record origin")
    metrics=[]
    results=[]
    paired=[]
    for arm in ARMS:
        for method in assess.s.METHODS:
            if method=="K4" and control:continue
            source={fid:d[arm] for fid,d in pred[method=="K4"].items()}
            profile=dict(Counter(source[r["frame_id"]]["outcome"] for r in frames if method in r["selected"]))
            for mode in (["independent"] if method=="K4" else ["features","independent"]):
                stat,answers=assess.analyze(frames,source,method,mode,questions)
                failed=sum(profile.values())-stat["ok"]-stat["invalid"]-stat["truncated"]
                metrics.append(dict(arm=arm,**stat,other_failures=failed))
                results.append(dict(arm=arm,method=method,mode=mode,outcomes=profile,answers=answers))
        for fid in sorted(expected):
            a,b=pred[False][fid][arm],pred[True][fid][arm]
            require(a["run_id"]!=b["run_id"],"K4 must be a separate pass")
            paired.append(dict(arm=arm,frame=fid,k2=a["outcome"],k4=b["outcome"],
                               both_ok=a["outcome"]==b["outcome"]=="ok",
                               same_nodes=a["nodes"]==b["nodes"],same_edges=a["edges"]==b["edges"]))
    require(assess.encode(metrics)==files["metrics.tsv"] and
            assess.packed(results)==gzip.decompress(files["answers.json.gz"]),"answers or metrics differ")
    if not control:require(assess.encode(paired)==files["repeat.tsv"],"different K2/K4 comparison")
    print(ds,clip,"control" if control else "search","frames",len(frames),"K4",len(expected),
          "conditions",len(metrics),"answers",sum(len(r["answers"]) for r in results),"verified",flush=True)
    return results

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("dataset",choices=["control","tum","ego"],nargs="?",default="control")
    cli.add_argument("--clip")
    cli.add_argument("--extract-control",type=Path,help="maintainer: obtain the original two graphs from 016-inventory.zip")
    a=cli.parse_args()
    if a.extract_control:control_snapshot(a.extract_control)
    if a.dataset=="control":
        require(not a.clip,"control uses the box clip")
        replay("ego",BOX,True)
    else:
        clips=[x["clip_id"] for x in read(EXP/(a.dataset+"_sources.json"))["clips"]]
        require(not a.clip or a.clip in clips,"unrecognized clip")
        for c in ([a.clip] if a.clip else clips):replay(a.dataset,c)
