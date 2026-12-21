"""CPU control for 015. Send the original GPU trial's 966 relationship requests unchanged."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path
import platform
import re
import shutil

from cpu_still import OUTPUT, EX, HERE, ROOT, g, setup, log, sha, require, models
from cpu_probe import server
from isolation.replay import payload_sha

SOURCE = EX/"015/runs/smoke-v1"
PINS = {
    "manifest.json":"cd4f020718d90a2bc81a200e2b92095b206d5744ffaeed07bbb4be06e29811ec",
    "tasks.jsonl":"c1b29f068cdfc580b9c371cd8cc653ffa912b6a88289af717d59cb790c4949ef",
    "artifacts.jsonl":"ad68a8dba32590d791b2637237119ae8ea1fce805e922799624e26838a2b6dc4",
}
TOTAL = {m+"/"+k:n for m in "GQ" for k,n in [("P",476),("F",6),("text",1)]}


def selected(folder,task):
    attempt = task["selected_attempt_id"]
    require(re.fullmatch("[a-f0-9]{32}",attempt),"bad attempt id")
    base = folder/"raw"/attempt[:2]/attempt
    require(base.resolve()==base,"redirected attempt")
    return base


def raw_input(base,stage,photo):
    if stage=="P":
        return (base/"crop.jpg").read_bytes()
    return photo if stage=="F" else None


def check_reply(base,answer,model):
    require(model in ("Q","G") and answer["server"].startswith(model+"-"),"wrong response model")
    body = (base/"response.bin").read_bytes()
    require(log.digest(body)==answer["response_sha256"],"HTTP response changed")
    from json import loads
    text = loads(body)["choices"][0]["message"]["content"]
    require(answer["text"]==text and answer["data"]==loads(text),"different parsed response")


def frozen():
    for name,key in PINS.items():
        require(sha(SOURCE/name)==key, "expected restored smoke-v1/"+name)
    original = log.read(SOURCE/"manifest.json")
    source, = original["config"]["sources"]
    photo = (ROOT/source["path"]).read_bytes()
    require(log.digest(photo)==source["sha256"],"different source photo")
    index = {row["path"]:row["sha256"] for row in log.stream_rows(SOURCE/"artifacts.jsonl")}
    cases = {}
    for task in log.stream_rows(SOURCE/"tasks.jsonl"):
        stage = task["stage"]
        if task["state"]!="finished" or stage not in {"P","F","text"}:
            continue
        tid = task["task_id"]
        require(task["outcome"]=="ok" and tid not in cases,"unexpected GPU result")
        base = selected(SOURCE,task)
        for name in ["input.json","output.json","response.bin"]+(["crop.jpg"] if stage=="P" else []):
            path = base/name
            require(sha(path)==index[path.relative_to(SOURCE).as_posix()],"changed archived file")
        spec = log.read(base/"input.json")
        answer = log.read(base/"output.json")
        require(log.digest([original["config_sha256"],spec])==answer["request_sha256"]==task["request_sha256"],
                "different request")
        raw = raw_input(base,stage,photo)
        require(spec["image_sha256"]==(log.digest(raw) if raw is not None else None),"source image mismatch")
        result = answer["result"]
        require(tid.startswith(f"link/{spec['model']}/{stage}/"),"wrong GPU task")
        check_reply(base,result,spec["model"])
        require(payload_sha(spec,raw)==result["payload_sha256"],"different serialized request")
        cases[tid] = dict(stage=stage, model=spec["model"], meta=task["meta"], base=base,
                          spec=spec, result=result, source=task["selected_attempt_id"])
    counts = Counter(c["model"]+"/"+c["stage"] for c in cases.values())
    require(counts==TOTAL,"wrong request sample")
    return source, photo, cases


def configuration(source, cases, threads):
    pins = {p.relative_to(ROOT).as_posix():sha(p) for p in [
        Path(__file__).resolve(), HERE/"cpu_probe.py", HERE/"cpu_still.py", HERE/"models.py",
        HERE/"cpu-files.json", EX/"015/sg_log.py", EX/"015/vision.py", EX/"015/graphs.py",
        EX/"015/isolation/replay.py"]}
    weights = {p.relative_to(ROOT).as_posix():a["sha256"] for m,p,a in models() if m in ("Q","G")}
    sequence = [(tid,c["source"],c["result"]["payload_sha256"]) for tid,c in cases.items()]
    return dict(device="cpu", threads=threads, sources=[source], source_hashes=PINS,
                order=["G","Q"], weights=weights, code=pins, requests=log.digest(sequence), counts=TOTAL)


def prepare(folder, config, source, cases):
    path = folder/"manifest.json"
    fp = log.digest(config)
    tag = dict(schema_version=1,run_id=folder.name,experiment="015-fixed-cpu",config_sha256=fp)
    if path.exists():
        data = log.read(path)
        require(all(data[k]==x for k,x in tag.items()) and data["config"]==config,
                "configuration changed, choose a new label")
    else:
        require(not any(p.name!="writer.lock" for p in folder.iterdir()),"nonempty trial directory")
        log.write(path, dict(**tag,created=log.utc(),config=config,
                             python=platform.python_version(),processor=platform.processor()))
    j = log.Journal(folder,fp)
    for tid,c in cases.items():
        j.plan(tid, c["model"]+"/"+c["stage"], c["stage"],source["id"],
               inputs=[c["result"]["payload_sha256"]],meta=dict(source_attempt=c["source"]))
    for t in j.tasks.values():
        if t["state"]=="finished":
            j.verify(t)
    require(j.tasks.keys()==cases.keys(),"foreign task")
    j.snapshot()
    return j


def infer(j,photo,cases,threads,name):
    todo = [(k,c) for k,c in cases.items() if c["model"]==name and j.tasks[k]["state"] in ("planned","running")]
    if not todo:
        return
    j.append("checks",stage=name,event="start",remaining=len(todo))
    with server(name,j.folder,threads) as service:
        for i,(tid,c) in enumerate(todo,start=1):
            raw = raw_input(c["base"],c["stage"],photo)
            spec = c["spec"]
            require(payload_sha(spec,raw)==c["result"]["payload_sha256"], "payload drift")
            def send(out):
                if c["stage"]=="P":
                    log.write(out/"crop.jpg",raw)
                result = service.call(out,spec,raw,c["stage"])
                require(result["payload_sha256"]==c["result"]["payload_sha256"],"sent a different request")
                return result
            j.execute(tid,spec,send,cacheable=False)
            if i%50==0:
                print(name,i,"/",len(todo),j.snapshot()["outcomes"],flush=True)
    j.append("checks",stage=name,event="end")
    print(name,j.snapshot()["outcomes"],flush=True)


def edge_summary(a,b,meta):
    records = [g.decode(result,meta) for result in (a,b)]
    old,new = [{g.edge_key(e) for e in record["edges"]} for record in records]
    return dict(same_text=a["text"]==b["text"],same_edges=old==new,both_empty=not (old or new),
                same_nonempty=bool(old) and old==new,gpu_only=bool(old) and not new,
                cpu_only=bool(new) and not old,both_nonempty_different=bool(old and new and old!=new),
                gpu_edges=len(old),cpu_edges=len(new),common_edges=len(old & new),
                gpu_issues=len(records[0]["issues"]),cpu_issues=len(records[1]["issues"]))


def evaluate(folder,photo,cases,fp):
    rows = {t["task_id"]:t for t in log.stream_rows(folder/"tasks.jsonl")}
    require(rows.keys()==cases.keys(),"different task sample")
    totals = defaultdict(Counter)
    details = []
    for tid,c in cases.items():
        t = rows[tid]
        require(t["state"]=="finished" and t["config_sha256"]==fp and
                t["meta"]==dict(source_attempt=c["source"]),"not finished or different input mapping")
        path = selected(folder,t)
        spec = log.read(path/"input.json")
        out = log.read(path/"output.json")
        require(spec==c["spec"] and out["request_sha256"]==log.digest([fp,spec])==t["request_sha256"]
                and out["outcome"]==t["outcome"],"wrong CPU record")
        raw = raw_input(path,c["stage"],photo)
        expected = c["result"]["payload_sha256"]
        require(payload_sha(spec,raw)==expected,"changed CPU request")
        values = dict(planned=1,ok=int(t["outcome"]=="ok"))
        if values["ok"]:
            result = out["result"]
            require(result["payload_sha256"]==expected,"different actual payload")
            check_reply(path,result,c["model"])
            values.update(edge_summary(c["result"],result,c["meta"]))
        key = c["model"]+"/"+c["stage"]
        totals[key].update(values)
        details.append(dict(task_id=tid,source=c["source"],attempt=t["selected_attempt_id"],payload=expected,
                            outcome=t["outcome"],**values))
    return dict(config_sha256=fp,planned=len(cases),groups=dict(totals),rows=details)


def run(folder,args):
    source,photo,cases = frozen()
    if args.verify:
        data = log.read(folder/"manifest.json")
        config = data["config"]
        require(data["experiment"]=="015-fixed-cpu" and data["run_id"]==folder.name and
                config==configuration(source,cases,config["threads"]) and
                log.digest(config)==data["config_sha256"],"unverified CPU run")
        for item in log.stream_rows(folder/"artifacts.jsonl"):
            path = (folder/item["path"]).resolve()
            require(path.is_relative_to(folder) and path.stat().st_size==item["size"] and
                    sha(path)==item["sha256"],"artifact changed")
    else:
        setup({"Q","G","cpu"},offline=True)
        config = configuration(source,cases,args.threads)
        journal = prepare(folder,config,source,cases)
        print("validated frozen requests",len(cases),log.digest(config),flush=True)
        if args.prepare_only:
            return
        require(shutil.disk_usage(folder).free>5*1024**3,"less than 5 GiB free")
        for name in config["order"]:
            infer(journal,photo,cases,args.threads,name)
    output = folder/"comparison.json"
    result = evaluate(folder,photo,cases,log.digest(config))
    if not output.exists() and not args.verify:
        log.write(output,result)
    require(log.read(output)==result,"report mismatch")
    print("verified",len(cases),"items",sum(r["ok"] for r in result["rows"]),"normal",output)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--threads", type=int,default=4)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args = cli.parse_args()
    require(re.fullmatch("[A-Za-z0-9_-]{1,32}",args.label) and args.threads>=1,"invalid trial settings")
    folder = OUTPUT/("cpu-"+args.label)
    require(folder.resolve()==folder and (not args.verify or (folder/"manifest.json").is_file()),"wrong trial")
    with ExitStack() as stack:
        if not args.verify and not args.prepare_only:
            stack.enter_context(log.lock(OUTPUT/"runner.lock"))
        stack.enter_context(log.lock(folder/"writer.lock"))
        run(folder,args)


if __name__=="__main__":
    main()
