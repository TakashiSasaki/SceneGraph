"""Rerun only the Grounding DINO stage of the four fixed 016 K2 sets under separate IDs."""
import argparse
from collections import Counter
from contextlib import nullcontext
import re
from types import SimpleNamespace
from unittest.mock import patch

import k2_records as kd
from k2_records import ROOT,EX,check,read,rows,unique,tsv,write_or_verify
from restore import sha
import detector
import recognition as r

RUNS=ROOT/".local/repeat-k2"
GPU=ROOT/".local/scenegraph.gpu.lock"


class Paths:
    """Reuse the original experiment code without writing to its own runs tree."""
    parent=EX.parent

    def __truediv__(self,name):
        check(name=="runs","unexpected access outside repeat tree")
        return RUNS


def trial(key,label):
    check(key in kd.GROUPS and re.fullmatch("[a-z][a-z0-9-]{0,23}",label),"invalid trial or dataset")
    root=RUNS/("repeat-"+key+"-k2-"+label)
    check(root==root.resolve() and root.is_relative_to(ROOT),"redirected trial")
    return root


def pins():
    spec=read(detector.ASSETS)
    table={}
    for item in spec["files"]:
        path=detector.WEIGHTS/item["name"]
        check(path.parent==detector.WEIGHTS and path==path.resolve() and path.is_file() and
              path.stat().st_size==item["bytes"] and sha(path)==item["sha256"],"run reproduce/models.py D")
        name=path.parent.name+"/"+path.name
        check(name not in table,"repeated model file")
        table[name]=item["sha256"]
    check(spec["repo"]=="IDEA-Research/grounding-dino-tiny" and
          "grounding-dino-tiny/model.safetensors" in table,"wrong detector")
    return table


def verify(key):
    items=kd.inputs(key)
    for s in items:
        path=ROOT/s["path"]
        check(path.is_relative_to(ROOT) and path.resolve()==path and not path.is_symlink() and
              path.is_file() and sha(path)==s["sha256"],"restore PNG "+s["id"])
    print(key,len(items),"verified inputs",flush=True)
    return items


def run(label,keys):
    folders={k:trial(k,label)for k in keys}
    inputs={k:verify(k)for k in keys}
    assets=pins()
    instance=None
    constructor=r.Detector
    def shared():
        nonlocal instance
        if instance is None:
            instance=constructor()
        return instance
    lock=r.lock
    def inner(path):
        return nullcontext()if path==GPU else lock(path)
    # The outer lock remains held from the first GPU call through the last group.
    with lock(GPU),patch.multiple(r,HERE=Paths(),lock=inner,Detector=shared,check_model_files=lambda:assets):
        for k,folder in folders.items():
            images=inputs[k]
            args=SimpleNamespace(run=folder.name,selection="fixed_"+r.digest(images)[:20],
                                 dataset=k.split("-")[0],stages=["prepare","D"])
            with patch.multiple(r,CONDITIONS=list(kd.names(k)),sources=lambda ds,s:images):
                r.run(args)


def paired(key,folder,reference):
    source=kd.inputs(key)
    expected=unique(reference,"frame_id","condition")
    manifest=read(folder/"manifest.json")
    cfg=manifest["config"]
    scope=kd.names(key)
    check(manifest["config_sha256"]==r.digest(cfg) and manifest["run_id"]==folder.name and
          cfg["queries"]==r.VOCAB and cfg["sources"]==source and cfg["dataset"]==key.split("-")[0] and
          all(c in cfg["conditions"]for c in scope) and
          cfg["code"]["recognition.py"]==sha(EX/"recognition.py"),"different configuration")
    wanted={c+"/"+s["id"] for s in source for c in scope}
    status={t["task_id"]:t for t in rows(folder/"tasks.jsonl") if t["task_id"]in wanted}
    check(status.keys()==wanted and all(t["state"] not in ("planned","running")for t in status.values()),
          "detector stage still open")
    table=unique(rows(folder/"predictions.jsonl"),"frame_id","condition")
    check(table.keys()==expected.keys(),"different conditions, incomplete or extra results")
    for fid,c in sorted(expected):
        a,b=expected[fid,c],table[fid,c]
        task=status[b["task_id"]]
        check(all(a[k]==b[k]for k in (*kd.KEYS,"task_id")) and b["run_id"]==folder.name and
              task.get("outcome",task["state"])==b["outcome"],"changed input or status")
        valid=b["outcome"]=="ok"
        same=valid and a["nodes"]==b["nodes"] and a["edges"]==b["edges"]
        yield dict(run=folder.name,frame=fid,condition=c,outcome=b["outcome"],published=len(a["nodes"]),
                   new=len(b["nodes"]) if valid else "-",labels_equal=int(valid and
                   [n["label"]for n in a["nodes"]]==[n["label"]for n in b["nodes"]]),
                   nodes_equal=int(valid and a["nodes"]==b["nodes"]),edges_equal=int(valid and a["edges"]==b["edges"]),
                   exact=int(same),source=b["source_ref"] or "-")


def compare(key,label,released):
    base=kd.DEST/key
    reference=list(rows(base/"predictions.jsonl.gz"))
    kd.check_items(key,reference)
    folder=kd.FROZEN/kd.GROUPS[key][0] if released else trial(key,label)
    table=list(paired(key,folder,reference))
    if released:
        check(all(v["exact"]for v in table),"released graph changed")
    else:
        write_or_verify(folder,{"comparison.tsv":tsv(table)},True)
    print(key,len(table),"graphs",sum(v["exact"]for v in table),"exact",dict(Counter(v["outcome"]for v in table)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("inputs","run","compare","released"))
    p.add_argument("sets",choices=tuple(kd.GROUPS),nargs="+")
    p.add_argument("--label",default="trial01")
    args=p.parse_args()
    check(len(set(args.sets))==len(args.sets),"duplicate datasets")
    if args.action=="run":
        run(args.label,args.sets)
    else:
        for key in args.sets:
            if args.action=="inputs":
                verify(key)
            else:
                compare(key,args.label,args.action=="released")
