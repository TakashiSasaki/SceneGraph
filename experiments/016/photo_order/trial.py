"""Pre-register two ordering changes on 14 photos. Only execute may launch a server."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP/"schema_order"))
import order_transport as wire
import run_household as driver
from order_transport import (ROOT,Archive,digest,lines,packed,read,require,sha,rec,write)
import book_run
import rack_run

RUN = "photo-order-v1"
FOLDER = HERE/".local"/RUN
REPORT = HERE/"reports"
ARMS = ("root","root_and_fields")
SETS = {"book":(book_run,8),"rack":(rack_run,6)}
MODES = ("baseline",*ARMS)


def source_plan(group):
    source,n = SETS[group]
    settings = source.sampling("common")
    document = EXP/"measurements"/(group+"-plan-common.json")
    require(read(document)==settings and len(settings["photos"])==n,"photo set changed")
    require(settings["conditions"]==rec.CONDITIONS and settings["queries"]==rec.VOCAB,"different scope")
    return settings


def prepare():
    sources,parents,requests = [],{},[]
    for group,(provider,n) in SETS.items():
        s = source_plan(group)
        photos = s["photos"]
        sources.extend(photos)
        run = provider.run_id("common")
        parents[group] = dict(run=run,dataset=group+"s",plan=digest(s),
                              frames=[x["id"] for x in photos],r1=n*2)
        for i,frame in enumerate(photos):
            ident = frame["id"]
            raw = (ROOT/frame["path"]).read_bytes()
            require(digest(raw)==frame["sha256"],"image hash")
            for j,m in enumerate("QG"):
                base = wire.request(m,raw,"baseline")
                parent = base.pop("transport")
                require(parent["layout"]["root"]==["edges","nodes"],"different original order")
                for arm in (ARMS if (i+j)%2==0 else ARMS[::-1]):
                    req = wire.request(m,raw,arm)
                    info = req["transport"]
                    order = info["layout"]
                    require(req==dict(base,transport=info) and info["canonical_sha256"]==
                            info["baseline_sha256"]==parent["wire_sha256"]!=info["wire_sha256"] and
                            info["wire_bytes"]==parent["wire_bytes"],"not an ordering-only change")
                    fields = parent["layout"]["fields"] if arm=="root" else dict(
                        nodes=list(wire.original.NODE),edges=list(wire.original.EDGE))
                    require(order==dict(parent["layout"],root=["nodes","edges"],fields=fields),
                            "different schema fields")
                    c = f"R1-{m}-{arm}"
                    requests.append(dict(group=group,condition=c,id=ident,task_id=f"{c}/{ident}",
                                         parent_run=run,parent=f"R1-{m}/{ident}",request=req))
    require(len(sources)==len({s["id"] for s in sources})==len({s["sha256"] for s in sources})==14,
            "photo collision")
    require(len(requests)==len({q["task_id"] for q in requests})==
            len({q["request"]["transport"]["wire_sha256"] for q in requests})==56,"trial coverage")
    require(len(Counter(q["parent"] for q in requests))==28 and
            set(Counter(q["parent"] for q in requests).values())=={2},"pairing mismatch")
    files = [HERE/f for f in ("trial.py","replay_order.py","score_order.py")]
    files += [EXP/f for f in ("schema_order/order_probe.py","schema_order/order_transport.py",
              "schema_order/run_household.py","schema_order.py","recognition.py","local_compare/records.py",
              "book_run.py","rack_run.py","book_graphs/book_search.py","book_graphs/evaluate.py",
              "book_graphs/plan.json","books_media/common.py","rack_eval/match.py","rack_eval/evaluate.py",
              "rack_eval/archive.py","rack_eval/reference.py")]
    files += [EXP.parent/"015"/f for f in ("sg_log.py","vision.py","run_core.py","isolation/replay.py")]
    config = dict(run=RUN,split="development",scope="Post-hoc R1 order diagnostic, previously viewed images.",
                  sources=sources,parents=parents,models=list("QG"),arms=list(ARMS),
                  conditions=sorted({q["condition"] for q in requests}),planned=56,existing=28,
                  code={p.relative_to(ROOT).as_posix():sha(p) for p in files},
                  requests_sha256=digest(lines(requests)),cache=False,retries=0,
                  endpoints=dict(book="book_graphs 24 graph-only photo and region ranks, no OCR",
                                 rack="rack_eval 299 boxes, standard and expanded, 12 derived questions"))
    return config,requests


def metadata(q):
    return dict(group=q["group"],parent_run=q["parent_run"],parent=q["parent"],
                request_sha256=digest(q["request"]),**q["request"]["transport"])


def setup(folder,cfg,plans):
    require(folder.resolve()==folder and folder.name==cfg["run"],"run directory")
    fp = digest(cfg)
    manifest = dict(run_id=cfg["run"],config=cfg,config_sha256=fp,experiment="016",split="development")
    f = folder/"manifest.json"
    if not f.exists():
        write(f,dict(manifest,created=rec.utc()))
    current = read(f)
    require(all(current[k]==v for k,v in manifest.items()),"manifest drift")
    j = rec.Journal(folder,fp)
    for q in plans:
        j.plan(q["task_id"],q["condition"],"schema_order",q["id"],
               inputs=[q["request"]["image_sha256"]],meta=metadata(q))
    require(len(j.tasks)==cfg["planned"] and set(j.tasks)=={p["task_id"] for p in plans},"ledger coverage")
    return j


def once(server,folder,spec,raw):
    try:
        return wire.send(server,folder,spec,raw)
    except OSError as error:
        # A transport timeout is not evidence that generation never started.
        raise RuntimeError("request failed; no automatic retry") from error


def invoke(j,cfg,plans,server):
    images = {s["id"]:s for s in cfg["sources"]}
    for q in plans:
        req,tid = q["request"],q["task_id"]
        if req["model"]!=server.m or j.tasks[tid]["state"]=="finished":
            continue
        require(not j.tries.get(tid),"unresolved prior attempt; stop without a second call "+tid)
        f = images[q["id"]]
        raw = (ROOT/f["path"]).read_bytes()
        require(digest(raw)==f["sha256"]==req["image_sha256"],"image changed "+tid)
        j.execute(tid,req,lambda dest:once(server,dest,req,raw),cacheable=False)
        driver.export(j,cfg,plans)
        print(tid,j.tasks[tid]["outcome"],flush=True)


def execute(j,cfg,plans,model):
    wanted = [m for m in "QG" if model in (m,"all") and any(
        q["request"]["model"]==m and j.tasks[q["task_id"]]["state"] in ("planned","running") for q in plans)]
    if wanted:
        with rec.lock(ROOT/".local/scenegraph.gpu.lock"):
            assets = rec.check_model_files()
            driver.freeze(j.folder,{"assets.json":packed(assets)+b"\n"},True)
            for m in wanted:
                j.append("checks",stage=m,event="start",argv=sys.argv)
                try:
                    with rec.monitor(j,m),rec.v.Server(m,j.folder).running() as server:
                        invoke(j,cfg,plans,server)
                except BaseException as exc:
                    j.append("checks",stage=m,event="error",message=str(exc))
                    raise
                j.append("checks",stage=m,event="end")
    print(driver.export(j,cfg,plans),flush=True)


def main(stage,model="all"):
    require(stage=="execute" or model=="all","model selection only with execute")
    cfg,plans = prepare()
    driver.freeze(HERE,{"plan.json":packed(cfg)+b"\n","requests.jsonl":lines(plans)},stage=="prepare")
    print(RUN,digest(cfg),cfg["planned"],"additional requests",flush=True)
    if stage in ("prepare","check"):
        return
    require(FOLDER.resolve()==FOLDER and REPORT.resolve()==REPORT,"redirected output")
    if stage=="execute":
        with rec.lock(FOLDER/"writer.lock"):
            execute(setup(FOLDER,cfg,plans),cfg,plans,model)
        return
    from replay_order import collect
    from score_order import rank,score
    observations,proof = collect(cfg,plans,FOLDER,EXP/"runs")
    files,ranks,answers,book = rank(observations,proof)
    driver.freeze(REPORT,files,stage=="audit")
    print("checked",len(observations),"responses",len(ranks),"book queries",len(answers),"rack records")
    if stage in ("score","verify"):
        output = score(book,ranks,answers,files)
        driver.freeze(REPORT,output,stage=="score")
        require(set(p.name for p in REPORT.iterdir())==set(files)|set(output),"unexpected report files")
        print("verified",digest(output["summary.json"]),flush=True)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("prepare","check","execute","audit","score","verify"))
    p.add_argument("--model",choices=("Q","G","all"),default="all")
    a=p.parse_args()
    main(a.stage,a.model)
