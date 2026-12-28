"""Explore number and box progressions in existing responses, including controls.

Use only completed objects to decide whether preserving this prefix can yield
nodes accepted by the original decoder. Never modify the raw text or predictions.
"""
import argparse
from collections import defaultdict
import gzip
import json
import re

import direct_stops as ds
from direct_stops import DEST, audit, check, di, gl, td, tsv, unique, write_or_verify

STRING = re.compile(r'(?<!\\)"(label|color|text)"\s*:\s*"((?:[^"\\]|\\.)*)')
NAMES = {f"n{i}" for i in range(1,97)}
KINDS = {"area", "furniture", "container", "item", "unknown"}


def consecutive(text):
    """Increasing integers with one fixed separator or two alternating separators.

    Reject long integers, long gaps and backslashes, including escaped text.
    Report at least 32 numbers or none. Count only complete digit groups as seen.
    """
    numbers = list(re.finditer(r"[0-9]+", text))
    values = [int(m[0]) if len(m[0]) <= 9 else -1 for m in numbers]
    start, gaps = 0, [""]
    best = (0, 0, 0)
    for i in range(1,len(numbers)):
        gap = text[numbers[i-1].end():numbers[i].start()]
        gaps.append(gap)
        if (values[i-1] < 0 or values[i] != values[i-1]+1 or not 1 <= len(gap) <= 16
                or "\\" in gap):
            start = i
        elif i-start >= 3 and gap != gaps[i-2]:
            start = i-2
        if i-start+1 >= 32 and i-start+1 > best[0]:
            best = i-start+1, values[start], values[i]
    return best


def numeric(text, graph):
    if not graph:
        items = [("caption", text)]
    else:
        # The final string can be unterminated. Never combine IDs, boxes or multiple fields.
        items = [(m[1], m[2]) for m in STRING.finditer(text)]
    n, lo, hi, field = max(((*consecutive(value), field) for field, value in items),
                           default=(0, 0, 0, "-"))
    return dict(counter=n, first_number=lo if n else "-", last_number=hi if n else "-",
                field=field if n else "-")


def translation(boxes):
    """Maximum length of a sequence of boxes with the same nonzero change in all four coordinates combined."""
    best = run = 0
    previous = None
    for a,b in zip(boxes,boxes[1:]):
        step = tuple(y-x for x,y in zip(a,b,strict=True))
        if not any(step):
            run = 0
        else:
            run = run+1 if previous == step else 2
        previous = step
        best = max(run,best)
    return best


def structure(nodes, edges, model, validate=False):
    parents = defaultdict(set)
    for edge in edges:
        parents[edge["subject_id"]].add(edge["object_id"])
    boxes = [n["bbox"] for n in nodes]
    keys = [n["id"] for n in nodes]
    check(all(len(b)==4 and all(type(v) is int for v in b) for b in boxes), "not four integers")
    bounds = sum(min(b)<0 or max(b)>1000 for b in boxes)
    flat = sum(b[0]>=b[2] or b[1]>=b[3] for b in boxes)
    blank = sum(not n["label"].strip() for n in nodes)
    other = len(keys)-len(set(keys)) + sum(n["id"] not in NAMES or n["kind"] not in KINDS for n in nodes)
    blocked = int(bool(bounds or flat or blank or other))
    if validate:
        import replay_recognition
        rr = replay_recognition.r
        check(set(rr.KINDS)==KINDS and set(rr.NAMES)==NAMES, "different decoder schema")
        try:
            rr.decode(model, dict(nodes=nodes,edges=[]))
        except ValueError:
            check(blocked, "decoder rejects seemingly usable completed nodes")
        else:
            check(not blocked, "decoder accepts a supposedly unusable prefix")
    return dict(translation=translation(boxes), outside=bounds, degenerate=flat,
                blank=blank, duplicate_or_bad=other, prefix_blocked=blocked,
                max_coord=max((max(b) for b in boxes),default="-"),
                multi_parent=sum(len(v)>1 for v in parents.values()),
                endpoints=len(set(parents).union(*parents.values())))


def examine(row, text, validate=False):
    check(audit.digest(text.encode()) == row["body"], "different text")
    graph = row["output"] == "graph"
    items = list(gl.complete_objects(text)) if graph else []
    nodes = [obj for k,obj in items if k == "nodes"]
    edges = [obj for k,obj in items if k == "edges"]
    check(len(nodes)==int(row["complete_nodes"]) and len(edges)==int(row["complete_edges"]), "changed parsing")
    data = structure(nodes, edges, row["model"], validate and graph)
    check(row["outcome"] != "ok" or not data["prefix_blocked"], "bad completed node was accepted")
    counts = numeric(text, graph)
    return dict(condition=row["condition"], outcome=row["outcome"], marked=int(row["marked"]),
                task=row["task"], run=row["run"], attempt=row["attempt"], **counts, **data,
                complete_nodes=len(nodes), complete_edges=len(edges),
                repeated_nodes=len(nodes)-int(row["node_distinct"]),
                self_edges=int(row["self_edges"]), repeated_edges=len(edges)-int(row["distinct_edges"]))


def scan(validate):
    calls = [r for r in td.rows(DEST/"calls.tsv.gz") if r["first"]=="1"]
    by_id = unique(calls, "attempt")
    check(len(by_id) == 3020, "expected 755 images in four conditions")
    selected = defaultdict(dict)
    known = {(folder/"responses.jsonl.gz").resolve() for _,folder in di.evidence_files()}
    for row in calls:
        path = (audit.ROOT/row["raw_file"]).resolve()
        check(path in known, "unexpected source file")
        selected[path][row["attempt"]] = row
    result = {}
    for path, jobs in selected.items():
        with gzip.open(path, "rb") as f:
            for raw in map(json.loads, f):
                k = raw["attempt"]
                if k not in jobs:
                    continue
                r = jobs[k]
                check(k not in result and r["response"] == audit.digest(raw["raw"].encode())
                      and all(r[key] == raw[key] for key in ("run","task")), "different reply")
                text = json.loads(raw["raw"])["choices"][0]["message"]["content"]
                result[k] = examine(r, text, validate)
    check(len(result)==len(calls), "missing source records")
    return [result[r["attempt"]] for r in calls]


def aggregate(data):
    groups = defaultdict(list)
    for row in data:
        key = row["condition"],row["outcome"],row["marked"]
        groups[key].append(row)
    for (cond, outcome, marked), rows in sorted(groups.items()):
        stepped = sum(r["translation"]>=8 for r in rows)
        outside = sum(r["translation"]>=8 and r["outside"]>0 for r in rows)
        counts = {name:sum(int(r[name]>0) for r in rows) for name in
                  ("counter","prefix_blocked","outside","degenerate","blank","duplicate_or_bad",
                   "self_edges","repeated_edges","repeated_nodes","multi_parent")}
        yield dict(condition=cond, outcome=outcome, marked=marked, n=len(rows), translated8=stepped,
                   translated8_outside=outside, **counts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    p.add_argument("--validate",action="store_true",help="also run the experiment decoder on every graph's completed nodes")
    args = p.parse_args()
    data = scan(args.validate)
    write_or_verify(DEST, {"patterns.tsv":tsv(list(aggregate(data))),
                          "pattern-calls.tsv.gz":tsv(data)}, args.write)


if __name__ == "__main__":
    main()
