"""Stable, read-only exports from the two development runs. Never open Journal for writing."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parents[1]
DATA = EXP/".local/demo-v2"
sys.path.insert(0,str(EXP))
from frames import digest,lines,load

RUNS = {"synthetic-pilot-v1":"pilot","synthetic-all-v1":"all"}
CONDITIONS = ["R0-Q","R0-G","R1-Q","R1-G","R2-D","R2-geo","R2-low","R2-cap12"] + [
    stem+"-"+m for stem in ("R3","R4","R6-noD","R6-withD") for m in "QG"]
FILES = [EXP/"inputs/synthetic.jsonl",EXP/"inputs/synthetic_frames.jsonl",EXP/"queries/synthetic.jsonl",
         *(DATA/f for f in ("sources.json","scripted_events.jsonl","questions.jsonl",
                            "evaluation/answers.jsonl","evaluation/detection.jsonl"))]


def check(ok,why):
    if not ok:
        raise ValueError(why)


def blob(value):
    return json.dumps(value,sort_keys=True,allow_nan=False,ensure_ascii=False,separators=(",",":")).encode()


def records(content):
    if content:
        check(content.endswith(b"\n"), "partial prediction export")
    return [json.loads(line) for line in content.splitlines()]


def completed_lines(path):
    """Append-only logs may end with an uncommitted record."""
    with path.open("rb") as stream:
        for line in stream:
            if not line.endswith(b"\n"):
                return
            yield json.loads(line)


def file_hashes():
    return {f.relative_to(ROOT).as_posix():digest(f) for f in FILES}


def catalog():
    frames = list(lines(FILES[1]))
    by_id = {f["frame_id"]:f for f in frames}
    source_hash = digest(DATA/"sources.json")
    check(source_hash==load(EXP/"synthetic_checks.json")["sources_sha256"], "wrong fixture")
    sources = list(lines(FILES[0]))
    check(len(by_id)==len(frames)==len(sources)==288 and
          {s["frame_id"] for s in sources}==set(by_id),"unexpected source inventory")
    for s in sources:
        f = by_id[s["frame_id"]]
        check(f["sources_sha256"]==source_hash and f["split"]=="synthetic" and "K3" in f["selected"]
              and f["time_scope"]=="shared" and f["clip_id"]==s["clip_id"] and f["t_ms"]==s["t_ms"]
              and s["sha256"]==f["photo_sha256"]==digest(ROOT/s["path"]), "bad frame "+s["frame_id"])
    return frames,sources


def read_reference(frames):
    """Join the already frozen synthetic inventory to visible boxes, including the flash tag."""
    visible = {f["frame_id"]:{} for f in frames}
    for event in lines(DATA/"scripted_events.jsonl"):
        group = visible[event["frame_id"]]
        check(event["entity_id"] not in group,"duplicate reference event")
        group[event["entity_id"]] = event
    counts = Counter()
    for unit in lines(DATA/"evaluation/detection.jsonl"):
        clip,token = unit["unit_id"].split(".",1)
        identity = clip.split("_")[0]+"."+token
        check(bool(unit["boxes"])==unit["observable"],"wrong visibility")
        counts["observable_units" if unit["observable"] else "hidden_units"] += 1
        for fid,bbox in unit["boxes"].items():
            check(fid.startswith(clip+":"),"different reference clip")
            if token=="flash":
                check(identity not in visible[fid],"duplicate flash")
                visible[fid][identity] = dict(entity_id=identity,kind="flash",frame_id=fid,
                     event_id=fid+".flash",bbox=bbox,features=dict(name=unit["name"]),relation=None,parent_id=None)
            event = visible[fid][identity]
            check(event["features"]["name"]==unit["name"] and event["bbox"]==bbox,"annotation disagreement")
    check(counts=={"observable_units":412,"hidden_units":194},"different fixture inventory")
    questions = list(lines(FILES[2]))
    answers = list(lines(DATA/"evaluation/answers.jsonl"))
    targets = {a["query_id"]:a for a in answers}
    ids = {f"s{s:02d}-q{i:02d}" for s in range(1,9) for i in range(1,11)}
    check(len(questions)==len(answers)==80 and set(targets)=={q["query_id"] for q in questions}==ids,
          "expected 8 x 10 fixed questions")
    check(all(q["at_ms"]==targets[q["query_id"]]["at_ms"] and "scope" not in q and
              q["scene_id"]==q["segment"]==q["query_id"].split("-")[0] for q in questions),
          "unpaired queries or leaked reference scope")
    return visible,questions,targets


def audit_rows(name,inputs,rows,folder,tasks,artifacts):
    source = {s["id"]:s for s in inputs}
    by_condition = {c:{} for c in CONDITIONS}
    raw_checks = {}
    for row in rows:
        c,ident,fid = row["condition"],row["id"],row["frame_id"]
        check(row["run_id"]==name and c in by_condition and ident in source and fid not in by_condition[c]
              and row["task_id"]==c+"/"+ident and all(source[ident][k]==row[k] for k in
              ("sha256","frame_id","clip_id","t_ms","time_s")), "mixed or duplicate prediction")
        task = tasks[row["task_id"]]
        check(task["state"] not in ("running","planned") and task.get("outcome",task["state"])==row["outcome"]
              and task["input_artifact_ids"]==[row["sha256"]], "unexpected task state")
        ref = row["source_ref"]
        if ref is not None:
            entry = artifacts[task["response_artifact_id"]]
            path = (folder/ref).resolve()
            check(entry["path"]==ref and entry["kind"]=="response" and entry["run_id"]==name
                  and path.is_relative_to(folder.resolve()),"invalid response link")
            raw = path.read_bytes()
            check(sha256(raw).hexdigest()==entry["sha256"],"modified response "+ref)
            raw_checks[ref] = entry["sha256"]
            obj = json.loads(raw)
            check(obj["outcome"]==row["outcome"] and obj["request_sha256"]==task["request_sha256"],
                  "wrong request")
            data = obj["result"] if row["outcome"]=="ok" else {}
            check(data.get("nodes",[])==row["nodes"] and data.get("edges",[])==row["edges"]
                  and (data.get("text","") if c.startswith("R0") else "")==row["text"],
                  "response differs from prediction")
        else:
            check(task["state"]=="upstream_failed" and not row["nodes"] and not row["edges"] and not row["text"],
                  "unexplained missing response")
        by_condition[c][fid] = row
    return by_condition,raw_checks


def snapshot(name,sources,saved=None):
    check(name in RUNS,"not an authorized synthetic run")
    folder = EXP/"runs"/name
    check(folder.resolve()==folder,"unexpected run location")
    manifest = load(folder/"manifest.json")
    cfg = manifest["config"]
    expected = [s for s in sources if RUNS[name]=="all" or s["clip_id"].endswith("_t0") and s["t_ms"]==900]
    check(manifest["run_id"]==name and manifest["split"]=="development" and cfg["dataset"]=="synthetic"
          and cfg["selection"]==RUNS[name] and cfg["sources"]==expected and cfg["conditions"]==CONDITIONS
          and manifest["config_sha256"]==sha256(blob(cfg)).hexdigest(), "recognition configuration differs")
    content = saved if saved is not None else (folder/"predictions.jsonl").read_bytes()
    rows = records(content)
    tasks = {t["task_id"]:t for t in completed_lines(folder/"tasks.jsonl")}
    artifacts = {r["artifact_id"]:r for r in completed_lines(folder/"artifacts.jsonl")}
    by_condition,checks = audit_rows(name,expected,rows,folder,tasks,artifacts)
    provenance = dict(run=name,selection=RUNS[name],predictions_sha256=sha256(content).hexdigest(),
                      manifest_sha256=digest(folder/"manifest.json"),raw_sha256=sha256(blob(checks)).hexdigest(),
                      raw_unique=len(checks),records=len(rows),planned=len(expected)*len(CONDITIONS),
                      expected_frames=len(expected))
    return content,provenance,{s["frame_id"] for s in expected},by_condition
