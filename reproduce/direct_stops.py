"""Audit 016's earlier direct replies using the same limit and repetition checks as TUM.

A limit is a recorded boundary. A repetition is a separately observable property of
the output. Neither is a correctness judgment. No model calls are made.
"""
import argparse
from collections import Counter, defaultdict
import json

import direct_inventory as di
import generation_limits as gl
from generation_limits import audit, check, ev, td, tsv, unique, write_or_verify
from node_copies import node_stats
from tum_text_periods import analyze as period_check

DEST = gl.HERE/"direct"
FIRST = {"reference":424, "box":51, "diagram":280}
BOUND = ("output", "context", "both")


def batches():
    for sample, folder in di.evidence_files():
        tasks, records = ev.block(folder, False)
        jobs = [t for t in tasks if t["condition"] in di.CONDITIONS]
        by_id = unique(records, "run", "task")
        replies = [by_id[ev.pair(t)] for t in jobs]
        check(all(t["kind"] == "reply" and t["state"] == "finished" for t in jobs), "unfinished response")
        yield sample, folder, jobs, replies, {}


def indicators(row, rec):
    """Keep overlapping rules separate, including whether a longer period adds a new case."""
    body = json.loads(rec["raw"])["choices"][0]["message"]["content"]
    graph = row["output"] == "graph"
    nodes = [d for key, d in gl.complete_objects(body) if key == "nodes"] if graph else []
    check(len(nodes) == row["complete_nodes"], "node count mismatch")
    stats = node_stats(nodes)
    edge = graph and row["top_edge"] >= 8
    node = graph and stats["longest"] >= 8
    words = not graph and row["top4"] >= 10
    fixed = int(bool(row["periodic_chars"]))
    old = int(edge or node or words or fixed)
    period = period_check({**row, "signal":old}, rec)
    wide = int(bool(period["span"]))
    marked = int(old or wide)
    return dict(node_run=stats["longest"], node_distinct=stats["distinct"],
                edge8=int(edge), node8=int(node), words10=int(words), fixed=fixed, old=old,
                wide=wide, extra=period["missed"], field=period["field"], chars=period["total_chars"],
                span=period["span"], width=period["width"], repetitions=period["copies"], marked=marked)


def check_samples(rows):
    # Grouping is by original file SHA-256, not run, time, frame name, or generated text.
    seen, selected = set(), {}
    for row in rows:
        key = row["source"], row["condition"]
        check(row["condition"] in di.CONDITIONS and row["first"] == int(key not in seen),
              "first occurrence disagrees with original inventory")
        seen.add(key)
        if row["first"]:
            selected.setdefault(row["source"], []).append((row["sample"], row["condition"]))
    check(len(seen) == 4*755 and len(rows) == 4*772 and len(selected) == 755, "changed sample size")
    counts = Counter()
    for conditions in selected.values():
        samples = {sample for sample, _ in conditions}
        check(len(samples) == 1 and sorted(c for _, c in conditions) == sorted(di.CONDITIONS),
              "unpaired source image")
        counts[conditions[0][0]] += 1
    check(counts == FIRST, "changed sources")


def replay(groups, props):
    inv = list(td.rows(di.HERE/"calls.tsv.gz"))
    prior = unique(inv, "attempt")
    result = {}
    for sample, folder, tasks, records, _ in groups:
        for task, rec in zip(tasks, records, strict=True):
            old = prior[task["attempt"],]
            ctx = int(props[task["run"], task["server"]]["n_ctx"])
            r = gl.diagnostic(task, rec, sample, folder, {}, ctx, False)
            check(rec["attempt"] == task["attempt"] and rec["payload"] == old["payload"]
                  and sample == old["group"] and r["cap"] == 4096 and ctx == 8192
                  and all(str(r[k]) == old[k] for k in ("run","task","attempt","server","condition",
                          "source","body","response","outcome","finish","raw_file","call_us"))
                  and r["prompt"] == int(old["prompt_tokens"]) and r["generated"] == int(old["tokens"]),
                  "mismatch with earlier inventory")
            check(r["attempt"] not in result, "attempt reused")
            result[r["attempt"]] = {**r, "first":int(old["first"]), "status":old["status"],
                                    **indicators(r, rec)}
    check(len(result) == len(inv), "missing response")
    ordered = [result[v["attempt"]] for v in inv]
    check_samples(ordered)
    return ordered


def totals(rows):
    cuts = [r for r in rows if r["outcome"] == "truncated"]
    completed = [r for r in rows if r["outcome"] == "ok"]
    bad = [r for r in rows if r["outcome"] == "invalid"]
    hits = sum(r["marked"] for r in cuts)
    at = Counter(r["boundary"] for r in cuts)
    check(len(rows) == len(cuts) + len(bad) + len(completed) and set(at) <= set(BOUND) and
          all(r["boundary"] == "stop" for r in completed + bad), "inconsistent outcomes")
    by_rule = {k:sum(r[k] for r in cuts) for k in
               ("edge8", "node8", "words10", "fixed", "old", "wide", "extra")}
    check(hits == by_rule["old"] + by_rule["extra"], "duplicate flag")
    spare = [r["spare"] for r in cuts]
    return dict(n=len(rows), cut=len(cuts), **{k+"_cap":at[k] for k in BOUND}, **by_rule,
                marked=hits, unmarked=len(cuts)-hits, ok=len(completed), ok_marked=sum(r["marked"] for r in completed),
                invalid=len(bad), invalid_marked=sum(r["marked"] for r in bad),
                spare_min=min(spare,default="-"), spare_max=max(spare,default="-"),
                cut_us=sum(r["call_us"] for r in cuts), marked_cut_us=sum(r["call_us"] for r in cuts if r["marked"]))


def grouped(rows):
    result = []
    for cond in di.CONDITIONS:
        batch = [r for r in rows if r["condition"] == cond]
        groups = defaultdict(list)
        for r in batch:
            if r["first"]:
                for name in ("first", r["sample"], "run/"+r["run"]):
                    groups[name].append(r)
            else:
                groups["repeat"].append(r)
        check(len(groups["first"]) == 755 and len(groups["repeat"]) == 17, "wrong denominator")
        for scope, items in sorted(groups.items()):
            result.append(dict(scope=scope, condition=cond, **totals(items)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture",action="store_true",help="also check server metadata in original local run trees")
    parser.add_argument("--write",action="store_true",help="write only absent tables. Otherwise recheck all rows")
    args = parser.parse_args()
    groups = list(batches())
    props = gl.servers(groups, args.capture, args.write, dest=DEST)
    rows = replay(groups, props)
    summary = grouped(rows)
    # Preserve unselected and successful cases as controls. The small file contains all
    # first-sample cutoffs without a signal and all flagged non-cutoffs, including invalid.
    review = [r for r in rows if r["first"] and (r["boundary"] != "stop") != bool(r["marked"])]
    out = {"summary.tsv":tsv(summary), "calls.tsv.gz":tsv(rows), "review.tsv":tsv(review)}
    write_or_verify(DEST, out, args.write)
    print(f"verified {len(rows)} responses from {len(props)} server runs, {len(review)} cases for review")
    for r in summary:
        if r["scope"] == "first":
            print(r["condition"], *(f"{k}={r[k]}" for k in ("n","cut","marked","ok_marked","invalid_marked")))


if __name__ == "__main__":
    main()
