"""Compare paired responses with the original box recording, excluding wall time and server IDs."""
import argparse
import csv
import gzip
import io
import json
from collections import Counter
from pathlib import Path
import zipfile

from capture import ROOT,read,require,sha,put
from direct import DEST,verified,repeat
from archives import file_sha

BOX="ego_7115c084e3af"

def compare(model,archive,save=False):
    sources,_=verified(model,quiet=True)
    sources=[r for r in sources if r["clip_id"]==BOX]
    require(len(sources)==60,"first box clip not sealed")
    info=read(ROOT/"reproduce/assets.json")["files"]["016-snapshot-box-k2-v1"]
    require(archive.stat().st_size==info["bytes"] and file_sha(archive)==info["sha256"],"baseline ZIP changed")
    prefix=".local/recognition-016/runs/box-k2-v1/"
    data=[]
    with zipfile.ZipFile(archive) as z:
        paths={k[len(prefix):]:h for k,h,n in json.loads(z.read("index.json")) if k.startswith(prefix)}
        def raw(k):
            b=z.read("sha256/"+paths[k])
            require(sha(b)==paths[k],"bad baseline "+k)
            return b
        tasks={}
        for line in raw("tasks.jsonl").splitlines():
            r=json.loads(line)
            tasks[r["task_id"]]=r
        manifest=json.loads(raw("manifest.json"))["config"]
        require([r["sha256"] for r in manifest["sources"]]==[r["sha256"] for r in sources],"different images")
        for part in sorted(DEST.glob(model+"-*.jsonl.gz")):
            with gzip.open(part,"rb") as f:
                for line in f:
                    row=json.loads(line)
                    tid=row["task"]["task_id"]
                    if "/"+BOX+"_" not in tid:continue
                    before=tasks[tid]
                    aid=before["selected_attempt_id"]
                    p="raw/"+aid[:2]+"/"+aid+"/"
                    after=row["trials"][-1]
                    blobs={k["metadata"]["path"].split("/")[-1]:k["text"].encode() for k in after["artifacts"]}
                    require(raw(p+"input.json")==blobs["input.json"],"changed input "+tid)
                    old=json.loads(raw(p+"output.json"))
                    new=json.loads(blobs["output.json"])
                    raw_old=json.loads(raw(p+"response.bin"))
                    raw_new=json.loads(blobs["response.bin"])
                    x,y=old["result"],new["result"]
                    require(x["payload_sha256"]==y["payload_sha256"],"different HTTP payload")
                    c,d=[v["choices"][0]["message"]["content"] for v in (raw_old,raw_new)]
                    data.append(dict(task=tid,request=paths[p+"input.json"],before=aid,after=after["end"]["attempt_id"],
                                     before_outcome=old["outcome"],after_outcome=new["outcome"],
                                     before_s=old["duration_s"],after_s=new["duration_s"],
                                     before_tokens=raw_old["usage"]["completion_tokens"],
                                     after_tokens=raw_new["usage"]["completion_tokens"],
                                     period_before=repeat(c),period_after=repeat(d),
                                     same_text=c==d,same_nodes_edges=all(x[k]==y[k] for k in ("nodes","edges"))
                                     if tid.startswith("R1-") and old["outcome"]==new["outcome"]=="ok" else ""))
    require(len(data)==120==len({r["task"] for r in data}),"missing direct replies")
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=data[0],delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    path=DEST/f"box-repeat-{model}.tsv.gz"
    raw=buf.getvalue().encode()
    if save:put(path,raw,True)
    require(gzip.decompress(path.read_bytes())==raw,"different repeat table")
    for key in ["R0-","R1-"]:
        sub=[r for r in data if r["task"].startswith(key)]
        print(key+model,len(sub),"identical model text",sum(x["same_text"] for x in sub),
              "outcome pairs",dict(Counter((x["before_outcome"],x["after_outcome"]) for x in sub)),
              "ok graph pairs",dict(Counter(x["same_nodes_edges"] for x in sub if x["same_nodes_edges"]!="")),
              "seconds",*[round(sum(x[k+"_s"] for x in sub),2) for k in ("before","after")])
    return data

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",choices=["Q","G"],default="Q")
    p.add_argument("--archive",type=Path,default=ROOT/".local/evidence/016-snapshot-box-k2-v1.zip")
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    compare(a.model,a.archive,a.save)
