"""Check the 015 paired order comparisons against additional public annotations on the same 40 photos."""
import argparse
from collections import Counter, defaultdict
import gzip
import sys

from check_order import BASE, DATA, ORDER, PHASES, load_source, packed, panel_files, read, records, require, sha
from restore import ROOT, fetch

SCORES = BASE / "order_check"
sys.path.insert(0, str(SCORES))
import score as audit

REFERENCES = BASE / "known_relations"
INDEX = REFERENCES / "inputs.json"
NEGATIVE = DATA / "absent.json"
ORIGIN = "https://storage.googleapis.com/openimages/"
SOURCES = {
    "bbox.csv": ("v5/validation-annotations-bbox.csv", 25105048),
    "classes.csv": ("v5/class-descriptions-boxable.csv", 12011),
    "validation-annotations-human-imagelabels.csv": ("v5/validation-annotations-human-imagelabels.csv", 24824095),
    "vrd.csv": ("v6/oidv6-validation-annotations-vrd.csv", 3065339),
}


def official(download):
    """Only the four files recorded at experiment time; never follow a path from a data file."""
    pins = read(INDEX)
    folder = ROOT / ".local/data/openimages"
    require(folder.resolve() == folder, "redirected annotation directory")
    for name, (rel, size) in SOURCES.items():
        path = folder / name
        fingerprint = pins[path.relative_to(ROOT).as_posix()]
        fetch(ORIGIN + rel, path, size, fingerprint, offline=not download)
        print("verified", name, size, fingerprint, flush=True)
    positives, neg = audit.kr.facts()
    return positives, [[i, lab, ns] for (i, lab), ns in sorted(neg.items())]


def labels(source):
    meta = read(REFERENCES / "grouping.json")
    pins = read(INDEX)
    require(meta["inputs"] == sha(INDEX) and meta["code"] == sha(BASE/"known_overlap.py")
            and all(sha(ROOT/n) == pins[n] for n in ("experiments/015/known_relations.py",
                    "experiments/003/config.json", "experiments/015/negative_audit/sources.py",
                    "experiments/015/dataset/evaluation/dev40-annotations.jsonl")), "changed annotation recipe")
    positives = defaultdict(list)
    for r in records(REFERENCES / "references.jsonl"):
        positives[r["id"]].append(r)
    negatives = read(NEGATIVE)
    require(len(positives) == 40 and sum(map(len, positives.values())) == 88 and len(negatives) == 7
            and all(sum(x["primary"] for x in group) == 1 for group in positives.values())
            and all(i in positives and lines for i, _, lines in negatives), "wrong cohort")
    if source != "git":
        expected, absent = official(source == "download")
        require(expected == positives and absent == negatives, "different validation labels or source lines")
        print("All 88 relationship rows and 7 image/class absences match the source files.")
    absent = defaultdict(set)
    for i, k, _ in negatives:
        require(k not in absent[i], "repeated absence")
        absent[i].add(k)
    return positives, absent


def check(phase, shots, positives, absent):
    folder = SCORES / "reports" / phase
    receipt = read(folder / "receipt.json")
    require(receipt["phase"] == phase and receipt["images"] == 40 and
            all(sha(ROOT/k) == v for k, v in receipt["sources"].items())
            and all(sha(folder/k) == v for k, v in receipt["results"].items()), "changed order archive")
    report = read(ORDER / "reports" / phase / "summary.json")
    rows, _ = panel_files(phase, report)
    seen, old, sums, details = set(), {}, defaultdict(Counter), []
    for row in rows:
        code, arm, i = key = row["condition"], row["variant"], row["image"]
        require(key not in seen and i in positives, "wrong panel membership")
        seen.add(key)
        graph = shots[i]["graphs"][code]
        previous = shots[i]["pools"][graph["pool"]]
        if (code, i) not in old:
            a = row["baseline"]
            old[code, i] = audit.metrics(positives[i], previous, graph["edges"], absent[i], dict(a, edges=a["e"]))
        before = old[code, i]
        for view in audit.VIEWS:
            rec = row[view]
            g, s = rec["graph"], rec["score"]
            nodes = g["nodes"] if g is not None else (previous if s["n"] else [])
            after = audit.metrics(positives[i], nodes, (g or {}).get("edges", []), absent[i], dict(s, edges=s["e"]))
            for cut in audit.overlap.CUTS:
                sums[code, arm, view, cut].update(audit.compare(before[cut]["values"], after[cut]["values"]))
            details.append(dict(condition=code, arm=arm, image=i, view=view,
                                baseline=before[90], changed=after[90]))
    require(len(rows) == report["cells"] and len(details) == receipt["paired_rows"]
            and all(r["images"] == 40 for r in sums.values()), "incomplete comparison")
    summary = [dict(condition=k, variant=a, view=v, group_iou=c, **counts)
               for (k, a, v, c), counts in sorted(sums.items())]
    require(audit.table(summary) == (folder/"summary.tsv").read_bytes(), "different annotation totals")
    require(b"".join(packed(x)+b"\n" for x in details) ==
            gzip.decompress((folder/"by_image.jsonl.gz").read_bytes()), "different per-image matches")
    print(phase, len(details), "image/view pairs and", len(sums), "summary rows matched;", receipt["annotations"])
    for rec in summary:
        if (rec["group_iou"] == 90 and rec["view"] == "first" and rec["variant"] == "fields"
                and rec["condition"] in ("A-OQ-PQ", "A-OG-PG", "A-OQD-PQ", "A-OGD-PG", "A-D-PQ", "A-D-PG")):
            print(f"  {rec['condition']} {rec['before_matched']} -> {rec['after_matched']}/{rec['annotated']}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", choices=("git", "download", "offline"), default="git",
                     help="use the compact Git records, fetch pinned CSVs, or verify existing CSVs")
    cli.add_argument("phases", nargs="*", metavar="PHASE", help="main, dino or relay")
    args = cli.parse_args()
    phases = args.phases or [p for p in PHASES if p != "relay" or (SCORES/"reports"/p/"receipt.json").is_file()]
    require(set(phases) <= set(PHASES) and len(set(phases)) == len(phases), "unknown or repeated phase")
    shots = load_source()[3]
    refs, negatives = labels(args.source)
    for phase in phases:
        check(phase, shots, refs, negatives)
