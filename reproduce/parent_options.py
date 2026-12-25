"""Verify which annotated child and parent IDs could be selected together.

Use the frozen assignments and candidate IDs. This does not generate model output,
match boxes again, or count a layout as a correct prediction.
"""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import itertools
import json
from pathlib import Path
import sys

from check import GRID, predictions, read, records, require, table, unique

ROOT = GRID / "dedup"
LAYOUT = ROOT / "layout"
GROUPS = GRID / "grouping/reports"
OUT = Path(__file__).parent / "results/parent-options.tsv"
ITEMS = {"bottle", "can", "battery"}
BASE = ("raw", "registered", "same")
PRIMARY = ("types", "morton", "vote")
INDEX = ("run_id", "model", "tiles", "max_depth", "box", "image", "policy", "order", "extra")
POLICIES = ("raw", "score", "known", "types")
VARIANTS = set(itertools.product(POLICIES, ("registered", "morton", "confidence", "tight", "shuffle"),
                                 ("same", "vote")))


def checked(path, digest):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, "changed input " + str(path))
    return path


def registered(frame, rows):
    """Read group IDs per image. Keep the original assignment for every child."""
    reference = frame["nodes"]
    items = {k for k, ref in reference.items() if ref["category"] in ITEMS}
    parents = {k: ref["parent"] for k, ref in reference.items() if ref["relation"] == "inside"}
    require(items <= parents.keys() and set(parents.values()) <= reference.keys(), "broken reference")
    for row in rows:
        require(row["image"] == frame["id"] and sorted(items) == row["items"], "different contents")
    return items, parents


def measure(groups, ids, mapping, parents, items, baseline=None):
    """Check the parent in the child's primary group. The second edge can use another group."""
    group_at = {}
    helpers = 0
    for main, extra in groups:
        available = set(main + extra)
        require(0 < len(main) <= 12 and len(extra) <= 3 and len(available) == len(main) + len(extra)
                and available <= ids and group_at.keys().isdisjoint(main), "invalid candidate group")
        helpers += len(extra)
        group_at.update(dict.fromkeys(main, available))
    require(group_at.keys() == ids and len(groups) == (len(ids) + 11) // 12, "missing primary candidates")
    require(len(mapping) == len(set(mapping.values())) and set(mapping.values()) <= ids, "invalid matches")
    both = {k for k, parent in parents.items() if k in mapping and parent in mapping}
    shown = {k for k in both if mapping[parents[k]] in group_at[mapping[k]]}
    chain = {k for k in shown if parents[k] in shown}
    if baseline is None:
        baseline = shown
    sets = dict(both=both, shown=shown, chain=chain, gain=shown - baseline, loss=baseline - shown)
    counts = dict(images=1, calls=len(groups), helpers=helpers, main=len(ids), edges=len(parents), items=len(items))
    for label, values in sets.items():
        counts[label] = len(values)
        counts["item_" + label] = len(values & items)
    return counts, sets


def group_data(stamp):
    for block, digest in stamp["layouts"].items():
        folder = GROUPS / block
        proof = read(checked(folder / "proof.json", digest))
        require(proof["block"] == block, "wrong parent group block")
        path = checked(folder / "groups.jsonl.gz", proof["hashes"]["groups.jsonl.gz"])
        with gzip.open(path, "rb") as f:
            for line in f:
                x = json.loads(line)
                if x["mode"] == "r5":
                    yield (x["run"], x["image"], x["order"], x["extra"]), x["groups"]


def reduction(n, stamp):
    folder = ROOT / "reports" / str(n)
    proof = read(checked(folder / "proof.json", stamp["reduction"]))
    generation = read(checked(folder / "generation.json", proof["source"]))
    candidates = {}
    with gzip.open(checked(folder / "graphs.jsonl.gz", generation["graphs"]), "rb") as f:
        for line in f:
            x = json.loads(line)
            for policy, v in x["variants"].items():
                key = x["run"], x["image"], policy
                require(key not in candidates and policy in POLICIES, "duplicate candidate set")
                candidates[key] = v["groups"]
    matches = {}
    for x in records(checked(folder / "cases.jsonl.gz", proof["files"]["cases.jsonl.gz"])):
        key = x["run"], x["image"], x["policy"]
        require(key not in matches, "duplicate assignment")
        matches[key] = x["links"]["typed"]
    require(matches.keys() == candidates.keys() and len(matches) == n * 48, "incomplete matching")
    return candidates, matches


def verify_image(rows, frame, original, candidates, matches):
    require(len(rows) == 40 and {(r["policy"], r["order"], r["extra"]) for r in rows} == VARIANTS,
            "missing layout")
    items, parents = registered(frame, rows)
    base = None
    for r in rows:
        name, image, policy = r["run_id"], r["image"], r["policy"]
        variant = policy, r["order"], r["extra"]
        key = name, image, policy
        expected = candidates[key]
        ids = set(itertools.chain.from_iterable(expected))
        old = matches[key]
        if policy == "raw":
            require(r["groups"] is None, "unexpected raw groups")
            groups = original.pop((name, image, r["order"], r["extra"]))
        else:
            groups = r["groups"]
        if r["extra"] == "same":
            require(not any(extra for _, extra in groups), "unexpected helper")
        if variant[1:] == BASE[1:]:
            require([g for g, _ in groups] == expected, "different candidate order")
        stats, sets = measure(groups, ids, old["mapping"], parents, items, base)
        if variant[1:] == BASE[1:]:
            require(all(sorted(sets[k]) == old[k] for k in ("both", "shown")), "changed original matches")
        if base is None:
            require(variant == BASE, "missing baseline")
            base = sets["shown"]
        require(stats == r["counts"] and all(sorted(s) == r[k] for k, s in sets.items()),
                "wrong presentation counts")
        yield (r["model"], *variant), stats, {k: {(image, v) for v in vals & items} for k, vals in sets.items()}


def verify():
    frames = unique(records(predictions("r22-reference")), "id")
    require(len(frames) == 6, "different images")
    plan = [tuple(x[k] for k in INDEX) for x in table(LAYOUT / "design.tsv")]
    require(len(plan) == len(set(plan)) == 5760, "wrong plan")
    totals = defaultdict(Counter)
    unique_items = defaultdict(lambda: defaultdict(set))
    trace = []
    offset = 0
    for n in (10, 11, 12):
        folder = LAYOUT / str(n)
        stamp = read(folder / "proof.json")
        checked(LAYOUT / "design.tsv", stamp["design"])
        require(stamp["stage"] == n and stamp["rows"] == (4800 if n == 10 else 480), "wrong stage")
        original = dict(group_data(stamp))
        require(len(original) == stamp["rows"] // 4, "missing raw groups")
        candidates, matches = reduction(n, stamp)
        rows = records(checked(folder / "cases.jsonl.gz", stamp["hashes"]["cases.jsonl.gz"]))
        keys = [tuple(str(x[k]) for k in INDEX) for x in rows]
        require(len(rows) == stamp["rows"] and keys == plan[offset:offset + len(rows)], "different design")
        offset += len(rows)
        by_run = defaultdict(Counter)
        for i in range(0, len(rows), 40):
            batch = rows[i:i+40]
            first = batch[0]
            frame = frames[first["image"]]
            for key, counts, seen in verify_image(batch, frame, original, candidates, matches):
                by_run[first["run_id"], key].update(counts)
                totals[key].update(counts)
                for field, present in seen.items():
                    unique_items[key][field].update(present)
                if key[1:] == PRIMARY:
                    for image, item in sorted(seen["both"]):
                        ref = frame["nodes"][item]
                        trace.append((first["run_id"], image, item, ref["category"], ref["parent"],
                                      int((image, item) in seen["shown"]), int((image, item) in seen["chain"])))
        require(not original, "unused raw groups")
        for r in table(checked(folder / "summary.tsv", stamp["hashes"]["summary.tsv"])):
            c = by_run.pop((r["run_id"], (r["model"], r["policy"], r["order"], r["extra"])))
            require((c["images"], c["items"], c["edges"]) == (6, 20, 44)
                    and all(int(r[k]) == v for k, v in c.items()), "different setting totals")
        require(not by_run, "missing summaries")
    require(offset == len(plan) and len(totals) == 80, "incomplete experiment")
    results = []
    for key, c in sorted(totals.items()):
        require((c["images"], c["items"]) == (72, 240), "incorrect denominator")
        row = dict(zip(("model", "policy", "order", "extra"), key))
        row.update(c)
        for k in ("both", "shown", "chain"):
            row["distinct_" + k] = len(unique_items[key][k])
        results.append(row)
    return results, trace


def render(rows):
    buf = io.StringIO()
    out = csv.DictWriter(buf, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return buf.getvalue().encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="create the table if absent")
    parser.add_argument("--examples", action="store_true", help="list matched contents under the primary rule")
    args = parser.parse_args()
    result, examples = verify()
    data = render(result)
    if args.save and not OUT.exists():
        with OUT.open("xb") as stream:
            stream.write(data)
    require(OUT.read_bytes() == data, "different layout totals")
    if args.examples:
        writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
        writer.writerow(["run", "image", "child", "category", "parent", "shown", "chain"])
        writer.writerows(examples)
    else:
        for r in result:
            rule = r["policy"], r["order"], r["extra"]
            if rule in {BASE, PRIMARY, ("types", "registered", "vote")}:
                print(r["model"], *rule, "calls", r["calls"], "both", r["item_both"],
                      "shown", r["item_shown"], "/", r["items"], "two levels", r["item_chain"],
                      "distinct shown", r["distinct_shown"], "/ 20")
        print("5,760 verified layouts, 80 totals", hashlib.sha256(data).hexdigest())
