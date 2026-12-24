"""Offline counts of visible contents, by matched frame and reference object in C02.

Reads the published correspondences. To recompute matches from the raw inputs use
audit_replay.py 016-objects. Neither operation starts an inference server.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import sys

from check import EXP, GRID, predictions, read, records, require, table, unique

LAYERS = ("pool", "generated", "scored")
CONTENTS = Counter(can=11, battery=5, bottle=4)
FIELDS = ("run", "model", "tiles", "depth", "threshold", "method", "view")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def flags(objects, key, layer):
    o = objects[key]
    child = o[layer]
    parent = objects[o["parent"]][layer]
    both = child["typed"] is not None and parent["typed"] is not None
    require(child["typed_both"] == both and (not child["typed_hit"] or both),
            "inconsistent child and parent: "+key)
    return {"position": int(child["box"] is not None), "typed": int(child["typed"] is not None),
            "both": int(both), "hit": int(child["typed_hit"])}


def match_frame(unit, row, result, truth):
    """Validate object identity before pairing. A missing graph stays in the denominator."""
    require(row["decision_task"] == unit["task_id"] == unit["condition"]+"/"+unit["image"]
            and row["image"] == result["id"] == unit["image"]
            and row["mode"] == result["mode"] == unit["mode"]
            and row["condition"] == result["condition"] == unit["condition"]
            and result["run_id"] == unit["run_id"]
            and row["status"] == result["status"] in {"ok", "incomplete"}, "different frame")
    objects, original = unique(row["objects"], "id"), unique(result["objects"], "id")
    require(objects.keys() == truth.keys() == original.keys(), "different reference IDs")
    method, view = unit["mode"].split("-")
    meta = dict(run=unit["run_id"], model=unit["model"], tiles=unit["tiles"], depth=unit["max_depth"],
                threshold=unit["box"] if method == "r5" else "-", method=method, view=view)
    for key, o in objects.items():
        ref, final = truth[key], original[key]
        require((o["category"], o["parent"], o["predicate"]) ==
                (ref["category"], ref["parent"], ref["relation"]), "different ground truth")
        if o["category"] not in CONTENTS:
            continue
        require(o["predicate"] == "inside" and truth[o["parent"]]["category"] == "box",
                "expected a visible item inside a box")
        saved = o["scored"]
        require((saved["box"], saved["typed"], saved["typed_both"], saved["typed_hit"]) ==
                (final["matched"], final["typed"], final["both"], final["hit"]), "different score")
        record = dict(**meta, image=row["image"], id=key, category=o["category"], parent=o["parent"],
                      complete=int(row["status"] == "ok"))
        for layer in LAYERS:
            for meaning, value in flags(objects, key, layer).items():
                record[layer+"_"+meaning] = value
        require(all(record["scored_"+k] == record["complete"] * record["generated_"+k]
                    for k in ("position", "typed", "both", "hit")), "incomplete graph was scored")
        yield record


def load():
    refs = unique(records(predictions("r22-reference")), "id")
    expected = defaultdict(list)
    for u in table(GRID/"registration/units.tsv"):
        expected[u["run_id"]].append(u)
    settings = GRID/"registration/settings.json"
    cfg = read(settings)["configs"]
    require(len(refs) == 6 and len(expected) == 24 and expected.keys() == cfg.keys()
            and sum(map(len, expected.values())) == 432, "incomplete registration")
    items = []
    for name, units in expected.items():
        report, folder = GRID/"reports"/name, GRID/"checkpoints"/name
        receipt, proof = report/"receipt.json", folder/"proof.json"
        if not proof.exists():
            require(not receipt.exists() and not (folder/"objects.jsonl.gz").exists(),
                    "missing object audit for "+name)
            continue
        pin, source = read(proof), read(receipt)
        require(pin["run"] == source["run"] == name and source["verified"] is True
                and pin["settings"] == sha(settings) and source["config"] == cfg[name]
                and pin["code"] == sha(GRID/"checkpoint.py")
                and pin["metric"] == sha(EXP/"016/still_storage/metric.py")
                and pin["source"] == sha(receipt), "different source "+name)
        for base, files, hashes in ((folder, ["objects.jsonl.gz", "summary.tsv"], pin["hashes"]),
                                    (report, ["results.jsonl.gz"], source["hashes"])):
            for file in files:
                require(sha(base/file) == hashes[file], "changed "+name+"/"+file)
        checkpoints = unique(records(folder/"objects.jsonl.gz"), "decision_task")
        results = records(report/"results.jsonl.gz")
        scored = {r["condition"]+"/"+r["id"]: r for r in results}
        require(len(units) == len(checkpoints) == len(scored) == len(results) == source["records"]
                and unique(units, "task_id").keys() == checkpoints.keys() == scored.keys(),
                "missing or duplicate cell "+name)
        pools = {}
        for u in units:
            k = u["task_id"]
            record = checkpoints[k]
            shared = (u["mode"].split("-")[0], u["image"])
            identity = (record["pool_task"], record["pool_file"],
                        {o["id"]:o["pool"] for o in record["objects"]})
            require(pools.setdefault(shared, identity) == identity, "unshared candidate list "+name)
            items.extend(match_frame(u, record, scored[k], refs[u["image"]]["nodes"]))
    require(items, "no object reports")
    return items


def group(items):
    out = defaultdict(dict)
    for row in items:
        key = tuple(row[k] for k in FIELDS)
        target = row["image"], row["id"]
        require(target not in out[key], "duplicate item")
        out[key][target] = row
    for block in out.values():
        require(Counter(x["category"] for x in block.values()) == CONTENTS and
                len({i for i, _ in block}) == 6, "missing item or image")
    return out


def summaries(groups):
    for key, block in groups.items():
        rows = list(block.values())
        totals = {k:sum(r[k] for r in rows) for k in rows[0] if k.startswith(("pool_", "generated_", "scored_"))}
        yield dict(zip(FIELDS, key), items=len(rows), **totals)


def pairs(groups):
    """Only match equal model/tiling/depth, frame and item. Count the shared proposal list once."""
    indexed = {k[1:]:v for k,v in groups.items()}
    require(len(indexed) == len(groups), "ambiguous conditions")
    stats = defaultdict(Counter)
    matched = defaultdict(set)
    for (model, tiles, depth, cutoff, method, view), block in indexed.items():
        if method != "r5":
            continue
        solo = indexed[model, tiles, depth, "-", "r1", view]
        require(block.keys() == solo.keys(), "unpaired references")
        for k, dino in block.items():
            for layer in LAYERS:
                for field in ("position", "typed", "both", "hit"):
                    col = layer+"_"+field
                    if layer == "pool":
                        if field == "hit":
                            continue
                        if view == "local":
                            for row in (dino, solo[k]):
                                other = indexed[model, tiles, depth, row["threshold"], row["method"], "global"][k]
                                require(row[col] == other[col], "views used different proposals")
                            continue
                    key = (model, cutoff, "shared" if layer == "pool" else view, layer, field)
                    stats[key][solo[k][col], dino[col]] += 1
                    for tag, item in (("solo", solo[k]), ("dino", dino)):
                        if item[col]:
                            matched[key, tag].add(k)
    for key, c in sorted(stats.items()):
        yield dict(zip(("model", "threshold", "view", "layer", "measure"), key),
                   n=sum(c.values()), solo=c[1,1]+c[1,0], dino=c[1,1]+c[0,1],
                   gain=c[0,1], loss=c[1,0], both=c[1,1], neither=c[0,0],
                   solo_seen=len(matched[key, "solo"]), dino_seen=len(matched[key, "dino"]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--items", action="store_true", help="show each item and its parent reference ID")
    mode.add_argument("--pairs", action="store_true", help="matched single-model vs DINO-assisted counts")
    cli.add_argument("--run", help="filter the output to a single registered run")
    args = cli.parse_args()
    if args.run and args.pairs:
        cli.error("--pairs needs all matching runs")
    items = load()
    groups = group(items)
    results = pairs(groups) if args.pairs else items if args.items else summaries(groups)
    out = [x for x in results if not args.run or x["run"] == args.run]
    require(out, "no scored data for this selection")
    writer = csv.DictWriter(sys.stdout, fieldnames=list(out[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(out)


if __name__ == "__main__":
    main()
