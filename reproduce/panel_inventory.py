"""Detect from 24 full images with two model families at two caps, then compare all seven source subsets."""
from __future__ import annotations
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import argparse
import json
import platform
import re

from PIL import Image

import inventory_pools as pools
import locate
from locate import src, require, ROOT, HERE, S, MODELS, log, OUTPUT, EX
from cpu_fixed import payload_sha, selected, server, setup
from restore import catalog
import staged

DIR = src.DIR / "inventory"
PLAN = DIR / "design.json"
PRIOR = DIR / "q12.json"
SOURCE = "016-still-storage"
EARLIER = "b145cc32d5eda8653f387b61ad2685e1775b8c07f57ca8a9a0aa37a43a7d534a"


def design():
    # Only photograph identifiers, bytes and dimensions are read for generation.
    which = log.read(S / "panel/selection.json")
    photos = {p["id"]: p for p in src.checked_rows(S / "panel/inputs.jsonl", which["inputs"])}
    require(sorted(photos) == [f"p{i:02d}" for i in range(1, 25)], "wrong photos")
    images = {i: src.photo_bytes(p) for i, p in photos.items()}
    jobs = {}
    for index, model in enumerate(MODELS):
        for number, (i, raw) in enumerate(sorted(images.items())):
            with Image.open(BytesIO(raw)) as image:
                size = list(image.size)
            for cap in (pools.CAPS if (number + index) % 2 == 0 else pools.CAPS[::-1]):
                task = f"{model}/{cap}/{i}"
                spec = staged.visual_request(model, "objects", raw, cap)
                meta = dict(model=model, cap=cap, size=size, photo=i, image=photos[i]["sha256"],
                            task=task, spec=log.digest(spec), payload=payload_sha(spec, raw))
                jobs[task] = meta, spec, raw
    require(len(jobs) == len({x[0]["payload"] for x in jobs.values()}) == 96, "inventory design")
    return dict(source="objects-12-24", calls=[x[0] for x in jobs.values()]), jobs


def decode(result, meta):
    if "_outcome" not in result:
        try:
            data = staged.normalize_items(result["data"], "objects", meta["model"],
                                          [0, 0, *meta["size"]], meta["size"], meta["cap"])
            result.update(nodes=data["items"], edges=[], hit_limit=data["hit_limit"])
        except (ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
            result.update(_outcome="invalid", error=str(exc))
    return result


def check_response(raw, output, meta):
    """Read the raw HTTP body independently. Never score partial or malformed JSON as a detection."""
    reply = output.get("result") or {}
    outcome = output["outcome"]
    if not reply:
        require(outcome in ("failed", "interrupted") and output["error"], "unaccounted failure")
        return
    require(log.digest(raw) == reply["response_sha256"] and reply["payload_sha256"] == meta["payload"]
            and reply["server"].startswith(meta["model"] + "-") and reply.get("_outcome", "ok") == outcome,
            "body, model or payload differs")
    if not 200 <= reply["http_status"] < 300:
        require(outcome == "http_error", "wrong HTTP status")
        return
    try:
        envelope = json.loads(raw)
        choice = envelope["choices"][0]
        text = choice["message"]["content"]
        finish = choice["finish_reason"]
    except (ValueError, AttributeError, TypeError, IndexError, KeyError):
        require(outcome == "invalid" and "data" not in reply, "invalid envelope")
        return
    require(text == reply["text"] and reply["usage"] == envelope.get("usage") and
            finish == reply["finish_reason"], "changed model text")
    if finish != "stop":
        require(outcome == "truncated" and "data" not in reply, "wrong stop")
        return
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        require(outcome == "invalid" and "data" not in reply, "unparseable text")
        return
    expected = decode(dict(data=data), meta)
    require(expected.get("_outcome", "ok") == outcome and
            all(reply.get(k) == expected.get(k) for k in ("data", "nodes", "edges", "hit_limit", "error")),
            "wrong object normalization")


def previous(archive, jobs):
    """Read just the selected 24 original requests from the authenticated public ZIP without extracting it."""
    require(catalog()["files"][SOURCE]["sha256"] == EARLIER == log.sha(archive), "wrong GPU ZIP")
    prefix = "experiments/016/still_storage/.local/runs/transfer-v1/"
    with ZipFile(archive) as z:
        files = {name[len(prefix):]: (sha, size) for name, sha, size in json.loads(z.read("index.json"))
                 if name.startswith(prefix)}

        def read(name):
            h, n = files[name]
            buf = z.read("sha256/" + h)
            require(len(buf) == n and log.digest(buf) == h, name)
            return buf

        tasks = {x["task_id"]: x for x in map(json.loads, read("tasks.jsonl").splitlines())}
        records = []
        for tid, (m, spec, _) in sorted(jobs.items()):
            if not tid.startswith("Q/12/"):
                continue
            task = tasks["OQ/" + m["photo"]]
            aid = task["selected_attempt_id"]
            root = "raw/" + aid[:2] + "/" + aid + "/"
            old = json.loads(read(root + "output.json"))
            require(task["state"] == "finished" and task["outcome"] == old["outcome"] == "ok"
                    and json.loads(read(root + "input.json")) == spec, "earlier GPU control")
            check_response(read(root + "response.bin"), old, m)
            r = old["result"]
            records.append(dict(task=tid, original=task["task_id"], attempt=aid, payload=m["payload"],
                                response=r["response_sha256"], text=log.digest(r["text"].encode()),
                                normalized=log.digest(r["nodes"]), number=len(r["nodes"])))
    require(len(records) == 24, "GPU control count")
    return dict(source=SOURCE, sha256=EARLIER, records=records)


def config(frozen, threads):
    cfg = locate.config(frozen, threads)
    files = [PLAN, PRIOR, DIR / "PLAN.md", Path(__file__), Path(pools.__file__), Path(locate.__file__),
             EX / "016/staged.py", EX / "016/recognition.py", EX / "015/detector_extras.py"]
    for p in files:
        cfg["files"][p.resolve().relative_to(ROOT).as_posix()] = log.sha(p)
    return dict(cfg, subtrial="inventory")


def header(folder, cfg):
    return dict(schema_version=1, experiment="016-cpu-inventory", run_id=folder.name,
                config_sha256=log.digest(cfg), config=cfg)


def prepare(folder, cfg, jobs):
    meta = header(folder, cfg)
    name = folder / "manifest.json"
    if not name.exists():
        require(not any(p.name != "writer.lock" for p in folder.iterdir()), "nonempty trial")
        log.write(name, dict(meta, created=log.utc(), python=platform.python_version(), system=platform.platform()))
    saved = log.read(name)
    require(all(saved.get(k) == value for k, value in meta.items()), "changed execution settings")
    j = log.Journal(folder, meta["config_sha256"])
    for tid, (m, _, _) in jobs.items():
        j.plan(tid, tid.rsplit("/", 1)[0], "inventory", m["photo"], inputs=[m["image"], m["payload"]], meta=m)
    require(j.tasks.keys() == jobs.keys(), "different task set")
    for task in j.tasks.values():
        if task["state"] == "finished":
            j.verify(task)
    j.snapshot()
    return j


def infer(j, jobs, threads):
    for model in MODELS:
        work = [(key, job) for key, job in jobs.items() if job[0]["model"] == model
                and j.tasks[key]["state"] in ("planned", "running")]
        if not work:
            continue
        with server(model, j.folder, threads) as service:
            j.append("checks", stage=model, event="start", server=service.folder.name, remaining=len(work))
            for tid, (m, spec, raw) in work:
                def call(path):
                    result = service.call(path, spec, raw, "inventory")
                    require(result["payload_sha256"] == m["payload"], "different request")
                    return decode(result, m)
                j.execute(tid, spec, call, cacheable=False)
                print(tid, j.tasks[tid]["outcome"], flush=True)
        j.append("checks", stage=model, event="end")
    j.snapshot()


def verify(folder, cfg, jobs):
    head = log.read(folder / "manifest.json")
    require(all(head.get(k) == value for k, value in header(folder, cfg).items()), "settings differ")
    saved = {}
    for r in log.stream_rows(folder / "artifacts.jsonl"):
        path = folder / r["path"]
        require(path.resolve() == path and path.is_relative_to(folder) and path.stat().st_size == r["size"]
                and log.sha(path) == r["sha256"], "changed record")
        saved[path] = r
    tasks = {r["task_id"]: r for r in log.stream_rows(folder / "tasks.jsonl")}
    ends = {r["attempt_id"]: r for r in log.stream_rows(folder / "attempts.jsonl") if r["event"] == "end"}
    require(tasks.keys() == jobs.keys(), "wrong inventory tasks")
    results = []
    for key, (m, spec, raw) in jobs.items():
        task = tasks[key]
        require(task["state"] == "finished" and task["meta"] == m and task["config_sha256"] == head["config_sha256"]
                and task["input_artifact_ids"] == [m["image"], m["payload"]], "unfinished or changed inventory")
        aid = task["selected_attempt_id"]
        path = selected(folder, task)
        output = log.read(path / "output.json")
        end = ends[aid]
        require(end["task_id"] == key and end["outcome"] == task["outcome"] == output["outcome"]
                and log.digest([head["config_sha256"], spec]) == task["request_sha256"]
                == output["request_sha256"] == end["request_sha256"], "selected attempt differs")
        require({path / "input.json", path / "output.json"} <= saved.keys()
                and log.read(path / "input.json") == spec and log.digest(raw) == m["image"]
                and payload_sha(spec, raw) == m["payload"], "input differs")
        reply = output.get("result") or {}
        body = path / "response.bin"
        require(not reply or body in saved, "untracked answer")
        check_response(body.read_bytes() if reply else b"", output, m)
        ok = task["outcome"] == "ok"
        results.append(dict(task=key, attempt=aid, outcome=task["outcome"], nodes=reply["nodes"] if ok else [],
                            hit_limit=reply.get("hit_limit") if ok else None, finish=reply.get("finish_reason"),
                            more=reply["data"]["more"] if ok else None, reason=reply.get("error") or output.get("error"),
                            text=log.digest(reply["text"].encode()) if isinstance(reply.get("text"), str) else None,
                            response=reply.get("response_sha256"), seconds=reply.get("seconds"),
                            tokens=reply.get("usage"), payload=m["payload"]))
    return results


def evaluate(folder, cfg, jobs):
    calls = verify(folder, cfg, jobs)
    old = {r["task"]: r for r in log.read(PRIOR)["records"]}
    controls = []
    for r in calls:
        key = r["task"]
        if key.startswith("Q/12/"):
            prior = old[key]
            require(prior["payload"] == r["payload"], "different GPU control")
            controls.append(dict(task=key, original_attempt=prior["attempt"], attempt=r["attempt"],
                                 same_text=prior["text"] == r["text"],
                                 same_result=r["outcome"] == "ok" and prior["normalized"] == log.digest(r["nodes"]),
                                 original_count=prior["number"], count=len(r["nodes"])))
    require(len(controls) == len(old) == 24, "GPU comparison")
    catalog = src.inputs()
    merged = pools.prepare(catalog, calls)
    scores = pools.compare(merged)
    base_plan = log.read(src.PLAN)
    baseline = locate.score.references(catalog, base_plan)
    for i, ref in baseline.items():
        require(scores["rows"]["D/" + i]["where"] == ref["original"] and
                merged["D/" + i]["case"]["shown"] == base_plan["cases"][i]["shown"],
                "DINO location trial differs")
    return dict(config_sha256=log.digest(cfg), calls=calls, controls=controls, **scores)


def compare_plan(frozen, jobs):
    require(log.read(PLAN) == frozen, "changed design")
    ref = log.read(PRIOR)
    records = {r["task"]: r["payload"] for r in ref["records"]}
    require(ref["sha256"] == EARLIER and records == {k: m["payload"] for k, (m, _, _) in jobs.items()
                                                     if k.startswith("Q/12/")}, "changed earlier trial")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", nargs="?")
    cli.add_argument("--threads", type=int, default=4)
    cli.add_argument("--compare", action="store_true", help="verify the published first table")
    steps = cli.add_mutually_exclusive_group()
    steps.add_argument("--record", type=Path, help="record the design and control hashes from the original public ZIP")
    steps.add_argument("--check-zip", type=Path, help="check the 24 earlier responses inside the public ZIP")
    steps.add_argument("--prepare-only", action="store_true")
    steps.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    require(not args.compare or (args.verify and args.label == "first"), "use first --verify --compare")
    frozen, jobs = design()
    if args.record or args.check_zip:
        require(args.label is None, "ZIP audit does not generate")
        older = previous(args.record or args.check_zip, jobs)
        for p, obj in ((PLAN, frozen), (PRIOR, older)):
            locate.materialize(p, (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode(),
                               args.record is not None)
        print("verified", len(older["records"]), "GPU controls")
    compare_plan(frozen, jobs)
    print("verified", len(jobs), "image-only requests", log.digest(frozen), flush=True)
    if not args.label and not (args.verify or args.prepare_only):
        return
    require(re.fullmatch("[A-Za-z0-9_-]{1,18}", args.label or "") and args.threads > 0, "label or threads")
    folder = OUTPUT / ("cpu-inventory-" + args.label)
    require(folder.resolve() == folder, "redirected trial")
    if args.verify:
        threads = log.read(folder / "manifest.json")["config"]["threads"]
        report = evaluate(folder, config(frozen, threads), jobs)
    else:
        with log.lock(OUTPUT / "runner.lock"), log.lock(folder / "writer.lock"):
            setup({"Q", "G", "cpu"}, offline=True)
            cfg = config(frozen, args.threads)
            journal = prepare(folder, cfg, jobs)
            if args.prepare_only:
                return
            infer(journal, jobs, args.threads)
            report = evaluate(folder, cfg, jobs)
            locate.materialize(folder / "comparison.json", log.packed(report) + b"\n", True)
    require(log.read(folder / "comparison.json") == report, "different saved comparison")
    if args.compare:
        locate.materialize(DIR / "totals.tsv", pools.table(report), False)
    print("verified", len(report["calls"]), "detections,", len(report["pools"]), "graphs")
    print("text matches", sum(r["same_text"] for r in report["controls"]), "/ 24")
    print("comparison", log.digest(report), "table", log.digest(pools.table(report)))


if __name__ == "__main__":
    main()
