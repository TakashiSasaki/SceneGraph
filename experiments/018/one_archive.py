"""Capture a completed direct R1 partition and verify the native ZIP on a CPU."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import io
import json
from pathlib import Path
import re
import zipfile

from archives import file_sha, valid_name
from capture import HERE, RECORDS, ROOT, WORK, packed, put, read, require, sha
from direct import pack
import frame_jobs
import pc_archive as pc
from stage_archive import private_check, timing


# SHA-256 of recognition.graph_request(model, b"") using the registered R1 prompts.
REQUEST = {"Q": "959bd9c33dd86e58b896ec6970663947b09ee351cbdad10a0d9ee78c31009dfa",
           "G": "3d954bb075363a9202895248312b5c3c4112c08f260148af631fa095731bc24d"}
FIXED = {"manifest.json", "summary.json"} | {s + ".jsonl" for s in
         "attempts tasks sources gpu checks artifacts predictions".split()}


def scripts():
    exp = frame_jobs.EXP
    names = [exp / name for name in ("frame_one/run_one.py", "frame_one/split.py", "recognition.py", "frames.py",
                                      "frame_inputs/replay_inputs.py", "frame_inputs/scan_inputs.py",
                                      "frame_inputs/frame_catalog.py")]
    names += [exp.parent / "015" / name for name in ("vision.py", "sg_log.py", "run_core.py")]
    return {p.name: file_sha(p) for p in names}


def index():
    return {int(r["direct"]): r for r in frame_jobs.tsv(frame_jobs.INDEX) if int(r["direct"]) > 482}


def dispatch(q, n, raw):
    """The PC dispatcher can run several partitions in the same process."""
    events = list(map(json.loads, raw.splitlines()))
    require(len(events) >= 3 and len(events) % 2 == 1, "unfinished dispatch")
    last = events.pop()
    cmds = []
    selected = []
    prev = None
    for pos, (a, b) in enumerate(zip(events[::2], events[1::2], strict=True)):
        cmd = a["job"]
        key = a["key"]
        require((a["event"], b["event"]) == ("start", "done") and a["pid"] == b["pid"] == last["pid"]
                and b["job"] == cmd and b["key"] == key and b["exit"] == 0
                and b["log"] == a["log"] == f"{pos:03d}-{key[:10]}.log"
                and (not prev or prev <= pc.utc(a["utc"])) and pc.utc(a["utc"]) < pc.utc(b["utc"]),
                "unconfirmed step")
        prev = pc.utc(b["utc"])
        cmds.append(cmd)
        if cmd == q[n]["command"].split():
            require(key == q[n]["dispatch_sha256"] == sha(pack([cmd, q[n]["script_sha256"]]))
                    and file_sha(ROOT / q[n]["script"]) == q[n]["script_sha256"], "changed dispatch")
            selected.append(dict(number=n, log=a["log"], start=a["utc"], end=b["utc"],
                                 seconds=(prev - pc.utc(a["utc"])).total_seconds()))
    require(len(selected) == 1 and last["event"] == "drained" and last["n"] == len(cmds)
            and last["key"] == sha(pack(cmds)) and prev <= pc.utc(last["utc"]), "wrong dispatch ending")
    return selected[0]


def manifest(raw, row):
    m = json.loads(raw)
    c = m["config"]
    ds, clip, part, model = (row[x] for x in ("dataset", "clip", "part", "model"))
    run = f"fo-v1-{ds}-{clip}-{part}-{model}"
    reg = read(frame_jobs.REG / "summary.json")
    require(m["program"] == "frame_one" and m["split"] == "development" and m["run_id"] == run
            and row["direct_run"] == "frame_one/runs/" + run and m["config_sha256"] == sha(pack(c))
            and (c["dataset"], c["clip"], c["block"], c["model"]) == (ds, clip, part, model)
            and c["conditions"] == ["R1-" + model] and c["cacheable"] is False
            and c["catalog"] == reg["input_lock"] and c["schedules"] == reg["matrix_sha256"]
            and c["code"]["split.py"] == reg["split_sha256"] and c["code"] == scripts()
            and c["assets"] == json.loads(gzip.decompress((pc.DEST / "manifest.json.gz").read_bytes()))["config"]["assets"],
            "unregistered manifest")
    sources = {s["id"]: s for s in c["sources"]}
    require(len(sources) == len(c["sources"]) == int(row["frames"])
            and frame_jobs.digest(list(sources)) == row["ordered_ids"]
            and frame_jobs.digest([s["sha256"] for s in sources.values()]) == row["ordered_png"]
            and all(s["clip_id"] == clip and s["frame_id"].replace(":", "_") == k for k, s in sources.items()),
            "wrong images or order")
    return m, sources


def files(folder, row):
    m, _ = manifest((folder / "manifest.json").read_bytes(), row)
    require(read(folder / "summary.json")["first_open"] is None, "still running")
    names = FIXED | {"recipe/" + f for f in m["config"]["code"]}
    for server in (folder / "servers").iterdir():
        require(re.fullmatch(row["model"] + "-[a-f0-9]{12}", server.name), "wrong server")
        names.update("servers/" + server.name + "/" + k for k in pc.SERVER)
    with (folder / "artifacts.jsonl").open("rb") as f:
        for item in map(json.loads, f):
            name = item["path"]
            require(re.fullmatch(r"raw/[a-f0-9]{2}/[a-f0-9]{32}/(input\.json|output\.json|response\.bin)", name)
                    and name not in names, "unregistered artifact")
            names.add(name)
    return names


def make(folder, row, path):
    names = files(folder, row)
    require(path.parent == path.parent.resolve() and not path.exists(), "target already exists")
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name in sorted(names):
            p = folder / valid_name(name)
            pc.validate_path(p, folder)
            z.write(p, name)


def tasks(z, m, sources):
    states = {}
    cond, = m["config"]["conditions"]
    expected = [cond + "/" + k for k in sources]
    running = []
    for i, t in enumerate(pc.sequence(z, "tasks"), 1):
        key = t["task_id"]
        unit = t["unit_id"]
        old = states.get(key, {}).get("state")
        require(t["event_seq"] == i and t["run_id"] == m["run_id"] and t["condition_id"] == cond
                and t["stage"] == "record" and t["config_sha256"] == m["config_sha256"]
                and t["input_artifact_ids"] == [sources[unit]["sha256"]] and key == cond + "/" + unit
                and not t["parent_task_ids"] and not t.get("cacheable")
                and (old, t["state"]) in {(None, "planned"), ("planned", "running"), ("running", "finished")},
                "invalid task state or reused response")
        if t["state"] == "running":
            running.append(key)
        states[key] = t
    require(list(states) == expected == running and all(t["state"] == "finished" for t in states.values()),
            "missing or reordered execution")
    return states


def responses(z, m, sources, states, servers, expected):
    artifacts = {}
    for a in pc.sequence(z, "artifacts"):
        aid, name, key = a["attempt_id"], a["path"], a["artifact_id"]
        require(re.fullmatch("[a-f0-9]{32}", aid) and name.startswith(f"raw/{aid[:2]}/{aid}/")
                and name.split("/")[-1] in ("input.json", "output.json", "response.bin")
                and len(name.split("/")) == 4 and key == sha(pack([aid, name])) and name not in expected
                and key not in artifacts, "wrong artifact")
        raw = z.read(name)
        require(len(raw) == a["size"] and sha(raw) == a["sha256"], "changed native output")
        private_check(raw, name)
        artifacts[key] = a
        expected.add(name)
    starts, used, tries, last = {}, set(), defaultdict(list), {}
    for a in pc.sequence(z, "attempts"):
        aid, key = a["attempt_id"], a["task_id"]
        t = states[key]
        src = sources[t["unit_id"]]
        prev = tries[key]
        require(a["run_id"] == m["run_id"] and a["request_sha256"] == t["request_sha256"]
                and not a["parent_attempt_ids"] and a["attempt_no"] == len(prev) + 1 <= 3
                and a["retry_of"] == (prev[-1] if prev else None), "wrong attempt identity")
        if a["event"] == "start":
            require(aid not in starts and (not prev or last[key][0]["retryable"]), "invalid retry")
            starts[aid] = a
            continue
        require(a["event"] == "end" and starts[aid]["task_id"] == key
                and starts[aid]["attempt_no"] == a["attempt_no"] and a["duration_s"] >= 0
                and a["log_ref"] == f"raw/{aid[:2]}/{aid}", "broken attempt")
        prev.append(aid)
        names = set()
        for k in a["output_artifact_ids"]:
            meta = artifacts[k]
            require(meta["task_id"] == key and meta["attempt_id"] == aid and k not in used, "artifact owner")
            used.add(k)
            names.add(meta["path"].split("/")[-1])
        raw = json.loads(z.read(a["log_ref"] + "/input.json"))
        require(raw["model"] == m["config"]["model"] and
                sha(pack(dict(raw, image_sha256=sha(b"")))) == REQUEST[raw["model"]], "changed R1 request")
        _, result = pc.check_response(z, key, a, t, src, servers)
        want = {"input.json", "output.json"}
        if "response_sha256" in result:
            want.add("response.bin")
        require(names == want and artifacts[a["response_artifact_id"]]["path"] == a["log_ref"] + "/output.json",
                "inconsistent model files")
        last[key] = a, result
    require(used == artifacts.keys() and last.keys() == states.keys()
            and len(starts) == sum(map(len, tries.values())), "incomplete attempts")
    return last, len(starts)


def inspect(path, row):
    model = row["model"]
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        require(len(names) == len(z.namelist()), "duplicate ZIP entry")
        for f in names:
            valid_name(f)
        m, sources = manifest(z.read("manifest.json"), row)
        servers = pc.checked_servers(z, (model,))
        expected = FIXED | {"servers/" + servers[model]["server"] + "/" + f for f in pc.SERVER}
        for f, h in m["config"]["code"].items():
            require(re.fullmatch("[a-z0-9_]+[.]py", f) and sha(z.read("recipe/" + f)) == h, "recipe mismatch")
            expected.add("recipe/" + f)
        require(list(pc.sequence(z, "sources")) == list(sources.values()), "different manifest sources")
        states = tasks(z, m, sources)
        last, count = responses(z, m, sources, states, servers, expected)
        require(names == expected, "extra or missing files")
        for name in names:
            if not name.startswith("raw/"):
                private_check(z.read(name), name)
        summary = json.loads(z.read("summary.json"))
        outcomes = Counter(t["outcome"] for t in states.values())
        require(summary["logical_tasks"] == len(states) and summary["events"] == 3 * len(states)
                and summary["states"] == {"finished": len(states)} and summary["outcomes"] == outcomes
                and summary["attempts"] == summary["attempt_ends"] == count and summary["first_open"] is None,
                "incomplete final summary")
        graphs = z.read("predictions.jsonl")
        seen = set()
        for g in map(json.loads, graphs.splitlines()):
            key = g["task_id"]
            t = states[key]
            a, result = last[key]
            src = sources[t["unit_id"]]
            require(key not in seen and g["condition"] == t["condition_id"] and g["run_id"] == m["run_id"]
                    and all(g[k] == src[k] for k in ("id", "clip_id", "frame_id", "sha256", "t_ms", "time_s"))
                    and t["selected_attempt_id"] == a["attempt_id"]
                    and all(a[k] == t[k] for k in ("outcome", "response_artifact_id", "output_artifact_ids"))
                    and g["outcome"] == t["outcome"] and g["source_ref"] == a["log_ref"] + "/output.json"
                    and all(g[k] == (result[k] if t["outcome"] == "ok" else []) for k in ("nodes", "edges")),
                    "wrong graph or source")
            seen.add(key)
        times, calls = timing(z, states)
        require(seen == states.keys() and len(calls) == count, "missing graphs or calls")
        report = dict(number=int(row["direct"]), model=model, run=m["run_id"], config=m["config_sha256"],
                      records=len(seen), attempts=count, files=len(names), servers=servers, outcomes=outcomes,
                      graphs_sha256=sha(graphs), calls_sha256=sha(times), assets_sha256=sha(pack(m["config"]["assets"])))
        return report, graphs, times


def record(n, job=None, cache=None, offline=False):
    row = index()[n]
    require(row["direct_run"] == "frame_one/runs/fo-v1-" + "-".join(row[k] for k in ("dataset", "clip", "part", "model"))
            and re.fullmatch("frame_one/runs/[a-z0-9_-]+-[QG]", row["direct_run"]), "wrong direct run")
    name = Path(row["direct_run"]).name + ".zip"
    ident = f"pc-one-{n}"
    dst = RECORDS / ident
    cache = cache or WORK / ident
    cache.mkdir(exist_ok=True, parents=True)
    path = cache / name
    capturing = job is not None
    if capturing:
        require(re.fullmatch("sg018-pc-one-[a-z0-9-]+", job) and not (dst / "receipt.json").exists(),
                "missing or existing dispatch")
        wd = ROOT / ".local/scenegraph-jobs" / job
        events = (wd / "events.jsonl").read_bytes()
        event = dispatch(pc.script_jobs(), n, events)
        stdout = (wd / event["log"]).read_bytes()
        folder = frame_jobs.EXP / row["direct_run"]
        if not path.exists():
            make(folder, row, path)
        with zipfile.ZipFile(path) as z:
            require(set(z.namelist()) == files(folder, row), "changed native file set")
            for f in z.namelist():
                src = folder / valid_name(f)
                pc.validate_path(src, folder)
                require(sha(z.read(f)) == file_sha(src), "ZIP differs from native files")
    else:
        original = read(dst / "receipt.json")
        a = original["archive"]
        require(a["name"] == name and original["number"] == n, "wrong ZIP")
        pc.available(cache, name, "evidence-018-" + ident, a, offline)
        events = (dst / "events.jsonl").read_bytes()
        event = dispatch(pc.script_jobs(), n, events)
        stdout = gzip.decompress((dst / "stdout.log.gz").read_bytes())
        job = original["dispatch"]
    info, graphs, calls = inspect(path, row)
    report = dict(**info, archive=dict(name=name, bytes=path.stat().st_size, sha256=file_sha(path)),
                  event=event, dispatch=job, stdout_sha256=sha(stdout), events_sha256=sha(events))
    model = row["model"]
    require(pc.utc(event["start"]) <= pc.utc(info["servers"][model]["start"])
            <= pc.utc(info["servers"][model]["end"]) <= pc.utc(event["end"]), "wrong execution window")
    if not capturing:
        require(report == original and gzip.decompress((dst / "predictions.jsonl.gz").read_bytes()) == graphs
                and gzip.decompress((dst / "calls.tsv.gz").read_bytes()) == calls, "changed archive evidence")
    else:
        put(dst / "events.jsonl", events)
        put(dst / "stdout.log.gz", stdout, True)
        put(dst / "predictions.jsonl.gz", graphs, True)
        put(dst / "calls.tsv.gz", calls, True)
        put(dst / "receipt.json", packed(report))
    print(n, name, info["records"], "graphs", info["attempts"], "calls", report["archive"]["sha256"])


def collect(q):
    plans = index()
    for f in sorted(RECORDS.glob("pc-one-*/receipt.json")):
        rec = read(f)
        n = rec["number"]
        row = plans[n]
        folder = f.parent
        events = (folder / "events.jsonl").read_bytes()
        event = dispatch(q, n, events)
        data = gzip.decompress((folder / "predictions.jsonl.gz").read_bytes())
        times = gzip.decompress((folder / "calls.tsv.gz").read_bytes())
        a = rec["archive"]
        require(folder.name == f"pc-one-{n}" and rec["event"] == event and rec["model"] == row["model"]
                and rec["run"] == Path(row["direct_run"]).name and a["name"] == rec["run"] + ".zip"
                and a["bytes"] > 0 and re.fullmatch("[0-9a-f]{64}", a["sha256"])
                and sha(events) == rec["events_sha256"] and sha(data) == rec["graphs_sha256"]
                and sha(times) == rec["calls_sha256"] and
                sha(gzip.decompress((folder / "stdout.log.gz").read_bytes())) == rec["stdout_sha256"],
                "wrong direct evidence")
        graphs = list(map(json.loads, data.splitlines()))
        calls = list(csv.DictReader(io.StringIO(times.decode()), delimiter="\t"))
        require(len(calls) == rec["attempts"] == len({x["attempt"] for x in calls})
                and len(graphs) == rec["records"] == int(row["frames"]) == len({g["task_id"] for g in graphs})
                and {a["task"] for a in calls} == {g["task_id"] for g in graphs}
                and Counter(g["outcome"] for g in graphs) == rec["outcomes"], "unverified counts")
        yield n, folder.name, event["seconds"], f


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("number", type=int)
    cli.add_argument("--capture", metavar="DISPATCH", help="maintainer only, after the entire dispatch exits")
    cli.add_argument("--offline", action="store_true")
    cli.add_argument("--cache", type=Path)
    a = cli.parse_args()
    record(a.number, a.capture, a.cache, a.offline)
