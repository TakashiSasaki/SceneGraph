"""Inspect the declared input graph behind each selected 015 result. Standard library only."""
from collections import Counter, defaultdict, namedtuple
import csv
import gzip
from pathlib import Path

from condition_proof import check
from trace_capture import FIELDS, FIXTURE

Step = namedtuple("Step", FIELDS)
MODELS = ("Q", "G", "D")
SUM = ("qwen", "gemma", "dino", "calls", "non_ok", "with_crop",
       "reused", "external", "upstream", "unavailable", "call_us", "generated", "missing_usage")
KINDS = (*MODELS, "compute", "reuse", "external", "upstream")


def dependencies(s):
    return s.parents + ((s.alias,) if s.alias else ())


def load(path=FIXTURE):
    data, index, seen, events = {}, {}, set(), set()
    with gzip.open(path, "rt", encoding="utf8", newline="") as f:
        csv_rows = csv.reader(f, delimiter="\t")
        check(tuple(next(csv_rows)) == FIELDS, "step columns")
        for number, row in enumerate(csv_rows, 1):
            s = Step(*row)
            check(int(s.step) == number and s.kind in KINDS, "step " + s.step)
            s = s._replace(step=number, parents=tuple(map(int, s.parents.split())),
                           alias=int(s.alias or 0), us=int(s.us or 0))
            key = (s.run, s.task_id)
            event = (s.run, s.event)
            check(key not in index and event not in events, "duplicate task " + s.task_id)
            index[key] = number
            events.add(event)
            check(all(0 < k < number and data[k].image_id == s.image_id for k in dependencies(s)),
                  "cycle, forward link or other image " + s.task_id)
            check((s.kind in MODELS) == bool(s.raw_zip) and (s.kind in ("reuse","external")) == bool(s.alias)
                  and (s.kind != "upstream") == bool(s.attempt) and s.us >= 0, "step inputs " + s.task_id)
            if s.kind == "reuse":
                check(s.attempt == data[s.alias].attempt and s.outcome == data[s.alias].outcome,
                      "reuse " + s.task_id)
            elif s.attempt:
                check(s.attempt not in seen, "attempt reused as physical work " + s.attempt)
                seen.add(s.attempt)
            data[number] = s
    return data, index


def selected(x, steps, index):
    if x["source"] == "excluded":
        return ()
    root = Path(x["output_path"].split("/raw/")[0]) if x["attempt"] else Path(x["output_path"]).parent
    name, task = root.name, x["task_id"]
    if x["source"] == "report":
        ids = tuple(index[name, task.replace("*", str(i))] for i in range(10))
        check(all(steps[k].kind == "D" for k in ids), "blank control")
    else:
        step = steps[index[name, task]]
        check((step.event, step.attempt) == (x["event"], x["attempt"]), "wrong root " + task)
        if x["attempt"]:
            check(step.outcome == x["outcome"] and step.record_zip == x["package"] and
                  (step.raw_zip or "-") == x["raw_package"] and
                  step.us == round(float(x["duration_s"])*1_000_000), "wrong output " + task)
        ids = (step.step,)
    check(all(steps[k].image_id == x["image_id"] for k in ids), x["key"])
    return ids


def closure(ids, steps):
    found, todo = set(), list(ids)
    while todo:
        i = todo.pop()
        if i not in found:
            found.add(i)
            todo.extend(dependencies(steps[i]))
    return found


def count(numbers, steps):
    kinds = Counter()
    non_ok = crops = us = tokens = unknown = unavailable = 0
    names, crop_names = set(), set()
    calls = []
    for i in numbers:
        s = steps[i]
        kinds[s.kind] += 1
        if s.record_zip:
            names.add(s.record_zip)
        unavailable += len(s.unavailable.split())
        if s.kind in MODELS:
            calls.append(i)
            names.add(s.raw_zip)
            non_ok += s.outcome != "ok"
            us += s.us
            if s.kind != "D":
                unknown += not s.generated
                tokens += int(s.generated or 0)
            if s.crop_zip:
                crops += 1
                crop_names.add(s.crop_zip)
    stats = dict(qwen=kinds["Q"], gemma=kinds["G"], dino=kinds["D"], calls=len(calls),
                 non_ok=non_ok, with_crop=crops, reused=kinds["reuse"], external=kinds["external"],
                 upstream=kinds["upstream"], unavailable=unavailable, call_us=us,
                 generated=tokens, missing_usage=unknown)
    return stats, calls, names, crop_names


def compare(a, b, steps):
    """Compare only explicitly selected, common images. Count an attempt once per side."""
    def by_image(xs):
        return {r["image_id"]:r for r in xs if r["source"] != "excluded"}
    left, right = by_image(a), by_image(b)
    same = set(left) & set(right)
    def side(rows):
        return {i for id_ in same for i in map(int, rows[id_]["call_steps"].split())}
    l, r = side(left), side(right)
    out = dict(images=len(same), left_excluded=len(left)-len(same), right_excluded=len(right)-len(same))
    for k, ids in (("left", l), ("right", r), ("both", l & r), ("left_only", l-r), ("right_only", r-l)):
        s, *_ = count(ids, steps)
        out[k] = {name:s[name] for name in ("qwen", "gemma", "dino", "calls", "non_ok", "with_crop", "call_us")}
    return out


PAIRS = [
    ("test/A-OQ-FQ", "test/A-OQD-FQ", "QwenにDINOの候補を追加し、画像全体で判定"),
    ("test/A-OQ-PQ", "test/A-OQD-PQ", "QwenにDINOの候補を追加し、ペアで判定"),
    ("test/A-OG-PG", "test/A-OGD-PG", "GemmaにDINOの候補を追加し、ペアで判定"),
    ("test/A-OQD-PQ", "test/H02-Q-P@Q", "同じ結果を別の条件として採点"),
    ("test/A-OQ-PQ", "test/H05-Q-D-static", "追加試験で元の応答をどこまで再利用したか"),
    ("dev8/D07-D-full-tiles", "dev8/D07-D-tiles", "同じDINO検出を別の範囲で集計"),
]


def attach(trials, packages, scores, blobs):
    import graph_index
    scored = {(r["archive_key"],r["image_id"]):r for r in scores if r["series"] == "015"}
    check(len(scored) == 3924, "core image scores")
    steps, index = load()
    used, frequency = set(), Counter()
    groups, traces = defaultdict(list), {}
    for x in trials:
        ids = selected(x, steps, index)
        used_ids = closure(ids, steps)
        stats, calls, names, crops = count(used_ids, steps)
        used.update(used_ids)
        names.update(x["packages"].split())
        trace = " ".join(map(str, sorted(calls)))
        frequency.update(calls)
        check((names | crops) <= packages, "missing package " + x["key"])
        x.update(roots=" ".join(map(str, ids)), steps=len(used_ids), **stats,
                 dependencies=" ".join(sorted(names)), crop_packages=" ".join(sorted(crops)),
                 call_steps=trace)
        target = scored.pop((x["key"], x["image_id"]), {})
        x.update(target_hit=target.get("hit", ""), endpoints=target.get("both", ""),
                 target_reason=target.get("reason", ""))
        groups[x["key"]].append(x)
    check(not scored, "unmatched 015 target")
    check(used == steps.keys(), "unreachable steps")
    for key, rows in groups.items():
        ids = [k for x in rows for k in map(int, x["call_steps"].split())]
        check(len(ids) == len(set(ids)), "same inference in two images of one condition " + key)
        for x in rows:
            x["shared_calls"] = sum(frequency[i] > 1 for i in map(int, x["call_steps"].split()))
        sums = {k:sum(x[k] for x in rows) for k in (*SUM, "shared_calls")}
        extras = {k:" ".join(sorted({p for r in rows for p in r[k].split()}))
                  for k in ("dependencies", "crop_packages")}
        traces[key] = dict(key=key, images=len(rows), selected=sum(bool(x["roots"]) for x in rows),
                           usable=sum(x["usable"] for x in rows), **extras, **sums)
    unique, *_ = count(used, steps)
    pairs = [dict(left=l, right=r, question=q, stats=compare(groups[l], groups[r], steps))
             for l, r, q in PAIRS]
    check(all(p["stats"]["images"] for p in pairs), "no common images")
    totals = dict(steps=len(steps), references=frequency.total(),
                  shared=sum(n > 1 for n in frequency.values()), unique=unique, pairs=pairs)
    return dict(inferences=list(traces.values()), dependency_summary=totals,
                **graph_index.collect(trials, steps, index, blobs))
