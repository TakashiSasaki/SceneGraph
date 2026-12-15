"""Test both nodes-first layouts on the other 21 development frames and audit all selected calls."""
from pathlib import Path
import sys
import argparse
import order_probe as audit
import order_transport as wire
import run_household as driver
from order_transport import (rec,household,Archive,lines,read,write,packed,sha,digest,require,HERE,ROOT,EXP)

NAME="household-schema-rest-v1"
BASE=HERE/".local"/NAME
PUBLIC=HERE/"remaining"
ARMS=("root","root_and_fields")


def prepare():
    ref,_=wire.materialize()
    require(read(HERE/"plan.json")==ref,"changed selection")
    src,_=household.plan("common")
    selected=[item for item in src if item not in ref["sources"]]
    require(len(selected)==21 and all(sum(s["clip_id"]==f["clip_id"] for s in selected)==7
                                    for f in ref["sources"]),"wrong remainder")
    plans=[]
    for m in "QG":
        for item in selected:
            raw=(ROOT/item["path"]).read_bytes()
            require(digest(raw)==item["sha256"],"wrong source")
            for arm in ARMS:
                tag=f"R1-{m}-{arm}"
                req=wire.request(m,raw,arm)
                plans.append(dict(task_id=tag+"/"+item["id"],condition=tag,id=item["id"],
                                  parent=f"R1-{m}/"+item["id"],request=req))
    require(len(plans)==len(set(t["task_id"] for t in plans))==
            len(set(t["request"]["transport"]["wire_sha256"] for t in plans))==84,"unexpected tasks")
    config=dict(ref,run=NAME,arms=list(ARMS),sources=selected,
                code={**ref["code"],"remaining.py":sha(Path(__file__))},
                conditions=sorted(set(r["condition"] for r in plans)),
                selection="Exclude all three pilot frames. Development only, no independence claim.",
                planned=len(plans),requests_sha256=digest(lines(plans)))
    return config,plans


def baseline(cfg):
    src=Archive(EXP/"runs"/wire.PARENT)
    require(src.fp==cfg["parent_config_sha256"],"source change")
    tickets=[wire.baseline_ticket(src,m,row) for m in "QG" for row in cfg["sources"]]
    require(len(tickets)==42,"baseline missing")
    src.check_pin()
    return src,tickets


def register(cfg,plans,create):
    mp=BASE/"manifest.json"
    fp=digest(cfg)
    if create and not mp.exists():
        write(mp,dict(run_id=NAME,config=cfg,config_sha256=fp,experiment="016",split="development",created=rec.utc()))
    manifest=read(mp)
    require(manifest["run_id"]==NAME and manifest["config_sha256"]==fp and manifest["config"]==cfg,"changed run")
    _,tickets=baseline(cfg)
    driver.freeze(BASE,{"baseline.jsonl":lines(tickets)},create)
    journal=rec.Journal(BASE,fp)
    for p in plans:
        req=p["request"]
        journal.plan(p["task_id"],p["condition"],"schema_order",p["id"],
                     inputs=[req["image_sha256"]],meta=dict(parent=p["parent"],request_hash=digest(req),
                                                           **req["transport"]))
    require(set(journal.tasks)=={t["task_id"] for t in plans},"incomplete plan")
    return journal


def execute(j,cfg,plans):
    models=[m for m in "QG" if any(p["request"]["model"]==m and
            j.tasks[p["task_id"]]["state"] in ("planned","running") for p in plans)]
    if models:
        with rec.lock(ROOT/".local/scenegraph.gpu.lock"):
            require(digest(rec.check_model_files())==cfg["assets_sha256"],"model drift")
            for m in models:
                j.append("checks",stage=m,event="start")
                try:
                    with rec.monitor(j,m),rec.v.Server(m,j.folder).running() as server:
                        driver.run_model(j,cfg,plans,server)
                finally:
                    j.append("checks",stage=m,event="end")
                    print(driver.export(j,cfg,plans)["outcomes"],flush=True)
    print(driver.export(j,cfg,plans),flush=True)


def verify_all(cfg,plans,create):
    src,tickets=baseline(cfg)
    driver.freeze(BASE,{"baseline.jsonl":lines(tickets)},False)
    arc=Archive(BASE)
    require(arc.fp==digest(cfg) and set(arc.tasks)==set(arc.pred)=={p["task_id"] for p in plans},"incomplete trials")
    index={row["id"]:row for row in cfg["sources"]}
    rows=[]
    for t in tickets:
        tid=t["task_id"]
        model=tid[3]
        fid=tid.split("/")[1]
        rows.append(audit.inspect(src,tid,t["transport"],model,index[fid],rec.graph_request(model,src.raw(fid))))
    for p in plans:
        r=p["request"]
        rows.append(audit.inspect(arc,p["task_id"],r["transport"],r["model"],index[p["id"]],r))
    require(len(rows)==len({(r["id"],r["model"],r["arm"]) for r in rows})==126,"wrong cohort")
    arc.check_pin()
    src.check_pin()
    blob=lines(rows)
    seal=dict(name=NAME,parent=src.fp,requests=cfg["requests_sha256"],config=arc.fp,
              data=digest(blob),trial=arc.pin,baseline=digest(lines(tickets)))
    driver.freeze(PUBLIC,{"responses.jsonl":blob,"seal.json":packed(seal)+b"\n"},create)
    print("verified",len(rows),seal["data"])
    return rows,seal


def score(rows,seal):
    sys.path.insert(0,str(EXP/"household_eval"))
    from survey_reference import load,TRUTH
    import survey_score as grading
    require(digest(lines(rows))==seal["data"],"unfrozen outputs")
    refs={r["id"]:r for r in load()[0]}
    totals={}
    evidence=[]
    gains={}
    for m in "QG":
        for arm in ("baseline",*ARMS):
            batch=[r for r in rows if r["model"]==m and r["arm"]==arm]
            require(len(batch)==21 and len({r["id"] for r in batch})==21,"partial results")
            details=[]
            for r in batch:
                require(refs[r["id"]]["sha256"]==r["sha256"],"photo mismatch")
                details.extend(grading.score(refs[r["id"]],r,[]))
            g=grading.summarize(details)
            require(g["visible"]==105,"denominator changed")
            evidence.extend(details)
            hits={(s["frame_id"],s["object_id"]) for s in details if s["status"]=="matched"}
            require(len(hits)==g["matched"],"duplicate assigned")
            if arm=="baseline":
                base=hits
            else:
                gains[m+"/"+arm]=dict(gained=sorted(hits-base),lost=sorted(base-hits))
            totals[m+"/"+arm]=audit.summarize(batch,g)
            print(m,arm,totals[m+"/"+arm]["outcomes"],g["matched"],g["kind_hit"],g["product_hit"])
    return {"objects.jsonl":lines(evidence),"summary.json":packed(dict(seal=digest(seal),answers=sha(TRUTH),
            totals=totals,changes=gains))+b"\n"}


def main(stage):
    cfg,plans=prepare()
    driver.freeze(PUBLIC,{"config.json":packed(cfg)+b"\n","requests.jsonl":lines(plans)},stage=="prepare")
    if stage=="prepare":
        BASE.mkdir(parents=True,exist_ok=True)
    with rec.lock(BASE/"writer.lock"):
        if stage in ("prepare","check","execute"):
            j=register(cfg,plans,stage=="prepare")
            print(j.snapshot(),flush=True)
            if stage=="execute":
                execute(j,cfg,plans)
        else:
            rows,receipt=verify_all(cfg,plans,stage=="audit")
            if stage in ("score","verify"):
                driver.freeze(PUBLIC,score(rows,receipt),stage=="score")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=("prepare","check","execute","audit","score","verify"))
    main(p.parse_args().stage)
