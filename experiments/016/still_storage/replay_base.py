"""Verify initial graphs at the image level, including original payloads and missing requests."""
from collections import Counter
import argparse
import gzip
import io
from PIL import Image
import sys

import base_runs as src
from base_runs import (HERE, EXP, REG, BINS, Archive, D_ONLY, VLM, r, check, require,
                       digest, sha, read, save_or_check, packed, stream_rows)
sys.path.insert(0,str(BINS/"graph_compare"))
from trace_graph import validate_call
from archive import verify_detector, verify_graph
from isolation.replay import check_query


def compress(items):
    buf = io.BytesIO()
    with gzip.GzipFile(filename="",mode="wb",fileobj=buf,mtime=0) as out:
        for item in items:
            out.write(packed(item)+b"\n")
    return buf.getvalue()


def selected(arc,tid,attempts):
    task = arc.tasks[tid]
    logs = attempts.get(tid,[])
    state = task["state"]
    info = dict(task=tid,run=arc.name,config=arc.fp,state=state,parents=task["parent_task_ids"],
                outcome=task.get("outcome",state),attempts=logs)
    if state=="upstream_failed":
        require(not logs and any(arc.tasks[p].get("outcome")!="ok" for p in task["parent_task_ids"]),
                "unexplained parent failure")
        return dict(**info,reason=task.get("reason"))
    req,res,path,sec = arc.evidence(tid)
    aid = task["selected_attempt_id"]
    require((state=="reused" and not logs and arc.tasks[task["reused_from"]]["selected_attempt_id"]==aid)
            or (state=="finished" and logs and logs[-1]["id"]==aid),"selected attempt")
    return dict(**info,attempt=aid,reused_from=task.get("reused_from"),path=path,
                input=task["request_sha256"],result=arc.art[task["response_artifact_id"]]["sha256"],
                wire=res.get("payload_sha256"),response=res.get("raw_sha256",res.get("response_sha256")),
                seconds=sec,issues=res.get("issues",[]),finish=res.get("finish_reason"))


def collect(mode):
    panel,cfg = check()
    archives = {f.name:Archive(f) for f in src.ALL}
    attempts = {}
    for name,arc in archives.items():
        require(arc.cfg==cfg[name],"wrong data source")
        traces = attempts[name] = {}
        for start in arc.rows("attempts"):
            if start["event"]!="start":
                continue
            aid = start["attempt_id"]
            end = arc.ends.get(aid,{})
            traces.setdefault(start["task_id"],[]).append(dict(id=aid,start=start["utc"],end=end.get("utc"),
                seconds=end.get("duration_s"),outcome=end.get("outcome"),number=start["attempt_no"]))
    outputs,proof = [],{}
    def record(arc,tid):
        key = arc.name+":"+tid
        entry = selected(arc,tid,attempts[arc.name])
        require(proof.setdefault(key,entry)==entry,"receipt drift")
        return key
    for p in panel:
        d,v = archives[p["detector"]],archives[p["graphs"]]
        uid = p["src"]
        raw = d.raw(uid)
        require(digest(raw)==p["image"] and d.sources[uid]==v.sources[uid],"changed image")
        with Image.open(io.BytesIO(raw)) as im:
            size = im.size
        seen = {}
        def add(c,row,receipts,geo=False):
            edges = r.geometry(row["nodes"]) if geo else row["edges"]
            outputs.append(dict(id=p["id"],image=p["image"],condition=c,
                 outcome=row["outcome"],nodes=row["nodes"],edges=edges,receipts=receipts))
        for condition in ("R2-D","R2-low"):
            row,deps = verify_detector(d,d.sources[uid],condition,r.VOCAB,"gpu")
            if condition=="R2-D":
                for t in deps:
                    req,out,path,_ = d.evidence(t)
                    check_query(t,req,out,(d.folder/path).with_name("raw.npz"),size)
            keys = [record(d,k) for k in [*deps,row["task_id"]]]
            require(row["outcome"]=="ok" and not row["edges"],"unusable D source")
            seen[condition] = row
            add(condition,row,keys)
            add("R2-geo" if condition=="R2-D" else "R2-geo-low",row,keys,True)
        if mode=="detector":
            continue
        if d!=v:
            dtid = "R2-D/"+uid
            imported = v.row(dtid)
            require(v.evidence(dtid)[1]==d.evidence(dtid)[1] and
                    imported["nodes"]==seen["R2-D"]["nodes"],"imported detector changed")
            record(v,dtid)
        for c in VLM:
            tid = c+"/"+uid
            if mode=="available" and tid not in v.pred:
                continue
            row,deps = verify_graph(v,v.sources[uid],c,raw,seen)
            require(row["task_id"]==tid and (deps or not v.tasks[tid]["parent_task_ids"]),"graph parents")
            if row["outcome"]!="upstream_failed":
                req,out,path,_ = v.evidence(tid)
                if not req.get("no_candidates"):
                    validate_call(v,row,raw,req,out,path,c[-1])
            seen[c] = row
            keys = [record(v,k) for k in [*deps,tid]]
            if "R2-D/"+uid in deps:
                keys += [record(d,k) for k in [*d.tasks["R2-D/"+uid]["parent_task_ids"],"R2-D/"+uid]]
            add(c,row,list(dict.fromkeys(keys)))
    for arc in archives.values():
        arc.check_pin()
    require(len(outputs)==len({(x["id"],x["condition"]) for x in outputs}),"duplicates")
    if mode!="available":
        ids = [(x["id"],x["condition"]) for x in stream_rows(REG/"units.jsonl")
               if mode!="detector" or x["condition"] in D_ONLY]
        require(ids==[(x["id"],x["condition"]) for x in outputs],"missing/reordered outputs")
    return outputs,proof


def main(mode,save):
    outputs,proof = collect(mode)
    report = dict(plan=sha(REG/"plan.json"),outputs=digest(outputs),receipts=digest(proof),
                  status=Counter(x["outcome"] for x in outputs),verified=len(proof))
    print(mode,len(outputs),report["status"],"receipts",len(proof))
    if mode=="available":
        require(not save,"partial analysis is not saved")
        return
    files = {"graphs.jsonl.gz":compress(outputs),"receipts.jsonl.gz":compress(
              [dict(key=k,**a) for k,a in sorted(proof.items())]),"receipt.json":packed(report)+b"\n"}
    for name,data in files.items():
        save_or_check(REG/mode/name,data,save)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["available","detector","all"])
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    main(args.mode,args.save)
