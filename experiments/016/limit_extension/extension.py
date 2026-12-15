"""Gemma-only completion extension. 'run' is the sole model-execution stage."""
import argparse
from contextlib import ExitStack
from unittest.mock import patch
from design import (NAME,BASE,ROOT,CAP,ARMS,Journal,read,write,digest,require,h,pilot,v,preflight,
                    CHOICES,lock,monitor,utc)


def reserve(journal,work):
    for j in work:
        journal.plan(j["id"],j["arm"],"completion",j["region"],inputs=j["inputs"],meta=j["meta"])
    ids=[j["id"] for j in work]
    started=list(journal.tries)
    active=[k for k,r in journal.tasks.items() if r["state"]!="planned"]
    require(list(journal.tasks)==ids and active==ids[:len(active)]
            and (started==active or (active and started==active[:-1] and journal.tasks[active[-1]]["state"]=="running"))
            and all(journal.tasks[k]["state"]=="finished" for k in active[:-1])
            and all(len(v)==1 for v in journal.tries.values()),"unexpected order or retries")


def execute(journal,server,j):
    tid=j["id"]
    previous=journal.tries.get(tid,[])
    require(len(previous)<=1,"duplicate attempt")
    if previous:
        a=previous[0]
        aid=a["attempt_id"]
        answer=journal.folder/"raw"/aid[:2]/aid/"output.json"
        if aid not in journal.done and not answer.exists():
            write(answer,dict(result=None,outcome="interrupted",error="No committed output, cap used",
                              retryable=False,duration_s=None,request_sha256=a["request_sha256"]))
        require(not read(answer)["retryable"],"retries disabled")
    def send(folder):
        require(not previous and len(journal.tries[tid])==1 and sum(map(len,journal.tries.values()))<=CAP,
                "no more requests")
        try:
            ans=server.call(folder,j["req"],j["image"],"recheck")
            if not ans.get("_outcome") and ans.get("data",{}).get("answer") not in CHOICES:
                ans["_outcome"]="invalid"
            return ans
        except (TimeoutError,OSError) as exc:
            return dict(_outcome="failed",reason=type(exc).__name__)
    journal.execute(tid,j["req"],send,cacheable=False)
    require(len(journal.tries[tid])==1,"retry")


def run(cfg,work,src):
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(BASE/"writer.lock"):
        require(h.check_model_files()==src["weights"],"runtime or model drift")
        path=BASE/"manifest.json"
        fixed=dict(run_id=NAME,config=cfg,config_sha256=digest(cfg),experiment="016")
        if not path.exists():
            write(path,dict(fixed,created=utc()))
        saved=read(path)
        require(all(saved[k]==v for k,v in fixed.items()),"configuration changed")
        ledger=Journal(BASE,digest(cfg))
        reserve(ledger,work)
        print(ledger.snapshot(),flush=True)
        for arm in ARMS:
            pending=[j for j in work if j["arm"]==arm and ledger.tasks[j["id"]]["state"] in ("planned","running")]
            if not pending:
                continue
            with ExitStack() as phase:
                phase.enter_context(monitor(ledger,arm))
                phase.enter_context(patch.object(v,"subprocess",pilot.ServerProcess(arm=="zero")))
                server=phase.enter_context(v.Server("G",BASE).running())
                for i,j in enumerate(pending,1):
                    execute(ledger,server,j)
                    if i%10==0 or i==len(pending):
                        print(arm,i,len(pending),ledger.snapshot()["outcomes"],flush=True)
        print(ledger.snapshot(),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["prepare","check","run","rank","score"])
    parser.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    require(BASE.resolve()==BASE and (not args.verify or args.stage=="score"),"bad invocation")
    cfg,work,previous=preflight(args.stage=="prepare")
    if args.stage=="run":
        run(cfg,work,previous[0])
    if args.stage in ("rank","score"):
        from limit_audit import audit
        from limit_metrics import evaluate
        evaluate(cfg,previous,audit(BASE,cfg,work),args.stage=="score",args.verify)
