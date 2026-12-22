"""Test when the correct box can actually be selected after reducing R5 vocabulary."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import re

import query_budget as q
from proposal_check import ARCHIVE, FRAME_IDS, evaluate, metric, publish, require, s, snapshot, tsv
from grouping import arrange

OUT = ARCHIVE / "selection"
PRIOR = ARCHIVE.parent / "grouping" / "reports"
# R5 has only unknown kinds. These are the holder words in stage_audit.parent_context,
# which also imports the full raw-data replay stack. Compare every original group below.
HOLDERS = frozenset("box drawer compartment container bin tray basket cabinet room table desk crate shelf rack case".split())


def holder(n):
    return bool(HOLDERS.intersection(re.findall("[a-z]+", n["label"].casefold())))


def reference(model, depth):
    if (model, depth) == ("G", 2):
        return None
    block = f"{model}-t1-d{depth}"
    path = PRIOR / block
    proof = s.read(path/"proof.json")
    require(proof["block"] == block, "wrong grouping evidence")
    layouts, cases = {}, {}
    for name, target in [("groups", layouts), ("cases", cases)]:
        file = path/(name+".jsonl.gz")
        require(s.sha(file) == proof["hashes"][file.name], "changed groups file")
        with gzip.open(file) as source:
            for row in map(json.loads, source):
                if (row["run"] != f"scope-grid-{block}-b20-v1" or row["mode"] != "r5"
                        or row.get("group", "item") != "item"):
                    continue
                key = row["image"], row["order"], row["extra"]
                if name == "cases":
                    key += row["child"],
                require(key not in target, "duplicate saved case")
                target[key] = s.digest(row["groups"]) if name == "groups" else row
    require(len(layouts) == 60 and len(cases) == 200, "incomplete prior results")
    return layouts, cases


def indexes(groups):
    primary, slots = {}, []
    for number, (main, extra) in enumerate(groups):
        require(1 <= len(main) <= 12 and len(extra) <= 3 and
                len(set(main+extra)) == len(main)+len(extra), "bad group")
        for x in main:
            require(x not in primary, "duplicate subject")
            primary[x] = number
        slots.append(set(main+extra))
    require(all(slot <= primary.keys() for slot in slots), "unknown candidate")
    return primary, slots


def inspect(x, y, xs, ys, primary, slots):
    """The correct parent must be in a group whose primary set contains the child."""
    both = int(x is not None and y is not None)
    require(not both or (x != y and x in xs and y in ys), "inconsistent endpoints")
    number = primary.get(x)
    visible = int(both and y in slots[number])
    example = next(((a, min(others)) for a in sorted(xs) if (others := (slots[primary[a]] & ys) - {a})), None)
    require(not visible or example, "fixed assignment is also a possible witness")
    return dict(both=both, shown=visible, possible=int(bool(example)), child_id=x or "-", parent_id=y or "-",
                group=number if number is not None else "-", witness="/".join(example) if example else "-")


def alternatives(nodes, refs):
    labels = {n["id"]: metric.category(n) for n in nodes}
    boxes = {k: {n["id"] for n in nodes if metric.iou(n["bbox"], obj["bbox"]) >= .5}
             for k, obj in refs.items()}
    return dict(box=boxes, typed={k: {a for a in options if labels[a] == refs[k]["category"]}
                                 for k, options in boxes.items()})


def cross_check(old, key, digest, rows):
    layouts, cases = old
    require(layouts.pop(key) == digest, "original inputs disagree")
    for row in rows:
        ref = cases.pop(key + (row["child"],))
        ids = [row["typed_child_id"], row["typed_parent_id"]]
        require(ref["parent"] == row["parent"] and [u or "-" for u in ref["ids"]] == ids, "assignment drift")
        for field in ("typed", "box"):
            for before, after in (("_both", "_both"), ("", "_shown"), ("_any", "_possible")):
                require(ref["counts"][field+before] == row[field+after], "visibility drift")


def trial(nodes, truth, plan, prior):
    require(len(nodes) == plan["candidates"] and all(n["kind"] == "unknown" for n in nodes),
            "wrong selection or unexpected R5 kind")
    # No reference data is passed to the layout generator.
    variants = list(arrange.layouts(nodes, s, holder))
    require(len(variants) == 10, "missing layout")
    counts, assignments = evaluate(truth, dict(nodes=nodes, incomplete=[]))
    require(counts["item_box"] == plan["item_box"] and counts["item_typed"] == plan["item_typed"]
            and counts["item_typed_both"] == plan["item_parent"], "detection count drift")
    refs = truth["nodes"]
    all_ids = alternatives(nodes, refs)
    for order, extra, groups in variants:
        primary, slots = indexes(groups)
        require(len(primary) == len(nodes) and len(groups) == (len(nodes)+11)//12, "changed primary count")
        group_hash = s.digest(groups)
        header = dict(depth=plan["depth"], frame=plan["frame"], rule=plan["rule"], order=order, extra=extra)
        records = []
        for child in sorted(k for k, n in refs.items() if n["role"] == "item"):
            parent = refs[child]["parent"]
            require(parent and parent in refs, "missing reference parent")
            row = dict(**header, child=child, parent=parent, category=refs[child]["category"])
            for kind, ids in all_ids.items():
                values = inspect(assignments[child][kind], assignments[parent][kind],
                                 ids[child], ids[parent], primary, slots)
                row.update({kind+"_"+k: v for k, v in values.items()})
            records.append(row)
        if prior and plan["rule"] == "all":
            cross_check(prior, (plan["frame"], order, extra), group_hash, records)
        yield dict(**header, queries=plan["attempts"], nodes=len(primary), groups=len(groups),
                   helpers=sum(len(aux) for _, aux in groups), sha256=group_hash), records


def calculate(model, save):
    limits = q.calculate(model, 6)
    tables = {(a["depth"], a["frame"], a["rule"]): a for a in limits}
    require(len(tables) == len(limits) == 126, "missing budgets")
    inputs = snapshot(model, "r5", FRAME_IDS, False)
    prompts = {f: json.loads(gzip.decompress((ARCHIVE/f"{model}-words-{f}.json.gz").read_bytes()))
               for f in FRAME_IDS}
    groups, details, totals = [], [], []
    for depth in range(3):
        prior = reference(model, depth)
        for rule in q.MODES:
            summary = {}
            for frame, data in inputs.items():
                prompt = prompts[frame][depth]["record"]["result"]
                names = prompt["names"]
                selected = {names[i] for i in q.choose(names, rule)}
                nodes = [n for n in data["runs"][depth]["record"]["result"]["nodes"] if n["label"] in selected]
                plan = tables[depth, frame, rule]
                for entry, rows in trial(nodes, data["reference"], plan, prior):
                    groups.append(entry)
                    details.extend(rows)
                    key = entry["order"], entry["extra"]
                    bucket = summary.setdefault(key, Counter())
                    bucket.update({k: entry[k] for k in ("queries", "nodes", "groups", "helpers")})
                    bucket["items"] += len(rows)
                    for row in rows:
                        bucket.update({k: v for k, v in row.items() if k.endswith(("_both", "_shown", "_possible"))})
            require(len(summary) == 10 and all(x["items"] == 20 for x in summary.values()), "unpaired items")
            for (order, extra), values in summary.items():
                totals.append(dict(depth=depth, rule=rule, order=order, extra=extra, **values))
        if prior:
            require(all(not x for x in prior), "unmatched original layout")
        print(model, depth, len(groups), "layouts", len(details), "items so far", flush=True)
    require((len(groups), len(details), len(totals)) == (1260, 4200, 210), "unexpected size")
    for key, rows in (("layouts", groups), ("items", details), ("summary", totals)):
        publish(OUT/(model+"-"+key+".tsv"), tsv(rows), save)
    return totals


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model", choices=["Q", "G"])
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    result = calculate(args.model, args.save)
    print("rule extra queries groups helpers typed_both typed_shown typed_possible")
    for item in result:
        if item["order"] == "registered" and item["depth"] == 2:
            print(*(item[k] for k in "rule extra queries groups helpers typed_both typed_shown typed_possible".split()))
