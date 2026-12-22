"""Test the first spatial link after CPU detection. Verify both source trials before reuse."""
import argparse
from collections import Counter
from pathlib import Path
import re

import location_detector as det
from location_detector import ROOT, OUTPUT, log, require, src, locate

DIR = src.DIR / "linked"
PLAN = DIR / "PLAN.md"
ORIGINAL = OUTPUT / "cpu-locate-first"


def folder_for(prefix, label):
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,21}", label or ""), "invalid label")
    folder = OUTPUT / (prefix + label)
    require(folder.resolve() == folder, "redirected trial")
    return folder


def original(panel):
    frozen, jobs = src.design(panel)
    require(frozen == log.read(src.PLAN) and ORIGINAL.resolve() == ORIGINAL, "different baseline")
    cfg = locate.config(frozen, 4)
    previous = locate.evaluate(ORIGINAL, cfg, panel, frozen, jobs)
    require(previous == log.read(ORIGINAL / "comparison.json"), "baseline comparison changed")
    locate.materialize(src.DIR / "trials.tsv", locate.score.table(previous["rows"]), False)
    return previous, jobs


def detector(panel, folder):
    jobs = det.requests(panel)
    require(jobs == log.read(det.DESIGN), "different DINO queries")
    cfg = det.config(log.read(folder / "manifest.json")["config"]["threads"])
    report = det.replay(folder, panel, jobs, cfg)
    require(report == log.read(folder / "comparison.json"), "changed detector comparison")
    return report


def requests(panel, report, old_jobs, fresh):
    """Only share identical images, instructions and settings within a single model."""
    graphs = report["graphs"]
    after = {i: dict(p, nodes=g["nodes"], edges=g["edges"], graph=log.digest(g))
             for i, p in panel.items() for g in [graphs[i]]}
    frozen, jobs = src.design(after)
    specs = report["payloads"]
    require(frozen["calls"] == specs["requests"] and frozen["cells"] == specs["cells"],
            "detector and language input designs differ")
    keyed = {(m["model"], m["payload"]): k for k, (m, _, _) in old_jobs.items()}
    keep, new = {}, {}
    for tid, (meta, spec, raw) in jobs.items():
        old = keyed.get((meta["model"], meta["payload"]))
        if old is not None and not fresh:
            prev, old_spec, old_raw = old_jobs[old]
            require(old_spec == spec and old_raw == raw and dict(prev, task=tid) == meta, "unsafe reuse")
            keep[tid] = old
        else:
            new[tid] = jobs[tid]
    require(len(jobs) == specs["cpu"] and len(keep) == (0 if fresh else specs["shared"]),
            "wrong reuse count")
    return frozen, keep, new


def config(previous, report, source, frozen, keep, new, threads, fresh):
    require(threads > 0 and (fresh or threads == 4), "use --fresh for other thread counts")
    cfg = locate.config(frozen, threads)
    for p in (PLAN, Path(__file__).resolve(), Path(det.__file__).resolve()):
        cfg["files"][p.relative_to(ROOT).as_posix()] = log.sha(p)
    return dict(cfg, subtrial="links-after-cpu-dino", previous=log.digest(previous),
                detector=source.name, detector_digest=log.digest(report), fresh=fresh,
                reused=keep, new=list(new))


def join(calls, previous, cfg):
    """Keep the original attempt and trial ID with each selected answer."""
    old = {c["task"]: c for c in previous["calls"]}
    bank = {k: dict(old[t], task=k, original_task=t, reused=True) for k, t in cfg["reused"].items()}
    require([c["task"] for c in calls] == cfg["new"] and not set(bank).intersection(cfg["new"]),
            "missing, reordered or duplicate calls")
    bank.update({c["task"]: dict(c, original_task=None, reused=False) for c in calls})
    return bank


def changed(before, after):
    if before["hit"] != after["hit"]:
        return "gain" if after["hit"] else "loss"
    return "both" if after["hit"] else "neither"


def compare(previous, report, frozen, answers):
    """Match each prediction to its own detector's IDs and then pair the scores by question."""
    require(set(answers) == {m["task"] for m in frozen["calls"]}, "wrong answer set")
    pairs = {p["photo"]: p for p in report["pairs"]}
    base = {r["key"]: r for r in previous["rows"]}
    refs = {}
    scored = []
    for i, ref in previous["baseline"].items():
        pair = pairs[i]
        require(ref["original"] == pair["gpu"]["where"], "old baseline differs")
        query = pair["cpu"]["where"]
        s, o = query["expected"][:2]
        truth = dict(ref, target=[s, ref["target"][1], o])
        refs[i] = truth
        case = frozen["cases"][i]
        require(query["candidate_order"] == case["ranked"] and pair["cpu"]["shown"] == case["shown"],
                "new candidates differ from detector")
        first = next(iter(case["ranked"]), None)
        guide = ([query["reported"][0], query["relations"][0], query["reported"][1]]
                 if query["guide"] else None)
        row = locate.score.individual("D/1/geometry/"+i, truth, case, 1,
                                      "baseline" if first else "no_candidate", first, guide, None)
        require(row["hit"] == query["first"], "detector baseline differs")
        scored.append(row)
    for cell in frozen["cells"]:
        i, tid = cell["photo"], cell["task"]
        rec = answers.get(tid)
        case = frozen["cases"][i]
        require((rec is None) == (not case["ranked"]), "incomplete answer set")
        response = (rec or {}).get("choice") or {}
        scored.append(locate.score.individual(cell["cell"], refs[i], case, cell["width"],
                                             rec["outcome"] if rec else "no_candidate",
                                             response.get("subject"), response.get("link"), tid))
    require(len({r["key"] for r in scored}) == len(scored) == 216, "incomplete pairs")
    rows, totals = [], {}
    for row in scored:
        k = row["key"]
        prior = base[k]
        rec = answers.get(row["task"])
        origin = ("geometry" if k.startswith("D/") else "missing" if rec is None else
                  "shared" if rec["reused"] else "new")
        diff = changed(prior, row)
        rows.append(dict(key=k, medium=row["medium"], scene=row["scene"], status=diff, source=origin,
                         before=prior, after=row))
        name = row["medium"]+"/"+k.rsplit("/", 1)[0]
        c = totals.setdefault(name, Counter())
        c.update([diff, origin])
        c.update(n=1, prior=int(prior["hit"]), hit=int(row["hit"]), answered=int(row["answered"]),
                 opportunity=int(row["offered_both"]), invalid=int(row["outcome"] not in
                 ("no_candidate", "ok", "baseline")))
    for name, c in totals.items():
        require(c["hit"] == c["prior"] + c["gain"] - c["loss"] and
                c["n"] == (16 if name.startswith("real/") else 8), "bad paired totals")
    return rows, totals

def table(rows):
    keys = ["key", "medium", "scene", "source", "status"]
    fields = ["offered_both", "outcome", "target", "link", "hit", "task"]
    columns = keys + [m+"_"+k for m in ("before", "after") for k in fields]
    lines = ["\t".join(columns)]

    def fmt(value):
        if isinstance(value, list):
            return " ".join(x or "-" for x in value)
        if isinstance(value, bool):
            return str(int(value))
        return value or "-"

    for r in rows:
        parts = [r[k] for k in keys] + [fmt(r[m][k]) for m in ("before", "after") for k in fields]
        require(not any(set(s) & set("\t\n\r") for s in parts), "wrong TSV fields")
        lines.append("\t".join(parts))
    return ("\n".join(lines)+"\n").encode("utf8")


def evaluate(folder, cfg, frozen, new, previous, report):
    calls = locate.verify(folder, cfg, frozen, new)
    bank = join(calls, previous, cfg)
    rows, totals = compare(previous, report, frozen, bank)
    return dict(config_sha256=log.digest(cfg), calls=calls, selected=bank, rows=rows, totals=totals)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", nargs="?")
    cli.add_argument("--detector", default="first", help="completed cpu-detector label")
    cli.add_argument("--threads", type=int, default=4)
    cli.add_argument("--fresh", action="store_true", help="recompute all distinct requests for this trial")
    cli.add_argument("--compare", action="store_true")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    require(not args.compare or (args.verify and args.label == "first" and args.detector == "first"),
            "compare the published trial with first --verify --compare")
    folder = (folder_for("cpu-linked-", args.label) if args.label or args.verify or args.prepare_only else None)
    source = folder_for("cpu-detector-", args.detector)
    panel = src.inputs()
    previous, old_jobs = original(panel)
    report = detector(panel, source)
    if args.verify:
        saved = log.read(folder/"manifest.json")["config"]
        require(not args.fresh or saved["fresh"], "selected trial used recorded responses")
        args.threads, args.fresh = saved["threads"], saved["fresh"]
    frozen, keep, new = requests(panel, report, old_jobs, args.fresh)
    cfg = config(previous, report, source, frozen, keep, new, args.threads, args.fresh)
    print("verified 24 photos, 456 CPU detector calls, 140 earlier replies; shared", len(keep),
          "new", len(new), "design", cfg["design"], flush=True)
    if not folder:
        return
    if args.verify:
        locate.materialize(folder/"design.json", log.packed(frozen)+b"\n", False)
        result = evaluate(folder, cfg, frozen, new, previous, report)
    else:
        with log.lock(OUTPUT/"runner.lock"), log.lock(folder/"writer.lock"):
            if new:
                locate.setup({"cpu", *(m["model"] for m, _, _ in new.values())}, offline=True)
            journal = locate.prepare(folder, cfg, new)
            locate.materialize(folder/"design.json", log.packed(frozen)+b"\n", True)
            if args.prepare_only:
                return
            locate.infer(journal, frozen, new, args.threads)
            result = evaluate(folder, cfg, frozen, new, previous, report)
            locate.materialize(folder/"comparison.json", log.packed(result)+b"\n", True)
            locate.materialize(folder/"pairs.tsv", table(result["rows"]), True)
    require(log.read(folder/"comparison.json") == result, "changed saved comparison")
    body = table(result["rows"])
    # The CPU archive contains raw records. The derived TSV is published once in Git.
    if (folder/"pairs.tsv").exists() or not args.verify:
        locate.materialize(folder/"pairs.tsv", body, False)
    if args.compare:
        locate.materialize(DIR/"trials.tsv", body, False)
    print("verified 216 paired decisions", log.digest(body), "comparison", log.digest(result))


if __name__ == "__main__":
    main()
