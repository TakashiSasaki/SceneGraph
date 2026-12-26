"""Read-only replay of the last-box I5/I6 comparisons, including incomplete evidence."""
import argparse
import base64
from collections import Counter
import csv
import gzip
import json
import math
from pathlib import Path
import re
from types import SimpleNamespace

from build_evidence import rows, require, sha
import diagnose_recognition as audit
import recognition_chain as chain
from sg_log import packed, read, digest
import requery as rq

BOX = "box-requery-v2"
DESK = "i5-tum-q03-v1"
FOLDERS = {"box":rq.HERE/"runs"/BOX, "desk":rq.HERE/"i5_bridge/.local/runs"/DESK}
OUT = Path(__file__).resolve().parent/"inventory/requery"
PLAN = {BOX:("ego_7115c084e3af",18967,570,150,3,0),DESK:("freiburg1_desk",20400,613,181,1,88)}


def check_scope(name,cfg):
    q, = cfg["plans"]
    question = q["question"]
    segment,time,n,local,anchors,missing = PLAN[name]
    expected = list(rq.METHODS) if name==BOX else ["I5-Q","I5-G"]
    require(cfg["methods"]==expected and cfg["clip"]["clip_id"]==segment and cfg["box"]==.20 and
            question==dict(query_id=segment+"-q03",at_ms=time,segment=segment,text="箱を最後に見た場所"),
            "changed question or methods")
    frames = sorted(cfg["frames"].values(),key=lambda x:x["number"])
    require(len(frames)==n and [x["number"] for x in frames]==list(range(n))
            and [x["frame_id"] for x in frames]==[segment+f":{i:08d}" for i in range(n)]
            and all(cfg["frames"][x["frame_id"]]==x and 0<=x["t_ms"]<=time and
                    re.fullmatch("[a-f0-9]{64}",x["rgb_sha256"]) for x in frames)
            and all(a["t_ms"]<b["t_ms"] for a,b in zip(frames,frames[1:])),"timeline coverage")
    before = q["before"]
    require(len(before["failed_frames"])==missing and len(q["anchors"])==anchors and
            len(q["windows"])==local and q==rq.plan_question(question,frames,expected,before),
            "changed top-three windows")
    if name==DESK:
        require((before["status"],before["required"],before["usable"])==("pilot",89,1),"not a pilot")
    else:
        require(before["condition"]=="R2-low" and len(before["sources"])==60,"wrong index")
    return q


def registration(folder):
    cfg = rq.check_stage(folder,False)
    require(folder.resolve()==folder and set(cfg["code"])=={p.name for p in (folder/"recipe").glob("*.py")}
            and all(sha(folder/"recipe"/k)==v for k,v in cfg["code"].items()),"wrong recipe")
    q = check_scope(folder.name,cfg)
    uid = q["question"]["query_id"]
    history = list(rows(folder/"tasks.jsonl"))
    tasks = {x["task_id"]:x for x in history}
    pin = digest(cfg)
    require(all(x["event_seq"]==i and x["run_id"]==folder.name and x["config_sha256"]==pin
                for i,x in enumerate(history,1)),"wrong task log")
    expected = {"probe/"+uid,"I4/"+uid}
    for m,f in rq.tasks(q,cfg["methods"]):
        tid = rq.tid(q,m,f)
        t = tasks[tid]
        parents = ["probe/"+uid]
        if m.startswith("I5-"):
            parents.append("I4/"+uid)
        if m.startswith("I6-D-"):
            parents.append(rq.tid(q,"D",f))
        require(t["condition_id"]==m and t["unit_id"]==f and t["parent_task_ids"]==parents and
                t["input_artifact_ids"]==[cfg["frames"][f]["rgb_sha256"]] and
                t["meta"]==dict(query_id=uid,deadline_ms=q["question"]["at_ms"]),"wrong input "+tid)
        require(tid not in expected,"duplicate logical request")
        expected.add(tid)
    require(tasks.keys()==expected,"extra requests")
    ends,files = chain.closed_attempts(folder,tasks,history)
    return cfg,q,tasks,ends,files


def payload(spec,raw):
    msg = [dict(type="image_url",image_url=dict(url="data:image/jpeg;base64,"+base64.b64encode(raw).decode())),
           dict(type="text",text=spec["prompt"])]
    return digest(dict(model="local",messages=[dict(role="user",content=msg)],**spec["settings"],
                       response_format=dict(type="json_schema",json_schema=dict(name="scene",schema=spec["schema"]))))


def request(q,frame,m,png,candidates=None):
    fid = frame["frame_id"]
    if m=="D":
        return dict(model="Grounding DINO Tiny",frame_id=fid,image_sha256=png,
                    question=q["question"],query=". ".join(q["aliases"])+".",threshold=.20)
    require(m in rq.METHODS and (candidates is not None)==m.startswith("I6-D-"),"wrong candidate arm")
    extra = 0
    if candidates is not None:
        require(candidates,"empty candidates in this trial")
        extra = max(0,len(candidates)-rq.CAP)
        candidates = candidates[:rq.CAP]
    req = rq.make_request(m[-1],q,None,candidates)
    return dict(req,image_sha256=png,question=q["question"],method=m,candidate_omissions=extra,frame_id=fid)


def detector(req,frame,out,base):
    candidates = rq.d_candidates(out,req["threshold"])
    require(candidates==out["candidates"] and len(candidates) in range(1,9) and
            out["query"]==req["query"] and out["image_sha256"]==req["image_sha256"] and
            [out["width"],out["height"]]==frame["size"] and out["raw_sha256"]==sha(base/"raw.npz"),
            "wrong question-specific detections")
    return candidates

def records(table,data,save):
    if save and not table.exists():
        table.parent.mkdir(parents=True,exist_ok=True)
        with table.open("xb") as f:
            f.write(gzip.compress(data,mtime=0))
    require(gzip.decompress(table.read_bytes())==data,"different report "+table.name)


def seeds(folder,q,tasks,ends,files):
    uid = q["question"]["query_id"]
    before = q["before"]
    seed = dict(question=q["question"],aliases=q["aliases"])
    for key,req,expected in [
        ("probe/"+uid,seed,seed),("I4/"+uid,dict(index_id=before["index_id"],refs=before["sources"]),
                                  dict(before=before,anchors=q["anchors"]))]:
        require(tasks[key]["outcome"]=="ok" and chain.attempt(folder,tasks[key],req,ends,files,tasks)[0]==expected,
                "missing seed reference")


def freeze(stage,cfg,q,tasks,ends,files,folder,images,save):
    source = OUT/stage
    table = source/"inputs.tsv.gz"
    prior = {}
    if not images:
        with gzip.open(table,"rt",encoding="utf8",newline="") as f:
            prior = {r["task"]:r for r in csv.DictReader(f,delimiter="\t")}
    selections = {}
    for method,fid in rq.tasks(q,cfg["methods"]):
        selections.setdefault(fid,[]).append(method)
    direct = {}
    pool = {}
    requests = []
    total = []
    seeds(folder,q,tasks,ends,files)
    frame_data = (rq.chronological(set(selections),cfg) if images else
                  ((cfg["frames"][fid],None) for fid in sorted(selections)))
    seen = set()
    for frame,raw in frame_data:
        fid = frame["frame_id"]
        require(fid not in seen and frame==cfg["frames"][fid],"frame substitution")
        seen.add(fid)
        common = {}
        for m in selections[fid]:
            tid = rq.tid(q,m,fid)
            png = digest(raw) if images else prior[tid]["png"]
            candidates = pool[fid] if m.startswith("I6-D-") else None
            req = request(q,frame,m,png,candidates)
            if m=="D":
                require(tasks[tid]["outcome"]=="ok","missing D results")
                out,base = chain.attempt(folder,tasks[tid],req,ends,files,tasks)
                pool[fid] = detector(req,frame,out,base)
                wire = digest(req)
            else:
                wire = payload(req,raw) if images else prior[tid]["wire"]
                require(bool(re.fullmatch("[0-9a-f]{64}",wire)),"wire digest")
                if candidates is None:
                    signature = (digest({k:v for k,v in req.items() if k!="method"}),wire)
                    require(common.setdefault(m[-1],signature)==signature,"different unassisted question")
                requests.append((tid,m,fid,req,candidates,wire))
            total.append(dict(task=tid,milliseconds=frame["t_ms"],rgb=frame["rgb_sha256"],png=png,
                              request=digest(req),wire=wire,proposals=len(candidates or [])))
            require(direct.setdefault(fid,png)==png,"image mismatch across methods")
    n = 2580 if stage=="box" else 362
    require(seen==selections.keys() and len(requests)==n and
            sum(map(len,pool.values()))==(1486 if stage=="box" else 0),"wrong scope counts")
    protocol = dict(run=folder.name,manifest=sha(folder/"manifest.json"),dataset=cfg["dataset"],question=q["question"],
                    methods=cfg["methods"],anchors=q["anchors"],index_id=q["before"]["index_id"],
                    missing_seed_frames=len(q["before"]["failed_frames"]),frames=len(cfg["frames"]),
                    window=len(q["windows"]),proposals=sum(map(len,pool.values())),
                    requests=dict(Counter(m for m,i in rq.tasks(q,cfg["methods"]))),
                    vlm_wires=len({w for t,m,f,r,c,w in requests}),ledger=digest(total))
    require(protocol["vlm_wires"]==(2280 if stage=="box" else 362),"unexpected overlap")
    if save:
        require(images and all(tasks[t]["state"]=="planned" for t,m,f,r,c,w in requests),
                "register before generation with the original video")
    records(table,audit.tsv(total),save)
    audit.compare(source,{"protocol.json":json.dumps(protocol,ensure_ascii=False,indent=2,
                                                     sort_keys=True).encode()+b"\n"},save)
    print(stage,len(requests),"VLM requests,",protocol["vlm_wires"],"different payloads,",
          len(seen),"frames field-checked"+(" with video" if images else ""))
    return requests

def decoded(wire,model,candidates):
    choice, = wire["choices"]
    content = choice["message"]["content"]
    if choice["finish_reason"]!="stop":
        return "truncated",{}
    try:
        data = json.loads(content)
        return "ok",rq.decode_answer(data,model,candidates)
    except (KeyError,ValueError,IndexError,AttributeError,TypeError) as exc:
        return "invalid",dict(error=str(exc))


def features(body):
    """Count visible inconsistencies in completed JSON only. Failed data never enter ranking."""
    choice, = body["choices"]
    result = dict(list_decoded=0,listed=0,named_parent=0,parent_zero=0,
                  unknown_with_parent=0,uncoupled_parent=0,missing_label=0,zero_child=0)
    if choice["finish_reason"]!="stop":
        return result
    try:
        value = json.loads(choice["message"]["content"])
    except (ValueError,TypeError):
        return result
    if not isinstance(value,dict) or not isinstance(value.get("items"),list):
        return result
    items = value["items"]
    if not all(isinstance(x,dict) for x in items):
        return result
    result.update(list_decoded=1,listed=len(items))
    for item in items:
        parent = item.get("parent","")
        named = isinstance(parent,str) and bool(parent.strip())
        zero = item.get("parent_bbox")==[0,0,0,0]
        relation = item.get("predicate")
        label = item.get("label")
        result["named_parent"] += int(named)
        result["parent_zero"] += int(named and zero)
        result["unknown_with_parent"] += int(named and relation=="unknown")
        result["uncoupled_parent"] += int(not named and (not zero or relation!="unknown"))
        result["missing_label"] += int(not isinstance(label,str) or not label.strip())
        result["zero_child"] += int(item.get("bbox")==[0,0,0,0])
    return result


def checked_response(path,spec,candidates,payload_sha,stored,outcome):
    model = spec["model"]
    require(stored["http_status"]==200 and sha(path/"response.bin")==stored["response_sha256"] and
            stored["payload_sha256"]==payload_sha and re.fullmatch(model+"-[a-f0-9]{12}",stored["server"]),
            "wrong selected response")
    wire = read(path/"response.bin")
    choice, = wire["choices"]
    state,reply = decoded(wire,model,candidates)
    require(state==outcome==stored.get("_outcome","ok") and stored["text"]==choice["message"]["content"]
            and stored["usage"]==wire["usage"] and stored["finish_reason"]==choice["finish_reason"]
            and all(stored[k]==v for k,v in reply.items()),"response drift")
    if state=="ok":
        require(json.loads(stored["text"])==stored["data"] and not spec["candidate_omissions"],
                "changed decoded response")
    return dict(status=state,text=digest(stored["text"].encode()),wire=payload_sha,
                finish=stored["finish_reason"],tokens=wire["usage"]["completion_tokens"],
                observations=len(reply.get("observations",[])),
                parents=sum(bool(x["parent"]) for x in reply.get("observations",[])),
                overflow=int(reply.get("overflow",False)),error=reply.get("error",""),
                normalized=digest(reply) if state=="ok" else "NA",server=stored["server"],
                response=stored["response_sha256"],**features(wire))


def pair(a,b):
    require(a["frame"]==b["frame"] and a["method"][-1]==b["method"][-1] and
            a["method"]=="I5-"+b["method"][-1] and b["method"]=="I6-"+a["method"][-1] and
            a["wire"]==b["wire"] and a["attempt"]!=b["attempt"],"unmatched pair")
    valid = a["status"]==b["status"]=="ok"
    return dict(model=a["method"][-1],frame=a["frame"],first=a["status"],second=b["status"],
                both_ok=int(valid),same_text=int(a["text"]==b["text"]),same_stop=int(a["finish"]==b["finish"]),
                same_list=int(a["normalized"]==b["normalized"]) if valid else "NA",
                i5_count=a["observations"] if a["status"]=="ok" else "NA",
                i6_count=b["observations"] if b["status"]=="ok" else "NA")


def per_method(records,answer,detector_seconds=0.):
    methods = {x["method"] for x in records}
    require(methods=={answer["method"]} and len(records)==answer["scope_frames"],"method scope")
    # The original ranker sums only accepted VLM requests plus any DINO stage.
    # Preserve that quantity and separately account for failed / truncated work.
    require(all(math.isfinite(r["seconds"]) and r["seconds"]>=0 for r in records) and
            math.isfinite(detector_seconds) and detector_seconds>=0 and
            (answer["method"].startswith("I6-D-") or detector_seconds==0),"invalid timing")
    good = math.fsum(r["seconds"] for r in records if r["status"]=="ok")
    bad = math.fsum(r["seconds"] for r in records if r["status"]!="ok")
    require(math.isclose(good+detector_seconds,answer["selected_attempt_seconds"],
                         rel_tol=1e-10,abs_tol=1e-6),"unexpected ranked attempt seconds")
    states = Counter(r["status"] for r in records)
    visible = [r for r in records if r["observations"]]
    ranked = answer["ranked"]
    latest = max((x["time"] for x in visible),default=None)
    require(len(records)==len({r["frame"] for r in records}) and
            (ranked[0]["last"]["t_ms"] if ranked else None)==latest and
            sum(x["sightings"] for x in ranked)==sum(r["observations"] for r in records) and
            (not answer["failed_seed_frames"] or answer["state"]=="incomplete"),
            "lost observation or bad last frame")
    return dict(method=answer["method"],frames=len(records),success=states["ok"],invalid=states["invalid"],
                truncated=states["truncated"],overflow=sum(r["overflow"] for r in records),
                nonempty=len(visible),items=sum(r["observations"] for r in records),
                parents=sum(r["parents"] for r in records),tracks=len(ranked),
                latest_ms=latest if latest is not None else "NA",
                ties=sum(x["last"]["t_ms"]==latest for x in ranked),state=answer["state"],
                missing_seed=len(answer["failed_seed_frames"]),
                seconds=round(good+bad,3),valid_vlm_s=round(good,3),rejected_vlm_s=round(bad,3),
                detector_s=round(detector_seconds,3),all_requests_s=round(good+bad+detector_seconds,3),
                ranked_attempt_s=round(answer["selected_attempt_seconds"],3))


def replay(stage,ctx,folder,requested,save):
    cfg,q,tasks,ends,files = ctx
    source = OUT/stage
    items = []
    replies = {}
    artifacts = {x["artifact_id"]:x for byname in files.values() for x in byname.values()}
    require(len(artifacts)==sum(map(len,files.values())),"ambiguous artifact")
    ids = set()
    for tid,m,fid,req,candidates,wire in requested:
        t = tasks[tid]
        require(t["state"]=="finished" and t["selected_attempt_id"] not in ids,"incomplete or reused "+tid)
        key = t["selected_attempt_id"]
        ids.add(key)
        stored,path = chain.attempt(folder,t,req,ends,files,tasks)
        metrics = checked_response(path,req,candidates,wire,stored,t["outcome"])
        items.append(dict(method=m,frame=fid,time=cfg["frames"][fid]["t_ms"],attempt=key,
                          seconds=ends[key]["duration_s"],**metrics))
        if t["outcome"]=="ok":
            replies[tid] = stored
    require(read(folder/"summary.json")["first_open"] is None,"unfinished scan")
    reader = SimpleNamespace(tasks=tasks,artifacts=artifacts,folder=folder,result=replies.get)
    answers = [rq.result(reader,cfg,q,m) for m in cfg["methods"]]
    require(answers==list(rows(folder/"answers.jsonl")) and
            sum(x["scope_frames"] for x in answers)==len(requested),"different exported answers")
    dtime = {k:ends[t["selected_attempt_id"]]["duration_s"] for k,t in tasks.items() if k.startswith("D/")}
    require(len(dtime)==(570 if stage=="box" else 0) and
            all(math.isfinite(v) and v>=0 for v in dtime.values()),"incomplete detector time")
    stats = [per_method([r for r in items if r["method"]==a["method"]],a,
                        math.fsum(dtime.values()) if a["method"].startswith("I6-D-") else 0.)
             for a in answers]
    outputs = {"summary.tsv":audit.tsv(stats)}
    if stage=="box":
        by_key = {(r["method"],r["frame"]):r for r in items}
        pairs = [pair(by_key["I5-"+m,f],by_key["I6-"+m,f]) for m in "QG" for f in q["windows"]]
        require(len(pairs)==300,"expected 150 frames twice")
        outputs["paired.tsv"] = audit.tsv(pairs)
    audit.compare(source,outputs,save)
    records(source/"responses.tsv.gz",audit.tsv(items),save)
    records(source/"answers.jsonl.gz",b"".join(packed(r)+b"\n" for r in answers),save)
    print(outputs["summary.tsv"].decode(),end="")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stages",nargs="+",choices=tuple(FOLDERS))
    cli.add_argument("--original",action="store_true",help="use the original journals instead of released copies")
    cli.add_argument("--images",action="store_true",help="decode recorded frames and verify wire hashes")
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--register",action="store_true",help="maintainer only, pre-generation plans")
    group.add_argument("--save",action="store_true",help="maintainer only, completed outputs")
    group.add_argument("--plan-only",action="store_true")
    a = cli.parse_args()
    require(not (a.register or a.save) or a.original,"only original data can be frozen")
    for step in a.stages:
        src = FOLDERS[step]
        folder = src if a.original else chain.SNAPSHOTS/src.name
        ctx = registration(folder)
        requested = freeze(step,*ctx,folder,a.images,a.register)
        if not (a.plan_only or a.register):
            replay(step,ctx,folder,requested,a.save)


if __name__=="__main__":
    main()
