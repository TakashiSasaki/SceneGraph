"""Offline integrity and replay for the 10 diagnostic ledgers outside standard runs/."""
import argparse
import base64
import csv
import gzip
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
import re

from build_evidence import ROOT, digest, require, rows, sha
from evidence_layout import AUXILIARY
from restore import destination

TABLES = ROOT / "reproduce/inventory/auxiliary"
COLUMNS = ("package", "run", "model", "stage", "condition", "unit", "task_id",
           "outcome", "duration_s", "completion_tokens", "finish_reason", "event",
           "attempt_id", "request_sha256", "image_sha256", "response_sha256",
           "output_path", "output_sha256")
EXPORTS = {"016-objects-inventory", "016-order"}


def load(p):
    return json.loads(p.read_bytes())


def fingerprint(x):
    return digest(json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                             allow_nan=False).encode())


def tsv(fields, data):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fields, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return buf.getvalue().encode()


def images():
    file = TABLES / "images.tsv"
    require(sha(file) == "d65e78b2121931d19bfe0f54d6c6556cd870086de13ceb0192fceb570432a0b2",
            "different input inventory")
    with file.open(encoding="utf8", newline="") as stream:
        found = {r["image_sha256"]: r for r in csv.DictReader(stream, delimiter="\t")}
    require(len(found) == 337, "input count")
    return found


def source_bytes(record):
    path = ROOT / record["path"]
    require(path.resolve() == path and path.is_relative_to(ROOT) and path.is_file()
            and sha(path) == record["image_sha256"], "input missing or changed " + record["path"])


def registration(p):
    if p.name == "ordered-v1":
        return fingerprint(load(p / "config.json"))
    m = load(p / "manifest.json")
    require(m["run_id"] == p.name and fingerprint(m["config"]) == m["config_sha256"],
            "changed registration " + p.name)
    return m["config_sha256"]


def checked_rows(p, name):
    for r in rows(p / (name + ".jsonl")):
        require(r["run_id"] == p.name and r["schema_version"] == 1, "wrong journal " + name)
        yield r


def tasks(p, token, n):
    history = defaultdict(list)
    for i, r in enumerate(checked_rows(p, "tasks"), 1):
        require(r["event_seq"] == i and r["config_sha256"] == token and not r["parent_task_ids"],
                "event sequence or registration " + p.name)
        history[r["task_id"]].append(r)
    require(len(history) == n, "wrong planned count " + p.name)
    for k, group in history.items():
        require([t["state"] for t in group] == ["planned", "running", "finished"], "states " + k)
        first, run, last = group
        require(all(first[x] == run[x] == last[x] for x in
                    ("condition_id", "stage", "unit_id", "input_artifact_ids", "replicate"))
                and run["request_sha256"] == last["request_sha256"] and not last["cacheable"],
                "changed task " + k)
    return {k: g[-1] for k, g in history.items()}


def attempts(p, completed):
    grouped = defaultdict(list)
    for r in checked_rows(p, "attempts"):
        grouped[r["attempt_id"]].append(r)
    require(len(grouped) == len(completed) and
            set(grouped) == {t["selected_attempt_id"] for t in completed.values()},
            "attempt coverage " + p.name)
    for key, pair in grouped.items():
        require(re.fullmatch(r"[0-9a-f]{32}", key) and
                [x["event"] for x in pair] == ["start", "end"], "missing attempt pair " + key)
        start, end = pair
        t = completed[end["task_id"]]
        require(key == t["selected_attempt_id"] and
                all(start[x] == end[x] == t[x] for x in ("task_id", "request_sha256")) and
                all(a["attempt_no"] == 1 and a["retry_of"] is None and not a["parent_attempt_ids"]
                    for a in pair) and all(t[x] == end[x] for x in
                    ("outcome", "output_artifact_ids", "response_artifact_id")) and
                end["log_ref"] == "raw/" + key[:2] + "/" + key and not end["recovered"],
                "inconsistent attempt " + key)
    return {k: g[-1] for k, g in grouped.items()}


def artifacts(p, ends):
    indexed = defaultdict(dict)
    for r in checked_rows(p, "artifacts"):
        aid, path = r["attempt_id"], r["path"]
        a = ends[aid]
        key = r["artifact_id"]
        f = destination(ROOT, p.relative_to(ROOT).as_posix() + "/" + path)
        require(key == fingerprint([aid, path]) and path == a["log_ref"] + "/" + f.name
                and a["task_id"] == r["task_id"] and f.name not in indexed[aid]
                and f.stat().st_size == r["size"] and sha(f) == r["sha256"],
                "changed artifact " + path)
        indexed[aid][f.name] = r
    for aid, a in ends.items():
        files = indexed[aid]
        require(len(a["output_artifact_ids"]) == len(files)
                and set(a["output_artifact_ids"]) == {x["artifact_id"] for x in files.values()}
                and files["output.json"]["artifact_id"] == a["response_artifact_id"],
                "unlinked response " + aid)
    require({z.relative_to(p).as_posix() for z in (p / "raw").rglob("*") if z.is_file()} ==
            {r["path"] for group in indexed.values() for r in group.values()}, "stray raw records")
    return indexed


def check_body(folder, req, result):
    spec = req["transport"]
    info = load(folder / "wire.json")
    data = (folder / "wire.bin").read_bytes()
    require(all(info[k] == v for k, v in spec.items()) and info["wire_bytes"] == len(data)
            and info["prepared_body_sha256"] == info["wire_sha256"] == digest(data)
            and result["payload_sha256"] == info["canonical_sha256"] == fingerprint(json.loads(data)),
            "wire body or canonical payload " + folder.name)
    msg, = json.loads(data)["messages"]
    raw, = [part["image_url"]["url"] for part in msg["content"] if part["type"] == "image_url"]
    prefix, enc = raw.split(",", 1)
    require(prefix == "data:image/jpeg;base64" and
            digest(base64.b64decode(enc, validate=True)) == req["image_sha256"],
            "wire image " + folder.name)


def check_export(row, task, req, result, path):
    require(row["task_id"] == task["task_id"] and row["id"] == task["unit_id"]
            and row["condition"] == task["condition_id"] and row["outcome"] == task["outcome"]
            and row["sha256"] == req["image_sha256"] and row["source_ref"] == path
            and all(row[k] == result.get(k, []) for k in ("nodes", "edges")),
            "different graph " + task["task_id"])


def check_response(folder, result, parts):
    data = load(folder / "response.bin")
    choice, = data["choices"]
    require(parts["response.bin"]["sha256"] == result["response_sha256"]
            and result["http_status"] == 200 and result["finish_reason"] == choice["finish_reason"]
            and result["text"] == choice["message"]["content"] and result["usage"] == data["usage"],
            "raw service response " + folder.name)

def replay(package, p, count, inputs):
    token = registration(p)
    done = tasks(p, token, count)
    ends = attempts(p, done)
    files = artifacts(p, ends)
    exports = {}
    if package in EXPORTS:
        stream = list(checked_rows(p, "predictions"))
        exports = {row["task_id"]: row for row in stream}
        require(len(stream) == count and set(exports) == set(done), "export count " + p.name)
    outcomes = Counter()
    for tid, t in done.items():
        aid = t["selected_attempt_id"]
        a, parts = ends[aid], files[aid]
        d = p / a["log_ref"]
        req, out = load(d / "input.json"), load(d / "output.json")
        result = out["result"]
        require(fingerprint([token, req]) == out["request_sha256"] == a["request_sha256"]
                and all(out[x] == a[x] for x in ("duration_s", "outcome", "retryable", "error"))
                and math.isfinite(a["duration_s"]) and a["duration_s"] >= 0,
                "request or timing " + tid)
        outcome = t["outcome"]
        require(outcome == result.get("_outcome", "ok"), "outcome " + tid)
        outcomes[outcome] += 1
        image = req["image_sha256"]
        require(image in inputs, "unregistered image " + tid)
        for name in ("panel.jpg", "crop.jpg"):
            if name in parts:
                require(parts[name]["sha256"] == image, "different crop " + tid)
        if t["stage"] == "dino_query":
            require(req["model"] == "Grounding DINO Tiny" and "raw.npz" in parts
                    and result["image_sha256"] == image, "detector payload " + tid)
            response = parts["raw.npz"]["sha256"]
        else:
            check_response(d, result, parts)
            response = result["response_sha256"]
        path = parts["output.json"]["path"]
        if exports:
            check_body(d, req, result)
            check_export(exports[tid], t, req, result, path)
        yield dict(zip(COLUMNS, (package, p.name, req["model"], t["stage"], t["condition_id"],
                   t["unit_id"], tid, outcome, a["duration_s"], result.get("usage", {}).get("completion_tokens", "-"),
                   result.get("finish_reason", "-"), t["event_seq"], aid, a["request_sha256"], image,
                   response, (p / path).relative_to(ROOT).as_posix(), parts["output.json"]["sha256"]), strict=True))
    s = load(p / "summary.json")
    require(s["run_id"] == p.name and s["logical_tasks"] == s["attempts"] == s["attempt_ends"] == count
            and s["events"] == 3 * count and s["states"] == {"finished": count}
            and s["first_open"] is None and s["outcomes"] == dict(outcomes), "summary " + p.name)
    print(p.name, count, dict(outcomes), flush=True)


def collect(packages, pixels=False):
    inputs = images()
    values = []
    for package in packages:
        for folder, count in AUXILIARY[package].items():
            values.extend(replay(package, ROOT / "experiments" / folder, count, inputs))
    used = {r["image_sha256"] for r in values}
    require(len({r["attempt_id"] for r in values}) == len(values), "duplicate attempt")
    if set(packages) == set(AUXILIARY):
        require(used == inputs.keys(), "input set")
    if pixels:
        for key in sorted(used):
            source_bytes(inputs[key])
    return sorted(values, key=lambda r: (r["package"], r["run"], r["task_id"]))


def counts(data):
    group = defaultdict(list)
    keys = ("package", "run", "model", "stage", "condition")
    for r in data:
        group[tuple(r[k] for k in keys)].append(r)
    output = []
    for k, records in sorted(group.items()):
        c = Counter(r["outcome"] for r in records)
        require(set(c) <= {"ok", "invalid", "truncated"}, "unhandled outcome")
        output.append(dict(zip(keys, k), tasks=len(records), images=len({r["image_sha256"] for r in records}),
                           ok=c["ok"], invalid=c["invalid"], truncated=c["truncated"],
                           duration_s=f"{math.fsum(float(r['duration_s']) for r in records):.6f}"))
    return tsv(list(output[0]), output)


def verify(packages, pixels=False, save=False):
    values = collect(packages, pixels)
    encoded = tsv(COLUMNS, values)
    summary, detail = TABLES / "conditions.tsv", TABLES / "attempts.tsv.gz"
    if save:
        require(set(packages) == set(AUXILIARY) and pixels and not summary.exists() and not detail.exists(),
                "need all source images, all runs and new tables")
        summary.write_bytes(counts(values))
        with detail.open("xb") as out, gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0) as archive:
            archive.write(encoded)
    expected = gzip.decompress(detail.read_bytes())
    rows_all = list(csv.DictReader(io.StringIO(expected.decode()), delimiter="\t"))
    require(counts(rows_all) == summary.read_bytes() and
            tsv(COLUMNS, [r for r in rows_all if r["package"] in packages]) == encoded, "receipt mismatch")
    print(len(values), "attempts match the inventory;", len({r["image_sha256"] for r in values}), "inputs")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("packages", nargs="*", help="one or more exact archive stems, default all five")
    cli.add_argument("--pixels", action="store_true", help="also check files from the original image packages")
    cli.add_argument("--create", action="store_true", help="maintainer only, create missing receipts")
    a = cli.parse_args()
    keys = a.packages or list(AUXILIARY)
    require(set(keys) <= AUXILIARY.keys() and len(set(keys)) == len(keys), "bad package selection")
    verify(keys, a.pixels, a.create)


if __name__ == "__main__":
    main()
