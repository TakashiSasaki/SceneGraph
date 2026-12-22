"""Measure first links on the fixed development panel, with missing targets in every denominator."""
from collections import Counter
import gzip
import json

from locate_inputs import S, COMPACT, CONDITION, MODELS, FORMS, checked_rows, log, metric, require


def references(panel, frozen):
    """Read the evaluation data only after the complete request design has been frozen."""
    lock = log.read(S/"evaluation/lock.json")
    refs = {x["id"]: x for x in checked_rows(S/"evaluation/reference.jsonl", lock["reference"])}
    questions = {x["image"]: x for x in checked_rows(S/"evaluation/queries.jsonl", lock["queries"])
                 if x["kind"] == "where"}
    path = COMPACT/"cases.jsonl.gz"
    require(log.sha(path) == log.read(COMPACT/"proof.json")["hashes"][path.name], "changed controls")
    with gzip.open(path) as f:
        prior = {q["id"]: q for r in map(json.loads, f)
                 if r["task"].startswith(CONDITION+"/") and r["task"].endswith("/types")
                 for q in r["answers"] if q["id"].endswith("-where")}
    require(set(refs) == set(questions) == set(panel) and len(prior) == 24, "missing evaluation row")
    truth = {}
    for i, row in panel.items():
        ref, q = refs[i], questions[i]
        require(q["id"] == i+"-where" and row["scene"] == ref["scene"] and
                row["medium"] == ref["medium"] and (row["medium"] == "synthetic") == ref["complete"],
                "different source "+i)
        mapped = metric.typed_assignment(row["nodes"], list(ref["nodes"].values()))
        edges = {(e["subject_id"], e["predicate"], e["object_id"]) for e in row["edges"]}
        answer = metric.where(q, row["nodes"], edges, mapped, ref["complete"])
        case = frozen["cases"][i]
        require(answer == prior[q["id"]] and answer["candidate_order"] == case["ranked"],
                "different DINO baseline "+i)
        source, dest = answer["expected"][:2]
        target = [source, q["predicates"][0], dest]
        geometry = None
        if answer["guide"]:
            geometry = [answer["reported"][0], answer["relations"][0], answer["reported"][1]]
        require((geometry == target) == answer["first"], "wrong first link "+i)
        require(case["adjacent"] == (target[1] == "left_of"), "wrong question type")
        truth[i] = dict(target=target, geometry=geometry, original=answer, medium=row["medium"],
                        scene=row["scene"], q=q["ja"])
    return truth


def individual(key, truth, case, width, outcome, subject, link, task):
    expected = truth["target"]
    options = case["ranked"][:width]
    opportunity = expected[0] in options and expected[2] in case["shown"]
    require((link is None or (link[0] == subject and link[0] != link[2] and
                             link[0] in options and link[2] in case["shown"])) and
            (subject is None or subject in options), "unoffered link "+key)
    hit = link == expected
    require(not hit or opportunity, "unexpected success")
    return dict(key=key, medium=truth["medium"], scene=truth["scene"], task=task, outcome=outcome,
                target=expected, subject=subject, link=link, offered_child=expected[0] in options,
                offered_both=opportunity, chosen=subject is not None and subject == expected[0],
                answered=link is not None, hit=hit, other=link is not None and not hit)


def compare(panel, frozen, calls):
    truth = references(panel, frozen)
    by_key = {r["task"]: r for r in calls}
    require(len(by_key) == len(calls) and set(by_key) == {m["task"] for m in frozen["calls"]},
            "different response set")
    rows = {}
    for i, ref in truth.items():
        case = frozen["cases"][i]
        subject = next(iter(case["ranked"]), None)
        key = "D/1/geometry/"+i
        rows[key] = individual(key, ref, case, 1, "baseline" if subject else "no_candidate",
                               subject, ref["geometry"], None)
    for cell in frozen["cells"]:
        i, tid, key = cell["photo"], cell["task"], cell["cell"]
        r = by_key.get(tid)
        require((r is None) == (not frozen["cases"][i]["ranked"]), "unrecorded request")
        choice = (r or {}).get("choice") or {}
        rows[key] = individual(key, truth[i], frozen["cases"][i], cell["width"],
                               r["outcome"] if r else "no_candidate", choice.get("subject"),
                               choice.get("link"), tid)
    # A joint guide is shown only when all participating systems agreed on a non-null triple.
    for width in (1, 3):
        for form in FORMS:
            for i, ref in truth.items():
                for models in ("GQ", "GQD", "GD", "QD"):
                    key = f"{models}/{width}/{form}/{i}"
                    votes = [rows[f"{m}/{width}/{form}/{i}"] if m != "D" else rows["D/1/geometry/"+i]
                             for m in models]
                    link = votes[0]["link"]
                    if not all(x["link"] == link for x in votes):
                        link = None
                    if not frozen["cases"][i]["ranked"]:
                        state = "no_candidate"
                    elif any(r["outcome"] not in ("ok", "baseline") for r in votes):
                        state = "invalid_vote"
                    else:
                        state = "agreed" if link else "no_agreement"
                    rows[key] = individual(key, ref, frozen["cases"][i], width, state,
                                           link[0] if link else None, link, [x["key"] for x in votes])
    require(len(rows) == 25*24, "missing evaluation")
    totals = {}
    for key, row in rows.items():
        method, i = key.rsplit("/", 1)
        name = row["medium"]+"/"+method
        totals.setdefault(name, Counter()).update(
            n=1, missing=int(row["outcome"] == "no_candidate"),
            failed=int(row["outcome"] not in ("no_candidate", "baseline", "ok", "agreed", "no_agreement")),
            **{k: int(row[k]) for k in ("offered_child", "offered_both", "chosen", "answered", "hit", "other")})
    for name, c in totals.items():
        c["hold"] = c["n"]-c["missing"]-c["failed"]-c["answered"]
        require(c["n"] == (16 if name.startswith("real/") else 8) and c["hold"] >= 0 and
                c["answered"] == c["hit"]+c["other"], "inconsistent totals")
    return dict(baseline=truth, rows=list(rows.values()), totals=totals)


def table(rows):
    keys = ["key", "medium", "scene", "outcome", "offered_child", "offered_both", "chosen",
            "answered", "hit", "other", "subject", "link", "target"]

    def field(value):
        if isinstance(value, list):
            return " ".join(x or "-" for x in value)
        return str(int(value)) if isinstance(value, bool) else value or "-"

    lines = ["\t".join(keys)]
    for row in rows:
        values = [field(row[k]) for k in keys]
        require(all("\n" not in x and "\t" not in x and "\r" not in x for x in values), "unsafe field")
        lines.append("\t".join(values))
    return ("\n".join(lines)+"\n").encode("utf8")
