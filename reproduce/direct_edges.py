"""Rebuild the direct-relation denominators and trace the stored graph edges.

This is an audit of frozen predictions and assignments. It does not count partial
graphs as completed ones or recompute the object matching.
"""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
from pathlib import Path
import sys

from check import GRID, predictions, read, records, require, table, unique

RESULTS = Path(__file__).parent / "results"
ITEMS = {"bottle", "can", "battery"}
RELATIONS = {"inside": 44, "on": 16, "located_in": 6}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cases(folder, name):
    seal = read(folder / "proof.json")
    path = folder / name
    require(digest(path) == seal["hashes"][name], "changed trace " + str(path))
    return path


def evidence():
    traces, repeats = {}, {}
    for model in "QG":
        for tile in range(2):
            for depth in range(3):
                folder = GRID / "opportunity" / f"{model}-t{tile}-d{depth}"
                for row in records(cases(folder, "cases.jsonl.gz")):
                    if row["final"] and row["group"] == "item":
                        key = row["run"], row["mode"], row["image"], row["child"]
                        require(key not in traces, "duplicate case")
                        traces[key] = row
        folder = GRID / "repeated_inputs" / "reports" / (model + "-12")
        with gzip.open(cases(folder, "repeats.tsv.gz"), "rt", encoding="utf8") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                key = r["run"], r["task"]
                require(key not in repeats and r["matched"] == "1", "conflicting repeated input")
                repeats[key] = (r["first_run"], r["first_task"])
    require(len(traces) == 1440, "missing contents")
    return traces, repeats


def classified(child, parent, links):
    a, b = child["typed"], parent["typed"]
    x, y = child["matched"], parent["matched"]
    p = child["predicate"]
    both = bool(a and b)
    hit = both and (a, p, b) in links
    reverse = both and (b, p, a) in links
    position = bool(x and y)
    box_edge = position and (x, p, y) in links
    require((both, hit, reverse, box_edge) ==
            (child["both"], child["hit"], child["reverse"], child["box_edge"]),
            "edge differs from stored score")
    return dict(positions=int(position), position_hits=int(box_edge), child_typed=int(bool(a)),
                both_typed=int(both), hits=int(hit), reverse=int(reverse))


def trace(key, child, parent, links, saved, repeats):
    a, b = child["typed"], parent["typed"]
    tried = saved["trace"]["typed"]
    same = (a, b) == (tried["subject"], tried["target"])
    task = tried["leaf"]["task"]
    first = repeats.get((key[0], task), (key[0], task))
    usable = same and bool(saved["counts"]["typed_usable"])
    incoming = sorted(f"{s}/{p}" for s, p, t in links if t == a)
    outgoing = sorted(f"{p}/{t}" for s, p, t in links if s == a)
    return dict(run=key[0], mode=key[1], image=key[2], item=key[3], parent=child["target"],
                item_id=a, parent_id=b, initial_item=tried["subject"], initial_parent=tried["target"],
                same_pair=int(same), usable_same_pair=int(usable), task=task,
                first_run=first[0], first_task=first[1],
                outgoing=",".join(outgoing) or "-", incoming=",".join(incoming) or "-")


def audit_frame(result, pred, frame, traces, repeats, totals, examples):
    run, mode, image = result["run_id"], result["mode"], result["id"]
    truth = frame["nodes"]
    objects = unique(result["objects"], "id")
    require(objects.keys() == truth.keys() and frame["id"] == image == pred["id"]
            and pred["sha256"] == frame["sha256"] and pred["condition"] == result["condition"]
            and pred["run_id"] == run and pred["outcome"] == result["status"], "different graph")
    complete = result["status"] == "ok"
    nodes = unique(pred["nodes"], "id")
    links = {(e["subject_id"], e["predicate"], e["object_id"]) for e in pred["edges"]}
    require(complete or not (nodes or links), "partial graph counted")
    require(all(s in nodes and t in nodes for s, p, t in links), "dangling edge")
    for field in ("matched", "typed"):
        matched = [obj[field] for obj in objects.values() if obj[field] is not None]
        require(set(matched) <= nodes.keys() and len(set(matched)) == len(matched), "bad assignment")
    for k, obj in objects.items():
        ref = truth[k]
        require((obj["category"], obj["target"], obj["predicate"]) ==
                (ref["category"], ref["parent"], ref["relation"]), "changed relation")
        if not ref["parent"]:
            continue
        parent = objects[ref["parent"]]
        item = ref["category"] in ITEMS
        kind = ("item_inside" if item else "box_inside") if ref["relation"] == "inside" else ref["relation"]
        stats = classified(obj, parent, links)
        totals[result["model"], kind].update(n=1, complete=int(complete), **stats)
        if item:
            key = run, mode, image, k
            saved = traces.pop(key)
            require(saved["parent"] == ref["parent"] and saved["category"] == ref["category"]
                    and saved["status"] == result["status"] and saved["counts"]["official"] == stats["hits"],
                    "different item trace")
            if stats["both_typed"]:
                examples.append(trace(key, obj, parent, links, saved, repeats))


def calculate():
    frames = unique(records(predictions("r22-reference")), "id")
    sizes = [sum(bool(o["parent"]) for o in frames[k]["nodes"].values()) for k in sorted(frames)]
    rels = Counter(o["relation"] for r in frames.values() for o in r["nodes"].values() if o["parent"])
    require(sizes == [14, 12, 7, 7, 14, 12] and rels == RELATIONS, "wrong reference counts")
    traces, repeats = evidence()
    totals, examples, scored = defaultdict(Counter), [], []
    units = table(GRID / "registration/units.tsv")
    expected = {(r["run_id"], r["task_id"]): r for r in units}
    require(len(expected) == len(units) == 432, "wrong design")
    for run in dict.fromkeys(u["run_id"] for u in units):
        folder = GRID / "reports" / run
        source = predictions(run)
        seal = read(folder / "receipt.json")
        require(hashlib.sha256(gzip.decompress(source.read_bytes())).hexdigest() ==
                seal["pin"]["predictions.jsonl"], "changed predictions")
        graphs = unique(records(source), "task_id")
        path = folder / "results.jsonl.gz"
        require(digest(path) == seal["hashes"][path.name], "changed scores")
        for row in records(path):
            task = row["condition"] + "/" + row["id"]
            unit = expected.pop((run, task))
            require(all(str(row[f]) == unit[f] for f in
                        ("run_id", "mode", "condition", "model", "tiles", "max_depth", "box")),
                    "different trial")
            audit_frame(row, graphs[task], frames[row["id"]], traces, repeats, totals, examples)
            scored.append(row)
    require(not expected and not traces, "unchecked images or items")
    result = [dict(model=m, group=k, **stats) for (m, k), stats in sorted(totals.items())]
    return scored, result, examples


def compare(name, rows, save):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data = buf.getvalue().encode()
    path = RESULTS / name
    if save and not path.exists():
        with path.open("xb") as stream:
            stream.write(data)
    require(path.read_bytes() == data, "changed table " + name)


def contrasts(rows):
    # Import the original analysis only on request. It uses the scientific Python environment.
    sys.path.insert(0, str(GRID))
    import score
    require([t.name for t in score.TRIALS] == list(dict.fromkeys(r["run_id"] for r in rows)),
            "different trial order")
    score.finish(rows, False)
    pairs = score.contrasts(rows)
    require(len(pairs) == 1224, "wrong number of paired photos")
    print("72 conditions and 1,224 paired comparisons verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="create audit tables if absent")
    parser.add_argument("--tables", action="store_true", help="compare the original summary, contrasts and report")
    args = parser.parse_args()
    scored, groups, examples = calculate()
    compare("direct-edges.tsv", groups, args.save)
    compare("item-edges.tsv", examples, args.save)
    for r in groups:
        print(r["model"], r["group"], r["n"], "both", r["both_typed"], "hits", r["hits"])
    pairs = [e for e in examples if e["usable_same_pair"]]
    print(len(examples), "typed item pairs,", len(pairs), "same usable IDs,",
          len({(e["first_run"], e["first_task"]) for e in pairs}), "distinct requests")
    if args.tables:
        if not all((GRID / "reports" / p).is_file() for p in ("summary.tsv", "contrasts.tsv", "REPORT.md")):
            parser.error("the three full comparison files are required for --tables")
        contrasts(scored)
