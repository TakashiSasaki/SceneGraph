"""Compare completion limits on a stratified sample of the Gemma catalog responses. No references here."""
import argparse
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import subprocess
from unittest.mock import patch
from household_recheck import (HERE, ROOT, DEST as SOURCE, config, tasks, read, packed, digest,
    require, sha, preserve, CHOICES, Journal, monitor, lock, write, v, utc, search)
from household_repeat_review import payload_digest

NAME = "household-limit-v1"
BASE = HERE/"runs"/NAME
POOL = HERE/".local/household-search-vote-v1/answers.json"
ARMS = {"repeat":512,"extend":1536,"zero":512}
STRATA = ["truncated","answered_aux","answered_plain"]


def stratum(x):
    if x["status"]=="truncated":
        return "truncated"
    if x["status"]=="ok":
        return "answered_aux" if x["auxiliary"] else "answered_plain"
    return None


def sample(wire):
    selected = {}
    for view in ("whole","crop"):
        for kind in STRATA:
            ids = [k for k,r in wire.items() if k.startswith("G-"+view+"/") and stratum(r)==kind]
            ids.sort(key=lambda k:digest([NAME,k]))
            require(len(ids)>=4, "insufficient stratum")
            for i,k in enumerate(ids[:4]):
                selected[k] = dict(view=view, group=kind, index=i, population=len(ids))
    require(len(selected)==24, "duplicate source")
    return selected


def condition(original, arm):
    require(original["settings"]["max_tokens"]==512 and original["model"]=="G", "wrong baseline")
    return dict(original, settings=dict(original["settings"],max_tokens=ARMS[arm]))


def design():
    source=read(SOURCE/"manifest.json")
    cfg=config()
    require(source["config"]==cfg and source["config_sha256"]==digest(cfg), "source drift")
    wire=read(POOL)["wire"]
    selected=sample(wire)
    spec=dict(name=NAME, phase="development", parent=digest(cfg), pool=sha(POOL), chosen=selected,
              settings=ARMS, budget={"zero":0}, code=sha(Path(__file__)),
              audit=sha(HERE/"household_repeat_review.py"), binary=sha(v.BINARY))
    lookup={}
    for tid, tag, region, inputs, meta, image, req in tasks(cfg):
        if tid not in selected:
            continue
        key=wire[tid]
        origin=SOURCE/key["ref"]
        require(read(origin/"input.json")==req and sha(origin/"response.bin")==key["response"]
                and key["wire"]==payload_digest(req,image), "unverified baseline")
        rec=selected[tid]
        order=["repeat","extend"] if rec["index"]%2==0 else ["extend","repeat"]
        for arm in [*order,"zero"]:
            new=condition(req,arm)
            detail=dict(**rec,source=tid,origin=key["ref"],wire=payload_digest(new,image),
                        context=meta,budget=spec["budget"].get(arm))
            lookup[arm+"/"+tid]=(arm,region,[*inputs,key["response"]],detail,new,image)
    require(len(lookup)==72, "missing task")
    return spec,lookup


class ServerProcess:
    """Add one flag to this script's child process and to the exact same saved start command."""
    def __init__(self, zero):
        self.zero=zero

    def __getattr__(self,key):
        return getattr(subprocess,key)

    def Popen(self,cmd,**kwargs):
        require(cmd[0]==str(v.BINARY) and "--reasoning-budget" not in cmd, "unexpected launch")
        if self.zero:
            cmd.extend(["--reasoning-budget","0"])
        return subprocess.Popen(cmd,**kwargs)


def run(execute):
    with ExitStack() as stack:
        if execute:
            stack.enter_context(lock(ROOT/".local/scenegraph.gpu.lock"))
        stack.enter_context(lock(BASE/"writer.lock"))
        cfg,lookup=design()
        fp=digest(cfg)
        path=BASE/"manifest.json"
        if not path.exists():
            write(path,dict(run_id=NAME,config=cfg,config_sha256=fp,created=utc(),experiment="016"))
        require(read(path)["config"]==cfg and read(path)["config_sha256"]==fp,"design drift")
        j=Journal(BASE,fp)
        for tid,(arm,key,inputs,meta,req,image) in lookup.items():
            j.plan(tid,arm,"completion",key,inputs=inputs,meta=meta)
        require(len(j.tasks)==len(lookup),"wrong task count")
        print(j.snapshot(),flush=True)
        if not execute:
            return
        for zero in (False,True):
            with ExitStack() as phase:
                phase.enter_context(monitor(j,"zero" if zero else "normal"))
                phase.enter_context(patch.object(v,"subprocess", ServerProcess(zero)))
                server=None
                for tid,(arm,key,inputs,meta,req,image) in lookup.items():
                    if (arm=="zero")!=zero:
                        continue
                    if server is None and j.tasks[tid]["state"] in ("planned","running"):
                        server=phase.enter_context(v.Server("G",BASE).running())
                    def call(folder):
                        ans=server.call(folder,req,image,"recheck")
                        if not ans.get("_outcome") and ans.get("data",{}).get("answer") not in CHOICES:
                            ans["_outcome"]="invalid"
                        return ans
                    j.execute(tid,req,call,cacheable=False)
                    if j.seq%8==0:
                        print(tid,j.snapshot()["outcomes"],flush=True)
            print(j.snapshot(),flush=True)


def control(cmd):
    command=list(cmd)
    command[command.index("--port")+1]="LOCAL_PORT"
    return command


def audit():
    cfg,lookup=design()
    meta=read(BASE/"manifest.json")
    require(meta["config_sha256"]==digest(cfg) and meta["config"]==cfg,"wrong config")
    records={r["task_id"]:r for r in search.stream_rows(BASE/"tasks.jsonl")}
    ends={r["attempt_id"]:r for r in search.stream_rows(BASE/"attempts.jsonl") if r["event"]=="end"}
    arts={a["artifact_id"]:a for a in search.stream_rows(BASE/"artifacts.jsonl")}
    output=[]
    for tid,(arm,key,inputs,detail,req,image) in lookup.items():
        t=records.pop(tid)
        aid=t["selected_attempt_id"]
        a=ends[aid]
        require(t["state"]=="finished" and t["config_sha256"]==digest(cfg)
                and t["input_artifact_ids"]==inputs and t["meta"]==detail
                and a["task_id"]==tid and a["request_sha256"]==t["request_sha256"]==digest([digest(cfg),req])
                and a["output_artifact_ids"]==t["output_artifact_ids"], "task drift")
        folder=BASE/"raw"/aid[:2]/aid
        for k in a["output_artifact_ids"]:
            art=arts[k]
            path=BASE/art["path"]
            require(art["task_id"]==tid and art["attempt_id"]==aid and path.parent==folder
                    and sha(path)==art["sha256"],"evidence mismatch")
        raw=read(folder/"output.json")
        result=raw["result"]
        status=t["outcome"]
        require(read(folder/"input.json")==req and raw["outcome"]==status==a["outcome"]
                and raw["request_sha256"]==t["request_sha256"] and raw["duration_s"]==a["duration_s"]
                and detail["wire"]==result["payload_sha256"] and result["http_status"]==200
                and sha(folder/"response.bin")==result["response_sha256"], "wire mismatch")
        old=read(SOURCE/detail["origin"]/"output.json")["result"]
        prior=read(SOURCE/"servers"/old["server"]/"start.json")["cmd"]
        start=BASE/"servers"/result["server"]/"start.json"
        expected=control(prior)+(["--reasoning-budget","0"] if arm=="zero" else [])
        require(control(read(start)["cmd"])==expected,"server command mismatch")
        body=read(folder/"response.bin")
        first=body["choices"][0]
        message=first["message"]
        require(first["finish_reason"]==result["finish_reason"] and message["content"]==result["text"]
                and body["usage"]==result["usage"] and (status=="truncated")== (first["finish_reason"]!="stop")
                and body["usage"]["completion_tokens"]<=ARMS[arm], "completion changed")
        answer=None
        if status=="ok":
            import json
            require(json.loads(message["content"])==result["data"] and result["data"]["answer"] in CHOICES,
                    "different answer")
            answer=result["data"]["answer"]
        output.append(dict(tid=tid,arm=arm,source=detail["source"],group=detail["group"],key=key,
               view=detail["view"],ref=a["log_ref"],attempt=aid,status=status,answer=answer,
               generation=body["usage"]["completion_tokens"],seconds=raw["duration_s"],
               auxiliary=bool(message.get("reasoning_content")),empty=not bool(result["text"]),
               wire=detail["wire"],response=result["response_sha256"],start=sha(start)))
    require(not records and len(output)==72, "incomplete evidence")
    return output


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=["prepare","run","audit"])
    a=p.parse_args()
    if a.step=="audit":
        output=audit()
        preserve(BASE/"audited.json",packed(output)+b"\n")
        print(Counter((r["arm"],r["status"]) for r in output))
    else:
        BASE.mkdir(parents=True,exist_ok=True)
        run(a.step=="run")
