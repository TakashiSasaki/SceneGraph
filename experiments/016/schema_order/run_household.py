"""Pre-expand 18 requests. Only the explicit execute stage can start a model."""
import argparse

from order_transport import (Archive, FOLDER, HERE, ROOT, RUN, baseline, digest, lines, materialize,
                             packed, read, rec, require, send, write)
from order_probe import audit, score


def freeze(folder, files, create):
    for name,data in files.items():
        file = folder/name
        if create and not file.exists():
            folder.mkdir(exist_ok=True,parents=True)
            with file.open("xb") as stream:
                stream.write(data)
        require(file.is_file() and file.read_bytes() == data, "missing or changed " + str(file))


def setup(folder, config, planned, init):
    fp = digest(config)
    manifest = folder/"manifest.json"
    if init and not manifest.exists():
        write(manifest,dict(run_id=RUN, config=config, config_sha256=fp, experiment="016",
                            split="development", created=rec.utc()))
    require(folder.name == RUN and read(manifest)["config"]==config
            and read(manifest)["config_sha256"]==fp and read(manifest)["run_id"]==RUN, "wrong journal")
    journal = rec.Journal(folder,fp)
    if not init:
        require(set(journal.tasks)=={p["task_id"] for p in planned}, "prepare the complete journal first")
    for p in planned:
        req = p["request"]
        journal.plan(p["task_id"], p["condition"], "schema_order", p["id"],
                     inputs=[req["image_sha256"]], meta=dict(parent=p["parent"], request_hash=digest(req),
                                                            **req["transport"]))
    require(len(journal.tasks)==config["planned"]==18, "incomplete expansion")
    return journal


def export(journal, config, planned):
    by_id = {f["id"]:f for f in config["sources"]}
    output = []
    for p in planned:
        tid = p["task_id"]
        current = journal.tasks[tid]
        if current["state"] in ("planned","running"):
            continue
        result = journal.result(tid) or {}
        output.append(dict(**journal.base, **by_id[p["id"]], task_id=tid, condition=p["condition"],
                           outcome=current["outcome"], source_ref=journal.artifacts[current["response_artifact_id"]]["path"],
                           nodes=result.get("nodes",[]), edges=result.get("edges",[])))
    write(journal.folder/"predictions.jsonl",lines(output))
    return journal.snapshot()


def run_model(journal, config, planned, server):
    by_id = {f["id"]:f for f in config["sources"]}
    for p in planned:
        req,tid = p["request"],p["task_id"]
        if req["model"] != server.m:
            continue
        frame = by_id[p["id"]]
        raw = (ROOT/frame["path"]).read_bytes()
        require(digest(raw)==frame["sha256"]==req["image_sha256"], "image drift "+tid)
        journal.execute(tid,req,lambda folder:send(server,folder,req,raw),cacheable=False)
        export(journal,config,planned)
        print(tid,journal.tasks[tid].get("outcome"),flush=True)


def execute(journal, config, planned, model):
    # Never touch the GPU lock until the six source payloads have been verified.
    _, tickets = baseline(config)
    freeze(journal.folder,{"baseline.jsonl":lines(tickets)},True)
    wanted = [m for m in config["models"] if model in ("all",m) and any(
              p["request"]["model"]==m and journal.tasks[p["task_id"]]["state"] in ("planned","running")
              for p in planned)]
    if not wanted:
        print("No pending requests",export(journal,config,planned)["outcomes"])
        return
    with rec.lock(ROOT/".local/scenegraph.gpu.lock"):
        require(digest(rec.check_model_files())==config["assets_sha256"], "model/runtime asset change")
        for m in wanted:
            journal.append("checks",stage=m,event="start")
            try:
                with rec.monitor(journal,m),rec.v.Server(m,journal.folder).running() as server:
                    run_model(journal,config,planned,server)
            finally:
                journal.append("checks",stage=m,event="end")
                print(export(journal,config,planned)["outcomes"],flush=True)


def replay(folder, config, plans, stage):
    src,tickets = baseline(config)
    freeze(folder,{"baseline.jsonl":lines(tickets)},False)
    results, files = audit(config,plans,src,tickets,Archive(folder))
    reports = HERE/"reports"
    freeze(reports,files,stage=="audit")
    print("Verified original and trial responses",len(results),digest(files["responses.jsonl"]))
    if stage in ("score","verify"):
        summary = score(results,read(reports/"audit.json"))
        freeze(reports,summary,stage=="score")
        print(summary["cases.tsv"].decode(),end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=("prepare","check","execute","audit","score","verify"))
    parser.add_argument("--model",choices=("Q","G","all"),default="all")
    args = parser.parse_args()
    require(args.stage=="execute" or args.model=="all", "model filter only supported with execute")
    config, planned = materialize()
    init = args.stage=="prepare"
    freeze(HERE, {"plan.json":packed(config)+b"\n","requests.jsonl":lines(planned)},init)
    print(RUN,"requests",len(planned),"sha256",config["requests_sha256"],flush=True)
    if args.stage=="check":
        return
    if init:
        FOLDER.mkdir(exist_ok=True,parents=True)
    require(FOLDER.is_dir(),"run prepare first")
    with rec.lock(FOLDER/"writer.lock"):
        if args.stage in ("prepare","execute"):
            journal = setup(FOLDER,config,planned,init)
            print(journal.snapshot(),flush=True)
            if not init:
                execute(journal,config,planned,args.model)
        else:
            replay(FOLDER,config,planned,args.stage)


if __name__=="__main__":
    main()
