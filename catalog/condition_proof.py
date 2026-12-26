"""Verify the 015 per-image mappings from selected *published* ZIP members only."""
import argparse
from collections import defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(__file__).resolve().parent / "src"
FOLDER = "experiments/015/replication/reports/checked-v3/"
STATUS = FOLDER + "status.tsv"
TASKS = FOLDER + "image_tasks.tsv"
REQ = "experiments/015/coverage_plan/requirements.tsv"
FIXTURE = SRC / "selected_outputs.tsv.gz"
PROOF_FIELDS = ("attempt", "package", "raw_package", "stage", "payload", "duration_s",
                "finish_reason", "completion_tokens", "nodes", "edges", "output_sha256")
DIAGNOSTICS = {"blank": "blank-v1", "gold": "gold-dev40-v1", "legacy": "dog-horse-v1"}


def check(ok, label):
    if not ok:
        raise ValueError(label)


def table(blob):
    return list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig")), delimiter="\t"))


def by_attempt(links):
    seen = {}
    for x in links:
        if x["attempt"]:
            key = x["attempt"]
            vals = (x["image_id"], x["task_id"], x["outcome"], x["event"])
            check(len(key) == 32 and key == x["first_attempt"] and x["first_outcome"] == x["outcome"]
                  and not x["reused_from"] and seen.setdefault(key, vals) == vals, "trial identity " + key)
        else:
            check(x["status"] in ("not_selected", "upstream_failed") or
                  (x["key"].startswith("blank/BLANK-D00-0.") and x["task_id"].startswith("BLANK-D00-*/")),
                  "unexplained missing attempt " + x["key"])
    return seen


def roots(registrations):
    index = {}
    for r in registrations:
        path = r["root"]
        if not path.startswith("experiments/015/"):
            continue
        if "/conditions/" in path:
            run, label = path.split("/conditions/")
            alias = (Path(run).name, label.partition("-")[2])
        else:
            alias = (Path(path).name, "")
        check(alias not in index, "ambiguous source " + path)
        index[alias] = (path, r["packages"])
    return index


def origin(x, command, index):
    phase, condition = x["key"].split("/", 1)
    if x["status"] == "not_selected":
        return "-", "-"
    if phase in DIAGNOSTICS:
        return index[(DIAGNOSTICS[phase], "")]
    if phase in ("time8", "time_test"):
        name = "budget-dev8-v1" if phase == "time8" else "budget-test-v1"
        return index[(name, condition)]
    name = "test-extra-v1" if command == "test-extra" else phase + "-v1"
    return index[(name, "")]


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Package:
    def __init__(self, folder, name, specs):
        self.name = name
        path = folder / (name + ".zip")
        spec = specs[name]
        with path.open("rb") as f:
            check(path.stat().st_size == spec["bytes"] and
                  hashlib.file_digest(f, "sha256").hexdigest() == spec["sha256"], path)
        self.zip = ZipFile(path)
        self.idx = {k: (sha, size) for k, sha, size in json.loads(self.zip.read("index.json"))}
        check(len(self.idx) == spec["files"], name)

    def read(self, key):
        sha, size = self.idx[key]
        b = self.zip.read("sha256/" + sha)
        check(len(b) == size and digest(b) == sha, "bad member " + key)
        return b

    def events(self, root, refs):
        """One streaming pass. Do not decode unrelated pair-level records."""
        sha, size = self.idx[root + "/tasks.jsonl"]
        hasher = hashlib.sha256()
        n = 0
        matched = {}
        with self.zip.open("sha256/" + sha) as f:
            for seq, line in enumerate(f, 1):
                n += len(line)
                hasher.update(line)
                if seq not in refs:
                    continue
                row = json.loads(line)
                check(row["event_seq"] == seq, "event order " + root)
                matched[seq] = row
        check(hasher.hexdigest() == sha and n == size and matched.keys() == refs.keys(),
              "journal hash or missing event " + root)
        return matched


def ensure_link(x, event):
    state = "finished" if x["attempt"] else "upstream_failed"
    check(event["state"] == state and event["task_id"] == x["task_id"] and
          event["unit_id"] == x["image_id"] and str(event["event_seq"]) == x["event"]
          and event.get("selected_attempt_id", "") == x["attempt"] and
          (not x["attempt"] or event["outcome"] == x["outcome"]), "unmatched event " + x["key"])


def response_record(root, event, packages):
    aid = event["selected_attempt_id"]
    check(re.fullmatch(r"[0-9a-f]{32}", aid), "attempt " + aid)
    prefix = root + "/raw/" + aid[:2] + "/" + aid + "/"
    path = prefix + "output.json"
    record, = [p for p in packages if path in p.idx]
    out = json.loads(record.read(path))
    req = json.loads(record.read(prefix+"input.json"))
    h = digest(json.dumps([event["config_sha256"], req], sort_keys=True, ensure_ascii=False,
                          separators=(",", ":")).encode())
    check(out["outcome"] == event["outcome"] and
          h == out["request_sha256"] == event["request_sha256"], "wrong response " + aid)
    result = out["result"]
    raw = [(p, name) for p in packages for name in ("response.bin", "raw.npz") if prefix+name in p.idx]
    check(len(raw) <= 1, "multiple payloads " + aid)
    source, ext = "-", "-"
    if raw:
        pack, ext = raw[0]
        source = pack.name
        body = pack.read(prefix+ext)
        if ext == "response.bin":
            check(digest(body) == result["response_sha256"], "raw response " + aid)
    def length(k):
        return str(len(result[k])) if isinstance(result.get(k), list) else "-"
    return (aid, record.name, source, event["stage"], ext, str(out["duration_s"]),
            str(result.get("finish_reason") or "-"), str((result.get("usage") or {}).get("completion_tokens", "-")),
            length("nodes"), length("edges"), record.idx[path][0])


def rebuild(directory, candidates, methods, registry, specs):
    by_attempt(candidates)
    selection = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for x in candidates:
        if x["event"]:
            root, name = origin(x, methods[x["key"]]["command"], registry)
            selection[name][root][int(x["event"])].append(x)
    records = {}
    for name, batches in sorted(selection.items()):
        names = [name]
        if name.endswith("-records"):
            names.append(name.removesuffix("-records") + "-raw")
        packages = []
        begin = len(records)
        try:
            for k in names:
                packages.append(Package(directory, k, specs))
            for root, wanted in batches.items():
                found = packages[0].events(root, wanted)
                for seq, links in wanted.items():
                    for x in links:
                        ensure_link(x, found[seq])
                    if links[0]["attempt"]:
                        r = response_record(root, found[seq], packages)
                        check(r[0] not in records, "attempt has two events " + r[0])
                        records[r[0]] = r
        finally:
            for package in packages:
                package.zip.close()
        print(name, len(records)-begin, "verified output records", flush=True)
    stream = io.StringIO()
    w = csv.writer(stream, delimiter="\t", lineterminator="\n")
    w.writerow(PROOF_FIELDS)
    w.writerows(records[k] for k in sorted(records))
    return stream.getvalue().encode("utf8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archives", type=Path, required=True, help="cache holding the ZIPs named in conditions.md")
    cli.add_argument("--write", action="store_true", help="maintainer only, refresh after a source change")
    a = cli.parse_args()
    candidates = table((ROOT/TASKS).read_bytes())
    methods = {x["key"]: x for x in table((ROOT/REQ).read_bytes())}
    registry = roots(table((SRC/"archive_registrations.tsv").read_bytes()))
    specs = json.loads((ROOT/"reproduce/assets.json").read_bytes())["files"]
    data = rebuild(a.archives, candidates, methods, registry, specs)
    check(len(data.splitlines()) == 16097, "review new inventory size")
    if a.write:
        with FIXTURE.open("wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as z:
            z.write(data)
    check(gzip.decompress(FIXTURE.read_bytes()) == data, "different proof")
    print(len(candidates), "condition-image rows checked")


if __name__ == "__main__":
    main()
