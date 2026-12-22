"""A paired 2x2 CPU trial of shorter labels and repeat penalty on 24 storage scenes."""
import argparse
from contextlib import ExitStack
from pathlib import Path

import brief
from brief import audit, inv, log, pools, src, locate, require, folder_for, ROOT, OUTPUT

DIR = inv.DIR / "penalty"
PIN = DIR / "registration.json"
OLD = OUTPUT / "cpu-brief-first"
ARMS = ("original", "brief", "penalty", "both")
FIELDS = ("ok nodes box typed both hits reverse other_parent detected_requested both_requested "
          "offered first full lists count_ok members_ok opaque claims").split()


def design():
    before, base = inv.design()
    short, jobs = brief.design()
    require(brief.registration(short) == log.read(brief.PIN), "changed short instruction")
    pending = {}
    for model in inv.MODELS:
        ordered = sorted((k for k in jobs if k.startswith(model + "/")),
                         key=lambda k: log.digest([model, jobs[k][0]["photo"]]))
        require(len(ordered) == 24, "need 24 images per model")
        for i, anchor in enumerate(ordered):
            for arm in (ARMS[2:] if i % 2 == 0 else ARMS[2:][::-1]):
                meta, spec, raw = (base if arm == "penalty" else jobs)[anchor]
                require(spec["settings"]["repeat_penalty"] == 1.0 and meta["cap"] == 24
                        and raw == base[anchor][2] == jobs[anchor][2], "wrong baseline")
                update = dict(spec, settings=dict(spec["settings"], repeat_penalty=1.1))
                key = f'{model}/{arm}/{meta["photo"]}'
                changed = dict(meta, task=key, arm=arm, anchor=anchor, prior_payload=meta["payload"],
                               spec=log.digest(update), payload=inv.payload_sha(update, raw))
                pending[key] = changed, update, raw
    payloads = [meta["payload"] for batch in (base, jobs, pending) for meta, _, _ in batch.values()
                if meta["cap"] == 24]
    require(len(pending) == 96 and len(payloads) == len(set(payloads)) == 192, "request collision")
    return dict(source="inventory-penalty", original=log.digest(before), brief=log.digest(short),
                calls=[item[0] for item in pending.values()]), pending


def registration(frozen):
    paths = [DIR/"PLAN.md", Path(__file__), Path(brief.__file__), brief.PIN, brief.PLAN,
             brief.SOURCE, Path(audit.__file__), audit.SIGNAL_FILE, inv.PLAN]
    return dict(calls=len(frozen["calls"]), design=log.digest(frozen), arms=list(ARMS),
                files={p.resolve().relative_to(ROOT).as_posix(): log.sha(p) for p in paths})


def config(frozen):
    cfg = inv.config(frozen, 4)
    cfg["files"].update(registration(frozen)["files"])
    cfg["files"][PIN.relative_to(ROOT).as_posix()] = log.sha(PIN)
    return cfg


def controls():
    original = audit.original()
    frozen, jobs = brief.design()
    short = brief.evaluate(OLD, brief.config(frozen, original), jobs, original)
    require(short == log.read(OLD / "comparison.json"), "different brief control")
    return original, short


def match(jobs, groups):
    for k, (meta, _, _) in jobs.items():
        arm = meta["arm"]
        anchor = meta["anchor"]
        prev = groups["original" if arm == "penalty" else "brief"][anchor]
        current = groups[arm][anchor]
        require(meta["prior_payload"] == prev["payload"] and current["task"] == k and
                current["payload"] == meta["payload"], "wrong paired inputs")
    attempts = [v["attempt"] for g in groups.values() for v in g.values()]
    require(len(attempts) == len(set(attempts)) == 192, "missing or reused attempt")


def evaluate(folder, cfg, jobs, base, short):
    calls = inv.verify(folder, cfg, jobs)
    signals = audit.measure(folder, calls)
    previous = [r for r in base["calls"] if r["task"].split("/")[1] == "24"]
    fixed = [r for r in base["calls"] if r["task"].split("/")[1] == "12"]
    groups = dict(original={r["task"]: r for r in previous}, brief={r["task"]: r for r in short["calls"]},
                  penalty={}, both={})
    for call in calls:
        meta = jobs[call["task"]][0]
        groups[meta["arm"]][meta["anchor"]] = call
    match(jobs, groups)
    flags = {r["attempt"]: r for r in audit.measure(audit.ORIGINAL, previous) + short["signals"] + signals}
    scores = dict(original=base, brief=short)
    panel = src.inputs()
    for arm in ARMS[2:]:
        updated = [dict(r, task=k) for k, r in groups[arm].items()]
        result = pools.compare(pools.prepare(panel, fixed + updated))
        brief.paired(base, result)  # Assert the DINO and 12-object controls are unchanged.
        scores[arm] = result
    attempts, trials, summary = [], [], []
    for arm in ARMS:
        result = scores[arm]
        for anchor, r in sorted(groups[arm].items()):
            flag = flags[r["attempt"]]
            model, _, photo = anchor.split("/")
            item = result["rows"][f"{model}24/{photo}"]
            require(flag["task"] == r["task"] and flag["outcome"] == r["outcome"], "signal drift")
            attempts.append(dict(medium=item["medium"], model=model, photo=photo, variant=arm,
                                 **{k: flag[k] for k in ("outcome", "field", "label_number", "main", "length",
                                                        "remaining", "tokens")}, seconds=r["seconds"],
                                 nodes=len(r["nodes"]), attempt=r["attempt"]))
        for source in brief.ARMS:
            for medium in pools.SPLITS:
                totals = result["totals"][medium + "/" + source]
                summary.append(dict(medium=medium, source=source, variant=arm, n=totals["n"],
                                    **{k: totals.get(k, 0) for k in FIELDS}))
            for i in range(1, 25):
                photo = f"p{i:02d}"
                key = source + "/" + photo
                row = result["rows"][key]
                if source == "D":
                    require(row == base["rows"][key], "changed fixed detector")
                trials.append(dict(medium=row["medium"], photo=photo, source=source, variant=arm,
                                   stage=row["stage"], **{k: row["counts"].get(k, 0) for k in FIELDS}))
    require((len(attempts), len(trials), len(summary)) == (192, 672, 56), "incomplete comparison")
    fresh = {a: {k: v for k, v in scores[a]["rows"].items() if k.split("/")[0] in brief.ARMS}
             for a in ARMS[2:]}
    candidates = {a: {k: v for k, v in scores[a]["pools"].items() if k.split("/")[0] in brief.ARMS}
                  for a in ARMS[2:]}
    return dict(config_sha256=log.digest(cfg), original=log.digest(base), brief=log.digest(short),
                calls=calls, signals=signals, attempts=attempts, trials=trials, totals=summary,
                pools=candidates, rows=fresh)


def tables(report):
    return {name+".tsv": audit.table(report[key]) for name, key in
            (("calls", "attempts"), ("trials", "trials"), ("totals", "totals"))}


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", nargs="?")
    cli.add_argument("--compare", action="store_true")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    require(args.label or not (args.verify or args.prepare_only), "need a trial label")
    require(not args.compare or (args.verify and args.label == "first"), "use first --verify --compare")
    frozen, jobs = design()
    require(registration(frozen) == log.read(PIN), "changed registration")
    print(len(jobs), "new inputs", log.digest(frozen), flush=True)
    if not args.label:
        return
    folder = folder_for("cpu-penalty-", args.label)
    cfg = config(frozen)
    base, short = controls()
    with ExitStack() as locks:
        if not args.verify:
            locks.enter_context(log.lock(OUTPUT/"runner.lock"))
            locks.enter_context(log.lock(folder/"writer.lock"))
            inv.setup({"G", "Q", "cpu"}, offline=True)
            journal = inv.prepare(folder, cfg, jobs)
        locate.materialize(folder/"design.json", log.packed(frozen)+b"\n", not args.verify)
        if args.prepare_only:
            return
        if not args.verify:
            inv.infer(journal, jobs, 4)
        report = evaluate(folder, cfg, jobs, base, short)
        locate.materialize(folder/"comparison.json", log.packed(report)+b"\n", not args.verify)
        if args.compare:
            for name, data in tables(report).items():
                locate.materialize(DIR/name, data, False)
    print(len(report["attempts"]), "requests including controls", len(report["trials"]),
          "graph rows", log.digest(report))


if __name__ == "__main__":
    run()
