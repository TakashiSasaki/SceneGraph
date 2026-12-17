"""Check fixed development results against the original 501 IDs. No inference."""
import gzip
import itertools
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "snapshot05"))
from assets05 import Sources, check, sha

C02 = Path("scope_grid")
A07 = Path("pruning/storage")
STORE = Path("still_storage")
FRAMES = {f"r22_{i:08}" for i in range(6)}
BLOCKS = list(itertools.product("QG", range(2), range(3)))


def archive(src, name):
    return [json.loads(line) for line in gzip.decompress(src.read(name)).splitlines()]


def receipt(src, name, key, size):
    r = src.json(name)
    files = r[key] if key else r
    check(len(files), size, str(name))
    for path, digest in files.items():
        check(Path(path).name, path, "base name")
        src.pin(name.parent / path, digest)
    return r


def fixed(src):
    prior = Path("coverage_plan/reports/progress-05/checksums.json")
    src.pin(prior, "e1823bc9c011ae811673f4115ec95ef902484f48d87893a18fb15e1c917b0452")
    receipt(src, prior, None, 5)
    src.pin("conditions.tsv", "0bfc64ae1ec2bb309d05fe16ecc7e1c2aae38539e15756bb0abdec53c5a55de0")
    old = src.table(prior.parent / "ledger.tsv")
    design = src.table("conditions.tsv")
    check([{k: row[k] for k in design[0]} for row in old], design, "05 status mapping")
    check(len({row["condition_id"] for row in design}), 501, "distinct IDs")

    # C01: 25 outputs per image including baselines. Not a K2 recording run.
    d = Path("stage_audit/reports/render")
    render = receipt(src, d / "summary.json", "files", 3)
    src.pin(d / "audit.json", render["audit"])
    src.pin(d / "visible.jsonl.gz", render["details"]["visible.jsonl.gz"])
    check((len(render["states"]), len(archive(src, d / "visible.jsonl.gz")),
           len(archive(src, d / "tasks.jsonl.gz"))), (25, 150, 4791), "C01")
    subject = STORE / "subject_order"
    evidence = receipt(src, subject / "effects/proof.json", "files", 3)
    name = subject / "reports/receipt.json"
    src.pin(name, evidence["source"])
    base = receipt(src, name, "files", 6)
    check((base["outcomes"], base["graphs"]), ({"ok": 4829}, 864), "order")
    for mode, methods in (("current", 42), ("subject", 12)):
        q = receipt(src, STORE / "search/reports" / mode / "receipt.json", "files", 4)
        check((q["mode"], q["methods"], q["graphs"], q["cases"]),
              (mode, methods, 24 * methods, 96 * methods), "static search")
        for file, h in q["sources"].items():
            src.pin(STORE / file, h)
    geometry = receipt(src, STORE / "resolve/reports/receipt.json", "hashes", 4)
    dup = receipt(src, STORE / "resolve/duplicates/reports/proof.json", "hashes", 3)
    check((geometry["cases"], dup["graphs"]), (4608, 14688), "derived controls")
    track_and_search(src)
    return old


def track_and_search(src):
    d = Path("render_tracks/context")
    reports = d.parent / "reports"
    base = receipt(src, d / "registration.json", "files", 3)
    check((base["requests"], base["images"], base["detections"]), (3282, 144, 5427), "A09 inputs")
    detectors = ("all-d-v1", "all-low-v1")
    modes = ("text", "appearance", "parent", "combined")
    text = ("off", "scene", "crop", "both")
    plan = src.lines(d / "conditions.jsonl")
    keys = [(x["detector"], x["ocr"], x["mode"]) for x in plan]
    check(sorted(keys), sorted(itertools.product(detectors, text, modes)), "A09 conditions")
    for name in detectors:
        check(sha(src.read(reports / name / "blind.json").rstrip(b"\n")), base["archives"][name], name)
    raw = d / "raw"
    original = src.json(raw / "receipt.json")
    check(original["config"], sha(src.read(d / "registration.json").rstrip(b"\n")), "A09 OCR settings")
    native = receipt(src, raw / "native.json", "files", 1)
    src.pin(raw / "receipt.json", native["source"])
    src.pin(d / "check_native.py", native["script"])
    check((native["success"], native["same"], native["diagnostics"]), (3282,3282,4), "OCR replay")
    log = src.lines(raw / "attempts.jsonl", original["journal"])
    ids = [x["id"] for x in archive(src, d / "requests.jsonl.gz")]
    check((len(set(ids)),len(ids),original["requests"],original["attempts"]), (3282,)*4, "OCR counts")
    check([(x["id"],x["state"]) for x in log], list(itertools.product(ids, ("start","ok"))), "attempts")
    observed = archive(src, raw / "replay.jsonl.gz")
    check([x["id"] for x in observed], ids, "OCR order")
    for x,y in zip(observed,log[1::2],strict=True):
        check((x["same"],x["status"],x["output"]),(True,True,y["result_hash"]),x["id"])
    warnings = {x["id"] for x in observed if x["stderr"]}
    check((len(warnings),warnings),(4,{x["id"] for x in native["affected"] if x["words"]==0}),"OCR warnings")
    pred = receipt(src, d / "predictions/proof.json", "files", 2)
    src.pin(raw / "receipt.json", pred["ocr"])
    src.pin(d / "associate_marks.py",pred["script"])
    features = archive(src, d / "predictions/features.jsonl.gz")
    all_marks = [m for x in features for m in x["observed"].values()]
    check((len(features),len(all_marks),sum(bool(set(m["requests"]) & warnings) for m in all_marks)),
          (48,5427,8),"OCR references")
    check(any(a["request"] in warnings for m in all_marks for a in m["alternatives"]),False,"OCR conflict")
    result = receipt(src, d / "reports/receipt.json", "files", 6)
    src.pin(d / "predictions/proof.json", result["prediction"])
    for path, h in result["labels"].items():
        src.pin(reports / path,h)
    check((base["conditions"], pred["cells"], result["cells"], result["compared"]), (32,768,32,280),"A09 totals")
    decisions = archive(src,d / "reports/evidence.jsonl.gz")
    tally = Counter()
    actual = Counter()
    for record in decisions:
        k = tuple(record[v] for v in ("detector","ocr","mode"))
        actual[k+(record["clip"],)] += 1
        for r in record["transitions"]:
            tally[k+(r["window"],)] += 1
    check(actual,Counter(k+(f"r{i:02}",) for k in keys for i in range(1,25)),"all 24 clips")
    check(tally,{k+(win,):n for k in keys for win,n in (("short",852),("long",834))},"A09 visibility")

    direction = receipt(src,d / "reports/directions/proof.json","files",2)
    src.pin(d / "reports/receipt.json",direction["source"])
    src.pin(d / "directions.py",direction["scripts"][0])
    cells = src.table(d / "reports/directions/totals.tsv")
    check((len(cells),direction["cells"],direction["cases"]), (96,96,2304), "directions")
    check(Counter((row["detector"],row["ocr"],row["mode"],row["direction"]) for row in cells),
          Counter(k+(side,) for k in keys for side in ("forward","reverse","mutual")), "direction coverage")
    for row in cells:
        check(sum(int(row[k]) for k in ("split_pairs","retained","mixed_pairs")),int(row["short_pairs"]),
              "short-term identity accounting")

    query = d / "query"
    plan = src.json(query / "plan.json")
    for path,h in {**base["code"],**plan["scripts"]}.items():
        src.pin(Path(path).relative_to("experiments/016"), h)
    src.pin(query / "plan.tsv.gz",plan["roster"])
    rank = receipt(src,query / "ranks/receipt.json","files",2)
    src.pin(query / "plan.json",rank["plan"])
    src.pin(raw / "receipt.json",rank["ocr"])
    summary = receipt(src,query / "reports/receipt.json","files",3)
    src.pin(query / "ranks/receipt.json",summary["rank"])
    head = receipt(src,query / "reports/single/proof.json","files",2)
    src.pin(query / "reports/receipt.json",head["parent"])
    check((plan["requests"],rank["tasks"],rank["controls"],summary["rows"],head["cases"]),
          (30720,30720,7680,30720,15360),"time-filtered queries")
    move = d / "reappear"
    spec = src.json(move / "plan.json")
    src.pin(d / "predictions/proof.json",spec["features"])
    src.pin(d / "registration.json",spec["inputs"])
    src.pin(move / "plan.tsv",spec["plan"])
    ranks = receipt(src,move / "predictions/proof.json","files",2)
    src.pin(move / "plan.json",ranks["roster"])
    src.pin(d / "predictions/features.jsonl.gz",ranks["source"])
    score = receipt(src, move / "reports/receipt.json","files",4)
    src.pin(move / "predictions/proof.json",score["predictions"])
    src.pin(d / "reports/receipt.json",score["source"])
    check((spec["conditions"],spec["jobs"],ranks["tasks"],score["image_pairs"]),(72,1728,1728,20736),"reappearance")
    tags = src.table(move / "reports/transitions.tsv")
    check(Counter((x["tag"],x["visible"]) for x in tags if x["tag"] in ("all","moved")),
          {("all","834"):72,("moved","119"):72},"movement counts")

    cross = receipt(src,STORE / "search/across/reports/receipt.json","files",5)
    for path,h in cross["inputs"].items():
        src.pin(STORE / path, h)
    check((cross["index"],cross["outcomes"]["ok"],cross["targets"],cross["searches"]),
          (1296,951,46656,42768),"cross-picture coverage")


def storage_pairs(src):
    folder = A07 / "reports"
    proof = receipt(src, folder / "receipt.json", "hashes", 4)
    src.pin(A07 / "proof.json", proof["source"])
    src.pin(A07 / "trace_pairs.py", proof["code"])
    src.pin(STORE / "subject_order/effects/proof.json", proof["raw"])
    inputs = receipt(src, A07 / "proof.json", "hashes", 2)
    for file, h in inputs["inputs"].items():
        src.pin(file, h)
    check((proof["cases"], proof["cells"], proof["pair_requests"]), (3072, 256, 4778), "A07")
    values = archive(src, folder / "photos.jsonl.gz")
    keys = ("variant", "method", "condition", "image")
    cells = {tuple(x[k] for k in keys): x for x in values}
    variants = ["original", "subject"]
    methods = "all near3 lr lr_near3 parent1 parent3 parent3_lr priority".split()
    conditions = [m + "/" + t for m in ("Q", "G", "Q+D", "G+D") for t in ("plain", "recover")]
    photos = [f"p{i:02}" for i in range(1, 25)]
    check(len(cells), len(values), "A07 duplicate")
    check(set(cells) == set(itertools.product(variants, methods, conditions, photos)), True, "A07 cells")
    budget = {(x["variant"], x["method"]): int(x["requests"]) for x in src.table(folder / "budget.tsv")}
    for variant, method in itertools.product(variants, methods):
        selected, sizes = set(), Counter()
        for condition, image in itertools.product(conditions, photos):
            row = cells[variant, method, condition, image]
            orig = cells[variant, "all", condition, image]
            for k in ("sha256", "status", "size", "medium"):
                check(row[k], orig[k], k)
            check(set(row["calls"]) <= set(orig["calls"]), True, "extra request")
            check(len(set(row["calls"])), row["pairs"], "repeated request")
            sizes[row["size"]] += 1
            selected.update(row["calls"])
        check(dict(sizes), {"failed": 100, "zero": 32, "1-20": 37, "21+": 23}, "A07 scope")
        check(len(selected), budget[variant, method], "distinct requests")
    check([budget[v, m] for v in variants for m in ("all", "priority")], [4778, 1669]*2, "request counts")


def run_proof(src, run, design, settings, table):
    a = C02 / "reports" / run
    b = C02 / "checkpoints" / run
    r = receipt(src, a / "receipt.json", "hashes", 2)
    proof = receipt(src, b / "proof.json", "hashes", 2)
    check((r["run"], r["verified"], r["config"], proof["run"]),
          (run, True, settings["configs"][run], run), "run registration")
    src.pin(a / "receipt.json", proof["source"])
    src.pin(C02 / "registration/settings.json", proof["settings"])
    src.pin(C02 / "checkpoint.py", proof["code"])
    src.pin(STORE / "metric.py", proof["metric"])
    events = archive(src, a / "events.jsonl.gz")
    check(len(events), r["tasks"], "task count")
    for k, field in (("outcome", "events"), ("stage", "stages")):
        check(Counter(x[k] for x in events), r[field], field)
    rows = archive(src, a / "results.jsonl.gz")
    cells = archive(src, b / "objects.jsonl.gz")
    expected = [(d["mode"], d["condition"], i) for d in design for i in sorted(FRAMES)]
    check([(x["mode"], x["condition"], x["image"]) for x in cells], expected, "decisions")
    check(sorted((x["mode"], x["condition"], x["id"]) for x in rows), sorted(expected), "results")
    checks = {(x["mode"], x["id"]): x["status"] for x in rows}
    for x in cells:
        check(x["status"], checks[x["mode"], x["image"]], "status")
    check((len(rows), Counter(x["status"] for x in rows)), (r["records"], r["outputs"]), "outputs")
    for d in design:
        totals = Counter()
        for x in cells:
            if x["mode"] == d["mode"]:
                totals.update(x["counts"])
        check([totals[k] for k in ("images", "refs", "links", "two_steps")], [6, 72, 66, 32], "truth")
        row = table[run, d["mode"]]
        for k, v in row.items():
            check(v, d[k] if k in d else str(totals[k]), "paired count " + k)
    return src.pin(b / "proof.json"), len(events)


def grid(src, number):
    check(1 <= number <= len(BLOCKS), True, "block count")
    reg = C02 / "registration/settings.json"
    src.pin(reg, "ce189126ab828d37e2c0e8e10a8af8a1a7d339a2d322db9a3a79129fc2189a4d")
    settings = receipt(src, reg, "files", 3)
    for file, h in settings["recipes"].items():
        src.pin(C02 / file, h)
    plan = src.table(reg.parent / "design.tsv")
    check((len(plan), len(settings["configs"])), (72, 24), "registered scope")
    checked, stats = {}, []
    for j, (model, tiles, depth) in enumerate(BLOCKS[:number]):
        block = f"{model}-t{tiles}-d{depth}"
        folder = C02 / "pairs" / block
        proof = receipt(src, folder / "proof.json", "hashes", 5)
        check(proof["block"], block, "block name")
        src.pin(C02 / "grid_pairs.py", proof["code"])
        src.pin("stage_audit/relation_splits.py", proof["repetitions"])
        table = src.table(folder / "conditions.tsv")
        cells = {(x["run_id"], x["mode"]): x for x in table}
        expected = plan[j*6:(j+1)*6]
        check([(x["run_id"], x["mode"]) for x in table],
              [(x["run_id"], x["mode"]) for x in expected], "scope design")
        tasks, current = 0, {d["run_id"] for d in expected}
        for run in sorted(current):
            trials = [d for d in expected if d["run_id"] == run]
            checked[run], count = run_proof(src, run, trials, settings, cells)
            tasks += count
        photos = src.table(folder / "photos.tsv")
        axes = {"local": 18, "R5": 12, "threshold": 12}
        if depth:
            axes["depth"] = 36
        if tiles:
            axes["tiles"] = 36
        if model == "G":
            axes["model"] = 36
        check(Counter(x["axis"] for x in photos), axes, "contrast count")
        check(proof["comparisons"], len(photos), "comparison receipt")
        check({x["after"] for x in photos}, current, "current runs")
        used = current | {x["before"] for x in photos}
        check(proof["proofs"], {k: checked[k] for k in used}, "linked receipts")
        signature = ("axis", "before", "source", "after", "mode")
        keys = [tuple(x[k] for k in signature) for x in src.table(folder / "pairs.tsv")]
        check(len(set(keys)), len(keys), "duplicate contrast")
        check(Counter(tuple(x[k] for k in signature) + (x["image"],) for x in photos),
              Counter(k + (i,) for k in keys for i in FRAMES), "aligned photos")
        stats.append(dict(block=block, graphs=36, tasks=tasks, comparisons=len(photos),
                          ok=sum(int(x["ok"]) for x in table), hits=sum(int(x["hits"]) for x in table),
                          paths=sum(int(x["two_typed"]) for x in table)))
    return stats
