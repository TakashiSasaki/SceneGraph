"""Check completed recognition tasks, response failure modes and timing, without modifying a run."""
import argparse
import base64
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re

from restore import ROOT, require

BASE = ROOT/"experiments/016"
METHOD = re.compile(r"R(?:[01]-[QG](?:-(?:brief|penalty))?|(?:[34]|6-(?:noD|withD))-[QG])")
DIRECT = {"R0-Q","R1-Q","R0-G","R1-G"}
REPEATS = {f"{c}-{setting}" for c in DIRECT for setting in ("brief","penalty")}


def model_of(condition):
    require(METHOD.fullmatch(condition),"invalid visual condition")
    return condition.split("-")[1] if condition in REPEATS else condition[-1]


def run_path(name):
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]{1,63}",name),"unexpected run")
    parent = BASE/{"scene-v1":"independent_media/scene_probe", "nested-v1":"nested_media"}.get(name,".")
    path = parent/"runs"/name
    require(path==path.resolve(),"redirected run")
    return path


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    # A live journal can be extended. Read only its complete records at entry.
    with path.open("rb") as fp:
        n = path.stat().st_size
        while n:
            line = fp.readline(n)
            if not line.endswith(b"\n"):
                break
            yield json.loads(line)
            n -= len(line)


def digest(obj):
    if not isinstance(obj,bytes):
        obj = json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    return hashlib.sha256(obj).hexdigest()


def features(text,graph):
    """Measure repetition. Never fix an edge or promote a malformed response to a valid prediction."""
    words = re.findall(r"\w+",text.casefold()) if not graph else []
    grams = Counter(zip(words,words[1:],words[2:],words[3:]))
    edges,labels,ids = Counter(),[],[]
    if graph:
        # The schema contains flat objects. Keep only complete objects even when the last one is cut.
        for m in re.finditer(r'\{[^{}]*\}',text):
            try:
                row = json.loads(m[0])
            except ValueError:
                continue
            if not isinstance(row,dict):
                continue
            if all(isinstance(row.get(k),str) for k in ("subject_id","predicate","object_id")):
                edges[row["subject_id"],row["predicate"],row["object_id"]] += 1
        try:
            data = json.loads(text)
        except ValueError:
            data = {}
        if isinstance(data,dict) and isinstance(data.get("nodes"),list):
            for node in data["nodes"]:
                if isinstance(node,dict) and isinstance(node.get("label"),str):
                    labels.append(node["label"].strip())
                    ids.append(node.get("id"))
    return dict(ngrams=sum(grams.values()),top4=max(grams.values(),default=0),
                complete_edges=sum(edges.values()),top_edge=max(edges.values(),default=0),
                self_edges=sum(v for (a,_,b),v in edges.items() if a==b),
                labels=len(labels),blank=labels.count(""),duplicate_ids=len(ids)-len(set(ids)))


def artifacts(path,task,end,lookup):
    aid = end["attempt_id"]
    require(re.fullmatch("[a-f0-9]{32}",aid) and end["log_ref"]==f"raw/{aid[:2]}/{aid}",
            "wrong response location")
    found = {}
    for key in end["output_artifact_ids"]:
        rec = lookup[key]
        location = rec["path"]
        name = location.rsplit("/",1)[-1]
        require(name not in found and rec["task_id"]==task["task_id"] and
                rec["attempt_id"]==aid and location==end["log_ref"]+"/"+name and
                name in {"input.json","output.json","response.bin"}, "wrong artifact membership")
        src = path/location
        require(src==src.resolve(),"redirected response")
        blob = src.read_bytes()
        require(len(blob)==rec["size"] and digest(blob)==rec["sha256"],"corrupt response "+location)
        found[name] = blob
    return found


def verify_pixels(source,req,payload_hash):
    # Match the original wire serialization, including its fixed MIME label, also for PNG bytes.
    path = ROOT/source["path"]
    require(path.resolve()==path and path.is_relative_to(ROOT),"source location")
    image = path.read_bytes()
    require(digest(image)==req["image_sha256"]==source["sha256"],"changed image")
    url = "data:image/jpeg;base64,"+base64.b64encode(image).decode()
    msg = [dict(type="image_url",image_url=dict(url=url)),dict(type="text",text=req["prompt"])]
    body = dict(model="local",messages=[dict(role="user",content=msg)],**req["settings"])
    if req["schema"]:
        body.update(response_format=dict(type="json_schema",json_schema=dict(name="scene",schema=req["schema"])))
    require(digest(body)==payload_hash,"image/request serialization mismatch")


def measure(path,task,end,lookup,source,pixels):
    files = artifacts(path,task,end,lookup)
    req,res = (json.loads(files[k+".json"]) for k in ("input","output"))
    require(digest([task["config_sha256"],req])==task["request_sha256"]==end["request_sha256"]==
            res["request_sha256"] and res["outcome"]==end["outcome"]==task["outcome"] and
            res["duration_s"]==end["duration_s"],"inconsistent attempt")
    obs = res["result"] or {}
    data = dict(server="",ready_s="",response="",tokens="",limit="",finish="",error="",nodes="",edges="",issues="",**features("",False))
    if "response.bin" not in files:
        require(req.get("no_candidates") or task["outcome"] not in ("ok","truncated","invalid"),"missing reply")
        return dict(data,kind="no_candidates" if req.get("no_candidates") else "transport")
    data.update(kind="reply",response=digest(files["response.bin"]))
    if task["outcome"] not in ("ok","truncated","invalid"):
        return data
    require(source["sha256"]==req["image_sha256"] and source["sha256"] in task["input_artifact_ids"],
            "incorrect source fingerprint")
    if pixels:
        verify_pixels(source,req,obs["payload_sha256"])
    wire = json.loads(files["response.bin"])
    reply, = wire["choices"]
    model = model_of(task["condition_id"])
    srv = obs["server"]
    require(re.fullmatch(model+"-[a-f0-9]{12}",srv) and req["model"]==model and
            data["response"]==obs["response_sha256"] and obs["finish_reason"]==reply["finish_reason"]
            and obs["usage"]==wire["usage"] and obs["text"]==reply["message"]["content"],"wire mismatch")
    ready = path/"servers"/srv/"ready.json"
    require(ready==ready.resolve(),"server location")
    elapsed = read(ready)["seconds"]
    require(math.isfinite(elapsed) and elapsed>=0,"invalid load time")
    data.update(server=srv,ready_s=round(elapsed,6),limit=req["settings"]["max_tokens"],
                tokens=wire["usage"]["completion_tokens"],finish=reply["finish_reason"],
                error=obs.get("error",""), **features(obs["text"],not task["condition_id"].startswith("R0")))
    if task["outcome"]=="ok" and not task["condition_id"].startswith("R0"):
        require(json.loads(obs["text"])==obs["data"],"mismatched parsed graph")
        require(len(obs["nodes"])==len(obs["data"]["nodes"]),"node count drift")
        data.update(nodes=len(obs["nodes"]),edges=len(obs["edges"]),issues=len(obs["issues"]))
    return data


def inspect(path,scope,strict=False,pixels=False):
    """Only terminal attempts enter the report. Reuse and missing upstream inputs cost no new call."""
    name = path.name
    manifest = read(path/"manifest.json")
    pin = digest(manifest["config"])
    require(pin==manifest["config_sha256"] and name==manifest["run_id"],"changed manifest")
    conditions = {s for s in manifest["config"]["conditions"] if METHOD.fullmatch(s)}
    if scope=="base":
        conditions &= DIRECT | REPEATS
    elif scope=="verify":
        conditions -= DIRECT | REPEATS
    tasks = {}
    for row in rows(path/"tasks.jsonl"):
        if row["condition_id"] in conditions:
            require(row["config_sha256"]==pin and row["run_id"]==name,"different task log")
            tasks[row["task_id"]] = row
    units = [x["id"] for x in manifest["config"]["sources"]]
    sources = {x["id"]:x for x in manifest["config"]["sources"]}
    require(len(set(units))==len(units)>0 and conditions and
            set(tasks)=={k+"/"+u for k in conditions for u in units},"incomplete plan")
    ends = {}
    for row in rows(path/"attempts.jsonl"):
        if row["task_id"] in tasks and row["event"]=="end":
            require(row["run_id"]==name and row["attempt_id"] not in ends,"conflicting attempt")
            ends[row["attempt_id"]] = row
    lookup = {}
    for row in rows(path/"artifacts.jsonl"):
        if row["task_id"] in tasks:
            key = row["artifact_id"]
            require(row["run_id"]==name and (key not in lookup or row==lookup[key]),"conflicting artifact")
            lookup[key] = row
    for key,task in sorted(tasks.items()):
        state = task["state"]
        require(state in ("finished","reused","upstream_failed","running","planned"),"unexpected state")
        require(not strict or state not in ("running","planned"),"unfinished "+key)
        result = dict(run=name,task=key,condition=task["condition_id"],state=state,outcome=task.get("outcome",""),
                      attempt="",seconds="",kind=state,server="",ready_s="",response="",tokens="",limit="",
                      finish="",error="",nodes="",edges="",issues="",**features("",False))
        if state=="finished":
            aid = task["selected_attempt_id"]
            end = ends[aid]
            require(end["task_id"]==key and task["output_artifact_ids"]==end["output_artifact_ids"],
                    "wrong selected response")
            result.update(attempt=aid,seconds=round(end["duration_s"],6) if end["duration_s"] is not None else "")
            result.update(measure(path,task,end,lookup,sources[task["unit_id"]],pixels))
        yield result


def summarize(data):
    groups = defaultdict(list)
    for obs in data:
        groups[obs["run"],obs["condition"]].append(obs)
    for (run,condition),block in sorted(groups.items()):
        replies = [x for x in block if x["kind"]=="reply"]
        counts = Counter(x["outcome"] for x in replies)
        times = Counter()
        for x in replies:
            times[x["outcome"]] += x["seconds"] or 0
        graphs = [x for x in replies if x["nodes"]!=""]
        closed = [x for x in replies if x["outcome"]=="truncated"]
        invalid = [x for x in replies if x["outcome"]=="invalid"]
        active = sum(x["state"] in ("planned","running") for x in block)
        failed = sum(x["kind"]=="upstream_failed" for x in block)
        yield dict(run=run,condition=condition,planned=len(block),pending=active,upstream=failed,
                   reused=sum(x["kind"]=="reused" for x in block),
                   no_candidates=sum(x["kind"]=="no_candidates" for x in block),
                   transport=sum(x["kind"]=="transport" for x in block),
                   replies=len(replies),ok=counts["ok"],truncated=counts["truncated"],invalid=counts["invalid"],
                   graph_replies=len(graphs),empty=sum(x["nodes"]==0 for x in graphs),
                   nodes=sum(x["nodes"] for x in graphs),edges=sum(x["edges"] for x in graphs),
                   issues=sum(x["issues"] for x in graphs),
                   other=len(replies)-counts["ok"]-counts["truncated"]-counts["invalid"],
                   seconds=round(sum(times.values()),3),truncated_s=round(times["truncated"],3),
                   top4_max=max((x["top4"] for x in closed),default=0),
                   repeated_edge_max=max((x["top_edge"] for x in closed),default=0),
                   truncated_with_self=sum(x["self_edges"]>0 for x in closed),
                   invalid_all_blank=sum(0<x["labels"]==x["blank"] for x in invalid),
                   invalid_duplicate_ids=sum(x["duplicate_ids"]>0 for x in invalid))


def servers(data):
    distinct = {}
    for row in data:
        if row["server"]:
            key = row["run"],row["server"]
            value = row["ready_s"]
            require(distinct.setdefault(key,value)==value,"server timestamps changed")
    for (run,server),seconds in sorted(distinct.items()):
        yield dict(run=run,server=server,ready_s=seconds)


def tsv(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf,list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


def compare(folder,files,save=False):
    if save:
        folder.mkdir(parents=True,exist_ok=True)
    for name,blob in files.items():
        f = folder/name
        if save and not f.exists():
            with f.open("xb") as stream:
                stream.write(blob)
        require(f.read_bytes()==blob,"different report "+name)


def from_table(path):
    with path.open(encoding="utf8",newline="") as f:
        data = list(csv.DictReader(f,delimiter="\t"))
    ids = set()
    for obs in data:
        k = obs["run"],obs["task"]
        require(k not in ids and obs["task"].split("/")[0]==obs["condition"] and METHOD.fullmatch(obs["condition"]),
                "duplicate or mismatched task")
        ids.add(k)
        require(obs["state"] in ("finished","upstream_failed","reused") and
                (obs["kind"] in ("transport","reply","no_candidates") if obs["state"]=="finished"
                 else obs["kind"]==obs["state"]),"wrong state")
        for field in features("",False):
            obs[field] = int(obs[field])
            require(obs[field]>=0,"negative feature")
        for field in ("nodes","edges","issues"):
            valid = obs["kind"]=="reply" and obs["outcome"]=="ok" and not obs["condition"].startswith("R0")
            require((obs[field]!="")==valid,"missing or inapplicable graph counts")
            if valid:
                obs[field] = int(obs[field])
                require(obs[field]>=0,"negative graph count")
        for field in ("ready_s","seconds"):
            if obs[field]!="":
                obs[field] = float(obs[field])
                require(math.isfinite(obs[field]) and obs[field]>=0,"invalid time")
        if obs["kind"]=="reply":
            require(re.fullmatch(r"[0-9a-f]{64}",obs["response"]),"missing response id")
        require(obs["top4"]<=obs["ngrams"] and max(obs["self_edges"],obs["top_edge"])<=obs["complete_edges"]
                and obs["blank"]<=obs["labels"],"impossible diagnostic counts")
    require(data,"empty report")
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs",nargs="*")
    p.add_argument("--scope",choices=("base","verify","all"),default="base")
    p.add_argument("--report",type=Path,help="compare with frozen tables")
    p.add_argument("--save",action="store_true",help="write absent report files; requires all records")
    p.add_argument("--pixels",action="store_true",help="verify original image bytes and serialized request hashes")
    p.add_argument("--table-only",action="store_true",help="recount already extracted records without raw replies")
    opt = p.parse_args()
    if opt.table_only:
        require(opt.report and not opt.runs and not opt.save and not opt.pixels,"use --report only with --table-only")
        data = from_table(opt.report/"tasks.tsv")
    else:
        require(opt.runs and len(set(opt.runs))==len(opt.runs) and (opt.report or not opt.save),"supply distinct runs")
        data = [row for name in opt.runs for row in inspect(run_path(name),opt.scope,opt.report is not None,opt.pixels)]
    aggregate = list(summarize(data))
    loads = list(servers(data))
    print(tsv(aggregate).decode(),end="")
    print(len(loads),"servers with replies, ready in",round(sum(x["ready_s"] for x in loads),3),"s")
    if opt.report:
        require(loads,"no completed servers")
        outputs = {"summary.tsv":tsv(aggregate),"servers.tsv":tsv(loads)}
        if not opt.table_only:
            outputs["tasks.tsv"] = tsv(data)
        compare(opt.report,outputs,opt.save)
        print("Matched",len(data),"logical tasks",len(outputs),"tables",
              "from the task table" if opt.table_only else "from the pinned attempts")


if __name__=="__main__":
    main()
