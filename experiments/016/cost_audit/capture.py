"""Join selected 016 evidence before reducing costs. Never open a Journal or start a server."""
from collections import Counter
from datetime import datetime
import argparse
import gzip
import json
import re
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0,str(EXP))
sys.path.insert(0,str(EXP/"local_compare"))
import household_run as h
import records
from records import Archive, digest, read, require, sha
import evaluate_core as core


def stamp(s):
    dt = datetime.fromisoformat(s)
    require(dt.utcoffset() is not None, "naive time")
    return dt


def span(b,a):
    return (stamp(b)-stamp(a)).total_seconds()


def stage_rows(events):
    """Keep every closed stage, including retries with an error outcome."""
    rows = []
    current = None
    for e in events:
        if e["event"]=="start":
            require(current is None, "unclosed stage")
            current = dict(stage=e["stage"],pid=e["pid"],start=e["utc"],index=len(rows))
        else:
            require(current and current["stage"]==e["stage"] and e["event"] in ("end","error")
                    and span(e["utc"],current["start"])>=0, "unmatched stage")
            rows.append(dict(current,end=e["utc"],status=e["event"]))
            current = None
    require(current is None, "stage still running")
    return rows


def stage_for(rows,time):
    hits = [s for s in rows if stamp(s["start"])<=stamp(time)<=stamp(s["end"])]
    require(len(hits)<=1, "ambiguous stage")
    return hits[0]["index"] if hits else None


def file_info(path):
    return dict(bytes=path.stat().st_size,sha256=sha(path))


def take_server(path):
    meta = {}
    for key in ("start","ready","stop"):
        p = path/(key+".json")
        if p.exists():
            data = read(p)
            meta[key] = {k:v for k,v in data.items() if k in ("utc","exit","seconds")}
    return dict(meta,files={p.name:file_info(p) for p in sorted(path.iterdir()) if p.is_file()})


def entry(arc,tid,first,last,stages):
    """Check every attempt, including failed and superseded attempts skipped by Archive.row."""
    task = arc.tasks[tid]
    aid = first["attempt_id"]
    require(first["event"]=="start" and last["event"]=="end" and last["task_id"]==tid
            and first["request_sha256"]==task["request_sha256"]
            and all(last[k]==v for k,v in first.items() if k not in ("event","utc"))
            and span(last["utc"],first["utc"])>=0, "attempt records")
    parents = [arc.tasks[k] for k in task["parent_task_ids"]]
    require(first["parent_attempt_ids"]==[p["selected_attempt_id"] for p in parents], "parent selection")
    files = {}
    keys = last["output_artifact_ids"]
    require(keys[-1]==last["response_artifact_id"] and len(keys)==len(set(keys)), "response chain")
    for index,k in enumerate(keys):
        art = arc.art[k]
        path = (arc.folder/art["path"]).resolve()
        ancestors = ([p["response_artifact_id"] for p in parents]+task["input_artifact_ids"] if index==0
                     else keys[:-1] if index==len(keys)-1 else [keys[0]])
        require(art["task_id"]==tid and art["attempt_id"]==aid and art["parents"]==ancestors
                and path.parent==arc.folder/"raw"/aid[:2]/aid and digest([aid,art["path"]])==k
                and path.stat().st_size==art["size"] and sha(path)==art["sha256"], "artifact chain")
        files[path.name] = dict(id=k,bytes=art["size"],sha256=art["sha256"])
    directory = arc.folder/"raw"/aid[:2]/aid
    require(len(files)==len(keys) and {"input.json","output.json"}<=set(files)
            and directory.relative_to(arc.folder).as_posix()==last["log_ref"], "evidence path")
    req,answer = read(directory/"input.json"),read(directory/"output.json")
    require(digest([arc.fp,req])==last["request_sha256"]
            and all(answer[k]==last[k] for k in ("request_sha256","duration_s","outcome","retryable","error")),
            "evidence mismatch")
    payload = answer.get("result") or {}
    for k,name in (("response_sha256","response.bin"),("raw_sha256","raw.npz")):
        if k in payload:
            require(payload[k]==files[name]["sha256"], "response bytes")
    model = ("D" if tid.startswith("D/") else "post" if tid.startswith("R2-")
             else "empty" if req.get("no_candidates") else task["condition_id"][-1])
    if model in ("Q","G","D"):
        require(req["image_sha256"]==arc.sources[task["unit_id"]]["sha256"], "model source")
    if model in ("Q","G"):
        require(req["model"]==model and (not payload.get("server") or payload["server"].startswith(model+"-")),
                "model mismatch")
    if model=="D":
        require(req["query"]==task["meta"]["query"], "query mismatch")
    pos = stage_for(stages,first["utc"])
    require(pos is not None, "unknown execution window")
    return dict(attempt_id=aid,attempt_no=first["attempt_no"],parent_attempt_ids=first["parent_attempt_ids"],
                start=first["utc"],end=last["utc"],stage=pos,model=model,server=payload.get("server"),
                duration_s=last["duration_s"],retry_of=last["retry_of"],recovered=last["recovered"],
                outcome=last["outcome"],files=files)


def expected(tid,ident,queries):
    cond = tid.split("/")[0]
    if cond=="D":
        return []
    if cond.startswith("R2-"):
        return [f"D/{ident}/{i}" for i in range(len(queries))]
    if cond in h.r.REFINE:
        return [c+"/"+ident for c in h.r.upstream(cond)]
    return []


def physical_size(folder,history,servers):
    """Observed run directory, including unrelated files; excluded from later selected-evidence comparisons."""
    raw = {f"raw/{a['attempt_id'][:2]}/{a['attempt_id']}/{name}"
           for rows in history.values() for a in rows for name in a["files"]}
    sizes,counts = Counter(),Counter()
    for p in folder.rglob("*"):
        if not p.is_file():
            continue
        key = p.relative_to(folder)
        if key.parts[0]=="raw":
            part = "selected_raw" if key.as_posix() in raw else "other_raw"
        elif key.parts[0]=="servers":
            part = "selected_servers" if key.parts[1] in servers else "other_servers"
        elif key.name=="predictions.jsonl":
            part = "all_predictions"
        else:
            part = "run_metadata"
        sizes[part] += p.stat().st_size
        counts[part] += 1
    require(counts["selected_raw"]==len(raw), "missing attempt files")
    return dict(bytes=sizes,counts=counts,total=sum(sizes.values()))


def capture(group,extension):
    source,cfg = h.plan(group)
    folder = EXP/"runs"/h.name(group)
    arc = Archive(folder)
    snapshot = core.Snapshot(folder)
    require(arc.cfg["sources"]==source and arc.cfg["dataset"]=="ycb-video"
            and arc.cfg["selection"]=="fixed_"+digest(cfg)[:20] and arc.cfg["queries"]==cfg["queries"]
            and arc.cfg["conditions"]==cfg["conditions"] and read(folder/"sampling.json")==cfg
            and read(folder/"manifest.json")["split"]=="development"
            and arc.cfg["code"]["recognition.py"]==sha(Path(h.r.__file__))
            and arc.tasks==snapshot.tasks, "wrong source run")
    requested = list(h.r.BASE if group=="common" else h.R2)
    verify = [k for k in extension if group=="common"]
    requested.extend(c for c in h.r.REFINE if c[-1] in verify)
    chosen = {"prepare","D"}
    if group=="common":
        chosen.update(("Q","G",*["verify"+m for m in verify]))
    windows = stage_rows([e for e in arc.rows("checks") if e["stage"] in chosen])
    require({s["stage"] for s in windows if s["status"]=="end"}==chosen,"incomplete stages")
    roots = {k:[k+"/"+s["id"] for s in source] for k in requested}
    tids = sorted(set(t for group_ids in roots.values() for t in group_ids))
    all_ids = sorted(snapshot.closure(tids))
    require(set(tids)<=set(arc.pred) and len(all_ids)==len(tids)+len(source)*len(cfg["queries"]),
            "missing exports or detector queries")
    starts = {}
    selected_set = set(all_ids)
    for row in arc.rows("attempts"):
        if row["event"]=="start" and row["task_id"] in selected_set:
            require(row["attempt_id"] not in starts,"duplicate start")
            starts[row["attempt_id"]] = row
    tasks,history = {},{}
    for tid in all_ids:
        t = arc.tasks[tid]
        ident = t["unit_id"]
        require(t["state"] in ("finished","reused","upstream_failed") and
                t["input_artifact_ids"]==[arc.sources[ident]["sha256"]] and
                t["parent_task_ids"]==expected(tid,ident,cfg["queries"]), "parent or status "+tid)
        if t["state"]=="upstream_failed":
            require(any(arc.tasks[k].get("outcome")!="ok" for k in t["parent_task_ids"]), "unexplained skip")
        else:
            arc.evidence(tid)
        if t["state"]=="reused":
            original = t["reused_from"]
            require(original in all_ids and arc.tasks[original]["state"]=="finished"
                    and t["outcome"]=="ok" and not snapshot.history.get(tid), "bad reuse")
        if t["state"]=="finished":
            history[tid] = [entry(arc,tid,starts[a["attempt_id"]],a,windows) for a in snapshot.history[tid]]
        fields = ("condition_id","unit_id","stage","state","parent_task_ids","outcome","event_seq",
                  "reused_from","selected_attempt_id","response_artifact_id","request_sha256")
        tasks[tid] = {k:t[k] for k in fields if k in t}
        if tid in arc.pred:
            row = arc.row(tid)
            if tid.startswith("R0-") and row["outcome"]=="ok":
                require(arc.evidence(tid)[1]["text"]==row["text"],"description drift")
            tasks[tid]["export_sha256"] = digest(row)
            tasks[tid]["export_bytes"] = len(records.packed(row))+1
    attempts = [a for rows in history.values() for a in rows]
    require(len(attempts)==len(starts)==len({a["attempt_id"] for a in attempts})
            and sum(len(a["files"]) for a in attempts)==sum(art["task_id"] in tasks for art in arc.art.values()),
            "orphan attempts or artifacts")
    models = [dict(utc=e["utc"],seconds=e["environment"].get("load_seconds"),sha256=digest(e))
              for e in arc.rows("model")] if (folder/"model.jsonl").exists() else []
    servers = {}
    names = {a["server"] for a in attempts if a["server"]}
    for p in sorted((folder/"servers").glob("*")):
        if not p.is_dir():
            continue
        times = [read(p/f)["utc"] for f in ("start.json","ready.json","stop.json") if (p/f).exists()]
        if p.name in names or any(stage_for(windows,s) is not None for s in times):
            servers[p.name] = take_server(p)
    size = physical_size(folder,history,servers)
    measured = snapshot.cost(all_ids)
    require(size["bytes"]["selected_raw"]==measured["artifact_bytes"],"stored byte count")
    arc.check_pin()
    return dict(group=group,run=arc.name,manifest=arc.pin["manifest.json"],sampling=sha(folder/"sampling.json"),
                num_queries=len(cfg["queries"]),roots=roots,tasks=tasks,history=history,windows=windows,
                servers=servers,models=models,physical=size,
                joined={k:measured[k] for k in ("attempts","retries","artifact_bytes","logical_tasks","all_s")})


def target(name):
    require(re.fullmatch(r"[a-zA-Z0-9_-]{1,50}",name) is not None,"unsafe name")
    output = HERE/"reports"/name
    require(output.resolve().is_relative_to(HERE),"outside report")
    return output


def static(name):
    folder = target(name)
    body = gzip.decompress((folder/"facts.json.gz").read_bytes())
    require(digest(body)==(folder/"facts.sha256").read_text().strip(),"damaged snapshot")
    return json.loads(body)


def essential(run):
    return digest({k:v for k,v in run.items() if k!="physical"})


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name")
    p.add_argument("--verify",choices=("Q","G","QG"),help="include fully completed verify stages")
    p.add_argument("--save",action="store_true",help="create immutable snapshot, otherwise compare live evidence")
    a = p.parse_args()
    old = None if a.save else static(a.name)
    folder = target(a.name)
    require(not a.save or not folder.exists(),"choose new report name")
    extension = a.verify or (old["verify"] if old else "")
    require(not old or extension==old["verify"], "wrong verification scope")
    runs = {}
    for g in h.PROMPTS:
        runs[g] = capture(g,extension)
        if old:
            require(essential(runs[g])==essential(old["runs"][g]),"changed evidence "+g)
        print(g,essential(runs[g]),runs[g]["joined"],flush=True)
    if a.save:
        scripts = [__file__,h.__file__,core.__file__,records.__file__,h.r.__file__]
        content = records.packed(dict(runs=runs,verify=extension,
                                     code={Path(f).name:sha(f) for f in scripts}))
        folder.mkdir(parents=True,exist_ok=False)
        with (folder/"facts.json.gz").open("xb") as stream:
            stream.write(gzip.compress(content,mtime=0))
        with (folder/"facts.sha256").open("xb") as stream:
            stream.write((digest(content)+"\n").encode())
        require(digest(static(a.name))==digest(content),"snapshot verification")
