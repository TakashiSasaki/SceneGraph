"""Pin selected development tasks in their original runs. No source annotations."""
import argparse
from collections import Counter
import sys
from pathlib import Path
from unittest.mock import patch

from panel import HERE, EXP, ROOT, sha, stream_rows, packed, digest, require, save_or_check
import recognition as r
from sg_log import lock, Journal, read
sys.path.insert(0,str(EXP/"local_compare"))
from records import Archive

BINS = EXP/"bin_media"
RUNS = [EXP/"runs"/k for k in ("public-v1","render-v1","render-pilot-v1","rack-common-v1","book-common-v1")]
BIN_DS = [BINS/".local/runs"/("bin-"+k+"-v1") for k in ("wisdom","armbench")]
BIN_GRAPHS = BINS/"graph_compare/.local/runs/bin-graphs-v1"
ALL = RUNS+BIN_DS+[BIN_GRAPHS]
FILL = {p.name for p in RUNS[:3]}
D_ONLY = ["R2-D","R2-geo","R2-low","R2-geo-low"]
VLM = ["R1-Q","R1-G",*r.REFINE]
REG = HERE/"baseline"

def manifests():
    cfg = {}
    for folder in ALL:
        m = read(folder/"manifest.json")
        c = m["config"]
        require(m["run_id"]==folder.name and m["config_sha256"]==digest(c) and m["split"]=="development",
                "manifest "+folder.name)
        cfg[folder.name] = c
    std = cfg[RUNS[0].name]
    for folder in RUNS+BIN_DS:
        c = cfg[folder.name]
        require(c["assets"]==std["assets"] and c["queries"]==r.VOCAB,"assets or prompts "+folder.name)
        if folder in RUNS:
            require(c["code"]==std["code"] and c["conditions"]==r.CONDITIONS,"script "+folder.name)
    for k,v in std["code"].items():
        require(sha(EXP/k if k=="recognition.py" else EXP.parent/"015"/k)==v,"runtime "+k)
    for p in cfg[BIN_GRAPHS.name]["parents"].values():
        require(p["assets"]==digest(std["assets"]) and p["fp"]==digest(cfg[p["name"]]),"bin transfer")
    return cfg


def units(cfg):
    inputs = list(stream_rows(HERE/"panel/inputs.jsonl"))
    require(digest(inputs)==read(HERE/"panel/selection.json")["inputs"] and len(inputs)==24,"panel changed")
    data = []
    for x in inputs:
        require(set(x)=={"id","path","sha256"} and sha(ROOT/x["path"])==x["sha256"],"input "+x["id"])
        sources = [(n,a) for n,c in cfg.items() if n!=BIN_GRAPHS.name for a in c["sources"]
                   if a["sha256"]==x["sha256"] and a["path"]==x["path"]]
        require(len(sources)==1,"not a unique development input "+x["id"])
        name,row = sources[0]
        v = BIN_GRAPHS.name if name in {p.name for p in BIN_DS} else name
        require(row in cfg[v]["sources"] and row["t_ms"]==0,"verification source")
        data.append(dict(id=x["id"],image=x["sha256"],src=row["id"],detector=name,graphs=v))
    return data


def check(save=False):
    cfg = manifests()
    panel = units(cfg)
    jobs = []
    paths = {p.name:p for p in ALL}
    logs = {}
    first = Counter()
    for name in cfg:
        logs[name] = {t["task_id"]:t for t in stream_rows(paths[name]/"tasks.jsonl")}
    for row in panel:
        for condition in D_ONLY+VLM:
            name = row["detector" if condition in D_ONLY else "graphs"]
            parent = {"R2-geo":"R2-D","R2-geo-low":"R2-low"}.get(condition,condition)
            tid = parent+"/"+row["src"]
            t = logs[name][tid]
            require(t["config_sha256"]==digest(cfg[name]) and row["image"] in t["input_artifact_ids"],
                    "wrong task "+tid)
            if t["state"] in ("planned","running"):
                require(name in FILL and condition in VLM,"unsupported pending source")
                first[name]+=1
            jobs.append(dict(id=row["id"],condition=condition,run=name,task=tid,derived=condition!=parent))
    require(len(jobs)==len({(a["id"],a["condition"]) for a in jobs})==336,"matrix")
    reg = dict(units=panel,code=sha(Path(__file__)),tasks=digest(jobs),
               source={k:digest(c) for k,c in cfg.items()},assets=digest(cfg[RUNS[0].name]["assets"]))
    save_or_check(REG/"plan.json",packed(reg)+b"\n",save)
    save_or_check(REG/"units.jsonl",b"".join(packed(j)+b"\n" for j in jobs),save)
    print("units",len(jobs),"pending",dict(first),flush=True)
    return panel, cfg


def fill(stage):
    # Schedule the original tasks first. Only their order changes, including on resume.
    panel,cfg = check()
    with lock(ROOT/".local/scenegraph.gpu.lock"):
        require(r.check_model_files()==cfg[RUNS[0].name]["assets"],"current model files")
        for folder in RUNS[:3]:
            name = folder.name
            src = cfg[name]["sources"]
            keys = {x["src"] for x in panel if x["graphs"]==name}
            picked = [x for x in src if x["id"] in keys]
            require(len(picked)==len(keys)>0,"subset size")
            with lock(folder/"writer.lock"):
                j = Journal(folder,digest(cfg[name]))
                before = j.seq
                r.plan(j,src)
                require(before==j.seq,"unexpected unplanned task")
                conditions = [c for c in VLM if c.endswith(stage[-1]) and
                              c.startswith("R1-")!=stage.startswith("verify")]
                wanted = {c+"/"+x["id"] for x in picked for c in conditions}
                frozen = {k:t for k,t in j.tasks.items() if k not in wanted}
                if not any(j.tasks[k]["state"] in ("planned","running") for k in wanted):
                    r.export(j,src)
                    continue
                export = r.export
                j.append("checks",event="start",stage=stage,argv=sys.argv,selection=sorted(keys))
                try:
                    with r.monitor(j,stage),patch.object(r,"BASE",["R1-Q","R1-G"]), \
                            patch.object(r,"export",lambda log,subset:export(log,src)):
                        r.process(j,picked,stage)
                    require(all(j.tasks[k]==t for k,t in frozen.items()) and
                            not any(j.tasks[t]["state"] in ("planned","running") for t in wanted),
                            "wrong task range")
                except BaseException as exc:
                    j.append("checks",event="error",stage=stage,message=str(exc))
                    raise
                else:
                    j.append("checks",event="end",stage=stage,selection=sorted(keys))
                finally:
                    print(name,stage,export(j,src),flush=True)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage",choices=["freeze","check","Q","G","verifyQ","verifyG"])
    stage = cli.parse_args().stage
    if stage in ("freeze","check"):
        check(stage=="freeze")
    else:
        fill(stage)
