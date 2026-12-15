"""016 A05 / R03. Only 'execute' starts a server. Existing recognition runs stay read-only."""
import argparse
from collections import Counter
import io
import os
from pathlib import Path
import sys
from contextlib import nullcontext

from PIL import Image
from records import (Archive, EXP, HERE, ROOT, Source, base, digest, lines, packed, read, require, sha, staged, write)
from paired import indicators

MODES = ("global-group", "local")
FAMILIES = ("R3", "R4")
SCRIPTS = [HERE / f for f in ("run.py", "records.py", "paired.py")] + staged.SCRIPTS
PROGRAM = "016-local-compare-v1"


def area(nodes, size):
    x, y, r, b = staged.dx.crop_rectangle(size, [n["bbox"] for n in nodes], .12)
    return (r - x) * (b - y) / (size[0] * size[1])


def groups(pool, batch, size):
    # Contiguous subsequences, shortened if a group would nearly span the original image.
    start = 0
    while start < len(pool):
        stop = min(start + batch, len(pool))
        while stop > start + 1 and area(pool[start:stop], size) > .80:
            stop -= 1
        yield pool[start:stop]
        start = stop


def layout(pool, group, size):
    """Include likely parents in the original global order; never let context vote as a subject."""
    chosen = group[:]
    for n in staged.context_for(group, pool):
        if len(chosen) == 1 or area(chosen + [n], size) <= .80:
            chosen.append(n)
    keep = {n["id"] for n in chosen}
    scope = [n for n in pool if n["id"] in keep]
    rect = list(staged.dx.crop_rectangle(size, [n["bbox"] for n in scope], .12))
    return scope, rect


def freeze(source, families, models, batch, max_depth, limit=None):
    require(1 <= batch <= 24 and 0 <= max_depth <= 5 and (limit is None or limit > 0), "invalid batch/depth/limit")
    require(len(set(families)) == len(families) and len(set(models)) == len(models), "duplicate conditions")
    top = [family + "-" + m for family in families for m in models]
    sources = list(source.sources.values())[:limit]
    pools, requests, stats = [], [], {}
    for s in sources:
        ident = s["id"]
        raw = source.raw(ident)
        with Image.open(io.BytesIO(raw)) as im:
            size = im.size
        for c in top:
            p = source.pool(c, ident, raw)
            pools.append(p)
            z = stats.setdefault(c, Counter(frames=0, upstream_failed=0, candidates=0,
                one_shot_ok=0, groups=0, full_frame_fallbacks=0, calls_before_splits=0))
            z.update(frames=1, upstream_failed=int(bool(p["missing"])), candidates=len(p["nodes"]),
                     one_shot_ok=int(p["source_outcome"] == "ok"))
            plan = []
            for group in groups(p["nodes"], batch, size):
                scope, rect = layout(p["nodes"], group, size)
                plan.append(dict(primary=[n["id"] for n in group], scope=[n["id"] for n in scope], rect=rect))
                z.update(groups=1, full_frame_fallbacks=int(rect == [0, 0, *size]), calls_before_splits=2)
            for mode in MODES:
                name = c + "-" + mode
                requests.append(dict(task_id=name + "/" + ident, condition=name, unit_id=ident, state="planned",
                    source_task=p["source_task"], pool_sha256=p["pool_sha256"], missing=p["missing"], groups=plan))
    source.check_pin()
    cfg = dict(program=PROGRAM, source_run=source.name, source_pin=source.pin, dataset=source.cfg["dataset"],
               sources=sources, models=models, families=families, top=top, batch=batch, max_depth=max_depth,
               limit=limit, conditions=[c + "-" + m for c in top for m in MODES], modes=list(MODES),
               pool_sha256=digest(lines(pools)), requests_sha256=digest(lines(requests)),
               selection=source.cfg["selection"], stats=stats,
               code={p.name: sha(p) for p in SCRIPTS}, weights=source.cfg["assets"])
    return cfg, pools, requests


def register(folder, cfg, pools, requests, mock=False):
    folder.mkdir(parents=True, exist_ok=False)
    with base.lock(folder / "writer.lock"):
        for p in SCRIPTS:
            write(folder / "recipe" / p.name, p.read_bytes())
        write(folder / "sources.jsonl", lines(cfg["sources"]))
        write(folder / "conditions.jsonl", lines([dict(condition=c + "-" + mode, parent=c, mode=mode)
            for c in cfg["top"] for mode in MODES]))
        write(folder / "pools.jsonl", lines(pools))
        write(folder / "requests.jsonl", lines(requests))
        write(folder / "manifest.json", dict(schema_version=1, experiment="016", run_id=folder.name,
            program=PROGRAM, split="mock" if mock else "exploratory", created=base.utc(),
            config=cfg, config_sha256=digest(cfg)))
        return staged.export(base.Journal(folder, digest(cfg)), cfg)


class Frame(staged.Frame):
    def pair(self, name, pool):
        """Split BOTH arms on either limit. All raw attempts survive, only matched leaves contribute."""
        nodes = pool["nodes"]
        parent = self.reduce(name + "/source", "frozen", [], pool)
        calls, leaves = [], []
        arms = {m: dict(nodes=[], edges=[], failures=[], discarded=[]) for m in MODES}
        if pool["missing"]:
            for m in MODES:
                self.reduce(name + "-" + m, "record", [parent],
                            dict(_outcome="upstream_failed", missing=pool["missing"], source=pool["source_task"]))
            return

        def visit(group, key, depth, dependencies):
            primary = [n["id"] for n in group]
            scope, window = layout(nodes, group, self.size)
            ids = [n["id"] for n in scope]
            tids = {}
            for mode in MODES:
                rect = self.full if mode == "global-group" else window
                shown = [dict(n, bbox=staged.local_box(n["bbox"], rect, self.size)) for n in scope] \
                    if rect != self.full else scope
                req = base.graph_request(self.model, self.crop(rect), shown)
                req["prompt"] += (" Only these IDs are primary subjects: " + packed(primary).decode() +
                    ". Other candidates can be parents. For each child select at most one directly observed "
                    "immediate parent. Never point at itself. Use no edge if uncertain. Return each kept ID once.")
                # Only request.prompt, image, schema and settings are sent, never provenance or sibling answers.
                req.update(primary_ids=primary, scope_ids=ids, pool_sha256=pool["pool_sha256"])

                def extract(data):
                    return dict(base.decode(self.model, data, scope), hit_limit=len(data["edges"]) >= 192)

                tid = self.call(name + "-" + mode + "/" + key, "relationships", rect, req, dependencies, extract)
                calls.append(tid)
                tids[mode] = tid
            if any(self.limited(t) for t in tids.values()) and len(primary) > 1 and depth < self.cfg["max_depth"]:
                mid = (len(group) + 1) // 2
                for k, sub in enumerate((group[:mid], group[mid:])):
                    visit(sub, key + "." + str(k), depth + 1, [parent, *tids.values()])
                return
            leaves.append(dict(primary_ids=primary, scope_ids=ids, rect=window, fallback=window == self.full,
                               tasks=tids, depth=depth))
            for mode, tid in tids.items():
                arm = arms[mode]
                result = self.result(tid)
                if self.limited(tid) or result is None:
                    arm["failures"].append(dict(task=tid, reason="limit" if self.limited(tid)
                                               else self.j.tasks[tid]["outcome"]))
                    continue
                arm["nodes"].extend(n for n in result["nodes"] if n["id"] in primary)
                arm["edges"].extend(e for e in result["edges"] if e["subject_id"] in primary)
                arm["discarded"].extend(result["issues"])
                arm["discarded"].extend(e for e in result["edges"] if e["subject_id"] not in primary)

        for i, group in enumerate(groups(nodes, self.cfg["batch"], self.size)):
            visit(group, str(i), 0, [parent])
        require([k for leaf in leaves for k in leaf["primary_ids"]] == [n["id"] for n in nodes], "coverage error")
        for mode, arm in arms.items():
            lookup = {n["id"]: n for n in arm["nodes"]}
            ordered = [lookup[n["id"]] for n in nodes if n["id"] in lookup]
            result = staged.accepted_graph(ordered, arm["edges"])
            # Re-evaluate conflicts after removing parents that did not pass their own primary turn.
            final = staged.accepted_graph(result["nodes"], result["edges"])
            output = dict(final, observed_candidates=len(nodes), pool_sha256=pool["pool_sha256"],
                          source=pool["source_task"], leaves=leaves, failures=arm["failures"],
                          discarded=arm["discarded"], dangling=[e for e in arm["edges"] if e not in final["edges"]])
            if arm["failures"]:
                output["_outcome"] = "incomplete"
            self.reduce(name + "-" + mode, "record", [parent, *calls], output)


def config(folder, mock=False):
    man = read(folder / "manifest.json")
    cfg = man["config"]
    require(man.get("program") == PROGRAM and man["split"] == ("mock" if mock else "exploratory")
            and man["run_id"] == folder.name and digest(cfg) == man["config_sha256"], "wrong run")
    require(cfg["pool_sha256"] == sha(folder / "pools.jsonl")
            and cfg["requests_sha256"] == sha(folder / "requests.jsonl"), "changed plan")
    return cfg


def reopen(cfg):
    src = Source(cfg["source_run"])
    require(src.pin == cfg["source_pin"], "parent changed. Use a new run.")
    return src


def process(folder, model, fake=None):
    mock = fake is not None
    cfg = config(folder, mock)
    require(model in cfg["models"], "unplanned model")
    with (nullcontext() if mock else base.lock(ROOT / ".local/scenegraph.gpu.lock")), base.lock(folder / "writer.lock"):
        src = reopen(cfg)
        require(cfg == freeze(src, cfg["families"], cfg["models"], cfg["batch"], cfg["max_depth"], cfg["limit"])[0],
                "changed implementation, source or configuration")
        j = base.Journal(folder, digest(cfg))
        todo = []
        for s in cfg["sources"]:
            for c in cfg["top"]:
                if c[-1] == model and any(j.tasks.get(c + "-" + m + "/" + s["id"], {}).get("state")
                                         not in ("finished", "reused") for m in MODES):
                    todo.append((s, c))
        if not todo:
            return staged.export(j, cfg)
        need = any(src.pool(c, s["id"], src.raw(s["id"]))["nodes"] for s, c in todo)
        if not mock and need:
            require(base.check_model_files() == cfg["weights"], "wrong model files")
        j.append("checks", stage=model, event="start", pid=os.getpid(), argv=sys.argv)
        try:
            with (nullcontext() if mock or not need else base.monitor(j, model)), \
                 (nullcontext(fake) if mock or not need else base.v.Server(model, folder).running()) as server:
                for s, c in todo:
                    raw = src.raw(s["id"])
                    f = Frame(j, dict(cfg, model=model), s, raw, server)
                    f.pair(c, src.pool(c, s["id"], raw))
                    staged.export(j, cfg)
                    if not mock:
                        print(c, s["id"], flush=True)
            src.check_pin()
        except BaseException as exc:
            j.append("checks", stage=model, event="error", message=str(exc))
            raise
        else:
            j.append("checks", stage=model, event="end")
        finally:
            status = staged.export(j, cfg)
        return status


def report(folder, mock=False):
    cfg = config(folder, mock)
    src, child = reopen(cfg), Archive(folder)
    out, totals = [], {}
    for c in cfg["top"]:
        counts = Counter()
        for s in cfg["sources"]:
            ident = s["id"]
            pool = src.pool(c, ident, src.raw(ident))
            one = src.row(c + "/" + ident)
            results = {"all": one}
            row = dict(condition=c, id=ident, source_task=one["task_id"], source_ref=one["source_ref"],
                       missing=pool["missing"], pool_sha256=pool["pool_sha256"], outcomes={"all": one["outcome"]},
                       comparisons={}, evidence={}, costs={})
            counts["frames"] += 1
            leaf_plan = None
            for mode in MODES:
                name = c + "-" + mode
                tid = name + "/" + ident
                if tid not in child.pred:
                    row["outcomes"][mode] = "pending"
                    continue
                record = child.row(tid)
                results[mode] = record
                row["outcomes"][mode] = record["outcome"]
                row["evidence"][mode] = record["source_ref"]
                result = child.evidence(tid)[1]
                if "leaves" in result:
                    require(result["pool_sha256"] == pool["pool_sha256"], "wrong candidate pool")
                    if leaf_plan is not None:
                        require(leaf_plan == result["leaves"], "unpaired split")
                    leaf_plan = result["leaves"]
                    row["leaf_groups"] = len(leaf_plan)
                    row["full_frame_fallbacks"] = sum(x["fallback"] for x in leaf_plan)
                    row["costs"][mode] = dict(dangling=len(result["dangling"]), discarded=len(result["discarded"]))
                    for x in leaf_plan:
                        spec = child.evidence(x["tasks"][mode])[0]
                        require(all(spec[k] == x[k] for k in ("primary_ids", "scope_ids"))
                                and spec["pool_sha256"] == pool["pool_sha256"], "unpaired scope")
                call_ids = [t for t, task in child.tasks.items() if task["unit_id"] == ident
                            and task["condition_id"] == name and task["stage"] == "relationships"]
                for t in call_ids:
                    child.evidence(t)
                attempts = [a for a in child.ends.values() if a["task_id"] in call_ids]
                seconds = sum(a["duration_s"] or 0 for a in attempts)
                row["costs"].setdefault(mode, {}).update(calls=len(call_ids), attempts=len(attempts),
                    attempt_seconds=seconds, unknown_durations=sum(a["duration_s"] is None for a in attempts))
                counts[mode + ":calls"] += len(call_ids)
                counts[mode + ":attempt_seconds"] += seconds
            if leaf_plan is not None:
                counts.update(groups=len(leaf_plan), full_frame_fallbacks=row["full_frame_fallbacks"])
            for mode, outcome in row["outcomes"].items():
                counts[mode + ":" + outcome] += 1
            for a, b in (("all", "local"), ("all", "global-group"), MODES):
                key = a + "_vs_" + b
                if row["outcomes"][a] == row["outcomes"][b] == "ok":
                    comparison = indicators(pool["nodes"], results[a], results[b], (a, b))
                    row["comparisons"][key] = comparison
                    counts[key + ":paired"] += 1
                    counts.update({key + ":" + k: v for k, v in comparison["counts"].items()})
            out.append(row)
        totals[c] = dict(counts)
    src.check_pin()
    child.check_pin()
    return dict(run=folder.name, parent=src.name, source_pin=src.pin, child_pin=child.pin, totals=totals,
                scope="Exploratory, no ground truth. Matched accepted IDs and directed edges only.", frames=out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    actions = p.add_subparsers(dest="action", required=True)
    for key in ("preview", "prepare"):
        a = actions.add_parser(key)
        a.add_argument("parent")
        if key == "prepare":
            a.add_argument("run")
        a.add_argument("--families", nargs="+", choices=FAMILIES, default=list(FAMILIES))
        a.add_argument("--models", nargs="+", choices=("Q", "G"), default=["Q", "G"])
        a.add_argument("--batch", type=int, default=4)
        a.add_argument("--max-depth", type=int, default=2)
        a.add_argument("--limit", type=int)
    a = actions.add_parser("execute")
    a.add_argument("run")
    a.add_argument("models", nargs="+", choices=("Q", "G"))
    a = actions.add_parser("report")
    a.add_argument("run")
    a.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.action in ("preview", "prepare"):
        frozen = freeze(Source(args.parent), args.families, args.models, args.batch, args.max_depth, args.limit)
        print(packed(frozen[0]["stats"]).decode())
        if args.action == "prepare":
            print(register(staged.run_path(args.run), *frozen))
    elif args.action == "execute":
        for model in args.models:
            print(process(staged.run_path(args.run), model), flush=True)
    else:
        data = report(staged.run_path(args.run))
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("xb") as f:
                f.write(packed(data) + b"\n")
        print(packed(data["totals"]).decode())


if __name__ == "__main__":
    main()
