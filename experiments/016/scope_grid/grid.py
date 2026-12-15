"""Freeze the C02 matrix, then run only missing stages in the shared queue."""
import argparse
from contextlib import nullcontext
from pathlib import Path
from design import (HERE,EXP,REG,BY_ID,TRIALS,NEW,FRAME_IDS,MODES,s,stage_v2,base,check_reference,
                    matrix,tsv,queue,sources,require)
from project import parent,project


def publish(path,data,save):
    if save and not path.exists():
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open("xb") as out:
            out.write(data)
    require(path.read_bytes()==data,"changed artifact "+str(path))


def settings():
    rows = sources()
    refs = [check_reference(t,rows) for t in TRIALS if t.reused]
    runtime = {k:refs[0][k] for k in ("weights","code","packages")}
    require(all(all(c[k]==v for k,v in runtime.items()) for c in refs),"different stage runtime")
    with stage_v2.inventory_mode():
        require(runtime["code"]=={p.name:s.sha(p) for p in s.SCRIPTS},"stage code changed")
    configs = {}
    for t in TRIALS:
        if t.reused:
            cfg = check_reference(t,rows)
        else:
            cfg = dict(**base(t,rows),**runtime)
            if t.threshold==30:
                cfg.update(parent_config=s.digest(configs[parent(t).name]),
                           projection=s.sha(HERE/"project.py"))
        configs[t.name] = cfg
    return configs,runtime


def verify(t,cfg):
    folder = t.folder
    manifest = s.read(folder/"manifest.json")
    require(manifest["config_sha256"]==s.digest(cfg) and manifest["config"]==cfg and
            manifest["run_id"]==t.name and manifest["program"]=="staged" and
            manifest["split"]=="exploratory","run mismatch "+t.name)
    for name,h in cfg["code"].items():
        require(s.sha(folder/"recipe"/name)==h,"changed recipe")
    rows = list(s.stream_rows(folder/"requests.jsonl"))
    require([(r["task_id"],r["condition"],r["unit_id"]) for r in rows]==
            [(c+"/"+i,c,i) for i in FRAME_IDS for c in cfg["conditions"]] and
            all(x["run_id"]==t.name and x["state"]=="planned" for x in rows),"different requests")
    return manifest["config_sha256"]


def register(save=False):
    configs,runtime = settings()
    table = matrix()
    units = [dict(**r,image=i,task_id=r["condition"]+"/"+i) for r in table for i in FRAME_IDS]
    require(len(table)==72 and len({(r["run_id"],r["task_id"]) for r in units})==len(units)==432
            and sum(r["reused"] for r in units)==48,"matrix")
    if save:
        with stage_v2.inventory_mode():
            require(s.runtime_hashes()==runtime,"changed assets or dependencies")
    for t in TRIALS:
        cfg = configs[t.name]
        if save and not t.folder.exists():
            require(not t.reused,"lost historical run")
            with stage_v2.inventory_mode(),s.lock(t.folder/"writer.lock"):
                s.register(t.folder,cfg)
        verify(t,cfg)
    files = {"design.tsv":tsv(table),"units.tsv":tsv(units),"queue.txt":queue()}
    lock = dict(configs={k:s.digest(v) for k,v in configs.items()},runtime=s.digest(runtime),
                recipes={f:s.sha(HERE/f) for f in ("design.py","grid.py","project.py","score.py")},
                files={f:s.digest(data) for f,data in files.items()})
    files["settings.json"] = s.packed(lock)+b"\n"
    for f,b in files.items():
        publish(REG/f,b,save)
    print("verified",len(TRIALS),"runs",len(table),"conditions",len(units),"records",s.digest(lock))
    return configs


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase",choices=["freeze","check","propose","D","project","verify"])
    cli.add_argument("run",nargs="?",choices=[x.name for x in NEW])
    args = cli.parse_args()
    if args.phase in ("freeze","check"):
        if args.run:
            cli.error("no run name for whole-grid checks")
        register(args.phase=="freeze")
        return
    if not args.run:
        cli.error("missing run")
    t = BY_ID[args.run]
    require(args.phase=="verify" or (args.phase=="project")== (t.threshold==30),"wrong threshold branch")
    cfg = register()[t.name]
    if args.phase=="project":
        project(t,cfg)
    else:
        with stage_v2.inventory_mode():
            s.execute(t.name,args.phase)


if __name__=="__main__":
    main()
