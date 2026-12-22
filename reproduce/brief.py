"""Pair one short-label instruction with unchanged 24-object baselines. CPU only."""
import argparse
import ast
from contextlib import ExitStack
from pathlib import Path

import inventory_signals as audit
import panel_inventory as inv
from panel_inventory import (EX, OUTPUT, ROOT, locate, log, payload_sha, pools, require, src)
from linked import folder_for

DIR = inv.DIR/"brief"
PLAN = DIR/"PLAN.md"
PIN = DIR/"registration.json"
SOURCE = EX/"016/frame_stage/first_retry/probe.py"
ARMS = tuple(a for a in pools.ARMS if a == "D" or a.endswith("24"))


def design():
    assignment, = [n for n in ast.parse(SOURCE.read_text(encoding="utf8")).body
                   if isinstance(n,ast.Assign) and getattr(n.targets[0],"id",None)=="APPEND"]
    extra = ast.literal_eval(assignment.value)
    baseline, prior = inv.design()
    inv.compare_plan(baseline, prior)
    jobs = {}
    for key, (meta, spec, raw) in prior.items():
        if meta["cap"]!=24:
            continue
        values = spec["settings"]
        require(values["max_tokens"]==4096 and values["repeat_penalty"]==1.0 and
                values["temperature"]==0 and not values["cache_prompt"], "unexpected settings")
        changed = dict(spec, prompt=spec["prompt"]+extra)
        payload = payload_sha(changed,raw)
        require(meta["image"]==log.digest(raw) and meta["payload"]!=payload, "not a prompt change")
        info = dict(meta, original=meta["payload"], payload=payload, spec=log.digest(changed))
        jobs[key] = info, changed, raw
    require(len(jobs)==len({r[0]["payload"] for r in jobs.values()})==48, "unexpected input count")
    frozen = dict(source="brief-24", append=extra, calls=[x[0] for x in jobs.values()])
    return frozen, jobs


def registration(frozen):
    return dict(calls=len(frozen["calls"]), design=log.digest(frozen), prompt=frozen["append"],
                files={p.resolve().relative_to(ROOT).as_posix():log.sha(p) for p in
                       [PLAN, SOURCE, Path(__file__), Path(audit.__file__), audit.SIGNAL_FILE]})


def config(frozen, base):
    cfg = inv.config(frozen,4)
    cfg["files"].update(registration(frozen)["files"])
    cfg["files"][PIN.relative_to(ROOT).as_posix()]=log.sha(PIN)
    return dict(cfg, subtrial="brief-labels", previous=log.digest(base))


def paired(base, current):
    outputs = []
    for key, row in sorted(current["rows"].items()):
        arm, photo = key.split("/")
        old = base["rows"][key]
        if arm not in ARMS or arm=="D":
            require(old==row and current["pools"][key]==base["pools"][key], "unchanged control drift")
            if arm not in ARMS:
                continue
        result = dict(medium=row["medium"], photo=photo, arm=arm, old_stage=old["stage"], stage=row["stage"])
        for field in ("ok","nodes","typed","both","hits","detected_requested","both_requested","offered",
                      "first","full","lists","count_ok","members_ok","claims"):
            result["old_"+field] = old["counts"].get(field,0)
            result[field] = row["counts"].get(field,0)
        outputs.append(result)
    require(len(outputs)==168 and len(ARMS)==7, "expected 7 by 24 comparisons")
    return outputs


def joined(base, before, after):
    original = {r["task"]:r for r in base["calls"] if r["task"].split("/")[1]=="24"}
    require(list(original)==[r["task"] for r in after], "wrong detection order")
    records = {r["task"]:r for r in before}
    fields = ["outcome","field","label_number","main","length","remaining","tokens","attempt"]
    pairs = []
    for r in after:
        a = records[r["task"]]
        require(original[r["task"]]["attempt"]==a["attempt"]!=r["attempt"], "attempt mismatch")
        pairs.append(dict(task=r["task"], **{"old_"+k:a[k] for k in fields}, **{k:r[k] for k in fields}))
    return pairs


def evaluate(folder, cfg, jobs, base):
    calls = inv.verify(folder,cfg,jobs)
    old = {r["task"]:r for r in base["calls"]}
    require(all(old[k]["payload"]==m["original"] for k,(m,_,_) in jobs.items()), "wrong original calls")
    combined = [r for k,r in old.items() if k.split("/")[1]=="12"] + calls
    frozen = pools.prepare(src.inputs(),combined)
    scores = pools.compare(frozen)
    pairs = paired(base,scores)
    before = audit.measure(audit.ORIGINAL,base["calls"])
    after = audit.measure(folder,calls)
    return dict(config_sha256=log.digest(cfg), calls=calls, signals=after,
                attempts=joined(base,before,after), pairs=pairs,
                rows={k:v for k,v in scores["rows"].items() if k.split("/")[0] in ARMS},
                pools={k:v for k,v in frozen.items() if k.split("/")[0] in ARMS},
                totals={k:v for k,v in scores["totals"].items() if k.split("/")[1] in ARMS})


def tables(report):
    return {"trials.tsv":audit.table(report["pairs"]), "calls.tsv":audit.table(report["attempts"])}


def run():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",nargs="?")
    cli.add_argument("--compare",action="store_true")
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only",action="store_true")
    mode.add_argument("--verify",action="store_true")
    args=cli.parse_args()
    require(args.label or not (args.verify or args.prepare_only), "need a trial label")
    require(not args.compare or (args.verify and args.label=="first"), "use first --verify --compare")
    frozen, jobs = design()
    require(registration(frozen)==log.read(PIN), "changed registration")
    print(len(jobs), "inputs", log.digest(frozen), flush=True)
    if not args.label:
        return
    folder=folder_for("cpu-brief-",args.label)
    base=audit.original()
    cfg=config(frozen,base)
    with ExitStack() as locks:
        if not args.verify:
            locks.enter_context(log.lock(OUTPUT/"runner.lock"))
            locks.enter_context(log.lock(folder/"writer.lock"))
            inv.setup({"G","Q","cpu"},offline=True)
            journal=inv.prepare(folder,cfg,jobs)
        locate.materialize(folder/"design.json",log.packed(frozen)+b"\n",not args.verify)
        if args.prepare_only:
            return
        if not args.verify:
            inv.infer(journal,jobs,4)
        report=evaluate(folder,cfg,jobs,base)
        locate.materialize(folder/"comparison.json",log.packed(report)+b"\n",not args.verify)
        if args.compare:
            for name,data in tables(report).items():
                locate.materialize(DIR/name,data,False)
    print(len(report["attempts"]), "model pairs", len(report["pairs"]), "graph pairs", log.digest(report))


if __name__=="__main__":
    run()
