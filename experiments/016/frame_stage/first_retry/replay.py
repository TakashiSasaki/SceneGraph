"""Rebuild requests, compare wire evidence and parse the six matched inventory probes."""
import argparse
import base64
from collections import Counter
import csv
import io
import json
from pathlib import Path
import re

import probe as p
from probe import s,read,digest,require,sha,put,HERE,ORIGINAL,RUN


def stats(names):
    grams = []
    for name in names:
        tokens = re.findall("[a-z]+",name.lower())
        grams.extend(tuple(tokens[i:i+4]) for i in range(len(tokens)-3))
    return dict(longest=max(map(len,names),default=0),over64=sum(len(k)>64 for k in names),
                most_common_four_words=max(Counter(grams).values(),default=0))


def payload(spec,data):
    url = "data:image/jpeg;base64,"+base64.b64encode(data).decode()
    message = [{"type":"image_url","image_url":{"url":url}},{"type":"text","text":spec["prompt"]}]
    return dict(model="local",messages=[dict(role="user",content=message)],**spec["settings"],
                response_format=dict(type="json_schema",json_schema=dict(name="scene",schema=spec["schema"])))


def report(unit,key,spec,aid,data,size,fp):
    folder = (ORIGINAL if key=="original" else RUN)/"raw"/aid[:2]/aid
    output = read(folder/"output.json")
    require(read(folder/"input.json")==spec and output["request_sha256"]==digest([fp,spec])
            and spec["image_sha256"]==digest(data),"changed input or model")
    result = output["result"] or {}
    state = output["outcome"]
    wire = folder/"response.bin"
    if wire.exists() and result.get("response_sha256"):
        require(sha(wire)==result["response_sha256"] and result["payload_sha256"]==digest(payload(spec,data)),
                "response or payload mismatch")
    names = []
    if state in ("ok","truncated"):
        response = read(wire)
        first = response["choices"][0]
        text = first["message"]["content"]
        require(first["finish_reason"]==result["finish_reason"] and text==result["text"]
                and response["usage"]==result["usage"],"saved response differs")
        if state=="ok":
            body = json.loads(text)
            check = s.normalize_items(body,"objects","G",spec["rect"],size,
                                      spec["schema"]["properties"]["nodes"]["maxItems"])
            require(first["finish_reason"]=="stop" and result["data"]==body and
                    all(result[k]==v for k,v in check.items()),"decoded items mismatch")
            names = [n["label"] for n in body["nodes"]]
        else:
            require(first["finish_reason"]!="stop" and not result.get("items"),"truncation")
            # Incomplete strings are diagnostic only and never counted as nodes.
            names = re.findall(r'"label"\s*:\s*"([^"]*)',text)
    return dict(unit=unit,group="failed" if unit in p.TO_TEST[:3] else "succeeded",
                variant=key,attempt=aid,state=state,finish=result.get("finish_reason","-"),
                seconds=output["duration_s"],tokens=result.get("usage",{}).get("completion_tokens"),
                valid_nodes=len(names) if state=="ok" else None,
                empty=int(not names) if state=="ok" else None,
                needs_split=int(result.get("hit_limit",False)) if state=="ok" else None,
                **stats(names),response=result.get("response_sha256","-"),output=sha(folder/"output.json"))


def originals(cfg,blobs,size):
    fp = read(ORIGINAL/"manifest.json")["config_sha256"]
    return [report(x["unit"],"original",x["spec"],x["attempt"],blobs[x["unit"]],size,fp)
            for x in cfg["baseline"]]


def encode(items):
    target = io.StringIO()
    w = csv.DictWriter(target,fieldnames=list(items[0]),delimiter="\t",lineterminator="\n")
    w.writeheader()
    for row in items:
        w.writerow({k:v if v is not None else "-" for k,v in row.items()})
    return target.getvalue().encode()


def verify(save):
    with p.a.recipe():
        cfg,tasks,blobs,size = p.config()
        rows = originals(cfg,blobs,size)
        fp = digest(cfg)
        require(read(RUN/"manifest.json")==dict(run_id=RUN.name,config=cfg,config_sha256=fp),"manifest")
        for script in [*s.SCRIPTS,Path(p.__file__),HERE/"PLAN.md"]:
            require(sha(RUN/"recipe"/script.name)==sha(script),"changed generator")
    pins = {k:sha(RUN/(k+".jsonl")) for k in ("tasks","artifacts","attempts")}
    history = list(s.stream_rows(RUN/"attempts.jsonl"))
    outputs = {x["attempt_id"]:x for x in history if x["event"]=="end"}
    starts = {x["attempt_id"]:x for x in history if x["event"]=="start"}
    require(outputs.keys()==starts.keys() and len(history)==2*len(starts),"attempt gap")
    stored = {x["task_id"]:x for x in s.stream_rows(RUN/"tasks.jsonl")}
    require(list(stored)==[t["task_id"] for t in tasks],"foreign or missing tasks")
    for x in s.stream_rows(RUN/"artifacts.jsonl"):
        path = (RUN/x["path"]).resolve()
        require(path.is_relative_to(RUN/"raw") and x["run_id"]==RUN.name and x["attempt_id"] in starts
                and x["task_id"]==starts[x["attempt_id"]]["task_id"] and sha(path)==x["sha256"],"artifact")
    for t in tasks:
        key = t["task_id"]
        z = stored[key]
        spec = t["spec"]
        unit = t["unit"]
        require(z["state"]=="finished" and z["request_sha256"]==digest([fp,spec]) and not z["cacheable"]
                and z["config_sha256"]==fp and z["input_artifact_ids"]==[spec["image_sha256"]],"task identity")
        aid = z["selected_attempt_id"]
        ids = [a for a in starts if starts[a]["task_id"]==key]
        require(ids and aid==ids[-1] and outputs[aid]["outcome"]==z["outcome"],"selected attempt")
        rows.append(report(unit,t["condition"],spec,aid,blobs[unit],size,fp))
    require(len(rows)==24 and all(sha(RUN/(k+".jsonl"))==h for k,h in pins.items()),"journal changed")
    counts = []
    for group in ("failed","succeeded"):
        for key in p.VARIANTS:
            selected = [x for x in rows if x["variant"]==key and x["group"]==group]
            require(len(selected)==3,"bad pairing")
            valid = [x for x in selected if x["state"]=="ok"]
            counts.append(dict(group=group,variant=key,ok=len(valid),truncated=sum(
                x["state"]=="truncated" for x in selected),empty=sum(x["empty"] for x in valid),
                split=sum(x["needs_split"] for x in valid),valid_nodes=sum(x["valid_nodes"] for x in valid),
                long_completed=sum(x["over64"] for x in valid),selected_seconds=sum(x["seconds"] or 0 for x in selected)))
    for fn,items in (("rows.tsv",rows),("summary.tsv",counts)):
        put(HERE/"reports"/fn,encode(items),save)
    receipt = dict(source=fp,journal=pins,attempts=len(outputs),seconds=sum(
        x["duration_s"] or 0 for x in outputs.values()),code=sha(Path(__file__)),
        rows=digest(encode(rows)),summary=digest(encode(counts)))
    put(HERE/"reports/receipt.json",s.packed(receipt)+b"\n",save)
    print(encode(counts).decode())


if __name__=="__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--save",action="store_true")
    verify(arg.parse_args().save)
