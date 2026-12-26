"""Replay recognition messages from the tracked sample. The main experiment is never imported as a CLI."""
import argparse
import gzip
import json
from pathlib import Path
import re
import sys

import diagnose_recognition as audit
from diagnose_recognition import BASE, digest, require, read

sys.path.insert(0,str(BASE))
import recognition as r


def collect(table):
    for row in table:
        if row["kind"]!="reply":
            continue
        key = row["attempt"]
        require(re.fullmatch("[0-9a-f]{32}",key),"attempt key")
        src = audit.run_path(row["run"])/"raw"/key[:2]/key
        require(src.resolve()==src,"redirected input")
        raw = (src/"response.bin").read_bytes()
        require(digest(raw)==row["response"],"wrong response")
        out = read(src/"output.json")
        request = read(src/"input.json")
        require(round(out["duration_s"],6)==row["seconds"] and out["result"]["response_sha256"]==row["response"]
                and out["result"]["server"]==row["server"],"wrong persisted result")
        yield dict(run=row["run"],task=row["task"],attempt=key,request=request,
                   payload=out["result"]["payload_sha256"],raw=raw.decode("utf8"))


def message(request,wire):
    m = request["model"]
    choice, = wire["choices"]
    text = choice["message"]["content"]
    graph = request["schema"] is not None
    result = dict(tokens=str(wire["usage"]["completion_tokens"]),limit=str(request["settings"]["max_tokens"]),
                  finish=choice["finish_reason"],nodes="",edges="",issues="",error="",
                  outcome="ok",**audit.features(text,graph))
    if choice["finish_reason"]!="stop":
        return dict(result,outcome="truncated")
    if not graph:
        return result if text.strip() else dict(result,outcome="invalid",error="empty description")
    candidates = None
    if "source_scope" in request:
        prompt = request["prompt"].split("Input boxes use xyxy at 0..1. ",1)
        require(len(prompt)==2,"unexpected candidate prefix")
        candidates = json.loads(prompt[1])
    try:
        data = r.decode(m,json.loads(text),candidates)
        result.update({key:len(data[key]) for key in ("nodes","edges","issues")})
    except (KeyError,TypeError,ValueError,IndexError,AttributeError) as exc:
        result.update(outcome="invalid",error=str(exc))
    return result


def direct_request(condition):
    require(condition in audit.DIRECT | audit.REPEATS,"unexpected direct condition")
    model = audit.model_of(condition)
    spec = (r.v.request(model,r.DESCRIBE) if condition.startswith("R0") else r.graph_request(model,None))
    if condition.endswith("-brief"):
        spec["prompt"] += " Be concise. Mention each item and each relationship only once."
    elif condition.endswith("-penalty"):
        spec["settings"].update(repeat_penalty=1.10,repeat_last_n=128)
    return spec


def validate(data,table):
    images = {}
    replies = [x for x in table if x["kind"]=="reply"]
    for rec,x in zip(data,replies,strict=True):
        req = rec["request"]
        cond = x["condition"]
        raw = rec["raw"].encode()
        require(all(rec[k]==x[k] for k in ("run","task","attempt")) and digest(raw)==x["response"]
                and re.fullmatch("[0-9a-f]{64}",rec["payload"]) and req["model"]==audit.model_of(cond),"reply association")
        frame = x["run"],x["task"].split("/",1)[1]
        require(re.fullmatch("[0-9a-f]{64}",req["image_sha256"]) and
                images.setdefault(frame,req["image_sha256"])==req["image_sha256"],"different image")
        if cond in audit.DIRECT | audit.REPEATS:
            spec = direct_request(cond)
            require(req==dict(spec,image_sha256=req["image_sha256"]),"unexpected base prompt")
        else:
            require(req["source_scope"]==r.upstream(cond),"different candidate sources")
            candidates = json.loads(req["prompt"].split("Input boxes use xyxy at 0..1. ",1)[1])
            spec = r.graph_request(cond[-1],None,candidates)
            require(req==dict(spec,image_sha256=req["image_sha256"],source_scope=r.upstream(cond),trace=req["trace"]),
                    "different verification prompt")
        metrics = message(req,json.loads(raw))
        require(all(x[k]==v for k,v in metrics.items()),"different response metrics for "+x["task"])
    require(len(replies)>0,"no model calls")
    return len(replies),len(images)


def replay(report,save=False):
    table = audit.from_table(report/"tasks.tsv")
    out = report/"responses.jsonl.gz"
    if save:
        items = list(collect(table))
        validate(items,table)
        blob = b"".join(r.packed(row)+b"\n" for row in items)
        if not out.exists():
            with out.open("xb") as f:
                f.write(gzip.compress(blob,mtime=0))
        require(gzip.decompress(out.read_bytes())==blob,"different raw requests")
    with gzip.open(out,"rb") as f:
        n,frames = validate(map(json.loads,f),table)
    audit.compare(report,{"summary.tsv":audit.tsv(list(audit.summarize(table))),
                          "servers.tsv":audit.tsv(list(audit.servers(table)))})
    print(n,"model replies matched on",frames,"registered image IDs and",len(table),"logical tasks")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--save",action="store_true",help="maintainer only, from original journals")
    args = parser.parse_args()
    replay(args.folder,args.save)
