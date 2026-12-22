"""Rebuild the offline 24-photo comparison from the verified requests and replies."""
import argparse
import json
import re

import locate as trial
from locate import DIR, HERE, OUTPUT, PLAN, ROOT, S, log, require, src

TEMPLATE = HERE/"locate_view.html"


def cases(panel, design, report):
    lock = log.read(S/"evaluation/lock.json")
    refs = {x["id"]: x for x in src.checked_rows(S/"evaluation/reference.jsonl", lock["reference"])}
    questions = {x["image"]: x for x in src.checked_rows(S/"evaluation/queries.jsonl", lock["queries"])
                 if x["kind"] == "where"}
    catalog = {x["id"]: x for x in src.checked_rows(S/"panel/catalog.jsonl",
                                                    log.read(S/"panel/selection.json")["metadata"])}
    by_task = {r["task"]: r for r in report["calls"]}
    grouped = {i: {} for i in panel}
    for row in report["rows"]:
        method, i = row["key"].rsplit("/", 1)
        require(method not in grouped[i], "duplicate result "+row["key"])
        rec = {k: row[k] for k in ("link", "subject", "hit", "outcome", "offered_child", "offered_both")}
        task = row["task"]
        if isinstance(task, str):
            call = by_task[task]
            require(re.fullmatch("[0-9a-f]{32}", call["attempt"]), "bad attempt")
            rec.update(task=task, attempt=call["attempt"], reason=call["reason"])
        grouped[i][method] = rec

    result = {}
    for i, p in sorted(panel.items()):
        q, meta, f = questions[i], catalog[i], design["cases"][i]
        require(len(grouped[i]) == 25, "incomplete photo "+i)
        require(re.fullmatch(r"[a-zA-Z0-9_./-]+", meta["credits"]) and
                ".." not in meta["credits"] and not meta["credits"].startswith("/"), "bad attribution")
        ref = report["baseline"][i]
        nodes = refs[i]["nodes"]
        pair = [dict(name=nodes[k]["name"], box=nodes[k]["bbox"]) for k in q["path"][:2]]
        require(len(pair) == 2 and ref["target"][1] == q["predicates"][0], "bad reference")
        require(p["photo"]["path"].startswith((".local/data/", "experiments/016/.local/")) and
                re.fullmatch(r"[a-zA-Z0-9_./-]+", p["photo"]["path"]) and
                ".." not in p["photo"]["path"], "unexpected image path")
        result[i] = dict(q=q["ja"], scene=p["scene"], medium=p["medium"], reference=pair,
                         target=ref["target"], ranked=f["ranked"], shown=f["shown"],
                         nodes={n["id"]: dict(box=n["bbox"], name=n["label"]) for n in p["nodes"]},
                         photo=p["photo"]["path"], size=meta["size"], asset=meta["asset"],
                         credits=meta["credits"], methods=grouped[i])
    require(len(result) == 24 and len(by_task) == 140, "incomplete review")
    return result


def render(data):
    template = TEMPLATE.read_text(encoding="utf8")
    require(template.count("@@PANEL@@") == 1, "template placeholder")
    # Keep model and dataset text inside an inert JSON element, including any closing tags.
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True)
    return template.replace("@@PANEL@@", payload.replace("<", r"\u003c")).encode("utf8")


def build(folder, check):
    panel = src.inputs()
    frozen, jobs = src.design(panel)
    require(log.read(PLAN) == frozen, "input design mismatch")
    cfg = trial.config(frozen, log.read(folder/"manifest.json")["config"]["threads"])
    report = trial.evaluate(folder, cfg, panel, frozen, jobs)
    require(report == log.read(folder/"comparison.json"), "comparison mismatch")
    if check:
        trial.materialize(DIR/"trials.tsv", trial.score.table(report["rows"]), False)
    return render(dict(photos=cases(panel, frozen, report), totals=report["totals"], run=folder.name))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--check", action="store_true", help="compare the published first trial with Git")
    args = cli.parse_args()
    require(re.fullmatch("[A-Za-z0-9_-]{1,21}", args.label), "bad label")
    require(not args.check or args.label == "first", "compare only the first trial with Git")
    folder = OUTPUT/("cpu-locate-"+args.label)
    require(folder.resolve() == folder, "redirected trial")
    # Both possible locations are three levels below ROOT, so links also work offline.
    dest = DIR if args.check else ROOT/".local/location-review"/folder.name
    require(dest.resolve() == dest, "redirected output")
    body = build(folder, args.check)
    if not args.check:
        dest.mkdir(parents=True, exist_ok=True)
    trial.materialize(dest/"review.html", body, not args.check)
    print("verified 24 photos, 140 requests, 600 decisions", log.digest(body))
    print((dest/"review.html").relative_to(ROOT))


if __name__ == "__main__":
    main()
