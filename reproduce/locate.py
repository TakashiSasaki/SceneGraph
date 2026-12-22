"""Verify or rerun the 24-photo, first-link, CPU-only location experiment."""
import argparse
import json
import platform
from pathlib import Path
import re

from cpu_fixed import OUTPUT, log, models, server, setup, selected, require
import locate_inputs as src
from locate_inputs import DIR, PLAN, ROOT, HERE, S, EX, MODELS
import locate_score as score


def config(frozen, threads):
    files = src.SOURCES + [
        PLAN, DIR/"PLAN.md", Path(__file__).resolve(), Path(src.__file__), Path(score.__file__),
        S/"metric.py", S/"panel.py", S/"vocabulary/relations.py", EX/"016/render3d_eval/scoring.py",
        EX/"016/render3d_eval/reference.py", EX/"015/vision.py", EX/"015/sg_log.py",
        EX/"015/isolation/replay.py", HERE/"storage_case.py", HERE/"models.py", HERE/"cpu-files.json",
        HERE/"cpu_probe.py", HERE/"cpu_fixed.py", HERE/"cpu_still.py",
    ]
    pins = {p.relative_to(ROOT).as_posix(): log.sha(p) for p in files}
    weights = {p.relative_to(ROOT).as_posix(): m["sha256"] for k, p, m in models() if k in MODELS}
    return dict(threads=threads, device="cpu", order=list(MODELS), files=pins, weights=weights,
                design=log.digest(frozen), source=frozen["source"])


def header(folder, cfg):
    return dict(schema_version=1, experiment="016-cpu-locate", run_id=folder.name,
                config_sha256=log.digest(cfg), config=cfg)


def prepare(folder, cfg, jobs):
    meta = header(folder, cfg)
    manifest = folder/"manifest.json"
    if not manifest.exists():
        require(not any(p.name != "writer.lock" for p in folder.iterdir()), "nonempty trial")
        log.write(manifest, dict(**meta, created=log.utc(), python=platform.python_version(), system=platform.platform()))
    saved = log.read(manifest)
    require(all(saved.get(k) == v for k, v in meta.items()), "different source or settings, use another label")
    j = log.Journal(folder, meta["config_sha256"])
    for tid, (m, _, _) in jobs.items():
        j.plan(tid, tid.rsplit("/", 1)[0], "location", m["photo"], inputs=[m["image"], m["payload"]], meta=m)
    require(j.tasks.keys() == jobs.keys(), "different task set")
    for task in j.tasks.values():
        if task["state"] == "finished":
            j.verify(task)
    j.snapshot()
    return j


def decode(reply, meta, case):
    if "_outcome" not in reply:
        try:
            reply["choice"] = src.validate(reply["data"], meta, case)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            reply.update(_outcome="invalid", error=str(exc))
    return reply


def infer(j, frozen, jobs, threads):
    for model in MODELS:
        pending = [(tid, x) for tid, x in jobs.items() if x[0]["model"] == model
                   and j.tasks[tid]["state"] in ("planned", "running")]
        if not pending:
            continue
        with server(model, j.folder, threads) as srv:
            j.append("checks", stage=model, event="start", server=srv.folder.name, remaining=len(pending))
            for tid, (m, spec, raw) in pending:
                def call(path):
                    response = srv.call(path, spec, raw, "location")
                    require(response["payload_sha256"] == m["payload"], "request changed")
                    return decode(response, m, frozen["cases"][m["photo"]])
                j.execute(tid, spec, call, cacheable=False)
                print(tid, j.tasks[tid]["outcome"], flush=True)
        j.append("checks", stage=model, event="end")
    j.snapshot()


def check_body(path, output, meta, case):
    """Use the raw HTTP body as the source of labels and links, including invalid ones."""
    r = output.get("result") or {}
    outcome = output["outcome"]
    if not r:
        require(outcome in ("failed", "interrupted") and output["error"], "missing response")
        return None
    body = (path/"response.bin").read_bytes()
    require(log.digest(body) == r["response_sha256"] and meta["payload"] == r["payload_sha256"] and
            r["server"].startswith(meta["model"]+"-") and r.get("_outcome", "ok") == outcome,
            "wrong reply, model or payload")
    if not 200 <= r["http_status"] < 300:
        require(outcome == "http_error", "unaccounted HTTP error")
        return None
    try:
        message = json.loads(body)
        entry = message["choices"][0]
        text = entry["message"]["content"]
    except (KeyError, ValueError, IndexError, TypeError):
        require(outcome == "invalid" and "data" not in r, "invalid response envelope")
        return None
    require(r["text"] == text and r["finish_reason"] == entry["finish_reason"]
            and r["usage"] == message["usage"], "changed response content")
    if entry["finish_reason"] != "stop":
        require(outcome == "truncated" and "data" not in r, "wrong length outcome")
        return None
    try:
        parsed = json.loads(text)
    except (ValueError, TypeError):
        require(outcome == "invalid" and "data" not in r, "invalid JSON outcome")
        return None
    require(parsed == r["data"], "changed parsed output")
    checked = decode({"data": parsed}, meta, case)
    require(checked.get("_outcome", "ok") == outcome and checked.get("choice") == r.get("choice") and
            checked.get("error") == r.get("error"), "decision differs from response")
    return checked.get("choice")


def verify(folder, cfg, frozen, jobs):
    head = log.read(folder/"manifest.json")
    require(all(head.get(k) == value for k, value in header(folder, cfg).items()), "different configuration")
    saved = set()
    for item in log.stream_rows(folder/"artifacts.jsonl"):
        path = (folder/item["path"]).resolve()
        require(path.is_relative_to(folder) and path.stat().st_size == item["size"]
                and log.sha(path) == item["sha256"], "changed record")
        saved.add(path)
    tasks = {r["task_id"]: r for r in log.stream_rows(folder/"tasks.jsonl")}
    require(tasks.keys() == jobs.keys(), "wrong task list")
    ends = {r["attempt_id"]: r for r in log.stream_rows(folder/"attempts.jsonl") if r["event"] == "end"}
    calls = []
    for tid, (meta, spec, raw) in jobs.items():
        task = tasks[tid]
        require(task["state"] == "finished" and task["meta"] == meta and task["config_sha256"] ==
                head["config_sha256"] and task["input_artifact_ids"] == [meta["image"], meta["payload"]],
                "unfinished or altered task")
        path = selected(folder, task)
        output = log.read(path/"output.json")
        aid = task["selected_attempt_id"]
        last = ends[aid]
        require(last["task_id"] == tid and last["outcome"] == task["outcome"] == output["outcome"] and
                task["request_sha256"] == output["request_sha256"] == last["request_sha256"] ==
                log.digest([head["config_sha256"], spec]), "wrong selected attempt")
        require({path/"input.json", path/"output.json"} <= saved and log.read(path/"input.json") == spec and
                log.digest(raw) == meta["image"] and src.payload_sha(spec, raw) == meta["payload"], "wrong input")
        r = output.get("result") or {}
        if r:
            require(path/"response.bin" in saved, "unregistered HTTP reply")
        choice = check_body(path, output, meta, frozen["cases"][meta["photo"]])
        calls.append(dict(task=tid, attempt=aid, outcome=task["outcome"], choice=choice,
                          reason=r.get("error") or output.get("error"), seconds=r.get("seconds"),
                          tokens=r.get("usage"), payload=meta["payload"], response=r.get("response_sha256")))
    return calls


def evaluate(folder, cfg, panel, frozen, jobs):
    calls = verify(folder, cfg, frozen, jobs)
    return dict(config_sha256=log.digest(cfg), calls=calls, **score.compare(panel, frozen, calls))


def materialize(path, body, write):
    require(path.resolve() == path, "redirected output")
    if write and not path.exists():
        with path.open("xb") as dest:
            dest.write(body)
    require(path.read_bytes() == body, "different record "+path.name)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", nargs="?")
    cli.add_argument("--threads", type=int, default=4)
    cli.add_argument("--compare", action="store_true", help="also check the published first-run table")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--save-design", action="store_true")
    modes.add_argument("--verify", action="store_true")
    modes.add_argument("--prepare-only", action="store_true")
    args = cli.parse_args()
    require(not args.compare or (args.verify and args.label == "first"), "use first --verify --compare")
    panel = src.inputs()
    frozen, jobs = src.design(panel)
    if args.save_design and not PLAN.exists():
        materialize(PLAN, (json.dumps(frozen, indent=2, ensure_ascii=False, sort_keys=True)+"\n").encode(), True)
    require(log.read(PLAN) == frozen and len(jobs) == 140, "changed plan")
    print("confirmed", len(frozen["cases"]), "photos", len(frozen["cells"]), "conditions", len(jobs),
          "requests", log.digest(frozen), flush=True)
    if args.save_design or (args.label is None and not (args.verify or args.prepare_only)):
        return
    require(re.fullmatch("[A-Za-z0-9_-]{1,21}", args.label or "") and args.threads > 0, "bad label or threads")
    folder = OUTPUT / ("cpu-locate-"+args.label)
    require(folder.resolve() == folder, "redirected trial")
    if args.verify:
        threads = log.read(folder/"manifest.json")["config"]["threads"]
        report = evaluate(folder, config(frozen, threads), panel, frozen, jobs)
    else:
        with log.lock(OUTPUT/"runner.lock"), log.lock(folder/"writer.lock"):
            setup({"Q", "G", "cpu"}, offline=True)
            cfg = config(frozen, args.threads)
            journal = prepare(folder, cfg, jobs)
            if args.prepare_only:
                return
            infer(journal, frozen, jobs, args.threads)
            report = evaluate(folder, cfg, panel, frozen, jobs)
            materialize(folder/"comparison.json", log.packed(report)+b"\n", True)
    require(log.read(folder/"comparison.json") == report, "different saved comparison")
    table = score.table(report["rows"])
    if args.compare:
        materialize(DIR/"trials.tsv", table, False)
    print("verified", len(report["calls"]), "attempts,", len(report["rows"]), "evaluations")
    print("table", log.digest(table), "comparison", log.digest(report))


if __name__ == "__main__":
    main()
