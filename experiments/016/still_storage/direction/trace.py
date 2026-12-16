"""Trace directed relations through model-side candidate IDs to their unedited raw replies."""
import argparse
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path

from reverse import c,load,require,save_or_check,packed,digest,sha,HERE

RUN=HERE.parent/".local/runs/transfer-v1"


def original(v,tasks,fp):
    row=tasks[v]
    path=(RUN/row["path"]).resolve()
    require(path.parent==RUN.resolve()/"raw"/row["attempt"][:2]/row["attempt"] and
            path.name=="output.json" and row["stage"] in ("P","F"),"unrecognized relation")
    spec=json.loads(path.with_name("input.json").read_bytes())
    answer=json.loads(path.read_bytes())
    res=answer["result"]
    body=path.with_name("response.bin")
    require(answer["request_sha256"]==digest([fp,spec])==row["input"] and
            sha(body)==res["response_sha256"] and row["outcome"]==answer["outcome"]=="ok","wrong evidence")
    first=json.loads(body.read_bytes())["choices"][0]
    text=first["message"]["content"]
    require(first["finish_reason"]=="stop" and res["text"]==text and json.loads(text)==res["data"],"response mismatch")
    presented=spec["coordinates"]["display"]
    require(len(presented)==len(set(presented.values())),"non-bijective IDs")
    named=json.loads(spec["prompt"].split("Candidates: ")[-1])
    require({q["id"] for q in named}==presented.keys(),"presentation drift")
    return spec,res,row["attempt"],{presented[n["id"]]:n["label"] for n in named}


def identify(e,spec,res,nodes,names):
    display=spec["coordinates"]["display"]
    key=(e["subject_id"],e["predicate"],e["object_id"])
    require(all(nodes[i]["label"]==names[i] for i in key[::2]),"candidate label drift")
    for j,x in enumerate(res["data"]["edges"]):
        if (display[x["subject_id"]],x["predicate"],display[x["object_id"]])==key:
            return j,x
    raise ValueError("directed edge not in raw response")


def audit():
    graphs,old,source=load("transfer")
    tasks={t["id"]:t for t in c.unpack(source/"tasks.jsonl.gz")}
    cfg=json.loads((RUN/"manifest.json").read_bytes())
    fp=digest(cfg["config"])
    require(fp==cfg["config_sha256"],"wrong source run")
    lookup=lru_cache(None)(lambda tid:original(tid,tasks,fp))
    output=[]
    for g in graphs:
        score=old[g["id"],g["condition"]]
        nodes={o["id"]:o for o in g["nodes"]}
        matches={x["id"]:x["typed"] for x in score["objects"] if x.get("typed")}
        for x in score["objects"]:
            if not x.get("both"):
                continue
            a=matches[x["id"]]
            b=matches[x["target"]]
            p=x["predicate"]
            evidence=[]
            for direction,subject,obj in (("hit",a,b),("reverse",b,a)):
                selected=[e for e in g["edges"] if (e["subject_id"],e["predicate"],e["object_id"])==(subject,p,obj)]
                require(bool(selected)==x[direction],"score mismatch")
                for e in selected:
                    v=e["via"]
                    spec,res,aid,names=lookup(v)
                    require(spec["coordinates"]["original_sha256"]==g["image"],"wrong image")
                    j,raw=identify(e,spec,res,nodes,names)
                    evidence.append(dict(direction=direction,task=v,attempt=aid,response=res["response_sha256"],
                                         index=j,subject=raw["subject_id"],object=raw["object_id"],
                                         subject_label=names[subject],object_label=names[obj]))
            if not evidence:
                evidence=[dict(direction="neither")]
            for row in evidence:
                output.append(dict(image=g["id"],medium=score["medium"],condition=g["condition"],
                    child=x["id"],parent=x["target"],predicate=p,child_candidate=a,parent_candidate=b,
                    hit=int(x["hit"]),reverse=int(x["reverse"]),**row))
    counts=Counter(r["direction"] for r in output)
    require(counts["hit"]==sum(s["counts"]["hits"] for s in old.values()) and
            counts["reverse"]==sum(s["counts"]["reverse"] for s in old.values()),"missing evidence")
    data=c.as_tsv(output)
    proof=dict(code=sha(Path(__file__)),source=sha(source/"receipt.json"),run=fp,
               tasks=lookup.cache_info().currsize,rows=len(output),counts=counts,sha256=digest(data))
    return {"raw_edges.tsv":data,"raw_receipt.json":packed(proof)+b"\n"}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    for name,data in audit().items():
        save_or_check(HERE/"reports/transfer"/name,data,args.save)
        print(name,digest(data))
