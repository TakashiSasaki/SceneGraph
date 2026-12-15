"""Apply the original public-action scorer and compare QS/GS to both controls."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

import single as s
from single import a, digest, packed, read, require, sha, stream_rows
import assess

ARMS = {"solo":["Q","G"], "augmented":["QD","GD"], s.SCOPE:["QS","GS"]}
SETS = {"individual":[s.SCOPE], "solo":["solo",s.SCOPE], "all":list(ARMS)}
ADDED = [("QD","QS"),("GD","GS"),("Q","QS"),("G","GS"),("QS","GS")]


def verify_rows(rows, cfg, jobs):
    sources = {r["id"]:r for r in cfg["sources"]}
    require(len(rows) == len(jobs) == cfg["count"] and digest(jobs) == cfg["study"], "missing jobs")
    for row, task in zip(rows, jobs, strict=True):
        source = sources[task["unit"]]
        require(row["task"] == task["task_id"] and row["condition"] == task["condition"]
                and row["clip"] == source["clip"] and row["start"] == source["start"]
                and row["grid"] == source["sha256"] == task["image"], "unpaired grid or condition")
        state = row["status"]
        require(state and state not in ("running","planned","pending")
                and (state=="ok" or not row["events"]), "unusable prediction")
        payload = [{k:v for k,v in event.items() if k!="evidence"} for event in row["events"]]
        for obj,event in zip(a.events(dict(events=payload)), row["events"], strict=True):
            require(event["evidence"] == source["views"][obj["view"]], "wrong evidence time")


def load(stage, expected):
    root = s.HERE if stage == s.SCOPE else s.PARENT
    reg = root/"registration"/stage
    where = root/"predictions"/stage
    cfg = read(reg/"config.json")
    jobs = list(stream_rows(reg/"tasks.jsonl"))
    manifest = read(where/"receipt.json")
    require(manifest["job"] == digest(cfg) == expected and cfg["scope"] == stage,
            "different registered input")
    files = manifest["hashes"]
    require(set(files) == {"events.jsonl", "attempts.jsonl.gz"}
            and all(sha(where/name) == value for name,value in files.items()), "archive drift")
    rows = list(stream_rows(where/"events.jsonl"))
    verify_rows(rows, cfg, jobs)
    require(Counter(x["status"] for x in rows) == manifest["outcomes"] and
            Counter(x["condition"] for x in rows) == dict.fromkeys(ARMS[stage],204), "wrong arms")
    return rows, sha(where/"receipt.json")


def contrast(records, left, right):
    """Same units as assess.collect, including only positive last-action queries."""
    for name, field, metric in (("events","matched","events"),("last","hit","last")):
        xs = [r for r in records[name] if r["condition"] == left]
        ys = [r for r in records[name] if r["condition"] == right]
        for x,y in zip(xs, ys, strict=True):
            if name == "events":
                unit = x["key"]
                require(unit == y["key"], "different public action")
            else:
                unit = x["clip"]+"/"+x["item"]
                require(unit == y["clip"]+"/"+y["item"] and x["relevant"] == y["relevant"],
                        "different last-action question")
                if not x["relevant"]:
                    continue
            yield dict(a=left, b=right, metric=metric, unit=unit, left=x[field], right=y[field],
                       change=y[field]-x[field])


def collect(arms, outputs, truth):
    summary, records = assess.collect(arms, outputs, truth)
    for left, right in ADDED:
        if left in arms and right in arms:
            records["paired"].extend(contrast(records, left, right))
    buckets = defaultdict(Counter)
    for row in records["paired"]:
        pair = row["a"]+"/"+row["b"]+"/"+row["metric"]
        bucket = buckets[pair]
        key = ("gain" if row["right"] else "neither") if not row["left"] else (
            "kept" if row["right"] else "loss")
        bucket[key] += 1
    summary["comparisons"] = {k:dict(n=sum(x.values()), kept=x["kept"], gain=x["gain"], loss=x["loss"],
                                      neither=x["neither"], delta=x["gain"]-x["loss"])
                              for k,x in buckets.items()}
    summary["paired"] = Counter(f'{x["a"]}/{x["b"]}/{x["metric"]}/{x["change"]:+d}'
                                for x in records["paired"])
    return summary, records


def main(scope, save):
    cfg, _ = s.config(verify_models=False)
    keys = dict(cfg["controls"], individual=digest(cfg))
    predictions, arms, sources = [], [], {}
    for stage in SETS[scope]:
        rows, sources[stage] = load(stage, keys[stage])
        predictions.extend(rows)
        arms.extend(ARMS[stage])
    summary, results = collect(arms, predictions, assess.refs())
    require(all(x["labels"] == 78 and x["queries"] == 100 for x in summary["summary"].values()),
            "different public subset")
    files = {name+".jsonl":b"".join(packed(row)+b"\n" for row in lines)
             for name,lines in results.items()}
    receipt = dict(**summary, sources=sources, registration=digest(cfg), script=sha(Path(__file__)),
                   scorer=sha(Path(assess.__file__)), reference=sha(assess.TRUTH),
                   alignment=sha(a.MEDIA/"alignment.json"), verifier=sha(a.MEDIA/"alignment.py"),
                   scipy=assess.scipy.__version__, hashes={name:digest(raw) for name,raw in files.items()})
    files["summary.json"] = packed(receipt)+b"\n"
    for name, data in files.items():
        s.local(s.HERE/"assessment"/scope/name, data, save)
    print(digest(files["summary.json"]), summary["comparisons"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope", choices=SETS)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    main(args.scope, args.save)
