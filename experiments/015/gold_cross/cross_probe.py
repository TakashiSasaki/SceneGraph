"""015 development 2x2. Only 'run' invokes models. One attempt per new swapped request."""
import argparse

from cross_plan import (HERE,TRIAL,DEST,EXPERIMENT,LIMIT,gp,protocol,preflight,require,digest,read,scoring)
from cross_scores import replay,tables
import gold_probe as source
from sg_log import Journal,lock,write,utc


def execute(journal,server,j):
    tid=j["ticket"]["task_id"]
    previous=journal.tries.get(tid,[])
    require(len(previous)<=1,"duplicate prior attempt")
    if previous:
        a=previous[0]
        aid=a["attempt_id"]
        answer=journal.folder/"raw"/aid[:2]/aid/"output.json"
        if not answer.exists() and aid not in journal.done:
            write(answer,dict(result=None,outcome="interrupted",error="No committed response, cap spent",
                              retryable=False,duration_s=None,request_sha256=a["request_sha256"]))
        require(not read(answer)["retryable"],"disallowed retry")
    def send(path):
        require(not previous and len(journal.tries[tid])==1 and sum(map(len,journal.tries.values()))<=LIMIT,
                "additional attempt forbidden")
        try:
            return gp.send(server,path,j)
        except (OSError,TimeoutError) as exc:
            # Journal.execute retries OSError by default. Consume the budget even on transport failure.
            return dict(_outcome="failed",reason=type(exc).__name__,message=str(exc))
    journal.execute(tid,j["req"],send,cacheable=False)
    require(len(journal.tries[tid])==1,"over budget")


def run(cfg,work):
    with lock(gp.ROOT/".local/scenegraph.gpu.lock"),lock(DEST/"writer.lock"):
        require(source.check_model_files()==cfg["weights"],"runtime changed")
        manifest=DEST/"manifest.json"
        fixed=dict(run_id=TRIAL,experiment=EXPERIMENT,config=cfg,config_sha256=digest(cfg))
        if not manifest.exists():
            write(manifest,dict(fixed,created=utc()))
        saved=read(manifest)
        require(all(saved[k]==v for k,v in fixed.items()),"configuration changed")
        journal=Journal(DEST,digest(cfg))
        source.reserve(journal,work)
        require(len(journal.tasks)==LIMIT and all(len(v)==1 for v in journal.tries.values()),"budget mismatch")
        print(journal.snapshot(),flush=True)
        for m in "QG":
            jobs=[j for j in work if j["model"]==m and
                  journal.tasks[j["ticket"]["task_id"]]["state"] in ("planned","running")]
            if jobs:
                with source.monitor(journal,m),gp.vision.Server(m,DEST).running() as server:
                    for i,j in enumerate(jobs,1):
                        execute(journal,server,j)
                        if i%10==0 or i==len(jobs):
                            print(m,i,len(jobs),journal.snapshot()["outcomes"],flush=True)
        print(journal.snapshot(),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("prepare","check","run","score"))
    p.add_argument("--verify",action="store_true")
    args=p.parse_args()
    require(DEST.resolve()==DEST and (not args.verify or args.stage=="score"),"unexpected invocation")
    cfg,work=protocol()
    preflight(cfg,work,args.stage!="prepare")
    if args.stage=="run":
        run(cfg,work)
    if args.stage=="score":
        files,groups=tables(cfg,work,replay(DEST,cfg,work))
        scoring.fix(HERE/"reports"/TRIAL,files,args.verify)
        print("verified",digest(files["summary.json"]))
        for model in "QG":
            row=groups[model+"/all"]
            print(model,"hits",row["hits"],"interaction",row["interaction"],"A vs B",row["by_subject"])
