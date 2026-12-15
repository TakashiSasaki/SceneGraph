"""Development input only. check/plan do not touch the GPU or read any reference annotation."""
import argparse
import os
import sys
from pathlib import Path
from unittest.mock import patch
from source import (BASE,EXP,HERE,ROOT,Image,digest,sha,read,packed,lines,store,need)
sys.path.insert(0,str(EXP))
import recognition as r
from sg_log import utc,write,Journal,lock,stream_rows

CODES = ["R2-D","R2-low","R2-cap12"]
SPECS = {"wisdom":(24,"8f4c62459e0285432ba5a88a7081fbde09fc3dc6c910b227a8a42709a1a33b0a"),
         "armbench":(6,"971005771425de7ecb98b306baec2c306baeccdf233715a1ae0db560ea9f91e4")}
FIELDS = {"id","frame_id","clip_id","t_ms","time_s","path","sha256"}


def validate(row):
    need(set(row)==FIELDS,"unexpected inference metadata")
    file = ROOT/row["path"]
    key = "b"+digest(["016/bin",row["sha256"]])[:16]
    need(file.resolve()==file and file.parent==BASE/"rgb" and
         file.stem==key==row["id"]==row["clip_id"] and row["frame_id"]==key+":00000000"
         and row["t_ms"]==row["time_s"]==0 and file.suffix in (".jpg",".png")
         and sha(file)==row["sha256"],"bad image binding")
    with Image.open(file) as image:
        image.verify()


def planning(tag,save=False):
    path = HERE/"inputs"/(tag+".jsonl")
    n,expected = SPECS[tag]
    need(path.resolve()==path and sha(path)==expected,"unexpected input set")
    rows = list(stream_rows(path))
    need(len(rows)==n==len({x["id"] for x in rows})==len({x["sha256"] for x in rows}),"image coverage")
    for row in rows:
        validate(row)
    files = [Path(__file__).resolve(),HERE/"source.py",EXP/"recognition.py",
             *(EXP.parent/"015"/f for f in ("sg_log.py","detector.py","vision.py","run_core.py","run_detector.py"))]
    queries = list(r.VOCAB)
    need(len(queries)==5 and sum(q.count(".") for q in queries)==50,"common queries changed")
    name = f"bin-{tag}-v1"
    cfg = dict(run=name,dataset="bin-"+tag,source_digest=expected,selection="dev-"+expected[:16],
               sources=rows,queries=queries,conditions=CODES,model="Grounding DINO Tiny",
               code={p.relative_to(ROOT).as_posix():sha(p) for p in files},queries_total=len(rows)*len(queries),
               detector=sha(EXP.parent/"001/results/dino-smoke/model.json"))
    store(HERE/"plans"/(tag+".json"),packed(cfg)+b"\n",save)
    print(name,n,"images",cfg["queries_total"],"D queries",n*len(CODES),"outputs",digest(cfg),flush=True)
    return cfg


def execute(j,cfg,monitor):
    rows = cfg["sources"]
    with patch.object(r,"CONDITIONS",CODES),patch.object(r,"VOCAB",cfg["queries"]):
        r.plan(j,rows)
        need(len(j.tasks)==len(rows)*(len(CODES)+len(cfg["queries"])),"different task list")
        j.append("checks",stage="D",event="start",pid=os.getpid(),argv=sys.argv)
        try:
            with monitor(j,"D"):
                r.process(j,rows,"D")
        except BaseException as exc:
            j.append("checks",stage="D",event="error",message=str(exc))
            raise
        else:
            j.append("checks",stage="D",event="end")
        finally:
            print("D",r.export(j,rows),flush=True)


def run(cfg):
    dest = HERE/".local"/"runs"/cfg["run"]
    need(dest==dest.resolve(),"wrong run location")
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(dest/"writer.lock"):
        config = dict(cfg,assets=r.check_model_files())
        fixed = dict(schema_version=1,run_id=dest.name,experiment="016",split="development",
                     config_sha256=digest(config),config=config)
        f = dest/"manifest.json"
        if f.exists():
            actual = read(f)
            need(all(actual[k]==v for k,v in fixed.items()),"different run configuration")
        else:
            write(dest/"sources.jsonl",lines([dict(schema_version=1,run_id=dest.name,**s) for s in cfg["sources"]]))
            write(dest/"conditions.jsonl",lines([dict(schema_version=1,run_id=dest.name,condition=c) for c in CODES]))
            for name in ("bin_probe.py","source.py","../recognition.py"):
                write(dest/"recipe"/Path(name).name,(HERE/name).read_bytes())
            write(f,dict(fixed,created=utc()))
        execute(Journal(dest,digest(config)),cfg,r.monitor)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset",choices=[*SPECS,"both"])
    p.add_argument("stage",choices=["plan","check","D"])
    a = p.parse_args()
    for dataset in (SPECS if a.dataset=="both" else [a.dataset]):
        setup = planning(dataset,a.stage=="plan")
        if a.stage=="D":
            run(setup)
