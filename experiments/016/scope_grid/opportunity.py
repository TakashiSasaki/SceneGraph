"""Replay the actual parent choices in C02. Do not infer or change any frozen result."""
import argparse
from collections import Counter
import json
from pathlib import Path

from grid_pairs import HERE, Trial, decode, require, s, score, tsv, verified
import by_object
import parent_context
from by_object import GROUPS
from parent_context import area


def read_artifact(trial, event, fname="output.json"):
    path = Path(event["source_ref"])
    require(path.name == "output.json" and path.parent.name == event["attempt"]
            and path.parts[:1] == ("raw",) and ".." not in path.parts, "bad evidence path")
    data = (trial.folder / path.with_name(fname)).read_bytes()
    require(s.digest(data) == event["files"][fname], "changed artifact " + event["task"])
    return json.loads(data)


def response(trial, event):
    out = read_artifact(trial, event)
    require(out["outcome"] == event["outcome"], "different outcome")
    return out["result"]


def validate_prompt(prompt, primary, extra):
    boxes = prompt.split("Input boxes use xyxy at 0..1. ", 1)
    require(len(boxes) == 2, "missing shown IDs")
    shown = [n["id"] for n in json.JSONDecoder().raw_decode(boxes[1])[0]]
    prefix = "Only these IDs are primary subjects: "
    require(shown == primary + extra and len(shown) == len(set(shown))
            and prefix + s.packed(sorted(primary)).decode() + "." in prompt, "different roles")


def load_call(trial, event, primary, extra):
    req = read_artifact(trial, event, "input.json")
    require(req["stage"] == event["stage"] and req["model"] == trial.model, "different request")
    validate_prompt(req["prompt"], primary, extra)
    raw = read_artifact(trial, event)
    require(raw["request_sha256"] == event["request"] and raw["outcome"] == event["outcome"],
            "unpaired response")
    valid = event["outcome"] == "ok"
    result = raw["result"] if valid else None
    limited = event["outcome"] == "truncated" or bool(valid and result.get("hit_limit"))
    return result, limited


def trace_groups(pool, groups, max_depth, lookup):
    """Reproduce both the original ID sets and assignments at the leaves after splitting."""
    roots, leaves = {}, {}
    kept, links, failures = [], [], []
    ranked = sorted(pool, key=lambda x: (-area(x), x["id"]))
    eligible = [x for x in pool if x["kind"] in ("furniture", "container", "area")]

    def descend(group, path, depth):
        main = [x["id"] for x in group]
        extra = [x["id"] for x in s.context_for(group, eligible)]
        task, output, limited = lookup(path, main, extra)
        part = dict(task=task, primary=main, shown=main + extra,
                    valid=output is not None, limited=limited)
        if depth == 0:
            part["large"] = main + [n["id"] for n in ranked[:len(main)+3] if n["id"] not in main][:3]
            for key in main:
                require(key not in roots, "repeated primary")
                roots[key] = part
        if limited and len(group) > 1 and depth < max_depth:
            mid = (len(group) + 1) // 2
            descend(group[:mid], path+".0", depth+1)
            descend(group[mid:], path+".1", depth+1)
            return
        for key in main:
            require(key not in leaves, "overlapping leaves")
            leaves[key] = part
        if limited or output is None:
            failures.append(dict(task=task, reason="graph_limit" if limited else "invalid_graph"))
        if output is not None:
            kept.extend(n for n in output["nodes"] if n["id"] in main)
            links.extend(e for e in output["edges"] if e["subject_id"] in main)

    for i, group in enumerate(groups):
        descend(group, str(i), 0)
    require(roots.keys() == leaves.keys() == {x["id"] for x in pool}
            and len(roots) == len(pool), "lost subjects")
    graph = s.accepted_graph(kept, links)
    graph.update(incomplete=failures, group_ids=[[n["id"] for n in g] for g in groups])
    return roots, leaves, graph


def flags(x, y, pred, roots, leaves, kept, edges):
    both = x is not None and y is not None
    require(not both or x != y, "identical IDs")
    root, leaf = roots.get(x), leaves.get(x)
    base = both and y in root["primary"]
    initial = both and y in root["shown"]
    large = both and y in root["large"]
    offered = both and y in leaf["shown"]
    useful = offered and leaf["valid"] and not leaf["limited"]
    endpoints = useful and x in kept and y in kept
    linked = endpoints and (x, pred, y) in edges
    require((x, pred, y) not in edges or offered, "unshown edge")
    return dict(both=both, base=base, initial=initial, large=large,
                gain=large and not initial, loss=initial and not large,
                leaf=offered, usable=useful, kept=endpoints, linked=linked)


def inspect_stage(trial, row, pool, events, stage, used):
    mode, image = row["mode"], row["image"]
    final = mode.startswith("r5") or stage == "review"
    prefix = f"{mode}/{stage}"

    def lookup(path, main, extra):
        tid = f"{prefix}/{path}/{image}"
        require(tid in events and tid not in used, "unexpected call " + tid)
        event = events[tid]
        require(event["stage"] == stage and event["id"] == image, "unexpected event")
        used.add(tid)
        output, limited = load_call(trial, event, main, extra)
        return tid, output, limited

    groups = s.choose_groups(pool, 12)
    roots, leaves, graph = trace_groups(pool, groups, trial.max_depth, lookup)
    merged = response(trial, events[f"{prefix}-merged/{image}"])
    require(all(merged[k] == v for k, v in graph.items()), "merged graph drift")
    if final:
        record = response(trial, events[row["decision_task"]])
        require(all(record[k] == graph[k] for k in ("nodes", "edges")), "final graph drift")
    kept = {n["id"] for n in graph["nodes"]}
    edges = {(e["subject_id"], e["predicate"], e["object_id"]) for e in graph["edges"]}
    refs = {r["id"]: r for r in row["objects"]}
    for child in refs.values():
        if not child["parent"]:
            continue
        parent = refs[child["parent"]]
        values, trace = dict(n=1), {}
        for kind in ("box", "typed"):
            a, b = child["pool"][kind], parent["pool"][kind]
            marks = flags(a, b, child["predicate"], roots, leaves, kept, edges)
            require(marks["both"] == child["pool"][kind+"_both"], "mapping drift")
            for k, v in marks.items():
                values[kind+"_"+k] = int(v)
            trace[kind] = dict(subject=a, target=b)
            if a:
                for pos, group in (("initial", roots[a]), ("leaf", leaves[a])):
                    e = events[group["task"]]
                    trace[kind][pos] = dict(task=e["task"], file=e["source_ref"],
                                            outcome=e["outcome"], limited=group["limited"])
        if final:
            values.update(generated=int(child["generated"]["typed_hit"]),
                          official=int(child["scored"]["typed_hit"]))
        yield dict(run=trial.name, image=image, mode=mode, stage=stage, final=final,
                   status=row["status"], child=child["id"], parent=child["parent"],
                   category=child["category"], group=GROUPS[child["category"]],
                   predicate=child["predicate"], trace=trace, counts=values)


def analyze(trial, cfg, proofs):
    rows, seal = verified(trial, cfg)
    require(cfg["batch"] == 12 and proofs[trial.name] == seal, "unlinked checkpoint")
    file = score.REPORTS / trial.name / "events.jsonl.gz"
    events = {x["task"]: x for x in decode(file.read_bytes())}
    require(len(events) == s.read(file.parent/"receipt.json")["tasks"], "duplicate event")
    used, details, summary = set(), [], []
    for row in rows:
        pool = response(trial, events[row["pool_task"]])["nodes"]
        stages = ("relationships", "review") if row["mode"].startswith("r1") else ("relationships",)
        for stage in stages:
            details.extend(inspect_stage(trial, row, pool, events, stage, used))
    required = {x["task"] for x in events.values() if x["stage"] in ("relationships", "review")}
    require(used == required, "missing or extra calls")
    for mode, stage in sorted({(r["mode"], r["stage"]) for r in details}):
        part = [r for r in details if (r["mode"], r["stage"]) == (mode, stage)]
        require(len({(r["image"], r["child"]) for r in part}) == len(part) == 66, "denominator")
        final = part[0]["final"]
        for cat, n in (("all", 66), ("item", 20), ("box", 40), ("other", 6)):
            count = Counter()
            for r in part:
                if cat in ("all", r["group"]):
                    count.update(r["counts"])
            require(count["n"] == n, "wrong group size")
            result = dict(**trial.parameters(), mode=mode, stage=stage, final=int(final), group=cat, **count)
            if not final:
                result.update(generated="", official="")
            elif cat == "all":
                require(count["official"] == sum(x["counts"]["hits"] for x in rows if x["mode"] == mode),
                        "official hit count")
            summary.append(result)
    return summary, details, len(used)


def run(model, tiles, depth, save=False):
    configs = score.register()
    block = f"{model}-t{tiles}-d{depth}"
    seal = HERE / "pairs" / block / "proof.json"
    proof = s.read(seal)
    require(proof["block"] == block, "wrong comparison")
    data, cases, calls = [], [], 0
    for b in (20, 30):
        t = Trial(model, bool(tiles), depth, b)
        table, items, n = analyze(t, configs[t.name], proof["proofs"])
        data.extend(table)
        cases.extend(items)
        calls += n
    require(len(data) == 32 and len(cases) == 528 and sum(x["final"] for x in cases) == 396,
            "wrong stage coverage")
    files = {"summary.tsv": tsv(data), "cases.jsonl.gz": score.compressed(cases)}
    receipt = dict(block=block, source=s.sha(seal), calls=calls, cases=len(cases),
                   code=s.sha(Path(__file__)), protocol=s.sha(HERE/"OPPORTUNITY.md"),
                   helpers={m.__name__:s.sha(Path(m.__file__)) for m in (by_object,parent_context,s)},
                   hashes={k:s.digest(v) for k,v in files.items()})
    files["proof.json"] = s.packed(receipt) + b"\n"
    for f, content in files.items():
        score.publish(HERE/"opportunity"/block/f, content, save)
    print(block, calls, len(cases), s.digest(receipt))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("Q", "G"))
    parser.add_argument("tiles", type=int, choices=(0, 1))
    parser.add_argument("depth", type=int, choices=(0, 1, 2))
    parser.add_argument("--save", action="store_true")
    run(**vars(parser.parse_args()))
