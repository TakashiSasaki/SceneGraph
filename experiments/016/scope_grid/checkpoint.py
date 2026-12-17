"""Extra diagnostics after the registered C02 scorer has published a complete trial."""
import argparse
from collections import Counter
from pathlib import Path
import score
from design import HERE, REG, BY_ID, TRIALS, FRAME_IDS, require, s, tsv

ROOT = HERE / "checkpoints"
FAILURES = ("not_ready", "no_position", "no_type", "absent_link", "reverse_only", "correct")
METRICS = ("matched", "typed", "box_edge", "hit", "reverse", "both")
KEYS = ("box", "typed", "box_edges", "hits", "reverse", "both")


def match(nodes, edges, ref):
    """One-to-one assignments on a single layer, including failed controls when asked."""
    refs = list(ref["nodes"].values())
    ids = {n["id"] for n in nodes}
    require(len(ids) == len(nodes), "duplicate node ID")
    links = {(e["subject_id"], e["predicate"], e["object_id"]) for e in edges}
    require(all(a in ids and b in ids for a, _, b in links), "lost endpoint")
    parents = score.metric.parents_of(links)
    result = {}
    for name, pick in (("box", score.metric.assignment), ("typed", score.metric.typed_assignment)):
        mapped = {k: n["id"] for k, n in pick(nodes, refs, .5).items()}
        for g in refs:
            k, parent, p = g["id"], g["parent"], g["relation"]
            x, y = mapped.get(k), mapped.get(parent)
            row = result.setdefault(k, {})
            row[name] = x
            if not parent:
                continue
            both = x is not None and y is not None
            hit = both and (x, p, y) in links
            row[name + "_both"] = both
            row[name + "_hit"] = hit
            row[name + "_unique"] = hit and parents[x] == {(p, y)} and (y, p, x) not in links
            if name == "typed":
                row["reverse"] = both and (y, p, x) in links
    return result


def cause(ok, row):
    if not ok:
        return "not_ready"
    if row["typed_hit"]:
        return "correct"
    if not row["typed_both"]:
        return "no_type" if row["box_both"] else "no_position"
    return "reverse_only" if row["reverse"] else "absent_link"


def examine(scored, ref, pool, final):
    """Keep partial output separate from the registered, failure-inclusive denominator."""
    ok = scored["status"] == "ok"
    require(scored["status"] in {"ok", "incomplete"}, "unexpected record outcome")
    require((final.get("_outcome", "ok") == scored["status"]) and
            len(pool["nodes"]) == scored["counts"]["pooled"] and
            len(final["nodes"]) == scored["counts"]["attempted_nodes"], "mismatched evidence")
    proposed = match(pool["nodes"], [], ref)
    retained = match(final["nodes"], final["edges"], ref)
    used = retained if ok else match([], [], ref)
    by_id = {r["id"]: r for r in scored["objects"]}
    refs = ref["nodes"]
    require(by_id.keys() == refs.keys() and len(by_id) == len(scored["objects"]), "different objects")
    why = Counter({k: 0 for k in FAILURES})
    cuts = Counter(e["reason"] for e in final["incomplete"])
    data = []
    for key, g in refs.items():
        a, b, c, r = proposed[key], retained[key], used[key], by_id[key]
        p = g["parent"]
        require((r["matched"], r["typed"], r["target"], r["predicate"]) ==
                (c["box"], c["typed"], p, g["relation"]), "object drift")
        item = dict(id=key, category=g["category"], parent=p, predicate=g["relation"],
                    pool=a, generated=b, scored=c)
        if p:
            require((r["box_edge"], r["hit"], r["reverse"], r["both"]) ==
                    (c["box_hit"], c["typed_hit"], c["reverse"], c["typed_both"]), "edge drift")
            item["reason"] = cause(ok, c)
            why[item["reason"]] += 1
            if g["relation"] == "inside" and refs[p]["relation"] == "inside":
                item["two_inside"] = {basis: c[basis+"_unique"] and used[p][basis+"_unique"]
                                      for basis in ("box", "typed")}
        data.append(item)
    counts = Counter()
    for field, name in zip(METRICS, KEYS, strict=True):
        counts[name] = sum(bool(r.get(field)) for r in by_id.values())
        require(counts[name] == scored["counts"].get(name, 0), "wrong total " + name)
    require(why["correct"] == counts["hits"] and sum(why.values()) == scored["counts"]["refs_typed"],
            "relation denominator")
    counts.update(why)
    counts.update(images=1, ok=int(ok), refs=len(refs), links=sum(why.values()),
                  pooled=len(pool["nodes"]), pre_merge=pool["pre_merge"], kept=scored["counts"]["nodes"],
                  partial_nodes=0 if ok else len(final["nodes"]), pool_incomplete=int(bool(pool["incomplete"])),
                  graph_incomplete=int(len(pool["incomplete"]) < len(final["incomplete"])),
                  inside=sum(g["relation"]=="inside" for g in refs.values()),
                  two_steps=sum("two_inside" in x for x in data))
    for layer in ("pool", "generated", "scored"):
        for k in ("box", "typed", "box_both", "typed_both", "box_unique", "typed_unique"):
            counts[layer+"_"+k] = sum(bool(x[layer].get(k)) for x in data)
    for basis in ("box", "typed"):
        counts["two_"+basis] = sum(x.get("two_inside", {}).get(basis, False) for x in data)
    return dict(image=scored["id"], condition=scored["condition"], mode=scored["mode"],
                status=scored["status"], counts=counts, cuts=cuts, objects=data)


def diagnostic(t, arc, rows):
    partition = {c: Counter() for c in t.conditions}
    expected = [(c, i) for c in t.conditions for i in FRAME_IDS]
    require([(r["condition"], r["id"]) for r in rows] == expected, "missing, duplicated or reordered cell")
    details = []
    for r in rows:
        i, c, mode = r["id"], r["condition"], r["mode"]
        require(r["run_id"] == t.name and c == s.condition(t.model, mode) and mode in t.modes,
                "unknown mode")
        pool_id, decision = mode[:2] + "-pool/" + i, c + "/" + i
        pool, final = (arc.evidence(tid)[1] for tid in (pool_id, decision))
        entry = examine(r, score.references()[i], pool, final)
        entry.update(pool_task=pool_id, decision_task=decision,
                     pool_file=arc.evidence(pool_id)[2], final_file=arc.evidence(decision)[2])
        partition[c].update(entry["counts"])
        details.append(entry)
    summary = []
    for mode, c in zip(t.modes, t.conditions, strict=True):
        total = partition[c]
        require((total["images"], total["refs"], total["links"], total["inside"], total["two_steps"])
                == (6, 72, 66, 44, 32),
                "changed frame set")
        total["position_matches"] = total.pop("box")
        summary.append(dict(**t.parameters(), mode=mode, condition=c, **total))
    return summary, details


def check_receipt(t, cfg):
    directory = score.REPORTS/t.name
    receipt = s.read(directory/"receipt.json")
    require(receipt["verified"] is True and receipt["config"] == s.digest(cfg)
            and receipt["run"] == t.name and receipt["records"] == 6*len(t.conditions)
            and set(receipt["hashes"]) == {"results.jsonl.gz", "events.jsonl.gz"},
            "invalid receipt " + t.name)
    for k, h in receipt["hashes"].items():
        require(s.sha(directory/k) == h, "report drift " + t.name)
    require(set(receipt["pin"]) == {"manifest.json","predictions.jsonl","artifacts.jsonl",
                                   "tasks.jsonl","attempts.jsonl"}, "missing pin")
    for k, h in receipt["pin"].items():
        require(s.sha(t.folder/k) == h, "changed run " + t.name)
    return s.sha(directory/"receipt.json")


def evidence(t, cfg, files):
    return dict(run=t.name, source=check_receipt(t, cfg), settings=s.sha(REG/"settings.json"),
                code=s.sha(Path(__file__)), metric=s.sha(Path(score.metric.__file__)),
                hashes={f:s.digest(raw) for f, raw in files.items()})


def run(t, configs, save):
    cfg = configs[t.name]
    pin = check_receipt(t, cfg)
    rows = score.run(t, configs, False)
    arc = score.replay.Archive(t.folder)
    totals, details = diagnostic(t, arc, rows)
    arc.check_pin()
    files = {"summary.tsv": tsv(totals), "objects.jsonl.gz": score.compressed(details)}
    receipt = evidence(t, cfg, files)
    require(receipt["source"] == pin, "report changed during verification")
    files["proof.json"] = s.packed(receipt) + b"\n"
    for name, data in files.items():
        score.publish(ROOT/t.name/name, data, save)
    print(t.name, "matched", len(totals), "conditions", s.digest(receipt))


def status(configs):
    verified = []
    for t in TRIALS:
        path = ROOT/t.name
        if not (path/"proof.json").exists():
            if (score.REPORTS/t.name/"receipt.json").is_file():
                print("ready for replay", t.name)
            continue
        files = {k:(path/k).read_bytes() for k in ("summary.tsv", "objects.jsonl.gz")}
        expected = s.packed(evidence(t, configs[t.name], files))+b"\n"
        require((path/"proof.json").read_bytes() == expected, "stale checkpoint " + t.name)
        verified.append(t)
    print("verified trials", len(verified), "/24, conditions", sum(len(t.modes) for t in verified),
          "/72, records", sum(6*len(t.modes) for t in verified), "/432")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", choices=["status", *BY_ID])
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    cfgs = score.register()
    if args.run == "status":
        if args.save:
            parser.error("status is read only")
        status(cfgs)
    else:
        run(BY_ID[args.run], cfgs, args.save)
