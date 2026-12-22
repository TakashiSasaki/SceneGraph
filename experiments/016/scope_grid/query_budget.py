"""Replay smaller vocabularies on the sealed R5 candidate pools. No model calls."""
import argparse
from collections import Counter
import gzip
import json
import math
import re

from proposal_check import (ARCHIVE, BY_ID, FRAME_IDS, compare, complete_rows,
                            evaluate, publish, require, s, snapshot, tsv)
from word_check import examine

MODES = ("all", "first16", "first32", "first64", "common", "common+16", "common+32")


def choose(names, rule):
    """Use only the generated order and the existing, question-independent R2 vocabulary."""
    require(rule in MODES and len(names) == len({v.casefold() for v in names}), "wrong mode or duplicate label")
    fixed = {v.strip().casefold() for line in s.base.VOCAB for v in line.split(".") if v.strip()}
    require(len(fixed) == 50, "unexpected common vocabulary")
    cap = {"first16":16, "first32":32, "first64":64, "common":0, "common+16":16,
           "common+32":32, "all":len(names)}[rule]
    return {i for i, v in enumerate(names) if i < cap or
            (rule.startswith("common") and v.casefold() in fixed)}


def identify(task, frame, words, depth):
    match = re.fullmatch(r"dino/(\d+)/(\d+)((?:\.[0-3])*)/"+re.escape(frame), task)
    require(match and len(match[3]) <= 2*depth, "unknown query "+task)
    zone, idx = int(match[1]), int(match[2])
    require(zone < len(words["rects"]) and idx < len(words["names"]), "out of range")
    rect = words["rects"][zone]
    for n in match[3].split(".")[1:]:
        rect = s.tiles(rect)[int(n)]
    return idx, rect, bool(match[3])


def ledger(model, depth, frames, prompts):
    """Check the selected attempt behind each DINO task. Freeze per-phrase sums, including splits."""
    run = f"scope-grid-{model}-t1-d{depth}-b20-v1"
    folder = BY_ID[run].folder
    tasks = {x["task_id"]: x for x in complete_rows(folder/"tasks.jsonl") if x["task_id"].startswith("dino/")
             and x["task_id"].rsplit("/", 1)[-1] in frames}
    ends = {x["attempt_id"]: x for x in complete_rows(folder/"attempts.jsonl")
            if x["event"]=="end" and x["task_id"] in tasks}
    result = {}
    for frame in frames:
        row = prompts[frame][depth]
        words = row["record"]["result"]
        bank = [[] for _ in words["names"]]
        expected = {f"dino/{i}/{k}/{frame}" for i in range(len(words["rects"])) for k in range(len(bank))}
        for tid, task in sorted(tasks.items()):
            if not tid.endswith("/"+frame):
                continue
            idx, rect, split = identify(tid, frame, words, depth)
            if not split:
                expected.remove(tid)
            last = ends[task["selected_attempt_id"]]
            require(task["state"]=="finished" and task["run_id"]==last["run_id"]==run
                    and task["config_sha256"]==row["config"] and last["task_id"]==tid
                    and task["request_sha256"]==last["request_sha256"] and last["outcome"]==task["outcome"]
                    and task["meta"]["query"]==words["names"][idx]+"." and task["meta"]["rect"]==rect
                    and math.isfinite(last["duration_s"]) and last["duration_s"]>=0, "inconsistent task")
            bank[idx].append([tid, last["attempt_id"], last["outcome"], last["duration_s"]])
        require(not expected, "initial queries missing")
        result[frame] = dict(vocabulary=row["output"], queries=[
            dict(count=len(values), errors=sum(r[2]!="ok" for r in values),
                 elapsed_us=round(math.fsum(r[3] for r in values)*1e6), selected=s.digest(values))
            for values in bank])
    return result


def check_origins(frame, depth, words, pool):
    # Suppression in recognition.merge is per casefolded label without a pool limit.
    # Reconstruct only subsets of complete label groups; keep original IDs and ordering.
    names = words["names"]
    for n in pool["nodes"]:
        idx, _, _ = identify(n["origin"], frame, words, depth)
        require(names[idx] == n["label"], "wrong query for stored box")
    require(len(pool["trace"]) == pool["pre_merge"] and
            [t["new_id"] for t in pool["trace"] if t["kept"]] == [n["id"] for n in pool["nodes"]],
            "inconsistent suppression trace")


def replay(frame, depth, prompt, summary, ref, pool):
    words = prompt["record"]["result"]
    names = words["names"]
    measured = summary["queries"]
    require(summary["vocabulary"] == prompt["output"] and len(names)==len(measured)
            and all(v["count"]>=len(words["rects"]) and 0<=v["errors"]<=v["count"]
                    and v["elapsed_us"]>=0 and re.fullmatch("[0-9a-f]{64}", v["selected"]) for v in measured),
            "inconsistent ledger summary")
    check_origins(frame, depth, words, pool)
    rows = []
    for rule in MODES:
        selected = choose(names, rule)
        labels = {names[i] for i in selected}
        nodes = [n for n in pool["nodes"] if n["label"] in labels]
        counts, matches = evaluate(ref, dict(nodes=nodes, incomplete=[]))
        keys = {k for k,v in ref["nodes"].items() if v["role"] == "item"}
        typed = {k for k in keys if matches[k]["typed"]}
        parents = {k for k in keys if matches[k].get("typed_both")}
        if rule=="all":
            full = typed
            original = matches
            require(nodes==pool["nodes"], "changed full pool")
        drift = {}
        for k in ("box", "typed"):
            before = {i for i,o in original.items() if o[k]}
            after = {i for i,o in matches.items() if o[k]}
            drift["lost_"+k] = ",".join(sorted(before - after)) or "-"
            drift["gained_"+k] = ",".join(sorted(after - before)) or "-"
            drift["new_"+k+"_id"] = sum(original[i][k] != matches[i][k] for i in before & after)
        def total(key):
            return sum(measured[k][key] for k in selected)
        rows.append(dict(frame=frame, depth=depth, rule=rule, names=len(labels),
                         initial=len(labels)*len(words["rects"]), attempts=total("count"),
                         errors=total("errors"), elapsed_us=total("elapsed_us"),
                         candidates=len(nodes), visible=counts["visible"], box=counts["box"],
                         typed=counts["typed"], items=len(keys), item_box=counts["item_box"],
                         item_typed=len(typed), item_parent=len(parents),
                         lost=",".join(sorted(full-typed)) or "-", gained=",".join(sorted(typed-full)) or "-",
                         ids=",".join(sorted(typed)) or "-", with_parent=",".join(sorted(parents)) or "-", **drift))
    return rows


def calculate(model, count, export=False):
    frames = FRAME_IDS[:count]
    examine(model, count)
    pools = snapshot(model, "r5", frames, False)
    checks = {(x["frame"],x["depth"]):x for x in compare(model,"r5",pools)}
    prompts = {f:json.loads(gzip.decompress((ARCHIVE/f"{model}-words-{f}.json.gz").read_bytes())) for f in frames}
    if export:
        logs = [ledger(model, d, frames, prompts) for d in range(3)]
    rows = []
    for frame in frames:
        path = ARCHIVE/f"{model}-budget-{frame}.json.gz"
        if export:
            data = s.packed([entry[frame] for entry in logs])
            if not path.exists():
                with path.open("xb") as out:
                    out.write(gzip.compress(data, mtime=0))
            require(gzip.decompress(path.read_bytes())==data, "time or selected query changed")
        summaries = json.loads(gzip.decompress(path.read_bytes()))
        require(len(summaries)==3, "missing depth")
        table = []
        for d, summary in enumerate(summaries):
            sample = pools[frame]
            values = replay(frame, d, prompts[frame][d], summary, sample["reference"],
                            sample["runs"][d]["record"]["result"])
            prior = checks[frame,d]
            require(all(values[0][key] == prior[key] for key in
                        ("candidates","box","typed","items","item_box","item_typed"))
                    and values[0]["item_parent"]==prior["item_typed_both"], "reference differs")
            table.extend(values)
        publish(ARCHIVE/f"{model}-limits-{frame}.tsv", tsv(table), export)
        rows.extend(table)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=["Q","G"])
    parser.add_argument("frames", type=int, choices=range(1,7))
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    values = calculate(args.model, args.frames, args.export)
    fields = "initial attempts errors elapsed_us candidates box typed item_box item_typed item_parent".split()
    print("depth rule", *fields)
    for depth in range(3):
        for rule in MODES:
            total = Counter()
            for v in values:
                if v["depth"]==depth and v["rule"]==rule:
                    total.update({k:v[k] for k in fields})
            print(depth,rule,*(total[k] for k in fields))


if __name__=="__main__":
    main()
