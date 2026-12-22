"""Replay four ways of reading a label without changing or regenerating the stored answers."""
import argparse
from pathlib import Path
import re

import penalty as exp
from penalty import audit, brief, inv, locate, log, pools, require, src, OUTPUT
from inventory_pools import metric

DIR = inv.DIR / "names"
POLICIES = ("exact", "cut", "head", "whole")
BREAK = re.compile(r"[,;:(\[]|\b(?:on|in|at|under|inside|with|within|near|beside|behind|by|above|below|next to|"
                   r"to the|sitting|standing|lying|placed|located|holding|containing|attached|stacked|mounted)\b")
REJECT = re.compile(r"\b(?:not|no|without|or|nor|neither|either|possibly|maybe|unknown)\b|[/?]")
WORD = re.compile(r"\w+")
ALIASES = {tuple(k.split()): v for k, v in metric.ALIASES.items()}
SPAN = max(map(len, ALIASES))


def replace(label, policy):
    """Return a category only if the chosen rule replaces a previously unknown label."""
    require(policy in POLICIES, "invalid policy")
    text = metric.norm(label)
    if policy == "exact" or not text or text in metric.ALIASES or REJECT.search(text):
        return None
    if policy != "whole":
        text = BREAK.split(text, maxsplit=1)[0].strip()
    if policy == "cut":
        return metric.ALIASES.get(text)
    tokens = tuple(WORD.findall(text))
    found = {ALIASES[part] for i in range(len(tokens))
             for n in range(1, min(SPAN, len(tokens)-i)+1)
             if (part := tokens[i:i+n]) in ALIASES}
    return next(iter(found)) if len(found) == 1 else None


def prepared(variant, policy, calls):
    selected, edits = [], []
    for call in calls:
        m, cap, photo = call["task"].split("/")
        if cap == "12":
            selected.append(call)
            continue
        require(cap == "24", "wrong cap")
        nodes = []
        for node in call["nodes"]:
            name = replace(node["label"], policy)
            if name:
                require(not metric.category(node) and metric.category({"label": name}) == name,
                        "edited a known label or produced an unknown one")
                edits.append(dict(variant=variant, policy=policy, photo=photo, model=m, attempt=call["attempt"],
                                  node=node["id"], before=log.digest(node["label"].encode()), label=name))
                node = dict(node, label=name)
            nodes.append(node)
        selected.append(dict(call, nodes=nodes))
    return selected, edits


def inputs():
    frozen, jobs = exp.design()
    require(exp.registration(frozen) == log.read(exp.PIN), "changed penalty registration")
    base, short = exp.controls()
    folder = OUTPUT/"cpu-penalty-first"
    report = exp.evaluate(folder, exp.config(frozen), jobs, base, short)
    require(report == log.read(folder/"comparison.json"), "different stored experiment")
    for root, files in ((exp.DIR, exp.tables(report)), (brief.DIR, brief.tables(short))):
        for name, content in files.items():
            locate.materialize(root/name, content, False)
    old = base["calls"]
    fixed = [x for x in old if x["task"].split("/")[1] == "12"]
    arms = dict(original=old, brief=fixed+short["calls"])
    for arm in exp.ARMS[2:]:
        arms[arm] = fixed + [dict(x, task=jobs[x["task"]][0]["anchor"])
                             for x in report["calls"] if jobs[x["task"]][0]["arm"] == arm]
    refs = dict(original=base["rows"], brief=short["rows"], **report["rows"])
    return base, arms, refs, report


def compare():
    base, arms, refs, report = inputs()
    pristine = log.digest(arms)
    panel = src.inputs()
    totals, changes, trials = [], [], []
    for variant in exp.ARMS:
        original = refs[variant]
        for policy in POLICIES:
            selection, edits = prepared(variant, policy, arms[variant])
            frozen = pools.prepare(panel, selection)
            scored = pools.compare(frozen)
            brief.paired(base, scored)
            for source in brief.ARMS:
                for med in pools.SPLITS:
                    row = scored["totals"][med+"/"+source]
                    totals.append(dict(medium=med, source=source, variant=variant, policy=policy,
                                       n=row["n"], **{k: row.get(k, 0) for k in exp.FIELDS}))
                for i in range(1, 25):
                    photo = f"p{i:02d}"
                    key = source+"/"+photo
                    before, row = original[key], scored["rows"][key]
                    if policy == "exact" or source == "D":
                        require(row == before, "control differed")
                    if source in ("G24", "Q24", "D"):
                        require(all(row["counts"].get(k) == before["counts"].get(k)
                                    for k in ("ok", "nodes", "box")), "different single-model boxes")
                    trials.append(dict(medium=row["medium"], source=source, variant=variant, policy=policy,
                                       photo=photo, stage=row["stage"],
                                       **{k: row["counts"].get(k, 0) for k in exp.FIELDS},
                                       pool=log.digest(frozen[key])))
            for change in edits:
                key = change["model"]+"24/"+change["photo"]
                row = scored["rows"][key]
                identity = "z"+change["model"]+change["node"]
                targets = [obj["id"] for obj in row["objects"] if obj["typed"] == identity]
                require(len(targets) <= 1, "conflicting assignments")
                changes.append(dict(**change, medium=row["medium"], assigned=targets[0] if targets else "-"))
        print(variant, "trials", len(trials), "edits", len(changes), flush=True)
    require(log.digest(arms) == pristine and len(trials) == 2688 and len(totals) == 224, "changed source")
    baseline = [dict((k, v) for k, v in t.items() if k != "policy") for t in totals if t["policy"] == "exact"]
    require(baseline == report["totals"], "different totals")
    meta = dict(prior=log.digest(report), labels=log.digest(metric.ALIASES), calls=pristine,
                code=log.sha(Path(__file__)), plan=log.sha(DIR/"PLAN.md"),
                edits=len(changes), trials=len(trials), totals=len(totals))
    return {"trials.tsv": audit.table(trials), "changes.tsv": audit.table(changes),
            "totals.tsv": audit.table(totals), "verification.json": log.packed(meta)+b"\n"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    for name, data in compare().items():
        locate.materialize(DIR/name, data, args.save)
        print(name, log.digest(data))
