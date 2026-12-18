"""C02 sensitivity to alternate overlapping IDs. A witness per reference, never a joint score."""
from collections import Counter
import argparse
from pathlib import Path
import opportunity as op
from opportunity import HERE, Trial, decode, require, s, score, tsv

STEPS = ("both", "initial", "leaf", "usable", "kept", "linked")


def witnesses(xs, ys, predicate, roots, leaves, kept, edges):
    """Prefer no particular detector score. Pairs may reuse IDs across different references."""
    found = {}
    for x in sorted(xs):
        pairs = ys - {x}
        if not pairs:
            continue
        found.setdefault("both", (x, min(pairs)))
        root, leaf = roots[x], leaves[x]
        pre = pairs.intersection(root["shown"])
        if pre:
            found.setdefault("initial", (x, min(pre)))
        shown = pairs.intersection(leaf["shown"])
        if not shown:
            continue
        found.setdefault("leaf", (x, min(shown)))
        if not leaf["valid"] or leaf["limited"]:
            continue
        found.setdefault("usable", (x, min(shown)))
        both = shown.intersection(kept)
        if x not in kept or not both:
            continue
        found.setdefault("kept", (x, min(both)))
        linked = [y for y in both if (x, predicate, y) in edges]
        if linked:
            found.setdefault("linked", (x, min(linked)))
    return found


def candidates(nodes, truth):
    xy, named = {}, {}
    labels = {n["id"]: score.metric.category(n) for n in nodes}
    for k, g in truth.items():
        xy[k] = {n["id"] for n in nodes if score.metric.iou(n["bbox"], g["bbox"]) >= .5}
        named[k] = {i for i in xy[k] if labels[i] == g["category"]}
    return {"box": xy, "typed": named}


def analyze_frame(trial, mode, image, fixed, events):
    stage = "review" if mode.startswith("r1") else "relationships"
    pool = op.response(trial, events[mode[:2] + "-pool/" + image])["nodes"]
    truth = score.references()[image]["nodes"]
    matches = candidates(pool, truth)

    def lookup(path, primary, extra):
        task = f"{mode}/{stage}/{path}/{image}"
        value, limited = op.load_call(trial, events[task], primary, extra)
        return task, value, limited

    roots, leaves, graph = op.trace_groups(pool, s.choose_groups(pool, 12), trial.max_depth, lookup)
    kept = {n["id"] for n in graph["nodes"]}
    edges = {(e["subject_id"], e["predicate"], e["object_id"]) for e in graph["edges"]}
    final = candidates(graph["nodes"], truth)["typed"]
    for key, g in truth.items():
        parent, pred = g["parent"], g["relation"]
        if not parent:
            continue
        baseline = fixed[(trial.name, mode, image, key)]
        require((parent, pred) == (baseline["parent"], baseline["predicate"]), "different parent")
        counts, evidence = dict(n=1), {}
        for kind, sets in matches.items():
            w = witnesses(sets[key], sets[parent], pred, roots, leaves, kept, edges)
            evidence[kind] = w
            for step in STEPS:
                name = kind + "_" + step
                counts[name] = int(step in w)
                require(counts[name] >= baseline["counts"][name], "lost fixed pair")
        any_hit = sorted((a,b) for a,p,b in edges if p == pred and a in final[key] and b in final[parent])
        counts["generated_any"] = int(bool(any_hit))
        counts["complete_any"] = int(bool(any_hit) and baseline["status"] == "ok")
        require(counts["generated_any"] >= baseline["counts"]["generated"]
                and counts["complete_any"] >= baseline["counts"]["official"], "lost output")
        yield dict(run=trial.name, mode=mode, image=image, child=key, parent=parent, predicate=pred,
                   group=baseline["group"], sample_ids=evidence, generated_ids=any_hit[:1],
                   status=baseline["status"], counts=counts)


def run(model, tiles, depth, save=False):
    block = f"{model}-t{tiles}-d{depth}"
    folder = HERE / "opportunity" / block
    base = s.read(folder / "proof.json")
    require(base["block"] == block and base["code"] == s.sha(Path(op.__file__))
            and s.sha(folder / "cases.jsonl.gz") == base["hashes"]["cases.jsonl.gz"]
            and base["source"] == s.sha(HERE / "pairs" / block / "proof.json"), "changed parent analysis")
    fixed = {(r["run"], r["mode"], r["image"], r["child"]):r
             for r in decode((folder / "cases.jsonl.gz").read_bytes()) if r["final"]}
    require(len(fixed) == 396, "missing comparisons")
    configs = score.register()
    details, rows = [], []
    for cutoff in (20, 30):
        trial = Trial(model, bool(tiles), depth, cutoff)
        checks, seal = op.verified(trial, configs[trial.name])
        require(seal == s.read(HERE/"pairs"/block/"proof.json")["proofs"][trial.name], "unverified")
        path = score.REPORTS / trial.name / "events.jsonl.gz"
        events = {x["task"]:x for x in decode(path.read_bytes())}
        for row in checks:
            details.extend(analyze_frame(trial, row["mode"], row["image"], fixed, events))
        for mode in trial.modes:
            for cat, n in (("all", 66), ("item", 20), ("box", 40), ("other", 6)):
                count = Counter()
                for r in details:
                    if (r["run"], r["mode"]) == (trial.name, mode) and cat in ("all", r["group"]):
                        count.update(r["counts"])
                require(count["n"] == n, "reference count")
                rows.append(dict(**trial.parameters(), mode=mode, group=cat, **count))
    require(Counter((r["run"], r["mode"], r["image"], r["child"]) for r in details)
            == Counter(fixed.keys()), "frame coverage")
    files = {"summary.tsv": tsv(rows), "cases.jsonl.gz": score.compressed(details)}
    proof = dict(block=block, source=s.sha(folder/"proof.json"), code=s.sha(Path(__file__)),
                 cases=len(details), hashes={k:s.digest(v) for k,v in files.items()})
    files["proof.json"] = s.packed(proof) + b"\n"
    for f, content in files.items():
        score.publish(HERE/"alternate"/block/f, content, save)
    print(block, len(details), s.digest(proof))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("Q", "G"))
    parser.add_argument("tiles", type=int, choices=(0, 1))
    parser.add_argument("depth", type=int, choices=(0, 1, 2))
    parser.add_argument("--save", action="store_true")
    run(**vars(parser.parse_args()))
