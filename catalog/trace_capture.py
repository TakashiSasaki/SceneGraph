"""Rebuild the 015 dependency graph directly from hash-checked public archives.

The output keeps event pointers, not copies of model responses or pictures.
The registry and input tables are the same ones used by condition_proof.py.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re

from condition_proof import (ROOT, SRC, Package, REQ, TASKS, check, digest, ensure_link,
                             origin, roots, table)

FIXTURE = SRC / "dependencies.tsv.gz"
FIELDS = ("step", "run", "event", "task_id", "image_id", "stage", "kind", "outcome",
          "attempt", "us", "generated", "record_zip", "raw_zip", "crop_zip",
          "parents", "alias", "unavailable")


def fingerprint(obj):
    return digest(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())


def read_events(pkg, root, run, config_hash):
    path = root + "/tasks.jsonl"
    sha, size = pkg.idx[path]
    hasher, n, result = hashlib.sha256(), 0, {}
    with pkg.zip.open("sha256/" + sha) as f:
        for seq, line in enumerate(f, 1):
            hasher.update(line)
            n += len(line)
            t = json.loads(line)
            check(t["event_seq"] == seq and t["run_id"] == run and t["config_sha256"] == config_hash,
                  "journal identity " + path)
            result[t["task_id"]] = t
    check(n == size and hasher.hexdigest() == sha, path)
    return result


def sources(entries, packages):
    """Only the independent extensions share an execution scope with a prior run."""
    tasks, locations = {}, {}
    for root, pkg in entries:
        m = json.loads(pkg.read(root + "/manifest.json"))
        cfg, run = m["config"], m["run_id"]
        check(root.rsplit("/", 1)[-1] == run and fingerprint(cfg) == m["config_sha256"], root)
        if run == "test-extra-v1":
            check(cfg["source_run"] == "test-v1", root)
            source = "experiments/015/runs/test-v1/"
            base = packages["test-v1-records"]
            for file, sha in cfg["source_sha256"].items():
                check(base.idx[source + file][0] == sha, "cross-run seal " + file)
            check(json.loads(base.read(source+"manifest.json"))["config_sha256"] ==
                  cfg["source_config_sha256"], "upstream config")
        events = read_events(pkg, root, run, m["config_sha256"])
        check(not events.keys() & tasks.keys(), "ambiguous task " + root)
        tasks.update(events)
        locations[run] = root
    return tasks, locations


class Group:
    def __init__(self, packages, entries, output):
        self.out = output
        self.tasks, self.locations = sources(entries, packages)
        self.members = {}
        for p in packages.values():
            for path in p.idx:
                check(path not in self.members, path)
                self.members[path] = p
        self.seen, self.stack = {}, set()

    def read(self, path):
        return json.loads(self.members[path].read(path))

    def resolved(self, t, parents):
        run, tid = t["run_id"], t["task_id"]
        where = self.locations[run]
        if t["state"] == "upstream_failed":
            reason = t.get("reason", "")
            if isinstance(reason, list):
                self.deps(reason, parents)
            return "upstream", "", "", "", "", "", ""
        aid = t["selected_attempt_id"]
        check(re.fullmatch("[a-f0-9]{32}", aid), tid)
        if t["state"] == "reused":
            k = t["reused_from"]
            a = self.tasks[k]
            check(a["state"] == "finished" and a["run_id"] == run and a["cacheable"] and
                  all(t[f] == a[f] for f in ("request_sha256", "selected_attempt_id", "outcome",
                                             "response_artifact_id", "output_artifact_ids")), tid)
            return "reuse", k, "", "", "", "", ""
        check(t["state"] == "finished", "unsettled " + tid)
        suffix = f"raw/{aid[:2]}/{aid}/"
        prefix = where + "/" + suffix
        def package(filename):
            p = self.members.get(prefix+filename)
            return p.name if p else ""
        req = self.read(prefix+"input.json")
        out = self.read(prefix+"output.json")
        record = package("output.json")
        check(record == package("input.json") and out["outcome"] == t["outcome"] and
              t["request_sha256"] == out["request_sha256"] == fingerprint([t["config_sha256"], req]),
              "request or result " + tid)
        files = [fn for fn in ("input.json", "crop.jpg", "raw.npz", "response.bin", "output.json")
                 if package(fn)]
        ids = [fingerprint([aid, suffix + fn]) for fn in files]
        check(set(ids) == set(t["output_artifact_ids"]) and ids[-1] == t["response_artifact_id"],
              "artifacts " + run + " " + tid + " " + str(files))
        self.deps(req.get("dependencies", []), parents)
        direct = t["parent_task_ids"]
        if "tasks" in req:
            check(req["tasks"] == direct, "parent order " + tid)
        for field in ("references", "responses"):
            if field in req:
                check(req[field] == [self.tasks[k]["response_artifact_id"] for k in direct],
                      "response order " + tid)
        result = out["result"] or {}
        alias, raw, crop = "", "", package("crop.jpg")
        kind = "compute"
        if "external" in t:
            ref = t["external"]
            alias = ref["source_task"]
            p = self.tasks[alias]
            check(run == "test-extra-v1" and p["run_id"] == ref["source_run"] == "test-v1"
                  and req["external"] == ref and ref["source_attempt"] == p["selected_attempt_id"]
                  and ref["source_request"] == p["request_sha256"]
                  and ref["source_response"] == p["response_artifact_id"], "external ref " + tid)
            source = self.locations[p["run_id"]]
            a = p["selected_attempt_id"]
            parent = source + f"/raw/{a[:2]}/{a}/"
            check(self.read(parent+"input.json") == req["request"] and
                  self.read(parent+"output.json")["result"] == result, "external value " + tid)
            kind = "external"
        elif t["stage"] == "dino_query":
            kind, raw = "D", package("raw.npz")
            check(raw and self.members[prefix+"raw.npz"].idx[prefix+"raw.npz"][0] ==
                  result["raw_sha256"], "DINO " + tid)
        elif req.get("model") in ("Q", "G"):
            kind, raw = req["model"], package("response.bin")
            check(raw and self.members[prefix+"response.bin"].idx[prefix+"response.bin"][0] ==
                  result["response_sha256"], "VLM " + tid)
        check(bool(raw) == bool(package("response.bin") or package("raw.npz")), "raw ref " + tid)
        if crop:
            path = prefix+"crop.jpg"
            check(self.members[path].idx[path][0] == req.get("second_sha256", req["image_sha256"]), "crop " + tid)
        us = round(out["duration_s"] * 1_000_000)
        generated = (result.get("usage") or {}).get("completion_tokens", "") if raw else ""
        return kind, alias, us, generated, record, raw, crop

    def deps(self, refs, parents):
        for dep in refs:
            p = dep["task_id"]
            child = self.tasks[p]
            check(child.get("response_artifact_id") == dep.get("response_artifact_id", dep.get("response")),
                  "dependency " + p)
            if "outcome" in dep:
                check(dep["outcome"] == child.get("outcome", child["state"]), "status " + p)
            parents.append(p)

    def visit(self, k, image):
        t = self.tasks[k]
        check(t["unit_id"] == image, "different image " + k)
        if k in self.seen:
            return self.seen[k]
        check(k not in self.stack, "cycle " + k)
        self.stack.add(k)
        parents = list(t["parent_task_ids"])
        unavailable = t["meta"].get("unavailable", [])
        kind, alias, us, generated, record, raw, crop = self.resolved(t, parents)
        prev = " ".join(str(self.visit(p, image)) for p in dict.fromkeys(parents))
        ref = self.visit(alias, image) if alias else ""
        # Keep non-selected dependencies separately. Do not include their calls in the estimate.
        self.stack.remove(k)
        seq = self.seen[k] = len(self.out) + 1
        self.out.append((seq, t["run_id"], t["event_seq"], k, image, t["stage"], kind,
                         t.get("outcome", t["state"]), t.get("selected_attempt_id", ""),
                         us, generated, record, raw, crop, prev, ref, " ".join(unavailable)))
        return seq


def rebuild(directory):
    registrations = roots(table((SRC/"archive_registrations.tsv").read_bytes()))
    definitions = {x["key"]:x["command"] for x in table((ROOT/REQ).read_bytes())}
    selections = defaultdict(lambda: defaultdict(list))
    for x in table((ROOT/TASKS).read_bytes()):
        root, name = origin(x, definitions[x["key"]], registrations)
        if name != "-":
            selections[name][root].append(x)
    sources = json.loads((ROOT/"reproduce/assets.json").read_bytes())["files"]
    selections["test-v1-records"].update(selections.pop("test-extra-v1-records"))
    steps = []
    for name in sorted(selections):
        with ExitStack() as ctx:
            packs = {}
            names = [name] + (["test-extra-v1-records"] if name == "test-v1-records" else [])
            for base in names:
                related = [base]
                if base.endswith("-records"):
                    related += [base[:-8]+ext for ext in ("-raw", "-crops")]
                for k in related:
                    pkg = packs[k] = Package(directory, k, sources)
                    ctx.callback(pkg.zip.close)
            for root, rows in sorted(selections[name].items()):
                if root.endswith("/test-extra-v1"):
                    continue
                scope = [(root, packs[name])]
                if name == "test-v1-records":
                    ext = "experiments/015/runs/test-extra-v1"
                    scope.append((ext, packs["test-extra-v1-records"]))
                    rows += selections[name][ext]
                g = Group(packs, scope, steps)
                for x in rows:
                    task = x["task_id"]
                    if x["event"]:
                        ensure_link(x, g.tasks[task])
                        g.visit(task, x["image_id"])
                    else:
                        check(task.startswith("BLANK-D00-*/"), "report " + task)
                        for i in range(10):
                            g.visit(task.replace("*", str(i)), x["image_id"])
                print(root, len(g.seen), "steps", flush=True)
                del g
    print(len(steps), Counter(x[6] for x in steps), flush=True)
    stream = io.StringIO()
    w = csv.writer(stream, delimiter="\t", lineterminator="\n")
    w.writerow(FIELDS)
    w.writerows(steps)
    return stream.getvalue().encode("utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    a = parser.parse_args()
    data = rebuild(a.archives)
    if a.write:
        with FIXTURE.open("wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as z:
            z.write(data)
    check(gzip.decompress(FIXTURE.read_bytes()) == data, "changed 015 dependency graph")


if __name__ == "__main__":
    main()
