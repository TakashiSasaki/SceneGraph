"""Follow up the TUM length-stop diagnostic on completed Qwen sequences, without inference."""
import argparse
from collections import Counter
import json
from statistics import median

import generation_limits as gl
from generation_limits import audit, check, ev, td, timing, unique, tsv, write_or_verify

THRESHOLDS = (8, 16, 32, 64)
RULES = ("standard",) + tuple(f"self{n}" for n in THRESHOLDS)
STATUS = {"ok", "invalid", "truncated"}
CUTS = ("output", "context", "both")


def cohort(index, clip):
    check(1 <= index <= sum(td.CLIPS.values()), "unexpected TUM index")
    if index <= gl.N:
        return "initial"
    if index <= 350:
        return "gap"
    if index <= 531:
        return "later"
    check(clip in td.ORDER[3:], "unexpected later clip")
    return clip


def steps(text):
    """Only a continuous n1 on n1, n2 on n2, ... prefix, finishing each object first."""
    head = td.di.FIRST.match(text)
    hits = {}
    if not head:
        return hits

    def fields(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("duplicate key")
        return dict(pairs)

    decoder = json.JSONDecoder(object_pairs_hook=fields)
    pos = head.end()
    for i in range(1, max(THRESHOLDS)+1):
        if i > 1:
            comma = td.di.COMMA.match(text, pos)
            if not comma:
                break
            pos = comma.end()
        try:
            edge, pos = decoder.raw_decode(text, pos)
        except (ValueError, RecursionError):
            break
        if edge != dict(subject_id=f"n{i}", predicate="on", object_id=f"n{i}"):
            break
        if i in THRESHOLDS:
            hits[i] = pos
    return hits


def observe(text):
    hits = steps(text)
    check(hits.get(8) == td.di.sequential_self(text), "different eight-edge test")
    for n, at in hits.items():
        check(n not in steps(text[:at-1]) and steps(text[:at]).get(n) == at, "premature signal")
    return {f"self{n}": hits.get(n, "-") for n in THRESHOLDS}


def sequence(through, items, pin, validate):
    partial = through is None
    for i, clip in enumerate(td.indices(through or 3)):
        sample = partial and i == 2
        folder = gl.SAMPLE if sample else td.where("Q", clip)
        tasks, raw = ev.block(folder, validate)
        td.check_complete("Q", [clip], tasks, items[:gl.N] if partial else items)
        if sample:
            clock = unique(gl.read_table(folder/"ends.tsv"), "attempt")
        else:
            clock = td.check_times(folder, tasks, raw, pin, clip)
        ts, rs = unique(tasks, "task"), unique(raw, "task")
        check(len(tasks) == len(raw) == len(clock), "missing tasks or timestamps")
        yield clip, folder, ts, rs, clock


def frames(through, validate):
    items, pin, _ = td.inputs()
    baseline = unique((r for r in td.rows(gl.HERE/"calls.tsv.gz") if r["sample"] == "tum329"), "task")
    check(len(baseline) == 2*gl.N, "missing reference")
    recorded = {} if not through else unique(
        td.rows(td.BASE/"Q"/f"through-{through}"/"calls.tsv.gz"), "task")
    history = td.prior()
    configs = unique(gl.read_table(gl.HERE/"servers.tsv"), "run", "server")
    counts = Counter()
    for clip, path, jobs, records, log in sequence(through, items, pin, validate):
        for i, src in enumerate(items, 1):
            if src["clip_id"] != clip or (not through and i > gl.N):
                continue
            name = src["id"]
            calls = []
            reuse = []
            for method in gl.DIRECT:
                key = (method+"/"+name,)
                task, raw = jobs[key], records[key]
                config = configs[task["run"], task["server"]]
                check(config["total_slots"] == "1" and config["n_ctx"] == "8192", "different slot size")
                result = gl.diagnostic(task, raw, "tum329" if i <= gl.N else "later",
                                       path, log, int(config["n_ctx"]), validate)
                check(result["source"] == src["sha256"] and result["outcome"] in STATUS
                      and log[result["attempt"],]["config"] == pin
                      and log[result["attempt"],]["request"] == audit.digest([pin, raw["request"]]),
                      "unmatched input")
                if i <= gl.N:
                    old = baseline.pop(key)
                    check(all(str(result[k]) == v for k, v in old.items() if k != "raw_file"),
                          "prefix does not reproduce")
                if through:
                    other = recorded.pop(key)
                    check(all(str(result[k]) == other[k] for k in
                              ("attempt", "source", "response", "body", "outcome")), "different direct reply")
                reuse.append((src["sha256"], method) in history)
                calls.append(result)
            check(reuse[0] == reuse[1], "different pilot status")
            counts[clip] += int(reuse[0])
            c, g = calls
            if i == 1:
                anchor = g["body"]
                check(g["attempt"] == gl.EXAMPLES["loop"], "changed first response")
            graph = jobs[g["task"],]
            text = json.loads(records[g["task"],]["raw"])["choices"][0]["message"]["content"]
            marks = observe(text)
            primary = timing.first_hit(text, "graph")["main"]
            at = max(primary, 3072) if primary and len(text) >= 3072 else "-"
            if through:
                check(str(at) == other["standard_at"] and str(marks["self8"]) == other["eight_at"],
                      "existing prefix markers differ")
            yield dict(group=cohort(i, clip), order=i, clip=clip, frame=src["frame_id"], pilot=int(reuse[0]),
                       image=g["source"], caption_id=c["attempt"], graph_id=g["attempt"],
                       caption=c["outcome"], graph=g["outcome"], caption_boundary=c["boundary"],
                       boundary=g["boundary"], prompt=g["prompt"], generated=g["generated"], spare=g["spare"],
                       complete=g["complete_edges"], self_edges=g["self_edges"], last=g["last_edge"],
                       run_length=g["edge_run"], same_first=int(g["body"] == anchor),
                       kept_nodes=graph["nodes"] if graph["nodes"] != "" else "-",
                       kept_edges=graph["edges"] if graph["edges"] != "" else "-",
                       chars=len(text), standard=at, **marks, body=g["body"])
    check(not baseline and not recorded, "unmatched stored replies")
    check(all(n == 1 for name, n in counts.items() if through or name != gl.CLIP), "pilot count mismatch")


def positive(r, key):
    return r[key] != "-" and r[key] > 0


def totals(group):
    cut = [r for r in group if r["graph"] == "truncated"]
    both = sum(r["caption"] == "truncated" for r in cut)
    caption = sum(r["caption"] == "truncated" for r in group)
    endings = Counter(r["boundary"] for r in cut)
    check(len(cut) == sum(endings[k] for k in CUTS), "unknown length stop")
    return dict(frames=len(group), pilot=sum(r["pilot"] for r in group), caption_cut=caption,
                graph_cut=len(cut), both_cut=both, caption_only_cut=caption-both, graph_only_cut=len(cut)-both,
                neither_cut=len(group)-caption-len(cut)+both, at_output=endings["output"],
                at_context=endings["context"], at_both=endings["both"],
                n96=sum(r["complete"] == 132 and r["run_length"] == 37 and r["last"] == "n96 on n96"
                        for r in cut), self_only=sum(r["complete"] == r["self_edges"] > 0 for r in cut),
                same_first=sum(r["same_first"] for r in group),
                invalid=sum(r["graph"] == "invalid" for r in group),
                empty=sum(r["kept_nodes"] == 0 for r in group),
                nodes=sum(positive(r, "kept_nodes") for r in group),
                edges=sum(positive(r, "kept_edges") for r in group))


def warning(group, key):
    cut = [r for r in group if r["graph"] == "truncated"]
    flagged = [r for r in group if r[key] != "-"]
    detected = [r for r in flagged if r["graph"] == "truncated"]
    lost = [r for r in flagged if r["graph"] == "ok"]
    tail = [100*(r["chars"]-r[key])/r["chars"] for r in detected]
    return dict(rule=key, n=len(group), cut=len(cut), detected=len(detected), missed=len(cut)-len(detected),
                ok=sum(r["graph"] == "ok" for r in group), ok_flagged=len(lost),
                nodes_lost=sum(positive(r, "kept_nodes") for r in lost),
                edges_lost=sum(positive(r, "kept_edges") for r in lost),
                invalid_flagged=sum(r["graph"] == "invalid" for r in flagged),
                median_chars_after_pct=round(median(tail), 3) if tail else "-")


def final_totals(data):
    """Complete TUM only. The pilot subset overlaps the older experiment."""
    result, rules = [], []
    for scope, group in [("all", data), ("new", [r for r in data if not r["pilot"]]),
                         ("pilot", [r for r in data if r["pilot"]])]:
        cuts = [r for r in group if r["graph"] == "truncated"]
        finished = [r for r in group if r["graph"] == "ok"]
        row = dict(sample=scope, **totals(group))
        for field in ("prompt", "generated", "spare"):
            vals = [r[field] for r in cuts]
            row[field+"_min"] = min(vals, default="-")
            row[field+"_max"] = max(vals, default="-")
        row["raw_ok_edges"] = sum(r["complete"] for r in finished)
        row["raw_ok_self"] = sum(r["self_edges"] for r in finished)
        result.append(row)
        rules.extend(dict(sample=scope, **warning(group, k)) for k in RULES)
    return result, rules


def tables(data):
    check([r["order"] for r in data] == list(range(1, len(data)+1)), "nonsequential frames")
    for key in ("image", "graph_id", "caption_id"):
        unique(data, key)
    output, alerts = [], []
    for name in dict.fromkeys(r["group"] for r in data):
        part = [r for r in data if r["group"] == name]
        for scope, group in [("all", part), ("new", [r for r in part if not r["pilot"]])]:
            if not group:
                continue
            output.append(dict(group=name, sample=scope, **totals(group)))
            alerts.extend(dict(group=name, sample=scope, **warning(group, k)) for k in RULES)
    return {"cohorts.tsv": tsv(output), "alerts.tsv": tsv(alerts), "frames.tsv.gz": tsv(data)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--through", type=int, choices=range(3, 7), help="completed Qwen clips")
    which.add_argument("--prefix", action="store_true", help="diagnostic prefix, first 329 only")
    ap.add_argument("--validate", action="store_true", help="also replay the original parser")
    ap.add_argument("--write", action="store_true", help="create missing files only")
    args = ap.parse_args()
    data = list(frames(args.through, args.validate))
    out = gl.HERE/("first329" if args.prefix else "through-"+str(args.through))
    result = tables(data)
    if args.through == len(td.ORDER):
        overall, rules = final_totals(data)
        result.update({"overall.tsv": tsv(overall), "overall-alerts.tsv": tsv(rules)})
    write_or_verify(out, result, args.write)
    print(len(data), "matched frames,", len(RULES), "prefix rules")


if __name__ == "__main__":
    main()
