"""Explain invalid TUM graphs separately from output limits and rejected relations."""
import argparse
from collections import Counter
import json

import tum_pairs as pairs
from tum_pairs import check, replay, td, tsv, unique, write_or_verify


def classify(task, text):
    result = task["outcome"]
    check((result == "truncated") == (task["finish"] == "length"), "length and outcome differ")
    counts = dict(labels=0, blank=0, duplicate_ids=0, bad_kinds=0, boxes=0,
                  relations=0, self_edges=0, dangling=0, other=0, adopted=0)
    if result == "truncated":
        return dict(category="cut", **counts)
    check(result in ("invalid", "ok") and task["finish"] == "stop", "unexpected graph status")
    try:
        data = json.loads(text)
        nodes = data["nodes"]
        keys = [n["id"] for n in nodes]
        counts["blank"] = sum(not n["label"].strip() for n in nodes)
        counts["duplicate_ids"] = len(keys) - len(set(keys))
        counts["bad_kinds"] = sum(n["kind"] not in replay.r.KINDS for n in nodes)
        counts["labels"] = len(nodes)
        for n in nodes:
            b = n["bbox"]
            if (n["id"] not in replay.r.NAMES or len(b) != 4 or
                    not all(type(v) is int and 0 <= v <= 1000 for v in b)
                    or b[0] >= b[2] or b[1] >= b[3]):
                counts["boxes"] += 1
    except (ValueError, KeyError, TypeError, AttributeError):
        check(result == "invalid", "malformed graph accepted")
        return dict(category="invalid_structure", **counts)
    check(all(counts[k] == task[k] for k in ("labels","blank","duplicate_ids")),
          "independent parser disagrees on labels or identifiers")
    if result == "invalid":
        if counts["blank"]:
            bad = "all_blank" if counts["blank"] == len(nodes) else "some_blank"
        elif counts["duplicate_ids"]:
            bad = "duplicate"
        elif counts["bad_kinds"]:
            bad = "kind"
        elif counts["boxes"]:
            bad = "box"
        else:
            bad = "other"
        return dict(category="invalid_"+bad, **counts)
    check(not any(counts[k] for k in ("blank", "duplicate_ids", "bad_kinds", "boxes")),
          "defective nodes unexpectedly accepted")
    decoded = replay.r.decode(task["condition"][-1], data)
    check((len(nodes), len(decoded["edges"]), len(decoded["issues"])) ==
          (task["nodes"], task["edges"], task["issues"]), "parser count mismatch")
    counts["relations"] = len(data["edges"])
    counts["adopted"] = len(decoded["edges"])
    for e in decoded["issues"]:
        a, b = e["subject_id"], e["object_id"]
        reason = "self_edges" if a == b else "dangling" if a not in keys or b not in keys else "other"
        counts[reason] += 1
    check(counts["relations"] == sum(counts[k] for k in ("adopted", "self_edges", "dangling", "other")),
          "not all relations accounted for")
    category = "edges" if counts["adopted"] else "nodes" if nodes else "empty"
    return dict(category=category, **counts)


def aggregate(records):
    n = Counter(r["category"] for r in records)
    bad = [r for r in records if r["outcome"] == "invalid"]
    good = [r for r in records if r["outcome"] == "ok"]
    check(len(records) == n["cut"]+len(bad)+len(good)
          and len(good) == n["empty"]+n["nodes"]+n["edges"], "wrong denominators")
    blanks = n["invalid_all_blank"] + n["invalid_some_blank"]
    check(blanks == sum(r["blank"] > 0 for r in bad if r["category"] != "invalid_structure"),
          "blank count mismatch")
    flags = {k:sum(r[k] > 0 for r in bad) for k in ("duplicate_ids", "bad_kinds", "boxes")}
    totals = {k:sum(r[k] for r in good) for k in ("relations", "self_edges", "dangling", "other", "adopted")}
    return dict(calls=len(records), cut=n["cut"], invalid=len(bad), invalid_all_blank=n["invalid_all_blank"],
                invalid_some_blank=n["invalid_some_blank"], invalid_rest=len(bad)-blanks,
                **flags, ok=len(good), empty=n["empty"], nodes_only=n["nodes"], with_edges=n["edges"], **totals)


def audit(through):
    items, pin, _ = td.inputs()
    dest = pairs.destination(through)
    calls = unique((r for r in td.rows(dest/"calls.tsv.gz") if r["output"] == "graph"), "attempt")
    frames = unique(pairs.gl.read_table(dest/"frames.tsv"), "frame")
    out = []
    for _, tasks, raw, _ in pairs.read_group(through, items, pin):
        for task, rec in zip(tasks, raw, strict=True):
            if not task["condition"].startswith("R1-"):
                continue
            obs = calls.pop((task["attempt"],))
            frame = frames[obs["frame"],]
            check(frame[obs["model"]+"_attempt"] == obs["attempt"] == rec["attempt"]
                  and obs["task"] == rec["task"] == task["task"]
                  and obs["response"] == task["response"] and obs["outcome"] == task["outcome"]
                  and frame["image"] == obs["source"] == rec["request"]["image_sha256"], "different graph")
            text = json.loads(rec["raw"])["choices"][0]["message"]["content"]
            out.append(dict(condition=obs["condition"], clip=obs["clip"], frame=obs["frame"],
                            pilot=int(frame["pilot"]), attempt=obs["attempt"], boundary=obs["boundary"],
                            outcome=obs["outcome"], **classify(task,text)))
    check(not calls and len(out) == 2*len(frames), "incomplete frame pairs")
    summary = []
    for clip in ["all"]+list(dict.fromkeys(r["clip"] for r in frames.values())):
        for sample in ("all", "new", "pilot"):
            for model in pairs.MODELS:
                key = "R1-"+model
                group = [r for r in out if r["condition"] == key and (clip == "all" or clip == r["clip"])
                         and (sample == "all" or (sample == "pilot") == bool(r["pilot"]))]
                if group:
                    summary.append(dict(clip=clip, sample=sample, condition=key, **aggregate(group)))
    return dest, {"validity.tsv":tsv(summary), "graph-checks.tsv.gz":tsv(out)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--through", type=int, choices=range(1, 7))
    group.add_argument("--pilot", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    dest, files = audit(args.through)
    write_or_verify(dest, files, args.write)


if __name__ == "__main__":
    main()
