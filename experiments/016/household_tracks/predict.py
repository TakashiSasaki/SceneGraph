"""Build a fixed, prediction-only tracking record before reading any mask correspondences."""
import argparse
from collections import defaultdict
import gzip
from itertools import pairwise
import json
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image

from associate import CADENCES, LABELS, METHODS, PARAMETERS, features, link_chain, match, require, schedules, shift

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP))
sys.path.insert(0,str(EXP/"local_compare"))
sys.path.insert(0,str(EXP/"track_compare"))
import household_run as survey
from inputs import profile
from records import Archive, ROOT, digest, packed, read, sha

DEFAULT = ["R2-D","R2-low","R2-cap12"]
GROUPS = list(survey.PROMPTS)
SCRIPTS = [Path(__file__).resolve(),HERE/"associate.py",EXP/"household_run.py",EXP/"local_compare/records.py",
           EXP/"track_compare/inputs.py",EXP/"recognition.py"]


def folder(name):
    require(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}",name),"invalid run name")
    res = HERE / "reports" / name
    require(res.resolve().is_relative_to(HERE),"unsafe output path")
    return res


def save(path,files,check):
    require(path.resolve().is_relative_to(HERE),"outside report area")
    if not check:
        path.mkdir(parents=True,exist_ok=False)
        for name,data in files.items():
            with (path/name).open("xb") as stream:
                stream.write(data)
    require(set(files)=={p.name for p in path.iterdir()} and
            all((path/name).read_bytes()==data for name,data in files.items()),"report differs")


def compressed(rows):
    return gzip.compress(b"".join(packed(r)+b"\n" for r in rows),compresslevel=9,mtime=0)


def unpacked(path):
    return [json.loads(b) for b in gzip.decompress(path.read_bytes()).splitlines()]


def layout(src):
    """Images and clocks only. No use of scene poses or official object identities."""
    frames,clips,channels,images = {},defaultdict(list),{},{}
    for s in src:
        fid = s["frame_id"]
        require(fid not in frames, "duplicate RGB frame")
        frames[fid] = {k:s[k] for k in ("frame_id","clip_id","t_ms","sha256")}
        clips[s["clip_id"]].append(frames[fid])
        with Image.open(ROOT/s["path"]) as img:
            images[fid] = img.convert("RGB")
            channels[fid] = np.asarray(img.convert("L").resize((320,240),Image.Resampling.BOX),dtype=float)
    plan,attempts = {k:[] for k in CADENCES},[]
    for rows in clips.values():
        by_time,tries = schedules(rows)
        for k in CADENCES:
            plan[k].extend(by_time[k])
        attempts.extend(tries)
    edges = sorted({edge for chains in plan.values() for seq in chains for edge in pairwise(seq)})
    motion = [dict(start=a,end=b,dt_ms=frames[b]["t_ms"]-frames[a]["t_ms"],
                   **shift(channels[a],channels[b])) for a,b in edges]
    return dict(frames=list(frames.values()),schedules=plan,attempts=attempts,motion=motion),images


def observed(group,conditions,images):
    rows,cfg = survey.plan(group)
    require(set(conditions)<=set(cfg["conditions"]) and all(not c.startswith("R0") for c in conditions),
            "unsupported detector condition")
    root = EXP/"runs"/survey.name(group)
    require(read(root/"sampling.json")==cfg, "different input plan")
    arc = Archive(root)
    require(arc.cfg["dataset"]=="ycb-video" and arc.cfg["sources"]==rows
            and arc.cfg["selection"]=="fixed_"+digest(cfg)[:20] and arc.cfg["queries"]==cfg["queries"]
            and read(root/"manifest.json")["split"]=="development","mismatched run")
    predictions = {}
    observed_rows = []
    for condition in conditions:
        series = []
        for s in rows:
            tid = condition+"/"+s["id"]
            require(tid in arc.pred,"incomplete export "+tid)
            r = arc.row(tid)
            require(r["outcome"]=="ok" or not r["nodes"], "invalid failure")
            series.append(r)
            ns = []
            for n in r["nodes"]:
                x,y,x2,y2 = n["bbox"]
                require(0<=x<x2<=1 and 0<=y<y2<=1 and n["label"].strip(),"bad prediction")
                ns.append(dict(id=n["id"],bbox=n["bbox"],label=n["label"],rgb=profile(images[s["frame_id"]],n["bbox"])))
            require(len(ns)==len({n["id"] for n in ns}),"duplicate predicted ID")
            observed_rows.append(dict(group=group,condition=condition,frame=s["frame_id"],nodes=ns,
                                      outcome=r["outcome"],source=r["source_ref"],row_sha256=digest(r)))
        predictions[condition] = series
    arc.check_pin()
    pins = dict(run=arc.name,manifest=arc.pin["manifest.json"],sampling=sha(root/"sampling.json"),
                selected_rows=digest(predictions))
    return observed_rows,pins


def associate(plan,nodes):
    links = []
    for edge in plan["motion"]:
        a,b = edge["start"],edge["end"]
        vals = features(nodes[a],nodes[b],edge)
        for method in METHODS:
            for label in LABELS:
                accepted = match(vals,method,label)
                links.append(dict(start=a,end=b,method=method,label=label,accepted=accepted))
    # Enforce one incoming and one outgoing link per node, independently for every actual sequence.
    for method in METHODS:
        for label in LABELS:
            choices = {(d["start"],d["end"]):d["accepted"] for d in links
                       if d["method"]==method and d["label"]==label}
            for chains in plan["schedules"].values():
                for seq in chains:
                    link_chain(seq,nodes,choices)
    return links


def produce(groups,conditions):
    require(groups and len(set(groups))==len(groups) and set(groups)<=set(GROUPS),"bad group list")
    require(conditions and len(set(conditions))==len(conditions),"bad condition list")
    src = survey.sources()
    plan,images = layout(src)
    obs,links,pins = [],[],{}
    for group in groups:
        measurements,pins[group] = observed(group,conditions,images)
        for condition in conditions:
            nodes = {r["frame"]:r["nodes"] for r in measurements if r["condition"]==condition}
            links.extend(dict(group=group,condition=condition,**e) for e in associate(plan,nodes))
        obs.extend({**o,"nodes":[{k:v for k,v in n.items() if k!="rgb"} for n in o["nodes"]]}
                   for o in measurements)
    files = {"observations.jsonl.gz":compressed(obs),"links.jsonl.gz":compressed(links),
             "schedule.json":(json.dumps(plan,sort_keys=True,indent=2)+"\n").encode()}
    meta = dict(groups=groups,conditions=conditions,runs=pins,inputs=sha(survey.INPUT),
                parameters=PARAMETERS,labels=LABELS,methods=METHODS,cadences=CADENCES,
                code={p.name:sha(p) for p in SCRIPTS},files={name:digest(v) for name,v in files.items()})
    files["manifest.json"] = (json.dumps(meta,sort_keys=True,indent=2)+"\n").encode()
    return files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("groups",nargs="+",choices=["all",*GROUPS])
    p.add_argument("--conditions",nargs="+",default=DEFAULT)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--save")
    mode.add_argument("--check")
    args = p.parse_args()
    groups = GROUPS if args.groups==["all"] else args.groups
    files = produce(groups,args.conditions)
    out = folder(args.save or args.check)/"prediction"
    save(out,files,bool(args.check))
    print("verified",out,digest(files["manifest.json"]))


if __name__=="__main__":
    main()
