"""Frozen, open versus requested versus constrained inventory. Does not read annotations."""
import argparse
from collections import Counter
from itertools import permutations
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
EXP=HERE.parents[1]
sys.path.insert(0,str(EXP/"photo_order"))
import trial
from trial import rec,wire,driver,ROOT,digest,sha,packed,lines,read,require
sys.path.insert(0,str(HERE.parent))
import record as parent

RUN="objects-inventory-v1"
FOLDER=HERE/".local"/RUN
ARMS=("order","list","enum")
ORDERS=tuple(permutations(ARMS))
SERIAL="root_and_fields"
LABELS=tuple(parent.LABELS)
DINO=parent.MAIN[1]
EXTRA=(" Restrict this inventory to these ten object classes: "+", ".join(LABELS)+
       ". For each visible instance, use exactly one of these singular English class names for label."
       " Omit other kinds of objects and do not add any instance of a class that is absent.")
ORIGINAL_ONCE=trial.once


def spec(model,raw,arm):
    require(model in ("Q","G") and arm in ARMS,"unsupported inventory variant")
    base=rec.graph_request(model,raw)
    before=wire.original.canonical_payload(base,raw)
    if arm!="order":
        base["prompt"]+=EXTRA
    if arm=="enum":
        # Replace only this value. Other free strings can share their Python dictionary.
        base["schema"]["properties"]["nodes"]["items"]["properties"]["label"]=rec.v.enum(list(LABELS))
    canonical=wire.original.canonical_payload(base,raw)
    body=wire.serialized(canonical,SERIAL)
    layout=wire.layout(body)
    require((canonical==before)==(arm=="order") and body!=canonical and
            layout["root"]==["nodes","edges"] and layout["fields"]["nodes"]==list(wire.original.NODE) and
            layout["fields"]["edges"]==list(wire.original.EDGE),"different order")
    return dict(base,transport=dict(arm=SERIAL,variant=arm,baseline_sha256=digest(before),
                  canonical_sha256=digest(canonical),wire_sha256=digest(body),wire_bytes=len(body),layout=layout))


def prepare():
    original=parent.manifest()
    parent.registration(original,False)
    files=[Path(__file__),HERE/"PROTOCOL.md",Path(trial.__file__),Path(wire.__file__),Path(driver.__file__),
           Path(wire.original.__file__),EXP/"local_compare/records.py",*parent.VER]
    plans=[]
    images=[]
    require(rec is parent.r and len(original["sources"])==56 and len(set(LABELS))==10,"parent config")
    for i,row in enumerate(original["sources"]):
        raw=parent.frame_bytes(row)
        source=(parent.MEDIA/row["path"]).resolve().relative_to(ROOT).as_posix()
        images.append(dict(row,path=source))
        for model in ("Q","G"):
            order=ORDERS[i%len(ORDERS)]
            if model=="G":
                order=order[::-1]
            for j,arm in enumerate(order):
                k=model+"-"+arm
                req=spec(model,raw,arm)
                plans.append(dict(group="objects",id=row["id"],task_id=k+"/"+row["id"],condition=k,arm=arm,
                                  slot=j,parent_run=parent.FOLDER.name,parent=model+"/"+row["id"],request=req))
    require(len(plans)==len({p["task_id"] for p in plans})==
            len({p["request"]["transport"]["wire_sha256"] for p in plans})==336 and
            set(Counter(p["parent"] for p in plans).values())=={3},"request collision")
    cfg=dict(run=RUN,sources=images,split="development",parent=digest(original),models=["Q","G"],
             labels=list(LABELS),arms=list(ARMS),planned=len(plans),requests_sha256=digest(lines(plans)),
             version={p.relative_to(ROOT).as_posix():sha(p) for p in files},cache=False,retries=0,
             conditions=sorted({p["condition"] for p in plans}),assets=digest(original["versions"]["model"]))
    return cfg,plans


def materialize(save=False):
    cfg,plans=prepare()
    driver.freeze(HERE/"plan",{"plan.json":packed(cfg)+b"\n","requests.jsonl":lines(plans)},save)
    return cfg,plans


def once(server,folder,request,raw):
    def regenerate(model,image,layout):
        require(layout==SERIAL,"wrong layout")
        return spec(model,image,request["transport"]["variant"])
    with patch.object(wire,"request",regenerate):
        return ORIGINAL_ONCE(server,folder,request,raw)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage",choices=("prepare","check","Q","G"))
    stage=ap.parse_args().stage
    cfg,plans=materialize(stage=="prepare")
    print(digest(cfg),cfg["planned"])
    if stage in ("Q","G"):
        require(FOLDER.resolve()==FOLDER,"redirected folder")
        with rec.lock(FOLDER/"writer.lock"),patch.object(trial,"once",once):
            journal=trial.setup(FOLDER,cfg,plans)
            trial.execute(journal,cfg,plans,stage)
