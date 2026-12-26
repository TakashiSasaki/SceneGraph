"""Verify the 2026-12-27 partial 016 snapshots, without resuming any model."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys

from evidence_layout import CHECKPOINT, DEMO
from restore import ROOT, destination, require, sha

FROZEN = ROOT / CHECKPOINT
TABLES = ROOT / "reproduce/inventory/checkpoints"
SCRIPT = "fixture01"
SYNTH = "synthetic-all-v1"
EGO = ("ego-pilot-v1", "box-anchor-v1")
FRAME = tuple("fs-v1-ego-ego_7115c084e3af-k2-" + m for m in "GQ")
BLANK = tuple("render-stage-" + m + "-v1" for m in "GQ")
# Number of source frames, logical tasks, finished tasks, target records, exports.
COUNTS = {SCRIPT:(288,36,36,0,0), SYNTH:(288,6048,2592,4608,1152),
          **{n:(8,168,104,128,64) for n in EGO},
          FRAME[0]:(60,44,44,120,2), FRAME[1]:(60,16,16,120,2),
          **{n:(6,0,0,36,0) for n in BLANK}}
GROUP = {SCRIPT:"016-script", SYNTH:"016-synth-dino",
         **{n:"016-ego-base" for n in EGO}, **{n:"016-frame-first" for n in FRAME},
         **{n:"016-render-plan" for n in BLANK}}


def original(name):
    require(name in COUNTS, "unknown checkpoint")
    parent = ".local/runs" if name == SCRIPT else "frame_stage/runs" if name in FRAME else "runs"
    return ROOT / "experiments/016" / parent / name


def materialize(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open("rb") as f:
        for line in f:
            require(line.endswith(b"\n") and line.strip(), "incomplete line " + str(path))
            yield json.loads(line)


def digest(value):
    body = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(body).hexdigest()


def tsv(items):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, fieldnames=list(items[0]), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(items)
    return out.getvalue().encode()


def inputs(folder, manifest, pixels):
    name = folder.name
    if name == SCRIPT:
        require("config" not in manifest and manifest["source"]=="scripted observations, not measured recognition"
                and len(manifest["inputs"])==5, "wrong scripted fixture")
        if pixels:
            for filename,key in manifest["inputs"].items():
                require(sha(destination(ROOT,DEMO+filename))==key, "fixture input " + filename)
        return {},digest(manifest),[]
    cfg = manifest["config"]
    require(manifest["config_sha256"]==digest(cfg), "registration " + name)
    common = dict(run_id=name, schema_version=manifest["schema_version"])
    sources = list(rows(folder/"sources.jsonl"))
    require(sources==[dict(x,**common) for x in cfg["sources"]], "source manifest " + name)
    by_id = {r["id"]:r for r in sources}
    require(len(by_id)==len(sources)==COUNTS[name][0], "source IDs " + name)
    conditions = [x["condition"] for x in rows(folder/"conditions.jsonl")]
    require(conditions==cfg["conditions"] and len(conditions)==len(set(conditions)), "conditions " + name)
    if pixels:
        for x in sources:
            require(sha(destination(ROOT,x["path"]))==x["sha256"], "wrong source " + x["id"])
    return by_id,digest(cfg),conditions


def keyed(rows,key):
    data = {}
    for item in rows:
        k = item[key]
        require(k not in data, "duplicate " + key)
        data[k] = item
    return data


def history(folder,config,summary):
    name = folder.name
    if name in BLANK:
        require(not any((folder/file).exists() for file in
                        ("attempts.jsonl","tasks.jsonl","artifacts.jsonl","predictions.jsonl")), "unexpected task")
        events = []
    else:
        events = list(rows(folder/"tasks.jsonl"))
    tasks = {}
    for n,row in enumerate(events,1):
        k = row["task_id"]
        require(row["event_seq"]==n and row["run_id"]==name and row["config_sha256"]==config, "bad event")
        previous = tasks.get(k)
        transitions = {None:"planned","planned":"running","running":"finished"}
        require(transitions.get(previous and previous["state"])==row["state"], "state transition " + k)
        if previous:
            require(all(row[a]==previous[a] for a in previous if a not in ("event_seq","utc","state")),
                    "task fields changed " + k)
        tasks[k] = row
    complete = [t for t in tasks.values() if t["state"]=="finished"]
    require(len(events)==summary["events"] and summary["run_id"]==name and
            summary["logical_tasks"]==len(tasks) and
            summary["attempts"]==summary["attempt_ends"]==len(complete) and
            summary["states"]==dict(Counter(r["state"] for r in tasks.values())) and
            summary["outcomes"]==dict(Counter(r.get("outcome","pending") for r in tasks.values())),
            "summary disagreement " + name)
    require(all(r["state"] in ("planned","finished") for r in tasks.values()), "not at a stage boundary")
    return tasks,complete


def attachments(folder, tasks, complete, config):
    if not complete:
        return {},[]
    name = folder.name
    starts,ends = {},{}
    for e in rows(folder/"attempts.jsonl"):
        aid = e["attempt_id"]
        require(re.fullmatch("[0-9a-f]{32}",aid) and e["run_id"]==name and e["attempt_no"]==1
                and e["retry_of"] is None, "unexpected attempt")
        if e["event"]=="start":
            require(aid not in starts, "duplicate start")
            starts[aid] = e
        else:
            require(e["event"]=="end" and aid in starts and aid not in ends and
                    all(e[k]==v for k,v in starts[aid].items() if k not in ("event","utc")), "unpaired attempt")
            ends[aid] = e
    expected = {t["selected_attempt_id"] for t in complete}
    require(expected==ends.keys()==starts.keys() and len(expected)==len(complete), "orphan or reused attempts")
    index = keyed(rows(folder/"artifacts.jsonl"),"artifact_id")
    seen,results,details = set(),{},[]
    for t in complete:
        key,aid = t["task_id"],t["selected_attempt_id"]
        end = ends[aid]
        parents = [tasks[p] for p in t["parent_task_ids"]]
        require(end["parent_attempt_ids"]==[p["selected_attempt_id"] for p in parents] and
                all(p["event_seq"]<t["event_seq"] for p in parents) and
                all(end[k]==t[k] for k in ("task_id","outcome","request_sha256","response_artifact_id",
                                            "output_artifact_ids")), "attempt linkage " + key)
        ids = t["output_artifact_ids"]
        require(len(ids)>=2 and ids[-1]==t["response_artifact_id"], "output list")
        root = "raw/"+aid[:2]+"/"+aid+"/"
        files = {}
        for i,token in enumerate(ids):
            a = index[token]
            tail = Path(a["path"]).name
            p = folder/root/tail
            kind = "request" if i==0 else "response" if i==len(ids)-1 else "raw"
            deps = ([q["response_artifact_id"] for q in parents]+t["input_artifact_ids"] if i==0
                    else ids[:-1] if i==len(ids)-1 else ids[:1])
            require(token not in seen and tail not in files and
                    token==digest([aid,root+tail]) and a["path"]==root+tail and a["attempt_id"]==aid
                    and a["run_id"]==name and a["task_id"]==key and a["parents"]==deps and a["kind"]==kind
                    and p==p.resolve() and p.stat().st_size==a["size"] and sha(p)==a["sha256"],
                    "attachment " + key + " " + tail)
            files[tail] = a
            seen.add(token)
        require(files["input.json"]["kind"]=="request" and files["output.json"]["kind"]=="response",
                "changed filenames")
        request = materialize(folder/root/"input.json")
        output = materialize(folder/root/"output.json")
        require(t["request_sha256"]==output["request_sha256"]==digest([config,request]) and
                output["outcome"]==t["outcome"] and end["duration_s"]==output["duration_s"], "fingerprint " + key)
        data = output["result"] or {}
        if isinstance(data,dict) and "response_sha256" in data:
            require(files["response.bin"]["sha256"]==data["response_sha256"], "wire response")
        if t["stage"]=="record" or name==SCRIPT:
            results[key] = (data,root+"output.json")
        details.append(dict(run=name,task=key,stage=t["stage"],unit=t["unit_id"],condition=t["condition_id"],
                            state=t["outcome"],attempt=aid,parents="|".join(t["parent_task_ids"]) or "-",
                            request=t["request_sha256"],input_path=root+"input.json",output_path=root+"output.json",
                            output_sha256=files["output.json"]["sha256"],
                            extras="|".join(k for k,v in files.items() if v["kind"]=="raw") or "-"))
    require(seen==index.keys(), "unreferenced attachments")
    return results,details

def scripted(folder, results, summary):
    receipt = materialize(folder/"receipt.json")
    produced = {k:v[0] for k,v in results.items()}
    frames = produced["catalog"]["frames"]
    require(frames==list(rows(folder/"frames.jsonl")) and len(frames)==COUNTS[SCRIPT][0] and
            receipt["ledger"]=={k:v for k,v in summary.items() if k!="utc"} and
            receipt["rgb"]==produced["replay"] and receipt["vfr"]==produced["vfr"] and
            receipt["guards"]==produced["guard"], "fixture stage receipt")
    require(produced["K2-index"]==materialize(folder/"index.json") and
            produced["K2-I4"]["answers"]==list(rows(folder/"answers.jsonl")) and
            produced["K2-I4-score"]==materialize(folder/"scores.json"), "fixture export")
    for k,stats in receipt["detection"].items():
        require(stats==dict(selected=sum(k in r["selected"] for r in frames),
                            **produced[k+"-detect"]["counts"]), "fixture detection")
    for k,stats in receipt["search"].items():
        item = {x:y for x,y in produced[k+"-score"].items() if x!="per_query"}
        require(stats==item, "fixture answers")
    return []


def predictions(folder,sources,conditions,tasks,results):
    name = folder.name
    slots = {c+"/"+i:(c,i) for c in conditions for i in sources}
    pred = {} if name in BLANK else keyed(rows(folder/"predictions.jsonl"),"task_id")
    if name in FRAME+BLANK:
        req = keyed(rows(folder/"requests.jsonl"),"task_id")
        require(req.keys()==slots.keys() and all(r["state"]=="planned" and r["run_id"]==name and
                r["condition"]+"/"+r["unit_id"]==k for k,r in req.items()), "record plan")
        status = dict(planned_records=len(req), exported_records=len(pred), pending_records=len(req)-len(pred),
                      outcomes=dict(Counter(v["outcome"] for v in pred.values())))
        require(materialize(folder/"record_status.json")==status, "record status")
    else:
        require({k for k,r in tasks.items() if r["stage"]=="record"}==slots.keys(), "population")
    require(set(pred)==set(results) and pred.keys()<=slots.keys(), "unexpected record")
    for key,(c,i) in sorted(slots.items()):
        s = sources[i]
        row = dict(run=name,condition=c,image=i,image_sha256=s["sha256"],task=key,
                   status="pending",nodes="-",edges="-",text_chars="-",output_path="-")
        if key in pred:
            t,r = tasks[key],pred[key]
            result,path = results[key]
            require(t["unit_id"]==i and t["condition_id"]==c and r["source_ref"]==path and
                    r["outcome"]==t["outcome"] and r["run_id"]==name and r["condition"]==c and
                    all(r[k]==s[k] for k in ("id","sha256","t_ms","time_s","frame_id","clip_id")), "record " + key)
            data = result if t["outcome"]=="ok" else {}
            require(r["nodes"]==data.get("nodes",[]) and r["edges"]==data.get("edges",[]) and
                    r["text"]==(data.get("text","") if c.startswith("R0-") else ""), "record payload " + key)
            row.update(status=t["outcome"],nodes=len(r["nodes"]),edges=len(r["edges"]),
                       text_chars=len(r["text"]),output_path=path)
        yield row


def audit(folder,pixels):
    name = folder.name
    require(name in COUNTS and folder in (FROZEN/name,original(name)) and folder==folder.resolve(), "folder")
    reg = materialize(folder/"manifest.json")
    summary = materialize(folder/"summary.json")
    require(reg["run_id"]==name, "run identity")
    sources,config,conditions = inputs(folder,reg,pixels)
    tasks,complete = history(folder,config,summary)
    results,details = attachments(folder,tasks,complete,config)
    slots = (scripted(folder,results,summary) if name==SCRIPT else
             list(predictions(folder,sources,conditions,tasks,results)))
    numbers = Counter(r["status"] for r in slots)
    planned = len(slots)
    sent = planned-numbers["pending"]
    count = len(sources) if name!=SCRIPT else len(list(rows(folder/"frames.jsonl")))
    require((count,len(tasks),len(complete),planned,sent)==COUNTS[name], "checkpoint boundary " + name)
    require(set(numbers)<={"ok","truncated","invalid","incomplete","pending"}, "unclassified output")
    row = dict(run=name, package=GROUP[name], source=original(name).relative_to(ROOT).as_posix(),
               input_images=count,tasks=len(tasks),finished=len(complete),planned_records=planned,
               exported=sent,pending=numbers["pending"],ok=numbers["ok"],truncated=numbers["truncated"],
               invalid=numbers["invalid"],incomplete=numbers["incomplete"],utc=summary["utc"],
               manifest_sha256=sha(folder/"manifest.json"),summary_sha256=sha(folder/"summary.json"))
    print(name,len(complete),"/",len(tasks),"tasks",sent,"/",planned,"records",dict(numbers),flush=True)
    return row,slots,details


def check(names,pixels=False,local=False,save=False):
    runs,images,calls = [],[],[]
    require(len(set(names))==len(names)>0 and set(names)<=set(COUNTS), "choose distinct checkpoints")
    for name in COUNTS:
        if name in names:
            r,i,d = audit(original(name) if local else FROZEN/name,pixels)
            runs.append(r)
            images.extend(i)
            calls.extend(d)
    for fn,items in (("runs.tsv",runs),("images.tsv.gz",images),("tasks.tsv.gz",calls)):
        p = TABLES / fn
        if save:
            require(local and pixels and set(names)==set(COUNTS) and not p.exists(), "refuse table overwrite")
            with p.open("xb") as out:
                data = tsv(items)
                out.write(gzip.compress(data,mtime=0) if p.suffix==".gz" else data)
        body = gzip.decompress(p.read_bytes()) if p.suffix==".gz" else p.read_bytes().replace(b"\r\n",b"\n")
        recorded = list(csv.DictReader(io.StringIO(body.decode("utf8")),delimiter="\t"))
        if set(names)==set(COUNTS):
            require(body==tsv(items), "full table mismatch " + fn)
        else:
            keep = [r for r in recorded if r["run"] in names]
            require((not keep and not items) or (items and keep and tsv(items)==tsv(keep)), "subset " + fn)
    return runs,images,calls


def rerun_fixture():
    import tempfile
    sys.path.insert(0,str(ROOT/"experiments/016"))
    import verify_synthetic as v
    # The fixture always uses a new output directory. It never writes into the archived log.
    folder = FROZEN/SCRIPT
    with tempfile.TemporaryDirectory(prefix="scene-fixture-") as work:
        temp = Path(work)/SCRIPT
        receipt = v.run(ROOT/DEMO,temp)
        require(receipt==materialize(folder/"receipt.json"), "synthetic results differ")
        for filename in ("frames.jsonl","answers.jsonl","scores.json","index.json"):
            require(sha(temp/filename)==sha(folder/filename), "different export "+filename)
        print("identical scripted receipt and exports", len(receipt["search"]), "search conditions")


def first_frame():
    from unittest.mock import patch
    sys.path.insert(0,str(ROOT/"experiments/016/frame_stage/first_audit"))
    import audit
    with patch.object(audit.cli,"RUNS",FROZEN):
        outputs = audit.collect()
        n = audit.verify(outputs)
    print("matched first-frame audit", n, "tables")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("runs", nargs="*",help="name(s) in runs.tsv, default all")
    cli.add_argument("--pixels",action="store_true",help="also hash all source images")
    cli.add_argument("--first-frame",action="store_true",help="replay the first 60 Qwen/Gemma tasks from the source video")
    cli.add_argument("--fixture",action="store_true",help="run the scripted CPU workflow again in a temporary folder")
    cli.add_argument("--rebuild",action="store_true",help="reconstruct DINO and base VLM outputs from raw files on CPU")
    cli.add_argument("--offline",action="store_true",help="reconstruction requires an already cached tokenizer")
    cli.add_argument("--original",action="store_true",help="check the original historical folders, if still unchanged")
    cli.add_argument("--save",action="store_true",help="maintainer: create missing inventory once")
    a = cli.parse_args()
    names = a.runs or list(COUNTS)
    require(not (a.original and (a.fixture or a.rebuild or a.first_frame)), "use copies for replay")
    runs,images,calls = check(names,a.pixels,a.original,a.save)
    print(len(runs),"runs",len(images),"planned records",len(calls),"closed tasks")
    if a.first_frame:
        require(set(FRAME)<=set(names), "select both staged runs")
        first_frame()
    if a.fixture:
        require(SCRIPT in names,"select fixture01")
        rerun_fixture()
    if a.rebuild:
        selected = [n for n in [*EGO,SYNTH] if n in names]
        require(selected,"select at least one base run")
        import recognition_chain as chain
        for name in selected:
            settings = ("synthetic",288) if name==SYNTH else ("ego",8)
            chain.replay(FROZEN/name,base=True,pixels=a.pixels,offline=a.offline,
                         checkpoint=settings,only_detector=name==SYNTH)


if __name__=="__main__":
    main()
