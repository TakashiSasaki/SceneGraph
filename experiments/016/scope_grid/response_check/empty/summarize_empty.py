"""Cumulative comparison. Keep solo first pass and final stages separate."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path

from empty_labels import HERE, NAMES, POLICIES, op, publish, require, s
from diagnostic_proof import source_matches


def totals(n, save):
    runs = NAMES[1:n+1]
    aggregate, proofs = defaultdict(Counter), {}
    for name in runs:
        path = HERE / "reports" / name
        proof = s.read(path / "proof.json")
        require(proof["trial"] == name and proof["parent"] == s.sha(
            HERE.parent / "reports" / name / "receipt.json"), "changed repair")
        for k, v in proof["code"].items():
            src = HERE/k if (HERE/k).is_file() else HERE.parent/k
            require(source_matches(src, v, path/"proof.json"), "program drift")
        require(all(s.sha(path/k) == v for k, v in proof["hashes"].items()), "saved data changed")
        proofs[name] = s.sha(path / "proof.json")
        rows = op.decode((path / "details.jsonl.gz").read_bytes())
        require(len(rows) == proof["graphs"] == len({r["task"] for r in rows}), "lost graph")
        for row in rows:
            mode, photo, stage, policy = row["task"].split("/")
            group = ("solo" if row["final"] else "first") if mode.startswith("r1") else (
                "with_D_30" if "b30" in name else "with_D_20")
            aggregate[group, policy].update(row["scores"])
            if row["final"]:
                aggregate["final", policy].update(row["scores"])
    for group in {k for k, p in aggregate}:
        parent = aggregate[group, "collapse"]
        for policy in POLICIES:
            scores = aggregate[group, policy]
            require(scores["graphs"] == parent["graphs"] and parent["hits"] + scores["gain"] - scores["loss"]
                    == scores["hits"], "gains and losses differ from actual hits")
    require(aggregate["final", "collapse"]["graphs"] == 24*((n+1)//2) + 12*(n//2), "missing finals")
    records = [dict(group=g, policy=p, **counts) for (g, p), counts in aggregate.items()]
    table = op.tsv(records)
    for row in records:
        if row["group"] == "final":
            print(row["policy"], *(row[k] for k in
                  "graphs nodes filled matched_filled typed item_typed hits gain loss reverse multiple".split()))
    digest = dict(inputs=proofs, code=s.sha(Path(__file__)), results=s.digest(table))
    d = HERE / "summary" / f"G-{n:02d}"
    for name, data in (("summary.tsv", table), ("proof.json", s.packed(digest)+b"\n")):
        publish(d / name, data, save)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("n", type=int, choices=range(1, 13))
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    totals(args.n, args.save)
