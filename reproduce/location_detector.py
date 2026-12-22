"""Recompute the 24-photo DINO baseline on CPU, or replay its saved 456 GPU / CPU queries."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import platform
import re
import sys
from unittest.mock import patch

import locate
from locate import EX, HERE, OUTPUT, ROOT, S, log, require, src
import cpu_dino
from isolation.replay import check_query

STUDY = EX/"016"
sys.path.insert(0, str(STUDY/"revisit/labels"))
sys.path.insert(0, str(STUDY/"scope_grid/dedup"))
import decode
import reduce
import recognition
require(decode.base is recognition, "unexpected recognition module")
from scoring import assignment

DIR = src.DIR/"detector"
ORIGINAL = STUDY/"revisit/labels/photos"
SECOND = S/"vocabulary/reports/comparison"
EXTRA = ("vase", "whiteboard", "tablet", "coffee maker", "counter", "pallet", "room",
         "fruit", "candy", "hook", "bolt", "bead", "terminal", "compartment")
QUERIES = (*recognition.VOCAB, *(word+"." for word in EXTRA))
ASSETS = cpu_dino.d.ASSETS
SOURCES = [ORIGINAL/"source.json", ORIGINAL/"attempts.jsonl.gz", SECOND/"evidence.json",
           SECOND/"attempts.jsonl.gz"]
DESIGN = DIR/"design.json"
TRIAL = "016-cpu-photo-dino"
# Original d6bbd0ec CPU run: all 456 attempts finished before the replay-only fix.
FIRST_MANIFEST = "f6f1487a6e2b8d1b74e57a6ed8a1bd0d4f3f11ee025c8c33a2f0467ef577be0d"
FIRST_DRIVER = "d7dc4300ad6d20762504fe8c9c738c82bb43e939fa4e0d74a293acf502494f98"


def load_gzip(path):
    with gzip.open(path) as f:
        return list(map(json.loads, f))


def spec_for(meta):
    return dict(image_sha256=meta["image"], query=meta["query"], model="Grounding DINO Tiny",
                detector_format=1, weights_manifest_sha256=log.sha(ASSETS))


def original_root(name):
    if name in ("public-v1", "render-v1", "render-pilot-v1", "rack-common-v1", "book-common-v1"):
        return STUDY/"runs"/name
    if name in ("bin-armbench-v1", "bin-wisdom-v1"):
        return STUDY/"bin_media/.local/runs"/name
    require(name == "missing-v1", "unknown detector source")
    return S/".local/runs"/name


def source_dir(meta):
    folder = original_root(meta["run"])
    attempt = meta["attempt"]
    require(re.fullmatch("[0-9a-f]{32}", attempt), "unsafe attempt ID")
    path = folder/"raw"/attempt[:2]/attempt
    require(path.resolve() == path and path.is_relative_to(ROOT), "redirected archive")
    return path


def requests(panel):
    for lock, path in zip(SOURCES[::2], SOURCES[1::2], strict=True):
        require(log.read(lock)["files"][path.name] == log.sha(path), "modified detector ledger")
    ledgers = {r["key"]: r for r in load_gzip(SOURCES[1])}
    extra = {r["task"]: r for r in load_gzip(SOURCES[3]) if r["selected"] and r["task"].startswith("one/")}
    graphs = {r["id"]: r for r in load_gzip(src.SOURCE/"graphs.jsonl.gz") if r["condition"] == src.CONDITION}
    require(len(ledgers) == 120 and len(extra) == 336 and len(graphs) == len(panel) == 24, "source coverage")
    jobs = {}
    for i, photo in sorted(panel.items()):
        ids = graphs[i]["receipts"]
        require(len(ids) == len(QUERIES) == 19 and ids[5:] == [f"one/{i}/{k}" for k in range(14)],
                "original query order")
        for k, (query, source) in enumerate(zip(QUERIES, ids, strict=True)):
            r = (ledgers if k < 5 else extra)[source]
            require(r["outcome"] == "ok", "original request failed")
            key = f"D/{i}/{k:02d}"
            meta = dict(photo=i, image=photo["photo"]["sha256"], query=query, index=k,
                        source=source, run=r["run"] if k < 5 else "missing-v1", attempt=r["attempt"],
                        request=r["input"] if k < 5 else r["request"], output=r["result"] if k < 5 else r["sha256"])
            require(source_dir(meta).relative_to(original_root(meta["run"])).as_posix()+"/output.json"
                    == r["path"], "wrong source path")
            jobs[key] = meta
    require(len(jobs) == len({x["source"] for x in jobs.values()}) == 456, "missing calls")
    return jobs


def checked(path, key, meta, size, request_hash):
    inp, out, raw = path/"input.json", path/"output.json", path/"raw.npz"
    require(all(p.resolve() == p and p.is_file() for p in (inp, out, raw)), "incomplete response "+key)
    spec = spec_for(meta)
    rec = log.read(out)
    require(log.read(inp) == spec and rec["request_sha256"] == request_hash and rec["outcome"] == "ok",
            "wrong request or failed inference "+key)
    result = rec["result"]
    require(result["raw_sha256"] == log.sha(raw) and result["raw_bytes"] == raw.stat().st_size and
            result["min_box_threshold"] == .20, "changed detector arrays "+key)
    check_query(key, spec, result, raw, size)
    return raw, result


def validate_labels(result, single_threshold):
    # All CPU queries and the 14 individual GPU queries use .25. Only the five
    # grouped GPU queries also archived .15 and .35. Never fabricate labels.
    labels = ("0.25",) if single_threshold else tuple(map(str, decode.stages.DECODED))
    for row in result["rows"]:
        require(all(isinstance(row["decoded"].get(k), str) for k in labels), "missing decoded strings")


def rebuild(i, values, *, cpu=False):
    """The same name selection, overlap handling and directed spatial rules as in the GPU study."""
    require(len(values) == 19 and [r["query"] for path, r in values] == list(QUERIES), "missing query")
    for k, (_, out) in enumerate(values):
        validate_labels(out, single_threshold=cpu or k >= 5)
    # Scope the legacy reader's label check to the cutoffs this device recorded.
    # The array, score, geometry and token checks in read_group stay unchanged.
    with patch.object(decode.stages, "DECODED", (.25,) if cpu else decode.stages.DECODED):
        groups = [decode.stages.read_group(path, out, k) for k, (path, out) in enumerate(values[:5])]
    original, _ = decode.decoded(groups, .20, "native")
    best, _ = decode.decoded(groups, .20, "best")
    first = decode.constrain(best, "budget", len(original))
    extra = src.relations.fuse(original, [out for _, out in values[5:]], "one", .20, recognition)[len(original):]
    require(not {n["label"] for n in first} & {n["label"] for n in extra}, "overlapping names")
    all_nodes = first + extra
    kept = reduce.select(all_nodes, reduce.clusters(all_nodes), src.metric.category)["types"]
    edges, _ = src.relations.spatial(kept)
    require(len({n["id"] for n in kept}) == len(kept), "duplicated ID")
    return dict(id=i, nodes=kept, edges=edges, before=len(all_nodes), original=len(original))


def process(panel, jobs, folder=None, tasks=None, fingerprint=None):
    graphs = {}
    calls = []
    sizes = {r["id"]: r["size"] for r in log.stream_rows(S/"panel/catalog.jsonl")}
    for i, photo in sorted(panel.items()):
        values = []
        for k in range(len(QUERIES)):
            key = f"D/{i}/{k:02d}"
            meta = jobs[key]
            if folder is None:
                path = source_dir(meta)
                require(log.sha(path/"output.json") == meta["output"], "historical answer changed "+key)
                request_hash = meta["request"]
            else:
                task = tasks[key]
                path = locate.selected(folder, task)
                request_hash = log.digest([fingerprint, spec_for(meta)])
                require(task["meta"] == meta and task["request_sha256"] == request_hash and
                        task["config_sha256"] == fingerprint and task["input_artifact_ids"] == [meta["image"]]
                        and task["outcome"] == "ok" and task["state"] == "finished", "task drift "+key)
            raw, result = checked(path, key, meta, sizes[i], request_hash)
            values.append((raw, result))
            calls.append(dict(key=key, attempt=path.name, rows=len(result["rows"]), raw=result["raw_sha256"],
                              predictions=log.digest(result["rows"]), forward=result["forward_s"]))
        graphs[i] = rebuild(i, values, cpu=folder is not None)
        if folder is None:
            require(all(graphs[i][k] == photo[k] for k in ("nodes", "edges")), "changed GPU graph "+i)
    return graphs, calls


def keyed(edges):
    return {(e["subject_id"], e["predicate"], e["object_id"]) for e in edges}


def aligned(a, b):
    """Return the original ID -> new ID mapping, matching identical labels and IoU >= 0.50."""
    forward = {}
    for label in sorted({n["label"] for n in a["nodes"]}):
        first = [n for n in a["nodes"] if n["label"] == label]
        second = [n for n in b["nodes"] if n["label"] == label]
        forward.update({k: n["id"] for k, n in assignment(second, first, threshold=.50).items()})
    old, new = keyed(a["edges"]), keyed(b["edges"])
    mapped = {(forward[s], p, forward[o]) for s, p, o in old if s in forward and o in forward}
    return dict(mapping=forward, shared=len(forward), comparable=len(mapped), common_edges=len(mapped & new),
                lost_edges=sorted([list(t) for t in mapped-new]),
                other_edges=sorted([list(t) for t in new-mapped]))


def assessment(panel, graphs, calls):
    """Pair by photo first. Neither prompts nor graph selection see the answer keys."""
    frozen = log.read(src.PLAN)
    rerun = {i: dict(p, nodes=graphs[i]["nodes"], edges=graphs[i]["edges"],
                     graph=log.digest(graphs[i])) for i, p in panel.items()}
    after, _ = src.design(rerun)
    old_keys = {(m["model"], m["payload"]) for m in frozen["calls"]}
    new_keys = {(m["model"], m["payload"]) for m in after["calls"]}
    lock = log.read(S/"evaluation/lock.json")
    refs = {r["id"]: r for r in src.checked_rows(S/"evaluation/reference.jsonl", lock["reference"])}
    queries = defaultdict(list)
    for q in src.checked_rows(S/"evaluation/queries.jsonl", lock["queries"]):
        queries[q["image"]].append(q)
    originals = locate.score.references(panel, frozen)
    pairs = []
    totals = defaultdict(Counter)
    for i, g in sorted(graphs.items()):
        p = panel[i]
        pair = dict(photo=i, medium=p["medium"], scene=p["scene"], alignment=aligned(p, g))
        amounts = totals[p["medium"]+"/align"]
        amounts.update({k: pair["alignment"][k] for k in ("shared", "comparable", "common_edges")})
        for label, graph, selection in (("gpu", p, frozen), ("cpu", g, after)):
            prediction = dict(id=i, nodes=graph["nodes"], edges=graph["edges"],
                              outcome="ok", condition=src.CONDITION+"/types")
            result = src.metric.score(prediction, refs[i], queries[i])
            ans, = [a for a in result["answers"] if a["id"] == i+"-where"]
            chosen = selection["cases"][i]
            require(ans["candidate_order"] == chosen["ranked"], "different subject selection")
            if label == "gpu":
                require(ans == originals[i]["original"], "reference baseline differs")
            subject, parent = ans["expected"][:2]
            stats = dict(result["counts"], offered1=int(subject in chosen["ranked"][:1] and
                         parent in chosen["shown"]), offered3=int(subject in chosen["ranked"][:3] and
                         parent in chosen["shown"]))
            totals[p["medium"]+"/"+label].update(stats)
            pair[label] = dict(counts=stats, answers=result["answers"], where=ans, shown=chosen["shown"],
                               objects=result["objects"])
        pairs.append(pair)
    return dict(calls=calls, graphs=graphs, pairs=pairs, totals=dict(totals),
                payloads=dict(gpu=len(old_keys), cpu=len(new_keys), shared=len(old_keys & new_keys),
                              requests=after["calls"], cells=after["cells"]))


def summary(report):
    fields = ["nodes", "box", "typed", "all_edges", "hits", "offered1", "offered3"]
    flags = ["guide", "found", "first", "full"]
    header = ["photo", "medium", "scene", "shared", "comparable", "common_edges"]
    table = [header+[m+"_"+k for m in ("gpu", "cpu") for k in fields+flags]]
    for p in report["pairs"]:
        line = [p[k] for k in header[:3]]+[p["alignment"][k] for k in header[3:]]
        for m in ("gpu", "cpu"):
            line.extend(p[m]["counts"].get(k, 0) for k in fields)
            line.extend(int(p[m]["where"][k]) for k in flags)
        table.append(line)
    return "".join("\t".join(map(str, row))+"\n" for row in table).encode("utf8")


def config(threads):
    paths = [Path(__file__).resolve(), DESIGN, DIR/"PLAN.md", src.PLAN, *SOURCES, *src.SOURCES, ASSETS]
    paths += [HERE/name for name in ("cpu_dino.py", "cpu_probe.py", "cpu_fixed.py", "models.py",
                                      "locate_inputs.py", "locate_score.py", "locate.py")]
    paths += [EX/name for name in (
        "015/detector.py", "015/detector_extras.py", "015/isolation/replay.py", "015/sg_log.py",
        "015/vision.py", "016/recognition.py", "016/replay_dino.py", "016/revisit/labels/decode.py",
        "016/scope_grid/dedup/reduce.py", "016/render3d_eval/dino_stages.py",
        "016/render3d_eval/scoring.py", "016/still_storage/metric.py",
        "016/still_storage/vocabulary/relations.py")]
    return dict(device="cpu", threads=threads, files={p.relative_to(ROOT).as_posix(): log.sha(p) for p in paths},
                weights={p.name: meta["sha256"] for k, p, meta in locate.models() if k == "D"})


def header(folder, cfg):
    return dict(schema_version=1, experiment=TRIAL, run_id=folder.name,
                config_sha256=log.digest(cfg), config=cfg)


def prepare(folder, jobs, cfg):
    expected = header(folder, cfg)
    manifest = folder/"manifest.json"
    if not manifest.exists():
        require(not any(p.name != "writer.lock" for p in folder.iterdir()), "nonempty trial")
        log.write(manifest, dict(**expected, created=log.utc(), python=platform.python_version(),
                                 system=platform.platform()))
    stored = log.read(manifest)
    require(all(stored[k] == v for k, v in expected.items()), "settings differ, use a new label")
    journal = log.Journal(folder, expected["config_sha256"])
    for key, meta in jobs.items():
        journal.plan(key, "group" if meta["index"] < 5 else "one", "D", meta["photo"],
                     inputs=[meta["image"]], meta=meta)
    require(journal.tasks.keys() == jobs.keys(), "changed query set")
    for t in journal.tasks.values():
        require(t["meta"] == jobs[t["task_id"]], "task metadata drift")
        if t["state"] == "finished":
            journal.verify(t)
            require(t["outcome"] == "ok", "previous failed attempt, preserve this trial and use a new label")
    journal.snapshot()
    return journal


def infer(j, panel, jobs, threads):
    pending = [k for k in jobs if j.tasks[k]["state"] in ("planned", "running")]
    if not pending:
        return
    model = cpu_dino.CpuDetector(threads)
    j.append("checks", stage="D", event="start", remaining=len(pending), environment=model.environment)
    last = None
    # Only extend the CPU adapter's whitelist in this process. Do not modify the 015 detector.
    with patch.object(cpu_dino.d, "QUERIES", QUERIES):
        for key in pending:
            meta = jobs[key]
            if meta["photo"] != last:
                last = meta["photo"]
                raw = src.photo_bytes(panel[last]["photo"])
            j.execute(key, spec_for(meta),
                      lambda path: model.predict(raw, meta["query"], path/"raw.npz"), cacheable=False)
            require(j.tasks[key]["outcome"] == "ok", "detector failed, check attempt "+key)
            if meta["index"] == 18:
                print(last, "19 requests complete", flush=True)
                j.snapshot()
    j.append("checks", stage="D", event="end")
    j.snapshot()


def replay_config(folder, cfg):
    """Use the original driver hash only for the exact sealed first manifest."""
    if folder.name != "cpu-detector-first" or log.sha(folder/"manifest.json") != FIRST_MANIFEST:
        return cfg
    key = "reproduce/location_detector.py"
    require(cfg["files"][key] == log.sha(Path(__file__)), "unexpected replay code")
    # Header validation below still compares every other file, weight and setting.
    return dict(cfg, files={**cfg["files"], key: FIRST_DRIVER})


def replay(folder, panel, jobs, cfg):
    head = log.read(folder/"manifest.json")
    cfg = replay_config(folder, cfg)
    require(all(head[k] == v for k, v in header(folder, cfg).items()), "different manifest")
    saved = {}
    for a in log.stream_rows(folder/"artifacts.jsonl"):
        path = (folder/a["path"]).resolve()
        require(path.is_relative_to(folder/"raw") and a["size"] == path.stat().st_size and
                log.sha(path) == a["sha256"] and a["run_id"] == folder.name, "corrupt artifact")
        saved[path] = a
    tasks = {r["task_id"]: r for r in log.stream_rows(folder/"tasks.jsonl")}
    ends = {r["attempt_id"]: r for r in log.stream_rows(folder/"attempts.jsonl") if r["event"] == "end"}
    require(tasks.keys() == jobs.keys(), "missing or extra tasks")
    for k, t in tasks.items():
        path = locate.selected(folder, t)
        aid = t["selected_attempt_id"]
        end = ends[aid]
        files = [saved[path/n] for n in ("input.json", "raw.npz", "output.json")]
        require(end["task_id"] == k and end["request_sha256"] == t["request_sha256"] and
                end["outcome"] == "ok" and all(a["attempt_id"] == aid and a["task_id"] == k for a in files)
                and end["output_artifact_ids"] == t["output_artifact_ids"] == [a["artifact_id"] for a in files]
                and end["response_artifact_id"] == t["response_artifact_id"] == files[2]["artifact_id"],
                "wrong attempt "+k)
    graphs, calls = process(panel, jobs, folder, tasks, head["config_sha256"])
    return dict(config_sha256=head["config_sha256"], **assessment(panel, graphs, calls))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", nargs="?")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--original", action="store_true")
    mode.add_argument("--prepare-only", action="store_true")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--rebuild", action="store_true", help="finish the comparison from existing CPU outputs only")
    cli.add_argument("--compare", action="store_true")
    cli.add_argument("--threads", type=int, default=4)
    args = cli.parse_args()
    require(args.threads > 0 and (not args.compare or (args.verify and args.label == "first")), "bad flags")
    panel = src.inputs()
    jobs = requests(panel)
    require(log.read(DESIGN) == jobs and src.design(panel)[0] == log.read(src.PLAN), "changed input plan")
    print("verified 24 images and 456 DINO queries", log.digest(jobs), flush=True)
    if args.original:
        require(not args.label, "no label for the GPU records")
        graphs, calls = process(panel, jobs)
        print("checked", len(calls), "original replies, nodes", sum(len(g["nodes"]) for g in graphs.values()),
              "edges", sum(len(g["edges"]) for g in graphs.values()), "graphs", log.digest(graphs))
        return
    if not args.label and not args.prepare_only and not args.verify and not args.rebuild:
        return
    require(re.fullmatch("[a-zA-Z0-9_-]{1,21}", args.label or ""), "bad trial label")
    folder = OUTPUT/("cpu-detector-"+args.label)
    require(folder.resolve() == folder, "redirected trial")
    if args.verify or args.rebuild:
        cfg = config(log.read(folder/"manifest.json")["config"]["threads"])
        if args.rebuild:
            with log.lock(OUTPUT/"runner.lock"), log.lock(folder/"writer.lock"):
                report = replay(folder, panel, jobs, cfg)
                locate.materialize(folder/"comparison.json", log.packed(report)+b"\n", True)
        else:
            report = replay(folder, panel, jobs, cfg)
    else:
        with log.lock(OUTPUT/"runner.lock"), log.lock(folder/"writer.lock"):
            cfg = config(args.threads)
            locate.setup({"D"}, offline=True)
            journal = prepare(folder, jobs, cfg)
            if args.prepare_only:
                return
            infer(journal, panel, jobs, args.threads)
            report = replay(folder, panel, jobs, cfg)
            locate.materialize(folder/"comparison.json", log.packed(report)+b"\n", True)
    require(log.read(folder/"comparison.json") == report, "saved CPU comparison differs")
    table = summary(report)
    if args.compare:
        locate.materialize(DIR/"trials.tsv", table, False)
    print("verified", len(report["calls"]), "queries,", len(report["graphs"]), "photos")
    print("table", log.digest(table), "comparison", log.digest(report))


if __name__ == "__main__":
    main()
