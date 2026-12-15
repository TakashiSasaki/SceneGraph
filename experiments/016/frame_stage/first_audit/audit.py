"""First-frame forensic replay. Local CPU only. Never start a server or reopen the writer."""
import argparse
import csv
import io
import json
import sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from loops import first_label, repeated_end

HERE = Path(__file__).resolve().parent
OUT = HERE / "tables"
sys.path.insert(0, str(HERE.parent))
import stage_audit as audit
from stage_audit import cli, require, digest, read, s

CLIP = "ego_7115c084e3af"
ID = CLIP + "_00000000"


def short(tid):
    require(tid.endswith("/" + ID), "unexpected frame " + tid)
    return tid.rsplit("/", 1)[0]


def lines(path):
    with path.open("rb") as stream:
        for line in stream:
            if not line.endswith(b"\n"):
                break
            yield json.loads(line)


class First(audit.Archive):
    """Ignore other frames appended after the selected frame."""
    def rows(self, name):
        for r in lines(self.folder / (name + ".jsonl")):
            if not r["task_id"].endswith("/" + ID):
                break
            require(r["run_id"] == self.name, "unrelated " + name)
            yield r


def diff(start, end):
    secs = (datetime.fromisoformat(end["utc"]) - datetime.fromisoformat(start["utc"])).total_seconds()
    require(secs >= 0, "reversed timestamps")
    return secs


def evidence(clip, rows, model, image):
    name = cli.run_name("ego", CLIP, "k2", model)
    folder = cli.location(name)
    with cli.recipe(), patch.object(s, "write", audit.crop_check):
        cfg = cli.open_config(folder, cli.design("ego", clip, "k2", model, rows))
        audit.registrations(folder, cfg)
        db = First(folder)
        require(cfg == db.cfg and cfg["sources"][0]["id"] == ID and db.raw(ID) == image, "source")
        cli.uncached(db.tasks)
        job = audit.Review(db)
        fr = s.Frame(job, cfg, db.sources[ID], image, server=audit.OriginalResponse())
        fr.propose()
        fr.verify()
        require(list(job.tasks) == list(db.tasks), "task order/count")
        require(list(db.pred) == [k + "/" + ID for k in cfg["conditions"]], "record scope")
        for key in db.pred:
            require(db.row(key)["text"] == "", "unexpected record")
    attempts = list(db.rows("attempts"))
    ids = [v["selected_attempt_id"] for v in db.tasks.values()]
    require(len(ids) == len(set(ids)) and
            [(v["attempt_id"], v["event"]) for v in attempts] ==
            [(aid, event) for aid in ids for event in ("start", "end")], "retry or reordered attempts")
    require(set(db.art) == {key for t in db.tasks.values() for key in t["output_artifact_ids"]},
            "unaccounted evidence")
    return db


def account(db, server, records):
    data = {k: next(lines(db.folder / (k + ".jsonl"))) for k in ("intake", "completed")}
    checks = lines(db.folder / "checks.jsonl")
    data.update(entered=next(checks), exited=next(checks))
    folder = db.folder / "servers" / server
    require(folder.parent == db.folder / "servers", "bad server ref")
    for key in ("start", "ready", "stop"):
        data[key] = read(folder / (key + ".json"))
    require(data["intake"]["id"] == data["completed"]["id"] == ID and
            data["intake"]["sha256"] == db.sources[ID]["sha256"] and
            data["completed"]["outcomes"] == {r["condition"]: r["outcome"] for r in db.pred.values()},
            "frame completion")
    require(data["entered"]["event"] == "start" and data["entered"]["frames"] == 1 and
            data["exited"]["event"] == "end", "not a one-frame run")
    order = ("entered", "start", "ready", "intake", "completed", "stop", "exited")
    for a, b in zip(order, order[1:]):
        diff(data[a], data[b])
    samples = []
    for g in lines(db.folder / "gpu.jsonl"):
        if g["utc"] > data["exited"]["utc"]:
            break
        if data["entered"]["utc"] <= g["utc"]:
            require(g["fields"] == ["MiB", "percent", "C"], "telemetry")
            samples.append([int(x) for x in g["values"].split(",")])
    return dict(check_s=diff(data["entered"], data["exited"]),
                setup_s=diff(data["entered"], data["start"]),
                server_ready_s=diff(data["start"], data["ready"]),
                server_ready_logged_s=data["ready"]["seconds"], server=server,
                ready_to_intake_s=diff(data["ready"], data["intake"]),
                frame_s=diff(data["intake"], data["completed"]),
                end_to_stop_s=diff(data["completed"], data["stop"]),
                stop_to_exit_s=diff(data["stop"], data["exited"]), stop_code=data["stop"]["exit"],
                telemetry_samples=len(samples), sampled_peak_mib=max(q[0] for q in samples),
                inputs=digest(data), telemetry_hash=digest(samples), total=cost(records))


def cost(records):
    events = [r for r in records if r["response_bytes"]]
    fields = "prompt completion prompt_ms predict_ms http_s attempt_s response_bytes artifacts_bytes".split()
    return dict(tasks=len(records), http=len(events), **{
        k: round(sum(x[k] for x in records), 6) for k in fields})


def edge_set(z):
    return {(e["subject_id"], e["predicate"], e["object_id"]) for e in z.get("edges", [])}


def branch(key):
    if "global" in key:
        return "global"
    if "local" in key:
        return "local"
    return "shared"


def repetition(model, key, out, data):
    labels = []
    if out == "truncated":
        pos, field, prefix = first_label(data["text"])
        labels.append((0, pos, field, prefix))
    else:
        for i, n in enumerate(data["data"]["nodes"]):
            labels.append((i, None, n["label"], dict(more=data["data"]["more"],
                           **{k: n[k] for k in ("bbox", "kind", "color")})))
    for i, offset, value, extra in labels:
        yield dict(model=model, key=key, outcome=out, path=f"nodes[{i}].label",
                   start0=offset, chars=len(value), sha256=digest(value.encode()),
                   **extra, **repeated_end(value), first=value[:100], last=value[-100:])


def analyze(db, store):
    model = db.cfg["model"]
    records, servers, payloads = [], set(), {}
    results = {short(k): db.evidence(k)[1] for k in db.tasks}
    pool = results["r1-pool"]
    longest = max((n["label"] for n in pool["nodes"]), key=len)
    stages = [k for k in results if k.endswith("-merged")]
    for n in pool["nodes"]:
        store["pool"].append(dict(model=model, origin=short(n["origin"]),
                                  **{k: n[k] for k in ("id", "kind", "bbox", "label", "color", "text")},
                                  chars=len(n["label"]),
                                  **{k: any(z["id"] == n["id"] for z in results[k]["nodes"]) for k in stages}))
    store["graphs.json"][model + "/pool"] = pool
    for tid, t in db.tasks.items():
        key, status = short(tid), t["outcome"]
        req, output, ref, seconds = db.evidence(tid)
        dest = (db.folder / ref).parent
        aid = t["selected_attempt_id"]
        end = db.ends[aid]
        require(end["duration_s"] == seconds, "duration")
        files = [db.art[k] for k in t["output_artifact_ids"]]
        row = dict(model=model, key=key, stage=t["stage"], scope=branch(key), outcome=status,
                   parents=[short(x) for x in t["parent_task_ids"]], rect=req.get("rect"),
                   more=output.get("data", {}).get("more"), hit_limit=output.get("hit_limit"),
                   nodes=len(output.get("items", output.get("nodes", []))), edges=len(output.get("edges", [])),
                   issues=len(output.get("issues", [])), prompt=0, completion=0, prompt_ms=0, predict_ms=0,
                   http_s=0, attempt_s=seconds, response_bytes=0,
                   artifacts_bytes=sum((db.folder / r["path"]).stat().st_size for r in files),
                   longest_occurrences=None, finish=None, image=None, payload=None, response_sha=None,
                   request_sha=t["request_sha256"], output_sha=db.art[t["response_artifact_id"]]["sha256"],
                   source_ref=ref)
        if "response_sha256" in output:
            raw = (dest / "response.bin").read_bytes()
            body = json.loads(raw)
            text = body["choices"][0]["message"]["content"]
            u, tms = body["usage"], body["timings"]
            require(output["text"] == text and output["usage"] == u and output["http_status"] == 200
                    and u["completion_tokens"] == tms["predicted_n"]
                    and u["prompt_tokens"] == tms["prompt_n"]
                    and tms["cache_n"] == 0, key + " timing/response mismatch")
            servers.add(output["server"])
            row.update(prompt=u["prompt_tokens"], completion=u["completion_tokens"],
                       prompt_ms=tms["prompt_ms"], predict_ms=tms["predicted_ms"],
                       http_s=output["seconds"], response_bytes=len(raw), finish=output["finish_reason"],
                       longest_occurrences=req["prompt"].count(longest), image=req["image_sha256"],
                       payload=output["payload_sha256"], response_sha=output["response_sha256"])
            if row["stage"] == "objects":
                store["labels"].extend(repetition(model, key, status, output))
            if row["stage"] in ("relationships", "review"):
                payloads[key] = output["payload_sha256"]
                data = output["data"]
                ids = {v["id"] for v in data["nodes"]}
                endpoints_missing = sum(not {e["subject_id"], e["object_id"]} <= ids for e in data["edges"])
                store["groups"].append(dict(model=model, key=key, scope=row["scope"], stage=row["stage"],
                                            raw_nodes=len(data["nodes"]), raw_edges=len(data["edges"]),
                                            missing_endpoint=endpoints_missing,
                                            accepted_nodes=row["nodes"], accepted_edges=row["edges"],
                                            issues=row["issues"], rect=row["rect"], prompt=row["prompt"]))
        records.append(row)
    store["steps"].extend(records)
    server, = servers
    costs = account(db, server, records)
    for scope in ("shared", "global", "local"):
        subset = [x for x in records if x["scope"] == scope]
        store["timing"].append(dict(model=model, scope=scope, step="subtotal", **cost(subset)))
        for stage in sorted({x["stage"] for x in subset if x["response_bytes"]}):
            store["timing"].append(dict(model=model, scope=scope, step=stage,
                                        **cost([x for x in subset if x["stage"] == stage])))
    costs["truncated"] = cost([x for x in records if x["outcome"] == "truncated"])
    costs["pool"] = dict(before=pool["pre_merge"], after=len(pool["nodes"]),
                         incomplete=pool["incomplete"], longest_chars=len(longest))
    costs["identical_global_local_payloads"] = sum(
        value == payloads[key.replace("r1-global", "r1-local")]
        for key, value in payloads.items() if key.startswith("r1-global"))
    costs["raw_attempts_hash"] = digest(list(db.rows("attempts")))
    costs["events_hash"] = digest(list(db.rows("tasks")))
    costs["artifacts_hash"] = digest(list(db.rows("artifacts")))
    costs["manifest_hash"] = db.pin["manifest.json"]
    costs["exports_hash"] = digest(list(db.pred.values()))
    costs["pair_overlaps"] = {}
    for stage in ("relationships", "review"):
        layers = [results[f"r1-{scope}/{stage}-merged"] for scope in ("global", "local")]
        costs["pair_overlaps"][stage] = dict(
            same_node_ids=len(set.intersection(*[{n["id"] for n in z["nodes"]} for z in layers])),
            same_edges=len(set.intersection(*[edge_set(z) for z in layers])))
    for scope in ("global", "local"):
        record = f"R1-{model}-staged-{scope}"
        final, export = results[record], db.row(record + "/" + ID)
        for stage in ("relationships", "review"):
            z = results[f"r1-{scope}/{stage}-merged"]
            groups = [g for g in store["groups"]
                      if (g["model"], g["scope"], g["stage"]) == (model, scope, stage)]
            store["graphs"].append(dict(model=model, scope=scope, stage=stage, groups=len(groups),
                 **{k: sum(g[k] for g in groups) for k in ("raw_nodes", "raw_edges", "missing_endpoint",
                                                          "accepted_nodes", "accepted_edges", "issues")},
                 merged_nodes=len(z["nodes"]), merged_edges=len(z["edges"]),
                 conflicts=len(z["conflicts"]), rejected=len(z["rejected_edges"]),
                 exported_nodes=len(export["nodes"]) if stage == "review" else None,
                 exported_edges=len(export["edges"]) if stage == "review" else None,
                 record=export["outcome"] if stage == "review" else "-"))
            store["graphs.json"][model + "/" + scope + "/" + stage] = z
        require(all(final[k] == z[k] for k in ("nodes", "edges", "conflicts")) and
                final["incomplete"] == pool["incomplete"], "unaccounted graph differences")
    return costs


def cells(rows):
    def field(value):
        if value is None or value == "":
            return "-"
        return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows({k: field(v) for k, v in row.items()} for row in rows)
    return out.getvalue().encode()


def to_json(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def crossmatch(pool):
    for src in pool:
        if src["model"] == "Q":
            for target in pool:
                if target["model"] == "G":
                    overlap = s.base.iou(src["bbox"], target["bbox"])
                    if overlap >= .30:
                        yield dict(q=src["id"], g=target["id"], iou=overlap,
                                   same_label=src["label"] == target["label"])


def collect():
    clip, groups = cli.capture("ego", CLIP)
    rows = groups["k2"]
    source = rows[0]
    require(source["number"] == source["t_ms"] == 0 and source["size"] == [1920, 1200], "first K2")
    require(cli.sha(cli.EXP / clip["path"]) == clip["sha256"], "video SHA")
    (_, image), = cli.ri.regenerated(clip, {0: source}, pixels=True)
    store = {k: [] for k in "labels pool steps groups timing graphs".split()}
    store["graphs.json"] = {}
    summary = dict(input=cli.source(source), video_sha=clip["sha256"], rgb_sha=source["rgb_sha256"])
    for model in "QG":
        summary[model] = analyze(evidence(clip, rows, model, image), store)
    for r in store["labels"]:
        if r["outcome"] == "truncated":
            job, = [row for row in store["steps"] if (row["key"], row["model"]) == (r["key"], r["model"])]
            normal = s.mapped_bbox(r["model"], r["bbox"], job["rect"], source["size"])
            r["prefix_xyxy_pixels"] = [round(p*v) for p, v in zip(normal, source["size"]*2)]
        else:
            r["prefix_xyxy_pixels"] = None
    store["overlaps"] = list(crossmatch(store["pool"]))
    artifacts = {"summary.json": to_json(summary), "graphs.json": to_json(store.pop("graphs.json"))}
    artifacts.update({k + ".tsv": cells(rows) for k, rows in store.items()})
    artifacts["checksums.json"] = to_json({k: digest(v) for k, v in artifacts.items()})
    return artifacts


def verify(files=None, directory=OUT):
    hashes = read(directory / "checksums.json")
    names = {"steps.tsv", "groups.tsv", "pool.tsv", "graphs.tsv", "labels.tsv",
             "timing.tsv", "overlaps.tsv", "graphs.json", "summary.json"}
    require(set(hashes) == names, "scope")
    for name in sorted(names):
        require(cli.sha(directory / name) == hashes[name], "saved artifact changed " + name)
    if files is not None:
        require(files["checksums.json"] == to_json(hashes), "replay differs")
    return len(names)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("action", choices=["check", "save", "replay"])
    action = args.parse_args().action
    if action == "save" and OUT.exists():
        raise FileExistsError(OUT)
    files = None if action == "check" else collect()
    if action == "save":
        OUT.mkdir(exist_ok=False)
        for name, data in files.items():
            with (OUT / name).open("xb") as stream:
                stream.write(data)
    print(action, "verified", verify(files))
