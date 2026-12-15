"""Recover actual first calls of dev8 primary P runs. Development oracle only."""
import json
from collections import Counter
import re
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP))
import evaluate_core as ec
import graphs as g
from sg_log import digest, packed, read, sha, ROOT
from run_core import select
from role_probe import DIRECT, MODES
from isolation.replay import require, same, check_vlm, check_server, payload_sha

SRC = EXP/"runs/dev8-v1"
REPORT = EXP/"measurements/dev8-v1.json"
CONDITIONS = [f"A-{name}-P{m}" for m in "QG" for name in ("O"+m,"D","O"+m+"D")]
CORE = {r["condition_id"]:r for r in g.FIXED}


def targets(d):
    """Retain all matching unordered pairs with all possible directed interpretations."""
    result = {}
    for a in d["subject"]["matches"]:
        for b in d["object"]["matches"]:
            if a!=b:
                result.setdefault(tuple(sorted([a,b])),[]).append((a,b))
    return result


def variants(original,meta):
    prefix, items = original["prompt"].rsplit("Candidates: ",1)
    rows = json.loads(items)
    ids = [r["id"] for r in rows]
    require(ids==["A","B"] and set(ids)==set(meta["display"]),"candidate order")
    for mode in MODES:
        source = rows[::-1] if mode.startswith("swap") else rows
        body = [dict(r,id=key) for key,r in zip(ids,source,strict=True)]
        disp = {key:meta["display"][r["id"]] for key,r in zip(ids,source,strict=True)}
        prompt = prefix+(DIRECT if "roles" in mode else "")+"Candidates: "+packed(body).decode()
        req,new = dict(original,prompt=prompt),dict(meta,display=disp)
        if mode=="original":
            same((req,new),(original,meta),"exact original")
        yield mode,req,new


def load_evidence(snapshot):
    starts = {}
    for row in ec.prefix(snapshot.folder/"attempts.jsonl"):
        if row["event"]=="start":
            require(row["run_id"]==snapshot.run_id and row["attempt_id"] not in starts,"unexpected attempt")
            starts[row["attempt_id"]] = row
    snapshot.starts = starts
    for r in ec.prefix(snapshot.folder/"artifacts.jsonl"):
        snapshot.artifacts[r["artifact_id"]] = r


def verify_files(s,task,attempt,req):
    producer = task.get("reused_from",task["task_id"])
    aid = attempt["attempt_id"]
    start = s.starts[aid]
    fingerprint = digest([s.fp,req])
    require(attempt["task_id"]==start["task_id"]==producer and
            attempt["request_sha256"]==start["request_sha256"]==task["request_sha256"]==fingerprint
            and start["attempt_no"]==attempt["attempt_no"],"mismatched attempt")
    files = {}
    for key in attempt["output_artifact_ids"]:
        r = s.artifacts[key]
        path = (s.folder/r["path"]).resolve()
        require(path.parent==s.folder/"raw"/aid[:2]/aid and r["attempt_id"]==aid and
                r["task_id"]==producer and r["run_id"]==s.run_id and path.name not in files and
                sha(path)==r["sha256"] and path.stat().st_size==r["size"],"wrong file "+str(path))
        files[path.name] = path
    same(read(files["input.json"]),req,"raw input")
    output = read(files["output.json"])
    require(output["outcome"]==attempt["outcome"] and output["request_sha256"]==fingerprint and
            attempt["response_artifact_id"]==attempt["output_artifact_ids"][-1],"mismatched output")
    return files,output["result"]


def first(s,tid,req,data,meta):
    t = s.tasks[tid]
    require(t["stage"]=="P" and t["state"] in ("finished","reused") and t["meta"]==meta and
            req["image_sha256"]==digest(data),"different request or candidate display "+tid)
    owner = t.get("reused_from",tid)
    attempts = s.history[owner]
    require(attempts[0]["attempt_no"]==1,"missing first attempt")
    if owner!=tid:
        require(t["request_sha256"]==s.tasks[owner]["request_sha256"],"different cache producer")
    for i,attempt in enumerate(attempts):
        files,result = verify_files(s,t,attempt,req)
        if "crop.jpg" in files:
            require(files["crop.jpg"].read_bytes()==data,"crop changed")
        if attempt["outcome"]=="ok":
            answer = read(files["response.bin"])
            check_vlm(tid,"P",req,data,result,files,answer)
            name = result["server"]
            require(re.fullmatch(req["model"]+"-[a-f0-9]{12}",name),"bad server name")
            root = s.folder/"servers"/name
            check_server(req["model"],name,read(root/"start.json")["cmd"],read(root/"props.json"),answer["model"])
            require(result["response_sha256"]==sha(files["response.bin"]),"different raw response")
        if i==0:
            record = dict(run=s.run_id,task=tid,producer=owner,attempt=attempt["attempt_id"],
                          attempts=len(attempts),first_status=attempt["outcome"],last_status=t["outcome"],
                          retry_used=False,artifact=attempt["response_artifact_id"],
                          request_sha256=t["request_sha256"],wire_sha256=payload_sha(req,data),
                          crop_sha256=digest(data),source_scope=req["source_scope"],
                          raw_file=(files.get("response.bin") or files["output.json"]).relative_to(s.folder).as_posix(),
                          raw_sha256=sha(files.get("response.bin") or files["output.json"]),
                          error=attempt.get("error"),finish=(result or {}).get("finish_reason"),
                          raw_text=(result or {}).get("text"))
            selected = result if attempt["outcome"]=="ok" else None
    return record,selected


def classify(unit,spec,meta,result):
    d,gt = unit["detection"],unit["gt"]
    decoded = g.decode(result,meta)
    edges = decoded["edges"]
    hits,rev,other,_ = ec.match(gt,d,edges)
    # ec.match's third count is restricted to FORWARD pairs. A reversed
    # non-target predicate is still a nonempty edge and must be shown.
    relaxed,relaxed_rev,_,_ = ec.match(gt,d,edges,riding=True)
    details = []
    for edge in edges:
        x,p,y = g.edge_key(edge)
        forward = (x,y) in unit["orientations"]
        backward = (y,x) in unit["orientations"]
        require(forward or backward,"untracked candidate")
        details.append(dict(predicate=p,subject_id=x,object_id=y,forward=forward,reverse=backward,
                            predicate_match=ec.norm(gt["predicate"],True)==ec.norm(p,True)))
    head = ("both" if hits and rev else "forward" if hits else "reverse" if rev else
            "other_predicate" if edges else "failed" if result is None else
            "invalid" if decoded["issues"] else "empty")
    rows = json.loads(spec["prompt"].rsplit("Candidates: ",1)[1])
    positions = {k:v for v,k in meta["display"].items()}
    orientations = [[positions[x],positions[y]] for x,y in unit["orientations"]]
    return dict(ident=gt["id"],group=gt["group"],model=spec["model"],target=gt["predicate"],
                gold_labels=[gt[k]["label"] for k in ("subject","object")],display=meta["display"],
                candidates=rows,crop_xyxy=meta["crop_xyxy"],expected_directions=orientations,
                first_role=orientations[0][0] if len(orientations)==1 else "ambiguous",
                hit=bool(hits),reverse=bool(rev),other_forward=other,outcome=head,edges=edges,
                details=details,accept_riding_hit=bool(relaxed),accept_riding_reverse=bool(relaxed_rev),
                other_reverse=sum(e["reverse"] and not e["predicate_match"] for e in details),
                issues=decoded["issues"],first_subject_edges=sum(e["subject_id"]==meta["display"]["A"] for e in edges),
                normal_empty=head=="empty")


def collect():
    manifest = read(SRC/"manifest.json")
    require(manifest["config"]["phase"]=="dev8" and manifest["config"]["sources"]==select("dev8"),
            "wrong development input")
    s = ec.Snapshot(SRC)
    load_evidence(s)
    report = read(REPORT)
    gt,ann = ec.targets(s)
    require(len(gt)==8 and s.config["phase"]==report["phase"]=="dev8" and report["complete"]
            and s.fp==report["config_sha256"] and s.run_id==report["run_id"]=="dev8-v1"
            and ann==report["annotation_sha256"] and sha(ec.ALIASES)==report["aliases_sha256"]
            and report["event_seq"]==s.seq,"wrong dev8 report")
    for name,expected in report["code_sha256"].items():
        require(sha(EXP/name)==expected,"report code drift "+name)
    selected = {}
    coverage = []
    for src,gtrow in zip(s.config["sources"],gt,strict=True):
        ident = src["id"]
        require(ident==gtrow["id"],"source id mismatch")
        raw = (ROOT/src["path"]).read_bytes()
        require(digest(raw)==src["sha256"],"changed frame")
        pools,detections = ec.pools(s,gtrow,True)
        for code in CONDITIONS:
            cfg = CORE[code]
            name,m = cfg["nodes"],cfg["relation_model"]
            ns,d = pools[name],detections[name]
            scored = ec.score(s,gtrow,cfg,True,ns,d)
            original, = [r for r in report["first"]["rows"][code] if r["id"]==ident]
            same(scored,original,"saved first score "+code)
            chosen = targets(d)
            graph_task = f"graph/{code}/{ident}"
            deps = s.closure([graph_task])
            saved = s.result(graph_task,True)
            bound = []
            found = []
            for tid,group in g.jobs(cfg,ident,ns):
                pair = g.pair_key(group)
                if pair not in chosen:
                    continue
                req,data,meta = g.scoped_request(m,ident,raw,group,"P",None)
                owners = sorted(set(x["origin"] for x in group))
                t = s.tasks[tid]
                require(tid in deps and t["unit_id"]==ident and t["input_artifact_ids"]==[src["sha256"]]
                        and t["parent_task_ids"]==g.source_ids("+".join(owners),ident),"different parent "+tid)
                unit = dict(id=digest([s.fp,tid])[:24],gt=gtrow,detection=d,orientations=chosen[pair],
                            parent=tid,spec=req,data=data,meta=meta,conditions=[])
                if tid in selected:
                    old = selected[tid]
                    require(all(old[k]==unit[k] for k in ("id","spec","data","meta","orientations")),
                            "different logical consumers")
                    unit = old
                else:
                    audit,result = first(s,tid,req,data,meta)
                    answer = classify(unit,req,meta,result)
                    unit.update(original=dict(audit,**answer,predicted=[
                        {k:n[k] for k in ("uid","label","bbox","origin")} for n in group]))
                    selected[tid] = unit
                expected = [g.edge_key(e) for e in (saved or {}).get("edges",[]) if e["task_id"]==tid]
                actual = [g.edge_key(e) for e in unit["original"]["edges"]]
                require(actual==expected or tid in scored["missing"],"wrong graph attribution "+tid)
                found.append(unit["original"])
                bound.append(unit["id"])
                unit["conditions"].append(code)
            require(len(bound)==len(chosen) and bool(bound)==d["both"] and
                    any(r["hit"] for r in found)==scored["hit"] and
                    any(r["reverse"] for r in found)==scored["reverse"],"incomplete alternatives "+code)
            coverage.append(dict(ident=ident,condition=code,model=m,group=gtrow["group"],target=gtrow["predicate"],
                                 pool=name,pairs=bound,both=d["both"],subject=d["subject"]["matches"],
                                 object=d["object"]["matches"],initial_hit=scored["hit"],initial_reverse=scored["reverse"],
                                 initial_state=scored["state"],reasons=scored["reasons"]))
    units = list(selected.values())
    require(len(coverage)==48 and len({u["id"] for u in units})==len(units),"incomplete primary cells")
    require(len({(u["spec"]["model"],u["original"]["wire_sha256"]) for u in units})==len(units),
            "distinct task IDs share a wire request; check provenance")
    return s,units,coverage
