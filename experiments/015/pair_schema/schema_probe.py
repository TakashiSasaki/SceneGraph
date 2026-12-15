"""Development-only paired edge schema inspection. Only 'run' starts model servers."""
import argparse
from collections import Counter

from pair_wire import (HERE, TRIAL, DEST, ROOT, SOURCE_KEYS, source, offline,
                       read, packed, digest, lines, send, require, write, vision)
from sg_log import Journal, utc, lock
from run_core import monitor, check_model_files
from schema_scores import fix, replay, tables, inputs, prefix


def preflight(cfg,work,verify):
    offline(work)
    records = lines([j["ticket"] for j in work])
    require(digest(records)==cfg["requests_sha256"],"plan hash changed")
    observed = {}
    for m in "QG":
        rows = [prefix(j["base"]["raw_text"],SOURCE_KEYS) for j in work if j["model"]==m]
        observed[m] = dict(n=len(rows),first=Counter(x["first_key"] or "unobserved" for x in rows),
                           observed_edges=sum(x["complete_edges"] for x in rows),
                           ordered_edges=sum(x["ordered"] for x in rows))
    files = {"config.json":packed(cfg)+b"\n","requests.jsonl":records,
             "source_order.json":packed(observed)+b"\n"}
    fix(HERE/"preflight",files,verify)
    print("verified dev8 first responses and offline HTTP bodies",observed,digest(cfg),flush=True)


def reserve(log,work):
    for j in work:
        t = j["ticket"]
        log.plan(t["task_id"],t["condition"],"P",t["ident"],inputs=inputs(j),meta=j["meta"])
    require(set(log.tasks)=={j["ticket"]["task_id"] for j in work},"unexpected planned tasks")


def execute(log,server,j):
    return log.execute(j["ticket"]["task_id"],j["req"],
                       lambda f:send(server,f,j["req"],j["unit"]["data"]),cacheable=False)


def run(cfg,work):
    DEST.mkdir(parents=True,exist_ok=True)
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(DEST/"writer.lock"):
        require(check_model_files()==cfg["weights"],"assets changed")
        manifest = DEST/"manifest.json"
        fixed = dict(experiment="015-dev8-pair-schema",run_id=TRIAL,config=cfg,config_sha256=digest(cfg))
        if manifest.exists():
            require(all(read(manifest).get(k)==v for k,v in fixed.items()),"run changed")
        else:
            write(manifest,dict(fixed,created=utc()))
        log = Journal(DEST,digest(cfg))
        reserve(log,work)
        print(log.snapshot(),flush=True)
        for m in "QG":
            pending = [j for j in work if j["model"]==m and
                       log.tasks[j["ticket"]["task_id"]]["state"] in ("planned","running")]
            if not pending:
                continue
            with monitor(log,m),vision.Server(m,DEST).running() as server:
                for i,j in enumerate(pending,1):
                    execute(log,server,j)
                    if i%10==0 or i==len(pending):
                        print(m,i,len(pending),log.snapshot()["outcomes"],flush=True)
        print(log.snapshot(),flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage",choices=["prepare","check","run","score"])
    cli.add_argument("--verify",action="store_true",help="verify archived score without creating files")
    args = cli.parse_args()
    require(DEST==DEST.resolve() and (not args.verify or args.stage=="score"),"unexpected invocation")
    cfg,work = source()
    preflight(cfg,work,args.stage!="prepare")
    if args.stage in ("prepare","check"):
        return
    if args.stage=="run":
        run(cfg,work)
    trial = replay(DEST,cfg,work)
    data,groups = tables(cfg,work,trial)
    fix(HERE/"reports"/TRIAL,data,args.verify)
    print("verified",TRIAL,digest(data["summary.json"]),flush=True)
    for name,stats in groups.items():
        a,b = stats["baseline"],stats["subject_first"]
        print(name,"n",stats["n"],"correct",a["correct"],b["correct"],"reverse",a["reverse"],b["reverse"],
              "failed",b["failed"],"first key",b["first_key"],flush=True)


if __name__=="__main__":
    main()
