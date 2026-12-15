"""Read-only 015 pretest checks. No scoring, Journal, server, detector, queue or freeze file."""
import argparse
from collections import Counter
import csv
import importlib.metadata
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP/"readiness"), str(EXP)]
import register
import check as readiness
import run_core as core
import run_detector as detector
import test_preflight as previous
import vision
from sg_log import ROOT, digest, packed, read, sha, stream_rows

require = register.require
READY = EXP/"readiness/reports/pending-v2"
DESIGN = EXP/"factorial/reports/design-v1"
EVAL = EXP/"dataset/evaluation"
RECEIPT = HERE/"bindings.json"


def hashes(files):
    return {p.resolve().relative_to(ROOT).as_posix():sha(p) for p in files}


def startup(weights):
    """Reconstruct the intended parent fingerprint with the two existing development manifests."""
    setups = []
    for phase in ("dev8", "dev40"):
        record = read(EXP/f"runs/{phase}-v1/manifest.json")
        cfg = record["config"]
        require(record["run_id"] == phase+"-v1" and record["config_sha256"] == digest(cfg)
                and cfg["phase"] == phase and cfg["sources"] == core.select(phase), "development inputs")
        setups.append({k:v for k,v in cfg.items() if k not in ("sources", "phase")})
    settings, other = setups
    require(settings == other, "development models/settings differ")
    require(set(settings) == {"conditions","code","docs","versions","weights"}, "configuration schema")
    require(settings["conditions"] == list(core.catalog()), "different catalog")
    for k in ("code", "docs"):
        require(all(sha(EXP/f) == v for f, v in settings[k].items()), "changed "+k)
    require(all(importlib.metadata.version(k) == v for k, v in settings["versions"].items()), "version drift")
    if weights:
        require(settings["weights"] == core.check_model_files(), "changed binary, DLL or model")
    return dict(phase="test", sources=core.select("test"), **settings)


class Planner:
    """Only a plan method exists. Never execute or persist a task."""
    def __init__(self):
        self.tasks = {}

    def plan(self, tid, condition, stage, unit, parents=(), inputs=(), meta=None):
        require(tid not in self.tasks, "duplicate task "+tid)
        self.tasks[tid] = dict(condition=condition, stage=stage, unit=unit, parents=list(parents),
                               inputs=list(inputs), meta=meta or {})


def clean_source(r):
    require(set(r) == {"id","sha256","path","bytes"}, "unexpected source metadata")
    require(re.fullmatch("[0-9a-f]{16}", r["id"]) and re.fullmatch("[0-9a-f]{64}", r["sha256"]),
            "wrong public image ID or hash")
    path = EXP/"dataset/images"/(r["id"]+".jpg")
    require((ROOT/r["path"]) == path == path.resolve() and type(r["bytes"]) is int and r["bytes"] > 0,
            "unsafe image path or size")
    data = path.read_bytes()
    require(sha(path) == r["sha256"] == digest(data) and len(data) == r["bytes"], "changed JPEG")
    return data


def validate_task(k, task, source, kind):
    i = source["id"]
    require(task["unit"] == i, "foreign image")
    if kind in ("base", "graph"):
        require(task["inputs"] == [source["sha256"]] and not task["parents"], "foreign source input")
        if kind == "base":
            m, stage, _ = k.split("/")
            require(task["stage"] == stage and task["condition"] == m+"-"+stage and not task["meta"],
                    "base request drift")
        else:
            code = k.split("/")[1]
            c = register.budget.CONDITIONS[code]
            require(task["stage"] == "graph" and task["condition"] == code and
                    task["meta"] == {f:c[f] for f in ("nodes","method")}, "wrong graph route")
    elif k == "D00/"+i:
        require(task["stage"] == "dino_postprocess" and task["parents"] == [f"D00/{i}/{j}" for j in range(10)]
                and not task["inputs"] and not task["meta"], "invalid D00 order")
    else:
        n = int(k.split("/")[-1])
        require(task["stage"] == "dino_query" and task["condition"] == "D00" and
                not task["parents"] and not task["inputs"] and
                task["meta"] == dict(path=source["path"], image_sha256=source["sha256"],
                                     query=detector.d.QUERIES[n]), "D00 metadata changed")


def initial_plan(config, registration):
    sources = config["sources"]
    ids = [r["id"] for r in sources]
    require(len(set(ids)) == len(ids) == 60 and digest(ids) == registration["test_hash"], "roster mismatch")
    runner = Planner()
    core.plan_sources(runner, sources)
    requests = {}
    for r in sources:
        raw = clean_source(r)
        i = r["id"]
        for m in "QG":
            for stage in ("objects","joint","description"):
                prompt, schema = ((vision.DESC, None) if stage == "description" else
                                  vision.detection(m, stage == "joint"))
                request = vision.request(m, prompt, raw, schema)
                require(request["image_sha256"] == r["sha256"] and
                        set(request) == {"model","prompt","image_sha256","schema","settings"}, "VLM input")
                requests[f"{m}/{stage}/{i}"] = digest(request)
        q = detector._base_plan(runner, r)
        # _reduce adds this record at runtime, only after its ten parents have been queried.
        runner.plan("D00/"+i, "D00", "dino_postprocess", i, parents=q)
    source = {s["id"]:s for s in sources}
    table = EXP/"preflight/provisional.tsv"
    with table.open(encoding="utf8", newline="") as f:
        jobs = {r["task_id"]:r["block"] for r in csv.DictReader(f, delimiter="\t") if r["block"] != "extended"}
    require(set(jobs) == set(runner.tasks) and digest(list(jobs)) == registration["parent_digest"],
            "source or condition does not match parent plan")
    for k, kind in jobs.items():
        validate_task(k, runner.tasks[k], source[k.split("/")[1] if kind == "detector" else k.split("/")[-1]], kind)
    return dict(parent_config=digest(config), setup_rows=len(config["conditions"]),
                fixed_conditions=len(register.FIXED), planned=Counter(jobs.values()),
                tasks=digest(runner.tasks), vlm_request_count=len(requests), vlm_requests=digest(requests),
                weights_count=len(config["weights"]), weights=digest(config["weights"]),
                versions=config["versions"], images=len(sources), image_bytes=sum(r["bytes"] for r in sources))


def factorial_links():
    summary = read(DESIGN/"summary.json")
    require(summary["command"] == "plan" and summary["formal_selection"] is False
            and summary["ledger_sha256"] == sha(EXP/"coverage_plan/requirements.tsv")
            and summary["source_sha256"] == sha(EXP/"dataset/dev40.jsonl"), "wrong factorial source")
    for folder, key in ((EXP,"code_sha256"), (DESIGN,"files_sha256")):
        require(all(sha(folder/k) == v for k,v in summary[key].items()), "factorial drift "+key)
    def tsv(path):
        with path.open(encoding="utf8", newline="") as f:
            return list(csv.DictReader(f, delimiter="\t"))
    expected = {r["ledger"]:(r["group"],r["cell"]) for r in tsv(READY/"followup.tsv")}
    cells = tsv(DESIGN/"cells.tsv")
    require(len(cells) == len(expected) == 12 and
            {r["key"]:(r["group"],r["cell"]) for r in cells} == expected and
            all(r["state"] == "await_dev40" and r["expected_images"] == "40" for r in cells),
            "two-factor design is not a 12-cell developmental comparison")
    return dict(cells=len(cells), design=sha(DESIGN/"summary.json"), independent_conditions_added=0)


def reviews(part, ids):
    candidates = [r["candidate_id"] for r in stream_rows(EVAL/f"{part}-negative-candidates.jsonl")]
    data = {}
    for kind, fields, expected in (("relation", ["candidate_id"], [(c,) for c in candidates]),
                                   ("class", ["image_id","class"],
                                    [(i,c) for i in ids for c in register.ledger.CLASS])):
        path = EVAL/f"{part}-{kind}-review.csv"
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            records = list(reader)
            require(reader.fieldnames == [*fields,"judgement","reviewer","date","notes"], "wrong review columns")
        keys = [tuple(r[k] for k in fields) for r in records]
        require(len(set(keys)) == len(keys) == len(expected) and set(keys) == set(expected), "review roster")
        fields_present = [sum(bool(r[k].strip()) for k in ("judgement","reviewer","date")) for r in records]
        data[kind] = dict(rows=len(keys), blank=fields_present.count(0), signed=fields_present.count(3),
                          partial=sum(n in (1,2) for n in fields_present), sha256=sha(path))
    return data


def bindings(weights=True):
    rows, scopes = register.audit.validate_plan()
    table, check = previous.design()
    require((EXP/"preflight/provisional.tsv").read_bytes() == table and
            (EXP/"preflight/preview.json").read_bytes() == packed(check)+b"\n", "preview drift")
    files, info = register.proposal(rows, scopes)
    require(all((READY/name).read_bytes() == blob for name,blob in files.items()), "registration changed")
    settings = startup(weights)
    primary = initial_plan(settings, info["extension"])
    auxiliary = [EXP/"dataset.py", EXP/"dataset_freeze.py", EXP/"dataset/ATTRIBUTION.md",
                 EVAL/"selection.jsonl", EVAL/"screening.json", EXP/"../014/preflight.json",
                 EXP/"../007/runtime.json", detector.d.ASSETS, EXP/"BUD3.md", Path(__file__),
                 READY/"registration.json", EXP/"measurements/dev8-v1.json"]
    budget = {n:sha(EXP/n) for n in register.budget.SCRIPTS}
    bundle = dict(parent=primary, readiness=info["components_sha256"], additional=hashes(auxiliary),
                  negative_rosters={p:reviews(p, scopes[k]) for p,k in (("dev","sample8"), ("test","sample20"))},
                  common20=digest(scopes["sample20"]), factorial=factorial_links(),
                  budget_sources=digest(budget), budget_dev8_input=digest(core.select("dev8")))
    return dict(role="CPU evidence only", independent_execution_authorized=False,
                bundle=bundle, bundle_sha256=digest(bundle)), rows, scopes


def unique(fields):
    require(len(dict(fields)) == len(fields), "duplicate JSON field")
    return dict(fields)


def inspect(proposal, evidence, rows, scopes):
    """Examine an externally supplied draft. Only return checksums and counts, never a decision."""
    require(type(proposal) is dict and isinstance(proposal.get("test_extensions"), dict),
            "draft lacks extension settings")
    require(digest(evidence["bundle"]) == evidence["bundle_sha256"], "damaged references")
    scope = proposal.get("review_scope", "all")
    require(scope in ("all","sample20"), "invalid review scope")
    decision = proposal["test_extensions"]
    _, child = register.inventory(rows, scopes, decision)
    primary = scopes["test" if scope=="all" else "sample20"]
    bind = dict(readiness_sha256=evidence["bundle"]["readiness"], pretest_sha256=evidence["bundle_sha256"],
                parent_config_sha256=evidence["bundle"]["parent"]["parent_config"],
                child_outputs_sha256=child["child_digest"], review_images_sha256=digest(primary))
    for k, v in bind.items():
        if k in proposal:
            require(proposal[k] == v, "stale proposal "+k)
    return dict(independent_execution_authorized=False, proposal_sha256=digest(proposal),
                expected_sha256=bind, unbound=sorted(k for k in bind if k not in proposal),
                review_scope_explicit="review_scope" in proposal, core_review_images=len(primary),
                child_review_images=len(scopes["sample20"]), extra_outputs=child["child_outputs"],
                reviewed_choice_needs_manual_evidence=decision["mode"]=="reviewed")


def live(scopes):
    out = {}
    for p in ("dev8", "dev40"):
        name = register.ledger.RUNS[p]
        status, stages = readiness.journal(EXP/"runs"/name)
        out[p] = dict(terminal_graphs=status["core_terminal"], ok_graphs=status["core_ok"],
                      expected=len(scopes[p])*36, stages_done=stages)
    folder = EXP/"runs"/register.ledger.RUNS["time8"]
    out["timing"] = "missing" if not (folder/"manifest.json").is_file() else "unfinished"
    if (folder/"summary.json").is_file():
        _, receipt, _ = register.audit.audit_timing(folder, "time8", scopes["time8"], None)
        campaign = read(folder/"manifest.json")["config"]
        base = read(EXP/"runs/dev8-v1/manifest.json")["config"]
        require(campaign["weights"] == base["weights"] and campaign["versions"] == base["versions"] and
                campaign["code"] == {n:sha(EXP/n) for n in register.budget.SCRIPTS} and
                campaign["sources"] == base["sources"] and campaign["settings"] == vision.SETTINGS,
                "incompatible timing settings")
        out["timing"] = dict(finished=receipt["finished"], methods=len(receipt["conditions"]),
                             missing_methods=sorted(set(register.budget.CONDITIONS)-set(receipt["conditions"])),
                             summary_sha256=sha(folder/"summary.json"))
    out.update(official_record_present=register.FROZEN.is_file(), independent_execution_authorized=False)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--record", action="store_true")
    g.add_argument("--inspect", type=Path)
    g.add_argument("--live", action="store_true")
    args = p.parse_args()
    if args.live:
        print(json.dumps(live(register.audit.validate_plan()[1]), indent=2))
    else:
        evidence, rows, scopes = bindings()
        if args.record:
            with RECEIPT.open("xb") as f:
                f.write(packed(evidence)+b"\n")
        require(RECEIPT.read_bytes() == packed(evidence)+b"\n", "changed CPU evidence")
        print(evidence["bundle_sha256"])
        if args.inspect:
            draft = json.loads(args.inspect.read_bytes(), object_pairs_hook=unique)
            print(json.dumps(inspect(draft, evidence, rows, scopes), indent=2))
