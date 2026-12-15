"""015 oracle-selected dev8 prediction boxes. Never part of a normal graph, ranking, or freeze."""
import argparse
from collections import Counter
import re
from pathlib import Path
from baseline import (HERE, EXP, CONDITIONS, DIRECT, MODES, REPORT, SRC, collect, digest, packed, read,
                      require, sha, variants, first, classify, ec, load_evidence, payload_sha)
from sg_log import ROOT, Journal, lock, write, utc
from run_core import monitor, check_model_files
import vision


def jobs(units):
    for m in "QG":
        for u in units:
            if u["spec"]["model"] != m:
                continue
            for mode,req,meta in variants(u["spec"],u["meta"]):
                code = "pair-role-"+m+"-"+mode
                key = code+"/"+u["id"]
                yield dict(id=key,code=code,unit=u,mode=mode,spec=req,meta=meta,model=m)


def index(j):
    u = j["unit"]
    return dict(task=j["id"],mode=j["mode"],model=j["model"],case=u["id"],ident=u["gt"]["id"],
                parent=u["parent"],parent_response=u["original"]["artifact"],display=j["meta"]["display"],
                image_sha256=j["spec"]["image_sha256"],wire_sha256=payload_sha(j["spec"],u["data"]),
                spec_sha256=digest(j["spec"]),meta_sha256=digest(j["meta"]),
                action="reference" if j["mode"]=="original" else "new_request")


def protocol(s,units,matrix):
    rows = [index(j) for j in jobs(units)]
    unique = {r["task"] for r in rows}
    require(len(rows)==len(unique)==4*len(units),"duplicated planned task")
    # The server alias on the wire is "local" for both Q and G.
    require(len({(r["model"],r["wire_sha256"]) for r in rows})==len(rows),"request collision")
    require(all(r["first_status"]=="ok" for r in (u["original"] for u in units)),
            "unexpected failed initial call; review failure table first")
    cfg = dict(scope="post-hoc development oracle selection only",phase="dev8",normal_condition=False,
               training=False,independent=False,response_cache=False,
               parent=s.fp,parent_run=s.run_id,parent_events=s.seq,parent_manifest=sha(SRC/"manifest.json"),
               original_report=sha(REPORT),sources=s.config["sources"],weights=s.config["weights"],
               conditions=CONDITIONS,prompt_addition=DIRECT,modes=MODES,pairs=len(units),
               original_evidence_sha256=digest([u["original"] for u in units]),
               coverage_sha256=digest(matrix),planned_sha256=digest(rows),
               code={p.relative_to(EXP).as_posix():sha(p) for p in
                     [HERE/"probe.py",HERE/"baseline.py",EXP/"role_probe.py",EXP/"graphs.py",
                      EXP/"vision.py",EXP/"run_core.py",EXP/"sg_log.py",EXP/"isolation/replay.py"]})
    return cfg,rows


def bound_inputs(j):
    return [j["spec"]["image_sha256"],j["unit"]["original"]["artifact"]]


def reserve(journal,work):
    for j in work:
        journal.plan(j["id"],j["code"],"P",j["unit"]["gt"]["id"],inputs=bound_inputs(j),meta=j["meta"])
    require(set(journal.tasks)=={j["id"] for j in work},"different planned jobs")


def execute(journal,server,item):
    data,spec = item["unit"]["data"],item["spec"]
    def call(folder):
        write(folder/"crop.jpg",data)
        return server.call(folder,spec,data,"P")
    journal.execute(item["id"],spec,call,cacheable=False)


def infer(dest,cfg,units,rows):
    work = [j for j in jobs(units) if j["mode"]!="original"]
    dest.mkdir(exist_ok=True,parents=True)
    with lock(ROOT/".local/scenegraph.gpu.lock"),lock(dest/"writer.lock"):
        require(cfg["weights"]==check_model_files(),"runtime or model changed")
        fp = digest(cfg)
        mpath = dest/"manifest.json"
        if mpath.exists():
            prev = read(mpath)
            require(prev["config"]==cfg and prev["config_sha256"]==fp and prev["run_id"]==dest.name,
                    "diagnostic config changed")
        else:
            write(mpath,dict(run_id=dest.name,experiment="015-dev8-pair-roles",config_sha256=fp,
                             config=cfg,created=utc()))
        plan = dest/"plan.json"
        if plan.exists():
            require(read(plan)==rows,"different request list")
        else:
            write(plan,rows)
        journal = Journal(dest,fp)
        reserve(journal,work)
        print(journal.snapshot(),flush=True)
        for m in "QG":
            pending = [j for j in work if j["model"]==m and journal.tasks[j["id"]]["state"] in ("planned","running")]
            if not pending:
                continue
            with monitor(journal,m),vision.Server(m,dest).running() as server:
                for i,item in enumerate(pending,1):
                    execute(journal,server,item)
                    if i%10==0 or i==len(pending):
                        print(m,i,len(pending),journal.snapshot()["outcomes"],flush=True)
        print(journal.snapshot(),flush=True)


def replay(dest,cfg,units,rows):
    s = ec.Snapshot(dest)
    require(s.config==cfg and read(dest/"manifest.json")["experiment"]=="015-dev8-pair-roles"
            and read(dest/"plan.json")==rows,"changed run")
    load_evidence(s)
    work = [j for j in jobs(units) if j["mode"]!="original"]
    require(set(s.tasks)=={j["id"] for j in work},"missing tasks")
    result = []
    for j in work:
        key,u = j["id"],j["unit"]
        t = s.tasks[key]
        require(t["state"]=="finished" and not t.get("cacheable") and "reused_from" not in t
                and t["condition_id"]==j["code"] and t["unit_id"]==u["gt"]["id"] and not t["parent_task_ids"]
                and t["input_artifact_ids"]==bound_inputs(j),"wrong or pending task "+key)
        proof,answer = first(s,key,j["spec"],u["data"],j["meta"])
        result.append(dict(proof,**classify(u,j["spec"],j["meta"],answer),
                           mode=j["mode"],case=u["id"],conditions=u["conditions"]))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=["check","initial","run","score"])
    p.add_argument("name",nargs="?",default="dev8-roles-v1")
    p.add_argument("--verify",action="store_true",help="compare a saved report byte for byte")
    args = p.parse_args()
    require(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,63}",args.name),"invalid name")
    dest = HERE/".local"/"runs"/args.name
    require(dest.resolve()==dest and (not args.verify or args.stage in ("initial","score")),"wrong invocation")
    s,units,matrix = collect()
    cfg,rows = protocol(s,units,matrix)
    print("post-hoc dev8 only",len(matrix),"image/conditions",len(units),"pairs",
          Counter(r["model"] for r in rows if r["action"]=="new_request"),digest(cfg),flush=True)
    if args.stage=="check":
        return
    from pair_report import report
    result = []
    if args.stage=="run":
        infer(dest,cfg,units,rows)
    if args.stage in ("run","score"):
        result = replay(dest,cfg,units,rows)
    report(args.name if result else "initial",cfg,rows,matrix,units,result,args.verify)


if __name__=="__main__":
    main()
