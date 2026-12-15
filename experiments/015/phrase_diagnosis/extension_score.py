"""Audit spatial-v1 on CPU. Rebuild predictions before loading the selected dev40 positives."""
import argparse
from collections import Counter
import gzip
from pathlib import Path
from types import SimpleNamespace

import extension as ex
from rank import (OUT, ROOT, Snapshot, digest, dx, edge_key, packed, prefix, raw, read,
                  require, sha, small)
from score import REFERENCE, assess_edges, core, details, detector, possible, tsv

REPORT = OUT/ex.NAME


def snapshot(folder, cfg, jobs):
    new = Snapshot(folder)
    expected = {t for t, j in jobs.items() if not j["ref"]}
    require(new.fp == digest(cfg) and set(new.tasks) == expected, "wrong planned tasks")
    for art in prefix(folder/"artifacts.jsonl"):
        new.artifacts[art["artifact_id"]] = art
    for t, job in jobs.items():
        if job["ref"]:
            continue
        task = new.tasks[t]
        req = ex.request(job["query"], job["image_sha256"], cfg["assets"])
        require(task["state"] in ("finished", "reused"), "still pending " + t)
        require(task["meta"] == job and task["input_artifact_ids"] ==
                [job["source"], job["base"], job["image_sha256"]] and
                new.load(t, True) == req and digest(req) == job["request"], "wrong job")
    return new


def selected(s, t, data, query):
    # rank.raw originally verifies a successful first attempt. Preserve the
    # same file checks on the adopted response even if an earlier try failed.
    view = SimpleNamespace(tasks=s.tasks, load=s.load, artifacts=s.artifacts, folder=s.folder,
                           result=lambda task, first: s.result(task, False))
    return raw(view, t, data, query)


def pair_result(row, image, slot, pair, jobs, old, new):
    """Evaluate the target crop against the current D00 nodes even on an identical old request."""
    ident = row["id"]
    nodes = {n["id"]:n for n in row["nodes"]}
    pair_nodes = [nodes[x] for x in row["pairs"][pair]["ids"]]
    scheduled = [jobs[ex.tid(ident, slot, direction, pred)]
                 for direction in (0,1) for pred in (*dx.PREDICATES, "and")]
    require(all(job["pair"] == pair for job in scheduled), "different pair")
    missing = {}
    source = []
    for j in scheduled:
        ref = j["ref"]
        snap, t = (old, ref["task"]) if ref else (new, j["task"])
        task = snap.tasks[t]
        first, last = snap.status(t, True), snap.status(t, False)
        if first != "ok":
            missing[j["task"]] = first
        source.append(dict(task=t, logical=j["task"], run=snap.run_id, first=first, last=last,
                           response=task["response_artifact_id"], attempt=task["selected_attempt_id"],
                           kind=ref["kind"] if ref else task["state"]))
    entry = dict(pair=pair, slot=slot, source=source, failed_first=missing)
    if any(s["last"] != "ok" for s in source):
        return dict(**entry, status="incomplete", decisions=[], edges=[])

    def fetch(k, data, query):
        _, index, direction, pred = k.split("-")
        t = ex.tid(ident, slot, int(direction), pred)
        j = jobs[t]
        require(index == "0" and j["image_sha256"] == digest(data) and j["query"] == query, "wrong crop")
        if j["ref"]:
            return raw(old, j["ref"]["task"], data, query)
        return selected(new, t, data, query)

    result = dx.v03(ident, image, row["nodes"], fetch, pairs=[pair_nodes])
    pair_result, = result["pairs"]
    reduced = {**pair_result, "scores":[{k:small(s) for k,s in group.items()} for group in pair_result["scores"]]}
    if pair in row["subset"]:
        original = row["subset"][pair]
        for g, src in zip(reduced["scores"], original["scores"], strict=True):
            for k,v in g.items():
                v["key"] = src[k]["key"]
        require(reduced == original, "previous decision not reproduced")
    # The one-pair replay always gives slot zero. Expose the real trial slot instead.
    for direction, group in enumerate(reduced["scores"]):
        for kind, value in group.items():
            value["key"] = ex.tid(ident, slot, direction, kind)
    return dict(**entry, status="ok", edges=result["edges"], **reduced)


def predict(config, jobs, old, rows, new):
    require(config["work"] == digest(list(jobs.values())), "work drift")
    results = []
    for row, source in zip(rows, old.config["sources"], strict=True):
        picture = (ROOT/source["path"]).read_bytes()
        require(digest(picture) == row["source"], "image")
        pairs = [pair_result(row, picture, i, pair, jobs, old, new) for i,pair,_ in ex.split(row)]
        results.append(dict(id=row["id"], pairs=pairs))
    return results


def tables(rows, results, old, first, prior):
    gts, gt_sha = core.targets(SimpleNamespace(config=old.config))
    require(old.config["phase"] == "dev40" and gt_sha == prior["annotations_sha256"] and
            sha(core.ALIASES) == prior["aliases_sha256"], "wrong development annotation")
    counts, reasons = Counter(), Counter()
    output, detail = [], []
    for row, record, gt, earlier in zip(rows, results, gts, prior["v03"]["rows"], strict=True):
        require(record["id"] == row["id"] == gt["id"] == earlier["id"], "row mismatch")
        scope = set(row["rank"]["spatial"][:6])
        det = core.detect(gt, detector.all_nodes(row["nodes"]))
        candidates = scope & possible(det)
        decisions, emitted, failed = [], [], []
        for pair in record["pairs"]:
            if pair["status"] != "ok" or (first and pair["failed_first"]):
                failed.append(pair["pair"])
                continue
            emitted.extend(pair["edges"])
            reasons.update(r["reason"] for r in pair["decisions"])
            for choice in core.match(gt, det, pair["decisions"])[0]:
                decisions.append(choice["reason"])
                detail.append(dict(id=gt["id"], pair=pair["pair"], **details(pair, choice)))
        require(len(decisions) == len(candidates - set(failed)), "missing selected decision")
        result = assess_edges(gt, det, emitted)
        previous = set(row["subset"])
        shared = candidates & previous
        rules = {m: assess_edges(gt, det, [e for e in row["rules"][m]["edges"] if edge_key(e) in scope])
                 for m in ("V01","V02")}
        target_failure = bool(candidates & set(failed))
        output.append(dict(id=row["id"], group=gt["group"], previous=int(earlier["target_in_subset"]),
                           target=",".join(sorted(candidates)), common_target=int(bool(shared)),
                           incomplete_pairs=len(failed), target_failure=int(target_failure),
                           reason=",".join(decisions), V01=rules["V01"]["hit"], V02=rules["V02"]["hit"],
                           **result))
        counts.update(result)
        counts["target"] += int(bool(candidates))
        counts["shared_target"] += int(bool(shared))
        counts["target_incomplete"] += int(target_failure)
        counts["incomplete_pairs"] += len(failed)
        counts["incomplete_images"] += int(bool(failed))
        for m in rules:
            counts[m] += rules[m]["hit"]
    require((counts["target"], counts["shared_target"], counts["V01"], counts["V02"]) == (22,1,12,12),
            "wrong subset")
    return output, detail, dict(totals=counts, reasons=reasons, annotations=gt_sha)


def persist(name, data, save):
    path = REPORT/name
    if save and not path.exists():
        REPORT.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    require(path.read_bytes() == data, "changed output " + name)
    return digest(data)


def run(save):
    cfg, jobs, _, original, rows = ex.preflight()
    new = snapshot(ex.DEST, cfg, jobs)
    results = predict(cfg, jobs, original, rows, new)
    data = gzip.compress(b"".join(packed(r)+b"\n" for r in results), mtime=0)
    proof = persist("predictions.jsonl.gz", data, save)
    # No selected reference, target status or positive edge enters the ranker or predictor.
    require(sha(REFERENCE) == read(OUT/"assessment.json")["reference"], "prior changed")
    prior = read(REFERENCE)
    report = dict(program=sha(Path(__file__)), config=digest(cfg), predictions=proof,
                  costs_new_only=new.cost(new.tasks), external=cfg["prior"]+cfg["other_prior"],
                  evaluation=sha(Path(__file__).with_name("score.py")), prior=sha(REFERENCE))
    for label in ("first", "selected"):
        output, detail, metrics = tables(rows, results, original, label=="first", prior)
        metrics["images"] = persist(label+".tsv", tsv(output), save)
        metrics["details"] = persist(label+".jsonl", b"".join(packed(r)+b"\n" for r in detail), save)
        report[label] = metrics
        print(label, dict(metrics["totals"]))
    print("spatial-v1", persist("summary.json", packed(report)+b"\n", save))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    run(p.parse_args().save)
