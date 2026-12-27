"""Reconcile selected vision-language replies in immutable 016 archives with the Git extracts."""
import argparse
from collections import Counter, defaultdict
import gzip
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import diagnose_recognition as audit
from restore import ROOT, CACHE, catalog, valid, verify_index
from tum_lookup import check, unique, write_or_verify

COST=ROOT/"reproduce/inventory/response-time"
SOURCE=COST.parent/"recognition"
BLOCKS=("box-anchor-v1-verify","box-scene","ego-pilot","ego-pilot-v1-verify","household-verify",
        "public-base","reference","render-extra","scene-verify","storage-household","storage-verify",
        "synthetic-pilot-v1-verify")
EARLY={"book-common-v1":"016-inventory","rack-common-v1":"016-inventory",
       "tum-pilot-v1":"016-observations","nested-v1":"016-nested-records"}
RUNS=tuple(sorted([*EARLY,"box-anchor-v1","ego-pilot-v1","extra-views-v1","household-common-v1",
                   "household-repeat-v1","public-v1","render-pilot-v1","render-repeat-v1","render-v1",
                   "scene-v1","storage-v1","synthetic-pilot-v1","tum-repeat-v1"]))
PACKAGES={k:EARLY.get(k,"016-snapshot-"+k) for k in RUNS}


def pair(r):
    return r["run"],r["task"]


class Member:
    """Read an already authenticated archive by its logical paths without writing image files."""
    def __init__(self,z,index,path):
        self.z=z
        self.index=index
        self.path=path
        self.name=path.name

    def __truediv__(self,component):
        child=Path(component)
        check(not child.is_absolute() and not child.drive and ".."not in child.parts,"bad archive component")
        return Member(self.z,self.index,self.path/child)

    def resolve(self):
        # Paths in this read-only index were validated by restore.verify_index.
        return self

    def stat(self):
        return SimpleNamespace(st_size=self.index[self.path][1])

    def read_bytes(self):
        key,size=self.index[self.path]
        data=self.z.read("sha256/"+key)
        check(len(data)==size and audit.digest(data)==key,"different archive content")
        return data

    def open(self,mode):
        check(mode=="rb","read-only")
        return BytesIO(self.read_bytes())


def sources(archives,plan):
    by_pack=defaultdict(list)
    for name,package in plan.items():
        by_pack[package].append(name)
    meta=catalog()["files"]
    for pkg,names in by_pack.items():
        p=archives/(pkg+".zip")
        spec=meta[pkg]
        check(valid(p,spec["bytes"],spec["sha256"]),"missing or invalid ZIP "+str(p))
        with ZipFile(p)as z:
            ix={path:(key,n)for path,key,n in verify_index(ROOT,z,spec)}
            for name in names:
                dirs=[k.parent for k in ix if k.name=="manifest.json" and k.parent.name==name]
                check(len(dirs)==1 and dirs[0].parent.name=="runs","unexpected registration "+name)
                yield name,Member(z,ix,dirs[0])


def normalize(row):
    data=dict(row)
    for key in ("tokens","limit"):
        data[key]=str(data[key])
    return data


def block(path,decode):
    tasks=audit.from_table(path/"tasks.tsv")
    with gzip.open(path/"responses.jsonl.gz")as fp:
        records=[json.loads(line)for line in fp]
    if decode:
        from replay_recognition import validate
        validate(records,tasks)
    idx=unique(records,"run","task")
    check(idx.keys()=={pair(t)for t in tasks if t["kind"]=="reply"},"unmatched calls in "+str(path))
    for t in tasks:
        if t["kind"]!="reply":
            continue
        r=idx[pair(t)]
        check(r["attempt"]==t["attempt"] and audit.digest(r["raw"].encode())==t["response"] and
              audit.model_of(t["condition"])==r["request"]["model"],"wrong raw response")
    return tasks,records


def existing(decode=False):
    tasks=[]
    replies=[]
    names={}
    for name in BLOCKS:
        t,r=block(SOURCE/name,decode)
        tasks.extend(t)
        replies.extend(r)
        names.update({pair(x):name for x in t})
    check(len(unique(tasks,"run","task"))==2856 and len(unique(replies,"run","task"))==2217,
          "incomplete previous extracts")
    return tasks,replies,names


def pack(data):
    return b"".join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"for r in data)


def select(folder):
    # Use only terminal entries from the pinned registration. Do not reinterpret future tasks as failures.
    from replay_recognition import collect,validate
    planned=list(audit.inspect(folder,"all"))
    selected=[normalize(r)for r in planned if r["state"]not in ("planned","running")]
    check(not any(r["state"]=="running"for r in planned) and selected,"snapshot contains an open attempt")
    with patch.object(audit,"run_path",lambda name:folder):
        records=list(collect(selected))
    validate(records,selected)
    return selected,records,len(planned)


def from_archives(archives):
    tasks,replies,_=existing()
    historic=unique(tasks,"run","task")
    orig=unique(replies,"run","task")
    pending=set(historic)
    new=[]
    extra=[]
    counts=[]
    graphs=[]
    images=[]
    routes={"book-common-v1":"016-images","box-anchor-v1":"finder-evidence","ego-pilot-v1":"finder-evidence",
            "extra-views-v1":"016-render-views","household-common-v1":"016-household-masks",
            "nested-v1":"016-nested-images","public-v1":"016-images","rack-common-v1":"016-images",
            "render-pilot-v1":"render","render-v1":"render","scene-v1":"source-videos","storage-v1":"016-history",
            "synthetic-pilot-v1":"016-demo-inputs","tum-pilot-v1":"016-requery-media"}
    for name,folder in sources(archives,PACKAGES):
        batch,raw,total=select(folder)
        by=unique(raw,"run","task")
        if any(t["condition"]in audit.DIRECT for t in batch):
            manifest=audit.read(folder/"manifest.json")
            for shot in manifest["config"]["sources"]:
                images.append(dict(run=name,unit=shot["id"],frame=shot["frame_id"],ms=shot["t_ms"],source=shot["sha256"],
                                   package=routes[name],path=shot["path"]))
            # Only completed exported graphs. Captions and the separate 15-image retry are referenced by task.
            for row in audit.rows(folder/"predictions.jsonl"):
                check(row["run_id"]==name,"wrong prediction folder")
                if not row["condition"].startswith("R0-"):
                    graphs.append(row)
        addition=0
        for row in batch:
            k=pair(row)
            if k in historic:
                check(row==historic[k] and by.get(k)==orig.get(k),"archive vs Git "+str(k))
                pending.remove(k)
            else:
                new.append(row)
                if k in by:
                    extra.append(by[k])
                addition+=1
        counts.append(dict(run=name,package=PACKAGES[name],registered=total,remaining=total-len(batch),
                   selected=len(batch),prior=len(batch)-addition,supplement=addition,replies=len(raw)))
    check(not pending,"earlier selection not present")
    check(len(unique(graphs,"run_id","task_id"))==4232,"wrong 424 + 211 roster")
    check(len(unique(images,"source"))==424,"repeated image")
    return {"photos.tsv":audit.tsv(sorted(images,key=lambda r:(r["run"],r["unit"]))),
            "graphs.jsonl.gz":pack(sorted(graphs,key=lambda r:(r["run_id"],r["task_id"]))),
            "tasks.tsv":audit.tsv(sorted(new,key=pair)),"responses.jsonl.gz":pack(sorted(extra,key=pair)),
            "sources.tsv":audit.tsv(sorted(counts,key=lambda r:r["run"]))}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives",type=Path,default=CACHE)
    p.add_argument("--save",action="store_true")
    p.add_argument("--list",action="store_true")
    a=p.parse_args()
    if a.list:
        print(" ".join(sorted(set(PACKAGES.values()))))
    else:
        write_or_verify(COST,from_archives(a.archives),a.save)
        existing(True)
        block(COST,True)
