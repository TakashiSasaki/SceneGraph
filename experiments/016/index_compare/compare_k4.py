"""Build all-frame indexes while distinguishing same-frame parent conflicts from tracking.

Keep compare.py byte-for-byte for the published DINO and single-frame trials.
Only the K4 integrity check changes. Preserve all conflicts in the evidence.
"""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

import compare as original
from compare import bridge, history, records, digest, packed, require, sha, stream_rows


def verify_independent(events, associations, problems, idx):
    by_id = {e["entity_id"]: e for e in events}
    require(len(events) == len(by_id) == len(idx["entities"]) and
            all(len(rows) == 1 and rows[0]["event_id"] == by_id[entity]["event_id"]
                for entity, rows in idx["entities"].items()), "K4 reused a track")
    seen = set()
    for row in associations:
        require(set(row) == {"frame_id", "local_id", "conflicts"}, "K4 tracking attempt")
        fid = row["frame_id"]
        key = "track." + fid + "." + row["local_id"]
        event = by_id.get(key)
        require(key not in seen and event and event["frame_id"] == fid and
                event.get("status") == "unknown" and not event.get("parent_id") and
                not event.get("relation"), "K4 unresolved parent was assigned")
        seen.add(key)
        choices = [tuple(c) for c in row["conflicts"]]
        require(len(set(choices)) == len(choices) > 1 and all(
            rel in bridge.PARENTS and target != key and target in by_id and by_id[target]["frame_id"] == fid
            for rel, target in choices), "K4 invalid or cross-frame parent conflicts")
    require(len(seen) == problems.get("multiple_parents", 0) and
            seen == {k for k, e in by_id.items() if e.get("status") == "unknown"},
            "K4 conflict accounting")


def partition(clip, frames, observations, condition, sample):
    if sample != "K4":
        return original.partition(clip, frames, observations, condition, sample)
    selected = sorted((f for f in frames if sample in f["selected"]), key=lambda f: f["k4_order"])
    require(selected, "missing frames")
    look = {f["frame_id"]: observations[f["frame_id"]][condition] for f in selected}
    events, joins, problems = bridge.convert(selected, look, "independent")
    idx = history.index_frames(selected, events, sample)
    require(all(e["source_ref"]["task_id"] == look[e["frame_id"]]["task_id"] for e in events),
            "unlinked event")
    verify_independent(events, joins, problems, idx)
    return dict(clip=clip, condition=condition, sample=sample, tracking="independent",
                tasks=[dict(frame_id=r["frame_id"], outcome=r["outcome"], task_id=r["task_id"],
                            source_ref=r["source_ref"], t_ms=r["t_ms"]) for r in look.values()],
                outcomes=dict(Counter(r["outcome"] for r in look.values())), problems=problems,
                associations=joins, index=idx)


def evaluate(scope):
    sources, spec = original.material(scope, original.ALL)
    require(spec["subset"] != "pilot", "use compare.py for pilot runs")
    spec["files"][Path(__file__).name] = sha(Path(__file__))
    samples = ("K0", "K1", "K2", "K4")
    parts = [partition(clip, frames, observations, c, k) for clip, (frames, observations) in sorted(sources.items())
             for c in original.ALL for k in samples]
    freeze = digest(parts)
    qs = defaultdict(list)
    for q in stream_rows(original.EXP / "queries" / (spec["dataset"] + ".jsonl")):
        qs[q["segment"]].append(q)
    require(all(len(qs[k]) == len({q["query_id"] for q in qs[k]}) == 10 for k in sources), "questions")
    rows = [r for part in parts for r in original.results(part, qs[part["clip"]])]
    require(freeze == digest(parts), "query changed observations")
    spec.update(samples=samples, partitions=len(parts), index_sha256=freeze, rows=len(rows),
                note="Retrieval coverage only. No physical item, parent, visibility or clock ground truth.")
    return parts, rows, dict(spec=spec, **original.aggregate(rows))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scope", choices=("box", "tum-all", "ego-all"))
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()
    parts, rows, stats = evaluate(args.scope)
    dest = original.HERE / "reports" / (args.scope + "-v1")
    for name, data in (("indexes", parts), ("questions", rows)):
        original.save_or_check(dest / (name + ".jsonl.gz"), records.lines(data), args.save)
    original.save_or_check(dest / "summary.json", packed(stats) + b"\n", args.save)
    print(dest.name, len(parts), len(rows), stats["spec"]["index_sha256"])
