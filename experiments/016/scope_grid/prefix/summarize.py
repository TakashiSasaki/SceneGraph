"""Aggregate selected C02 runs and verify each saved per-response table."""
from collections import Counter
import argparse
import gzip
import json

from audit import HERE, TRIALS, RULES, publish, require, s, summary, tsv
from diagnostic_proof import source_matches


def collect(model, n, save):
    trials = [t for t in TRIALS if t.model == model][:n]
    rows, sources, examples, seen = [], {}, [], set()
    for t in trials:
        d = HERE / "reports" / t.name
        proof = s.read(d / "proof.json")
        require(proof["run"] == t.name and proof["receipt"] == s.sha(
            HERE.parent / "reports" / t.name / "receipt.json"), "run drift")
        require(all(source_matches(HERE/k, v, d/"proof.json") for k, v in proof["code"].items()),
                "changed audit " + t.name)
        require(all(s.sha(d/k) == v for k, v in proof["hashes"].items()), "changed table " + t.name)
        with gzip.open(d / "calls.jsonl.gz", "rb") as fp:
            records = [json.loads(line) for line in fp]
        require(proof["calls"] == len(records) and tsv(summary(records)) == (d / "summary.tsv").read_bytes(),
                "inconsistent counts")
        sources[t.name] = s.sha(d / "proof.json")
        rows.extend(records)
        for r in records:
            require(r["attempt"] not in seen and r["outcome"] in ("ok", "truncated", "invalid", "http_error"), r["attempt"])
            seen.add(r["attempt"])
            if r["outcome"] == "http_error":
                require(r["chars"] == 0 and r["tokens"] is None and r["finish"] is None and not r["flags"]
                        and r["rejection"]["kind"] == "exceed_context_size_error", "unexpected generation")
                continue
            if not r["flags"] and r["outcome"] != "truncated":
                continue
            raw = t.folder / r["source"]
            require(s.sha(raw) == r["sha256"], str(raw))
            reply = s.read(raw)["result"]["text"]
            nodes, edges = [], []
            if r["outcome"] == "ok":
                value = json.loads(reply)
                nodes, edges = value.get("nodes", []), value.get("edges", [])
            distinct = Counter(tuple(sorted(e.items())) for e in edges)
            examples.append(dict(run=t.name, task=r["task"], stage=r["stage"], source=r["source"], outcome=r["outcome"],
                                 chars=len(reply), nodes_if_ok=len(nodes), edges_if_ok=len(edges),
                                 distinct_edges_if_ok=len(distinct), **{k: r["flags"].get(k, "-") for k in RULES}))
    totals = summary(rows)
    print(model, n, len(rows), "calls", len(examples), "checked")
    for r in totals:
        if r["stage"] == "all" and (r["rule"] in ("main", "early", "strict", "words_or_edge")
                                    or (r["rule"] in ("len256", "exact256", "edge8") and r["flags"])):
            print(r["outcome"], r["rule"], str(r["flags"]) + "/" + str(r["calls"]),
                  round(r["flagged_seconds"], 2), "of", round(r["seconds"], 2), r["median_tail_fraction"])
    if n == 12:
        files = {"summary.tsv": tsv(totals), "exceptions.tsv": tsv(examples)}
        files["proof.json"] = s.packed(dict(sources=sources, script=s.sha(HERE / "summarize.py"),
                                            hashes={k: s.digest(v) for k, v in files.items()})) + b"\n"
        for name, content in files.items():
            publish(HERE / "summary" / model / name, content, save)
    else:
        require(not save, "partial reports are preview only")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=("G", "Q"))
    parser.add_argument("--runs", type=int, choices=range(1, 13), default=12)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    collect(args.model, args.runs, args.save)
