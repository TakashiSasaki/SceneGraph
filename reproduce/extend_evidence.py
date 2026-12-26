"""Prepare a new local release of completed runs without changing previous tags."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

from build_evidence import (ROOT, EXP, OUT, C02, make, grid, rows, journals, artifacts,
                            server_logs, trial, require, sha)
from restore import catalog, resolve


def read(path):
    return json.loads(path.read_bytes())


def closed_logs(folder):
    for start in sorted((folder/"servers").glob("*/start.json")):
        require((start.parent/"stop.json").is_file() and (start.parent/"server.log").is_file(),
                "server still running or log missing")
    yield from server_logs([folder])


def cpu_records(name):
    folder = ROOT/".local/cpu-still"/name
    config = read(folder/"manifest.json")
    score = read(folder/"repeat-score.json")
    require(config["experiment"]=="015-cpu" and config["run_id"]==score["run_id"]==name and
            config["config_sha256"]==score["config_sha256"] and score["complete"] and
            not score["pending_graphs"] and len(config["config"]["sources"])==1 and
            score["planned_graphs"]==36 and config["config"]["phase"]=="smoke", "incomplete CPU trial")
    require(config["config"]["sources"][0]["sha256"]==next(rows(EXP/"003/images.jsonl"))["sha256"],
            "unexpected CPU source")
    yield from journals(folder)
    yield from artifacts(folder)
    yield from closed_logs(folder)


def fixed_records(name):
    folder = ROOT/".local/cpu-still"/name
    config = read(folder/"manifest.json")
    report = read(folder/"comparison.json")
    require(config["experiment"]=="015-fixed-cpu" and config["run_id"]==name and
            config["config_sha256"]==report["config_sha256"] and
            len(config["config"]["sources"])==1 and report["planned"]==len(report["rows"])==966 and
            len({r["task_id"] for r in report["rows"]})==966, "unverified CPU replay")
    expected = next(rows(EXP/"003/images.jsonl"))["sha256"]
    require(config["config"]["sources"][0]["sha256"]==expected, "unexpected CPU source")
    yield from journals(folder)
    yield from artifacts(folder)
    yield from closed_logs(folder)


def p7_records(name):
    folder = ROOT/".local/cpu-still"/name
    manifest = read(folder/"manifest.json")
    rows = read(folder/"comparison.json")
    expected = read(ROOT/"reproduce/cases/box/design.json")
    require(manifest["experiment"]=="016-cpu-p7" and manifest["run_id"]==name and
            manifest["config"]["frame"]=="r22_00000005" and
            rows["config_sha256"]==manifest["config_sha256"] and
            len(rows["rows"])==len(expected)==64 and
            [x["task"] for x in rows["rows"]]==[x["task"] for x in expected] and
            manifest["config"]["files"]["reproduce/cases/box/design.json"]==
            sha(ROOT/"reproduce/cases/box/design.json"),"unexpected P7 run")
    yield from journals(folder)
    yield from artifacts(folder)
    yield from closed_logs(folder)


def location_records(name):
    folder = ROOT/".local/cpu-still"/name
    manifest = read(folder/"manifest.json")
    report = read(folder/"comparison.json")
    plan = ROOT/"reproduce/cases/location/design.json"
    expected = read(plan)
    require(manifest["experiment"]=="016-cpu-locate" and manifest["run_id"]==name and
            manifest["config"]["files"]["reproduce/cases/location/design.json"]==sha(plan) and
            manifest["config_sha256"]==report["config_sha256"] and
            [r["task"] for r in report["calls"]]==[m["task"] for m in expected["calls"]] and
            len(report["calls"])==140 and len(report["rows"])==600 and len(report["baseline"])==24,
            "unexpected location trial")
    yield from journals(folder)
    yield from artifacts(folder)
    yield from closed_logs(folder)


def ordered_p7_records(name):
    folder = ROOT/".local/cpu-still"/name
    manifest = read(folder/"manifest.json")
    report = read(folder/"comparison.json")
    design = ROOT/"reproduce/cases/box/order/design.json"
    expected = read(design)
    require(manifest["experiment"]=="016-cpu-p7" and manifest["run_id"]==name and
            manifest["config"].get("subtrial")=="p7-order" and
            manifest["config"]["files"]["reproduce/cases/box/order/design.json"]==sha(design) and
            manifest["config_sha256"]==report["config_sha256"] and
            len(report["rows"])==len(expected)==96 and
            [r["task"] for r in report["rows"]]==[m["task"] for m in expected], "unexpected order trial")
    yield from journals(folder)
    yield from artifacts(folder)
    yield from closed_logs(folder)


def field_order_records(phases=("main", "dino", "relay")):
    """Retain each reply. Recreate only wire bodies and crops from the signed parent data."""
    from build_evidence import digest
    base = ROOT/".local/field-order-v1"
    root = base/"inference"
    spec = EXP/"015/field_order"
    cfg = read(spec/"registration.json")
    manifest, summary = read(root/"manifest.json"), read(root/"summary.json")
    fingerprint = digest(json.dumps(cfg, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())
    sizes = {"main":1200, "dino":160, "relay":400}
    require(phases in (("main", "dino"), tuple(sizes)), "unexpected panel selection")
    require(manifest["config"] == cfg and manifest["config_sha256"] == fingerprint and
            sha(base/"requests.jsonl") == cfg["requests"] and sha(spec/"cells.tsv") == cfg["ledger"]
            and all(sha(spec.parent/k) == v for k,v in cfg["code"].items()), "different field-order plan")
    jobs = {t["task_id"]:t["phase"] for t in rows(base/"requests.jsonl")}
    states = {t["task_id"]:t["state"] for t in rows(root/"tasks.jsonl")}
    require(jobs.keys() == states.keys() and len(jobs) == cfg["total"] == summary["logical_tasks"] == 27309
            and all((states[k] in {"finished","reused","upstream_failed"}) if phase in phases
                    else (states[k] == "planned") for k,phase in jobs.items())
            and summary["attempt_ends"] == summary["attempts"] and
            (len(phases) < 3 or summary["first_open"] is None), "unfinished or wrong order panels")
    yield base/"requests.jsonl", cfg["requests"], (base/"requests.jsonl").stat().st_size
    seen = {}
    for phase in phases:
        result = read(spec/"reports"/phase/"summary.json")
        require(result["phase"] == phase and result["registration"] == fingerprint and
                result["cells"] == sizes[phase], "different order report")
        for name, key in (("graphs.jsonl", "graph_sha256"), ("index.json", "index_sha256")):
            path = base/phase/name
            require(sha(path) == result[key], "changed order report "+name)
            yield path, result[key], path.stat().st_size
        for item in read(base/phase/"index.json").values():
            for run in item.get("trials", []):
                require(seen.setdefault(run["id"], item["origin"]) == item["origin"], "attempt collision")
    require(len(seen) == summary["attempts"], "unreported field-order attempts")
    yield from journals(root)
    covered = set()
    for record in rows(root/"artifacts.jsonl"):
        path = record["path"]
        trial = record["attempt_id"]
        require(seen.get(trial) == record["task_id"] and re.fullmatch("[0-9a-f]{32}",trial)
                and path == f"raw/{trial[:2]}/{trial}/"+Path(path).name and
                Path(path).name in {"input.json","output.json","response.bin","wire.json","wire.bin","crop.jpg"},
                "unknown order artifact")
        p = root/path
        if p.name in {"crop.jpg","wire.bin"}:
            require(p.stat().st_size == record["size"] and sha(p) == record["sha256"],
                    "changed derived input "+path)
            continue
        if p.name == "output.json":
            covered.add(trial)
        yield p, record["sha256"], record["size"]
    require(covered == seen.keys(), "missing order outputs")


def grid_records(name):
    folder = EXP/"016/runs"/name
    receipt = read(C02/"reports"/name/"receipt.json")
    require(receipt["run"]==name and receipt["verified"] and
            receipt["records"]==(24 if "-b20-" in name else 12), "unverified grid trial")
    require(set(receipt["pin"])=={"tasks.jsonl","attempts.jsonl","artifacts.jsonl",
                                 "manifest.json","predictions.jsonl"}, "incomplete input pin")
    for rel,expected in receipt["pin"].items():
        require(sha(folder/rel)==expected,"grid inputs changed")
    yield from trial(name)


def dispatch_slice(first, last, expected):
    """Save completed events and logs after the previous release in their own folder."""
    last_job = (["016/scope_grid/score.py", expected, "--save"] if isinstance(expected, str) else expected)
    source = ROOT/".local/scenegraph-jobs/development-01"
    dest = ROOT/f".local/replay-logs/development-01-{first}-{last}"
    lines, logs, done = [], set(), 0
    with (source/"events.jsonl").open("rb") as f:
        for raw in f:
            event = json.loads(raw)
            if done>=first-1:
                lines.append(raw)
                if "log" in event:
                    require(re.fullmatch(r"[0-9]{3,4}-[a-f0-9]{10}\.log", event["log"]), "log name")
                    logs.add(event["log"])
            if event["event"]=="done":
                done += 1
            if done==last:
                require(event["job"]==last_job and
                        event["exit"]==0,"final job does not match interval")
                break
    require(done==last and lines, "dispatcher has not completed this interval")
    dest.mkdir(parents=True, exist_ok=True)
    batch = {"events.jsonl":b"".join(lines)}
    batch.update({name:(source/name).read_bytes() for name in sorted(logs)})
    for name,value in batch.items():
        path = dest/name
        if not path.exists():
            with path.open("xb") as f:
                f.write(value)
        require(path.read_bytes()==value, "changed sealed log")
        yield path,None,None


def panel_records(images):
    """Small, byte-identical subsets of the first evidence release, using the same destinations."""
    import location_detector as detector
    panel = detector.src.inputs()
    jobs = detector.requests(panel)
    require(jobs == read(detector.DESIGN), "different selection")
    if images:
        for p in panel.values():
            image = p["photo"]
            path = ROOT/image["path"]
            yield path, image["sha256"], path.stat().st_size
        return
    detector.process(panel, jobs)
    for m in jobs.values():
        p = detector.source_dir(m)
        out = read(p/"output.json")["result"]
        yield p/"input.json", sha(p/"input.json"), (p/"input.json").stat().st_size
        yield p/"output.json", m["output"], (p/"output.json").stat().st_size
        yield p/"raw.npz", out["raw_sha256"], out["raw_bytes"]


def inventory_records(name):
    folder = ROOT/".local/cpu-still"/name
    head = read(folder/"manifest.json")
    report = read(folder/"comparison.json")
    directory = ROOT/"reproduce/cases/location/inventory"
    design = read(directory/"design.json")
    require(head["experiment"] == "016-cpu-inventory" and head["run_id"] == name
            and head["config"]["files"]["reproduce/cases/location/inventory/design.json"] == sha(directory/"design.json")
            and head["config_sha256"] == report["config_sha256"]
            and [r["task"] for r in report["calls"]] == [m["task"] for m in design["calls"]]
            and len(report["calls"]) == 96 and len(report["controls"]) == 24
            and set(report["pools"]) == set(report["rows"]) and len(report["rows"]) == 312
            and len(report["totals"]) == 26, "unexpected inventory trial")
    yield from journals(folder)
    yield from artifacts(folder)
    yield from closed_logs(folder)


def pool_records(name):
    folder = ROOT/".local/cpu-still"/name
    head = read(folder/"manifest.json")
    cfg = head["config"]
    report = read(folder/"comparison.json")
    plan = ROOT/"reproduce/cases/location/inventory/links/PLAN.md"
    from build_evidence import digest
    design = read(folder/"design.json")
    require(head["experiment"] == "016-cpu-locate" and head["run_id"] == name
            and cfg.get("subtrial") == "inventory-links" and cfg["inventory"] == "cpu-inventory-first"
            and cfg["files"][plan.relative_to(ROOT).as_posix()] == sha(plan)
            and head["config_sha256"] == report["config_sha256"]
            and digest(json.dumps(design, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()) == cfg["design"] and len(design["cells"]) == 624
            and [r["task"] for r in report["calls"]] == cfg["new"]
            and {k for k, r in report["selected"].items() if r["reused"]} == set(cfg["reused"])
            and set(report["selected"]) == set(cfg["reused"]) | set(cfg["new"])
            and len(report["rows"]) == len({r["key"] for r in report["rows"]}) == 936
            and len(report["totals"]) == 78, "unexpected inventory link trial")
    yield from journals(folder)
    yield from artifacts(folder)
    yield from closed_logs(folder)


def penalty_records(name):
    folder = ROOT/".local/cpu-still"/name
    head = read(folder/"manifest.json")
    cfg = head["config"]
    report = read(folder/"comparison.json")
    plan = ROOT/"reproduce/cases/location/inventory/penalty"
    pin = read(plan/"registration.json")
    from build_evidence import digest
    design = read(folder/"design.json")
    require(head["experiment"] == "016-cpu-inventory" and head["run_id"] == name
            and cfg.get("source") == "inventory-penalty"
            and cfg["files"][(plan/"registration.json").relative_to(ROOT).as_posix()] == sha(plan/"registration.json")
            and all(cfg["files"][p] == val for p, val in pin["files"].items())
            and head["config_sha256"] == report["config_sha256"]
            and digest(json.dumps(design, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())
            == cfg["design"] == pin["design"]
            and [r["task"] for r in report["calls"]] == [r["task"] for r in design["calls"]]
            and len(report["calls"]) == len(report["signals"]) == pin["calls"] == 96
            and len(report["attempts"]) == 192 and len(report["trials"]) == 672 and len(report["totals"]) == 56
            and all(len(report["pools"][a]) == len(report["rows"][a]) == 168 for a in ("penalty", "both")),
            "unexpected penalty trial")
    yield from journals(folder)
    yield from artifacts(folder)
    yield from closed_logs(folder)


def brief_records(name):
    folder = ROOT/".local/cpu-still"/name
    head = read(folder/"manifest.json")
    cfg = head["config"]
    report = read(folder/"comparison.json")
    plan = ROOT/"reproduce/cases/location/inventory/brief"
    pin = read(plan/"registration.json")
    from build_evidence import digest
    design = read(folder/"design.json")
    require(head["experiment"] == "016-cpu-inventory" and head["run_id"] == name
            and cfg.get("subtrial") == "brief-labels"
            and cfg["files"][(plan/"registration.json").relative_to(ROOT).as_posix()] == sha(plan/"registration.json")
            and all(cfg["files"][p] == val for p, val in pin["files"].items())
            and head["config_sha256"] == report["config_sha256"]
            and digest(json.dumps(design, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())
            == cfg["design"] == pin["design"]
            and [r["task"] for r in report["calls"]] == [r["task"] for r in design["calls"]]
            and len(report["calls"]) == len(report["attempts"]) == pin["calls"] == 48
            and len(report["pairs"]) == len(report["pools"]) == len(report["rows"]) == 168
            and len(report["totals"]) == 14, "unexpected brief trial")
    yield from journals(folder)
    yield from artifacts(folder)
    yield from closed_logs(folder)


def round_records(name):
    folder = ROOT/".local/cpu-still"/name
    head = read(folder/"manifest.json")
    cfg = head["config"]
    report = read(folder/"comparison.json")
    path = ROOT/"reproduce/cases/location/linked/rounding"
    pin = read(path/"registration.json")
    design = read(folder/"design.json")
    from build_evidence import digest
    require(head["experiment"] == "016-cpu-locate" and head["run_id"] == name
            and cfg.get("subtrial") == "coordinate-rounding"
            and all(cfg["files"][p.relative_to(ROOT).as_posix()] == sha(p)
                    for p in [path/"PLAN.md", path/"registration.json", ROOT/"reproduce/rounding.py"])
            and head["config_sha256"] == report["config_sha256"]
            and pin["design"] == cfg["design"] == digest(json.dumps(
                design, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())
            and [r["task"] for r in design["calls"]] == [r["task"] for r in report["calls"]] == cfg["new"]
            and len(set(cfg["new"])) == len(cfg["new"]) == pin["distinct"] == 190
            and [s["cell"] for s in design["cells"]] == [s["cell"] for s in report["rows"]]
            and len(report["rows"]) == len({s["cell"] for s in report["rows"]}) == pin["slots"] == 288
            and len(report["totals"]) == 24, "unexpected coordinate trial")
    yield from journals(folder)
    yield from artifacts(folder)
    yield from closed_logs(folder)


def finder_records():
    from finder_replay import inventory, verify_files
    sources = inventory()
    verify_files(sources)
    for name, key, size in [sources["credit"], *sources["images"], *sources["records"]]:
        yield ROOT / name, key, size


def linked_records(name):
    folder = ROOT/".local/cpu-still"/name
    head = read(folder/"manifest.json")
    cfg = head["config"]
    report = read(folder/"comparison.json")
    plan = ROOT/"reproduce/cases/location/linked/PLAN.md"
    require(head["experiment"] == "016-cpu-locate" and head["run_id"] == name and
            cfg.get("subtrial") == "links-after-cpu-dino" and
            cfg["files"]["reproduce/cases/location/linked/PLAN.md"] == sha(plan) and
            head["config_sha256"] == report["config_sha256"] and
            [r["task"] for r in report["calls"]] == cfg["new"] and
            {k for k, r in report["selected"].items() if r["reused"]} == set(cfg["reused"]) and
            set(report["selected"]) == set(cfg["reused"]) | set(cfg["new"]) and
            len(report["rows"]) == len({r["key"] for r in report["rows"]}) == 216 and
            len(report["totals"]) == 18, "unexpected linked trial")
    # The reader only accepts CPU trial artifacts. Compare the separate Git table before export.
    require((folder/"pairs.tsv").read_bytes() == (plan.parent/"trials.tsv").read_bytes(), "paired table drift")
    yield from (r for r in journals(folder) if r[0] != folder/"pairs.tsv")
    yield from artifacts(folder)
    yield from closed_logs(folder)


def detector_records(name):
    folder = ROOT/".local/cpu-still"/name
    head = read(folder/"manifest.json")
    report = read(folder/"comparison.json")
    plan = ROOT/"reproduce/cases/location/detector/design.json"
    require(head["experiment"] == "016-cpu-photo-dino" and head["run_id"] == name and
            head["config"]["files"]["reproduce/cases/location/detector/design.json"] == sha(plan) and
            head["config_sha256"] == report["config_sha256"] and
            [r["key"] for r in report["calls"]] == list(read(plan)) and len(report["calls"]) == 456 and
            len(report["graphs"]) == len(report["pairs"]) == 24, "unexpected detector trial")
    yield from journals(folder)
    yield from artifacts(folder)


def packages(data, cpus, runs, fixed=(), p7=(), locate=(), ordered=(), panel=False, detector=(), linked=(), finder=False,
             inventory=(), pools=(), rounding=(), brief=(), penalty=(), field_order=False, first_retry=False, perception=False):
    if perception:
        from perception_archive import packages as video_packages
        yield from video_packages(data)
    if field_order:
        require("dispatch-359-361" in data["files"], "publish final grid run before field order")
        yield "field-order-v1", field_order_records(), ["field-order"]
        yield "field-order-v1-logs", closed_logs(ROOT/".local/field-order-v1/inference"), ["logs"]
        yield "dispatch-362-366", dispatch_slice(362,366,["015/field_order/results.py","relay"]), ["logs"]
    if first_retry:
        from first_retry_archive import baseline, completed
        require(field_order or "dispatch-362-366" in data["files"], "publish field order before first retry")
        yield "first-retry-source", baseline(), ["first-retry"]
        yield "first-retry-v1", completed(), ["first-retry"]
        yield "first-retry-v1-logs", completed(logs=True), ["logs"]
        yield "dispatch-367-370", dispatch_slice(367,370,["016/frame_stage/first_retry/replay.py"]), ["logs"]
    for name in penalty:
        require(re.fullmatch(r"cpu-penalty-[A-Za-z0-9_-]{1,21}", name), "penalty trial name")
        yield name, penalty_records(name), ["penalty-cpu"]
    for name in brief:
        require(re.fullmatch(r"cpu-brief-[A-Za-z0-9_-]{1,21}", name), "brief trial name")
        yield name, brief_records(name), ["brief-cpu"]
    for name in rounding:
        require(re.fullmatch(r"cpu-round-[A-Za-z0-9_-]{1,21}", name), "round trial name")
        yield name, round_records(name), ["round-cpu"]
    for name in pools:
        require(re.fullmatch(r"cpu-pool-[A-Za-z0-9_-]{1,21}", name), "pool trial name")
        yield name, pool_records(name), ["pool-cpu"]
    for name in inventory:
        require(re.fullmatch(r"cpu-inventory-[A-Za-z0-9_-]{1,18}", name), "inventory trial name")
        yield name, inventory_records(name), ["inventory-cpu"]
    if finder:
        yield "finder-evidence", finder_records(), ["finder"]
    if panel:
        yield "panel-images", panel_records(True), ["panel-source"]
        yield "panel-dino", panel_records(False), ["panel-source"]
    for name in linked:
        require(re.fullmatch(r"cpu-linked-[A-Za-z0-9_-]{1,21}", name), "linked trial name")
        yield name, linked_records(name), ["linked-cpu"]
    for name in detector:
        require(re.fullmatch(r"cpu-detector-[A-Za-z0-9_-]{1,21}", name), "detector trial name")
        yield name, detector_records(name), ["panel-cpu"]
    for name in cpus:
        require(re.fullmatch(r"cpu-[A-Za-z0-9_-]{1,32}",name),"CPU trial name")
        yield name,cpu_records(name),["cpu"]
    for name in fixed:
        require(re.fullmatch(r"cpu-[A-Za-z0-9_-]{1,32}",name),"fixed trial name")
        yield name,fixed_records(name),["fixed-calls"]
    for name in p7:
        require(re.fullmatch(r"cpu-p7-[A-Za-z0-9_-]{1,32}",name),"P7 trial name")
        yield name,p7_records(name),["box-cpu"]
    for name in locate:
        require(re.fullmatch(r"cpu-locate-[A-Za-z0-9_-]{1,21}",name),"location trial name")
        yield name,location_records(name),["location-cpu"]
    for name in ordered:
        require(re.fullmatch(r"cpu-order-[A-Za-z0-9_-]{1,24}",name), "P7 order trial name")
        yield name,ordered_p7_records(name),["box-order"]
    order = grid()
    available = set(data["files"])
    remaining = [name for name in order if name not in available]
    require(runs==remaining[:len(runs)],"add grid runs in registration order")
    for name in runs:
        require(re.fullmatch(r"scope-grid-G-t1-d[12]-b[23]0-v1", name), "unexpected grid name")
        if "-b30-" in name:
            require(name.replace("-b30-","-b20-") in available,"missing paired parent")
        yield name,grid_records(name),["grid-G","grid-all"]
        available.add(name)
        folder = EXP/"016/runs"/name
        yield name+"-logs",closed_logs(folder),["logs"]
        first,last = {"d1-b20":(350,351),"d1-b30":(352,354),
                      "d2-b20":(355,358),"d2-b30":(359,361)}[name.split("t1-")[1][:6]]
        yield f"dispatch-{first}-{last}",dispatch_slice(first,last,name),["logs"]


def extend(original, tag, additions):
    require(re.fullmatch(r"[A-Za-z0-9_-]+",tag) and
            tag not in {r["release"] for r in original["files"].values()}, "use a new release tag")
    data = deepcopy(original)
    for name,meta,groups in additions:
        require(name not in data["files"] and name not in data["groups"], "existing package "+name)
        data["files"][name] = dict(release=tag,**meta)
        for g in groups:
            data["groups"].setdefault(g,[]).append(name)
    require(len(data["files"])>len(original["files"]), "no new evidence")
    data["files"] = dict(sorted(data["files"].items()))
    data["groups"]["all"] = sorted(data["files"])
    require(not set(data["files"]).intersection(data["groups"]), "ambiguous package")
    for g,items in data["groups"].items():
        require(resolve(data,[g])==items,"group has missing or repeated packages")
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("tag")
    cli.add_argument("--cpu",action="append",default=[])
    cli.add_argument("--fixed",action="append",default=[])
    cli.add_argument("--p7",action="append",default=[])
    cli.add_argument("--locate",action="append",default=[])
    cli.add_argument("--ordered",action="append",default=[])
    cli.add_argument("--panel",action="store_true")
    cli.add_argument("--finder",action="store_true")
    cli.add_argument("--field-order",action="store_true")
    cli.add_argument("--first-retry",action="store_true")
    cli.add_argument("--perception",action="store_true")
    cli.add_argument("--inventory",action="append",default=[])
    cli.add_argument("--pool",action="append",default=[])
    cli.add_argument("--rounding",action="append",default=[])
    cli.add_argument("--brief",action="append",default=[])
    cli.add_argument("--penalty",action="append",default=[])
    cli.add_argument("--detector",action="append",default=[])
    cli.add_argument("--linked",action="append",default=[])
    cli.add_argument("--base",type=Path,help="optional existing catalog with previous published tags")
    cli.add_argument("--grid",action="append",default=[])
    cli.add_argument("--output",type=Path,required=True,help="a new path for review")
    args = cli.parse_args()
    prior = read(args.base) if args.base else catalog()
    additions = []
    for name,records,groups in packages(prior,args.cpu,args.grid,args.fixed,args.p7,args.locate,args.ordered,
                                        args.panel,args.detector,args.linked,args.finder,args.inventory,args.pool,
                                        args.rounding,args.brief,args.penalty,args.field_order,args.first_retry,args.perception):
        require(name not in prior["files"],"already published "+name)
        make(name,records)
        meta = read(OUT/(name+".json"))
        path = OUT/(name+".zip")
        require(not (OUT/(name+".review")).exists() and meta["files"] and
                0<path.stat().st_size==meta["bytes"]<2**31 and sha(path)==meta["sha256"],
                "review "+name)
        additions.append((name,meta,groups))
    data = extend(prior,args.tag,additions)
    with args.output.open("x",encoding="utf8",newline="\n") as f:
        json.dump(data,f,indent=2)
        f.write("\n")
    print("review",args.output,len(additions),"new files",len(data["files"]),"total")


if __name__=="__main__":
    main()
