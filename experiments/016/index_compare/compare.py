"""Paired Japanese lexical lookup on immutable TUM/EgoViz observations. No origin or inventory labels."""
from collections import defaultdict, Counter
from pathlib import Path
import argparse
import gzip
import os
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.path[:0] = [str(EXP), str(EXP / "local_compare")]
import bridge
import history
import records
from records import Source, base, digest, packed, sha, require, stream_rows

D = ("R2-D", "R2-geo")
ALL = tuple(c for c in base.CONDITIONS if not c.startswith("R2") or c in D)
RUNS = {
    "tum": ("tum-pilot-v1", "tum", "pilot"),
    "ego": ("ego-pilot-v1", "ego", "pilot"),
    "box": ("box-k2-v1", "ego", "ego_7115c084e3af"),
    "tum-all": ("tum-k2-v1", "tum", "all"),
    "ego-all": ("ego-k2-v1", "ego", "all"),
}


def verified(src, ident, cond, raw):
    tid = cond + "/" + ident
    row = src.row(tid)
    if cond.startswith("R0"):
        req, result, _, _ = src.evidence(tid)
        require(req == base.v.request(cond[-1], base.DESCRIBE, raw), "wrong caption input")
        require(row["text"] == (result.get("text", "") if row["outcome"] == "ok" else "") and not row["nodes"] and not row["edges"],
                "caption export mismatch")
    elif cond.startswith("R1") or cond == "R2-D":
        src.verify_parent(tid, raw)
    elif cond == "R2-geo":
        parent = src.verify_parent("R2-D/" + ident, raw)
        require(row["outcome"] == parent["outcome"] and row["nodes"] == parent["nodes"]
                and row["edges"] == base.geometry(row["nodes"]), "D geometry mismatch")
    else:
        src.pool(cond, ident, raw)
    return row


def material(scope, conditions):
    name, dataset, subset = RUNS[scope]
    src = Source(name)
    require(src.cfg["dataset"] == dataset, "wrong data")
    catalog = {r["id"]: r for r in stream_rows(EXP / "inputs" / (dataset + ".jsonl"))}
    per_clip = defaultdict(list)
    for r in catalog.values():
        per_clip[r["clip_id"]].append(r)
    expected = {r["id"] for clip, items in per_clip.items() if subset in ("pilot", "all", clip)
                for r in ([items[len(items)//2]] if subset == "pilot" else items)}
    require(expected == src.sources.keys(), "incomplete run")
    groups = bridge.segments(dataset)
    by_clip = defaultdict(dict)
    receipts = {}
    for ident, frame in sorted(src.sources.items()):
        require(catalog[ident] == frame, "changed image metadata")
        raw = src.raw(ident)
        clip = frame["clip_id"]
        by_clip[clip][frame["frame_id"]] = {c: verified(src, ident, c, raw) for c in conditions}
        for tid in sorted(set(src.verified) | {c + "/" + ident for c in conditions}):
            task = src.tasks[tid]
            receipts[tid] = digest([task, src.ends.get(task.get("selected_attempt_id")),
                                    [src.art[k] for k in task.get("output_artifact_ids", [])],
                                    src.pred.get(tid)])
        # Avoid holding image-bearing requests in memory across long videos.
        src.verified.clear()
    src.check_pin()
    sources = {}
    for clip, observations in by_clip.items():
        inputs = [f for f in groups[clip] if "K2" in f["selected"]]
        wanted = [inputs[len(inputs)//2]] if subset == "pilot" else inputs
        require({f["frame_id"] for f in wanted} == observations.keys() and all(
                f["t_ms"] == observations[f["frame_id"]][conditions[0]]["t_ms"]
                and f["split"] == "development" for f in wanted), "incomplete time series")
        sources[clip] = (wanted, observations)
    return sources, dict(run=name, manifest=src.pin["manifest.json"], selected_sha256=digest(receipts),
                         receipts=len(receipts), dataset=dataset, subset=subset,
                         conditions=conditions, images=len(expected), files={
        p.name: sha(p) for p in [Path(__file__), Path(bridge.__file__), Path(history.__file__),
                                 Path(base.__file__), Path(records.__file__),
                                 EXP / (dataset + "_frames.jsonl"), EXP / "queries" / (dataset + ".jsonl")]})


def partition(clip, frames, observations, condition, sample):
    selected = [f for f in frames if sample in f["selected"]]
    require(selected, "missing frames")
    if sample == "K4":
        selected.sort(key=lambda f: f["k4_order"])
    look = {f["frame_id"]: observations[f["frame_id"]][condition] for f in selected}
    strategy = "independent" if sample == "K4" else "features"
    events, joins, problems = bridge.convert(selected, look, strategy)
    idx = history.index_frames(selected, events, sample)
    require(all(e["source_ref"]["task_id"] == look[e["frame_id"]]["task_id"] for e in events),
            "unlinked event")
    if sample == "K4":
        require(not joins and len(events) == len(idx["entities"]), "K4 tracking")
    return dict(clip=clip, condition=condition, sample=sample, tracking=strategy,
                tasks=[dict(frame_id=r["frame_id"], outcome=r["outcome"], task_id=r["task_id"],
                            source_ref=r["source_ref"], t_ms=r["t_ms"]) for r in look.values()],
                outcomes=dict(Counter(r["outcome"] for r in look.values())), problems=problems,
                associations=joins, index=idx)


def results(part, questions):
    condition = part["condition"]
    idx = part["index"]
    caption = condition.startswith("R0")
    for q in questions:
        require(q["segment"] == part["clip"] and history.parsed(q)["mode"] == "last"
                and max(x["t_ms"] for x in part["tasks"]) <= q["at_ms"], "question scope")
        for level in ([0] if caption else [1, 2, 3, 4]):
            native = bridge.answer(idx, q, level)
            if level in (1, 2, 3):
                require(native["state"] == "unsupported" and not native["ranked"], "changed last support")
            # Same target with time intent removed. This is not a last-seen answer.
            lookup = bridge.answer(idx, dict(q, mode="find"), level)
            chosen = native if level == 4 else lookup
            if level == 0:
                require(native["ranked"] == lookup["ranked"], "caption-only semantics changed")
            for out in (native, lookup):
                require(all(h["last_seen_ms"] <= q["at_ms"] and
                            all(e["t_ms"] <= q["at_ms"] for e in h["links"])
                            for h in out["ranked"]), "future evidence")
            top = chosen["ranked"][0] if chosen["ranked"] else {}
            seen = top.get("last_seen_ms")
            yield dict(sample=part["sample"], condition=condition, clip=q["segment"], question=q, level=level,
                       native=native, find=lookup, selected="native" if level == 4 else "find",
                       top=dict(item=top.get("entity_id"), seen=seen, depth=len(top.get("path", [])),
                                issues=top.get("issues", []), state=chosen["state"],
                                cited=[a["frame_id"] for a in top.get("links", [])]))


def aggregate(rows):
    counters = defaultdict(Counter)
    pairs = defaultdict(Counter)
    groups = defaultdict(dict)
    for r in rows:
        k = r["sample"] + "/" + r["condition"]
        m = counters[k + "/I" + str(r["level"])]
        t = r["top"]
        m["questions"] += 1
        m["hit"] += int(t["item"] is not None)
        m["native_unsupported"] += int(r["native"]["state"] == "unsupported")
        m["parent"] += int(t["depth"] > 0)
        m["nested"] += int(t["depth"] > 1)
        m["expired"] += int("expired" in t["issues"])
        m["conflict"] += int("conflict" in t["issues"])
        m["ambiguous"] += int(t["state"] == "ambiguous")
        m["route_no_issues"] += int(t["depth"] > 0 and not t["issues"] and t["state"] == "confirmed")
        qid = r["question"]["query_id"]
        require(r["level"] not in groups[k, qid], "duplicate result")
        groups[k, qid][r["level"]] = t
    for (k, qid), g in groups.items():
        if 0 in g:
            continue
        require(set(g) == set(range(1, 5)), "incomplete ladder")
        for a,b in ((1,2), (2,3), (3,4)):
            v = pairs[k + f"/I{a}-I{b}"]
            p,q = g[a],g[b]
            v["questions"] += 1
            v["gained"] += int(p["item"] is None and q["item"] is not None)
            v["lost"] += int(p["item"] is not None and q["item"] is None)
            v["changed_item"] += int(bool(p["item"] and q["item"] and p["item"] != q["item"]))
            v["added_path"] += int(q["depth"] > 0 and not p["depth"])
            v["removed_expiry"] += int("expired" in p["issues"] and q["item"] is not None
                                        and "expired" not in q["issues"])
    return dict(levels=counters, pairs=pairs)


def evaluate(scope, d_only):
    conditions = D if d_only else ALL
    sources, spec = material(scope, conditions)
    samples = ("K2",) if spec["subset"] == "pilot" else ("K0", "K1", "K2", "K4")
    parts = [partition(clip, frames, observations, c, k) for clip,(frames,observations) in sorted(sources.items())
             for c in conditions for k in samples]
    # The serialized indexes depend only on model predictions and source frames.
    freeze = digest(parts)
    qs = defaultdict(list)
    for q in stream_rows(EXP / "queries" / (spec["dataset"] + ".jsonl")):
        qs[q["segment"]].append(q)
    require(all(len(qs[k]) == len({q["query_id"] for q in qs[k]}) == 10 for k in sources), "questions")
    rows = [r for part in parts for r in results(part, qs[part["clip"]])]
    require(freeze == digest(parts), "query changed observations")
    total = aggregate(rows)
    spec.update(samples=samples, partitions=len(parts), index_sha256=freeze, rows=len(rows),
                note="Retrieval coverage only. No physical item, parent, visibility or clock ground truth.")
    return parts, rows, dict(spec=spec, **total)


def save_or_check(path, data, save):
    if save and not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as handle:
            handle.write(gzip.compress(data, mtime=0) if path.suffix == ".gz" else data)
    stored = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    require(data == stored, "replay mismatch " + str(path))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("scope", choices=RUNS)
    ap.add_argument("--d-only", action="store_true")
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()
    parts, rows, stats = evaluate(args.scope, args.d_only)
    dest = HERE / "reports" / (args.scope + ("-d" if args.d_only else "") + "-v1")
    for name, data in (("indexes", parts), ("questions", rows)):
        save_or_check(dest / (name + ".jsonl.gz"), records.lines(data), args.save)
    save_or_check(dest / "summary.json", packed(stats) + b"\n", args.save)
    print(dest.name, len(parts), len(rows), stats["spec"]["index_sha256"])
