"""Compare selected Qwen and Gemma direct responses on the same TUM frames, without inference."""
import argparse
from collections import Counter
import gzip
import json
import re

import generation_limits as gl
from generation_limits import audit, check, ev, td, timing, tsv, unique, write_or_verify
from node_copies import node_stats
import tum_frame_view as boxes
import replay_recognition as replay

BASE = td.BASE/"paired"
MODELS = ("Q", "G")
PAIRS = ("QG", "DQ", "DG")
PILOT = "tum-pilot-v1"
CAPS = ("output", "context", "both")


def destination(through):
    return BASE/("pilot" if through is None else f"through-{through}")


def read_group(through, items, pin):
    """Use either the six old pilot images or complete new clip pairs, never a mixture."""
    if through is None:
        folder = ev.SOURCE/"reference"
        tasks, raw = ev.block(folder, False)
        tasks = [t for t in tasks if t["run"] == PILOT and t["condition"] in audit.DIRECT]
        records = [r for r in raw if r["run"] == PILOT and r["task"].split("/")[0] in audit.DIRECT]
        check(len(tasks) == len(records) == 24, "pilot size")
        replay.validate(records, tasks)
        unit = {r["task"].split("/")[1] for r in records}
        selected = [s for s in items if s["id"] in unit]
        check(Counter(s["clip_id"] for s in selected) == {c:1 for c in td.ORDER}, "pilot sequence set")
        yield folder, tasks, records, {}
        return
    for clip in td.indices(through):
        for model in MODELS:
            folder = td.where(model, clip)
            tasks, raw = ev.block(folder, True)
            td.check_complete(model, [clip], tasks, items)
            stamps = td.check_times(folder, tasks, raw, pin, clip)
            yield folder, tasks, raw, stamps


def contexts(where, groups, capture, write):
    ids = sorted({(j["run"], j["server"]) for _, tasks, _, _ in groups for j in tasks})
    if capture:
        out = []
        for run, server in ids:
            check(re.fullmatch(r"[QG]-[0-9a-f]{12}", server), "invalid server id")
            src = audit.run_path(run)/"servers"/server/"props.json"
            content = src.read_bytes()
            props = json.loads(content)
            out.append(dict(run=run, server=server, slots=props["total_slots"],
                            context=props["default_generation_settings"]["n_ctx"], sha256=audit.digest(content)))
        write_or_verify(where, {"servers.tsv":tsv(out)}, write)
    props = unique(gl.read_table(where/"servers.tsv"), "run", "server")
    check(sorted(props) == ids and all(v["slots"] == "1" and v["context"] == "8192"
          and re.fullmatch("[0-9a-f]{64}", v["sha256"]) for v in props.values()), "unexpected server state")
    return props


def pairs(a, b):
    """Spatial association without consulting labels or graph edges."""
    boxes.check_nodes(a)
    boxes.check_nodes(b)
    out = []
    for i, j, overlap in boxes.match(a, b):
        x, y = a[i], b[j]
        same = x["label"].strip().casefold() == y["label"].strip().casefold()
        out.append(dict(left=x["id"], right=y["id"], left_label=x["label"], right_label=y["label"],
                        iou=round(overlap, 8), same=int(same)))
    check(len(out) == len(unique(out,"left")) == len(unique(out,"right")), "non-unique box association")
    return out


def edge_pairs(q, g, links):
    match = {r["left"]:r["right"] for r in links}
    gemma = {(v["subject_id"], v["predicate"], v["object_id"]) for v in g}
    return sum((match.get(e["subject_id"]), e["predicate"], match.get(e["object_id"])) in gemma for e in q)


def compare_frame(src, detector, by, data, pilot):
    frame = src["frame_id"]
    check(src["id"] == detector["id"] and detector["sha256"] == src["sha256"], "different detector input")
    row = dict(clip=src["clip_id"], frame=frame, ms=src["t_ms"], image=src["sha256"], pilot=int(pilot),
               dino_task=detector["task_id"], D_nodes=len(detector["nodes"]))
    nodes = {"D":detector["nodes"]}
    edges = {}
    for model in MODELS:
        desc, graph = [by[(name+"/"+src["id"],)] for name in td.conditions(model)]
        check(desc["source"] == graph["source"] == src["sha256"] and desc["run"] == graph["run"]
              and desc["model"] == graph["model"] == model, "mismatched model or image")
        info = data[graph["attempt"]]
        nodes[model], edges[model] = info["nodes"], info["edges"]
        exact = graph["kept_distinct"] if graph["outcome"] == "ok" else 0
        fields = dict(caption=desc["outcome"], caption_attempt=desc["attempt"],
                      status=graph["status"], attempt=graph["attempt"], boundary=graph["boundary"],
                      nodes=len(nodes[model]), distinct=exact, edges=len(edges[model]),
                      graph_body=graph["body"])
        row.update({model+"_"+k:v for k, v in fields.items()})
    links, common = [], []
    for label in PAIRS:
        rel = pairs(nodes[label[0]], nodes[label[1]])
        row[label+"_matches"] = len(rel)
        row[label+"_names"] = sum(k["same"] for k in rel)
        if label == "QG":
            common = rel
        links.extend(dict(frame=frame, pair=label, **k) for k in rel)
    row["QG_edges"] = edge_pairs(edges["Q"], edges["G"], common)
    return row, links


def counts(group):
    out = dict(frames=len(group), pilot=sum(r["pilot"] for r in group),
               dino_frames=sum(r["D_nodes"] > 0 for r in group))
    for key in ("nodes", "edges"):
        buckets = Counter(("both" if q and g else "Q" if q else "G" if g else "neither")
                          for r in group for q, g in [(r["Q_"+key], r["G_"+key])])
        for name in ("both", "Q", "G", "neither"):
            out[key+"_"+name] = buckets[name]
    for pair in PAIRS:
        out[pair+"_frames"] = sum(r[pair+"_matches"] > 0 for r in group)
        for k in ("matches", "names"):
            out[pair+"_"+k] = sum(r[pair+"_"+k] for r in group)
    out["QG_edges"] = sum(r["QG_edges"] for r in group)
    return out


def detail(records):
    graph = records[0]["output"] == "graph"
    cuts = [r for r in records if r["boundary"] != "stop"]
    normal = [r for r in records if r["outcome"] == "ok"]
    counts = Counter(r["status"] for r in records)
    limits = Counter(r["boundary"] for r in records)
    check(len(records) == len(cuts)+len(normal)+counts["invalid"] and sum(limits[b] for b in CAPS) == len(cuts),
          "unsupported outcome")
    return dict(calls=len(records), cut=len(cuts), at_output=limits["output"], at_context=limits["context"],
                both=limits["both"], ok=len(normal), invalid=counts["invalid"],
                empty=counts["empty"] if graph else "-",
                nodes=counts["nodes"]+counts["edges"] if graph else "-", edges=counts["edges"] if graph else "-",
                accepted=sum(r["kept"] for r in normal) if graph else "-",
                distinct=sum(r["kept_distinct"] for r in normal) if graph else "-",
                accepted_edges=sum(r["kept_edges"] for r in normal) if graph else "-",
                triple8=sum(r["top_edge"] >= 8 for r in cuts) if graph else "-",
                node8=sum(r["node_run"] >= 8 for r in cuts) if graph else "-",
                periodic=sum(bool(r["periodic_chars"]) for r in cuts),
                top4_10=sum(r["top4"] >= 10 for r in cuts) if not graph else "-",
                signal=sum(r["signal"] for r in cuts),
                unmarked=len(cuts)-sum(r["signal"] for r in cuts),
                ok_marked=sum(r["signal"] for r in normal),
                spent_s=timing.elapsed(records), cut_s=timing.elapsed(cuts))


def build_tables(frames, calls):
    results, stats = [], []
    by = unique(calls, "attempt")
    for clip in ["all"]+list(dict.fromkeys(s["clip"] for s in frames)):
        part = [s for s in frames if clip == "all" or s["clip"] == clip]
        for scope in ("all", "new", "pilot"):
            chunk = [v for v in part if scope == "all" or (scope == "pilot") == bool(v["pilot"])]
            if not chunk:
                continue
            info = counts(chunk)
            results.append(dict(clip=clip, sample=scope, **info))
            for m in MODELS:
                for key in ["caption_attempt", "attempt"]:
                    group = [by[r[m+"_"+key],] for r in chunk]
                    condition = group[0]["condition"]
                    check(all(r["condition"] == condition for r in group), "different conditions")
                    d = detail(group)
                    if key == "attempt":
                        for attr in ("nodes", "edges"):
                            check(d[attr] == info[attr+"_"+m]+info[attr+"_both"], "different graph count")
                    stats.append(dict(clip=clip, sample=scope, condition=condition, **d))
    return results, stats


def analyze(args):
    items, pin, _ = td.inputs()
    prior = td.prior()
    with gzip.open(td.DETECTOR/"predictions.jsonl.gz", "rb") as f:
        detections = unique((d for d in map(json.loads, f) if d["condition"] == "R2-D"), "id")
    dest = destination(args.through)
    groups = list(read_group(args.through, items, pin))
    props = contexts(dest, groups, args.capture, args.write)
    sources = {s["id"]:s for s in items}
    expected = [s for s in items if (s["clip_id"] in td.indices(args.through) if args.through else
                (s["sha256"], "R1-Q") in prior)]
    calls, data = [], {}
    for path, jobs, records, times in groups:
        for task, rec in zip(jobs, records, strict=True):
            uid = task["task"].split("/", 1)[1]
            s = sources[uid]
            check(task["attempt"] == rec["attempt"] and rec["request"]["image_sha256"] == s["sha256"],
                  "input mismatch")
            if args.pixels:
                audit.verify_pixels(s, rec["request"], rec["payload"])
            ctx = int(props[task["run"], task["server"]]["context"])
            row = gl.diagnostic(task, rec, "frame", path, times, ctx, False)
            text = json.loads(rec["raw"])["choices"][0]["message"]["content"]
            graph = row["output"] == "graph"
            nodes = [d for k, d in gl.complete_objects(text) if k == "nodes"] if graph else []
            ns = node_stats(nodes)
            ok = task["outcome"] == "ok"
            parsed = replay.r.decode(row["model"], json.loads(text)) if graph and ok else dict(nodes=[],edges=[])
            if graph:
                data[row["attempt"]] = parsed
            if graph and ok:
                check(len(nodes) == len(parsed["nodes"]) == task["nodes"] and len(parsed["edges"]) == task["edges"],
                      "decoder counts differ")
            signal = (row["top_edge"] >= 8 or ns["longest"] >= 8) if graph else row["top4"] >= 10
            row.update(clip=s["clip_id"], frame=s["frame_id"], status=timing.category(task),
                       node_run=ns["longest"], signal=int(signal or bool(row["periodic_chars"])),
                       kept=len(parsed["nodes"]) if graph and ok else "-",
                       kept_distinct=ns["distinct"] if graph and ok else "-",
                       kept_edges=len(parsed["edges"]) if graph and ok else "-")
            calls.append(row)
    calls.sort(key=lambda r:(r["frame"], r["condition"]))
    by = unique(calls, "task")
    check(len(unique(calls,"attempt")) == 4*len(expected), "missing or reused response")
    frames, matches = [], []
    for src in expected:
        flags = {(src["sha256"], k) in prior for k in audit.DIRECT}
        check(len(flags) == 1, "pilot split differs by condition")
        row, links = compare_frame(src, detections[src["id"],], by, data, flags.pop())
        frames.append(row)
        matches.extend(links)
    check(sum(v["pilot"] for v in frames) == (args.through or 6), "pilot split differs")
    results, stats = build_tables(frames, calls)
    files = {"calls.tsv.gz":tsv(calls), "frames.tsv":tsv(frames), "counts.tsv":tsv(results),
             "summary.tsv":tsv(stats)}
    if matches:
        files["matches.tsv.gz"] = tsv(matches)
    write_or_verify(dest, files, args.write)
    print(len(frames), "paired images", len(calls), "verified calls", len(matches), "matches")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--through", type=int, choices=range(1,7))
    which.add_argument("--pilot", action="store_true", help="only the six old pilot images")
    ap.add_argument("--capture", action="store_true", help="verify server settings on the original machine")
    ap.add_argument("--pixels", action="store_true", help="rebuild the serialized image requests")
    ap.add_argument("--write", action="store_true", help="write missing files, never overwrite existing data")
    analyze(ap.parse_args())


if __name__ == "__main__":
    main()
