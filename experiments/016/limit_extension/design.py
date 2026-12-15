"""Derive and freeze only unused Gemma requests. No annotations or rankings are opened here."""
from collections import Counter
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
EXP=HERE.parent
sys.path.insert(0,str(EXP))
import household_limit as pilot
import household_recheck as h
from household_limit import (payload_digest,sha,digest,packed,read,write,require,CHOICES,
                              search,v,ROOT,Journal,monitor,lock,utc)
from sg_log import stream_rows

NAME="limit-extension-v1"
BASE=HERE/".local"/NAME
CAP=315
ARMS=("extend","zero")


def save(path,blob,verify):
    require(path.resolve()==path and path.is_relative_to(HERE),"outside trial")
    if not verify and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as f:
            f.write(blob)
    require(path.is_file() and path.read_bytes()==blob,"missing or changed "+str(path))


def lines(rows):
    return b"".join(packed(x)+b"\n" for x in rows)


def inventory(folder,n):
    starts,ends={},{}
    for r in stream_rows(folder/"attempts.jsonl"):
        require(r["run_id"]==folder.name and r["event"] in ("start","end")
                and r["attempt_no"]==1 and not r["retry_of"],"unexpected retry or owner")
        records=starts if r["event"]=="start" else ends
        require(r["task_id"] not in records,"duplicate ledger entry")
        records[r["task_id"]]=r
    require(len(starts)==n and starts.keys()==ends.keys() and
            len({x["attempt_id"] for x in starts.values()})==n and all(
              starts[k]["attempt_id"]==x["attempt_id"] and starts[k]["request_sha256"]==x["request_sha256"]
              for k,x in ends.items()),"incomplete attempts")
    return ends


def sources():
    manifest=read(h.DEST/"manifest.json")
    cfg=manifest["config"]
    # Offline replay pins the recorded weight hashes; run verifies actual model files before launching.
    with patch.object(h,"check_model_files",lambda:cfg["weights"]):
        require(manifest["config_sha256"]==digest(cfg) and cfg==h.config(),"old config drift")
        rows=pilot.audit()
    pool=read(pilot.POOL)
    wire=pool["wire"]
    previous=inventory(h.DEST,600)
    checks=inventory(pilot.BASE,72)
    chosen=pilot.sample(wire)
    require(len(wire)==600 and set(previous)==set(wire)
            and all(previous[k]["attempt_id"]==r["attempt"] and previous[k]["outcome"]==r["status"]
                    for k,r in wire.items()),"old attempts changed")
    require(read(pilot.BASE/"audited.json")==rows and
            {r["tid"] for r in rows}=={a+"/"+k for k in chosen for a in pilot.ARMS}==set(checks)
            and all(checks[r["tid"]]["attempt_id"]==r["attempt"] for r in rows),"pilot drift")
    return cfg,pool,rows


def design():
    src,pool,prior=sources()
    wire=pool["wire"]
    chosen=pilot.sample(wire)
    source={k for k in wire if k.startswith("G-")}
    truncated={k for k in source if wire[k]["status"]=="truncated"}
    require(len(source)==300 and len(truncated)==47 and len(truncated-set(chosen))==39,
            "truncated or sampled counts changed")
    jobs={}
    for tid,tag,region,inputs,meta,image,req in h.tasks(src):
        if tid not in source or tid in chosen:
            continue
        old=wire[tid]
        origin=h.DEST/old["ref"]
        result=read(origin/"output.json")["result"]
        require(origin.resolve().is_relative_to(h.DEST) and read(origin/"input.json")==req
                and sha(origin/"response.bin")==old["response"]==result["response_sha256"]
                and old["wire"]==payload_digest(req,image)==result["payload_sha256"]
                and req["model"]=="G" and req["image_sha256"]==digest(image)==inputs[-1]
                and pilot.stratum(old) is not None,"unverified source")
        for arm in ARMS:
            if arm=="extend" and tid not in truncated:
                continue
            spec=pilot.condition(req,arm)
            key=arm+"/"+tid
            info=dict(source=tid,view=meta["view"],group=pilot.stratum(old),origin=old["ref"],
                      context=meta,wire=payload_digest(spec,image),prior_wire=old["wire"],
                      budget=0 if arm=="zero" else None)
            require((spec==req)==(arm=="zero") and (info["wire"]==old["wire"])==(arm=="zero")
                    and key not in jobs,"intervention mismatch")
            jobs[key]=dict(id=key,arm=arm,region=region,inputs=inputs+[old["response"]],
                           meta=info,req=spec,image=image)
    work=[j for arm in ARMS for j in jobs.values() if j["arm"]==arm]
    tickets=[dict(task=j["id"],arm=j["arm"],source=j["meta"]["source"],view=j["meta"]["view"],
                  group=j["meta"]["group"],image=j["inputs"][2],reference=j["inputs"][3],
                  input_sha256=digest(j["req"]),wire=j["meta"]["wire"],previous=j["meta"]["prior_wire"],
                  budget=j["meta"]["budget"],max_tokens=j["req"]["settings"]["max_tokens"]) for j in work]
    groups=Counter(t["arm"]+"/"+t["view"] for t in tickets)
    require(len(work)==CAP and groups=={"extend/whole":17,"extend/crop":22,"zero/whole":138,"zero/crop":138}
            and {t["source"] for t in tickets if t["arm"]=="zero"}==source-set(chosen)
            and {t["source"] for t in tickets if t["arm"]=="extend"}==truncated-set(chosen),"wrong trial set")
    programs=[HERE/k for k in ("design.py","limit_audit.py","extension.py","limit_metrics.py","PROTOCOL.md")]
    programs+=[EXP/k for k in ("household_limit.py","household_vote.py","household_recheck_score.py",
                "household_repeat_review.py","household_eval/survey_reference.py","household_eval/survey_score.py")]
    cfg=dict(run=NAME,stage="exploratory development",source=digest(src),pool=sha(pilot.POOL),
             pilot=sha(pilot.BASE/"audited.json"),pilot_selection=digest(chosen),binary=sha(v.BINARY),
             old_attempts=sha(h.DEST/"attempts.jsonl"),pilot_attempts=sha(pilot.BASE/"attempts.jsonl"),
             code={str(p.relative_to(EXP).as_posix()):sha(p) for p in programs},
             count=CAP,groups=dict(groups),arms=list(ARMS),requests=digest(lines(tickets)))
    return cfg,tickets,work,(src,pool,prior)


def preflight(prepare=False):
    cfg,tickets,work,previous=design()
    require(not prepare or not BASE.exists(),"too late to prepare")
    save(HERE/"preflight/config.json",packed(cfg)+b"\n",not prepare)
    save(HERE/"preflight/requests.jsonl",lines(tickets),not prepare)
    print("verified",cfg["groups"],cfg["requests"],flush=True)
    return cfg,work,previous
