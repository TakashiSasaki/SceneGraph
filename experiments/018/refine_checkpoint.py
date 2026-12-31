"""Read and seal a completed prefix of the 477 or 482 refinement stage. Never run inference."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import gzip
import io
import json
from pathlib import Path
import re
import zipfile

from capture import ROOT, require, sha, read
from direct import DEST, lines, pack, save, manifest
from pc_archive import EGO, SOURCES, file_sha, check_response, group, sequence

FOLDER = DEST / "refinement"
BASE_TASKS = "0bf8e098e81f1f2eeecedf547b99aaed5e76cd7bdb8b7eb0e4473c8b1e97cd44"
BASE_PRED = "89f4ace7e1f33cac67b66cd8983d90f731502b7629caf09d596db704a3decf52"
DINO_PRED = "be7afc02595298c3ca79b2ab83c804f7a4a8f2938f591b0f567ecf06659a6080"
DINO = FOLDER / "DINO.jsonl.gz"
KINDS = ("R3", "R4", "R6-noD", "R6-withD")


PINS = {
    477: (BASE_TASKS, BASE_PRED, DINO_PRED),
    482: ("cad6dd474a656ece93c3899a37c009f7131ee7115457ec9a05af6cac8ecf0b71",
          "83f8d8a2a823cd69f56a08b2a1111de1dd803e32c031c4bfe0b1883eba855146",
          "71d22f4b3e266787a4566a8853f8c22df21e395a79bbeceb49f36bd180855ccc"),
}


def sources(source=EGO):
    return manifest(gzip.decompress((source.dest / "manifest.json.gz").read_bytes()), source)


def detector_ids(path, extract=False, source=EGO):
    tasks_sha, prediction_sha, subset_sha = PINS[source.number]
    item = read(ROOT / "reproduce/assets.json")["files"][source.prior]
    require(path.stat().st_size == item["bytes"] and file_sha(path) == item["sha256"], "DINO ZIP")
    with zipfile.ZipFile(path) as z:
        (_, digest, length), = [v for v in json.loads(z.read("index.json")) if v[0] == source.prefix+"tasks.jsonl"]
        data = z.read("sha256/" + digest)
        require(digest == tasks_sha == sha(data) and length == len(data), "DINO task file")
        original = z.read("sha256/" + prediction_sha)
        require(sha(original) == prediction_sha, "DINO prediction file")
        selected = b"".join(row for row in original.splitlines(keepends=True)
                            if json.loads(row)["condition"] == "R2-D")
        require(sha(selected) == subset_sha, "DINO baseline bytes")
    ids = {}
    for t in map(json.loads, data.splitlines()):
        if group(t["task_id"]) == "R2-D" and t["state"] == "finished":
            require(t["config_sha256"] == source.config and t["outcome"] == "ok" and t["task_id"] not in ids,
                    "DINO dependency")
            ids[t["task_id"]] = t["selected_attempt_id"]
    require(len(ids) == source.frames, "incomplete DINO coverage")
    if extract:
        save(source.dino, selected)
    require({k:a for k,(a,_,_) in dino_parents(source=source).items()} == ids, "DINO predictions differ")
    return ids


def dino_parents(nodes=None, source=EGO):
    data = gzip.decompress(source.dino.read_bytes())
    require(sha(data) == PINS[source.number][2], "changed DINO responses")
    parents = {}
    for x, src in zip(map(json.loads, data.splitlines()), sources(source), strict=True):
        k = "R2-D/"+src["id"]
        require(x["task_id"] == k and x["outcome"] == "ok" and x["sha256"] == src["sha256"],
                "wrong DINO parent")
        parents[k] = x["source_ref"].split("/")[2], x["outcome"], len(x["nodes"])
        if nodes is not None:
            nodes[k] = x["nodes"]
    return parents


def direct_parents(frame_ids, nodes=None, source=EGO):
    parents = {}
    for model in "QG":
        outstanding = {"R1-"+model+"/"+i for i in frame_ids}
        for p in sorted(source.dest.glob(model+"-*.jsonl.gz")):
            with gzip.open(p, "rb") as f:
                for row in map(json.loads, f):
                    t = row["task"]
                    if t["task_id"] in outstanding:
                        files = row["trials"][-1]["artifacts"]
                        entry, = [a for a in files if a["metadata"]["kind"] == "response"]
                        require(sha(entry["text"].encode()) == entry["metadata"]["sha256"], "R1 bytes")
                        result = json.loads(entry["text"])["result"]
                        count = len(result["nodes"]) if t["outcome"] == "ok" else None
                        parents[t["task_id"]] = t["selected_attempt_id"], t["outcome"], count
                        if nodes is not None and count is not None:
                            nodes[t["task_id"]] = result["nodes"]
                        outstanding.remove(t["task_id"])
            if not outstanding:
                break
        require(not outstanding, "incomplete R1 coverage")
    return parents


def dependency_names(model, frame_id, kind):
    if kind == "R3":
        labels = ["R2-D"]
    elif kind == "R4":
        labels = ["R1-" + model, "R2-D"]
    else:
        labels = ["R1-Q", "R1-G"] + (["R2-D"] if kind == "R6-withD" else [])
    return [c + "/" + frame_id for c in labels]


def tasks(rows, model):
    for src in rows:
        for kind in KINDS:
            key = kind + "-" + model + "/" + src["id"]
            yield key, src, dependency_names(model, src["id"], kind)


def category(parents, dependencies):
    if any(parents[z][1] != "ok" for z in dependencies):
        return "upstream_failed"
    return "eligible" if any(parents[z][2] for z in dependencies) else "no_candidates"


def input_table(write=False, source=EGO):
    """Account for the entire planned denominator, without reading the live job."""
    rows = sources(source)
    parents = direct_parents([r["id"] for r in rows],source=source) | dino_parents(source=source)
    out = io.StringIO()
    w = csv.writer(out, delimiter="\t", lineterminator="\n")
    arms = ["R1-Q", "R1-G", "R2-D"]
    checks = [(kind, model) for model in "QG" for kind in KINDS]
    w.writerow(["frame", "clip", "id"] + [a+suffix for a in arms for suffix in ("_outcome","_nodes")]
               + [k+"-"+m for k,m in checks])
    counts = Counter()
    for pos, r in enumerate(rows, 1):
        i = r["id"]
        parent_data = [v if v is not None else "-" for a in arms for v in parents[a+"/"+i][1:]]
        states = [category(parents, dependency_names(m, i, k)) for k,m in checks]
        counts.update(states)
        w.writerow([pos, r["clip_id"], i, *parent_data, *states])
    target = source.refinement/"inputs.tsv"
    if write:
        from capture import put
        put(target, out.getvalue().encode())
    require(out.getvalue().encode() == target.read_bytes(), "stale verification inputs")
    print(source.number, "input eligibility", dict(counts))
    return counts


def exported(model, source=EGO):
    names = {k+"-"+model for k in KINDS}
    pred = {r["task_id"]: r for r in lines(source.live / "predictions.jsonl") if r["condition"] in names}
    n = 0
    for row in sources(source):
        if not all(c+"/"+row["id"] in pred for c in names):
            break
        n += 1
    return n, pred


def snapshot(model, n, detector, first=1, source=EGO):
    available, pred = exported(model,source)
    require(1 <= first <= n <= available, "not yet exported by the inference worker")
    rows = sources(source)[first-1:n]
    require((source.live / "manifest.json").read_bytes() == gzip.decompress((source.dest / "manifest.json.gz").read_bytes()),
            "live configuration differs")
    ordered = list(tasks(rows, model))
    want = {k for k, _, _ in ordered}
    done = {v["task_id"]: v for v in lines(source.live/"tasks.jsonl") if v["task_id"] in want
            and v["state"] in {"finished", "upstream_failed"}}
    require(want == set(done), "not a closed prefix")
    attempts = {}
    for a in lines(source.live/"attempts.jsonl"):
        k = a["task_id"]
        if k in want:
            require(a["event"] not in attempts.setdefault(k, {}), "repeated attempt")
            attempts[k][a["event"]] = a
    artifacts = {a["artifact_id"]: a for a in lines(source.live/"artifacts.jsonl") if a["task_id"] in want}
    stage = "verify" + model
    start, = [c["utc"] for c in lines(source.live/"checks.jsonl") if c["stage"] == stage and c["event"] == "start"]
    server, = [d for d in (source.live/"servers").glob(model+"-*")
               if datetime.fromisoformat(read(d/"start.json")["utc"]) >= datetime.fromisoformat(start)]
    ready = read(server/"ready.json")
    r2 = {"R2-D/"+r["id"]: detector["R2-D/"+r["id"]] for r in rows}
    header = dict(model=model, through=n, config=source.config, stage=stage, server=server.name, start=start, ready=ready,
                  detector_tasks_sha256=PINS[source.number][0], detector_attempts=r2, end=done[ordered[-1][0]]["utc"])
    if first != 1:
        header["first"] = first
    out = [pack(header)]
    for k, src, _ in ordered:
        t = done[k]
        block = dict(task=t, prediction=pred[k], events=attempts.get(k, {}), artifacts=[])
        for artifact in t.get("output_artifact_ids", []):
            meta = artifacts.pop(artifact)
            p = (source.live / meta["path"]).resolve()
            require(p.is_relative_to((source.live/"raw").resolve()) and p.name in {"input.json","output.json","response.bin"},
                    "outside a completed response")
            block["artifacts"].append(dict(metadata=meta, text=p.read_bytes().decode()))
        out.append(pack(block))
    require(not artifacts, "unexpected artifacts")
    return b"\n".join(out)+b"\n"


class Response:
    def __init__(self, items):
        self.items = items

    def read(self, k):
        return self.items[k]


def verify(raw, detector=None, final=None, source=EGO):
    it = map(json.loads, raw.splitlines())
    header = next(it)
    model, n = header["model"], header["through"]
    stage = "verify"+model
    first = header.get("first",1)
    require(1 <= first <= n <= source.frames, "invalid checkpoint interval")
    rows = sources(source)[first-1:n]
    require(model in ("Q","G") and len(rows) == n-first+1 and header["config"] == source.config and
            header["stage"] == stage and re.fullmatch(model+"-[a-f0-9]{12}", header["server"]) and
            header["detector_tasks_sha256"] == PINS[source.number][0], "checkpoint identity")
    require(datetime.fromisoformat(header["start"]) <= datetime.fromisoformat(header["ready"]["utc"])
            <= datetime.fromisoformat(header["end"]), "stage ordering")
    parents = direct_parents([r["id"] for r in rows],source=source)
    d = header["detector_attempts"]
    require(set(d) == {"R2-D/"+s["id"] for s in rows} and len(set(d.values())) == len(rows) and
            all(re.fullmatch("[0-9a-f]{32}", x) for x in d.values()), "DINO prefix")
    parents.update(dino_parents(source=source))
    require(all(parents[k][0] == v for k,v in d.items()), "DINO source mismatch")
    if detector is not None:
        require(all(detector[k] == v for k, v in d.items()), "DINO ZIP mismatch")
    counts = {kind: Counter() for kind in KINDS}
    prev = datetime.fromisoformat(header["ready"]["utc"])
    for (k, src, dependencies), block in zip(tasks(rows, model), it, strict=True):
        task, events, pred = block["task"], block["events"], block["prediction"]
        require(task["task_id"] == pred["task_id"] == k and task["config_sha256"] == source.config and
                task["run_id"] == pred["run_id"] == source.live.name and task["unit_id"] == src["id"] and
                task["input_artifact_ids"] == [src["sha256"]] and task["parent_task_ids"] == dependencies and
                pred["condition"] == group(k) and all(pred[s] == src[s] for s in
                    ("id","frame_id","clip_id","sha256","t_ms","time_s")), "task mismatch")
        t = datetime.fromisoformat(task["utc"])
        require(t >= prev, "time reversal")
        previous, prev = prev, t
        c = counts[group(k)[:-2]]
        expected = category(parents, dependencies)
        if expected == "upstream_failed":
            require(not events and not block["artifacts"] and task["state"] == pred["outcome"] == "upstream_failed"
                    and not (pred["source_ref"] or pred["edges"] or pred["nodes"]), "wrong failed dependency")
            c["upstream_failed"] += 1
            continue
        require(task["state"] == "finished" and set(events) == {"start","end"}, "incomplete task")
        aid = task["selected_attempt_id"]
        end = events["end"]
        require(re.fullmatch("[0-9a-f]{32}", aid) and end["log_ref"] == f"raw/{aid[:2]}/{aid}"
                and end["outcome"] == task["outcome"] == pred["outcome"] and
                end["output_artifact_ids"] == task["output_artifact_ids"], "selected attempt mismatch")
        for event, a in events.items():
            require(a["event"] == event and a["attempt_no"] == 1 and a["attempt_id"] == aid and
                    a["task_id"] == k and a["request_sha256"] == task["request_sha256"] and
                    a["parent_attempt_ids"] == [parents[z][0] for z in dependencies], "attempt mismatch")
        require(previous <= datetime.fromisoformat(events["start"]["utc"]) <=
                datetime.fromisoformat(end["utc"]) <= t and end["duration_s"] >= 0, "attempt timing")
        items = {}
        for key, entry in zip(end["output_artifact_ids"], block["artifacts"], strict=True):
            m, b = entry["metadata"], entry["text"].encode()
            fn = {"request":"input.json","response":"output.json","raw":"response.bin"}[m["kind"]]
            path = end["log_ref"] + "/" + fn
            require(m["artifact_id"] == key == sha(pack([aid,path])) and m["path"] == path and
                    m["attempt_id"] == aid and m["task_id"] == k and path not in items and
                    sha(b) == m["sha256"] and len(b) == m["size"], "artifact mismatch")
            if final is not None:
                require(b == final.read(path), "final ZIP differs")
            items[path] = b
        values, result = check_response(Response(items), k, end, task, src, {stage: header})
        req = json.loads(items[end["log_ref"]+"/input.json"])
        require(bool(req.get("no_candidates")) == (expected == "no_candidates"), "candidate pool mismatch")
        if req.get("no_candidates"):
            c["no_candidates"] += 1
        else:
            require(req["model"] == model and req["source_scope"] == [group(z) for z in dependencies],
                    "wrong model or inputs")
            if values["finish"]:
                require((values["finish"] == "length") == (values["outcome"] == "truncated"),
                        "stop reason mismatch")
            c[values["outcome"]] += 1
            c["calls"] += 1
            c["seconds"] += values["seconds"]
        valid = result if task["outcome"] == "ok" else {}
        require(pred["nodes"] == valid.get("nodes",[]) and pred["edges"] == valid.get("edges",[])
                and pred["source_ref"] == end["log_ref"]+"/output.json", "prediction mismatch")
    require(prev == datetime.fromisoformat(header["end"]), "wrong final timestamp")
    return header, counts


def compare_final(raw, final):
    """Match even the skipped rows that have no response files in the final archive."""
    it = map(json.loads, raw.splitlines())
    header = next(it)
    require(json.loads(final.read("summary.json"))["first_open"] is None, "still open")
    require(json.loads(final.read("servers/"+header["server"]+"/ready.json")) == header["ready"],
            "changed server record")
    require([c["utc"] for c in sequence(final,"checks") if c["stage"] == header["stage"]
             and c["event"] == "start"] == [header["start"]], "stage start differs")
    entries = {r["task"]["task_id"]: r for r in it}
    expected = {
        "tasks": [v["task"] for v in entries.values()],
        "predictions": [v["prediction"] for v in entries.values()],
        "attempts": [a for v in entries.values() for a in v["events"].values()],
        "artifacts": [a["metadata"] for v in entries.values() for a in v["artifacts"]],
    }
    for name, saved in expected.items():
        current = (r for r in sequence(final, name) if r["task_id"] in entries and
                   (name != "tasks" or r["state"] in {"finished","upstream_failed"}))
        require(Counter(map(pack,current)) == Counter(map(pack,saved)), "final "+name+" differ")


def extend(previous, header):
    first = header.get("first",1)
    require(first == (previous["through"]+1 if previous else 1), "overlap or missing frames")
    if previous:
        require(all(header[k]==previous[k] for k in ("model","config","stage","server","start","ready"))
                and datetime.fromisoformat(header["end"])>datetime.fromisoformat(previous["end"]),
                "model, server or timing changed")


def check_saved(detector=None, final=None, source=EGO):
    files = sorted(set(source.refinement.glob("*.jsonl.gz")) - {source.dino})
    receipts = sorted(source.refinement.glob("verify?-*.sha256"))
    require([p.name.removesuffix(".jsonl.gz") for p in files] == [p.stem for p in receipts],
            "missing checkpoint or checksum")
    seen = {}
    for p, receipt in zip(files, receipts, strict=True):
        raw = gzip.decompress(p.read_bytes())
        require(receipt.read_bytes() == (sha(raw)+"\n").encode(), "checkpoint checksum")
        header, counts = verify(raw, detector, final, source)
        if final is not None:
            compare_final(raw, final)
        first = header.get("first",1)
        require(p.name == f"{header['stage']}-{first:04d}-{header['through']:04d}.jsonl.gz", "wrong prefix filename")
        extend(seen.get(header["stage"]),header)
        seen[header["stage"]] = header
        print(p.name, header["end"], {k:{a:round(b,3) for a,b in c.items()} for k,c in counts.items()})
    if final is not None:
        require({stage:header["through"] for stage, header in seen.items()} == {k:source.frames for k in ("verifyQ","verifyG")},
                "incomplete final refinement checkpoints")
    return set(seen)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--model", choices=("Q","G"), default="Q")
    cli.add_argument("--through", type=int, help="maintainer: validate an exported prefix of this many frames")
    cli.add_argument("--capture", action="store_true")
    cli.add_argument("--detector", type=Path, help="verify detector parent IDs against the K2 detector ZIP")
    cli.add_argument("--final", type=Path, help="also compare saved artifacts with the completed VLM ZIP")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--extract", action="store_true", help="maintainer: pin inputs from the original detector ZIP")
    cli.add_argument("--number", type=int, choices=list(SOURCES), default=477)
    a = cli.parse_args()
    source = SOURCES[a.number]
    if a.progress:
        print("exported", a.model, exported(a.model,source)[0])
    if a.capture:
        require(a.through is not None, "missing cutoff")
    if a.through is not None or a.extract:
        a.detector = a.detector or ROOT/".local/evidence"/(source.prior+".zip")
    ids = detector_ids(a.detector, a.extract, source) if a.detector else None
    input_table(a.extract,source)
    if a.through is not None:
        first, previous = 1, None
        if a.capture:
            earlier = sorted(source.refinement.glob("verify"+a.model+"-*.jsonl.gz"))
            if earlier:
                with gzip.open(earlier[-1], "rb") as f:
                    previous = json.loads(next(f))
                first = previous["through"]+1
        raw = snapshot(a.model, a.through, ids, first, source)
        h, stats = verify(raw, ids, source=source)
        print("validated", first, "through", h["through"], "frames", sum(x["calls"] for x in stats.values()), "calls")
        if a.capture:
            from capture import put
            from telemetry import capture_server
            extend(previous, h)
            capture_server(h["server"], source)
            path = source.refinement / f"{h['stage']}-{first:04d}-{a.through:04d}.jsonl.gz"
            save(path, raw)
            put(path.with_suffix("").with_suffix(".sha256"), (sha(raw)+"\n").encode())
    if a.final:
        with zipfile.ZipFile(a.final) as z:
            check_saved(ids, z, source)
    else:
        check_saved(ids, source=source)
