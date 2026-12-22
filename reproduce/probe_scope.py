"""Re-rank the frozen one-Hz lists by clip. Uses only the public 016-retrieval bundle."""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from itertools import product
import io
import json
import math
from pathlib import Path

from restore import ROOT, require, sha

BASE = ROOT / "experiments/016/independent_media"
PROBES = BASE / "probes"
RUN = BASE / "probe_eval/runs/video-search-long-v1"
OUT = ROOT / "reproduce/cases/probes"
SEAL = "0fa896516d644187178e73779c874fe9fbf3f6f9ed9be29b70f85004738b9253"
REG = "cc7006a5abb619e65fdc1a6457cd7295a6d909f2c2383c286e359323a1cf64c5"
SCORES = "82b6b088bcb48b2f01f982f19faf24a8c1b5bb3f49a2bc7c0bee292d3d02fa1f"
FORMS = ("text", "paraphrase")
METHODS = ("siglip_ja", "siglip_en", "Q-literal", "G-literal", "Q-visual", "G-visual")
MODES = ("all", "gap", "first", "distinct", "given")
K = (1, 3, 10)


def rows(path):
    with path.open("rb") as f:
        for line in f:
            yield json.loads(line)


def checked(path, digest):
    require(sha(path) == digest, "different source " + str(path))
    return json.loads(path.read_bytes())


def validate_order(order, scores, frames):
    require(len(order) == len(scores), "score count")
    if not order:
        return
    require(len(order) == len(frames) and all(type(i) is int for i in order)
            and set(order) == set(range(len(frames))), "incomplete frame order")
    require(all(math.isfinite(x) for x in scores), "invalid score")
    require(all(a > b or (a == b and frames[i]["key"] < frames[j]["key"])
                for a,b,i,j in zip(scores,scores[1:],order,order[1:])), "different tie order")


def choose(frames, order, mode, given=None):
    """Only the diagnostic with a supplied clip can see that clip's ID."""
    require(mode in MODES and (mode == "given") == (given is not None), "wrong input for mode")
    chosen = []
    times = defaultdict(list)
    for idx in order:
        f = frames[idx]
        clip, ms = f["clip_id"], f["t_ms"]
        if mode == "given" and clip != given:
            continue
        if mode == "first" and clip != frames[order[0]]["clip_id"]:
            continue
        if mode == "distinct" and clip in times:
            continue
        if mode == "gap" and any(abs(ms - t) <= 3000 for t in times[clip]):
            continue
        chosen.append(idx)
        times[clip].append(ms)
        if len(chosen) == max(K):
            break
    return chosen


def nearest_rank(frames, order, ref, margin):
    for n, i in enumerate(order, 1):
        f = frames[i]
        if f["clip_id"] == ref["clip_id"] and abs(f["t_ms"] - ref["t_ms"]) <= margin:
            return n
    return None


def ahead(frames, order, ref):
    rank = nearest_rank(frames, order, ref, 1000)
    if not rank:
        require(not order, "missing near frame")
        return None, None, None
    same = sum(frames[i]["clip_id"] == ref["clip_id"] for i in order[:rank-1])
    return rank, same, rank-1-same


def compare(frames, line, ref, previous):
    order = line["order"]
    validate_order(order, line["scores"], frames)
    rank, same, other = ahead(frames, order, ref)
    require(previous["clip"] == ref["clip_id"] and previous["target"] == ref["t_ms"]
            and previous["rank"] == rank and previous["missing"] == (not order), "reference mismatch")
    base = None
    for mode in MODES:
        top = choose(frames, order, mode, ref["clip_id"] if mode == "given" else None)
        pref = dict(query_id=line["query_id"], form=line["form"], method=line["method"], mode=mode,
                    clip=ref["clip_id"], ms=ref["t_ms"], missing=int(not order),
                    rank_1s=rank, same_before=same, other_before=other)
        result = {}
        for margin in (1000,3000):
            first = nearest_rank(frames, top, ref, margin)
            for k in K:
                hit = int(first is not None and first <= k)
                result[f"s{margin//1000}_at_{k}"] = hit
                if mode in ("all", "gap"):
                    gap = 0 if mode == "all" else 3000
                    require(top == previous["top"][str(gap)] and
                            hit == previous["flags"][f"thin{gap}/within{margin}@{k}"], "old score mismatch")
                if mode == "given" and margin == 1000:
                    require(hit == (same is not None and same < k), "within-clip rank mismatch")
        if mode == "all":
            base = result
        for sec in (1, 3):
            key = f"s{sec}_at_3"
            result[f"s{sec}_change"] = result[key] - base[key]
        yield dict(**pref, **result, indices=",".join(map(str,top)),
                   times=",".join(frames[i]["clip_id"] + "@" + str(frames[i]["t_ms"]) for i in top),
                   shown=len(top))


def source():
    reg = checked(PROBES / "registration.json", REG)
    for name in ("candidates.jsonl", "queries.jsonl"):
        require(sha(PROBES/name) == reg["files"][name], "changed " + name)
    items = list(rows(PROBES / "candidates.jsonl"))
    refs = {r["query_id"]:r for r in items}
    require(len(items) == len(refs) == 36 and set(refs) == {q["query_id"] for q in rows(PROBES/"queries.jsonl")}
            and all(r["human_judgement"] is None for r in items), "unmatched references")
    seal = checked(RUN / "complete.json", SEAL)
    spec = checked(RUN / "spec.json", seal["spec.json"])
    frames = checked(RUN / "frames.json", seal["frames.json"])
    require(len(frames) == len({x["key"] for x in frames}) == 3089 and
            len({x["clip_id"] for x in frames}) == 11 and spec["translation"] == "translation-rank-long-v1",
            "different video index")
    require(sha(RUN/"rankings.jsonl") == seal["rankings.jsonl"], "ranking changed")
    saved = checked(RUN / "scores.json", SCORES)
    scores = {(r["query_id"],r["form"],r["method"]):r for records in saved.values() for r in records}
    todo = set(product(refs, FORMS, METHODS))
    require(set(scores) == todo and sum(map(len,saved.values())) == len(todo), "unmatched scores")
    for line in rows(RUN / "rankings.jsonl"):
        key = line["query_id"],line["form"],line["method"]
        require(key in todo, "duplicate or unexpected ranking")
        todo.remove(key)
        yield from compare(frames, line, refs[key[0]], scores[key])
    require(not todo, "missing rankings")


def summary(trials):
    groups = defaultdict(list)
    for row in trials:
        groups[row["form"],row["method"],row["mode"]].append(row)
    require(set(groups) == set(product(FORMS,METHODS,MODES)), "missing group")
    for (form,method,mode), block in sorted(groups.items()):
        require(len(block) == len({r["query_id"] for r in block}) == 36, "missing question")
        counts = dict(form=form, method=method, mode=mode, n=len(block),
                      missing=sum(r["missing"] for r in block))
        for sec in (1,3):
            for k in K:
                field = f"s{sec}_at_{k}"
                counts[field] = sum(r[field] for r in block)
            for direction,gain in (("gain",1),("loss",-1)):
                counts[f"s{sec}_{direction}"] = sum(r[f"s{sec}_change"] == gain for r in block)
        yield counts


def table(path, records, save):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(records[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    data = out.getvalue().encode("utf8")
    if save and not path.exists():
        with path.open("xb") as dest:
            dest.write(data)
    require(path.read_bytes() == data, "table differs " + str(path))
    print(path.name, len(records), sha(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="write absent comparison tables")
    args = parser.parse_args()
    trials = list(source())
    totals = list(summary(trials))
    table(OUT/"trials.tsv", trials, args.save)
    table(OUT/"summary.tsv", totals, args.save)


if __name__ == "__main__":
    main()
