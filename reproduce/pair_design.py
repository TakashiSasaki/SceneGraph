"""Freeze paired contrasts without opening any graph predictions or evaluation labels."""
from itertools import product
from pathlib import Path
import csv
import io

from check import EXP, require, table

ORDER = Path(__file__).resolve().parent / "order"
PLAN = ORDER / "pairs.tsv"
BASES = ("OQ", "OG", "JQ", "JG")
POOLS = BASES + ("D",) + tuple(s + "+D" for s in BASES)
JUDGES = ("Q", "G")
RULES = JUDGES + ("union", "intersection")
VIEWS = ("baseline", "first", "selected")


def conditions():
    tests = [r for r in table(EXP / "015/conditions.tsv") if r["method"] == "P"]
    mapping = {(r["nodes"], r["relation_model"]): r["condition_id"] for r in tests}
    require(set(mapping) == set(product(POOLS, JUDGES)) and len(tests) == len(set(mapping.values())) == 18,
            "wrong pair protocol")
    return mapping


def contrasts():
    for s in POOLS:
        yield "judge", (s, "Q"), (s, "G")
    for judge in JUDGES:
        for s in BASES:
            yield "add_dino", (s, judge), (s + "+D", judge)
            yield "replace_dino", (s, judge), ("D", judge)
        for suffix in ("", "+D"):
            for prefix in ("J", "O"):
                yield "source", (prefix + "Q" + suffix, judge), (prefix + "G" + suffix, judge)
            for source in JUDGES:
                yield "inventory", ("O" + source + suffix, judge), ("J" + source + suffix, judge)
        for s in POOLS:
            for rule in ("union", "intersection"):
                yield rule, (s, judge), (s, rule)


def agenda():
    def pair(axis, left, right):
        return dict(axis=axis, pool_a=left[0], rule_a=left[1], view_a=left[2],
                    pool_b=right[0], rule_b=right[1], view_b=right[2])
    rows = [pair(axis, (*l, v), (*r, v)) for axis, l, r in contrasts() for v in VIEWS]
    rows.extend(pair("fields", (s, j, "baseline"), (s, j, v))
                for s, j, v in product(POOLS, RULES, VIEWS[1:]))
    require(len({tuple(r.values())[1:] for r in rows}) == len(rows) == 303, "wrong paired design")
    return rows


def verify(save=False):
    mapping = conditions()
    ledger = table(EXP / "015/field_order/cells.tsv")
    group = [r for r in ledger if r["condition"] in mapping.values()]
    images = {r["image"] for r in group}
    require(len(group) == len({(r["condition"], r["image"]) for r in group}) == 720
            and len(images) == 40 and all(r["variant"] == "fields" for r in group), "different registration")
    cells = {(r["condition"], r["image"]): r for r in group}
    for s, i in product(POOLS, images):
        a, b = (cells[mapping[s, m], i] for m in JUDGES)
        require(a["pool"] == b["pool"] == s and a["candidates"] == b["candidates"]
                and a["claims"] == b["claims"], "different candidates or requests")
    rows = agenda()
    buf = io.StringIO()
    out = csv.DictWriter(buf, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    data = buf.getvalue().encode()
    if save and not PLAN.exists():
        with PLAN.open("xb") as stream:
            stream.write(data)
    require(PLAN.read_bytes() == data, "changed contrast plan")
    return rows


if __name__ == "__main__":
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true", help="write the design if absent")
    verify(cli.parse_args().save)
    print("40 images, 9 shared candidate sources, 2 judges, 720 cells, 303 paired contrasts")
