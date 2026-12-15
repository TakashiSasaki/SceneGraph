"""First-attempt view, case mapping and paired diagnostics for dev40 only."""
from collections import Counter
from datetime import datetime
import json
import random

from design import CORE, EXP, GROUPS, ec, ee, require
from reuse import inspect_run, Trial
from sg_log import digest, sha, stream_rows, ROOT
import review_human as human


def read_reviews(paths, reviewer, allowed):
    require(bool(paths) == bool(reviewer.strip()), "specify both reviewer and review files")
    records, revisions = {}, {}
    for path in paths:
        for row in stream_rows(path):
            uid, stamp = row["case_id"], datetime.fromisoformat(row["time"])
            require(uid in allowed and row["reviewer"] == reviewer
                    and row["protocol"] == human.VERSION and stamp.tzinfo is not None,
                    "unrecognized image/edge, reviewer, protocol or timezone")
            outcome = human.verdict(row)
            values = tuple(row[k] for k in ("subject","object","relation"))
            require(revisions.setdefault((uid,stamp),values) == values, "conflicting revision")
            if uid not in records or records[uid][0] < stamp:
                records[uid] = stamp, outcome
    return {k:v[1] for k,v in records.items()}


def first_view(s, gt, row, pools, detections):
    """Use both existing scoring implementations. Check the exact edges sent for review."""
    code, ident = row["condition"], gt["id"]
    tid = row["task"].format(id=ident)
    base, _, suffix = code.partition(":")
    if s.status(tid, False) in ec.PENDING:
        return dict(image=ident, condition=code, task=tid, state=s.status(tid,False), cases=[]), {}
    t = s.tasks[tid]
    require(t["unit_id"] == ident and t["condition_id"] == base, "task identity mismatch " + tid)
    closure = s.closure([tid])
    bad = {x:s.status(x,True) for x in closure if s.status(x,True) != "ok"}
    if code in CORE:
        c = CORE[code]
        name = c["nodes"]
        scored = ec.score(s,gt,c,True,pools[name],detections[name])
        graph = s.result(tid,True) if scored["state"] == "ok" else None
        edges = [e for e in (graph or {}).get("edges", [])
                 if e["task_id"] not in bad and e.get("verification_task_id") not in bad]
    else:
        raw = s.result(tid,False)
        if raw is not None:
            ee.check_counts(s,tid,raw)
        scored = ee.score(s,gt,tid,suffix,closure,True)
        state,graph = ee.response_view(s,tid,suffix,True,bad)
        require(state == scored["state"], "response state mismatch " + tid)
        edges = (graph or {}).get("edges",[])
    require(len(edges) == scored["e"], "first-attempt edge mismatch " + tid)
    nodes = {n["uid"]:n for n in (graph or {}).get("nodes",[])}
    cases, keys = [], {}
    for edge in edges:
        key = human.case_key(s.by_id[ident],edge,nodes)
        uid = digest([human.VERSION,key])[:24]
        cases.append(uid)
        keys[uid] = key
    return dict(image=ident, condition=code, task=tid, state=scored["state"],
                hit=int(scored["hit"]), failed=bool(bad or scored["missing"] or scored.get("incomplete")),
                issues=sum(scored["issues"].values()), cases=cases, response=t.get("response_artifact_id"),
                first_bad=sorted(bad), reasons=scored["reasons"]), keys


def summarize(units, reviews):
    counts = Counter(reviews.get(uid,"未審査") for u in units for uid in u["cases"])
    return dict(planned=len(units), pending=sum(u["state"] in ec.PENDING for u in units),
                failed_images=sum(u.get("failed",False) for u in units),
                issues=sum(u.get("issues",0) for u in units), hits=sum(u.get("hit",0) for u in units),
                predicted=sum(counts.values()), errors=counts["誤り"], correct=counts["正しい"],
                unknown=counts["不明"], unreviewed=counts["未審査"])


def differences(contrast, units):
    a,b = (units[c] for c in (contrast["base"],contrast["change"]))
    require([x["image"] for x in a] == [x["image"] for x in b], "unpaired observations")
    common = list(zip(a,b))
    pending = any(x["state"] in ec.PENDING for x in a+b)
    result = dict(base=contrast["base"], change=contrast["change"], group=contrast["group"],
                  n=len(a), recall_gain=None, new_hit=None, lost_hit=None, error_reduction=None)
    if not pending:
        gain = sum(not x["hit"] and y["hit"] for x,y in common)
        loss = sum(x["hit"] and not y["hit"] for x,y in common)
        result.update(recall_gain=gain-loss, new_hit=gain, lost_hit=loss)
        if all(x["errors"] is not None for x in a+b):
            result["error_reduction"] = sum(x["errors"] - y["errors"] for x,y in common)
    return result


def interactions(matrix, units):
    out = []
    for group in GROUPS:
        selected = [x for x in matrix if x["group"] == group]
        if not selected or not all(x["state"] == "registered" and x["condition"] in units for x in selected):
            continue
        require(len(selected)==4 and len({x["condition"] for x in selected})==4,
                "require four distinct factorial cells")
        cols = [units[x["condition"]] for x in selected]
        require(all([v["image"] for v in c] == [v["image"] for v in cols[0]] for c in cols),
                "different factorial populations")
        for metric in ("hit","errors"):
            if any(v.get(metric) is None or v["state"] in ec.PENDING for c in cols for v in c):
                continue
            # Neither, recall only, errors only, both, preserving identical image order.
            total = [sum(v[metric] for v in c) for c in cols]
            a,b,c,d = total
            out.append(dict(group=group, metric=metric, totals=total, n=len(cols[0]),
                            recall_axis=[b-a,d-c], error_axis=[c-a,d-b], interaction_sum=d-b-c+a))
    return out


def packet(cases, sources):
    """In-memory private review packet. Only saved explicitly, outside run directories."""
    rng = random.Random(human.SEED)
    public, files = [], {}
    for uid,key in sorted(cases.items()):
        alias = digest([human.VERSION,key["sha256"]])[:16]+".jpg"
        if alias not in files:
            image = (ROOT/sources[key["sha256"]]["path"]).read_bytes()
            require(digest(image)==key["sha256"], "review image changed")
            files[alias] = image
        public.append(dict(image=alias,case_id=uid,a=key["a"],b=key["b"],predicate=key["predicate"]))
    rng.shuffle(public)
    data = json.dumps(public,ensure_ascii=False,allow_nan=False).replace("<",r"\u003c")
    template = (EXP/"review.html").read_text("utf8")
    require(template.count("/*ITEMS*/[]")==1, "review template changed")
    files["index.html"] = template.replace("/*ITEMS*/[]",data).encode("utf8")
    return files


def evaluate(arms, rows, paths, reviewer, blind=False):
    folder = inspect_run("dev40-v1")
    tr = Trial(folder)
    require(not tr.drift, "recipe changed")
    s = ee.Snapshot(folder)
    require(s.seq == tr.seq and s.fp == tr.fp and s.config["phase"] == "dev40", "run changed")
    s.by_id = {r["id"]:r for r in s.config["sources"]}
    targets, target_sha = ec.targets(s)
    require(len(targets) == len(s.by_id) == 40, "dev40 required")
    selected = [x for x in rows if x["selection"] == "eligible"]
    codes = sorted({x[k] for x in selected for k in ("base","change")})
    units = {x:[] for x in codes}
    cases = {}
    for gt in targets:
        pools, det = ec.pools(s,gt,True)
        for code in codes:
            result, found = first_view(s,gt,arms[code],pools,det)
            units[code].append(result)
            for uid,key in found.items():
                require(cases.setdefault(uid,key) == key, "case collision")
    reviews = read_reviews(paths, reviewer, cases)
    for items in units.values():
        for u in items:
            u["errors"] = (sum(reviews[k]=="誤り" for k in u["cases"])
                           if u["state"] not in ec.PENDING and all(k in reviews for k in u["cases"]) else None)
    stats = {code:summarize(items,reviews) for code,items in units.items()}
    metadata = dict(run_id=tr.path.name,event_seq=tr.seq,config_sha256=tr.fp,view="first_attempt",
                    target_sha256=target_sha,reviewer=reviewer,review_files=[sha(p) for p in paths],
                    unique_cases=len(cases),reviewed_cases=len(reviews),
                    total_planned=sum(x["planned"] for x in stats.values()),
                    total_pending=sum(x["pending"] for x in stats.values()))
    extras = packet(cases,{x["sha256"]:x for x in s.by_id.values()}) if blind else {}
    return metadata,stats,units,[differences(x,units) for x in selected],extras
