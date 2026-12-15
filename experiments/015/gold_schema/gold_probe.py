"""Post-hoc locked-label, locked-box P diagnostic. Only run starts inference."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import requests

from gold_plan import (HERE, TRIAL, ROOT, DEST, EXPERIMENT, SPLITS, SOURCE_KEYS,
                       scoring, protocol, send, digest, lines, packed, read, require, sha, vision, write)
from gold_scores import replay, tables
from sg_log import Journal, lock, utc
from run_core import monitor, check_model_files


def offline(work):
    """Exercise both branches with requests' real serializer and previous HTTP replies, no connection."""
    local = HERE/".local"
    local.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=local) as tmp:
        for j in work:
            folder = Path(tmp)/str(j["ticket"]["ordinal"])
            def post(url, **opts):
                response = requests.Response()
                response.status_code = 200
                response._content = j["raw_path"].read_bytes()
                response.request = requests.Request("POST", url, data=opts["data"], headers=opts["headers"]).prepare()
                return response
            server = SimpleNamespace(m=j["model"], folder=folder, client=SimpleNamespace(post=post),
                                     url="http://localhost.invalid")
            server.call = lambda *a:vision.Server.call(server, *a)
            res = send(server, folder, j)
            require(server.client.post is post and res.get("_outcome","ok") == "ok"
                    and res["text"] == j["base"]["raw_text"]
                    and res["response_sha256"] == j["base"]["raw_sha256"]
                    and sha(folder/"wire.bin") == read(folder/"wire.json")["prepared_body_sha256"]
                    == j["ticket"]["transport"]["wire_sha256"], "offline body or reply mismatch")


def preflight(cfg, work, verify):
    records = lines(j["ticket"] for j in work)
    require(digest(records) == cfg["requests_sha256"], "changed plan")
    offline(work)
    original = [scoring.decorate(j["base"], SOURCE_KEYS) for j in work if j["ticket"]["slot"] == 1]
    summary = {}
    for m in "QG":
        for split in ("all", *SPLITS):
            rows = [r for r in original if r["model"] == m and split in ("all", r["split"])]
            summary[m+"/"+split] = scoring.counts(rows)
            print(m, split, len(rows), "correct", summary[m+"/"+split]["correct"],
                  "reverse", summary[m+"/"+split]["reverse"], flush=True)
    files = {"config.json":packed(cfg)+b"\n", "requests.jsonl":records,
             "original.jsonl":lines(original), "original_summary.json":packed(summary)+b"\n"}
    scoring.fix(HERE/"preflight", files, verify)
    print("verified originals and offline HTTP requests", len(original), len(work), cfg["requests_sha256"],
          flush=True)


def reserve(log, work):
    ids = [j["ticket"]["task_id"] for j in work]
    for j in work:
        t = j["ticket"]
        log.plan(t["task_id"], t["condition"], "P", t["ident"], inputs=scoring.inputs(j), meta=j["meta"])
    require(list(log.tasks) == ids, "task schedule mismatch")
    started = list(log.tries)
    # On resumption the earlier starts must form a prefix, with at most the last task interrupted.
    sequence = [task["task_id"] for task in log.tasks.values() if task["state"] != "planned"]
    require(sequence == ids[:len(sequence)] and (started == sequence or
            (sequence and started == sequence[:-1] and log.tasks[sequence[-1]]["state"] == "running"))
            and all(log.tasks[k]["state"] == "finished" for k in sequence[:-1])
            and all(log.tasks[k]["state"] in ("finished","running") for k in sequence),
            "non-prefix execution")


def execute(log, server, job):
    return log.execute(job["ticket"]["task_id"], job["req"], lambda f:send(server, f, job), cacheable=False)


def run(cfg, work):
    DEST.mkdir(parents=True, exist_ok=True)
    with lock(ROOT/".local/scenegraph.gpu.lock"), lock(DEST/"writer.lock"):
        require(check_model_files() == cfg["weights"], "runtime changed")
        manifest = DEST/"manifest.json"
        fixed = dict(run_id=TRIAL, experiment=EXPERIMENT, config=cfg, config_sha256=digest(cfg))
        if manifest.exists():
            saved = read(manifest)
            require(all(saved.get(k) == v for k,v in fixed.items()), "run changed")
        else:
            write(manifest, dict(fixed, created=utc()))
        log = Journal(DEST, digest(cfg))
        reserve(log, work)
        print(log.snapshot(), flush=True)
        for m in "QG":
            pending = [j for j in work if j["model"] == m and
                       log.tasks[j["ticket"]["task_id"]]["state"] in ("planned","running")]
            if not pending:
                continue
            with monitor(log, m), vision.Server(m, DEST).running() as server:
                for i,j in enumerate(pending, 1):
                    execute(log, server, j)
                    if i%10 == 0 or i == len(pending):
                        print(m, i, len(pending), log.snapshot()["outcomes"], flush=True)
        print(log.snapshot(), flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=["prepare","check","run","score"])
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    require(DEST.resolve() == DEST and (not args.verify or args.stage == "score"), "unexpected invocation")
    cfg, work = protocol()
    preflight(cfg, work, args.stage != "prepare")
    if args.stage in ("prepare","check"):
        return
    if args.stage == "run":
        run(cfg, work)
    trial = replay(DEST, cfg, work)
    files, summary = tables(cfg, work, trial)
    scoring.fix(HERE/"reports"/TRIAL, files, args.verify)
    print("verified", TRIAL, digest(files["summary.json"]), flush=True)
    for k,g in summary.items():
        scores, drift = g["scores"], g["contrasts"]["original__repeat"]
        print(k, "correct (original repeat subject_first)", *(r["correct"] for r in scores.values()),
              "unchanged request edge changes", drift["rates"]["edges_changed"], flush=True)


if __name__ == "__main__":
    main()
