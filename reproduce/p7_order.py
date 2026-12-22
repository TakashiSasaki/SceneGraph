"""Test edge and array order on P7. Preserve the actual body and verify every response."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

import p7
from p7 import log, case, require, EX, ROOT, OUTPUT, st, server

sys.path.insert(0, str(EX/"015/field_order"))
import send_order as transport

DIR = case.DIR/"order"
PLAN = DIR/"design.json"
ARMS = ("baseline", "fields", "root", "both")
SEQUENCES = ("0132", "1203", "2310", "3021")


def wire(spec, raw, arm):
    require(arm in ARMS, "unknown arm")
    original = transport.request_bytes(spec, raw)
    sent = original if arm == "baseline" else transport.permutation(original, "joint", arm)
    require(len(sent) == len(original) and log.packed(json.loads(sent)) == original, "unintended change")
    return original, sent


def design():
    jobs, refs = p7.design()
    require(log.read(p7.PLAN) == [r[0] for r in jobs.values()], "different parent plan")
    calls, counts = {}, Counter()
    for key, (m, base, raw, scope) in jobs.items():
        if m["arm"] != "control":
            continue
        model = m["model"]
        group = model, m["parent_shown"]
        step = (counts[group]+2*p7.ORDER.index(model)) % 4
        counts[group] += 1
        for pos, index in enumerate(SEQUENCES[step]):
            arm = ARMS[int(index)]
            canon, sent = wire(base, raw, arm)
            require(log.digest(canon) == m["payload"], "different baseline")
            tid = key+"/"+arm
            setting = dict(arm=arm, original=log.digest(canon), payload=log.digest(sent), size=len(sent))
            meta = dict(m, task=tid, source=key, arm=arm, position=pos+1,
                        original=setting["original"], payload=setting["payload"])
            calls[tid] = meta, dict(base, transport=setting), raw, scope
    require(len(calls) == len({(m["model"], m["payload"]) for m, *_ in calls.values()}) == 96,
            "wrong number of conditions")
    for model in p7.ORDER:
        for shown, n in ((True, 2), (False, 1)):
            cnt = Counter((m["position"], m["arm"]) for m, *_ in calls.values()
                          if m["parent_shown"] == shown and m["model"] == model)
            require(len(cnt) == 16 and set(cnt.values()) == {n}, "unbalanced order")
    return calls, refs, jobs


def config(calls, threads):
    cfg = p7.config(calls, threads)
    pins = [PLAN, DIR/"PLAN.md", Path(__file__).resolve(), Path(transport.__file__), Path(transport.plan.__file__)]
    cfg["files"].update({p.relative_to(ROOT).as_posix(): log.sha(p) for p in pins})
    return dict(cfg, subtrial="p7-order", sequence=list(SEQUENCES))


def send(srv, path, spec, raw, scope):
    canonical = dict(spec)
    setting = canonical.pop("transport")
    original, sent = wire(canonical, raw, setting["arm"])
    require(log.digest(sent) == setting["payload"] and log.digest(original) == setting["original"], "wrong request")
    if spec["image_sha256"] != log.sha(case.DIR/"room.png"):
        log.write(path/"crop.jpg", raw)
    old = srv.client.post
    receipts = []

    def post(url, **kw):
        require(not receipts and kw["data"] == original, "wrong original body")
        log.write(path/"wire.bin", sent)
        response = old(url, **dict(kw, data=sent))
        require(response.request.body == sent, "changed sent body")
        receipts.append(log.digest(response.request.body))
        return response

    srv.client.post = post
    try:
        reply = st.base.visual(srv, path, canonical, raw, "relationships", scope)
    finally:
        srv.client.post = old
    require(receipts == [setting["payload"]] and reply["payload_sha256"] == setting["original"], "receipt mismatch")
    return dict(reply, canonical_sha256=setting["original"], payload_sha256=receipts[0])


def infer(j, jobs, threads):
    for model in p7.ORDER:
        pending = [(tid, row) for tid, row in jobs.items() if row[0]["model"] == model
                   and j.tasks[tid]["state"] in ("planned", "running")]
        if not pending:
            continue
        with server(model, j.folder, threads) as srv:
            j.append("checks", stage=model, event="start", server=srv.folder.name, remaining=len(pending))
            for tid, (_, spec, raw, scope) in pending:
                j.execute(tid, spec, lambda path: send(srv, path, spec, raw, scope), cacheable=False)
                print(tid, j.tasks[tid]["outcome"], flush=True)
        j.append("checks", stage=model, event="end")
    j.snapshot()


def observed(reply):
    """Inspect original text. Parsed JSON in the journal is sorted on disk."""
    if "data" not in reply:
        return dict(first=None, edges=0, subjects=0, objects=0)
    parsed = json.loads(reply["text"])
    edges = parsed.get("edges", [])
    keys = [next(iter(e), "") for e in edges]
    return dict(first=next(iter(parsed), None), edges=len(keys),
                subjects=keys.count("subject_id"), objects=keys.count("object_id"))


def evaluate(folder, calls, refs, cfg):
    report = p7.evaluate(folder, calls, refs, cfg)
    for row in report["rows"]:
        meta, spec, raw, _ = calls[row["task"]]
        path = p7.selected(folder, {"selected_attempt_id": row["attempt"]})
        original, actual = wire(spec, raw, meta["arm"])
        reply = log.read(path/"output.json")["result"] or {}
        if reply:
            require((path/"wire.bin").read_bytes() == actual and
                    reply["payload_sha256"] == log.digest(actual) == meta["payload"] and
                    reply["canonical_sha256"] == log.digest(original) == meta["original"], "wrong wire evidence")
        else:
            require(row["outcome"] in ("interrupted", "failed"), "unexplained missing body")
        row.update(source=meta["source"], model=meta["model"], arm=meta["arm"], shown=meta["parent_shown"],
                   position=meta["position"], observed=observed(reply),
                   text_sha256=log.digest(reply["text"].encode()) if "text" in reply else None)
    return report


def compare_first(report, original, refs):
    path = OUTPUT/"cpu-p7-first"
    cfg = p7.config(original, log.read(path/"manifest.json")["config"]["threads"])
    earlier = p7.evaluate(path, original, refs, cfg)
    require(log.read(path/"comparison.json") == earlier, "changed first comparison")
    lookup = {r["task"]: r for r in earlier["rows"]}
    later = log.read(OUTPUT/"cpu-order-first/manifest.json")["config"]
    require(cfg["threads"] == later["threads"] and cfg["weights"] == later["weights"] and
            all(later["files"].get(k) == v for k, v in cfg["files"].items()), "different inputs or settings")
    comparison = []
    for row in report["rows"]:
        if row["arm"] != "baseline":
            continue
        old = lookup[row["source"]]
        reply = log.read(p7.selected(path, {"selected_attempt_id": old["attempt"]})/"output.json")["result"] or {}
        comparison.append(dict(source=row["source"], same_text="text" in reply and
                               row["text_sha256"] == log.digest(reply["text"].encode()),
                               same_result=old["outcome"] == row["outcome"] and old["result"] == row["result"]))
    require(len(comparison) == 24, "missing pair")
    return comparison


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", nargs="?")
    cli.add_argument("--threads", type=int, default=4)
    cli.add_argument("--compare", action="store_true")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--save-design", action="store_true")
    modes.add_argument("--verify", action="store_true")
    modes.add_argument("--prepare-only", action="store_true")
    args = cli.parse_args()
    require(not args.compare or (args.verify and args.label == "first"), "use first --verify --compare")
    calls, refs, original = design()
    plan = [item[0] for item in calls.values()]
    if args.save_design and not PLAN.exists():
        with PLAN.open("x", encoding="utf8", newline="\n") as out:
            json.dump(plan, out, indent=2, ensure_ascii=False, sort_keys=True)
            out.write("\n")
    require(log.read(PLAN) == plan, "different order plan")
    print("verified", len(plan), "requests", log.digest(plan), flush=True)
    if args.save_design or (args.label is None and not (args.verify or args.prepare_only)):
        return
    require(re.fullmatch("[A-Za-z0-9_-]{1,24}", args.label or "") and args.threads > 0, "bad label or threads")
    folder = OUTPUT/("cpu-order-"+args.label)
    require(folder.resolve() == folder, "redirected trial")
    if args.verify:
        cfg = config(calls, log.read(folder/"manifest.json")["config"]["threads"])
        report = evaluate(folder, calls, refs, cfg)
    else:
        with log.lock(OUTPUT/"runner.lock"), log.lock(folder/"writer.lock"):
            p7.setup({"Q", "G", "cpu"}, offline=True)
            cfg = config(calls, args.threads)
            j = p7.prepare(folder, calls, cfg)
            if args.prepare_only:
                return
            infer(j, calls, args.threads)
            report = evaluate(folder, calls, refs, cfg)
            if not (folder/"comparison.json").exists():
                log.write(folder/"comparison.json", report)
    require(log.read(folder/"comparison.json") == report, "changed order report")
    print("comparison", log.digest(report))
    if args.compare:
        paired = compare_first(report, original, refs)
        require(log.read(DIR/"repeat.json") == paired, "different repeated baseline")
        print("original text matches", sum(r["same_text"] for r in paired), "/ 24")


if __name__ == "__main__":
    main()
