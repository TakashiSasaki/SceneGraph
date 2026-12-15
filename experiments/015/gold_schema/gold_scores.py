"""Validate first attempts, compare synchronized arms and report unchanged-request drift separately."""
from collections import Counter
import json

from gold_plan import (ARMS, KEYS, EXPERIMENT, SPLITS, classify, digest, ec, first, lines, load_evidence,
                       prepare, read, require, scoring, sha, wire)

CONTRASTS = (("repeat", "subject_first"), ("original", "repeat"), ("original", "subject_first"))


def inspect(s, j):
    t = j["ticket"]
    tid = t["task_id"]
    task = s.tasks[tid]
    require(task["state"] == "finished" and not task["cacheable"] and "reused_from" not in task
            and task["condition_id"] == t["condition"] and task["unit_id"] == t["ident"]
            and task["input_artifact_ids"] == scoring.inputs(j) and not task["parent_task_ids"]
            and task["meta"] == j["meta"], "incomplete or foreign task "+tid)
    data = j["unit"]["data"]
    proof, answer = first(s, tid, j["req"], data, j["meta"])
    before, after, info = prepare(j["spec"], data, t["arm"])
    require(info == j["req"]["transport"] == t["transport"]
            and digest(before) == proof["wire_sha256"] == t["reference"]["wire_sha256"]
            and (before == after) == (t["arm"] == "repeat"), "transport plan changed")
    attempts = []
    for end in s.history[tid]:
        files, result = wire.verify_files(s, task, end, j["req"])
        complete = end["outcome"] not in ("failed", "interrupted")
        receipt = dict(info, prepared_body_sha256=digest(after))
        if complete or "crop.jpg" in files:
            require(files["crop.jpg"].read_bytes() == data, "changed crop")
        if complete or "wire.bin" in files:
            require(files["wire.bin"].read_bytes() == after, "different wire bytes")
        if complete or "wire.json" in files:
            require("wire.bin" in files and read(files["wire.json"]) == receipt, "server receipt mismatch")
        if complete:
            require(result["transport"] == receipt and result["payload_sha256"] == digest(before)
                    and result["response_sha256"] == sha(files["response.bin"])
                    and result.get("_outcome", "ok") == end["outcome"], "incomplete response evidence")
            if result.get("http_status") == 200 and "text" in result:
                item = read(files["response.bin"])["choices"][0]
                require(result["text"] == item["message"]["content"]
                        and result["finish_reason"] == item["finish_reason"]
                        and (end["outcome"] == "truncated") == (item["finish_reason"] != "stop"),
                        "response content differs")
            elif result.get("http_status") == 200:
                require(end["outcome"] == "invalid", "no raw response")
        aid = end["attempt_id"]
        attempts.append(dict(attempt=aid, number=end["attempt_no"], outcome=end["outcome"],
                             started=s.starts[aid]["utc"], ended=end["utc"], server=(result or {}).get("server"),
                             receipt="wire.json" in files, body="wire.bin" in files,
                             response_sha256=sha(files["response.bin"]) if "response.bin" in files else None))
    proof["canonical_sha256"] = proof.pop("wire_sha256")
    proof["wire_sha256"] = digest(after) if attempts[0]["receipt"] else None
    return dict(proof, **classify(j["unit"], j["spec"], j["meta"], answer),
                arm=t["arm"], mode="original", case=t["case"], split=t["split"],
                conditions=j["unit"]["conditions"], evidence=attempts, started=attempts[0]["started"],
                server=attempts[0]["server"], slot=t["slot"], ordinal=t["ordinal"], first_arm=t["first_arm"])


def replay(folder, cfg, work):
    s = ec.Snapshot(folder)
    ids = [j["ticket"]["task_id"] for j in work]
    require(s.config == cfg and read(folder/"manifest.json")["experiment"] == EXPERIMENT
            and list(s.tasks) == ids and len(ids) == cfg["planned"], "wrong configuration or tasks")
    load_evidence(s)
    events = list(ec.prefix(folder/"tasks.jsonl"))
    require([e["task_id"] for e in events[:len(ids)] if e["state"] == "planned"] == ids,
            "not all tasks were planned before execution")
    require([x["task_id"] for x in s.starts.values() if x["attempt_no"] == 1] == ids
            and set(s.starts) == {e["attempt_id"] for group in s.history.values() for e in group},
            "actual order or completeness differs")
    return [inspect(s, j) for j in work]


def contrast(a, b):
    require((a["arm"], b["arm"]) in CONTRASTS and a["split"] == b["split"]
            and a["first_arm"] == b["first_arm"], "wrong contrast")
    d = scoring.pair(a, b)
    overlap = d["comparable"]
    # Two valid empty responses count as stable. Failures or rejected edges are not stable empties.
    before, after = [{(e["subject_id"],e["predicate"],e["object_id"]) for e in r["edges"]} for r in (a,b)]
    return dict(d, source=a["arm"], target=b["arm"], split=a["split"], group=a["group"],
                first_arm=a["first_arm"], predicate=a["target"],
                text_changed=a["raw_text"] != b["raw_text"] if d["both_valid"] else None,
                edges_changed=before != after if overlap else None,
                hit_changed=a["hit"] != b["hit"] if overlap else None,
                outcome_changed=a["outcome"] != b["outcome"] if overlap else None,
                same_server=bool(a["server"]) and a["server"] == b["server"],
                source_started=a["started"], trial_started=b["started"])


def rate(changes, key):
    known = [r[key] for r in changes if r[key] is not None]
    count = sum(known)
    return dict(changed=count, compared=len(known), rate=count/len(known) if known else None)


def aggregate(rows):
    paired = {}
    for left, right in CONTRASTS:
        changes = [r["changes"][left+"__"+right] for r in rows]
        keys = ("gain","loss","both_valid","comparable","clean_gain","clean_loss","pure_reversal",
                "reversed_to_hit","hit_to_reversed","same_server")
        paired[left+"__"+right] = dict(
            n=len(changes), counts={k:sum(d[k] is True for d in changes) for k in keys},
            rates={k:rate(changes,k) for k in ("text_changed","edges_changed","hit_changed",
                                               "outcome_changed","first_key_changed")},
            transitions=Counter(d["from_outcome"]+"->"+d["to_outcome"] for d in changes))
    return dict(n=len(rows), first=Counter(r["first_arm"] for r in rows),
                scores={arm:scoring.counts([r[arm] for r in rows]) for arm in KEYS},
                contrasts=paired)


def tables(cfg, work, trial):
    by_case = {}
    for j, value in zip(work, trial, strict=True):
        t = j["ticket"]
        require(all(t[k] == value[k] for k in ("case","arm","model","ordinal","slot","split","first_arm"))
                and value["task"] == t["task_id"], "different trial")
        r = by_case.setdefault(t["case"], dict(first_arm=t["first_arm"]))
        require(t["arm"] not in r and r["first_arm"] == t["first_arm"], "arm conflict")
        original = scoring.decorate(dict(j["base"], first_arm=t["first_arm"]), KEYS["original"])
        require(r.setdefault("original", original) == original, "inconsistent original")
        r[t["arm"]] = scoring.decorate(value, KEYS[t["arm"]])
    require(len(by_case)*2 == len(work) == cfg["planned"], "missing paired rows")
    rows = list(by_case.values())
    for r in rows:
        require(all(arm in r for arm in ARMS) and r[r["first_arm"]]["slot"] == 1
                and sorted(r[a]["slot"] for a in ARMS) == [1, 2]
                and abs(r["repeat"]["ordinal"]-r["subject_first"]["ordinal"]) == 1, "nonpaired arms")
        r["changes"] = {a+"__"+b:contrast(r[a],r[b]) for a,b in CONTRASTS}
    groups = {}
    details = {}
    for model in sorted({r["original"]["model"] for r in rows}):
        for split in ("all", *SPLITS):
            subset = [r for r in rows if r["original"]["model"] == model
                      and split in ("all",r["original"]["split"])]
            if not subset:
                continue
            name = model+"/"+split
            groups[name] = aggregate(subset)
            for k in ("first_arm","first_role","group"):
                for v in sorted({r["original"][k] for r in subset}):
                    selected = [r for r in subset if r["original"][k] == v]
                    details[name+"/"+k+"/"+v] = aggregate(selected)
    data = {"responses.jsonl":lines(r[arm] for r in rows for arm in KEYS),
            "changes.jsonl":lines(d for r in rows for d in r["changes"].values()),
            "strata.json":json.dumps(details, ensure_ascii=False, sort_keys=True, indent=2).encode()+b"\n"}
    summary = dict(run=cfg["run"], diagnostic_only=True, independent=False, training=False, normal_score=False,
                   unique_images=len({r["original"]["ident"] for r in rows}), config_sha256=digest(cfg),
                   groups=groups, files={k:digest(v) for k,v in data.items()})
    data["summary.json"] = json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2).encode()+b"\n"
    return data, groups
