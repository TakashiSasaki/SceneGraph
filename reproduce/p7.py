"""Small CPU trial for the P7 bottle. Model the recorded candidate sets, never the GPU queue."""
import argparse
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import io
import json
import platform
import re
import sys
from PIL import Image

from cpu_fixed import OUTPUT, HERE, EX, ROOT, log, models, setup, server, require, selected, payload_sha
import storage_case as case

sys.path[:0] = [str(EX/"016/scope_grid/grouping"),str(EX/"016")]
import arrange
import staged as st

# Same label list as experiments/016/stage_audit/parent_context.py.
HOLDERS = frozenset("box drawer compartment container bin tray basket cabinet room table desk crate shelf rack case".split())
TARGET = "n193"
PARENT = "n2268"
OUTER = "n2748"
ORDER = ("G","Q")
PLAN = case.DIR/"design.json"


def holder(n):
    return n["kind"] in ("area","furniture","container") or bool(
        HOLDERS.intersection(re.findall(r"[a-z]+",n["label"].casefold())))


def groups(nodes):
    # The first ten layouts were defined in the earlier grouping study.
    # Select the group containing the known bottle; do not look up its parent.
    for order,extra,layout in arrange.layouts(nodes,st,holder):
        (main,aux), = [(a,b) for a,b in layout if TARGET in a]
        if (order,extra)==("registered","same"):
            frozen = main
            require(not aux and len(main)==12,"unexpected original group")
        yield "layout",order+"-"+extra,main,aux
    # Separate, answer-informed diagnostic controls. Never include in a blind score.
    yield "control","group-inner",frozen,[PARENT]
    yield "control","group-outer",frozen,[OUTER]
    yield "control","single-inner",[TARGET],[PARENT]
    yield "control","single-outer",[TARGET],[OUTER]
    yield "control","inner-first",[TARGET],[PARENT,OUTER]
    yield "control","outer-first",[TARGET],[OUTER,PARENT]


def request(model,view,main,aux,lookup,photo,image):
    require(TARGET in main and len(main)<=12 and len(aux)<=3 and
            len(set(main+aux))==len(main+aux),"invalid group")
    scope = [lookup[k] for k in main+aux]
    full = [0,0,*image.size]
    rect = list(st.dx.crop_rectangle(image.size,[n["bbox"] for n in scope],.12)) if view=="local" else full
    raw = photo if rect==full else st.dx._region(image,rect)
    shown = [dict(n,bbox=st.local_box(n["bbox"],rect,image.size)) for n in scope]
    query = st.base.graph_request(model,raw,shown)
    query["prompt"] += (" Only these IDs are primary subjects: "+log.packed(sorted(main)).decode()+
        ". Other candidates can be parents. For each child select at most one directly observed "
        "immediate parent. Never point at itself. Use no edge if uncertain. Return each kept ID once.")
    return dict(query,rect=rect,stage="relationships"),raw,scope


def design():
    ref,pool,_,_ = case.collect()
    nodes = pool["nodes"]
    mapped = case.metric.typed_assignment(nodes,list(ref.values()))
    ids = [mapped[k]["id"] for k in ("focus","small1","inner1")]
    require(ids==[TARGET,PARENT,OUTER] and ref["focus"]["parent"]=="small1"
            and ref["small1"]["parent"]=="inner1","wrong reference")
    lookup = {n["id"]:n for n in nodes}
    photo = (case.DIR/"room.png").read_bytes()
    layouts = list(groups(nodes))
    jobs = {}
    with Image.open(io.BytesIO(photo)) as source:
        img = source.convert("RGB")
        for model in ORDER:
            for arm,group,main,aux in layouts:
                for view in ("global","local"):
                    spec,raw,scope = request(model,view,main,aux,lookup,photo,img)
                    key = f"{model}/{group}/{view}"
                    payload = payload_sha(spec,raw)
                    if group=="registered-same" and model=="G":
                        require(spec==log.read(case.DIR/(view+"-input.json")) and
                            payload==log.read(case.DIR/(view+"-output.json"))["result"]["payload_sha256"],
                            "request differs from GPU original")
                    alt = [n["id"] for n in scope if case.metric.category(n)=="box" and
                           case.metric.iou(n["bbox"],ref["small1"]["bbox"])>=.50]
                    meta = dict(task=key,arm=arm,model=model,group=group,view=view,primary=main,extra=aux,
                                parent_shown=PARENT in main+aux,compatible_ids=alt,rect=spec["rect"],
                                image=spec["image_sha256"],payload=payload)
                    jobs[key] = (meta,spec,raw,scope)
    require(len(jobs)==64 and len(layouts)==16,"wrong design")
    return jobs,ref


def config(jobs,threads):
    sources = [case.DIR/"room.png",case.DIR/"pool.json.gz",HERE/"graphs/r22-reference.jsonl.gz",PLAN]
    code = [Path(__file__).resolve(),Path(arrange.__file__),Path(st.__file__),Path(st.base.__file__),
            Path(st.dx.__file__),Path(st.v.__file__),Path(case.metric.__file__),Path(log.__file__),
            HERE/"storage_case.py",HERE/"models.py",HERE/"cpu_probe.py",HERE/"cpu-files.json",
            HERE/"cpu_fixed.py",HERE/"cpu_still.py",EX/"015/isolation/replay.py",EX/"016/render3d_eval/scoring.py"]
    pins = {p.relative_to(ROOT).as_posix():log.sha(p) for p in sources+code}
    weights = {p.relative_to(ROOT).as_posix():meta["sha256"] for m,p,meta in models() if m in ORDER}
    return dict(threads=threads,device="cpu",order=list(ORDER),files=pins,weights=weights,
                frame=case.FRAME,jobs=log.digest([job[0] for job in jobs.values()]))


def prepare(folder,jobs,cfg):
    head = dict(schema_version=1,run_id=folder.name,config_sha256=log.digest(cfg),
                config=cfg,experiment="016-cpu-p7")
    manifest = folder/"manifest.json"
    if manifest.exists():
        data = log.read(manifest)
        require(all(data.get(k)==v for k,v in head.items()),"configuration changed, choose another label")
    else:
        require(not any(p.name!="writer.lock" for p in folder.iterdir()),"nonempty run")
        log.write(manifest,dict(**head,created=log.utc(),python=platform.python_version(),system=platform.platform()))
    j = log.Journal(folder,head["config_sha256"])
    for tid,(meta,_,_,_) in jobs.items():
        j.plan(tid,tid,"relationships",case.FRAME,inputs=[meta["image"],meta["payload"]],meta=meta)
    require(j.tasks.keys()==jobs.keys(),"different plan")
    for task in j.tasks.values():
        if task["state"]=="finished":
            j.verify(task)
    j.snapshot()
    return j


def infer(j,jobs,threads):
    for model in ORDER:
        pending = [(tid,x) for tid,x in jobs.items() if x[0]["model"]==model and
                   j.tasks[tid]["state"] in ("planned","running")]
        if not pending:
            continue
        with server(model,j.folder,threads) as srv:
            j.append("checks",stage=model,event="start",server=srv.folder.name,remaining=len(pending))
            for tid,(meta,spec,raw,scope) in pending:
                def send(folder):
                    if meta["image"]!=log.sha(case.DIR/"room.png"):
                        log.write(folder/"crop.jpg",raw)
                    result = st.base.visual(srv,folder,spec,raw,"relationships",scope)
                    require(result["payload_sha256"]==meta["payload"],"payload drift")
                    return result
                j.execute(tid,spec,send,cacheable=False)
                print(tid,j.tasks[tid]["outcome"],flush=True)
        j.append("checks",stage=model,event="end")
    j.snapshot()


def interpret(model,reply,scope,ref):
    # Use only edges accepted by the 016 decoder. Invalid replies count as failures.
    data = reply.get("data")
    if data is None:
        return None
    try:
        graph = st.base.decode(model,data,scope)
    except (ValueError,KeyError,TypeError,AttributeError,IndexError):
        return None
    require(all(graph[k]==reply[k] for k in ("nodes","edges","issues")),"changed graph decoder")
    nodes = {n["id"]:n for n in graph["nodes"]}
    edges = [e for e in graph["edges"] if e["subject_id"]==TARGET]
    inside = [e["object_id"] for e in edges if e["predicate"]=="inside"]
    correct = [k for k in inside if case.metric.category(nodes[k])=="box" and
               case.metric.iou(nodes[k]["bbox"],ref["small1"]["bbox"])>=.50]
    child_ok = TARGET in nodes and case.metric.category(nodes[TARGET])=="bottle"
    owner_ok = PARENT in nodes and case.metric.category(nodes[PARENT])=="box"
    parents = {e["object_id"] for e in edges if e["predicate"] in case.metric.PARENTS}
    direct = PARENT in inside
    reverse = any(e["subject_id"]==PARENT and e["object_id"]==TARGET and e["predicate"]=="inside"
                  for e in graph["edges"])
    return dict(child_retained=TARGET in nodes, parent_retained=PARENT in nodes, child_typed=child_ok,
                parent_typed=owner_ok, exact=direct, reverse=reverse, outer=OUTER in inside,
                typed=direct and child_ok and owner_ok, compatible=bool(correct) and child_ok,
                unique=direct and child_ok and owner_ok and parents=={PARENT}, inside=inside, parents=sorted(parents),
                edges=edges, issues=len(graph["issues"]))


def evaluate(folder,jobs,ref,cfg):
    head = log.read(folder/"manifest.json")
    fp = log.digest(cfg)
    require(head["config_sha256"]==fp and head["config"]==cfg and head["experiment"]=="016-cpu-p7"
            and head["run_id"]==folder.name,"different configuration")
    for item in log.stream_rows(folder/"artifacts.jsonl"):
        path = (folder/item["path"]).resolve()
        require(path.is_relative_to(folder) and item["size"]==path.stat().st_size
                and log.sha(path)==item["sha256"],"corrupt record")
    tasks = {r["task_id"]:r for r in log.stream_rows(folder/"tasks.jsonl")}
    require(tasks.keys()==jobs.keys(),"task set")
    results,totals = [],{}
    for key,(meta,spec,raw,scope) in jobs.items():
        task = tasks[key]
        require(task["state"]=="finished" and task["meta"]==meta and task["config_sha256"]==fp,"incomplete trial")
        base = selected(folder,task)
        output = log.read(base/"output.json")
        require(log.read(base/"input.json")==spec and output["request_sha256"]==task["request_sha256"]
                ==log.digest([fp,spec]) and output["outcome"]==task["outcome"],"record changed")
        if meta["image"]!=log.sha(case.DIR/"room.png"):
            require((base/"crop.jpg").read_bytes()==raw,"crop changed")
        r = output["result"] or {}
        if "response_sha256" in r:
            body = (base/"response.bin").read_bytes()
            require(log.digest(body)==r["response_sha256"] and r["payload_sha256"]==meta["payload"] and
                    r["server"].startswith(meta["model"]+"-"),"wrong input, response or model")
            if "text" in r:
                require(json.loads(body)["choices"][0]["message"]["content"]==r["text"],"changed reply")
            if "data" in r:
                require(json.loads(r["text"])==r["data"],"changed parsed result")
        view = interpret(meta["model"],r,scope,ref)
        ok = task["outcome"]=="ok"
        require((view is not None)==ok and (not ok or "response_sha256" in r),"unexpected decoder outcome")
        row = dict(task=key,attempt=task["selected_attempt_id"],outcome=task["outcome"],result=view,
                   seconds=r.get("seconds"),tokens=r.get("usage"),reason=r.get("error") or output.get("error"))
        results.append(row)
        counts = totals.setdefault(meta["model"]+"/"+meta["arm"],Counter())
        counts.update(planned=1,ok=int(ok),shown=int(meta["parent_shown"]),possible=int(bool(meta["compatible_ids"])))
        counts.update({k:int((view or {}).get(k,False)) for k in ("exact","typed","compatible","unique","outer","reverse")})
    return dict(config_sha256=fp,counts=totals,rows=results)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",nargs="?")
    cli.add_argument("--threads",type=int,default=4)
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--save-design",action="store_true")
    modes.add_argument("--verify",action="store_true")
    modes.add_argument("--prepare-only",action="store_true")
    args = cli.parse_args()
    jobs,ref = design()
    design_rows = [j[0] for j in jobs.values()]
    if args.save_design and not PLAN.exists():
        with PLAN.open("x",encoding="utf8",newline="\n") as fp:
            json.dump(design_rows,fp,ensure_ascii=False,indent=2,sort_keys=True)
            fp.write("\n")
    require(log.read(PLAN)==design_rows,"design changed")
    print("confirmed",len(jobs),"requests",log.digest(design_rows),flush=True)
    if args.save_design or (args.label is None and not (args.verify or args.prepare_only)):
        return
    require(re.fullmatch("[A-Za-z0-9_-]{1,32}",args.label or "") and args.threads>0,"supply a valid label")
    folder = OUTPUT/("cpu-p7-"+args.label)
    require(folder.resolve()==folder,"redirected trial")
    if args.verify:
        threads = log.read(folder/"manifest.json")["config"]["threads"]
        result = evaluate(folder,jobs,ref,config(jobs,threads))
    else:
        with log.lock(OUTPUT/"runner.lock"),log.lock(folder/"writer.lock"):
            setup({"Q","G","cpu"},offline=True)
            cfg = config(jobs,args.threads)
            j = prepare(folder,jobs,cfg)
            if args.prepare_only:
                return
            infer(j,jobs,args.threads)
            result = evaluate(folder,jobs,ref,cfg)
            if not (folder/"comparison.json").exists():
                log.write(folder/"comparison.json",result)
    require(log.read(folder/"comparison.json")==result,"changed report")
    print(json.dumps(result["counts"],sort_keys=True))
    print("comparison",log.digest(result))


if __name__=="__main__":
    main()
