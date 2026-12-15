"""Audit archived response hashes, repetitions, malformed boxes and contradictory parents."""
import re
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
from frames import HERE,digest,lines,load,save


def assess(answer):
    result=answer["result"] or {}
    txt=result.get("text") or ""
    data=result.get("data",{}) or {}
    nodes=data.get("nodes",[])
    ids=Counter(n.get("id") for n in nodes)
    edges=data.get("edges",[])
    repeats=Counter(t.strip() for t in re.split(r"(?<=[。.!?])\s+|\n+",txt) if len(t.strip())>=12)
    common=repeats.most_common(1)
    duplicate=Counter()
    for e in edges:
        duplicate[(e.get("subject_id"),e.get("predicate"),e.get("object_id"))]+=1
    parents=defaultdict(set)
    for e in result.get("edges",[]):
        if e.get("predicate") in ("inside","on","part_of","located_in"):
            parents[e["subject_id"]].add(e["object_id"])
    return dict(outcome=answer["outcome"],seconds=answer["duration_s"],
        end_reason=result.get("finish_reason"),completion_tokens=result.get("usage",{}).get("completion_tokens"),
        error=result.get("error") or answer.get("error"),raw_nodes=len(nodes),raw_edges=len(edges),
        valid_nodes=len(result.get("nodes",[])),valid_edges=len(result.get("edges",[])),
        repeated_ids={k:n for k,n in ids.items() if n>1},empty_labels=[n.get("id") for n in nodes if not n.get("label")],
        bad_box_ids=[n.get("id") for n in nodes if "bbox" in n and
                     (len(n["bbox"])!=4 or n["bbox"][0]>=n["bbox"][2] or n["bbox"][1]>=n["bbox"][3])],
        duplicate_edges=sum(n-1 for n in duplicate.values()),conflicting_parents={k:sorted(v) for k,v in parents.items() if len(v)>1},
        most_repeated=common[0][0][:180] if common and common[0][1]>1 else None,
        occurrences=common[0][1] if common else 0)


def audit(folder):
    manifest=load(folder/"manifest.json")
    tasks={}
    for row in lines(folder/"tasks.jsonl"):
        tasks[row["task_id"]]=row
    artifacts={r["artifact_id"]:r for r in lines(folder/"artifacts.jsonl")}
    summary=defaultdict(Counter)
    result=[]
    for key,t in sorted(tasks.items()):
        if t["stage"]!="record":
            continue
        name=t["condition_id"]
        summary[name][t.get("outcome",t["state"])]+=1
        for a in t.get("output_artifact_ids",[]):
            file=artifacts[a]
            if digest(folder/file["path"])!=file["sha256"]:
                raise ValueError("corrupt artifact")
        if "response_artifact_id" not in t:
            continue
        ref=artifacts[t["response_artifact_id"]]
        answer=load(folder/ref["path"])
        result.append(dict(task_id=key,attempt=t["selected_attempt_id"],ref=ref["path"],sha256=ref["sha256"],
                          **assess(answer)))
    return dict(run=manifest["run_id"],config_sha256=manifest["config_sha256"],code_sha256=digest(Path(__file__)),
                last_event=max(t["event_seq"] for t in tasks.values()),summary=dict(summary),measurements=result)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    report=audit(HERE/"runs"/args.run)
    if args.out:
        if args.out.exists():
            if load(args.out)!=report:
                raise ValueError("snapshot changed")
            print("reproduced")
        else:
            save(args.out,report)
    print(json.dumps(report["summary"]))
    for r in report["measurements"]:
        if r["outcome"]!="ok" or r["conflicting_parents"]:
            print(r["task_id"],r["outcome"],r["error"],r["occurrences"],r["repeated_ids"],r["conflicting_parents"])
