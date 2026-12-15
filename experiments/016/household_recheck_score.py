"""Replay full and local checks, including rejected, missing and conflicting product decisions."""
from pathlib import Path
import argparse
import json
import sys
from collections import Counter,defaultdict
from unittest.mock import patch
import household_recheck as h
from household_recheck import (HERE,DEST,search,read,digest,require,sha,packed,preserve,read_frames,PRODUCTS)
from sg_log import stream_rows
sys.path.insert(0,str(HERE/"household_eval"))
import survey_reference as refs
import survey_score as scoring


def checked(cfg,complete):
    require(read(DEST/"manifest.json")["config"]==cfg,"different source")
    tasks={t["task_id"]:t for t in stream_rows(DEST/"tasks.jsonl")}
    if complete:
        ends={r["attempt_id"]:r for r in stream_rows(DEST/"attempts.jsonl") if r["event"]=="end"}
        arts={r["artifact_id"]:r for r in stream_rows(DEST/"artifacts.jsonl")}
    votes={}
    for tid,tag,region,inp,meta,image,req in h.tasks(cfg):
        t=tasks.pop(tid)
        require(t["input_artifact_ids"]==inp and meta==t["meta"] and t["config_sha256"]==digest(cfg),
                "new task inputs")
        if meta["view"]=="crop":
            require((DEST/"images"/(inp[-1]+".jpg")).read_bytes()==image,"wrong crop")
        if not complete:
            continue
        aid=t["selected_attempt_id"]
        a=ends[aid]
        require(t["state"]=="finished" and a["task_id"]==tid and
                t["request_sha256"]==a["request_sha256"]==digest([digest(cfg),req]) and
                a["output_artifact_ids"]==t["output_artifact_ids"],"bad selected attempt")
        files={}
        for key in t["output_artifact_ids"]:
            item=arts[key]
            path=(DEST/item["path"]).resolve()
            require(item["attempt_id"]==aid and item["task_id"]==tid and
                    path.parent==DEST/"raw"/aid[:2]/aid and sha(path)==item["sha256"],"changed evidence")
            files[path.name]=path
        data=read(files["output.json"])
        require(read(files["input.json"])==req and data["outcome"]==t["outcome"]==a["outcome"] and
                data["request_sha256"]==t["request_sha256"],"attempt mismatch")
        reply=None
        if t["outcome"]=="ok":
            choice=read(files["response.bin"])["choices"][0]
            value=data["result"]
            require(sha(files["response.bin"])==value["response_sha256"] and choice["finish_reason"]=="stop"
                    and value["data"]==json.loads(choice["message"]["content"]),"bad classification")
            reply=value["data"]["answer"]
            require(reply in h.CHOICES,"unlisted response")
        votes[tid]=dict(answer=reply,status=t["outcome"],attempt=aid,ref=a["log_ref"])
    require(not tasks and (not complete or len(votes)==600),"incomplete")
    return votes


def predictions(votes):
    baseline=read_frames("oneproduct","R2-D")
    methods=["D-representative"]
    if votes:
        methods.extend(m+"-"+v for v in h.VIEWS for m in ["Q","G","agree"])
    result=defaultdict(list)
    counts=defaultdict(Counter)
    for row in baseline:
        groups=h.partition(row["nodes"])
        for method in methods:
            nodes=[]
            c=counts[method]
            for g in groups:
                head=g["head"]
                key=row["id"]+"-"+head["id"]
                c["regions"]+=1
                if method=="D-representative":
                    answer=head["label"]
                else:
                    m,view=method.split("-")
                    v=[votes[k+"-"+view+"/"+key] for k in (m if m!="agree" else "QG")]
                    answer=v[0]["answer"]
                    if any(x["status"]!="ok" for x in v):
                        c["incomplete"]+=1
                        continue
                    if not all(x["answer"]==answer for x in v):
                        c["disagree"]+=1
                        continue
                if answer not in PRODUCTS:
                    c[answer]+=1
                    continue
                c["returned"]+=1
                c["changed"]+=int(head["label"]!=answer)
                nodes.append(dict(head,label=answer))
            result[method].append(dict(row,nodes=nodes,condition=method,
               source_ref="derived/"+method+"/"+row["id"]))
    return result,counts


def run(complete,score):
    stem="household-search-"+("recheck" if complete else "representative")+"-v1"
    dest=HERE/".local"/stem
    cfg=h.config()
    votes=checked(cfg,complete)
    rows,counts=predictions(votes)
    plan=dict(config=digest(cfg),votes=votes,methods=list(rows),outputs=digest(rows),
              code=sha(Path(__file__)),counts=counts)
    if score:
        require(read(dest/"recheck.json")==plan,"unsealed evidence")
    else:
        preserve(dest/"recheck.json",packed(plan)+b"\n")
    with patch.object(search,"read_frames",lambda g,c:rows[c]):
        search.execute(stem,["oneproduct"],list(rows),score)
    if score:
        samples,_=refs.load()
        details=[]
        stats={}
        for c,batch in rows.items():
            group=[]
            for s,r in zip(samples,batch,strict=True):
                require(s["frame_id"]==r["frame_id"] and s["sha256"]==r["sha256"],"wrong exposure")
                group.extend(scoring.score(s,r,search.PROMPTS["oneproduct"]))
            stats[c]=scoring.summarize(group)
            details.extend(group)
            print(c,counts[c],*[stats[c][k] for k in ("matched","kind_hit","product_hit")])
        blob=b"".join(packed(r)+b"\n" for r in details)
        preserve(dest/"matches.jsonl",blob)
        out=dict(plan=sha(dest/"recheck.json"),reference=sha(refs.TRUTH),details=digest(blob),
                 metrics=stats,counts=counts)
        preserve(HERE/"measurements"/(stem+"-detections.json"),packed(out)+b"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("step",choices=["rank","score"])
    p.add_argument("--control",action="store_true")
    a=p.parse_args()
    run(not a.control,a.step=="score")
