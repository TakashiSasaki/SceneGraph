"""Prediction-side provenance and single-thread execution. No mask or ID access."""
import os
for var in ("OMP_THREAD_LIMIT","OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
    os.environ[var] = "1"

import argparse
from pathlib import Path
import re
import sys
import json
import gzip

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
TRACKS = EXP/"household_tracks"
sys.path[:0] = [str(TRACKS),str(EXP)]
import predict as old
from predict import sha, digest, read, ROOT, require, packed, compressed, unpacked
from associate import LABELS, PARAMETERS, CADENCES

SOURCE = TRACKS/"reports/d-v1/prediction"


def parse(description):
    p = argparse.ArgumentParser(description=description)
    out = p.add_mutually_exclusive_group(required=True)
    out.add_argument("--save")
    out.add_argument("--check")
    a = p.parse_args()
    name = a.save or a.check
    require(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,63}",name),"bad report id")
    out = HERE/"reports"/name
    require(out.resolve()==out, "redirected output")
    return out,bool(a.check)


def stable(row):
    return (json.dumps(row,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+"\n").encode("utf8")


def validate(folder,expected):
    require(folder.resolve()==folder and folder.is_relative_to(HERE) and
            {p.name for p in folder.iterdir()}==set(expected)|{"manifest.json"}, "incomplete stage")
    meta = read(folder/"manifest.json")
    require(set(meta["files"])==set(expected) and all((folder/k).resolve()==folder/k and
            sha(folder/k)==v for k,v in meta["files"].items()),"modified output")
    return meta


def publish(folder,metadata,files,check):
    require(folder.resolve()==folder and folder.is_relative_to(HERE), "unsafe output")
    record = dict(metadata,files={k:digest(v) for k,v in files.items()})
    data = dict(files)
    data["manifest.json"] = stable(record)
    if not check:
        folder.mkdir(parents=True,exist_ok=False)
        for k,v in data.items():
            require(Path(k).name==k,"bad file name")
            with (folder/k).open("xb") as stream:
                stream.write(v)
    require(validate(folder,files)==record and (folder/"manifest.json").read_bytes()==data["manifest.json"],
            "manifest differs")
    print("verified",folder.name,digest(data["manifest.json"]),flush=True)


def provenance(names):
    return {k:sha(HERE/k) for k in ["evidence.py",*names]}


def observation_plan():
    """Rebuild observations from raw exported responses. Never regenerate DINO predictions."""
    meta = read(SOURCE/"manifest.json")
    require(meta["groups"]==old.GROUPS and meta["conditions"]==old.DEFAULT and
            meta["parameters"]==PARAMETERS and meta["labels"]==list(LABELS) and
            meta["cadences"]==list(CADENCES) and meta["inputs"]==sha(old.survey.INPUT)
            and meta["code"]=={p.name:sha(p) for p in old.SCRIPTS},"different base protocol")
    require(set(meta["files"])=={"observations.jsonl.gz","links.jsonl.gz","schedule.json"} and
            all(sha(SOURCE/k)==v for k,v in meta["files"].items()),"modified base file")
    src = old.survey.sources()
    require(len(src)==24 and all(sha(ROOT/s["path"])==s["sha256"] for s in src),"different image")
    plan,images = old.layout(src)
    require(plan==read(SOURCE/"schedule.json"),"changed sampling")
    observed = []
    for group in old.GROUPS:
        rows,pin = old.observed(group,old.DEFAULT,images)
        require(pin==meta["runs"][group],"changed DINO evidence")
        observed.extend(rows)
    plain = [dict(row,nodes=[{k:v for k,v in n.items() if k!="rgb"} for n in row["nodes"]])
             for row in observed]
    require(plain==unpacked(SOURCE/"observations.jsonl.gz"),"different candidates")
    return plan,images,observed


def inputs(references):
    return dict(source_sha256=sha(SOURCE/"manifest.json"),observations=digest(references),
                threads=1,dataset="YCB-Video development",scope="RGB and DINO observations only")
