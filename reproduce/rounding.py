"""Re-evaluate identical questions at three coordinate precisions. CPU only."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import csv
import io
import json
from pathlib import Path

import detector_inputs
import linked
import linked_changes

from linked import OUTPUT, ROOT, locate, log, require, src

DIR = linked.DIR / "rounding"
PLAN = DIR / "PLAN.md"
PIN = DIR / "registration.json"
PRECISIONS = (5, 3, 2)
SIDES = ("gpu", "cpu")


def sources():
    panel = src.inputs()
    previous, old_jobs = linked.original(panel)
    source = OUTPUT/"cpu-detector-first"
    detector = linked.detector(panel, source)
    frozen, keep, new = linked.requests(panel, detector, old_jobs, False)
    require(not keep and len(new) == 140, "different earlier detector replay")
    cfg = linked.config(previous, detector, source, frozen, keep, new, 4, False)
    folder = OUTPUT/"cpu-linked-first"
    locate.materialize(folder/"design.json", log.packed(frozen)+b"\n", False)
    report = linked.evaluate(folder, cfg, frozen, new, previous, detector)
    require(report == log.read(folder/"comparison.json"), "reference run changed")
    locate.materialize(linked.DIR/"trials.tsv", linked.table(report["rows"]), False)
    graphs = detector["graphs"]
    cases = {"gpu": log.read(src.PLAN)["cases"], "cpu": frozen["cases"]}
    nodes = {"gpu": panel, "cpu": graphs}
    jobs = {"gpu": old_jobs, "cpu": new}
    return report, detector, cases, nodes, jobs


def collapsed(spec):
    items = json.loads(spec["prompt"].rsplit(" Candidates: ",1)[1])
    return [o["id"] for o in items for a,b,c,d in [o["xyxy"]] if a >= c or b >= d]


def add_job(bank, jobs, task, meta, spec, image):
    token = meta["model"], meta["payload"]
    old = bank.setdefault(token, task)
    if old == task:
        require(task not in jobs, "repeated key")
        jobs[task] = (meta, spec, image)
    else:
        prior, before, raw = jobs[old]
        require(before == spec and image == raw and prior["subjects"] == meta["subjects"]
                and prior["image"] == meta["image"], "unsafe sharing")
    return old


def design(report, detector, cases, nodes, previous):
    # Task IDs alone identify earlier inputs. No prior choice, target or score enters a request.
    indices = {r["key"]: r for r in report["rows"]}
    all_cases = {f"{side}-{i}": c for side in SIDES for i,c in cases[side].items()}
    jobs, bank, cells = {}, {}, []
    for model in src.MODELS:
        for digits in PRECISIONS:
            for photo in sorted(cases["gpu"]):
                source_key = f"{model}/3/ids/{photo}"
                for side, marker in zip(SIDES, ("before","after"), strict=True):
                    unit = f"{side}-{photo}"
                    key = f"{model}/{digits}/{unit}"
                    ref = indices[source_key][marker]
                    prior = ref["task"]
                    item = all_cases[unit]
                    require(bool(prior) == bool(item["ranked"]), "candidate mismatch")
                    task = None
                    flat = []
                    if prior:
                        old, spec, raw = previous[side][prior]
                        require((old["model"], old["photo"], old["form"], old["subjects"]) ==
                                (model, photo, "ids", item["ranked"][:3]), "incorrect reference")
                        objects = {n["id"]: n for n in nodes[side][photo]["nodes"]}
                        chosen = detector_inputs.variants(item, spec, objects)[str(digits)]
                        payload = src.payload_sha(chosen, raw)
                        if digits == 5:
                            require(chosen == spec and payload == old["payload"], "control changed")
                        flat = collapsed(chosen)
                        meta = dict(old, photo=unit, task=key, payload=payload, spec=log.digest(chosen))
                        task = add_job(bank, jobs, key, meta, chosen, raw)
                        require(item["shown"] == all_cases[jobs[task][0]["photo"]]["shown"]
                                and jobs[task][0]["photo"].split("-", 1)[1] == photo,
                                "different candidate interpretation")
                    cells.append(dict(cell=key, model=model, digits=digits, side=side, photo=photo,
                                      source=source_key, prior=prior, task=task, collapsed=flat))
    # Controls first. Interleave the rounded variants per model in reproducible order.
    order = sorted(jobs, key=lambda t: (src.MODELS.index(jobs[t][0]["model"]),
                                        t.split("/")[1] != "5", log.digest(["round-v1",t])))
    jobs = {t:jobs[t] for t in order}
    require(len(cells) == len({c["cell"] for c in cells}) == 288, "wrong cell set")
    frozen = dict(source="paired-location-coordinate-replay", cases=all_cases, cells=cells,
                  calls=[m for m,_,_ in jobs.values()], detector=log.digest(detector),
                  baseline=log.digest(report))
    require(sum(c["task"] is None for c in cells) == 60
            and sum(t.split("/")[1] == "5" for t in jobs) == 76, "wrong control count")
    return frozen, jobs


def registration(frozen):
    return dict(design=log.digest(frozen), sources=[frozen["detector"],frozen["baseline"]],
                protocol=log.sha(PLAN), code=log.sha(Path(__file__)),
                slots=len(frozen["cells"]), missing=sum(c["task"] is None for c in frozen["cells"]),
                distinct=len(frozen["calls"]),
                by_model=dict(Counter(r["model"] for r in frozen["calls"])),
                collapsed=sum(bool(c["collapsed"]) for c in frozen["cells"]))


def config(frozen, threads):
    cfg = locate.config(frozen, threads)
    for p in [PLAN, PIN, *(Path(x.__file__) for x in (linked, linked.det, linked_changes, detector_inputs)),
              Path(__file__)]:
        p = p.resolve()
        cfg["files"][p.relative_to(ROOT).as_posix()] = log.sha(p)
    return dict(cfg, subtrial="coordinate-rounding", new=[m["task"] for m in frozen["calls"]])


def score(frozen, baseline, detector, calls):
    answers = {c["task"]:c for c in calls}
    require(list(answers)==[m["task"] for m in frozen["calls"]] and len(answers)==len(calls),
            "unexpected selection")
    originals = {r["key"]:r for r in baseline["rows"]}
    matches = {r["photo"]:r["alignment"]["mapping"] for r in detector["pairs"]}
    decisions, rows, totals = {}, [], defaultdict(Counter)
    for slot in frozen["cells"]:
        side, model, digits, photo = (slot[k] for k in ("side","model","digits","photo"))
        group = model, photo, side, digits
        row = originals[slot["source"]]["before" if side == "gpu" else "after"]
        case = frozen["cases"][side+"-"+photo]
        record = answers.get(slot["task"])
        require(bool(record) == bool(case["ranked"]), "missing answer")
        choice = (record or {}).get("choice") or {}
        outcome = record["outcome"] if record else "no_candidate"
        verdict = locate.score.individual(row["key"], row, case, 3, outcome, choice.get("subject"),
                                          choice.get("link"), slot["task"])
        require(group not in decisions, "repeated decision")
        decisions[group] = verdict
        control = decisions[model,photo,side,5]
        ref = row if digits == 5 else control
        delta = linked.changed(ref, verdict)
        change = (linked_changes.difference(ref, verdict, {k:k for k in case["shown"]})
                  if record else "missing")
        named = dict(cell=slot["cell"],medium=row["medium"],photo=photo,side=side,model=model,digits=digits,
                     task=slot["task"],collapsed=slot["collapsed"],outcome=outcome,subject=verdict["subject"],
                     link=verdict["link"],target=row["target"],hit=verdict["hit"],change=change,score=delta,
                     same_input=False,paired=None)
        if side == "cpu" and record:
            other = decisions[model,photo,"gpu",digits]
            named["same_input"] = other["task"] == slot["task"]
            named["paired"] = linked_changes.difference(other, verdict, matches[photo])
        rows.append(named)
        stat = totals[f'{row["medium"]}/{model}/{side}/{digits}']
        stat.update([delta])
        stat.update(n=1, hit=int(verdict["hit"]), prior=int(ref["hit"]), answer=int(verdict["answered"]),
                    missing=int(not record), invalid=int(bool(record) and outcome != "ok"),
                    agreement=int(change == "unchanged"), shared=int(named["same_input"]),
                    collapsed=int(bool(slot["collapsed"])))
    require(len(totals)==24 and len(rows)==288, "wrong evaluation count")
    for key, stat in totals.items():
        require(stat["n"] == (16 if key.startswith("real/") else 8)
                and stat["prior"]+stat["gain"]-stat["loss"]==stat["hit"], "wrong paired score")
    return rows, dict(totals)


def table(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: (" ".join(t or "-" for t in v) or "-" if isinstance(v,list)
                             else "-" if v is None else int(v) if isinstance(v,bool) else v)
                         for k,v in row.items()})
    return out.getvalue().encode("utf8")


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", nargs="?")
    cli.add_argument("--compare", action="store_true")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    require(not args.compare or (args.verify and args.label=="first"), "use first --verify --compare")
    require(args.label or not (args.prepare_only or args.verify), "supply a run label")
    baseline, detector, cases, nodes, previous = sources()
    frozen, jobs = design(baseline, detector, cases, nodes, previous)
    info = registration(frozen)
    require(log.read(PIN) == info, "changed registration")
    print("verified", info, flush=True)
    if not args.label and not args.prepare_only and not args.verify:
        return
    folder = linked.folder_for("cpu-round-", args.label)
    cfg = config(frozen, 4)
    with ExitStack() as locks:
        if args.verify:
            locate.materialize(folder/"design.json", log.packed(frozen)+b"\n", False)
        else:
            locks.enter_context(log.lock(OUTPUT/"runner.lock"))
            locks.enter_context(log.lock(folder/"writer.lock"))
            locate.setup({"cpu","G","Q"}, offline=True)
            j = locate.prepare(folder, cfg, jobs)
            locate.materialize(folder/"design.json", log.packed(frozen)+b"\n", True)
            if args.prepare_only:
                return
            locate.infer(j, frozen, jobs, 4)
        calls = locate.verify(folder, cfg, frozen, jobs)
        rows, totals = score(frozen, baseline, detector, calls)
        report = dict(config_sha256=log.digest(cfg), calls=calls, rows=rows, totals=totals)
        locate.materialize(folder/"comparison.json", log.packed(report)+b"\n", not args.verify)
        if args.compare:
            locate.materialize(DIR/"trials.tsv", table(rows), False)
        print("verified", len(rows), "decisions",log.digest(table(rows)), "comparison",log.digest(report))


if __name__=="__main__":
    run()
