"""Exploratory abstention control on frozen direct results, with no propagated name."""
import argparse
from collections import Counter
from pathlib import Path

from replay import OUT, flatten, load, packed, require, rows, save_or_check, sha

RULES = {f"{period}-{name}": (period, dt)
         for period in ("prefix", "review") for name, dt in (("frame", 0), ("gap", 1500))}


def repeat(nodes, target, at, period, dt):
    """The offered location must already be present. All other evidence is just lexical support."""
    if not target:
        return None
    cut = nodes[target]
    require(cut["t"] <= at and cut["direct"], "no eligible evidence")
    eligible = [k for k, n in nodes.items() if n["clip"] == cut["clip"]
                and n["direct"] == cut["direct"] and abs(n["t"] - cut["t"]) > dt
                and (n["t"] <= at or period == "review")]
    return min(eligible, key=lambda k: (nodes[k]["t"] > at, abs(nodes[k]["t"] - cut["t"]),
                                       -nodes[k]["score"], k), default=None)


def freeze_repeat(save):
    clips, catalog, rankings = load()
    records = []
    for r in rankings:
        nodes = flatten(clips[r["clip"]])
        at = r["cutoff"]
        for product in catalog:
            q = product["id"]
            order = r["methods"]["direct"]["hits"].get(str(q), [])
            key = order[0] if order else None
            links = {a: repeat(nodes, key, at, *rule) for a, rule in RULES.items()}
            eligible = {k: v for k, v in nodes.items() if v["t"] <= at}
            for a, rule in RULES.items():
                if rule[0] == "prefix":
                    require(links[a] == repeat(eligible, key, at, *rule), "later vote used")
            records.append(dict(clip=r["clip"], at=at, q=q, key=key, supports=links))
    files = {"support.jsonl": rows(records)}
    meta = dict(input=sha((OUT/"frozen.json").read_bytes()), script=sha(Path(__file__).read_bytes()),
                rules=RULES, support=sha(files["support.jsonl"]))
    files["support_frozen.json"] = packed(meta) + b"\n"
    save_or_check(files, save)
    return records


def score(save):
    records = freeze_repeat(False)
    from assess import evaluate, references
    clips, catalog, rankings = load()
    cases, hashes = evaluate(clips, catalog, rankings)
    _, matches, _, _ = references(clips)
    table = ["clip\trule\texact\tpaired_both\tolder\tother_box\tmiss\toutside\tfuture_name\tend_exact\tend_outside"]
    for clip in ("all", *clips):
        for rule in RULES:
            totals = Counter()
            for r, case in zip(records, cases, strict=True):
                if clip not in ("all", case["clip"]):
                    continue
                base = case["out"]["direct"]
                require((r["clip"], r["at"], r["q"], r["key"]) ==
                        (case["clip"], case["at"], case["q"], base["key"]), "different source")
                additional = r["supports"][rule]
                if not additional:
                    totals["miss"] += int(case["target"] is not None)
                    continue
                totals["exact"] += int(base["exact"])
                totals["paired_both"] += int(base["paired"] and matches[r["key"]] == matches[additional])
                totals["older"] += int(base["status"].startswith("older"))
                totals["other_box"] += int(base["status"] == "other_box")
                totals["outside"] += int(case["target"] is None)
                totals["future_name"] += int(flatten(clips[r["clip"]])[additional]["t"] > case["at"])
                totals["end_exact"] += int(case["end"] and base["exact"])
                totals["end_outside"] += int(case["end"] and case["target"] is None)
            line = "\t".join([clip, rule] + [str(totals[k]) for k in table[0].split("\t")[2:]])
            table.append(line)
            if clip == "all":
                print(line)
    blob = ("\n".join(table) + "\n").encode()
    meta = dict(references=hashes, table=sha(blob), inputs=sha((OUT/"support_frozen.json").read_bytes()))
    save_or_check({"support.tsv": blob, "support_score.json": packed(meta) + b"\n"}, save)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("freeze", "score"))
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    (score if args.action == "score" else freeze_repeat)(args.save)
