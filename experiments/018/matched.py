"""Compare the same DINO requests across PC K2 and Kaggle K4. Never infer output accuracy from latency."""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path
from statistics import median
import zipfile
from archives import attempt_table,file_sha
from capture import read,require,RECORDS,ROOT,put,sha

def baseline(ds):return RECORDS/f"pc-dino-{ds}.tsv.gz"

def prepare(ds,cache):
    name="k2-detector-"+ds
    info=read(ROOT/"reproduce/assets.json")["files"][name]
    path=cache/(name+".zip")
    require(path.stat().st_size==info["bytes"] and file_sha(path)==info["sha256"],"wrong baseline archive")
    with zipfile.ZipFile(path) as z:
        prefix=".local/k2-detectors-016/runs/"+ds+"-k2-v1/"
        names={k:h for k,h,n in json.loads(z.read("index.json"))}
        data=[]
        for n in ("artifacts","attempts"):
            h=names[prefix+n+".jsonl"]
            contents=z.read("sha256/"+h)
            require(sha(contents)==h,"invalid snapshot entry")
            data.append(io.BytesIO(contents))
        put(baseline(ds),attempt_table(*data),True)

def times(path):
    with gzip.open(path,"rt",encoding="utf8",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))

def validate(rows,expected):
    require(len(rows)==expected and len({r["task"] for r in rows})==expected and
            all(r["outcome"]=="ok" and r["number"]=="1" and float(r["seconds"])>0 and
                len(r["array_sha256"])==64 for r in rows),"need unique complete measurements")
    return {r["task"]:r for r in rows}

def compare(ds):
    count={"tum":5925,"ego":4575}[ds]
    pc=validate(times(baseline(ds)),count)
    rows=[]
    ids=set()
    lanes={}
    for p in sorted(RECORDS.glob("sg018-"+ds+"-*/times-*.tsv.gz")):
        job=read(p.with_name(p.name.replace("times-","job-").replace(".tsv.gz",".json")))
        if job["args"][2]!="shuffle":continue
        observations=times(p)
        lane=(p.parent.name,job["gpu"])
        ids.add(p.parent.name)
        lanes[lane]=lanes.get(lane,0)+sum(float(x["seconds"]) for x in observations)
        require(job["args"][0]==ds and job["audit"]["attempts"]==len(observations)
                and job["audit"]["queries"]==5*job["frames"],"changed timing rows")
        rows.extend(observations)
    require(len(ids)==1,"one independent K4 run required")
    remote=validate(rows,count)
    require(pc.keys()==remote.keys() and all(pc[k]["request_sha256"]==remote[k]["request_sha256"] for k in pc),
            "different requests")
    same=sum(pc[k]["array_sha256"]==remote[k]["array_sha256"] for k in pc)
    def stats(t):
        secs=sorted(float(x["seconds"]) for x in t.values())
        return dict(total_s=round(sum(secs),4),mean_s=round(sum(secs)/len(secs),5),median_s=round(median(secs),5),
                    p95_s=round(secs[(95*len(secs)+99)//100-1],5))
    a,b=stats(pc),stats(remote)
    return dict(dataset=ds,batch=next(iter(ids)),requests=count,frames=count//5,exact_npz=same,pc=a,kaggle=b,
                kaggle_summed_s_by_device={k[1]:round(v,4) for k,v in lanes.items()},
                kaggle_seconds_per_pc_second=round(b["total_s"]/a["total_s"],5))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset",choices=["tum","ego"])
    p.add_argument("--extract",type=Path,help="directory of published k2-detector-*.zip snapshots")
    a=p.parse_args()
    if a.extract:
        prepare(a.dataset,a.extract)
        print("checked",len(times(baseline(a.dataset))),"requests")
    else:
        print(json.dumps(compare(a.dataset),ensure_ascii=False,indent=2))
