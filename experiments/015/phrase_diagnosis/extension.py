"""Post-hoc experiment on dev40. Only the explicit D action uses the shared GPU."""
import argparse
from collections import Counter
import gzip
import io
import os
import sys

from PIL import Image

from rank import (EXP, HERE, OUT, ROOT, RUN, Snapshot, d, digest, dx, key, load, order,
                  packed, prefix, raw, read, require, sha)
import run_detector
from sg_log import Journal, lock, utc, write

NAME = "spatial-v1"
PLAN = HERE/"preflight"/NAME
DEST = HERE/".local"/"runs"/NAME
NEW_PAIR_QUERIES = 2040


def split(row):
    """Slots in the fixed spatial arm, paired to the exact source regions, not their ordinal."""
    base = row["rank"]["hash"][:6]
    choices = row["rank"]["spatial"][:6]
    require(len(set(choices)) == 6 and set(base) == set(row["subset"]), "bad pair plan")
    return [(j, pair, base.index(pair) if pair in base else None) for j, pair in enumerate(choices)]


def request(query, image, assets):
    return dict(model="Grounding DINO Tiny", query=query, image_sha256=image,
                weights_manifest_sha256=assets, detector_format=1)


def tid(ident, slot, direction, pred):
    return f"spatial/{ident}/{slot}-{direction}-{pred}"


def batches(s, source, row, assets):
    ident = source["id"]
    data = (ROOT/source["path"]).read_bytes()
    require(row["id"] == ident and digest(data) == row["source"] == source["sha256"], "wrong image")
    base = "D00/" + ident
    nodes = s.result(base, True)["nodes"]
    require(nodes == row["nodes"] and digest(s.result("V03/"+ident, True)) == row["result"], "source drift")
    require(order(ident, nodes, dx.rules(nodes)) == (row["rank"], row["pairs"]), "selection changed")
    ids = {n["id"]: n for n in nodes}
    with Image.open(io.BytesIO(data)) as src:
        image = src.convert("RGB")
    for slot, pair, old_slot in split(row):
        a, b = [ids[k] for k in row["pairs"][pair]["ids"]]
        require(key(a["id"], b["id"]) == pair, "incorrect IDs")
        rect = dx.crop_rectangle(image.size, [a["bbox"], b["bbox"]], .05)
        crop = dx._region(image, rect)
        image_hash = digest(crop)
        for direction, (x,y) in enumerate(((a,b), (b,a))):
            for pred in (*dx.PREDICATES, "and"):
                query = f"a {x['label']} {pred} a {y['label']}."
                req = request(query, image_hash, assets)
                ref = None
                if old_slot is not None:
                    old = f"V03/{ident}/{old_slot}-{direction}-{pred}"
                    task = s.tasks[old]
                    require(task["meta"]["pair"] == [x["id"], y["id"]] and
                            task["meta"]["rect"] == list(rect) and s.load(old, True) == req,
                            "prior input differs")
                    result, path = raw(s, old, crop, query)
                    require(sha(path) == result["raw_sha256"] ==
                            row["subset"][pair]["scores"][direction][pred]["raw_sha256"], "prior array")
                    ref = dict(kind="same_pair", task=old, attempt=task["selected_attempt_id"],
                               response=task["response_artifact_id"], raw=result["raw_sha256"])
                plan = dict(task=tid(ident, slot, direction, pred), ident=ident, slot=slot, pair=pair,
                            order=[x["id"], y["id"]], rect=list(rect), query=query,
                            image_sha256=image_hash, source=source["sha256"],
                            base=s.tasks[base]["response_artifact_id"], request=digest(req), ref=ref)
                yield plan, crop


def compile_plan():
    frozen, rows = load()
    require(sha(OUT/"frozen.json") == "2083eea5955848de4ef6d4e2b4bd09f2c3f10de12168027ff7369be29f84fb5e",
            "use the original dev40 ranks")
    s = Snapshot(RUN)
    require(s.fp == frozen["config"] and s.config["phase"] == "dev40", "different development run")
    prior = {k:t for k,t in s.tasks.items() if t["condition_id"] in ("D00", "V03")
             and t["stage"] in ("dino_query", "dino_postprocess")}
    require(digest(prior) == frozen["tasks"], "different source tasks")
    for a in prefix(s.folder/"artifacts.jsonl"):
        if a["task_id"] in prior:
            s.artifacts[a["artifact_id"]] = a
    assets = sha(d.ASSETS)
    jobs, crops = {}, {}
    for src, row in zip(s.config["sources"], rows, strict=True):
        for job, crop in batches(s, src, row, assets):
            require(job["task"] not in jobs, "duplicate task")
            jobs[job["task"]] = job
            crops[job["image_sha256"]] = crop
    missing = [j for j in jobs.values() if not j["ref"]]
    require(len(missing) == NEW_PAIR_QUERIES and len(jobs) == 2400 and
            len({(j["ident"], j["pair"]) for j in missing}) == 204, "unexpected overlap")
    old_requests = {t["request_sha256"]: k for k, t in sorted(prior.items())
                    if k.startswith("V03/") and t["stage"] == "dino_query" and t["state"] == "finished"}
    for j in missing:
        req = request(j["query"], j["image_sha256"], assets)
        old = old_requests.get(digest([s.fp, req]))
        if old is None:
            continue
        # An identical JPEG and prompt can arise from different node pairs. Reuse
        # only the raw tensor and score it against the *new* pair's crop coordinates.
        require(s.load(old, True) == req, "same fingerprint, different request")
        pred, path = raw(s, old, crops[j["image_sha256"]], j["query"])
        require(sha(path) == pred["raw_sha256"], "bad prior array")
        task = s.tasks[old]
        j["ref"] = dict(kind="same_input", task=old, attempt=task["selected_attempt_id"],
                        response=task["response_artifact_id"], raw=pred["raw_sha256"])
    todo = [j for j in missing if not j["ref"]]
    files = [HERE/"extension.py", HERE/"rank.py", EXP/"detector.py", EXP/"detector_extras.py",
             EXP/"evaluate_core.py", EXP/"run_core.py", EXP/"run_detector.py", EXP/"sg_log.py"]
    cfg = dict(phase="dev40", original=s.run_id, source_config=s.fp, source_tasks=frozen["tasks"],
               ranks=frozen["ranks"], rule="spatial", per_image=6, total=len(jobs), prior=360,
               other_prior=NEW_PAIR_QUERIES-len(todo), new=len(todo), unique=len({j["request"] for j in todo}),
               assets=assets,
               work=digest(list(jobs.values())), code={p.name: sha(p) for p in files})
    require((cfg["new"], cfg["unique"], cfg["other_prior"]) == (2010, 1980, 30), "unexpected duplicate set")
    return cfg, jobs, crops, s, rows


def preflight(save=False):
    config, jobs, crops, source, rows = compile_plan()
    lines = b"".join(packed(j)+b"\n" for j in jobs.values())
    files = {"plan.json": packed(config)+b"\n", "requests.jsonl.gz": gzip.compress(lines, mtime=0)}
    if save:
        PLAN.mkdir(parents=True, exist_ok=False)
    for name, blob in files.items():
        if save:
            with (PLAN/name).open("xb") as f:
                f.write(blob)
        require((PLAN/name).read_bytes() == blob, "changed preflight " + name)
    print("development", NAME, "config", digest(config), "new", config["new"],
          "unique", config["unique"], "prior", config["prior"], "+", config["other_prior"], flush=True)
    return config, jobs, crops, source, rows


def register(j, jobs):
    for t, job in jobs.items():
        if not job["ref"]:
            j.plan(t, "spatial", "dino_query", job["ident"],
                   inputs=[job["source"], job["base"], job["image_sha256"]], meta=job)
    require(set(j.tasks) == {t for t, job in jobs.items() if not job["ref"]}, "wrong task set")


def open_run(config, jobs, folder):
    manifest = folder/"manifest.json"
    fixed = dict(run_id=folder.name, experiment="015", phase="dev40", config=config, config_sha256=digest(config))
    if not manifest.exists():
        write(manifest, dict(fixed, created=utc()))
    existing = read(manifest)
    require(all(existing[k] == v for k, v in fixed.items()), "changed manifest")
    journal = Journal(folder, fixed["config_sha256"])
    register(journal, jobs)
    return journal


def execute(j, jobs, crops, factory, budget=None):
    """No call for a borrowed prediction, a completed task or a cache hit."""
    model = None
    def get():
        nonlocal model
        if model is None:
            model = factory()
            j.append("detector_environment", **model.environment)
        return model

    count = 0
    for t, plan in jobs.items():
        if plan["ref"] or j.tasks[t]["state"] not in ("planned", "running"):
            continue
        if budget is not None and count >= budget:
            break
        crop = crops[plan["image_sha256"]]
        req = request(plan["query"], digest(crop), sha(d.ASSETS))
        require(digest(req) == plan["request"], "different request " + t)
        run_detector._query(j, get, t, crop, plan["query"], crop=True)
        count += 1
        if count % 50 == 0:
            print(t, j.snapshot()["outcomes"], flush=True)
    return count


def run(config, jobs, crops, infer, budget):
    require(DEST.resolve() == DEST, "unexpected run destination")
    with lock(DEST/"writer.lock"):
        journal = open_run(config, jobs, DEST)
        print(journal.snapshot(), flush=True)
        if not infer:
            return
        from run_core import monitor
        with lock(ROOT/".local/scenegraph.gpu.lock"):
            journal.append("checks", stage="D", event="start", pid=os.getpid(), argv=sys.argv)
            try:
                with monitor(journal, "D"):
                    execute(journal, jobs, crops, d.Detector, budget)
            except BaseException as e:
                journal.append("checks", stage="D", event="error", message=str(e))
                raise
            else:
                journal.append("checks", stage="D", event="end")
            finally:
                print(journal.snapshot(), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("freeze", "check", "prepare", "status", "D"))
    p.add_argument("--budget", type=int)
    args = p.parse_args()
    if args.budget is not None and (args.action != "D" or args.budget <= 0):
        p.error("positive --budget only with D")
    cfg, jobs, crops, _, _ = preflight(args.action == "freeze")
    if args.action in ("prepare", "D"):
        run(cfg, jobs, crops, args.action == "D", args.budget)
    if args.action == "status":
        snapshot = Snapshot(DEST)
        require(snapshot.fp == digest(cfg), "different run")
        print(Counter(t.get("outcome", t["state"]) for t in snapshot.tasks.values()))
