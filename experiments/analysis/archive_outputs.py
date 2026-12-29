"""Validate saved 015/016 attempts against the public ZIPs. Does not run any model."""
import argparse
import csv
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from audit import HERE, digest, emit, group, read, require, seconds, table, unique


# These inputs are deliberately regenerated via replay_order.py or tum_local_crops.py.
DERIVED = {
    ".local/field-order-v1/inference": {"crop.jpg": 24378, "wire.bin": 25176},
    "experiments/016/runs/tum-local-v1": {"crop.jpg": 68},
}


def canonical(x):
    return json.dumps(x, separators=(",", ":"), sort_keys=True, ensure_ascii=False,
                      allow_nan=False).encode()


def public_releases():
    """Anonymous, read-only. Fetch metadata only and never forward credentials."""
    from urllib.request import Request, urlopen

    base = "https://api.github.com/repos/TakashiSasaki/SceneGraph/releases?per_page=100&page="
    page = 1
    while True:
        request = Request(base + str(page), headers={"Accept": "application/vnd.github+json",
                          "User-Agent": "SceneGraph-public-evidence-check"})
        with urlopen(request, timeout=60) as response:
            entries = json.load(response)
        yield from entries
        if len(entries) < 100:
            return
        page += 1


def remote_check(specs, releases):
    base = "https://github.com/TakashiSasaki/SceneGraph/releases/download/"
    assets = {(p["tag_name"], a["name"]): a for p in releases if not p["draft"] for a in p["assets"]}
    for s in specs:
        key = s["release"], s["package"] + ".zip"
        a = assets.get(key)
        require(a and a["state"] == "uploaded" and a["size"] == int(s["bytes"])
                and a.get("digest") == "sha256:" + s["sha256"]
                and a["browser_download_url"] == base + "/".join(key), "different public ZIP " + key[1])
    print("GitHub releases", len({s["release"] for s in specs}), "ZIPs", len(specs),
          "bytes", sum(int(s["bytes"]) for s in specs))


def which_root(path):
    return path.rsplit("/raw/", 1)[0] if "/raw/" in path else path.rsplit("/", 1)[0]


def get_index(z, item):
    data = z.read("index.json")
    require(digest(data) == item["index_sha256"], "index " + item["package"])
    return json.loads(data)


def locations(folder, roots, specs):
    found = defaultdict(set)
    for name, item in specs.items():
        path = folder / (name + ".zip")
        with path.open("rb") as f:
            require(hashlib.file_digest(f, "sha256").hexdigest() == item["archive_sha256"], name)
        with ZipFile(path) as z:
            for key, _, _ in get_index(z, item):
                prefix = which_root(key)
                logs = ("/artifacts.jsonl", "/attempts.jsonl", "/tasks.jsonl")
                if prefix in roots and ("/raw/" in key or key.endswith(logs)):
                    found[prefix].add(name)
    require(roots.keys() == found.keys(), "unlocated runs")
    return {k: " ".join(sorted(v | set(roots[k]["config_zip"].split()))) for k, v in found.items()}


class Files:
    def __init__(self, stack, folder, specs, packages, roots):
        self.zips, self.index = {}, {r: {} for r in roots}
        for name in packages.split():
            z = stack.enter_context(ZipFile(folder / (name + ".zip")))
            self.zips[name] = z
            for key, h, size in get_index(z, specs[name]):
                prefix = which_root(key)
                if prefix in roots:
                    name_in_run = key[len(prefix)+1:]
                    address = self.index[prefix].setdefault(name_in_run, (h, size, name))
                    require(address[:2] == (h, size), "different copies " + key)

    def fetch(self, root, name):
        h, n, package = self.index[root][name]
        data = self.zips[package].read("sha256/" + h)
        require(len(data) == n and digest(data) == h, "changed body " + root + "/" + name)
        return data

    def lines(self, root, name):
        h, n, package = self.index[root][name]
        size, signed = 0, hashlib.sha256()
        with self.zips[package].open("sha256/" + h) as f:
            for i, raw in enumerate(f, 1):
                size += len(raw)
                signed.update(raw)
                require(raw.endswith(b"\n"), "partial last line " + name)
                yield i, json.loads(raw)
        require(size == n and signed.hexdigest() == h, "journal digest " + name)


def discrepancy(start, end, secs, steps):
    """Limit attention to UTC going backwards or falling >150 ms short of the call timer."""
    parse = datetime.fromisoformat
    a, b = parse(start), parse(end)
    require(a.utcoffset() is not None and b.utcoffset() is not None, "timezone")
    wall = (b - a).total_seconds()
    if wall >= 0 and wall >= secs - 0.15:
        return None
    candidates = []
    for step in steps:
        x, y = parse(step["before"]), parse(step["after"])
        delta = (y - x).total_seconds()
        if x >= a and y <= b and delta < -0.15 and abs(delta*1000-int(step["delta_ms"])) <= 1:
            extra = wall - delta - secs
            if -0.002 <= extra <= 1.0:
                candidates.append((step, extra))
    matched = len(candidates) == 1
    s, overhead = candidates[0] if matched else (None, None)
    return dict(start=start, end=end, utc_seconds=f"{wall:.6f}", duration_s=seconds(secs),
                status="matched" if matched else "unresolved",
                before=s["before"] if s else "-", after=s["after"] if s else "-",
                delta_ms=str(s["delta_ms"]) if s else "-",
                overhead_s=f"{overhead:.6f}" if matched else "-")


def attempts(files, root, row, steps):
    open_ids, final, clocks = {}, {}, []
    totals = Counter()
    for number, item in files.lines(root, "attempts.jsonl"):
        aid = item["attempt_id"]
        require(re.fullmatch("[0-9a-f]{32}", aid) and row["run"] == item["run_id"], "run " + root)
        if item["event"] == "start":
            require(aid not in open_ids and aid not in final, "duplicate attempt " + aid)
            open_ids[aid] = (number, item)
            continue
        require(item["event"] == "end" and aid in open_ids, "end " + aid)
        first, start = open_ids.pop(aid)
        require(all(start[k] == item[k] for k in ("request_sha256", "attempt_no", "task_id")),
                "attempt changed " + aid)
        duration = item["duration_s"]
        if duration is not None:
            seconds(duration)
            totals["timed"] += 1
            totals["attempt_us"] += round(duration * 1_000_000)
            gap = discrepancy(start["utc"], item["utc"], duration, steps)
            if gap:
                clocks.append(dict(run=row["run"], registration_sha256=row["registration_sha256"],
                                   task=item["task_id"], attempt=aid, first=first, last=number, **gap))
        final[aid] = (first, start, number, item)
    require((len(final)+len(open_ids), len(final), totals["timed"], totals["attempt_us"]) ==
            tuple(int(row[x]) for x in ("starts", "ends", "timed_attempts", "attempt_us")),
            "wrong totals " + row["run"] + " " + str(totals) + " " + row["attempt_us"])
    return final, clocks, open_ids


def trial_index(row, entries, pending, gaps, index):
    """One row per start, including a start without a final event. No imputation."""
    clocks = {r["attempt"]: r["status"] for r in gaps}
    def emit_row(first, start, last="", end=None):
        aid = start["attempt_id"]
        path = end["log_ref"] if end else ""
        return dict(run=row["run"], registration_sha256=row["registration_sha256"],
                    task=start["task_id"], attempt=aid, attempt_no=start["attempt_no"],
                    retry_of=start.get("retry_of") or "", first=first, last=last, start=start["utc"],
                    end=end["utc"] if end else "", outcome=end["outcome"] if end else "",
                    duration_s=end["duration_s"] if end and end["duration_s"] is not None else "",
                    clock_step=clocks.get(aid, ""), request_sha256=start["request_sha256"], folder=path,
                    input_sha256=index[path + "/input.json"][0] if end else "",
                    output_sha256=index[path + "/output.json"][0] if end else "")
    records = [emit_row(*pair) for pair in entries.values()]
    records.extend(emit_row(*pair) for pair in pending.values())
    return sorted(records, key=lambda r: r["first"])


def save_index(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    print("attempt index", len(records))


def verify_object(kind, data, item, fingerprint):
    if kind == "request":
        request = json.loads(data)
        require(digest(canonical([fingerprint, request])) == item["request_sha256"],
                "wrong request " + item["attempt_id"])
    elif kind == "response":
        out = json.loads(data)
        require(all(out[k] == item[k] for k in ("request_sha256", "outcome", "duration_s", "retryable", "error")),
                "wrong result " + item["attempt_id"])
    else:
        require(kind == "raw", "unknown file kind " + kind)


def export_one(destination, registration, pair, records):
    first, start, last, end = pair
    data = {"manifest.json": registration, "trial.json": canonical(dict(first=first, start=start,
            last=last, end=end, artifacts=[r for r, _ in records])) + b"\n"}
    for r, content in records:
        if content is None:
            print("regenerate separately", r["path"], r["sha256"])
            continue
        name = r["path"].rsplit("/", 1)[-1]
        require(re.fullmatch(r"[a-zA-Z0-9_-]+\.[A-Za-z0-9_.-]+", name) and name[-1] != "."
                and not Path(name).is_reserved() and name not in data, "unsafe export name")
        data[name] = content
    destination.mkdir(parents=True, exist_ok=False)
    for name, content in data.items():
        with (destination / name).open("xb") as f:
            f.write(content)


def review(files, packages, root, row, steps, selection=None, destination=None, index_rows=None):
    index = files.index[root]
    manifest = row["config"].rsplit("/", 1)[-1]
    registration = files.fetch(root, manifest)
    require(digest(registration) == row["registration_sha256"], "registration " + root)
    cfg = json.loads(registration)
    if "config_sha256" in cfg:
        fingerprint = cfg["config_sha256"]
        require(digest(canonical(cfg["config"])) == fingerprint, "config " + root)
    else:
        # Three config.json registrations and fixture01 hash the whole object.
        fingerprint = digest(canonical(cfg))
    with files.zips[index["tasks.jsonl"][2]].open("sha256/" + index["tasks.jsonl"][0]) as f:
        require(json.loads(f.readline())["config_sha256"] == fingerprint, "task config " + root)
    final, clocks, pending = attempts(files, root, row, steps)
    used, selected, totals = set(), [], Counter()
    omitted = Counter()
    remaining = {aid: set(end["output_artifact_ids"]) for aid, (_, _, _, end) in final.items()}
    for _, r in files.lines(root, "artifacts.jsonl"):
        aid, path, kind = r["attempt_id"], r["path"], r["kind"]
        require(aid in final, "orphan artifact " + path)
        t = final[aid][-1]
        require(t["task_id"] == r["task_id"] and r["run_id"] == row["run"] and path not in used
                and path.rsplit("/", 1)[0] == t["log_ref"]
                and r["artifact_id"] == digest(canonical([aid, path])) and r["artifact_id"] in remaining[aid]
                and (kind == "response") == (r["artifact_id"] == t["response_artifact_id"]),
                "trial file link " + root + "/" + path)
        remaining[aid].remove(r["artifact_id"])
        if path not in index:
            fname = path.rsplit("/", 1)[-1]
            require(kind == "raw" and fname in DERIVED.get(root, {}), "unexplained missing file " + path)
            omitted[fname] += 1
            if selection == aid:
                selected.append((r, None))
            continue
        require(index[path][:2] == (r["sha256"], r["size"]), "artifact address " + path)
        data = files.fetch(root, path)
        verify_object(kind, data, t, fingerprint)
        if kind in ("request", "response"):
            filename = "input.json" if kind == "request" else "output.json"
            require(path.endswith("/" + filename), "wrong file type")
        if selection == aid:
            selected.append((r, data))
        totals[kind] += 1
        totals["bytes"] += len(data)
        used.add(path)
    require(omitted == DERIVED.get(root, {}), "derived coverage " + root)
    require(not any(remaining.values()) and totals["request"] == totals["response"] == len(final),
            "incomplete file coverage " + root)
    require(used == {p for p in index if p.startswith("raw/")}, "unreferenced files " + root)
    if index_rows is not None:
        index_rows.extend(trial_index(row, final, pending, clocks, index))
    if selection:
        require(selection in final and selected, "not a closed attempt in this registration")
        if destination:
            export_one(destination, registration, final[selection], selected)
        else:
            print(row["run"], selection, final[selection][-1]["outcome"], "verified files", sum(data is not None for _, data in selected))
    receipt = dict(run=row["run"], registration_sha256=row["registration_sha256"], packages=packages,
                   first_attempt=next(iter(final)), starts=row["starts"], ends=row["ends"],
                   timed=row["timed_attempts"], attempt_us=row["attempt_us"], requests=totals["request"],
                   results=totals["response"], extra_files=totals["raw"], bytes=totals["bytes"],
                   derived_crop=omitted["crop.jpg"], derived_wire=omitted["wire.bin"],
                   utc_short=len(clocks), unresolved=sum(r["status"] != "matched" for r in clocks),
                   attempts_sha256=index["attempts.jsonl"][0], artifacts_sha256=index["artifacts.jsonl"][0])
    return receipt, clocks


def validate(receipts, gaps, rows):
    by = unique(rows, "registration_sha256")
    require(set(by) == set(unique(receipts, "registration_sha256")), "missing run")
    anomalies = group(gaps, "registration_sha256")
    require(set(anomalies) <= set(by), "orphan clock exception")
    for r in receipts:
        reg = r["registration_sha256"]
        ref = by[reg]
        require(r["run"] == ref["run"] and int(r["timed"]) == int(ref["timed_attempts"])
                and int(r["starts"]) == int(ref["starts"]) and int(r["attempt_us"]) == int(ref["attempt_us"])
                and int(r["requests"]) == int(r["results"]) == int(r["ends"]) == int(ref["ends"])
                and int(r["utc_short"]) == len(anomalies[reg])
                and int(r["unresolved"]) == sum(q["status"] == "unresolved" for q in anomalies[reg]),
                "receipt " + r["run"])
    for r in gaps:
        step = [r] if r["status"] == "matched" else []
        d = discrepancy(r["start"], r["end"], float(r["duration_s"]), step)
        require(d and all(r[k] == v for k, v in d.items()), "clock record " + r["attempt"])
    keys = ("starts", "ends", "timed", "requests", "results", "extra_files", "bytes",
            "derived_crop", "derived_wire", "utc_short", "unresolved")
    print(len(receipts), {k: sum(int(r[k]) for r in receipts) for k in keys})


def run(directory=None, write=False, local_steps=None, run_id=None, attempt=None, destination=None, index_to=None):
    trials = [r for r in read(HERE / "runs.tsv") if r["clock"] == "attempt"]
    roots = {r["result"].rsplit("/", 1)[0]: r for r in trials}
    require(len(roots) == len(trials), "ambiguous run folder")
    receipts, gaps = [], []
    if not write:
        receipts = read(HERE / "artifacts.tsv")
        gaps = read(HERE / "clock-steps.tsv")
        validate(receipts, gaps, trials)
    if run_id:
        matches = {k: r for k, r in roots.items() if run_id in (r["run"], r["registration_sha256"])}
        require(len(matches) == 1, "specify one registration_sha256 in artifacts.tsv")
        roots = matches
        trials = list(matches.values())
        wanted = trials[0]["registration_sha256"]
        receipts = [r for r in receipts if r["registration_sha256"] == wanted]
        gaps = [r for r in gaps if r["registration_sha256"] == wanted]
        print("required ZIPs", receipts[0]["packages"])
    if not directory:
        return
    specs = unique(read(HERE.parents[1] / "catalog/src/archive_indices.tsv"), "package")
    if write or not run_id:
        locations_by_run = locations(directory, roots, specs)
    else:
        locations_by_run = {next(iter(roots)): receipts[0]["packages"]}
        for name in receipts[0]["packages"].split():
            with (directory / (name + ".zip")).open("rb") as f:
                require(hashlib.file_digest(f, "sha256").hexdigest() == specs[name]["archive_sha256"], name)
    steps = json.loads(local_steps.read_bytes()) if local_steps else [
        dict(zip(("before","after","delta_ms"), values)) for values in sorted({
            (x["before"], x["after"], x["delta_ms"]) for x in gaps if x["status"] == "matched"})]
    groups = defaultdict(dict)
    for r, names in locations_by_run.items():
        groups[names][r] = roots[r]
    verified, anomalies = [], []
    index_rows = [] if index_to else None
    for i, (packages, selection) in enumerate(sorted(groups.items()), 1):
        with ExitStack() as stack:
            files = Files(stack, directory, specs, packages, selection)
            for root, row in sorted(selection.items()):
                receipt, clocks = review(files, packages, root, row, steps, attempt, destination, index_rows)
                verified.append(receipt)
                anomalies.extend(clocks)
        if i % 10 == 0:
            print("groups", i, "/", len(groups), "registrations", len(verified), flush=True)
    verified.sort(key=lambda x: (x["run"], x["registration_sha256"]))
    anomalies.sort(key=lambda x: (x["start"], x["attempt"]))
    validate(verified, anomalies, trials)
    if run_id:
        require([{k: str(v) for k, v in r.items()} for r in verified] == receipts and
                [{k: str(v) for k, v in r.items()} for r in anomalies] == gaps, "record mismatch")
        if index_to:
            require(len(index_rows) == int(trials[0]["starts"]), "index coverage")
            save_index(index_to, index_rows)
    else:
        emit("artifacts.tsv", verified, write)
        emit("clock-steps.tsv", anomalies, write)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives", type=Path)
    p.add_argument("--github", action="store_true", help="also compare published ZIP metadata over HTTPS")
    p.add_argument("--run", help="run name or registration SHA-256")
    p.add_argument("--index-to", type=Path, help="new TSV with all starts in one --run")
    p.add_argument("--attempt", help="an ended attempt_id within --run")
    p.add_argument("--copy-to", type=Path, help="new folder for one --attempt")
    p.add_argument("--write", action="store_true", help="maintainer: regenerate both receipts")
    p.add_argument("--steps", type=Path, help="maintainer: local JSON list of candidate UTC reversals")
    a = p.parse_args()
    if a.write and (not a.archives or not a.steps or a.run):
        p.error("--write requires all archives and --steps")
    if a.steps and not a.write:
        p.error("--steps is only used to build the first receipt")
    if a.attempt and not (a.run and a.archives):
        p.error("--attempt requires --run and --archives")
    if a.index_to and (not a.run or not a.archives or a.index_to.exists() or a.index_to == a.copy_to):
        p.error("--index-to needs --archives, one --run and a new file")
    if a.copy_to and (not a.attempt or a.copy_to.exists()):
        p.error("--copy-to needs --attempt and a new directory")
    if a.github:
        remote_check(table("packages"), public_releases())
    run(a.archives, a.write, a.steps, a.run, a.attempt, a.copy_to, a.index_to)
