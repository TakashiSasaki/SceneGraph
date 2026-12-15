"""Replay each crop, request and completion, without labelling candidate frequency as correctness."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import bottle_check as b
from bottle_check import HERE,ROOT,require,sha,digest,stream_rows,packed,read,write

def accepted(mode,answer):
    if answer in ("uncertain",None):
        return "unknown"
    require(answer in b.OPTIONS[mode],"invalid choice")
    return "accept" if answer==("yes" if mode=="verify" else "bottle") else "reject"


def summarize(cases,answers):
    counts=defaultdict(Counter)
    for r in cases:
        group="storage" if r["run_id"]=="storage-v1" else "carrying"
        for view in b.MARGINS:
            for mode in b.OPTIONS:
                q,g=[answers[(r["id"],m,view,mode)] for m in "QG"]
                votes=dict(Q=q,G=g,both="accept" if q==g=="accept" else "reject" if q==g=="reject" else "unknown",
                           either="accept" if "accept" in (q,g) else "reject" if q==g=="reject" else "unknown")
                for threshold in (["low","standard"] if r["standard"] else ["low"]):
                    key="/".join([group,threshold,view,mode])
                    for name,state in votes.items():
                        counts[key][name+"/"+state]+=1
                    counts[key]["n"]+=1
                    counts[key]["disagree"]+=int({q,g}=={"accept","reject"})
    return counts


def replay(folder,publish):
    meta=read(folder/"manifest.json")
    cfg=meta["config"]
    fp=digest(cfg)
    require(meta["config_sha256"]==fp and cfg["items"]==b.registered(),"changed inputs")
    for name,ref in cfg["code"].items():
        path=(HERE/name if (HERE/name).exists() else HERE.parent/"015"/name)
        require(sha(path)==ref,"changed code "+name)
    tasks={t["task_id"]:t for t in stream_rows(folder/"tasks.jsonl")}
    history=defaultdict(list)
    end={}
    for a in stream_rows(folder/"attempts.jsonl"):
        if a["event"]=="start":
            history[a["task_id"]].append(a["attempt_id"])
        else:
            require(a["event"]=="end" and a["attempt_id"] not in end,"duplicate attempt")
            end[a["attempt_id"]]=a
    artifacts={a["artifact_id"]:a for a in stream_rows(folder/"artifacts.jsonl")}
    require(len(tasks)==328 and set(history)<=set(tasks),"invalid ledger")
    detail=[]
    for r in cfg["items"]:
        original=(ROOT/r["path"]).read_bytes()
        for view,margin in b.MARGINS.items():
            raw,rect,boxes=b.v.crop(original,[dict(bbox=r["box"])],margin)
            h=digest(raw)
            require(sha(folder/"images"/(h+".jpg"))==h,"crop changed")
            for model in "QG":
                for mode in b.OPTIONS:
                    req=b.request(model,mode,raw,boxes[0])
                    tid="-".join([model,view,mode])+"/"+r["id"]
                    t=tasks.pop(tid)
                    require(t["input_artifact_ids"]==[r["proof"],r["image"],h] and
                            t["meta"]["rect"]==rect and t["meta"]["bbox"]==boxes[0] and
                            t["meta"]["spec"]==digest(req),"wrong crop or request")
                    versions=[]
                    for number,aid in enumerate(history[tid],1):
                        a=end.pop(aid)
                        require(a["task_id"]==tid and a["attempt_no"]==number,"attempt lineage")
                        paths={}
                        for k in a["output_artifact_ids"]:
                            item=artifacts[k]
                            path=folder/item["path"]
                            require(path.resolve().is_relative_to(folder.resolve()) and
                                item["attempt_id"]==aid and item["task_id"]==tid and sha(path)==item["sha256"],
                                "changed output")
                            paths[path.name]=path
                        response=read(paths["output.json"])
                        require(read(paths["input.json"])==req and
                                response["request_sha256"]==t["request_sha256"]==digest([fp,req])
                                and response["outcome"]==a["outcome"],"request changed")
                        prediction=None
                        if response["outcome"]=="ok":
                            value=response["result"]
                            actual=read(paths["response.bin"])["choices"][0]
                            require(value["response_sha256"]==sha(paths["response.bin"]) and
                                   actual["finish_reason"]=="stop" and
                                   json.loads(actual["message"]["content"])==value["data"],"raw answer differs")
                            prediction=value["data"]["answer"]
                        versions.append(dict(attempt=aid,status=response["outcome"],answer=prediction,
                              decision=accepted(mode,prediction),seconds=response["duration_s"],source=a["log_ref"]))
                    if versions:
                        require(t["selected_attempt_id"]==versions[-1]["attempt"] and t["state"]=="finished","unfinished")
                    else:
                        require(not publish and t["state"]=="planned","incomplete")
                    detail.append(dict(id=r["id"],model=model,view=view,mode=mode,task=tid,versions=versions))
    require(not tasks and not end,"unaccounted task")
    print("Planned",len(detail),"processed",sum(bool(d["versions"]) for d in detail))
    if not publish:
        return
    report=dict(sha256=fp,scorer=sha(Path(__file__)),scope="DINO proposals only, no human labels",details=detail)
    for part,idx in (("first",0),("selected",-1)):
        votes={(d["id"],d["model"],d["view"],d["mode"]):d["versions"][idx]["decision"] for d in detail}
        report[part]=summarize(cfg["items"],votes)
    path=HERE/"measurements"/(folder.name+".json")
    if not path.exists():
        write(path,report)
    require(path.read_bytes()==packed(report)+b"\n","different results")
    for group,row in report["first"].items():
        print(group,row["n"],*[row[k+"/accept"] for k in ("Q","G","both","either")],row["disagree"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--publish",action="store_true")
    replay(HERE/"runs"/"bottle-check-v1",p.parse_args().publish)
