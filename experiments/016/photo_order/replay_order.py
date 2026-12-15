"""Bind the new 56 replies to 28 existing R1 calls. Never open a parent with Journal."""
from collections import Counter
from trial import (Archive,EXP,HERE,ROOT,digest,lines,read,require,sha,rec,wire,metadata,source_plan)
import order_probe
from isolation.replay import check_server


def completed(path,n):
    summary = read(path/"summary.json")
    require(summary["run_id"]==path.name and summary["first_open"] is None and
            summary["logical_tasks"]==sum(summary["states"].values())==n and
            summary["attempts"]==summary["attempt_ends"] and
            not set(summary["states"])&{"planned","running"},
            f"wait for all stages of {path.name}")


def check_parent(group,parent,src,assets):
    settings = source_plan(group)
    cfg = src.cfg
    require(read(src.folder/"manifest.json")["split"]=="development" and
            src.name==parent["run"] and parent["plan"]==digest(settings) and
            cfg["selection"]=="fixed_"+parent["plan"][:20] and cfg["dataset"]==parent["dataset"] and
            cfg["sources"]==settings["photos"] and cfg["queries"]==settings["queries"] and
            cfg["conditions"]==settings["conditions"] and cfg["assets"]==assets,"parent configuration drift")
    for f in (EXP/"recognition.py",*(EXP.parent/"015"/p for p in ("sg_log.py","vision.py","run_core.py"))):
        require(cfg["code"][f.name]==sha(f),"changed recognition code "+f.name)
    expected = {c+"/"+s for s in parent["frames"] for c in cfg["conditions"]}
    queries = {f"D/{s}/{i}" for s in parent["frames"] for i in range(len(cfg["queries"]))}
    require(set(src.pred)==expected and set(src.tasks)==expected|queries and not any(
        t["state"] in ("planned","running") for t in src.tasks.values()),"unfinished parent")


def inspect(src,frame,tid,req,info,group):
    row = src.row(tid)
    task = src.tasks[tid]
    model = req["model"]
    require(row["condition"]==task["condition_id"] and task["unit_id"]==frame["id"] and
            not row.get("text") and task["state"]=="finished" and task["input_artifact_ids"]==[frame["sha256"]]
            and task["parent_task_ids"]==[] and "reused_from" not in task,"wrong trial "+tid)
    sent,out,ref,seconds = src.evidence(tid)
    require(sent==req,"request drift "+tid)
    if row["outcome"] in ("failed","interrupted"):
        require(not out and not row["nodes"] and not row["edges"],"failed task returned data")
        # Do not claim that an HTTP body was sent if the transaction never completed.
        return dict(group=group,frame_id=frame["frame_id"],condition="R1-"+model+"-"+info["arm"],
                    model=model,arm=info["arm"],run=src.name,task_id=tid,id=frame["id"],
                    sha256=frame["sha256"],outcome=row["outcome"],tokens=None,finish_reason=None,
                    seconds=seconds,request_sha256=task["request_sha256"],response_sha256=None,
                    output_sha256=sha(src.folder/ref),source_ref=ref,transport=info,
                    attempt=task["selected_attempt_id"],wire_evidence="unconfirmed",
                    probe=order_probe.probe("",model,info["layout"]),nodes=[],edges=[],issues=0)
    require(out.get("_outcome","ok")==row["outcome"],"wrong task outcome")
    item = order_probe.inspect(src,tid,info,model,frame,req)
    name = out["server"]
    folder = (src.folder/"servers"/name).resolve()
    require(folder.parent==src.folder/"servers","wrong server path")
    if out["http_status"]==200:
        body = read((src.folder/ref).with_name("response.bin"))
        check_server(model,name,read(folder/"start.json")["cmd"],read(folder/"props.json"),body["model"])
    else:
        require(row["outcome"]=="http_error","wrong HTTP status")
    return dict(item,group=group,frame_id=frame["frame_id"],attempt=task["selected_attempt_id"],
                wire_evidence="reconstructed" if info["arm"]=="baseline" else "captured")


def collect(cfg,plans,folder,runs):
    # Read only high-level completion summaries until both parents have closed all logical tasks.
    for parent in cfg["parents"].values():
        completed(runs/parent["run"],len(parent["frames"])*(len(rec.CONDITIONS)+len(rec.VOCAB)))
    completed(folder,56)
    trial = Archive(folder)
    require(trial.cfg==cfg and trial.name==cfg["run"] and
            read(folder/"manifest.json")["split"]=="development","wrong follow-up")
    assets = read(folder/"assets.json")
    require(set(trial.pred)==set(trial.tasks)=={q["task_id"] for q in plans} and
            len(trial.ends)==len(plans)==56,"missing or retried request")
    starts = Counter(a["task_id"] for a in trial.rows("attempts") if a["event"]=="start")
    require(starts==Counter(q["task_id"] for q in plans),"wrong attempt count")
    parents = {k:Archive(runs/p["run"]) for k,p in cfg["parents"].items()}
    by_id = {f["id"]:f for f in cfg["sources"]}
    rows,base = [],{}
    for group,src in parents.items():
        parent = cfg["parents"][group]
        check_parent(group,parent,src,assets)
        for ident in parent["frames"]:
            frame = by_id[ident]
            require(src.sources[ident]==frame,"different original frame")
            raw = src.raw(ident)
            for m in "QG":
                req = wire.request(m,raw,"baseline")
                info = req.pop("transport")
                tid = f"R1-{m}/{ident}"
                old = inspect(src,frame,tid,req,info,group)
                if old["wire_evidence"]!="unconfirmed":
                    ticket = wire.baseline_ticket(src,m,frame)
                    require(ticket["transport"]==info and ticket["response_sha256"]==old["response_sha256"],
                            "original response mismatch")
                base[tid] = old
                rows.append(old)
    require(len(base)==28,"baseline coverage")
    for q in plans:
        req,tid = q["request"],q["task_id"]
        parent = base[q["parent"]]
        t = trial.tasks[tid]
        require(parent["run"]==q["parent_run"] and parent["id"]==q["id"] and parent["group"]==q["group"]
                and parent["model"]==req["model"] and t["meta"]==metadata(q) and
                t["stage"]=="schema_order" and t["cacheable"] is False and
                parent["transport"]["wire_sha256"]==req["transport"]["baseline_sha256"] and
                req==wire.request(req["model"],trial.raw(q["id"]),req["transport"]["arm"]),"unpaired call")
        rows.append(inspect(trial,by_id[q["id"]],tid,req,req["transport"],q["group"]))
    require(len(rows)==len({(r["model"],r["arm"],r["id"]) for r in rows})==84,"missing/duplicate call")
    proof = dict(run=trial.name,config=trial.fp,assets=digest(assets),trial=trial.pin,
                 parents={k:dict(run=src.name,config=src.fp,files=src.pin) for k,src in parents.items()},
                 observed=digest(lines(rows)),outcomes=Counter(r["outcome"] for r in rows),
                 evidence=Counter(r["wire_evidence"] for r in rows))
    for src in [trial,*parents.values()]:
        src.check_pin()
    return rows,proof
