"""Choose a direct parent or neighbor using each frozen inventory pool, with identical-call reuse."""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import argparse

import panel_inventory as inv
from panel_inventory import locate, pools, require, OUTPUT, ROOT, log, src, MODELS
import linked

DIR = inv.DIR / "links"
PLAN = DIR / "PLAN.md"
METHODS = ("geometry", "G", "Q")


def inventory(label):
    source = linked.folder_for("cpu-inventory-", label)
    f, jobs = inv.design()
    inv.compare_plan(f, jobs)
    cfg = inv.config(f, log.read(source / "manifest.json")["config"]["threads"])
    report = inv.evaluate(source, cfg, jobs)
    require(report == log.read(source / "comparison.json"), "inventory differs")
    return source, report


def requests(panel, graphs, old_jobs, fresh):
    """Keep all logical decisions even when a model call is shared or no target can be named."""
    images = {i: src.photo_bytes(p["photo"]) for i, p in panel.items()}
    cases, cells, unique, specs = {}, [], {}, {}
    expected = {a + "/" + i for i in panel for a in pools.ARMS}
    require(set(graphs) == expected, "wrong pools")
    for i, photo in sorted(panel.items()):
        for arm in pools.ARMS:
            key = arm + "/" + i
            g = graphs[key]
            require(g["photo"] == i and g["arm"] == arm and g["image"] == log.digest(images[i]),
                    "wrong image or pool")
            view = dict(query=photo["query"], nodes=g["nodes"], edges=g["edges"])
            case = src.candidates(view)
            require(case == g["case"], "different candidates")
            cases[key] = dict(**case, image=g["image"], graph=log.digest(g))
    for model in MODELS:
        for k, case in cases.items():
            g = graphs[k]
            i = g["photo"]
            subjects = case["ranked"][:3]
            key = model + "/" + k
            task = None
            if subjects:
                raw = images[i]
                spec = src.request(model, "ids", subjects, case, dict(query=panel[i]["query"], nodes=g["nodes"]), raw)
                payload = src.payload_sha(spec, raw)
                task = unique.setdefault((model, payload), key)
                if task == key:
                    meta = dict(task=key, model=model, subjects=subjects, form="ids", photo=k,
                                image=g["image"], payload=payload, spec=log.digest(spec))
                    specs[task] = (meta, spec, raw)
                else:
                    m, prev, earlier = specs[task]
                    require(prev == spec and earlier == raw and m["photo"].split("/")[1] == i and
                            m["subjects"] == subjects and cases[m["photo"]]["shown"] == case["shown"],
                            "not an identical request")
            cells.append(dict(photo=i, arm=g["arm"], method=model, pool=k, task=task))
    index = {(m["model"], m["payload"]): tid for tid, (m, _, _) in old_jobs.items()}
    keep, new = {}, {}
    for tid, (m, spec, raw) in specs.items():
        old = index.get((m["model"], m["payload"]))
        if old is None or fresh:
            new[tid] = specs[tid]
        else:
            prior, old_spec, old_raw = old_jobs[old]
            require(prior["photo"] == m["photo"].split("/")[1] and old_spec == spec and old_raw == raw
                    and dict(prior, photo=m["photo"], task=tid) == m, "unsafe sharing with previous trial")
            keep[tid] = old
    require(len(cells) == 624 and len(cases) == 312 and {c["task"] for c in cells if c["task"]} == specs.keys(),
            "incomplete link design")
    return dict(source="inventory-first-link", cases=cases, cells=cells, reused=keep,
                calls=[m for m, _, _ in specs.values()]), keep, new


def config(previous, report, source, frozen, keep, new, threads, fresh):
    require(threads > 0 and (fresh or threads == 4), "use --fresh to change threads")
    cfg = locate.config(frozen, threads)
    for p in (PLAN, Path(__file__), Path(linked.__file__), Path(inv.__file__), Path(pools.__file__)):
        cfg["files"][p.resolve().relative_to(ROOT).as_posix()] = log.sha(p)
    return dict(cfg, subtrial="inventory-links", previous=log.digest(previous), inventory=source.name,
                inventory_digest=log.digest(report), fresh=fresh, reused=keep, new=list(new))


def breakdown(row):
    if row["outcome"] in ("invalid", "http_error", "failed", "interrupted", "truncated"):
        return row["outcome"]
    if row["outcome"] == "no_candidate":
        return "no_candidate"
    if not row["answered"]:
        return "withheld"
    if row["hit"]:
        return "hit"
    if row["target"][0] != row["subject"]:
        return "subject"
    if row["target"][2] != row["link"][2]:
        return "partner"
    return "predicate"


def compare(frozen, report, selected, previous, fresh):
    require(set(selected) == {r["task"] for r in frozen["calls"]}, "missing link calls")
    before = {r["key"]: r for r in previous["rows"]}
    rows, totals, refs = [], defaultdict(Counter), {}
    for k, case in frozen["cases"].items():
        actual = report["rows"][k]
        i, arm = actual["id"], actual["condition"]
        ans = actual["where"]
        require(ans["candidate_order"] == case["ranked"], "subject order")
        truth = dict(target=actual["target"], medium=actual["medium"], scene=actual["scene"])
        refs[k] = truth
        first = next(iter(case["ranked"]), None)
        visible = [ans["reported"][0], ans["relations"][0], ans["reported"][1]] if ans["guide"] else None
        row = locate.score.individual("geometry/" + k, truth, case, 1, "baseline" if first else "no_candidate",
                                      first, visible, None)
        require(row["hit"] == ans["first"], "position rule differs")
        rows.append(dict(row, method="geometry", photo=i, arm=arm, origin="geometry", attempt=None))
    for cell in frozen["cells"]:
        k, i, model = cell["pool"], cell["photo"], cell["method"]
        task = cell["task"]
        call = selected.get(task)
        require((call is None) == (not frozen["cases"][k]["ranked"]), "wrong missing subject")
        value = (call or {}).get("choice") or {}
        row = locate.score.individual(model + "/" + k, refs[k], frozen["cases"][k], 3,
                                      call["outcome"] if call else "no_candidate",
                                      value.get("subject"), value.get("link"), task)
        require(row["offered_both"] == (report["rows"][k]["stage"] == "offered"), "proposal drift")
        origin = "absent" if not call else ("previous" if call["reused"] else "current")
        rows.append(dict(row, method=model, photo=i, arm=cell["arm"], origin=origin, attempt=(call or {}).get("attempt")))
    require(len(rows) == len({r["key"] for r in rows}) == 936, "wrong inventory comparisons")
    for r in rows:
        i, method = r["photo"], r["method"]
        r["decision"] = breakdown(r)
        k = r["arm"] + "/" + i
        r["stage"] = report["rows"][k]["stage"]
        if r["arm"] == "D":
            baseline = before[("D/1/geometry/" if method == "geometry" else method + "/3/ids/") + i]
            fields = ("target", "offered_both", "outcome", "subject", "link", "hit")
            if not fresh or method == "geometry":
                require(all(baseline[f] == r[f] for f in fields), "different DINO control")
        cnt = totals["/".join((r["medium"], method, r["arm"]))]
        cnt.update(n=1, offered=int(r["offered_both"]), selected=int(r["chosen"]), replies=int(r["answered"]),
                   other=int(r["other"]), reached=int(r["offered_both"] and r["answered"]))
        cnt.update([r["decision"]])
    changes = {}
    for medium, n in zip(pools.SPLITS, (16, 8)):
        for method in METHODS:
            hits = {}
            for arm in pools.ARMS:
                subset = [r for r in rows if (r["medium"], r["method"], r["arm"]) == (medium, method, arm)]
                require(len(subset) == n, "wrong denominator")
                hits[arm] = {r["photo"] for r in subset if r["hit"]}
            for a, b in combinations(pools.ARMS, 2):
                changes["/".join([medium, method, a, b])] = dict(gain=sorted(hits[b] - hits[a]),
                                                               loss=sorted(hits[a] - hits[b]),
                                                               shared=sorted(hits[a] & hits[b]))
    return dict(rows=rows, totals=dict(totals), changes=changes)


def evaluate(folder, cfg, frozen, new, previous, report):
    calls = locate.verify(folder, cfg, frozen, new)
    answers = linked.join(calls, previous, cfg)
    return dict(config_sha256=log.digest(cfg), calls=calls, selected=answers,
                **compare(frozen, report, answers, previous, cfg["fresh"]))


def table(report):
    fields = ("medium scene photo arm method stage offered_both decision chosen answered hit "
              "target subject link origin task attempt outcome").split()

    def encode(x):
        if isinstance(x, bool):
            return str(int(x))
        if isinstance(x, list):
            return " ".join(part or "-" for part in x)
        return x or "-"

    lines = ["\t".join(fields)]
    for row in report["rows"]:
        data = [encode(row[k]) for k in fields]
        require(all(not set(s).intersection("\r\n\t") for s in data), "bad TSV")
        lines.append("\t".join(data))
    return ("\n".join(lines) + "\n").encode("utf8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", nargs="?")
    cli.add_argument("--inventory", default="first", help="label of the completed CPU inventory trial")
    cli.add_argument("--threads", type=int, default=4)
    cli.add_argument("--fresh", action="store_true", help="rerun every unique request, including DINO controls")
    cli.add_argument("--compare", action="store_true", help="also verify the published table")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    require(not args.compare or (args.verify and args.label == "first" and args.inventory == "first"),
            "use first --verify --compare")
    folder = linked.folder_for("cpu-pool-", args.label) if args.label else None
    require(folder or not (args.verify or args.prepare_only), "use a trial label")
    if args.verify:
        saved = log.read(folder / "manifest.json")["config"]
        args.threads, args.fresh = saved["threads"], saved["fresh"]
        require(saved["inventory"] == "cpu-inventory-" + args.inventory, "wrong upstream label")
    panel = src.inputs()
    previous, earlier = linked.original(panel)
    source, report = inventory(args.inventory)
    frozen, keep, new = requests(panel, report["pools"], earlier, args.fresh)
    cfg = config(previous, report, source, frozen, keep, new, args.threads, args.fresh)
    print("model decisions", len(frozen["cells"]), "without candidates", sum(not r["task"] for r in frozen["cells"]),
          "distinct", len(frozen["calls"]), "shared with previous trial", len(keep),
          "new", len(new), "design", cfg["design"], flush=True)
    if not folder:
        return
    if args.verify:
        locate.materialize(folder / "design.json", log.packed(frozen) + b"\n", False)
        result = evaluate(folder, cfg, frozen, new, previous, report)
    else:
        with log.lock(OUTPUT / "runner.lock"), log.lock(folder / "writer.lock"):
            if new:
                locate.setup({"cpu", *(m["model"] for m, _, _ in new.values())}, offline=True)
            j = locate.prepare(folder, cfg, new)
            locate.materialize(folder / "design.json", log.packed(frozen) + b"\n", True)
            if args.prepare_only:
                return
            locate.infer(j, frozen, new, args.threads)
            result = evaluate(folder, cfg, frozen, new, previous, report)
            locate.materialize(folder / "comparison.json", log.packed(result) + b"\n", True)
    require(log.read(folder / "comparison.json") == result, "changed saved comparison")
    body = table(result)
    if args.compare:
        locate.materialize(DIR / "trials.tsv", body, False)
    print("verified", len(result["rows"]), "logical decisions. Comparison", log.digest(result),
          "table", log.digest(body))


if __name__ == "__main__":
    main()
