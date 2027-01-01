"""Separate graph validation failures from timeouts and token limits on the sealed PC prefix."""
import argparse
import ast
from collections import Counter
import csv
import gzip
import json
import sys

import local_prefix as prefix
from direct import repeat

LABEL_ERROR="duplicate id or malformed label"


def kinds(n):
    src=prefix.ROOT/"experiments/016/recognition.py"
    plan=json.loads(prefix.load(prefix.RECORDS/prefix.PLANS[n],"manifest.json"))
    prefix.require(prefix.sha(src.read_bytes())==plan["config"]["code"]["recognition.py"],"different decoder")
    expr,=[s.value for s in ast.parse(src.read_bytes()).body if isinstance(s,ast.Assign)
           and any(isinstance(k,ast.Name) and k.id=="KINDS" for k in s.targets)]
    return set(ast.literal_eval(expr))


def issues(nodes,allowed):
    """Reproduce the three checks in recognition.decode. Retain overlapping causes."""
    taken=set()
    reasons=[]
    for i,node in enumerate(nodes,1):
        if node["id"] in taken:reasons.append((i,"duplicate_id"))
        if not node["label"].strip():reasons.append((i,"blank_label"))
        if node["kind"] not in allowed:reasons.append((i,"bad_kind"))
        taken.add(node["id"])
    return reasons


def truncation(call,raw):
    """The prefix pins the generation limit, but has no server context receipt."""
    if call["outcome"]!="truncated":return "-",None
    prefix.require(prefix.sha(raw.encode())==call["response_sha256"],"truncated response hash")
    reply=json.loads(raw)
    ch,=reply["choices"]
    usage=reply["usage"]
    generated=usage["completion_tokens"]
    prefix.require(ch["finish_reason"]==call["finish"]
                   and usage["prompt_tokens"]==call["prompt_tokens"]
                   and generated==call["generated_tokens"],"truncated usage mismatch")
    if generated!=4096:return "other_truncation",None
    period=repeat(ch["message"]["content"])
    prefix.require(period==call["repeat_period_at_limit"],"truncated content mismatch")
    return "max_tokens",period


def inspect(n):
    calls=prefix.audit(n)
    prefix.require(bool(calls),"no saved prefix for this job")
    allowed=kinds(n)
    counts=Counter()
    details=[]
    number=0
    for p in sorted((prefix.RECORDS/f"pc-{n}"/"prefix").glob("*.jsonl.gz")):
        with gzip.open(p,"rb") as stream:
            next(stream)
            for line in stream:
                row=json.loads(line)
                a=row["end"]
                prefix.require(calls[number]["attempt"]==a["attempt_id"],"changed attempt order")
                number+=1
                mode,_,frame=a["task_id"].split("/")
                model=mode.split("-")[1]
                counts[model,a["outcome"]]+=1
                if a["outcome"]=="ok":continue
                data=json.loads(row["files"]["output.json"])["result"] or {}
                error=data.get("error") or a.get("error")
                failed=[]
                if a["outcome"]=="invalid" and error==LABEL_ERROR:
                    raw=row["files"]["response.bin"]
                    reply=json.loads(raw)["choices"][0]
                    graph=json.loads(reply["message"]["content"])
                    prefix.require(graph==data["data"] and reply["finish_reason"]==data["finish_reason"]=="stop"
                                   and prefix.sha(raw.encode())==data["response_sha256"],"not a stopped graph")
                    failed=issues(graph["nodes"],allowed)
                    prefix.require(bool(failed),"expected a decoder failure")
                reasons=",".join(sorted({why for _,why in failed})) or a["outcome"]
                call=calls[number-1]
                limit,period=truncation(call,row["files"].get("response.bin",""))
                details.append(dict(index=number,model=model,mode=mode,frame=frame,attempt=a["attempt_id"],
                                    outcome=a["outcome"],finish=data.get("finish_reason") or "-",
                                    issues=reasons,positions=",".join(f"{i}/{why}" for i,why in failed) or "-",
                                    limit_evidence=limit,prompt_tokens=call["prompt_tokens"],
                                    generated_tokens=call["generated_tokens"],period_chars=period,
                                    duration_s=call["duration_s"],task=call["task"]))
    prefix.require(number==len(calls),"incomplete scan")
    return counts,details


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number",type=int,choices=tuple(prefix.PLANS))
    parser.add_argument("--rows",action="store_true",help="write one TSV row per non-ok request")
    args=parser.parse_args()
    counts,details=inspect(args.number)
    if args.rows:
        writer=csv.DictWriter(sys.stdout,delimiter="\t",lineterminator="\n",
            fieldnames=("index model mode frame attempt outcome finish issues positions "
                        "limit_evidence prompt_tokens generated_tokens period_chars duration_s task").split())
        writer.writeheader()
        writer.writerows(details)
    else:
        print("saved requests",sum(counts.values()),counts)
        print("one row per request",Counter((d["model"],d["issues"]) for d in details))
        print("distinct affected frames",len(set(d["frame"] for d in details)))
        limited=[d for d in details if d["limit_evidence"]=="max_tokens"]
        print("at generation limit",len(limited),"periodic tail",sum(bool(d["period_chars"]) for d in limited),
              "seconds",round(sum(d["duration_s"] for d in limited),3))
