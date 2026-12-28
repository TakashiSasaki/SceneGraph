"""Identify the recorded token boundary separately from repetition in the saved text.

The TUM prefix is a diagnostic sample, never another scored sequence. No server calls.
"""
import argparse
from collections import Counter, defaultdict
import csv
import json
import re
import sys

import reply_time as timing
import tum_direct as td
from tum_direct import audit, ev, check, unique, tsv, write_or_verify

HERE = td.di.BASE/"generation-stops"
SAMPLE = HERE/"freiburg2-sample"
CLIP = td.ORDER[2]
N = 329
DIAGRAM = td.di.BASE/"diagram-trials"
DIRECT = td.conditions("Q")


def selected(items):
    cut = items[:N]
    check(Counter(s["clip_id"] for s in cut) == dict(zip(td.ORDER[:3], [89, 94, 146])),
          "unexpected prefix")
    return {s["id"]: s for s in cut}


def capture_prefix(items, pin, save):
    """Only copy the 146 missing pairs. Do not infer that the third sequence has finished."""
    import replay_recognition as replay
    folder = audit.run_path(td.RUN)
    td.census(folder, "Q", items, pin)
    ids = {s["id"] for s in selected(items).values() if s["clip_id"] == CLIP}
    jobs = [ev.normalize(t) for t in audit.inspect(folder, "base")
            if t["condition"] in DIRECT and t["task"].split("/")[1] in ids]
    td.check_complete("Q", [CLIP], jobs, list(selected(items).values()))
    records = list(replay.collect(jobs))
    replay.validate(records, jobs)
    task_ids = {t["task"] for t in jobs}
    end = unique((x for x in audit.rows(folder/"attempts.jsonl")
                  if x["event"] == "end" and x["task_id"] in task_ids),
                 "attempt_id")
    rows = []
    for rec in records:
        x = end[rec["attempt"],]
        check(x["task_id"] == rec["task"] and x["run_id"] == td.RUN
              and x["request_sha256"] == audit.digest([pin, rec["request"]]), "wrong request")
        rows.append(dict(task=rec["task"], attempt=rec["attempt"], end=x["utc"],
                         config=pin, request=x["request_sha256"]))
    write_or_verify(SAMPLE, {"tasks.tsv": audit.tsv(jobs), "responses.jsonl.gz": ev.pack(records),
                            "ends.tsv": tsv(rows)}, save)


def read_table(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def blocks(items, pin, args):
    expected = selected(items)
    planned = {(k+"/"+s) for k in DIRECT for s in expected}
    for i, clip in enumerate(td.ORDER[:3]):
        part = i == 2
        path = SAMPLE if part else td.where("Q", clip)
        tasks, records = ev.block(path, args.validate)
        td.check_complete("Q", [clip], tasks, list(expected.values()))
        log = unique(read_table(path/("ends.tsv" if part else "timing.tsv")), "attempt")
        check(len(log) == len(tasks), "wrong clock size")
        for r in records:
            s = expected[r["task"].split("/")[1]]
            stamp = log[r["attempt"],]
            check(stamp["config"] == pin and stamp["task"] == r["task"] and
                  stamp["request"] == audit.digest([pin, r["request"]]) and
                  s["sha256"] == r["request"]["image_sha256"] and s["clip_id"] == clip,
                  "different image, timestamp or payload")
            if args.pixels or args.capture:
                audit.verify_pixels(s, r["request"], r["payload"])
            planned.remove(r["task"])
        if part and args.match_closed:
            whole, raw = ev.block(td.where("Q", clip), False)
            td.check_complete("Q", [clip], whole, items)
            for target, source in [(tasks, whole), (records, raw)]:
                by = unique(source, "attempt")
                check(all(r == by[r["attempt"],] for r in target), "sample changed in final sequence")
            clock = unique(read_table(td.where("Q", clip)/"timing.tsv"), "attempt")
            for k, row in log.items():
                check(all(clock[k][name] == v for name, v in row.items()), "changed clock")
        yield "tum329", path, tasks, records, log
    check(not planned, "missing pair")
    for model, count in [("Q", 862), ("G", 899)]:
        path = DIAGRAM/("verify"+model)
        tasks, records = ev.block(path, args.validate)
        check(len(tasks) == 1152 and len(records) == count and
              all(t["run"] == "synthetic-all-v1" and t["condition"].endswith("-"+model)
                  for t in tasks), "different verification set")
        yield "diagram", path, tasks, records, {}


def servers(groups, capture, save, dest=HERE):
    refs = sorted({(t["run"], t["server"]) for _, _, ts, _, _ in groups
                   for t in ts if t["kind"] == "reply"})
    if capture:
        rows = []
        for name, server in refs:
            check(re.fullmatch("[QG]-[a-f0-9]{12}", server), "invalid server")
            path = audit.run_path(name)/"servers"/server/"props.json"
            blob = path.read_bytes()
            props = json.loads(blob)
            rows.append(dict(run=name, server=server, n_ctx=props["default_generation_settings"]["n_ctx"],
                             total_slots=props["total_slots"], props_sha256=audit.digest(blob)))
        write_or_verify(dest, {"servers.tsv": tsv(rows)}, save)
    by = unique(read_table(dest/"servers.tsv"), "run", "server")
    check(sorted(by) == refs and all(r["n_ctx"] == "8192" and r["total_slots"] == "1"
          and re.fullmatch("[a-f0-9]{64}", r["props_sha256"]) for r in by.values()),
          "server configuration mismatch")
    return by


def complete_objects(text):
    """Read the two top-level arrays up to a partial last item. Ignore braces inside strings."""
    decoder = json.JSONDecoder()
    pos = 0
    def skip_spaces():
        nonlocal pos
        while pos < len(text) and text[pos].isspace():
            pos += 1

    def take(c):
        nonlocal pos
        skip_spaces()
        if not text.startswith(c, pos):
            return False
        pos += len(c)
        return True
    if not take("{"):
        return
    try:
        while True:
            skip_spaces()
            name, pos = decoder.raw_decode(text, pos)
            if name not in ("nodes", "edges") or not take(":") or not take("["):
                return
            while not take("]"):
                item, pos = decoder.raw_decode(text, pos)
                if not isinstance(item, dict):
                    return
                yield name, item
                if not take(","):
                    if not take("]"):
                        return
                    break
            if not take(","):
                return
    except (ValueError, RecursionError):
        return


def graph_details(text):
    triplets, nodes = [], []
    for name, item in complete_objects(text):
        if name == "nodes":
            nodes.append(item["id"])
        else:
            triplets.append((item["subject_id"], item["predicate"], item["object_id"]))
    tail = 0
    for edge in reversed(triplets):
        if edge != triplets[-1]:
            break
        tail += 1
    return dict(complete_nodes=len(nodes), distinct_ids=len(set(nodes)),
                complete_edges=len(triplets), distinct_edges=len(set(triplets)),
                top_edge=max(Counter(triplets).values(), default=0),
                self_edges=sum(s == o for s, _, o in triplets),
                last_edge=" ".join(triplets[-1]) if triplets else "-", edge_run=tail)


def periodic_end(text):
    """Largest exactly periodic suffix, period 1..64 characters, >=8 copies, >=64 characters."""
    best = (0, 0, 0)
    for width in range(1, min(64, len(text)//8)+1):
        word = text[-width:]
        if not word.strip() or text[-8*width:] != word*8:
            continue
        n = 8
        while text[-(n+1)*width:-n*width] == word:
            n += 1
        if n*width >= 64:
            best = max(best, (n*width, n, width))
    return best


def diagnostic(t, r, group, path, log, context, validate):
    x = timing.call(t, r, group, validate, context=context)
    req = r["request"]
    text = json.loads(r["raw"])["choices"][0]["message"]["content"]
    cap = req["settings"]["max_tokens"]
    boundary = timing.finish_limit(x["finish"], x["outcome"], x["tokens"], cap, x["prompt_tokens"], context)
    graph = x["output"] == "graph"
    tags = graph_details(text if graph else "")
    check(all(x[k] == tags[k] for k in ("complete_edges", "self_edges", "top_edge")),
          "independent parse differs")
    total = x["prompt_tokens"] + x["tokens"]
    chars, repeats, width = periodic_end(text)
    schema = req["schema"]["properties"] if graph else {}
    check(req["settings"]["repeat_penalty"] == 1.0 and req["settings"]["temperature"] == 0,
          "unexpected generation settings")
    return dict(sample=group, model=x["model"], condition=x["condition"], output=x["output"],
                run=x["run"], task=x["task"], attempt=x["attempt"], server=x["server"],
                end=log[x["attempt"],]["end"] if log else "-", outcome=x["outcome"], finish=x["finish"],
                boundary=boundary, prompt=x["prompt_tokens"], generated=x["tokens"], total=total,
                cap=cap, context=context, spare=context-total, available=min(cap, context-x["prompt_tokens"]),
                node_cap=schema["nodes"]["maxItems"] if graph else "-",
                edge_cap=schema["edges"]["maxItems"] if graph else "-", **tags, top4=x["top4"],
                periodic_chars=chars, copies=repeats, period=width, body=audit.digest(text.encode()),
                call_us=x["call_us"], response=x["response"], source=x["source"],
                raw_file=(path/"responses.jsonl.gz").relative_to(audit.ROOT).as_posix())


def group_by(rows, keys):
    out = defaultdict(list)
    for r in rows:
        out[tuple(r[k] for k in keys)].append(r)
    for key, batch in sorted(out.items()):
        yield dict(zip(keys, key)), batch


def condition_summary(rows):
    for key, g in group_by(rows, ("sample", "model", "condition", "output")):
        stopped = [r for r in g if r["boundary"] == "stop"]
        cut = [r for r in g if r["boundary"] != "stop"]
        counts = Counter(r["boundary"] for r in cut)
        yield dict(**key, calls=len(g), stop=len(stopped), ok=sum(r["outcome"] == "ok" for r in g),
                   ok_max=max((r["generated"] for r in stopped if r["outcome"] == "ok"), default="-"),
                   cut=len(cut), at_output=counts["output"], at_context=counts["context"], both=counts["both"],
                   prompt_max=max(r["prompt"] for r in g), spent_s=timing.elapsed(g), cut_s=timing.elapsed(cut))


def limits(rows):
    for key, g in group_by(rows, ("sample", "model", "output", "boundary")):
        if key["boundary"] == "stop":
            continue
        graph = key["output"] == "graph"
        no_dup = [r for r in g if r["complete_edges"] and r["top_edge"] == 1]
        progressing = [r for r in no_dup if r["self_edges"] == 0 and
                       r["complete_nodes"] == r["distinct_ids"] > 0 and not r["periodic_chars"]]
        yield dict(**key, cut=len(g), prompt_min=min(r["prompt"] for r in g),
                   prompt_max=max(r["prompt"] for r in g), generated_min=min(r["generated"] for r in g),
                   generated_max=max(r["generated"] for r in g), spare_min=min(r["spare"] for r in g),
                   spare_max=max(r["spare"] for r in g),
                   duplicate_edge=sum(r["top_edge"] > 1 for r in g) if graph else "-",
                   no_duplicate_edge=len(no_dup) if graph else "-",
                   self_only=sum(r["complete_edges"] == r["self_edges"] > 0 for r in g) if graph else "-",
                   n96_run37=sum(r["edge_run"] == 37 and r["last_edge"] == "n96 on n96"
                                 for r in g) if graph else "-",
                   no_dup_with_nodes=len(progressing) if graph else "-",
                   ids_min=min((r["distinct_ids"] for r in progressing), default="-"),
                   ids_max=max((r["distinct_ids"] for r in progressing), default="-"),
                   periodic=sum(bool(r["periodic_chars"]) for r in g),
                   top4_min=min(r["top4"] for r in g) if not graph else "-",
                   largest_body_group=max(Counter(r["body"] for r in g).values()), spent_s=timing.elapsed(g))


# Deliberately chosen counterexamples, not a second sample for computing rates.
EXAMPLES = {
    "loop": "7f8426e667a04afe8b253fc6e49172e7",
    "length": "a16fa6733df24071a63248cb576500d3",
    "context": "72444f69cb16423b82c35d9ac26e1a1a",
    "field": "efd3aeb831a34a9891019ba7f56447bd",
    "caption": "84bddfe8011e4353afb0141e395cc553",
    "short": "fffaf185bc874cb2b1b3f85cada25e7a",
    "long": "8a42308e90cb4a9c83ea8420d1273d7b",
}


def examples(calls, groups):
    by = unique(calls, "attempt")
    raw = {r["attempt"]: json.loads(r["raw"])["choices"][0]["message"]["content"]
           for _, _, _, data, _ in groups for r in data if r["attempt"] in EXAMPLES.values()}
    cases = {}
    for key, aid in EXAMPLES.items():
        row = by[aid,]
        body = raw[aid]
        check(audit.digest(body.encode()) == row["body"], "wrong example")
        cases[key] = dict(row, text=body)
    template = (audit.ROOT/"reproduce/generation-stops.html.in").read_text(encoding="utf8")
    check(template.count("__CASES__") == 1, "bad template")
    data = json.dumps(cases, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("__CASES__", data).encode("utf8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--capture", action="store_true", help="compare with original local records")
    ap.add_argument("--write", action="store_true", help="create missing files only")
    ap.add_argument("--validate", action="store_true", help="also replay the response parser and prefix checks")
    ap.add_argument("--pixels", action="store_true", help="check TUM images against serialized requests")
    ap.add_argument("--match-closed", action="store_true", help="compare sample with the completed third sequence")
    ap.add_argument("--body", metavar="ATTEMPT", help="select response text by attempt ID")
    args = ap.parse_args()
    items, pin, _ = td.inputs()
    if args.capture:
        capture_prefix(items, pin, args.write)
    groups = list(blocks(items, pin, args))
    if args.body:
        record, = [r for _, _, _, raw, _ in groups for r in raw if r["attempt"] == args.body]
        sys.stdout.buffer.write(json.loads(record["raw"])["choices"][0]["message"]["content"].encode("utf8"))
        return
    props = servers(groups, args.capture, args.write)
    calls = []
    for group, path, jobs, raw, log in groups:
        by = unique(raw, "run", "task")
        for task in jobs:
            if task["kind"] != "reply":
                continue
            ctx = int(props[task["run"], task["server"]]["n_ctx"])
            calls.append(diagnostic(task, by[ev.pair(task)], group, path, log, ctx, args.validate))
    check(len(unique(calls, "attempt")) == len(unique(calls, "run", "task")) == 2419, "extent changed")
    calls.sort(key=lambda r: (r["sample"], r["run"], r["task"]))
    cuts = [r for r in calls if r["boundary"] != "stop"]
    write_or_verify(HERE, {"calls.tsv.gz":tsv(calls), "summary.tsv":tsv(list(condition_summary(calls))),
                    "limits.tsv":tsv(list(limits(calls))), "cuts.tsv":tsv(cuts),
                    "cases.html":examples(calls, groups)}, args.write)
    print("Verified", len(calls), "replies,", len(cuts), "length stops")


if __name__ == "__main__":
    main()
