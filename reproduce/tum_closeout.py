"""Check the final TUM run offline, or restore its recorded files without running inference."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

from tum_direct import verify_interval

ROOT = Path(__file__).resolve().parents[1]
TUM = ROOT / "reproduce/inventory/direct-replies/tum"
CLOSED = TUM / "closed"
QUEUE = ROOT / ".local/scenegraph-jobs/development-01"
RUN = "tum-k2-v1"
LOCAL = ROOT / "experiments/016/runs" / RUN
ZIP = "k2-detector-tum"
PREFIX = ".local/k2-detectors-016/runs/tum-k2-v1/"
LOG = "471-96b2810dff.log"
FIXED = ("manifest.json", "summary.json", "recipe/recognition.py")
JOURNALS = "sources conditions model checks gpu tasks attempts artifacts predictions".split()
OLD = {"D", "R2-D", "R2-geo", "R2-cap12", "R2-low"}
DIRECT = {"R0-Q", "R0-G", "R1-Q", "R1-G"}
REVIEW = {stem + "-" + m for stem in ("R3", "R4", "R6-noD", "R6-withD") for m in "QG"}
SERVER = ("start.json", "props.json", "ready.json", "stop.json", "server.log")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def packed(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stamp(s):
    value = datetime.fromisoformat(s)
    check(value.utcoffset() is not None, "timestamp lacks timezone")
    return value


def tsv(path):
    with path.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f, delimiter="\t")


def table(rows):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue().encode()


def unique(rows, key):
    found = {}
    for row in rows:
        k = row[key]
        check(k not in found, f"duplicate {key} {k}")
        found[k] = row
    return found


def jsonrows(data):
    return (json.loads(line) for line in io.BytesIO(data))


def group(key):
    return key.split("/", 1)[0]


def write_once(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)


def required_path(base, name):
    # Relative file names only. Do not trust paths copied out of a journal or a ZIP.
    check(all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", part)
              and part[-1] != "." and not Path(part).is_reserved()
              for part in name.split("/")), f"unsafe path {name}")
    path = base / name
    check(path.resolve().is_relative_to(base.resolve()), "outside destination")
    return path


class Bundle:
    def __init__(self, folder, capture=False, local=None, restore=None):
        self.folder, self.capture, self.local, self.restore = folder, capture, local, restore
        self.inventory = []
        self.seen = set()

    def generated(self, name, data):
        path = required_path(self.folder, name)
        if self.capture and not path.exists():
            write_once(path, data)
        check(path.read_bytes().replace(b"\r\n", b"\n") == data, f"table differs {name}")

    def block(self, name, produce):
        path = required_path(self.folder, name + ".gz")
        if self.capture and not path.exists():
            buf = io.BytesIO()
            with gzip.GzipFile(filename="", mode="wb", mtime=0, compresslevel=6, fileobj=buf) as f:
                f.write(produce())
            write_once(path, buf.getvalue())
        data = gzip.decompress(path.read_bytes())
        self.inventory.append(dict(path=name, bytes=len(data), sha256=sha(data)))
        return data

    def record(self, name, data):
        check(name not in self.seen, f"duplicate file {name}")
        self.seen.add(name)
        if self.local:
            check(required_path(self.local, name).read_bytes() == data, f"local mismatch {name}")
        if self.restore:
            write_once(required_path(self.restore, name), data)

    def source(self, name):
        data = self.block(name, lambda: required_path(self.local, name).read_bytes())
        self.record(name, data)
        return data

    def rows(self, name):
        for r in jsonrows(self.source(name + ".jsonl")):
            check(r["run_id"] == RUN and r["schema_version"] == 1, "foreign row " + name)
            yield r

    def finished(self):
        self.generated("files.tsv", table(sorted(self.inventory, key=lambda x: x["path"])))
        saved = {p.relative_to(self.folder).as_posix() for p in self.folder.rglob("*.gz")}
        check(saved == {r["path"] + ".gz" for r in self.inventory}, "extra or missing archive file")


def capture_dispatch():
    check((QUEUE / "pause").is_file(), "no pause flag")
    logs = (QUEUE / "events.jsonl").read_bytes().splitlines(keepends=True)
    first = next(i for i, v in enumerate(logs) if json.loads(v).get("log") == LOG)
    tail = b"".join(logs[first:])
    text = (QUEUE / LOG).read_bytes()
    return packed(dict(events=tail.decode(), log=text.decode(), log_name=LOG,
                       events_sha256=sha(tail), log_sha256=sha(text))) + b"\n"


def dispatch(data):
    doc = json.loads(data)
    for key in ("events", "log"):
        check(sha(doc[key].encode()) == doc[key + "_sha256"], "different " + key)
    events = [json.loads(x) for x in doc["events"].splitlines()]
    check([r["event"] for r in events] == ["start", "error", "start", "done", "paused"],
          "TUM job has not completed and paused")
    queue = list(tsv(ROOT / "catalog/queue.tsv"))
    for i, r in enumerate(events):
        row = queue[471 + int(i == 4)]
        check(r["key"] == row["dispatch_sha256"] == sha(packed([r["job"], row["script_sha256"]]))
              and " ".join(r["job"]) == row["command"], "wrong dispatch key or command")
        if i != 4:
            check(r["log"] == doc["log_name"] == LOG, "wrong log")
        if i:
            check(stamp(r["utc"]) >= stamp(events[i - 1]["utc"]), "backwards queue time")
    a, b, c, d, e = events
    check(a["pid"] == b["pid"] and c["pid"] == d["pid"] == e["pid"] and
          b["exit"] != 0 and d["exit"] == 0, "exit or dispatcher mismatch")
    return events


def check_sources(bundle):
    raw = bundle.source("manifest.json")
    journal, = [r for r in tsv(ROOT / "catalog/journals.tsv")
                if r["name"] == RUN and r["source"] == ZIP and r["selected"] == "1"]
    check(sha(raw) == journal["registration_sha256"], "registration changed since detector ZIP")
    manifest = json.loads(raw)
    cfg = manifest["config"]
    check(manifest["run_id"] == RUN and manifest["config_sha256"] == sha(packed(cfg)), "configuration")
    check(sha(bundle.source("recipe/recognition.py")) == cfg["code"]["recognition.py"], "script")
    src = unique(bundle.rows("sources"), "id")
    cond = [r["condition"] for r in bundle.rows("conditions")]
    check(cond == cfg["conditions"] and set(cond) == (OLD - {"D"}) | DIRECT | REVIEW, "conditions")
    check([dict(s, run_id=RUN, schema_version=1) for s in cfg["sources"]] == list(src.values())
          and len(src) == 1185 and len({s["clip_id"] for s in src.values()}) == 6, "source frames")
    model, = bundle.rows("model")
    check(model["model"] and model["environment"], "detector environment")
    return src, manifest["config_sha256"]


def transitions(bundle, src, config):
    states = {}
    n = 0
    for n, t in enumerate(bundle.rows("tasks"), 1):
        k, state, image = t["task_id"], t["state"], t["unit_id"]
        before = states.get(k, {}).get("state")
        check((before, state) in {(None, "planned"), ("planned", "running"),
                                  ("running", "finished"), ("planned", "upstream_failed")}, "transition " + k)
        check(n == t["event_seq"] and t["config_sha256"] == config and k.split("/")[1] == image
              and src[image]["sha256"] in t["input_artifact_ids"], "task provenance " + k)
        states[k] = t
    expected = ({f"{method}/{frame}" for frame in src for method in (OLD - {"D"}) | DIRECT | REVIEW}
                | {f"D/{frame}/{i}" for i in range(5) for frame in src})
    check(states.keys() == expected, "missing logical tasks")
    summary = json.loads(bundle.source("summary.json"))
    counts = Counter(t["state"] for t in states.values())
    outcomes = Counter(t.get("outcome", "pending") for t in states.values())
    check(set(counts) == {"finished", "upstream_failed"} and counts == summary["states"]
          and outcomes == summary["outcomes"] and summary["first_open"] is None
          and n == summary["events"] and len(states) == summary["logical_tasks"]
          and summary["attempts"] == summary["attempt_ends"] == counts["finished"],
          "unfinished or stale summary")
    eligibility = {r["condition"]: int(r["eligible"])
                   for r in tsv(TUM / "paired/through-6/eligibility.tsv") if r["clip"] == "all"}
    actual = Counter(group(k) for k, t in states.items() if group(k) in REVIEW and t["state"] == "finished")
    check(eligibility == actual, "sent count differs from recorded eligibility")
    return states


def checked_attempts(bundle, states):
    clock = unique(tsv(bundle.folder / "clock-steps.tsv"), "attempt")
    pending = {(aid,): entry for aid, entry in clock.items()}
    starts, ends = {}, {}
    for a in bundle.rows("attempts"):
        event, k = a["event"], a["task_id"]
        t = states[k]
        check(event in ("start", "end") and a["attempt_no"] == 1 and not a["retry_of"]
              and a["attempt_id"] == t["selected_attempt_id"]
              and a["request_sha256"] == t["request_sha256"]
              and a["parent_attempt_ids"] == [states[p]["selected_attempt_id"] for p in t["parent_task_ids"]],
              "attempt identity " + k)
        if event == "start":
            check(k not in starts, "duplicate start " + k)
            starts[k] = a["utc"]
        else:
            check(k in starts and k not in ends
                  and 0 <= a["duration_s"] < 86400 and not a["recovered"]
                  and all(t[z] == a[z] for z in ("outcome", "output_artifact_ids", "response_artifact_id")),
                  "unpaired end " + k)
            # UTC can move backwards during a call. Check only the documented steps and
            # keep the original perf_counter duration even when UTC is out of order.
            verify_interval(pending, k, a["attempt_id"], starts[k], a["utc"], a["duration_s"])
            pending.pop((a["attempt_id"],), None)
            ends[k] = a
    check(not pending, "clock step without a trial")
    check(starts.keys() == ends.keys() == {k for k, t in states.items() if t["state"] == "finished"}
          and len({r["attempt_id"] for r in ends.values()}) == len(ends), "missing or duplicate attempts")
    return starts, ends


def check_artifacts(bundle, ends):
    files = {}
    for a in bundle.rows("artifacts"):
        k = a["task_id"]
        e = ends[k]
        aid = e["attempt_id"]
        ext = {"request": "input.json", "response": "output.json",
               "raw": "raw.npz" if group(k) == "D" else "response.bin"}[a["kind"]]
        name = f"raw/{aid[:2]}/{aid}/{ext}"
        check(a["path"] == name and a["attempt_id"] == aid and name not in files
              and a["artifact_id"] == sha(packed([aid, name])), "artifact identity " + name)
        files[name] = a
    for k, end in ends.items():
        ids = end["output_artifact_ids"]
        expected = ["input.json"]
        if group(k) == "D":
            expected.append("raw.npz")
        elif group(k) not in OLD:
            expected.append("response.bin")
        expected.append("output.json")
        check(ids == [files[end["log_ref"] + "/" + s]["artifact_id"] for s in expected]
              and files[end["log_ref"] + "/output.json"]["task_id"] == k
              and ids[-1] == end["response_artifact_id"], "artifact links " + k)
    check(sum(len(e["output_artifact_ids"]) for e in ends.values()) == len(files), "orphan artifact")
    return files


def predictions(bundle, states, src, ends):
    found = set()
    summaries = {}
    for p in bundle.rows("predictions"):
        k = p["task_id"]
        t = states[k]
        done = k in ends
        check(k not in found and k == p["condition"] + "/" + p["id"] and
              all(p[x] == src[t["unit_id"]][x] for x in ("id", "frame_id", "sha256", "t_ms", "clip_id"))
              and p["outcome"] == (t["outcome"] if done else "upstream_failed")
              and p["source_ref"] == (ends[k]["log_ref"] + "/output.json" if done else None),
              "prediction provenance " + k)
        found.add(k)
        if not done:
            check(not (p["nodes"] or p["edges"] or p["text"]), "invented upstream output " + k)
        if group(k) not in OLD:
            summaries[k] = (len(p["nodes"]), len(p["edges"]))
    check(found == {k for k in states if group(k) != "D"}, "prediction coverage")
    return summaries


def raw_file(bundle, files, name, data):
    record = files[name]
    check(record["size"] == len(data) and record["sha256"] == sha(data), "artifact bytes " + name)
    bundle.record(name, data)


def collect_outputs(ends, source, model):
    # Preserve the runner's parsed output, including timings and parser-dependent fields.
    data = io.BytesIO()
    for k in sorted(ends):
        if group(k).endswith("-" + model) and group(k) not in OLD:
            e = ends[k]
            saved = required_path(source, e["log_ref"] + "/output.json").read_bytes()
            check(packed(json.loads(saved)) + b"\n" == saved, "noncanonical output " + k)
            data.write(b"[" + packed(e["attempt_id"]) + b"," + saved[:-1] + b"]\n")
    return data.getvalue()


def check_timing(r, timer, start, end, config):
    k = r["task"]
    check(r["attempt"] == timer["attempt"] == end["attempt_id"] and
          timer["start"] == start and timer["end"] == end["utc"] and timer["config"] == config and
          timer["request"] == end["request_sha256"] and float(timer["seconds"]) == end["duration_s"]
          and float(r["seconds"]) == round(end["duration_s"], 6) and r["outcome"] == end["outcome"],
          "published timing " + k)


def check_vlm(bundle, src, states, starts, ends, files, summaries, config):
    calls = set()
    servers = defaultdict(set)
    for model in "QG":
        data = bundle.block("outputs-" + model + ".jsonl", lambda: collect_outputs(ends, bundle.local, model))
        outputs = {}
        for aid, raw in jsonrows(data):
            check(aid not in outputs, "duplicate output " + aid)
            outputs[aid] = raw
        for group_dir, methods in (("", DIRECT), ("rechecks", REVIEW)):
            for clip in sorted({s["clip_id"] for s in src.values()}):
                path = TUM / group_dir / model / clip
                rows = unique(tsv(path / "tasks.tsv"), "task")
                expected = {method + "/" + image for image, s in src.items() if s["clip_id"] == clip
                            for method in methods if method.endswith("-" + model)}
                check(expected == rows.keys(), "incomplete clip " + str(path))
                times = unique(tsv(path / "timing.tsv"), "task")
                replies = unique(jsonrows(gzip.decompress((path / "responses.jsonl.gz").read_bytes())), "task")
                check(replies.keys() == times.keys() == (expected & ends.keys()), "reply count " + str(path))
                for k, r in rows.items():
                    check(r["run"] == RUN and r["condition"] == group(k) and r["state"] == states[k]["state"],
                          "clip task " + k)
                    if k not in ends:
                        check(not any(r[j] for j in ("attempt", "response", "seconds", "outcome")),
                              "unattempted task with output " + k)
                        continue
                    end, response = ends[k], replies[k]
                    check_timing(r, times[k], starts[k], end, config)
                    check(response["run"] == RUN and response["attempt"] == end["attempt_id"]
                          and sha(packed([config, response["request"]])) == end["request_sha256"],
                          "request identity " + k)
                    output = outputs.pop(end["attempt_id"])
                    result = output["result"]
                    check(all(output[i] == end[i] for i in
                              ("duration_s", "request_sha256", "outcome", "error", "retryable"))
                          and result["server"] == r["server"] and result["payload_sha256"] == response["payload"]
                          and result["response_sha256"] == r["response"] == sha(response["raw"].encode()),
                          "parsed output " + k)
                    check((int(r["nodes"] or 0), int(r["edges"] or 0)) == summaries[k], "graph sizes " + k)
                    for name, raw in (("input.json", packed(response["request"]) + b"\n"),
                                      ("response.bin", response["raw"].encode()),
                                      ("output.json", packed(output) + b"\n")):
                        raw_file(bundle, files, end["log_ref"] + "/" + name, raw)
                    calls.add(k)
                    servers[("verify" if group_dir else "") + model].add((r["server"], float(r["ready_s"])))
        check(not outputs, "orphan outputs")
    check(calls == {k for k in ends if group(k) not in OLD}, "missing VLM calls")
    return servers


def old_zip(folder, bundle, files):
    """Read the original detector outputs only once. No path is extracted directly from ZIP."""
    path = folder / (ZIP + ".zip")
    entry, = [r for r in tsv(ROOT / "catalog/packages.tsv") if r["package"] == ZIP]
    with path.open("rb") as f:
        check(hashlib.file_digest(f, "sha256").hexdigest() == entry["sha256"], "different detector ZIP")
    with ZipFile(path) as z:
        saved = {name[len(PREFIX):]: (digest, size) for name, digest, size in json.loads(z.read("index.json"))
                 if name.startswith(PREFIX)}
        metadata = set(FIXED) | {s + ".jsonl" for s in JOURNALS}
        detector = {name for name, info in files.items() if group(info["task_id"]) in OLD}
        check(saved.keys() == detector | metadata, "ZIP coverage")
        for name, (digest, size) in saved.items():
            raw = z.read("sha256/" + digest)
            check(sha(raw) == digest and len(raw) == size, "damaged detector file " + name)
            if name in detector:
                raw_file(bundle, files, name, raw)
                continue
            current = gzip.decompress((bundle.folder / (name + ".gz")).read_bytes())
            if name == "predictions.jsonl":
                before = unique(jsonrows(raw), "task_id")
                after = unique((r for r in jsonrows(current) if r["condition"] in OLD), "task_id")
                check(before == after and len(after) == 4740, "changed earlier predictions")
            elif name == "summary.json":
                old = json.loads(raw)
                check(old["attempt_ends"] == old["attempts"] == 10665 and old["run_id"] == RUN,
                      "unexpected earlier snapshot")
            else:
                check(current.startswith(raw), "different detector prefix " + name)
    print("ZIP", len(detector), "detector artifacts,", len(metadata), "earlier records")


def runtime(bundle, servers, events, starts, ends):
    stages = list(bundle.rows("checks"))
    sequence = ["prepare", "D", "Q", "G", "Q", "G", "verifyQ", "verifyG"]
    check(len(stages) == len(sequence) * 2, "wrong number of stage records")
    gpu = defaultdict(list)
    for g in bundle.rows("gpu"):
        check(g["fields"] == ["MiB", "percent", "C"], "unexpected GPU unit")
        _, value, _ = map(int, g["values"].split(","))
        check(0 <= value <= 100, "GPU utilization range")
        gpu[g["stage"]].append((g["utc"], value))
    entries = []
    covered = set()
    for i, stage in enumerate(sequence):
        a, b = stages[2*i:2*i+2]
        check(a["stage"] == b["stage"] == stage and a["event"] == "start"
              and b["event"] == ("error" if i == 3 else "end"), "stage order")
        if i == 3:
            check(b["message"] == "insufficient free space", "unexpected interruption")
        start, end = stamp(a["utc"]), stamp(b["utc"])
        if i >= 2:
            begin = 0 if i < 4 else 2
            check(stamp(events[begin]["utc"]) <= start <= end <= stamp(events[begin+1]["utc"]),
                  "stage outside dispatch " + stage)
        trials = [k for k in starts if a["utc"] <= starts[k] <= b["utc"]]
        check(not covered.intersection(trials), "overlapping stages")
        for k in trials:
            m = group(k)
            expected = "D" if m in OLD else ("" if m in DIRECT else "verify") + m[-1]
            check(stage == expected and stamp(ends[k]["utc"]) <= end, "call outside stage " + k)
        covered.update(trials)
        values = [v for t, v in gpu[stage] if a["utc"] <= t <= b["utc"]]
        name = ready_s = ""
        if i in (2, 5, 6, 7):
            (name, seconds), = servers[stage]
            check(re.fullmatch(stage[-1] + r"-[a-f0-9]{12}", name), "server ID")
            files = {filename: bundle.source("servers/" + name + "/" + filename) for filename in SERVER}
            cmd, ready, stop = (json.loads(files[k + ".json"]) for k in ("start", "ready", "stop"))
            ready_s = ready["seconds"]
            check(round(ready_s, 6) == seconds and
                  start <= stamp(cmd["utc"]) <= stamp(ready["utc"]) <= stamp(stop["utc"]) <= end,
                  "server lifetime " + stage)
        entries.append(dict(stage=stage, status=b["event"], start=a["utc"], end=b["utc"],
                            elapsed_s=f"{(end-start).total_seconds():.6f}", attempts=len(trials),
                            server=name, ready_s=ready_s, gpu_samples=len(values),
                            gpu_mean_percent=f"{sum(values)/len(values):.3f}" if values else "",
                            message=b.get("message", "-")))
    check(covered == starts.keys(), "calls outside checks")
    bundle.generated("stages.tsv", table(entries))


def report(bundle, states, ends):
    rows = []
    for method in sorted(OLD | DIRECT | REVIEW):
        keys = [k for k in states if group(k) == method]
        trials = [ends[k] for k in keys if k in ends]
        values = Counter(t["outcome"] for t in trials)
        check(values.keys() <= {"ok", "invalid", "truncated"}, "unexpected outcome " + method)
        rows.append(dict(method=method, origin=ZIP if method in OLD else "git-tum-472",
                         planned=len(keys), upstream_failed=len(keys) - len(trials),
                         attempts=len(trials), ok=values["ok"], invalid=values["invalid"],
                         truncated=values["truncated"],
                         attempt_us=sum(round(t["duration_s"]*1_000_000) for t in trials)))
    bundle.generated("counts.tsv", table(rows))
    print("tasks", len(states), "attempts", len(ends), "upstream_failed", len(states)-len(ends),
          "attempt_us", sum(r["attempt_us"] for r in rows))


def run(bundle, archives=None):
    data = bundle.block("dispatch.json", capture_dispatch)
    events = dispatch(data)
    if bundle.capture:
        check(data == capture_dispatch(), "changed dispatch")
    src, config = check_sources(bundle)
    states = transitions(bundle, src, config)
    starts, ends = checked_attempts(bundle, states)
    files = check_artifacts(bundle, ends)
    summaries = predictions(bundle, states, src, ends)
    servers = check_vlm(bundle, src, states, starts, ends, files, summaries, config)
    runtime(bundle, servers, events, starts, ends)
    report(bundle, states, ends)
    bundle.finished()
    if archives:
        old_zip(archives, bundle, files)
        check(files.keys() <= bundle.seen, "missing artifacts")
    print("raw files checked", len(files.keys() & bundle.seen), "of", len(files),
          "run files", len(bundle.seen), "including metadata")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives", type=Path, help="directory containing k2-detector-tum.zip")
    p.add_argument("--local", action="store_true", help="also compare with original workstation files")
    p.add_argument("--restore", type=Path, help="new empty destination for the recorded run")
    p.add_argument("--capture", action="store_true", help="maintainer only, after the dispatch has stopped")
    opts = p.parse_args()
    if opts.capture and not (opts.local and opts.archives):
        p.error("--capture requires --local --archives DIR")
    if opts.restore:
        if opts.capture or not opts.archives or opts.restore.exists():
            p.error("--restore needs --archives DIR, a new directory and no --capture")
        opts.restore.mkdir(parents=True, exist_ok=False)
    run(Bundle(CLOSED, opts.capture, LOCAL if opts.local else None, opts.restore), opts.archives)


if __name__ == "__main__":
    main()
