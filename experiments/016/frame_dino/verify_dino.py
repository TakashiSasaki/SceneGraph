"""Read-only replay. The live Journal constructor can repair truncated files, so it is not used."""
from collections import Counter, defaultdict
from contextlib import closing
import re

import run_dino as w
from run_dino import (ARMS, BOX_CONFIG, PENDING, RUNS, ROOT, EXP, check, d, digest, ids, lines, metadata, r,
                      read, replay, s, sha, stream_rows)


def stamp(folder):
    paths = ("tasks", "attempts", "artifacts", "predictions", "sources", "model")
    result = {"manifest": sha(folder/"manifest.json")}
    for name in paths:
        p = folder/(name+".jsonl")
        if not p.exists():
            continue
        if p.stat().st_size:
            with p.open("rb") as f:
                f.seek(-1, 2)
                check(f.read() == b"\n", "missing final newline "+name)
        result[name] = sha(p)
    return result


def manifest(folder, dataset, clip, block, rows):
    obj = read(folder/"manifest.json")
    cfg = obj["config"]
    fp = digest(cfg)
    local = folder.parent == RUNS
    check(obj["config_sha256"] == fp and obj["run_id"] == folder.name and obj["experiment"] == "016"
          and obj["split"] == "development" and cfg["dataset"] == dataset and cfg["queries"] == r.VOCAB
          and w.assets().items() <= cfg["assets"].items() and set(ARMS) <= set(cfg["conditions"]), "different job")
    if local:
        check(cfg == w.settings(dataset, clip, block, rows), "wrong registration")
        sources = cfg["sources"]
        for name, code in cfg["code"].items():
            check(sha(folder/"recipe"/name) == code, "run recipe changed")
    else:
        check(folder.parent == EXP/"runs", "unsupported run")
        if folder.name in BOX_CONFIG:
            check(fp == BOX_CONFIG[folder.name], "wrong box config")
        else:
            check(folder.name == dataset+"-k2-v1" and block == "k2" and cfg["selection"] == "all",
                  "wrong shared run")
            check(cfg["sources"] == list(stream_rows(EXP/"inputs"/(dataset+".jsonl"))), "wrong K2 inputs")
        check(sha(folder/"recipe/recognition.py") == sha(EXP/"recognition.py"), "changed parent recipe")
        for file in w.scripts():
            if file.name in ("recognition.py", "run_detector.py", "detector.py", "sg_log.py"):
                check(cfg["code"][file.name] == sha(file), "different parent code "+file.name)
        sources = [dict(x, run_id=folder.name, schema_version=1) for x in cfg["sources"]]
    check((folder/"sources.jsonl").read_bytes() == lines(sources), "wrong source file")
    by_id = {v["id"]: v for v in cfg["sources"]}
    check(len(by_id) == len(cfg["sources"]) and all(metadata(x) == by_id[metadata(x)["id"]] for x in rows),
          "clock, dimensions or image SHA changed")
    return fp


def read_logs(folder, fp, rows):
    selected = {}
    for x in rows:
        i = metadata(x)["id"]
        for k, tid in enumerate(ids(i)):
            selected[tid] = (i, "R2-D", "detection", dict(query=r.VOCAB[k]), [], x["sha256"])
        for c in ARMS:
            selected[c+"/"+i] = (i, c, "record", {}, ids(i), x["sha256"])
    tasks, artifacts, history = {}, {}, defaultdict(list)
    local = folder.parent == RUNS
    for seq, t in enumerate(stream_rows(folder/"tasks.jsonl"), 1):
        check(t["event_seq"] == seq and t["run_id"] == folder.name and t["config_sha256"] == fp,
              "different config or broken task order")
        tid = t["task_id"]
        if tid not in selected:
            check(not local, "unexpected local task")
            continue
        i, cond, stage, meta, parents, image = selected[tid]
        check((t["unit_id"], t["condition_id"], t["stage"], t["meta"], t["parent_task_ids"],
               t["input_artifact_ids"], t["replicate"]) == (i, cond, stage, meta, parents, [image], 0),
              "changed task definition "+tid)
        prev = tasks.get(tid, {}).get("state")
        check(t["state"] in {None: ("planned",), "planned": ("running","upstream_failed"),
                              "running": ("finished",)}.get(prev, ()), "unexpected task transition "+tid)
        if local and "cacheable" in t:
            check(t["cacheable"] is False, "cache prohibited")
        tasks[tid] = t
    check(tasks.keys() == selected.keys(), "partial registration")
    starts = []
    for a in stream_rows(folder/"attempts.jsonl"):
        tid = a["task_id"]
        check(a["run_id"] == folder.name and (not local or tid in selected), "foreign attempt")
        if tid in selected:
            history[tid].append(a)
            if a["event"] == "start" and a["attempt_no"] == 1 and tid.startswith("D/"):
                starts.append(tid)
    desired = [k for k in selected if k.startswith("D/")]
    check(starts == desired[:len(starts)], "wrong query submission order")
    for a in stream_rows(folder/"artifacts.jsonl"):
        check(a["run_id"] == folder.name and (not local or a["task_id"] in selected), "foreign artifact")
        if a["task_id"] in selected:
            key = a["artifact_id"]
            check(key not in artifacts, "duplicate artifact")
            artifacts[key] = a
    return tasks, artifacts, history


def replay_task(folder, fp, logs, tid, spec):
    tasks, art, attempts = logs
    t = tasks[tid]
    key = digest([fp, spec])
    events = attempts[tid]
    check(t["state"] == "finished" and t["request_sha256"] == key and len(events) in (2, 4, 6),
          "unfinished or changed task "+tid)
    parents = [tasks[x] for x in t["parent_task_ids"]]
    prev = None
    for j in range(0, len(events), 2):
        start, end = events[j:j+2]
        aid = start["attempt_id"]
        expect = dict(request_sha256=key, attempt_id=aid, attempt_no=j//2+1, retry_of=prev,
                      parent_attempt_ids=[x["selected_attempt_id"] for x in parents])
        check(start["event"] == "start" and end["event"] == "end" and re.fullmatch("[0-9a-f]{32}", aid)
              and all(z[k] == v for z in (start, end) for k, v in expect.items()), "bad attempt chain")
        base = "raw/"+aid[:2]+"/"+aid
        check(end["log_ref"] == base, "wrong log location")
        files = {}
        refs = end["output_artifact_ids"]
        check(len(refs) >= 2 and end["response_artifact_id"] == refs[-1], "missing request or response")
        for pos, ref in enumerate(refs):
            item = art[ref]
            name = item["path"].rsplit("/", 1)[-1]
            path = folder/base/name
            kind, ancestry = ("request", [x["response_artifact_id"] for x in parents]+t["input_artifact_ids"]) \
                if pos == 0 else ("response", refs[:-1]) if pos == len(refs)-1 else ("raw", [refs[0]])
            check(item["attempt_id"] == aid and item["task_id"] == tid and item["kind"] == kind
                  and item["parents"] == ancestry and item["path"] == base+"/"+name and name not in files
                  and ref == digest([aid, item["path"]]) and path.resolve() == path
                  and path.stat().st_size == item["size"] and sha(path) == item["sha256"], "bad file "+item["path"])
            files[name] = path
        answer = read(files["output.json"])
        check(read(files["input.json"]) == spec and answer["request_sha256"] == key
              and all(answer[k] == end[k] for k in ("outcome", "duration_s", "retryable", "error"))
              and art[refs[0]]["path"] == base+"/input.json" and art[refs[-1]]["path"] == base+"/output.json",
              "wrong request or response")
        check(j+2 == len(events) or end["retryable"], "retry after completion")
        prev = aid
    check(t["selected_attempt_id"] == prev and all(t[k] == end[k] for k in
          ("outcome", "output_artifact_ids", "response_artifact_id")), "wrong selected attempt")
    return (answer["result"] if t["outcome"] == "ok" else None), base+"/output.json", files


def reproduce(folder, fp, logs, row, tok, stats):
    t, art, history = logs
    meta = metadata(row)
    i = meta["id"]
    calls = ids(i)
    results = []
    for tid, query in zip(calls, r.VOCAB, strict=True):
        spec = dict(model="Grounding DINO Tiny", query=query, image_sha256=meta["sha256"],
                    weights_manifest_sha256=sha(d.ASSETS), detector_format=1)
        result, _, files = replay_task(folder, fp, logs, tid, spec)
        stats["queries"] += 1
        stats["attempts"] += len(history[tid])//2
        if result is not None:
            raw = files["raw.npz"]
            check(result["raw_sha256"] == art[t[tid]["output_artifact_ids"][1]]["sha256"]
                  and raw.stat().st_size == result["raw_bytes"] and result["query"] == query
                  and result["image_sha256"] == meta["sha256"] and
                  [result["width"], result["height"]] == row["size"], "detector provenance")
            if tok is not None:
                result, _ = replay.from_npz(raw, result, spec, tok, sha)
                stats["arrays"] += 1
            stats["raw_bytes"] += raw.stat().st_size
        else:
            stats["failed_queries"] += 1
        results.append(result)
    out = {}
    for c in ARMS:
        tid = c+"/"+i
        if None in results:
            check(t[tid]["state"] == "upstream_failed" and not history[tid], "unreported missing parent")
            result, ref = None, None
        else:
            spec = w.spec(c, [t[k]["response_artifact_id"] for k in calls])
            result, ref, _ = replay_task(folder, fp, logs, tid, spec)
            if t[tid]["outcome"] == "ok":
                check(result == w.post(c, results), "postprocessing changed "+tid)
        out[c] = w.prediction(folder, meta, t[tid], result, ref)
        stats[c+"_"+out[c]["outcome"]] += 1
    stats["nodes"] += len(out["R2-D"]["nodes"])
    stats["geometry"] += len(out["R2-geo"]["edges"])
    return out


def audit(dataset, clip, block, *, deep=True, partial=False):
    folder, rows = w.partition(dataset, clip, block)
    before = stamp(folder)
    fp = manifest(folder, dataset, clip, block, rows)
    logs = read_logs(folder, fp, rows)
    done = [x for x in rows if all(logs[0][c+"/"+metadata(x)["id"]]["state"] not in PENDING for c in ARMS)]
    check(done and done == rows[:len(done)] and (partial or done == rows), "missing records or nonprefix output")
    models = [e for e in stream_rows(folder/"model.jsonl") if e["model"] == "Grounding DINO Tiny"]
    if any(t["stage"] == "detection" and t.get("outcome") == "ok" for t in logs[0].values()):
        check(models and all(e["run_id"] == folder.name and e["environment"]["asset"] == read(d.ASSETS)
                             for e in models), "model provenance missing or mixed")
    stats = Counter()
    tok = None
    if deep:
        import torch
        torch.set_num_threads(1)
        check(sha(d.WEIGHTS/"tokenizer.json") == w.assets()["grounding-dino-tiny/tokenizer.json"], "tokenizer")
        tok = replay.native_tokenizer(d)
        movie = s.video(dataset, clip)
        path = (EXP/movie["path"]).resolve()
        check(path.is_relative_to(ROOT) and sha(path) == movie["sha256"], "wrong source video")
        with closing(w.packets(movie, done)) as images:
            for _ in images:
                stats["images"] += 1
    out = {x["frame_id"]: reproduce(folder, fp, logs, x, tok, stats) for x in done}
    expected = [p for record in out.values() for p in record.values()]
    expected.sort(key=lambda z:(z["t_ms"], z["frame_id"], z["condition"]))
    saved = [v for v in stream_rows(folder/"predictions.jsonl")
             if folder.parent == RUNS and not partial or (v["frame_id"] in out and v["condition"] in ARMS)]
    check(saved == expected, "wrong prediction, duplicate or chronology")
    check(stamp(folder) == before, "run changed during verification")
    return out, dict(dataset=dataset, clip=clip, part=block, run=folder.name, config=fp, deep=deep,
                     frames=len(done), planned=len(rows), records=len(expected), order=digest(list(out)),
                     predictions=digest(lines(expected)), **stats)
