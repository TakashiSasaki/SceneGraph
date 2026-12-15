"""Only the two development runs. No server, model, write lock or unfiltered image-label CSV."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
AUDIT = HERE.parent
PREV = AUDIT / "reports/dev-v1"
sys.path.insert(0, str(AUDIT))
from sources import (CLASSES, DEV, EXP, ROOT, core, det, digest, hashed, packed,
                     read, require, sha, source_ids, state, stream_rows)
from audit import TYPES, tabulate
import detector
import detector_extras as dx
import vision

RUNS = {
    "dev8-v1": "c7370c561f1a8789cad8e29bd7b5b9290629dfc48aa407e0ad68c9769cb573b3",
    "dev40-v1": "9868db5711953ed83c842845f05663dd88d46c192313d64475b50fba4d2cc47a",
}
PRIOR_HASH = "879bca39dfa3c2eef9b35a2cfe35a563f9f1d26a6e865b066947cca049b734d9"
GROUPS = tuple(f"D0{i}" for i in range(9))
MODELS = ("OQ", "OG", "JQ", "JG")
METHODS = (*det.VARIANTS, *MODELS)
PROGRAMS = [HERE / "archive_current.py", HERE / "compare.py", AUDIT / "sources.py", AUDIT / "audit.py"]
PROGRAMS += [EXP / f for f in ("evaluate_core.py", "evaluate_detector.py", "graphs.py", "sg_log.py",
                              "vision.py", "detector.py", "detector_extras.py")]


def pinned():
    require(sha(PREV / "receipt.json") == PRIOR_HASH, "prior development receipt changed")
    old = read(PREV / "receipt.json")
    require(old["classes"] == CLASSES == list(detector.CLASSES), "different vocabulary")
    for f in ("classes.tsv", "summary.tsv", "nodes.tsv"):
        require(sha(PREV / f) == old["hashes"][f], "prior results changed " + f)
    for p in (DEV / "dev8.jsonl", DEV / "dev40.jsonl", EXP.parent / "003/config.json",
              AUDIT / "sources.py", AUDIT / "audit.py"):
        require(sha(p) == old["files"][p.relative_to(ROOT).as_posix()], "prior source changed " + p.name)
    return old


def rows(name):
    with (PREV / name).open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f, delimiter="\t")


def classify(k, annotations):
    # Main: previous conservative state. Additional narrow view: exact human image labels alone.
    checks = annotations["human_labels"]
    require(all(core.norm(c["description"]) == k and c["confidence"] in (0, 1)
                for c in checks), "invalid verification label")
    current, negative, _ = state(k, checks, annotations["box_lines"] or annotations["vrd_lines"]
                                 or annotations["selected"])
    require([v["line"] for v in negative] == annotations["negative_lines"]
            and [v["line"] for v in checks if v["confidence"] == 1] == annotations["positive_lines"]
            and current == annotations["state"], "prior label assignment changed")
    direct = [v for v in checks if v["description"].casefold() == k]
    exact = state(k, direct, [])[0]
    return current, exact


def references(images):
    ids = {r["id"] for r in images}
    allowed = {r["id"] for r in stream_rows(DEV / "dev40.jsonl")}
    sub = {r["id"] for r in stream_rows(DEV / "dev8.jsonl")}
    require(len(allowed) == 40 and len(sub) == 8 and ids in (sub, allowed), "non-development scope")
    result = {}
    for line, r in enumerate(rows("classes.tsv"), 2):
        i, k = r["image"], r["label"]
        require(k in CLASSES and i in allowed and (i in sub) == (r["dev8"] == "1")
                and (i, k) not in result, "bad development image/label")
        fields = {f: json.loads(r[f]) for f in ("negative_lines", "positive_lines", "box_lines", "vrd_lines",
                                                "selected", "human_labels")}
        main, exact = classify(k, dict(state=r["state"], **fields))
        result[i, k] = dict(state=main, direct=exact, line=line, **fields)
    require(len(result) == 400, "missing development labels")
    return {key: v for key, v in result.items() if key[0] in ids}


def task_ids(i):
    return {**{g: g+"/"+i for g in GROUPS}, **{m: source_ids(m, i)[0] for m in MODELS}}


def pending(snapshot, images):
    missing = Counter()
    for r in images:
        for method, tid in task_ids(r["id"]).items():
            status = snapshot.status(tid, False)
            if status in core.PENDING:
                missing[method+"/"+status] += 1
    return missing


def snapshot(run):
    require(run in RUNS, "development only")
    folder = EXP / "runs" / run
    require(folder.resolve() == folder, "run path redirected")
    s = core.Snapshot(folder)
    phase = run.split("-")[0]
    require(s.run_id == run and s.fp == RUNS[run] and s.config["phase"] == phase, "wrong scope or manifest")
    images = list(stream_rows(DEV / (phase+".jsonl")))
    require(len(images) == {"dev8": 8, "dev40": 40}[phase], "bad set size")
    for p, item in zip(images, s.config["sources"], strict=True):
        path = EXP.parent / "003/images" / (p["id"] + ".jpg")
        require(p["id"] == item["id"] and (DEV / p["path"]).resolve() == path == (ROOT / item["path"]).resolve()
                and p["sha256"] == item["sha256"] == sha(path), "wrong photo")
    for f in ("detector.py", "vision.py", "sg_log.py"):
        require(sha(EXP / f) == s.config["code"][f], "changed inference code " + f)
    return s, images


def verified_files(s, tid):
    """Read every stored artifact used by this stage, including raw model responses."""
    t = s.tasks[tid]
    physical = t.get("reused_from", tid)
    record = s.tasks[physical]
    require(record["selected_attempt_id"] == t["selected_attempt_id"], "wrong reuse reference")
    result = {}
    for aid in record["output_artifact_ids"]:
        a = s.artifacts[aid]
        p = (s.folder / a["path"]).resolve()
        require(p.is_relative_to(s.folder) and a["task_id"] == physical
                and a["attempt_id"] == record["selected_attempt_id"], "artifact ownership")
        raw = p.read_bytes()
        require(p.name not in result and len(raw) == a["size"] and digest(raw) == a["sha256"],
                "artifact changed " + tid)
        result[p.name] = raw
    return result


def require_prompt(req, p, method, files, pred):
    model, joint = method[1], method[0] == "J"
    prompt, schema = vision.detection(model, joint)
    require(req["model"] == model and req["image_sha256"] == p["sha256"]
            and req["prompt"] == prompt and req["schema"] == schema, "wrong detection prompt")
    require(pred["response_sha256"] == digest(files["response.bin"]), "raw VLM digest")
    choice = json.loads(files["response.bin"])["choices"][0]
    content = choice["message"]["content"]
    require(choice["finish_reason"] == pred["finish_reason"] == "stop"
            and content == pred["text"] and json.loads(content) == pred["data"]
            and vision.normalize(model, pred["data"], joint) == pred["nodes"], "VLM parse drift")


def request(s, tid, image, method=None):
    t = s.tasks[tid]
    require(t["unit_id"] == image["id"], "wrong image unit")
    if t["state"] not in ("finished", "reused"):
        return None
    files = verified_files(s, tid)
    req = s.load(tid, request=True)
    data = s.load(tid)
    if s.status(tid, True) != "ok":
        return None
    require(t["outcome"] == "ok", "a later failure cannot replace a success")
    if method in MODELS:
        require_prompt(req, image, method, files, data)
    elif t["stage"] == "dino_query":
        require(req["query"] == data["query"] == t["meta"]["query"]
                and req["image_sha256"] == data["image_sha256"] == t["meta"]["image_sha256"]
                and data["raw_sha256"] == digest(files["raw.npz"]), "DINO raw query drift")
        if "rect" in t["meta"]:
            require(digest(files["crop.jpg"]) == data["image_sha256"], "DINO crop drift")
        else:
            require(image["sha256"] == data["image_sha256"], "DINO image drift")
    else:
        require(req["condition"] == method and req["tasks"] == t["parent_task_ids"]
                and req["responses"] == [s.tasks[a]["response_artifact_id"] for a in req["tasks"]],
                "postprocessing dependency mismatch")
    return data


def reproduce(p, data, predictions):
    """Rebuild postprocessing and crops offline from query responses, never call a detector."""
    i = p["id"]
    if data["D00"] is None:
        require(not any(data[g] is not None for g in GROUPS[1:]), "D00 missing")
        return
    raw = (DEV / p["path"]).read_bytes()
    base = [predictions[f"D00/{i}/{j}"] for j in range(10)]
    require(detector.baseline(base) == data["D00"], "D00 replay mismatch")

    def lookup(key, raw, query):
        group, suffix = key.split("-", 1)
        return dx._checked_prediction(predictions[f"{group}/{i}/{suffix}"], raw, query)

    if data["D01"] is not None:
        for order in ("forward", "reverse"):
            name = "D01-"+order
            query = " ".join(detector.QUERIES if order == "forward" else reversed(detector.QUERIES))
            require(detector.select([lookup(name, raw, query)], [None]) == data["D01"][name],
                    "D01 replay mismatch")
    if data["D02"] is not None:
        choices = dx.text_variants(raw, base, lookup)
        require({k: v for k, v in choices.items() if k.startswith("D02")} == data["D02"], "D02 replay mismatch")
    sweeps = dx.sweeps(base)
    for group in ("D03", "D04", "D05", "D06"):
        if data[group] is not None:
            require({k: v for k, v in sweeps.items() if k.startswith(group)} == data[group],
                    "sweep drift " + group)
    for group, fn in (("D07", dx.tile_variants), ("D08", dx.recheck)):
        if data[group] is not None:
            require(fn(raw, base, lookup) == data[group], "region replay drift " + group)


def outputs(s, images):
    roots = [tid for p in images for tid in task_ids(p["id"]).values()]
    linked = s.closure(roots)
    for a in core.prefix(s.folder / "artifacts.jsonl"):
        if a["task_id"] in linked:
            s.artifacts[a["artifact_id"]] = a
    evidence, results = {}, {}
    for p in images:
        i = p["id"]
        jobs = task_ids(i)
        queries = {tid: request(s, tid, p) for tid in sorted(linked)
                   if s.tasks[tid]["unit_id"] == i and s.tasks[tid]["stage"] == "dino_query"}
        data = {name: request(s, tid, p, name) for name, tid in jobs.items()}
        reproduce(p, data, queries)
        results[i] = {}
        for method in (*METHODS, "D08"):
            name = method if method in MODELS else method[:3]
            tid = jobs[name]
            result = data[name]
            if result is not None and method not in (*MODELS, "D00", "D08"):
                result = result[method]
            status = s.status(tid, True) if result is None else result.get("status", "ok")
            require(status not in core.PENDING and (result is not None or status != "ok"), "incomplete " + tid)
            results[i][method] = dict(task=tid, status=status,
                                      data=result if status == "ok" else None)
    for tid in sorted(linked):
        t = s.tasks[tid]
        record = s.artifacts.get(t.get("response_artifact_id"), {})
        evidence[tid] = dict(status=s.status(tid, True), final=s.status(tid, False),
                             event=t["event_seq"], request=t.get("request_sha256"),
                             response=record.get("path"), sha256=record.get("sha256"),
                             attempt=t.get("selected_attempt_id"), parents=t["parent_task_ids"])
    return results, evidence
