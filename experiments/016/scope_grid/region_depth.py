"""Hold the proposed areas fixed, vary only the crops used to enumerate objects."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
import re

from proposal_check import (ARCHIVE, BY_ID, FRAME_IDS, REG, compare, complete_rows,
                            evaluate, publish, require, s, snapshot, tsv)
from prefix.signals import detect

OUT = ARCHIVE / "regions"
STAGES = {"zones", "objects"}
SIZE = (960, 640)
FULL = [0, 0, *SIZE]
START = [FULL, *s.tiles(FULL)]
DEPTH = 2


def export(trial, config):
    """Use only completed selected attempts, while the downstream trial may still be running."""
    root = trial.folder
    man = s.read(root / "manifest.json")
    require(man["run_id"] == trial.name and s.digest(man["config"]) == config == man["config_sha256"],
            "wrong run configuration")
    tasks = {x["task_id"]: x for x in complete_rows(root/"tasks.jsonl") if x["stage"] in STAGES}
    finished = [x for x in complete_rows(root/"attempts.jsonl")
                if x["task_id"] in tasks and x["event"] == "end"]
    require(len(tasks) == len(finished) == len({x["task_id"] for x in finished}), "incomplete or retried")
    artifacts = {x["artifact_id"]: x for x in complete_rows(root/"artifacts.jsonl")
                 if x["task_id"] in tasks and x["kind"] == "response"}
    calls = []
    for e in finished:
        k, uid = e["task_id"], e["attempt_id"]
        t = tasks[k]
        art = artifacts[t["response_artifact_id"]]
        require(t["state"] == "finished" and t["config_sha256"] == config
                and t["run_id"] == e["run_id"] == trial.name
                and art["attempt_id"] == t["selected_attempt_id"] == uid
                and art["task_id"] == k and art["artifact_id"] == e["response_artifact_id"]
                and art["artifact_id"] in t["output_artifact_ids"], "broken evidence chain")
        file = root / "raw" / uid[:2] / uid / "output.json"
        require(file.resolve() == file and file.is_relative_to(root)
                and file.relative_to(root).as_posix() == art["path"]
                and file.stat().st_size == art["size"] and s.sha(file) == art["sha256"], "output drift")
        out = s.read(file)
        require(t["outcome"] == e["outcome"] == out["outcome"] and e["duration_s"] == out["duration_s"]
                and e["request_sha256"] == out["request_sha256"] == t["request_sha256"]
                and s.sha(file.with_name("response.bin")) == out["result"]["response_sha256"],
                "changed response or selected request")
        calls.append(dict(task=k, rect=t["meta"]["rect"], parents=t["meta"]["dependencies"],
                          request=t["request_sha256"], attempt=uid, output=art["sha256"], record=out))
    return dict(run=trial.name, config=config, frames={x["id"]: x["sha256"] for x in man["config"]["sources"]},
                calls=calls)


def limited(call):
    r = call["record"]
    return r["outcome"] == "truncated" or bool(r["result"].get("hit_limit"))


def tree(calls, stage, frame, roots, depth=2):
    """Walk only the branches the original implementation would have visited."""
    used, missing = [], []
    def visit(key, rect, level, parents):
        tid = f"{stage}/{key}/{frame}"
        require(tid in calls, "missing branch " + tid)
        call = calls[tid]
        require(call["rect"] == rect and call["parents"] == parents and call["task"] == tid,
                "wrong crop or parent " + tid)
        used.append(call)
        if limited(call):
            parts = s.tiles(rect) if level < depth else []
            if not parts:
                missing.append(dict(task=tid, reason="limit_at_max_depth"))
            for i, sub in enumerate(parts):
                visit(f"{key}.{i}", sub, level+1, [tid])
        elif call["record"]["outcome"] != "ok":
            missing.append(dict(task=tid,reason="unavailable"))
    for i, rect in enumerate(roots):
        visit(str(i), rect, 0, [f"areas/{frame}"] if stage == "objects" else [])
    return used, missing


def entries(used):
    return [(c["task"], c["record"]["result"]["items"]) for c in used if c["record"]["outcome"] == "ok"]


def areas(zones):
    rects = START.copy()
    for n in s.merge_candidates(entries(zones))["nodes"]:
        rect = list(s.dx.crop_rectangle(SIZE, [n["bbox"]], .05))
        if rect not in rects:
            rects.append(rect)
    return rects


def verify_call(model, call):
    stage, key, frame = call["task"].split("/")
    require(stage in STAGES and frame in FRAME_IDS and re.fullmatch(r"\d+(?:\.[0-3]){0,2}", key),
            "unexpected task")
    out = call["record"]
    require(s.digest(s.packed(out) + b"\n") == call["output"] and
            call["request"] == out["request_sha256"] and re.fullmatch("[a-f0-9]{32}",call["attempt"]),
            "record hash or attempt changed")
    data = out["result"]
    if out["outcome"] == "ok":
        cap = s.MAX_OBJECTS if stage == "objects" else s.MAX_REGION
        require(json.loads(data["text"]) == data["data"], "wrong text")
        normalized = s.normalize_items(data["data"], stage, model, call["rect"], SIZE, cap)
        require(all(data[k] == v for k,v in normalized.items()), "different items")
    else:
        require(out["outcome"] == "truncated" and data["finish_reason"] == "length" and
                not data.get("items"), "unexpected incomplete row")


def first_warning(text):
    index = detect(text).get("main")
    if index is not None:
        require(0 < index <= len(text) and detect(text[:index]).get("main") == index and
                "main" not in detect(text[:index-1]), "warning uses future characters")
    return index


def log_call(model, call):
    stage, tile, frame = call["task"].split("/")
    out = call["record"]
    data = out["result"]
    text = data["text"]
    warning = first_warning(text)
    return dict(model=model,frame=frame,stage=stage,tile=tile,depth=tile.count("."),
                extra=int(int(tile.split(".")[0]) >= len(START)), outcome=out["outcome"],
                limited=int(limited(call)), items=len(data.get("items",[])), main=warning or "-",
                chars=len(text),tail=len(text)-warning if warning else "-",tokens=data["usage"]["completion_tokens"],
                us=round(1e6*out["duration_s"]),attempt=call["attempt"],output=call["output"])


def cost(calls):
    return dict(calls=len(calls), truncated=sum(c["record"]["outcome"]=="truncated" for c in calls),
                elapsed_us=sum(round(c["record"]["duration_s"]*1e6) for c in calls))


def identify(targets, matches, key):
    return {k for k,m in matches.items() if m.get(key) and targets[k]["role"] == "item"}


def names(ids):
    return ",".join(sorted(ids)) or "-"


def frame_trials(model, frame, calls, ref, original):
    zones, missing = tree(calls,"zones",frame,START)
    rects = areas(zones)
    full_objects, _ = tree(calls,"objects",frame,rects)
    require(set(calls) == {c["task"] for c in zones+full_objects}, "unvisited task")
    for scope, roots in (("initial",START),("all",rects)):
        previous = None
        for depth in range(DEPTH+1):
            objects, failed = tree(calls, "objects", frame, roots, depth)
            pool = dict(s.merge_candidates(entries(zones+objects)), incomplete=missing+failed)
            if scope == "all" and depth == DEPTH:
                require(pool == original, "failed to replay full proposal")
            counts, matches = evaluate(ref, pool)
            out = dict(model=model,frame=frame,scope=scope,depth=depth,roots=len(roots),
                       **cost(objects),**counts)
            for key in ("box","typed","typed_both"):
                found = identify(ref["nodes"], matches, key)
                before = identify(ref["nodes"], previous, key) if previous else None
                out[key+"_items"] = names(found)
                out[key+"_gain"] = names(found-before) if before is not None else "-"
                out[key+"_loss"] = names(before-found) if before is not None else "-"
            previous = matches
            yield out


def run(model, save):
    name = f"scope-grid-{model}-t1-d2-b20-v1"
    config = s.read(REG/"settings.json")["configs"][name]
    path = OUT/(model+"-inputs.json.gz")
    if save:
        raw = s.packed(export(BY_ID[name], config))
        if not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as dest:
                dest.write(gzip.compress(raw, mtime=0))
        require(gzip.decompress(path.read_bytes()) == raw, "different archive")
    data = json.loads(gzip.decompress(path.read_bytes()))
    baseline = snapshot(model, "r1", FRAME_IDS, False)
    compare(model,"r1",baseline)
    require(data["run"] == name and data["config"] == config and
            data["frames"] == {k:d["reference"]["sha256"] for k,d in baseline.items()},
            "mismatched model or frame")
    indexed = defaultdict(dict)
    seen = set()
    for c in data["calls"]:
        verify_call(model,c)
        key = c["task"]
        frame = key.split("/")[-1]
        require(key not in indexed[frame] and c["attempt"] not in seen, "duplicate attempt")
        indexed[frame][key] = c
        seen.add(c["attempt"])
    trials = []
    for frame in FRAME_IDS:
        fixed = baseline[frame]
        trials.extend(frame_trials(model,frame,indexed[frame],fixed["reference"],
                                   fixed["runs"][DEPTH]["record"]["result"]))
    print(model, len(trials), "conditions, verified all six original pools", flush=True)
    events = [log_call(model,c) for c in data["calls"]]
    publish(OUT/(model+"-calls.tsv"),tsv(events),save)
    publish(OUT/(model+"-trials.tsv"),tsv(trials),save)
    for scope, d in (("initial",0),("initial",1),("initial",2),("all",0),("all",1),("all",2)):
        sub = [r for r in trials if r["scope"]==scope and r["depth"]==d]
        print(model,scope,d,*[sum(r[k] for r in sub) for k in
              ("calls","truncated","elapsed_us","candidates","typed","item_box","item_typed","item_typed_both")])
    print(model, "warning", Counter((e["stage"],e["outcome"],e["main"]!="-") for e in events))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("G","Q"))
    parser.add_argument("--export",action="store_true",help="verify the original run and save missing tables")
    args = parser.parse_args()
    run(args.model,args.export)
