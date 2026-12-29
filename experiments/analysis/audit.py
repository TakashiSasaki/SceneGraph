"""Check the evidence for 001-016 without launching inference or touching original runs."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
CAT = HERE.parents[1] / "catalog"
EARLY = [
    ("REPRODUCE.md", "verify_results.py"),
    ("README.md", "dino_blank_probe.py"),
    ("REPRODUCE.md", "evaluate.py"),
    ("PLAN.md", "evaluate_followup.py"),
    ("PLAN.md", "run.py"),
    ("PLAN.md", "run.py"),
    ("PLAN.md", "run.py"),
    ("PLAN.md", "run.py"),
    ("PLAN.md", "run.py"),
    ("PLAN.md", "run.py"),
    ("PLAN.md", "run.py"),
    ("PLAN.md", "run.py"),
    ("PLAN.md", "run.py"),
    ("WORKPLAN.md", "analyze_v2.py"),
]


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def table(name):
    return read(CAT / (name + ".tsv"))


def group(rows, field):
    data = defaultdict(list)
    for row in rows:
        data[row[field]].append(row)
    return data


def unique(rows, field):
    data = {r[field]: r for r in rows}
    require(len(rows) == len(data), "duplicate " + field)
    return data


def emit(name, data, write):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(data[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    target = HERE / name
    if write:
        target.write_bytes(buffer.getvalue().encode("utf-8"))
    else:
        require(target.read_text(encoding="utf-8") == buffer.getvalue(), "stale " + name)
    print(name, len(data))


def seconds(x):
    require(isinstance(x, (float, int)) and not isinstance(x, bool)
            and math.isfinite(x) and x >= 0, "invalid duration")
    return str(x)


def early():
    raw = read(CAT / "src/early_records.tsv.gz")
    receipts = group(raw, "series")
    batches = group(table("early-batches"), "series")
    studies = group(table("observations"), "series")
    result = []
    for number, (setup, entry) in enumerate(EARLY, 1):
        key = f"{number:03}"
        entries = receipts[key]
        require(entries and len(entries) == sum(int(b["records"]) for b in batches[key]), key)
        fields = Counter()
        for r in entries:
            require(len(r["image_sha256"]) == 64 and len(r["git_blob"]) == 40, key)
            require(len(r["input_sha256"]) == 64 or
                    (r["parent_record"] != "-" and len(r["parent_hash"]) == 64), r["path"])
            require((r["seconds"] == "-") == (r["time_kind"] == "-"), "clock " + r["path"])
            if r["seconds"] != "-":
                for val in r["seconds"].split("|"):
                    seconds(float(val))
                fields[r["time_kind"]] += 1
        missing = Counter(r["batch"] for r in entries if r["seconds"] == "-")
        base = "experiments/" + key + "/"
        result.append(dict(series=key, setup=base + setup, code=base + entry,
                           report=studies[key][0]["path"], batches=len(batches[key]),
                           rows=len(entries), main=sum(r["purpose"] == "main" for r in entries),
                           timed=sum(fields.values()), untimed=sum(missing.values()),
                           time_fields=" ".join(f"{k}={v}" for k, v in sorted(fields.items())),
                           no_time=" ".join(f"{k}={v}" for k, v in sorted(missing.items())) or "-",
                           request_file=sum(r["request"] != "-" for r in entries),
                           response_file=sum(r["response"] != "-" for r in entries),
                           parent_text=sum(r["parent_record"] != "-" for r in entries)))
    require(sum(r["rows"] for r in result) == len(raw), "unmapped early receipts")
    return result


def timing_meta():
    latest = unique(table("latest-runs"), "registration_sha256")
    public = unique([r for r in table("journals") if r["selected"] == "1"], "registration_sha256")
    stages = group([r for r in table("timings") if r["selected"] == "1"], "registration_sha256")
    regs = group(table("src/archive_registrations"), "sha256")
    supplemental = {k: v for k, v in latest.items() if v["record_type"] != "summary"}
    require(set(public).isdisjoint(supplemental) and set(public) | set(supplemental) == set(latest),
            "check the published and nonstandard runs separately")
    require(set(stages) <= set(public), "unknown published stage")
    for key, j in public.items():
        for field in ("starts", "ends", "unclosed"):
            require(int(j[field]) == sum(int(r[field]) for r in stages[key]), j["name"] + field)
        require(all(r["source"] == j["source"] and r["path"] == j["path"] for r in stages[key]),
                "mismatched archive version " + j["name"])
    for key in latest:
        path = public[key]["path"] if key in public else supplemental[key]["evidence_path"]
        root = path.rsplit("/", 1)[0]
        require(any(r["root"] == root for r in regs[key]), "missing registration " + root)
    return public, stages, supplemental, regs


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Archive:
    """Read only members addressed by the published content hashes."""

    def __init__(self, path, expected):
        with path.open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == expected, str(path))
        self.z = ZipFile(path)
        self.index = {k: (sha, size) for k, sha, size in json.loads(self.z.read("index.json"))}

    def fetch(self, path, expected=None):
        sha, size = self.index[path]
        require(not expected or sha == expected, path)
        data = self.z.read("sha256/" + sha)
        require(len(data) == size and digest(data) == sha, "bad body " + path)
        return data

    def data(self, path, expected=None):
        return json.loads(self.fetch(path, expected))


def attempt_pairs(data):
    entries = {}
    for line, raw in enumerate(data.splitlines(), 1):
        event = json.loads(raw)
        aid = event["attempt_id"]
        if event["event"] == "start":
            require(aid not in entries, "duplicate start")
            entries[aid] = [event, None, line]
        else:
            require(event["event"] == "end" and aid in entries, "unpaired end")
            start, end, _ = entries[aid]
            require(not end and start["task_id"] == event["task_id"], "incorrect pair")
            entries[aid] = [start, event, line]
    return list(entries.values())


def supplement(z, key, r):
    evidence = r["evidence_path"]
    root, file = evidence.rsplit("/", 1)
    z.data(root + "/manifest.json", key)
    payload = z.fetch(evidence, r["evidence_sha256"])

    def row(file, field, value, unit, subject="-", result="-", aid="-"):
        path = root + "/" + file
        return dict(registration_sha256=key, package=r["archive"], run=root.split("/")[-1],
                    path=path, sha256=z.index[path][0], field=field, unit=unit,
                    subject=subject, attempt=aid, outcome=result, seconds=seconds(value))

    if r["record_type"] == "events":
        tasks = {json.loads(line)["task_id"] for line in payload.splitlines()}
        require(len(tasks) == int(r["extra_n"]), "task count " + root)
        src = "attempts.jsonl"
        for start, end, line in attempt_pairs(z.fetch(root + "/" + src)):
            require(end and end["task_id"] in tasks, "missing or open task " + root)
            yield row(src, f"{line}/duration_s", end["duration_s"], "attempt",
                      end["task_id"], end["outcome"], start["attempt_id"])
        return
    require(r["record_type"] == "seal", "unknown evidence " + root)
    doc = json.loads(payload)
    if root.endswith("/video-index-v1"):
        count = 0
        for clip in doc["clips"]:
            folder = clip["clip_id"] + "/"
            seal = z.data(root + "/" + folder + "complete.json", clip["sha256"])
            items = 0
            for part in seal["parts"]:
                name = folder + part["file"]
                receipt = z.data(root + "/" + name, part["sha256"])
                n = len(receipt["records"])
                require(n == part["count"], name)
                items += n
                yield row(name, "seconds", receipt["seconds"], "video_batch", str(n))
            require(items == clip["count"] == seal["count"], folder)
            count += items
        require(count == doc["total"] == int(r["extra_n"]), "invalid total frame count")
        return
    for field in ("timing", "timings", "durations_s"):
        if field in doc:
            for metric, duration in sorted(doc[field].items()):
                yield row(file, field + "/" + metric, duration, "component")
    if "total_s" in doc:
        yield row(file, "total_s", doc["total_s"], "run_total")


def exceptions(z, key, j):
    path = j["path"].rsplit("/", 1)[0] + "/attempts.jsonl"
    pairs = attempt_pairs(z.fetch(path, j["attempt_sha256"]))
    require(len(pairs) == int(j["starts"]), "wrong attempts " + path)
    for pos, (start, end, line) in enumerate(pairs):
        if end and end.get("duration_s") is not None:
            continue
        retry = next((e for s, e, _ in pairs[pos + 1:] if e and e["outcome"] == "ok"
                      and start["task_id"] == s["task_id"]), None)
        yield dict(registration_sha256=key, package=j["attempt_zip"], path=path,
                   sha256=j["attempt_sha256"], line=line, task_id=start["task_id"],
                   attempt_id=start["attempt_id"], start_utc=start["utc"],
                   end_utc=end["utc"] if end else "-", outcome=end["outcome"] if end else "open",
                   recovered=end["recovered"] if end else "-", error=end.get("error") if end else "-",
                   later_ok=retry["attempt_id"] if retry else "-",
                   later_seconds=seconds(retry["duration_s"]) if retry else "-")


def verify_replacement(z):
    """Check the separate successful WISDOM run without backfilling the open v1 attempt."""
    base = "experiments/016/bin_counts/holdout/.local/runs/bin-wisdom-transfer-v"
    left, right = (base + i + "/" for i in "12")
    original, replacement = (z.data(root + "manifest.json")["config"] for root in (left, right))
    require({k for k in original.keys() | replacement.keys() if original.get(k) != replacement.get(k)}
            == {"code", "run"}, "changed WISDOM setup")

    def sources(root):
        return [{k: v for k, v in json.loads(line).items() if k != "run_id"}
                for line in z.fetch(root + "sources.jsonl").splitlines()]

    inputs = sources(left)
    require(len(inputs) == 40 and inputs == sources(right), "changed WISDOM source")
    old = attempt_pairs(z.fetch(left + "attempts.jsonl"))
    new = attempt_pairs(z.fetch(right + "attempts.jsonl"))
    require(len(old) == 32 and sum(e is None for _, e, _ in old) == 1, "v1 attempt ledger")
    require(len(new) == 320 and all(e and e["outcome"] == "ok" and e["duration_s"] is not None
                                    for _, e, _ in new), "v2 attempt ledger")
    failed = next(s for s, e, _ in old if not e)
    success = next(e for s, e, _ in new if s["task_id"] == failed["task_id"])
    require(success["request_sha256"] != failed["request_sha256"], "cross-run request changed")
    image = next(r for r in inputs if r["id"] == failed["task_id"].split("/")[1])
    print("separate WISDOM v2", len(new), "ok", failed["task_id"],
          image["sha256"], success["duration_s"])


def capture(directory, public, stages, supplemental):
    packages = unique(table("packages"), "package")
    work = defaultdict(list)
    for key, r in supplemental.items():
        work[r["archive"]].append((supplement, key, r))
    for key, j in public.items():
        if any(t["starts"] != t["measured"] for t in stages[key]):
            work[j["attempt_zip"]].append((exceptions, key, j))
    extra, gaps = [], []
    for name, jobs in sorted(work.items()):
        z = Archive(directory / (name + ".zip"), packages[name]["sha256"])
        try:
            if name == '016-replications':
                verify_replacement(z)
            for method, key, data in jobs:
                target = extra if method is supplement else gaps
                target.extend(method(z, key, data))
        finally:
            z.z.close()
    return extra, gaps


def later(meta, extra, gaps):
    public, stages, supplemental, regs = meta
    aux = group(extra, "registration_sha256")
    missing = group(gaps, "registration_sha256")
    evidence = {(r["path"], r["package"]): r for r in table("src/archive_other")}
    require(set(aux) == set(supplemental) and set(missing) <= set(public), "inconsistent timing IDs")
    for row in extra:
        seconds(float(row["seconds"]))
    results = []
    for key in sorted(set(public) | set(supplemental)):
        if key in public:
            j = public[key]
            kind, pkg, path = "summary", j["source"], j["path"]
            sha = j["summary_sha256"]
            starts, ends = int(j["starts"]), int(j["ends"])
            measured = sum(int(t["measured"]) for t in stages[key])
            elapsed = sum(int(t["total_us"]) for t in stages[key] if t["total_us"] != "-")
            require(len(missing[key]) == starts - measured and
                    sum(m["outcome"] == "open" for m in missing[key]) == starts - ends, j["name"])
            clock = "attempt" if starts else "no_attempt"
            source = j["attempt_zip"]
            n = measured
        else:
            s = supplemental[key]
            kind, pkg, path = s["record_type"], s["archive"], s["evidence_path"]
            source, sha = pkg, s["evidence_sha256"]
            require(evidence[path, pkg]["sha256"] == sha, path)
            n = len(aux[key])
            if kind == "events":
                item = evidence[path, pkg]
                require(int(item["unclosed"]) == 0 and int(item["attempts"]) == n and
                        all(row["unit"] == "attempt" for row in aux[key]), path)
                starts = ends = measured = n
                elapsed = sum(round(float(row["seconds"]) * 1e6) for row in aux[key])
                clock = "attempt"
            else:
                starts = ends = measured = elapsed = "-"
                clock = " ".join(sorted({row["unit"] for row in aux[key]}))
        root = path.rsplit("/", 1)[0]
        reg = next(r for r in regs[key] if r["root"] == root)
        results.append(dict(run=root.split("/")[-1], registration_sha256=key,
                            config_zip=reg["packages"], config=reg["registration"],
                            evidence=kind, result_zip=pkg, result=path, result_sha256=sha,
                            timing_zip=source, clock=clock, time_values=n,
                            starts=starts, ends=ends, timed_attempts=measured,
                            attempt_us=elapsed if measured not in ("-", 0) else "-"))
    return sorted(results, key=lambda row: (row["run"], row["registration_sha256"]))


def verify_runs(directory, runs):
    packages = unique(table("packages"), "package")
    required = defaultdict(set)
    for row in runs:
        for pkg in row["config_zip"].split():
            required[pkg].add((row["config"], row["registration_sha256"]))
        required[row["result_zip"]].add((row["result"], row["result_sha256"]))
    for name, members in sorted(required.items()):
        z = Archive(directory / (name + ".zip"), packages[name]["sha256"])
        try:
            for path, sha in members:
                data = z.fetch(path, sha)
                if path.endswith(".jsonl"):
                    require(data and all(json.loads(line) for line in data.splitlines()), path)
                else:
                    require(json.loads(data), path)
        finally:
            z.z.close()
    print("verified configuration and reporting files", len(runs), "archives", len(required))


def run(directory=None, write=False, all_runs=False):
    require(not (write or all_runs) or directory, "specify --archives for this operation")
    initial, meta = early(), timing_meta()
    if directory:
        extra, gaps = capture(directory, *meta[:3])
    else:
        extra, gaps = read(HERE / "additional-times.tsv"), read(HERE / "exceptions.tsv")
    runs = later(meta, extra, gaps)
    if all_runs:
        verify_runs(directory, runs)
    if directory:
        emit("additional-times.tsv", extra, write)
        emit("exceptions.tsv", gaps, write)
    emit("early.tsv", initial, write)
    emit("runs.tsv", runs, write)
    print("001-014", {c: sum(r[c] for r in initial) for c in ("rows", "timed", "untimed")})
    for kind in ("summary", "events", "seal"):
        items = [r for r in runs if r["evidence"] == kind]
        print(kind, len(items), dict(Counter(r["clock"] for r in items)),
              {c: sum(r[c] for r in items if r[c] != "-")
               for c in ("starts", "ends", "timed_attempts", "time_values")})
    print("additional units", dict(Counter(r["unit"] for r in extra)))
    print("common exceptions", dict(Counter(r["outcome"] for r in gaps)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, help="rederive additional rows from published ZIPs")
    parser.add_argument("--write", action="store_true", help="replace only four derived evidence tables")
    parser.add_argument("--all-runs", action="store_true", help="check all settings and reporting files")
    args = parser.parse_args()
    run(args.archives, args.write, args.all_runs)
