"""Recreate TUM recheck requests with fixed parent outputs, separately from the source run.

'check' regenerates requests, 'inputs' also checks the original PNGs, and only
'run' starts a server. 'score' verifies the independent journal and compares replies.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

import replay_recognition as replay
import tum_recheck as rc
from tum_recheck import td, ev, check, tsv, unique, write_or_verify

r = replay.r
ROOT = r.ROOT
PARENT = ROOT/".local/tum-recheck-repeats"


def trial(label, model):
    check(model in ("Q","G") and label and re.fullmatch("[a-z][a-z0-9-]{0,23}",label),"trial name")
    dest = PARENT/("verify-"+model.lower()+"-"+label)
    check(dest==dest.resolve() and dest.is_relative_to(ROOT) and not dest.is_symlink(),"redirected trial")
    return dest


def source(model,seq):
    items,_,_ = td.inputs()
    if not seq:
        folder = rc.HOME/"pilot"
        frames = {v["frame"] for v in rc.gl.read_table(rc.gate.BASE/"pilot/frames.tsv")}
        items = [s for s in items if s["frame_id"] in frames]
        jobs,raw = rc.pilot_block()
        jobs = [t for t in jobs if t["condition"] in rc.methods(model)]
        raw = [a for a in raw if a["request"]["model"]==model]
        check(len(frames)==len(items)==6,"changed pilot")
        run = rc.PILOT
    else:
        check(1<=seq<=6,"sequence out of range")
        clip = td.ORDER[seq-1]
        folder = rc.HOME/model/clip
        items = [s for s in items if s["clip_id"]==clip]
        check(len(items)==td.CLIPS[clip] and (folder/"tasks.tsv").is_file(),"unpublished sequence "+str(seq))
        jobs,raw = ev.block(folder,False)
        run = td.RUN
    rc.rows_for(jobs,items,run,model)
    replay.validate(raw,jobs)
    diag = unique((z for z in td.rows(folder/"outcomes.tsv.gz") if z["model"]==model),"task")
    check(set(diag)=={(t["task"],)for t in jobs},"outcome table changed")
    records = unique(raw,"task")
    for item,parents in rc.parents_for(items,not seq,True):
        states = {k:(p["outcome"],len(p["nodes"])) for k,p in parents.items()}
        for cond in rc.methods(model):
            task = cond+"/"+item["id"]
            old = diag[task,]
            kind,reason,_ = rc.gate.route(cond,states)
            check((old["kind"],old["reason"],old["source"],old["frame"])==
                  (kind,reason,item["sha256"],item["frame_id"]),"route differs")
            if kind!="reply":
                check((task,) not in records,"unexpected response")
                continue
            rec = records[task,]
            rc.verify_input(cond,rec,parents,item["sha256"])
            check(rec["payload"]==old["payload"] and rec["attempt"]==old["attempt"] and
                  r.digest(rec["raw"].encode())==old["response"],"wrong reference")
            candidates,_ = r.merge([(k,parents[k]["nodes"])for k in r.upstream(cond)])
            check(len(candidates)==int(old["candidates"]),"changed candidates")
            yield dict(item=item,old=old,request=rec["request"],candidates=candidates)


def plan(model,seqs,conditions=(),frames=(),pixels=False):
    check(seqs and len(set(seqs))==len(seqs) and (0 not in seqs or len(seqs)==1),"choose pilot or unique recordings")
    check(set(conditions)<=set(rc.methods(model)),"wrong condition for model")
    result = {}
    for seq in sorted(seqs):
        for q in source(model,seq):
            row = q["old"]
            if (conditions and row["condition"] not in conditions) or (frames and row["frame"] not in frames):
                continue
            if pixels:
                rc.audit.verify_pixels(q["item"],q["request"],row["payload"])
            check(row["task"] not in result,"repeated task")
            result[row["task"]] = q
    check(result and set(frames)<={q["old"]["frame"] for q in result.values()} and
          set(conditions)<={q["old"]["condition"] for q in result.values()},"selection has no sent reference")
    return result


def settings(model,jobs):
    from models import models
    weights = {p.name:info["sha256"] for m,p,info in models() if m==model}
    code = [Path(__file__),Path(r.__file__),Path(r.v.__file__),r.HERE.parent/"015/sg_log.py"]
    return dict(model=model,weights=weights,runtime=r.sha(Path(__file__).with_name("runtime-files.json")),
                code={p.name:r.sha(p) for p in code},
                jobs=[dict(task=k,attempt=q["old"]["attempt"],reference=q["old"]["response"],
                           payload=q["old"]["payload"],request=r.digest(q["request"]))for k,q in jobs.items()])


def prepare(folder,model,jobs,create):
    config = settings(model,jobs)
    pin = r.digest(config)
    file = folder/"manifest.json"
    if file.exists() or not create:
        check(r.read(file)==dict(config=config,config_sha256=pin),"configuration or selection changed")
    else:
        check(not any(x.name!="writer.lock" for x in folder.iterdir()),"use a fresh trial")
        r.write(file,dict(config=config,config_sha256=pin))
    j = r.Journal(folder,pin)
    if create:
        for key,q in jobs.items():
            t = q["old"]
            j.plan(key,t["condition"],"verify",q["item"]["id"],inputs=[t["source"],t["payload"]],
                   meta=dict(original=t["attempt"],original_response=t["response"]))
    check(set(j.tasks)==set(jobs),"task list changed or incomplete")
    return j


def infer_pending(j,model,jobs,server_factory):
    todo = [k for k in jobs if j.tasks[k]["state"] in ("planned","running")]
    if not todo:
        return
    with server_factory(model,j.folder).running() as server:
        for index,key in enumerate(todo,1):
            q = jobs[key]
            raw = (ROOT/q["item"]["path"]).read_bytes()
            check(r.digest(raw)==q["old"]["source"],"changed input before execution")
            def call(dest):
                answer = r.visual(server,dest,q["request"],raw,"graph",q["candidates"])
                check(answer["payload_sha256"]==q["old"]["payload"],"wrong payload")
                return answer
            j.execute(key,q["request"],call,cacheable=False)
            state = j.tasks[key]
            check(state.get("outcome") in ("ok","invalid","truncated"),"inspect failed request "+key)
            print(index,"/",len(todo),key,state["outcome"],flush=True)
    j.snapshot()


def compare(j,jobs):
    out = []
    seen = {q["old"]["attempt"] for q in jobs.values()}
    for key,q in jobs.items():
        t = j.tasks[key]
        a = q["old"]
        check(t["state"]=="finished" and t["request_sha256"]==r.digest([j.fingerprint,q["request"]]),
              "incomplete or changed trial "+key)
        uid = t["selected_attempt_id"]
        check(uid not in seen and re.fullmatch("[0-9a-f]{32}",uid),"attempt reused")
        seen.add(uid)
        path = j.folder/"raw"/uid[:2]/uid
        check(path==path.resolve() and r.read(path/"input.json")==q["request"],"different request")
        j.verify(t)
        b = r.read(path/"output.json")
        result = b["result"]
        wire = (path/"response.bin").read_bytes()
        check(result and result["response_sha256"]==r.digest(wire) and result["payload_sha256"]==a["payload"],
              "wrong trial response")
        obj = json.loads(wire)
        z = replay.message(q["request"],obj)
        end = obj["choices"][0]["finish_reason"]
        usage = obj["usage"]
        p,g = usage["prompt_tokens"],usage["completion_tokens"]
        cap,ctx = int(a["cap"]),int(a["context"])
        check(Path(obj["model"].replace("\\","/")).name==rc.timing.MODELS[a["model"]]
              and obj["system_fingerprint"]=="b13056-d7e1e799b","wrong model or runtime")
        bound = rc.timing.finish_limit(end,z["outcome"],g,cap,p,ctx)
        check(z["outcome"]==b["outcome"]==t["outcome"] and p+g<=ctx and g<=cap,"inconsistent outcome")
        body = r.digest(obj["choices"][0]["message"]["content"].encode())
        nodes,edges = int(z["nodes"] or 0),int(z["edges"] or 0)
        new = z["outcome"]
        if new=="ok":
            new = "edges" if edges else "nodes" if nodes else "empty"
        out.append(dict(frame=a["frame"],condition=a["condition"],original=a["attempt"],trial=uid,
                        same_body=int(a["body"]==body),status_before=a["status"],status_after=new,
                        boundary_before=a["boundary"],boundary_after=bound,finish=end,
                        tokens_before=a["generated"],tokens_after=g,prompt_before=a["prompt"],prompt_after=p,
                        cap=cap,context=ctx,nodes_before=a["nodes"],nodes_after=nodes,
                        edges_before=a["edges"],edges_after=edges,payload=a["payload"],body=body,
                        response=result["response_sha256"]))
    return out


def execute(action,model,jobs,label):
    folder = trial(label,model)
    check(action in ("run","score"),"unknown action")
    if action=="run":
        import infer
        import torch
        check(torch.cuda.is_available(),"use a CUDA environment")
        infer.portable()
        check(infer.vision is r.v,"wrong vision module")
        with r.lock(ROOT/".local/scenegraph.gpu.lock"), r.lock(folder/"writer.lock"):
            j = prepare(folder,model,jobs,True)
            if any(t["state"] in ("planned","running")for t in j.tasks.values()):
                from models import models
                for m,p,ref in models():
                    if m==model:
                        check(p.is_file() and r.sha(p)==ref["sha256"],"restore model and projector "+model)
                infer_pending(j,model,jobs,r.v.Server)
    check((folder/"manifest.json").is_file(),"no trial with this name")
    with r.lock(folder/"writer.lock"):
        j = prepare(folder,model,jobs,False)
        out = compare(j,jobs)
        write_or_verify(folder/"analysis",{"paired.tsv":tsv(out)},True)
        print(folder,len(out),"requests,",sum(x["same_body"] for x in out),"identical texts")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("check","inputs","run","score"))
    p.add_argument("model",choices=("Q","G"))
    source_group = p.add_mutually_exclusive_group(required=True)
    source_group.add_argument("--pilot",action="store_true")
    source_group.add_argument("--sequence",type=int,choices=range(1,7),nargs="+")
    p.add_argument("--condition",nargs="+")
    p.add_argument("--frame",nargs="+",help="e.g. freiburg1_desk:00000300")
    p.add_argument("--label")
    args = p.parse_args()
    tasks = plan(args.model,args.sequence or [0],args.condition or (),args.frame or (),args.action in ("inputs","run"))
    print(len(tasks),"submitted requests",dict(Counter(q["old"]["condition"]for q in tasks.values())))
    if args.action in ("run","score"):
        execute(args.action,args.model,tasks,args.label)
