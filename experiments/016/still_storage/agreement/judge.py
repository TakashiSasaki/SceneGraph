"""Use unchanged annotated questions only after regenerating and verifying all graphs."""
import argparse
from itertools import product
from build import (HERE, CONDITIONS, POOLS, DIRECTIONS, build, compact, c, paired,
                   require, sha, digest, packed, save_or_check)


def contrasts():
    for source, prefer, direction in product(POOLS, "QG", DIRECTIONS):
        for x, y in (("union", "both"), ("both", "label"), ("union", "fallback"),
                     ("solo", "both"), ("solo", "fallback")):
            yield tuple("/".join((source, k, prefer, direction)) for k in (x, y))
    for a, b, m, d in CONDITIONS:
        if a == "R6-noD":
            yield tuple("/".join((k, b, m, d)) for k in ("R6-noD", "R6-withD"))
        if d == "raw":
            yield tuple("/".join((a, b, m, k)) for k in DIRECTIONS)
        if m == "Q":
            yield tuple("/".join((a, b, k, d)) for k in "QG")


def evaluate(save):
    graphs, timing, evidence = build(False)
    refs, questions = c.refs()
    previous = {(r["id"], r["condition"]): r for r in c.unpack(HERE.parent / "reports/all/details.jsonl.gz")}
    photos = c.index("still_storage/panel/inputs")
    results, checks, lookup = [], 0, {}
    for g in graphs:
        i, name = g["id"], g["condition"]
        require(photos[i]["sha256"] == g["image"], "image drift")
        record = c.score(g, refs[i], [q for q in questions if q["image"] == i])
        pool, method, m, direction = name.split("/")
        if method == "solo" and direction == "raw":
            old = previous[i, pool + "-" + m]
            require(all(packed(old[k]) == packed(record[k]) for k in old if k not in ("source", "condition")), "changed baseline")
            checks += 1
        results.append(record)
        lookup[i, name] = g
    require(checks == 144 and len(lookup) == len(refs)*len(CONDITIONS) == 1440, "missing controls")
    for g in graphs:
        pool, method, m, direction = g["condition"].split("/")
        if method in ("union", "fallback", "both", "label") and g["paired"]:
            subset = {"union": "both", "both": "label", "label": "label", "fallback": "union"}[method]
            other = lookup[g["id"], "/".join((pool, subset, m, direction))]
            require(paired.relations(other) <= paired.relations(g)
                    and all(n in g["nodes"] for n in other["nodes"]), "not a subset")
            if method == "fallback":
                require(all(g[k] == other[k] for k in ("outcome", "nodes", "edges")), "fallback drift")
    by_pair = []
    for pair in evidence:
        a, b = pair["sources"]["Q"], pair["sources"]["G"]
        values = pair["support"]["counts"] if pair["paired"] else {
            k: "NA" for e in evidence if e["paired"] for k in e["support"]["counts"]}
        by_pair.append(dict(id=pair["id"], medium=refs[pair["id"]]["medium"], source=pair["name"],
                            paired=int(pair["paired"]), Q=a["outcome"], G=b["outcome"],
                            missing=",".join(pair["missing"]) or "-", **values, input_nodes=len(pair["pool"]) if not pair["missing"] else "NA"))
    totals = c.summary(results, timing)
    ok_ids = {(p["id"], p["name"]) for p in evidence if p["paired"]}
    subset = [r for r in results if (r["id"], r["condition"].split("/")[0]) in ok_ids]
    joint = [dict(row, scope="both_ok") for row in c.summary(subset, timing) if row["scope"] == "all"]
    changes = c.pair_records(results, list(contrasts()))
    files = {"summary.tsv": c.as_tsv(totals+joint), "details.jsonl.gz": compact(results),
             "support.tsv": c.as_tsv(by_pair), "changes.tsv.gz": compact_table(changes)}
    receipt = dict(controls=checks, references=sha(HERE.parent / "evaluation/lock.json"), inputs=sha(HERE / "inputs.json"),
                   programs={p.name: sha(p) for p in (HERE / "judge.py", HERE.parent / "compare.py", HERE.parent / "metric.py")},
                   hashes={k: digest(data) for k, data in files.items()})
    files["receipt.json"] = packed(receipt) + b"\n"
    for name, data in files.items():
        save_or_check(HERE / name, data, save)
    print(len(results), "rows", len(changes), "paired comparisons", checks, "reproduced", digest(receipt))


def compact_table(rows):
    import gzip
    return gzip.compress(c.as_tsv(rows), mtime=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    evaluate(parser.parse_args().save)
