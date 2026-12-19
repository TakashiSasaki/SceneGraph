"""Check localization, naming and grouping errors against confirmed, visible C02 objects."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from masks_audit import HERE, collect, detail, score
from design import FRAME_IDS, TRIALS, require, s, tsv
import grid_pairs
import opportunity
import by_object
from by_object import GROUPS

m = score.metric
CAUSES = ("incomplete", "typed", "shared", "name", "no_box")


def count_error(nodes, refs):
    expected = Counter(g["category"] for g in refs)
    found = Counter(m.category(n) or "unknown" for n in nodes)
    return dict(expected=expected, found=found, total_abs=abs(len(nodes)-len(refs)),
                class_abs=sum(abs(expected[k]-found[k]) for k in set(expected) | set(found)))


def evidence(node, ref):
    if not node:
        return None
    return dict(id=node["id"], label=node["label"], normalized=m.category(node),
                iou=m.iou(node["bbox"], ref["bbox"]), bbox=node["bbox"], text=node.get("text", ""))


def assess(nodes, edges, refs, threshold, ready):
    require(len({n["id"] for n in nodes}) == len(nodes), "duplicate ID")
    ids = {n["id"] for n in nodes}
    links = {(e["subject_id"], e["predicate"], e["object_id"]) for e in edges}
    require(all(a in ids and b in ids for a, _, b in links), "missing endpoint")
    require(ready or not (nodes or edges), "incomplete graph is not empty")
    position = m.assignment(nodes, refs, threshold)
    typed = m.typed_assignment(nodes, refs, threshold)
    results = {}
    for g in refs:
        k, parent, pred = g["id"], g["parent"], g["relation"]
        same = [n for n in nodes if m.category(n) == g["category"]]
        def similarity(n):
            return m.iou(n["bbox"], g["bbox"])
        nearest = max(same, key=similarity, default=None)
        overlap = [n for n in nodes if similarity(n) >= threshold]
        if not ready:
            why = "incomplete"
        elif k in typed:
            why = "typed"
        elif nearest and similarity(nearest) >= threshold:
            why = "shared"
        else:
            why = "name" if overlap else "no_box"
        if threshold == .5 and ready:
            require(why == detail.miss_status(g, nodes, typed.get(k)), "reason drift")
        pair = k in typed and parent in typed
        hit = pair and (typed[k]["id"], pred, typed[parent]["id"]) in links
        reverse = pair and (typed[parent]["id"], pred, typed[k]["id"]) in links
        results[k] = dict(cause=why, position=evidence(position.get(k), g), typed=evidence(typed.get(k), g),
                          nearest_same=evidence(nearest, g), overlapping=len(overlap),
                          paired=pair, hit=hit, reverse=reverse,
                          code_hit=bool(g["code"] and k in typed and m.code_in(typed[k], g["code"])))
    return results


def confirm(x, layer, found):
    require({r["id"] for r in x["objects"]} == set(found) and len(found)==len(x["objects"]), "object list")
    for obj in x["objects"]:
        old, now = obj[layer], found[obj["id"]]
        require((old["box"], old["typed"], old.get("typed_both", False),
                 old.get("typed_hit", False), old.get("reverse", False)) ==
                ((now["position"] or {}).get("id"), (now["typed"] or {}).get("id"), now["paired"],
                 now["hit"], now["reverse"]), "disagreement at IoU 0.50")


def compare(t, x, events, pixels, pool):
    key = x["image"]
    ref = score.references()[key]
    refs = list(ref["nodes"].values())
    event = events[x["pool_task" if pool else "decision_task"]]
    path = x["pool_file" if pool else "final_file"]
    require(event["source_ref"] == path and event["id"] == key and event["run"] == t.name, "unlinked source")
    payload = opportunity.response(t, event)
    layer = "pool" if pool else "scored"
    ready = pool or x["status"] == "ok"
    require(x["status"] in {"ok", "incomplete"} and
            (pool or payload.get("_outcome", "ok") == x["status"]), "status")
    nodes = payload["nodes"] if ready else []
    edges = [] if pool or not ready else payload["edges"]
    require(len(nodes) == x["counts"]["pooled" if pool else "kept"], "wrong node count")
    marks = {f"{v:.2f}": assess(nodes, edges, refs, v, ready) for v in detail.THRESHOLDS}
    base = marks["0.50"]
    confirm(x, layer, base)
    matches = {k: r["typed"]["id"] for k, r in base.items() if r["typed"]}
    merged, dup = detail.merge_and_duplicates(nodes, refs, matches)
    objects = []
    for g in refs:
        k = g["id"]
        size, visibility, printing = detail.attributes(key, g, pixels[key, k])
        objects.append(dict(id=k, category=g["category"], group=GROUPS[g["category"]], bbox=g["bbox"],
                            code=g["code"], parent=g["parent"], predicate=g["relation"], size=size,
                            visibility=visibility, printing=printing, pixels=g["pixels"],
                            checks={h: rows[k] for h, rows in marks.items()}))
    return dict(**t.parameters(), layer=layer, mode=x["mode"][:2] if pool else x["mode"], image=key,
                evidence=path, sha256=event["files"]["output.json"], ready=ready, missing=len(payload["incomplete"]),
                nodes=len(nodes), counts=count_error(nodes, refs), merged=merged, duplicates=dup, objects=objects)


def count_object(o, r):
    return Counter(visible=1, position=int(bool(r["position"])), any_box=int(r["overlapping"] > 0),
                   name_any=int(bool(r["nearest_same"])), paired=int(r["paired"]), hit=int(r["hit"]),
                   reverse=int(r["reverse"]), codes=int(bool(o["code"])), code_hit=int(r["code_hit"]),
                   **{cause: int(cause == r["cause"]) for cause in CAUSES})


def summarize(records):
    table = defaultdict(Counter)
    counts = defaultdict(Counter)
    for row in records:
        key = tuple(row[v] for v in ("model", "tiles", "max_depth", "box", "layer", "mode"))
        counts[key].update(images=1, ready=int(row["ready"]), issues=int(bool(row["missing"])),
                           candidates=row["nodes"], merged=len(row["merged"]), duplicates=len(row["duplicates"]),
                           total_abs=row["counts"]["total_abs"], class_abs=row["counts"]["class_abs"])
        for o in row["objects"]:
            labels = ["all", o["group"], "category/" + o["category"]]
            if o["group"] == "item":
                labels += ["item/visibility/" + o["visibility"], "item/size/" + o["size"]]
            if o["code"]:
                labels += ["code/" + o["printing"]]
            for threshold, r in o["checks"].items():
                values = count_object(o, r)
                for label in labels:
                    table[key, label, threshold].update(values)
    def fields(key):
        row = dict(zip(("model", "tiles", "depth", "detector", "layer", "mode"), key, strict=True))
        if row["mode"].startswith("r1"):
            row["detector"] = "-"
        return row
    rows, costs = [], []
    for (key, group, overlap), c in sorted(table.items()):
        require(sum(c[k] for k in CAUSES) == c["visible"], "missing cause")
        if group in {"all", "item", "box", "other"}:
            require(c["visible"] == {"all":72, "item":20, "box":40, "other":12}[group], "wrong denominator")
        rows.append(dict(**fields(key), group=group, iou=overlap, **c))
    for key, c in sorted(counts.items()):
        require(c["images"] == len(FRAME_IDS), "missing photo")
        costs.append(dict(**fields(key), **c))
    return rows, costs

def run(blocks, save=False):
    require(blocks in {9, 12}, "select a registered snapshot")
    profiles = score.register()
    pixels = collect()
    sources, records = {}, []
    for t in TRIALS[:blocks*2]:
        block = f"{t.model}-t{int(t.tiles)}-d{t.max_depth}"
        proof = HERE.parent / "pairs" / block / "proof.json"
        rows, stamp = grid_pairs.verified(t, profiles[t.name])
        require(s.read(proof)["proofs"][t.name] == stamp, "unverified pair")
        sources[t.name] = dict(pair=s.sha(proof), trial=stamp)
        folder = score.REPORTS / t.name
        entries = grid_pairs.decode((folder / "events.jsonl.gz").read_bytes())
        events = {e["task"]: e for e in entries}
        require(len(entries) == len(events) == s.read(folder / "receipt.json")["tasks"], "missing event")
        pools = {}
        for x in rows:
            pid = x["pool_task"]
            if pid not in pools:
                pools[pid] = x
                records.append(compare(t, x, events, pixels, True))
            else:
                prev = pools[pid]
                require(x["pool_file"] == prev["pool_file"] and
                        [(o["id"],o["pool"]) for o in x["objects"]] ==
                        [(o["id"],o["pool"]) for o in prev["objects"]], "different shared candidates")
            records.append(compare(t, x, events, pixels, False))
        require(len(rows) == 2*len(pools), "unpaired views")
    require(len(records) == len({(r["run_id"], r["mode"], r["image"]) for r in records}) == blocks*54,
            "missing cells")
    summary, counts = summarize(records)
    require(len(counts) == 9*blocks, "missing totals")
    files = {"cases.jsonl.gz":score.compressed(records), "summary.tsv":tsv(summary), "counts.tsv":tsv(counts)}
    helpers = {Path(p).name:s.sha(Path(p)) for p in
               (__file__, grid_pairs.__file__, opportunity.__file__, m.__file__, detail.__file__,
                m.assignment.__code__.co_filename, score.__file__, by_object.__file__)}
    proof = dict(inputs=sources, masks=s.sha(HERE/"masks.json"), helpers=helpers,
                 cases=len(records), hashes={k:s.digest(v) for k,v in files.items()})
    files["proof.json"] = s.packed(proof) + b"\n"
    for name, data in files.items():
        score.publish(HERE / "reports" / f"{blocks:02d}" / name, data, save)
    print(blocks, len(records), len(summary), s.digest(proof))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("blocks", type=int, choices=(9, 12))
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    run(args.blocks, args.save)
