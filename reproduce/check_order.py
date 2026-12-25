"""Re-score the field-order panels from the public graphs, without weights, images or a server."""
import argparse
from collections import Counter
import gzip
import json
import sys
from types import SimpleNamespace

from check import EXP, HERE, predictions, read, records, require, table, unique

BASE = EXP / "015"
ORDER = BASE / "field_order"
DATA = HERE / "order"
sys.path.insert(0, str(ORDER))
import results as original
from order_plan import PHASES, core, digest, packed, sha
import order_plan as plan


def load_source():
    cfg = read(plan.CONFIG)
    ref = read(plan.STAMP.parent / "dev40-v1.json")
    require(cfg["ledger"] == sha(plan.LEDGER) and cfg["code"] == plan.inputs(), "changed protocol")
    require(cfg["parent_fp"] == ref["config_sha256"] and cfg["parent_seq"] == ref["event_seq"]
            and ref["aliases_sha256"] == sha(core.ALIASES), "changed baseline")
    # targets checks the photo IDs and hashes against the manifest. It never opens images.
    gts, fingerprint = core.targets(SimpleNamespace(config={"phase": "dev40", "sources": cfg["images"]}))
    early = unique(records(BASE / "dataset/dev8.jsonl"), "id")
    shots = unique(records(predictions("dev40-v1")), "id")
    require(ref["annotation_sha256"] == fingerprint and len(gts) == len(shots) == 40
            and len(early) == 8 and early.keys() <= shots.keys()
            and all(s["sha256"] == shots[s["id"]]["sha256"] for s in cfg["images"] + list(early.values())),
            "different development population")
    return cfg, gts, early, shots, ref["first"]["rows"]


def panel_files(phase, summary):
    files = {}
    for name, label in (("graphs.jsonl", "graph"), ("index.json", "index")):
        blob = gzip.decompress((DATA / phase / (name + ".gz")).read_bytes())
        require(digest(blob) == summary[label + "_sha256"], "changed " + phase + "/" + name)
        files[label] = blob
    return [json.loads(s) for s in files["graph"].splitlines()], json.loads(files["index"])


def invocation_counts(index, keys):
    require(index.keys() == keys, "different set of requests")
    trials = {}
    layouts = {}
    for task, rec in index.items():
        if rec == {"state": "upstream_failed"}:
            continue
        origin, runs = rec["origin"], rec["trials"]
        require(task.split("/", 1)[1] == rec["parent"] and runs
                and trials.setdefault(origin, runs) == runs, "inconsistent attempt " + task)
        group = layouts.setdefault(rec["group"], {})
        for stage, layout in (("previous", rec["previous"]), ("first", runs[0]["order"]),
                              ("selected", runs[-1]["order"])):
            counts = group.setdefault(stage, {k: Counter() for k in ("root", "fields", "first")})
            counts["root"]["/".join(layout["root"]) if layout else "unobserved"] += 1
            for field in ("fields", "first"):
                counts[field].update(layout.get(field, {}))
    first_keys = Counter()
    identifiers = set()
    for runs in trials.values():
        first_keys.update(runs[0]["order"].get("first", {}))
        for run in runs:
            ident = run["id"]
            require(ident not in identifiers and run["path"] == f"raw/{ident[:2]}/{ident}",
                    "repeated or misplaced attempt")
            identifiers.add(ident)
    stats = dict(requests=len(index), executed_origins=len(trials), attempts=len(identifiers),
                 actual_first_edge_keys=first_keys, per_request_keys=layouts,
                 first_outcomes=Counter(a[0]["outcome"] for a in trials.values()),
                 selected_outcomes=Counter(a[-1]["outcome"] for a in trials.values()))
    return stats, identifiers


def before(gt, shot, condition, reference):
    # The original compact predictions omit parser diagnostics. Match boxes and edges
    # again, retaining only those diagnostic counts from the sealed parent report.
    graph = shot["graphs"][condition]
    nodes = shot["pools"][graph["pool"]]
    det = core.detect(gt, nodes)
    hit, reverse, _, _ = core.match(gt, det, graph["edges"])
    row = dict(id=gt["id"], group=gt["group"], state=graph["status"], both=det["both"],
               hit=bool(hit), reverse=bool(reverse), n=len(nodes or []), e=len(graph["edges"]),
               issues=reference["issues"], missing=len(reference["missing"]),
               empty=bool(graph["status"] == "ok" and not graph["edges"]
                          and not reference["issues"] and not reference["missing"]))
    require(all(row[k] == reference[k] for k in ("state", "both", "hit", "reverse", "e", "group"))
            and row["empty"] == reference["normal_empty"], "different baseline " + condition + "/" + gt["id"])
    return row


def after(gt, pools, condition, view, keys):
    graph = view["graph"]
    pool = pools[condition["nodes"]]
    require(set(view["requests"]) <= keys and len(set(view["requests"])) == len(view["requests"]),
            "unregistered dependency")
    if condition["method"] == "joint":
        nodes = graph["nodes"] if graph else None
    else:
        nodes = pool
        require(graph is None or graph["nodes"] == pool, "changed input candidates")
    ids = {n["uid"] for n in nodes or []}
    require(len(ids) == len(nodes or []) and all({e["subject_id"], e["object_id"]} <= ids
            for e in (graph or {}).get("edges", [])), "invalid endpoints")
    recomputed = original.score(gt, graph, nodes)
    require(packed(recomputed) == packed(view["score"]), "different prediction score " + gt["id"])
    return recomputed


def comparison(series, early, weights):
    base, first, selected = series
    groups = {k: {x["id"] for x in base if x["group"] == k} for k in {x["group"] for x in base}}
    groups.update(first8=set(early), other32={x["id"] for x in base} - early.keys())
    strata = {k: [original.total([r for r in rows if r["id"] in ids]) for rows in series]
              for k, ids in groups.items()}
    return dict(base=original.total(base), first=original.total(first), selected=original.total(selected),
                strata=strata, contrast=core.compare(base, first, weights), retry=core.compare(base, selected, weights))


def score(phase, source):
    cfg, gts, early, shots, reference = source
    dest = ORDER / "reports" / phase
    report = read(dest / "summary.json")
    require(report["registration"] == digest(cfg) and report["version"] == original.AUDIT
            and report["phase"] == phase and report["changes_sha256"] == sha(dest / "changes.tsv"),
            "changed registration or results")
    rows, index = panel_files(phase, report)
    changes = table(dest / "changes.tsv")
    cells = {(r["condition"], r["variant"], r["image"]): r for r in table(plan.LEDGER) if r["phase"] == phase}
    require(len(rows) == len(changes) == len(cells) == report["cells"], "incomplete panel")
    weights = core.bootstrap_weights(gts)
    seen, keys = set(), set()
    scores = {}
    offset = 0
    for cid, condition in plan.SCOPES.items():
        if plan.partition(condition) != phase:
            continue
        previous = unique(reference[cid], "id")
        for arm in plan.variants(condition):
            series = ([], [], [])
            for gt in gts:
                ident = gt["id"]
                shot = shots[ident]
                key = cid, arm, ident
                cell, row, change = cells[key], rows[offset], changes[offset]
                offset += 1
                require(key not in seen and (row["condition"], row["variant"], row["image"]) == key
                        and row["first8"] == (ident in early) and cell["pool"] == condition["nodes"]
                        == shot["graphs"][cid]["pool"], "unregistered row " + str(key))
                seen.add(key)
                claims = {a + "/" + t for a, t in plan.claims(None, condition, ident, shot["pools"], arm)}
                require(len(claims) == int(cell["claims"]) and digest(sorted(claims)) == cell["claim_set_sha256"]
                        and len(shot["pools"][cell["pool"]]) == int(cell["candidates"]), "different tasks")
                keys.update(claims)
                a = before(gt, shot, cid, previous[ident])
                require(packed(a) == packed(row["baseline"]), "different parent score " + str(key))
                b, c = (after(gt, shot["pools"], condition, row[v], claims) for v in ("first", "selected"))
                for seq, r in zip(series, (a, b, c), strict=True):
                    seq.append(r)
                expected = dict(id=ident, group=gt["group"], condition=cid, arm=arm, base=int(a["hit"]),
                                first=int(b["hit"]), selected=int(c["hit"]), base_reverse=int(a["reverse"]),
                                first_reverse=int(b["reverse"]), first_edges=b["e"], status=b["state"])
                require({k: str(v) for k, v in expected.items()} == change, "different paired row " + str(key))
            scores[cid + "/" + arm] = comparison(series, early, weights)
    require(seen == cells.keys() and packed(scores) == packed(report["scores"]), "different comparison")
    stats, attempts = invocation_counts(index, keys)
    require(all(packed(report[k]) == packed(v) for k, v in stats.items()), "different request statistics")
    require(original.markdown(phase, dict(scores=scores)) == (dest / "RESULTS.md").read_bytes(),
            "different published table")
    print(f"{phase}: {len(scores)} variants, {len(seen)} paired graphs, {len(keys)} requests, "
          f"{len(attempts)} attempts, both views and all paired scores matched")
    for tag in ("A-OQ-PQ/fields", "A-OG-PG/fields", "A-D-PQ/fields", "A-D-PG/fields",
                "A-OQD-PQ/fields", "A-OGD-PG/fields"):
        if tag in scores:
            a, b = scores[tag]["base"], scores[tag]["first"]
            print(f"  {tag} hit {a['hit']} -> {b['hit']}/40, reverse {a['reverse']} -> {b['reverse']}/40")
    return attempts


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phases", nargs="*", metavar="PHASE", help="main, dino or relay, default all exported panels")
    opt = cli.parse_args()
    phases = opt.phases or [p for p in PHASES if p != "relay" or (DATA / p).is_dir()]
    require(phases and len(set(phases)) == len(phases) and set(phases) <= set(PHASES), "unknown or empty panel")
    source = load_source()
    unique_runs = set().union(*(score(p, source) for p in phases))
    print(f"distinct recorded attempts across these panels: {len(unique_runs)}")
