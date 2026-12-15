"""Register only schedules, no live run or queue."""
import argparse
from collections import Counter
from contextlib import closing
import csv
import io
from pathlib import Path
import os
import run_dino as w
from run_dino import ARMS, BOX, EXP, HERE, PARTS, PLAN, RUNS, check, digest, packed, sha, s


def encode(rows):
    buf = io.StringIO()
    out = csv.DictWriter(buf, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return buf.getvalue().encode()


def load(path):
    with path.open(encoding="utf8", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t"))


def design():
    check(len(w.r.VOCAB) == len(set(w.r.VOCAB)) == 5 and w.sha(w.d.ASSETS) ==
          "3fec8603d1027bd9a3e3b74746a6a56cac74999446ba1658b5c56e1736c377f7", "changed detector")
    stages = EXP/"frame_stage/plan"
    previously = {(x["dataset"], x["clip_id"], x["part"], x["model"]):x for x in load(stages/"runs.tsv")}
    methods = {(x["dataset"],x["clip"],x["selection"]):x for x in load(stages/"methods.tsv")}
    declared = {r["condition_id"] for r in load(EXP/"conditions.tsv") if r["stage"] == "record"
                and r["split"] == "development" and r["recognition"] == "R2"}
    schedules, jobs, totals = [], [], Counter()
    for (ds, clip), entries in s.groups().items():
        counts = Counter()
        for part in PARTS:
            selected = s.choose(ds, clip, part)
            folder = w.location(ds, clip, part)
            new = folder.parent == RUNS
            ids = [w.metadata(x)["id"] for x in selected]
            check(len(ids) == len(set(ids)) > 0, "repeated or empty part")
            for model in "QG":
                row = previously[ds, clip, part, model]
                check(digest(ids) == row["ordered_ids"] and len(ids) == int(row["frames"]), "frame_stage mismatch")
            jobs.append(dict(dataset=ds, clip=clip, part=part, action="run" if new else "verify",
                             path=folder.relative_to(EXP).as_posix(), frames=len(ids), new_queries=5*len(ids) if new else 0,
                             records=2*len(ids), ordered_ids=digest(ids), rows_sha256=digest(selected)))
            counts[part] = len(ids)
        check(sum(counts[k] for k in PARTS[:3]) == len(entries), "partition does not cover K3")
        for method in s.METHODS:
            subset = s.schedule(entries, method)
            mapping = methods[ds, clip, method]
            parts = [p for p in PARTS if p in {s.part(row, method) for row in subset}]
            check(digest([x["frame_id"] for x in subset]) == mapping["input_order"]
                  and digest([x["sha256"] for x in subset]) == mapping["ordered_png"]
                  and "+".join(parts) == mapping["parts"], "selection mismatch")
            for name, suffix in ARMS.items():
                condition = f"development/record/{method}/R2/{suffix}/-/-"
                totals[condition] += len(subset)
                schedules.append(dict(condition_id=condition, condition=name, **mapping))
    check(totals.keys() == declared and len(totals) == 12 and len(jobs) == 56 and len(schedules) == 168,
          "missing conditions")
    new = [x for x in jobs if x["action"] == "run"]
    check(sum(x["frames"] for x in jobs) == 18962 and len(new) == 40
          and sum(x["new_queries"] for x in new) == 81760, "unexpected call count")
    runs, methods = encode(jobs), encode(schedules)
    deps = [*w.scripts(), stages/"runs.tsv", stages/"methods.tsv", EXP/"frame_inputs/reports/lock.json",
            EXP/"conditions.tsv", EXP/"ego_sources.json", EXP/"tum_sources.json", w.d.ASSETS]
    summary = dict(dependencies={Path(os.path.relpath(f, EXP)).as_posix():sha(f) for f in deps},
                   runs=digest(runs), methods=digest(methods), conditions=totals, logical_records=sum(totals.values()),
                   physical_records=sum(x["records"] for x in jobs), new_jobs=len(new),
                   new_queries=sum(x["new_queries"] for x in new), box_parent_configs=w.BOX_CONFIG)
    return {"runs.tsv": runs, "methods.tsv": methods, "lock.json": packed(summary)+b"\n"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--box", action="store_true")
    args = parser.parse_args()
    for name, raw in design().items():
        s.save_or_compare(PLAN/name, raw, args.save)
        print(name, digest(raw), flush=True)
    if args.box:
        from verify_dino import audit
        results = []
        for part in PARTS[:3]:
            _, summary = audit("ego", BOX, part)
            print(summary, flush=True)
            results.append(summary)
        s.save_or_compare(HERE/"control.jsonl", w.lines(results), args.save)


if __name__ == "__main__":
    main()
