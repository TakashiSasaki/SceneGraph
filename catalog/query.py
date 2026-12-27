"""Search local ledgers or select rows from a catalogued table, without GPU or network."""
import argparse
import record_index
import csv
import gzip
import hashlib
import io
import json
import subprocess
import sys
import unicodedata
from contextlib import contextmanager

from report_tables import numbered_names
from evidence import HERE, ROOT, LEDGER, compact, source

COLLECTIONS = {
    "queue":"queue.tsv", "queue-groups":"queue-groups.tsv",
    "queue-attempts":"queue-attempts.tsv", "queue-events":"queue-events.tsv",
    "inventory-answers":"inventory-answers.tsv", "inventory-items":"inventory-items.tsv.gz",
    "inventory-summary":"inventory-summary.tsv", "inventory-questions":"inventory-questions.tsv",
    "inventory-methods":"inventory-methods.tsv", "opaque":"opaque.tsv", "opaque-summary":"opaque-summary.tsv",
    "servers": "servers.tsv", "server-gaps": "server-gaps.tsv", "server-bands": "server-bands.tsv",
    "server-parts": "server-parts.tsv", "server-transitions": "server-transitions.tsv",
    "gpu-readings":"src/server_segments.tsv", "gpu-files":"src/server_monitors.tsv",
    "journals": "journals.tsv", "timings": "timings.tsv",
    "latest-runs": "latest-runs.tsv", "auxiliary": "src/archive_other.tsv",
    "examples": "examples.tsv", "example-rows": "example-rows.tsv.gz",
    "targets": "targets.tsv", "basis": "basis.tsv", "questions": "src/questions.tsv", "studies": "src/studies.tsv", "routes": "routes.tsv",
    "docs": "docs.tsv", "tables": "tables.tsv", "cases": "cases.tsv", "answers": "unique-answers.tsv",
    "all-answers": "answers.tsv", "runs": "runs.tsv", "packages": "packages.tsv", "files": "files.tsv.gz",
    "output-sets": "record-sets.tsv", "records": "record-images.tsv.gz", "record-methods": "record-methods.tsv",
    "record-versions": "record-versions.tsv", "record-files": "record-files.tsv",
    "record-tails": "record-tails.tsv", "record-queries": "record-queries.tsv",
    "early": "src/early_records.tsv.gz", "batches": "early-batches.tsv", "omitted": "omitted.tsv",
    "descriptions": "descriptions.tsv", "scored-images": "scored-images.tsv",
    "scores": "scores.tsv.gz", "methods": "score-methods.tsv", "pair-counts": "pair-counts.tsv.gz",
    "conditions": "conditions.tsv", "conditions-fixed": "../" + LEDGER,
    "graph-results": "graph-results.tsv.gz", "graph-targets": "graph-targets.tsv",
    "graph-edges": "graph-edges.tsv.gz", "graph-nodes": "graph-nodes.tsv.gz",
    "inferences": "inferences.tsv", "dependencies": "src/dependencies.tsv.gz",
    "condition-images": "condition-images.tsv.gz", "goals": "goals.tsv",
    "observations": "observations.tsv", "reports": "reports.tsv", "report-rows": "report-rows.tsv.gz",
    "sampling": "sampling.tsv", "cohorts": "cohorts.tsv", "overlap": "overlap.tsv", "members": "members.tsv.gz",
}


def norm(value):
    return unicodedata.normalize("NFKC", str(value)).casefold()


def stringify(v):
    return v if isinstance(v, str) else compact(v)


def take(rows, fields, exact, words, columns, limit):
    for k in (*exact, *columns):
        if k not in fields:
            raise ValueError(f"Unknown column {k}. Available: {', '.join(fields)}")
    n = 0
    for row in rows:
        if any(stringify(row.get(k, "")) != v for k, v in exact.items()):
            continue
        if words:
            text = norm(" ".join(stringify(x) for x in row.values()))
            if not all(norm(w) in text for w in words):
                continue
        yield {k: stringify(row.get(k, "")) for k in (columns or fields)}
        n += 1
        if limit and n >= limit:
            break


@contextmanager
def content(collection, path):
    if path:
        known = {r["path"] for r in csv.DictReader((HERE / "tables.tsv").read_text(encoding="utf8").splitlines(),
                                                  delimiter="\t")}
        if path not in known:
            raise ValueError("Select a registered file from tables.tsv")
        if not path.removesuffix(".gz").endswith((".tsv", ".csv", ".jsonl")):
            raise ValueError("Row selection supports TSV, CSV and JSONL (also gzip)")
        rev = (HERE / "src/revision.txt").read_text(encoding="ascii").strip()
        # Resolve the table by the same Git snapshot as the guide, even after later additions.
        command = ["git", "cat-file", "blob", rev + ":" + path]
        with subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE) as p:
            stream = gzip.GzipFile(fileobj=p.stdout) if path.endswith(".gz") else p.stdout
            with io.TextIOWrapper(stream, encoding="utf-8-sig", newline="") as f:
                yield f, path
                # Drain the pipe even after a small --limit.
                while f.read(65536):
                    pass
            if p.wait():
                raise ValueError(f"Git snapshot unavailable: {rev}")
    else:
        name = COLLECTIONS[collection]
        op = gzip.open if name.endswith(".gz") else open
        with op(HERE / name, "rt", encoding="utf-8-sig", newline="") as f:
            yield f, name


def rows_and_keys(f, filename):
    if filename.removesuffix(".gz").endswith(".jsonl"):
        rows = (json.loads(s) for s in f if s.strip())
        first = next(rows, {})
        if not isinstance(first, dict):
            raise ValueError("JSONL rows must be objects")
        # JSONL may have disjoint fields depending on the question type.
        all_rows = [first, *rows] if first else []
        keys = list(dict.fromkeys(k for r in all_rows for k in r))
        return all_rows, keys
    reader = csv.DictReader(f, delimiter="," if filename.removesuffix(".gz").endswith(".csv") else "\t")
    if filename == COLLECTIONS["early"]:
        # Use the same group keys as the HTML index without duplicating the capture.
        from early_benchmark import by_batch
        data = list(reader)
        for _ in by_batch(data):
            pass
        return data, (reader.fieldnames or []) + ["batch_id"]
    return reader, reader.fieldnames or []


def explain(key):
    q = next((row for row in source("questions") if row["id"] == key), None)
    if not q:
        raise ValueError("Unknown question. List identifiers with query.py questions --columns id,question")
    b = next(row for row in source("basis") if row["id"] == key)
    print(q["question"], q["point"], " ／ ".join((b["material"],b["basis"],b["comparison_unit"])),
          b["measure"],q["how"], q["limit"], sep="\n")
    print("最初の比較　python -X utf8 catalog/query.py --example " + key)
    studies = {x["id"]: x for x in source("studies")}
    notes = {r["study"]: r for r in source("observations")}
    for i, k in enumerate(q["studies"].split(), 1):
        s, r = studies[k], notes[k]
        print(f"\n{i}. [{s['series']}] {s['name']}\n{r['finding']}\n{s['reading']}")
        print(f"  {r['path']}  L{r['first']}-L{r['last']}")
        if s["primary"] != r["path"]:
            print("  " + s["primary"])
        for path in s["tables"].split():
            print("  " + path)


def report_data(key):
    with content("reports", None) as (f, filename):
        rows, _ = rows_and_keys(f, filename)
        index = next((r for r in rows if r["id"] == key), None)
    if not index:
        raise ValueError("Unknown report table. See query.py reports --columns id,heading")
    header = numbered_names(json.loads(index["fields"]))
    with content("report-rows", None) as (f, filename):
        rows, _ = rows_and_keys(f, filename)
        data = [dict(zip(header, json.loads(r["cells"]), strict=True))
                for r in rows if r["report"] == key]
    if len(data) != int(index["rows"]):
        raise ValueError(f"Check row count: {key}")
    return data, header


def example_data(key):
    with content("examples", None) as (f, filename):
        rows, _ = rows_and_keys(f, filename)
        info = next((r for r in rows if r["id"] == key), None)
    if not info:
        raise ValueError("Unknown question example. See query.py examples --columns id,unit")
    fields = json.loads(info["fields"])
    with content("example-rows", None) as (f, filename):
        rows, _ = rows_and_keys(f, filename)
        subset = [r for r in rows if r["example"] == key]
    values = [json.loads(r["cells"]) for r in subset]
    digest = hashlib.sha256(compact([fields, values]).encode("utf8")).hexdigest()
    if digest != info["sha256"] or [int(r["row"]) for r in subset] != list(range(1, int(info["n"])+1)):
        raise ValueError("Check selected example: " + key)
    return [dict(zip(fields, row, strict=True)) for row in values], fields



def same_image_comparison(params, metric):
    from early_benchmark import compare
    with content("scored-images", None) as (f, name):
        rows, _ = rows_and_keys(f, name)
        images = {r["image_id"]:r for r in rows}
    with content("scores", None) as (f, name):
        rows, _ = rows_and_keys(f, name)
        result = list(compare(rows, images, *params, metric))
    return result, list(result[0])


def emit(args, rows, fields, exact):
    columns = args.columns.split(",") if args.columns else fields
    matches = take(rows, fields, exact, args.search, columns, args.limit)
    writer = csv.DictWriter(sys.stdout, fieldnames=columns, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(matches)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("collection", choices=COLLECTIONS, nargs="?", default="questions")
    parser.add_argument("--guide", metavar="ID", help="Print a question's ordered reading list")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--example", metavar="ID", help="Show one selected comparison for a question")
    mode.add_argument("--table", metavar="PATH", help="Filter a source table listed in tables.tsv")
    mode.add_argument("--compare", nargs=4, metavar=("SERIES","PHASE","LEFT","RIGHT"),
                      help="Paired outcomes across identical images within one study, see methods")
    mode.add_argument("--compare-records", nargs=3,metavar=("RUN","LEFT","RIGHT"),
                      help="Pair 016 export content or status on identical registered images")
    parser.add_argument("--presence",choices=record_index.CHECKS,help="016 output measure, default nodes")
    parser.add_argument("--metric", choices=("hit","both","reverse","forward_only","both_directions","reverse_only"),
                        help="Target edge, endpoints or its direction")
    mode.add_argument("--report", metavar="ID", help="Read a Markdown table listed in reports.tsv")
    parser.add_argument("--search", action="append", default=[], metavar="TERM", help="Substring. Repeat for AND")
    parser.add_argument("--where", action="append", default=[], metavar="COLUMN=VALUE", help="Exact match")
    parser.add_argument("--columns", help="Comma-separated projection")
    parser.add_argument("--limit", type=int, default=0, metavar="N", help="0 prints all matches")
    args = parser.parse_args(argv)
    if args.guide:
        explain(args.guide)
        return
    exact = dict(x.split("=", 1) for x in args.where)
    if len(exact) != len(args.where) or args.limit < 0:
        parser.error("Use distinct column names and a nonnegative limit")
    if args.metric and not args.compare:
        parser.error("--metric requires --compare")
    if args.presence and not args.compare_records:
        parser.error("--presence requires --compare-records")
    if args.compare_records:
        with content("records",None) as (f,filename):
            rows,fields = rows_and_keys(f,filename)
            result = list(record_index.paired(rows,*args.compare_records,args.presence or "nodes"))
        emit(args,result,list(result[0]),exact)
    elif args.compare:
        data, fields = same_image_comparison(args.compare, args.metric)
        emit(args, data, fields, exact)
    elif args.example:
        data, fields = example_data(args.example)
        emit(args, data, fields, exact)
    elif args.report:
        data, fields = report_data(args.report)
        emit(args, data, fields, exact)
    else:
        with content(args.collection, args.table) as (f, filename):
            data, fields = rows_and_keys(f, filename)
            emit(args, data, fields, exact)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as exc:
        sys.exit(str(exc))
