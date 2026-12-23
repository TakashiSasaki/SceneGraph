"""Retry the single rejected C02 review on a local CPU or replay the saved 2x2."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
GRID = ROOT/"experiments/016/scope_grid"
sys.path[:0] = [str(GRID), str(GRID.parent)]
import rejection_case as case
from rejection_case import check, packed, digest, components, payload
from context_error import reason

RUNS = ("original", "prior", "candidates", "both")
LIMIT = 96
BASE = case.FOLDER/"cpu"
PLAN = case.FOLDER/"plan.json"


def variant(spec, key):
    check(key in RUNS, "unknown intervention")
    head, boxes, mid, previous = components(spec["prompt"])
    for selector, rows in [("candidates", boxes), ("prior", previous["nodes"])]:
        if key in (selector, "both"):
            for row in rows:
                row["label"] = row["label"][:LIMIT]
    return dict(spec, prompt=head+packed(boxes).decode()+mid+packed(previous).decode())


def design(spec, photo):
    cases = {}
    for key in RUNS:
        req = variant(spec, key)
        cases[key] = dict(request=digest(req), payload=digest(payload(req, photo)), chars=len(req["prompt"]))
    check(spec == variant(spec, "original") and len({p["payload"] for p in cases.values()}) == 4,
          "uncontrolled prompt difference")
    return dict(task=case.TASK, source=case.ATTEMPT, cases=cases, max_label_chars=LIMIT, order=list(RUNS),
                settings=spec["settings"], model="G", threads=2, cpu="b13056", context=8192,
                inputs={str(path.relative_to(ROOT).as_posix()): digest(path.read_bytes().replace(b"\r\n", b"\n")) for path in (
                    GRID.parent/"recognition.py", GRID/"rejection_case.py", GRID/"context_error.py",
                    case.FOLDER/"event.json", ROOT/"experiments/013/model.json", ROOT/"reproduce/cpu-files.json",
                    ROOT/"reproduce/cpu_probe.py", ROOT/"reproduce/models.py", case.FOLDER/"PLAN.md",
                    Path(__file__).resolve())})


def decode(spec, status, raw):
    body = json.loads(raw)
    if status == 400:
        fields = reason(raw)
        return dict(outcome="http_error", prompt=fields["prompt"], tokens=None,
                    nodes=None, edges=None, discarded=None)
    check(status == 200 and len(body["choices"]) == 1, "unexpected server response")
    choice = body["choices"][0]
    limited = choice["finish_reason"] == "length"
    check(limited or choice["finish_reason"] == "stop", "unexpected finish")
    result = dict(outcome="truncated" if limited else "invalid", prompt=body["usage"]["prompt_tokens"],
                  tokens=body["usage"]["completion_tokens"], nodes=None, edges=None, discarded=None)
    if not limited:
        import recognition
        try:
            graph = recognition.decode("G", json.loads(choice["message"]["content"]),
                                       components(spec["prompt"])[1])
        except (ValueError, TypeError, IndexError, KeyError, AttributeError) as e:
            result["reason"] = str(e)
        else:
            result.update(outcome="ok", nodes=len(graph["nodes"]), edges=len(graph["edges"]),
                          discarded=len(graph["issues"]))
    return result


def retry(root, spec, image, plan):
    from cpu_probe import setup, models, server
    from models import CPU_RUNTIME
    setup(["G","cpu"], True)
    root.mkdir(parents=True, exist_ok=False)
    with server("G", root, plan["threads"]) as service:
        meta = dict(plan=digest(plan), weights={p.name:m["sha256"] for k,p,m in models() if k == "G"},
                    executable=digest((CPU_RUNTIME/"llama-server.exe").read_bytes()),
                    server=service.folder.name, calls={})
        for key in RUNS:
            req = variant(spec, key)
            message = packed(payload(req, image))
            check(digest(message) == plan["cases"][key]["payload"], "unexpected request")
            start = datetime.now(timezone.utc).isoformat()
            before = time.monotonic()
            res = service.client.post(service.url+"/v1/chat/completions", data=message,
                                      headers={"Content-Type":"application/json"}, timeout=3600)
            elapsed = time.monotonic()-before
            with (root/(key+".bin")).open("xb") as target:
                target.write(res.content)
            row = dict(utc=start, seconds=elapsed, http=res.status_code, response=digest(res.content),
                       payload=digest(message), **decode(req, res.status_code, res.content))
            meta["calls"][key] = row
            with (root/(key+".json")).open("xb") as out:
                out.write(packed(row)+b"\n")
            print(key, row["outcome"], row["prompt"], row["tokens"], round(elapsed, 2), flush=True)
    with (root/"results.json").open("xb") as out:
        out.write(packed(meta)+b"\n")


def replay(root, spec, plan):
    meta = json.loads((root/"results.json").read_bytes())
    model = json.loads((ROOT/"experiments/013/model.json").read_bytes())
    exe = json.loads((ROOT/"reproduce/cpu-files.json").read_bytes())["llama-server.exe"]
    check(meta["plan"] == digest(plan) and set(meta["calls"]) == set(RUNS)
          and meta["weights"] == {model[k]["name"]:model[k]["sha256"] for k in ("model","projector")}
          and meta["executable"] == exe, "unverified CPU results")
    for key in RUNS:
        row = meta["calls"][key]
        raw = (root/(key+".bin")).read_bytes()
        check(row["response"] == digest(raw) and row["payload"] == plan["cases"][key]["payload"]
              and row["seconds"] > 0, "mismatched attempt")
        details = decode(variant(spec, key), row["http"], raw)
        check(all(row[k] == v for k, v in details.items()), "changed classification")
        print(key, row["http"], *(row[k] for k in ("outcome", "prompt", "tokens", "nodes", "edges", "discarded")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--register", action="store_true", help="save the design once before collecting responses")
    mode.add_argument("--check-plan", action="store_true")
    mode.add_argument("--run", metavar="ID", help="write new trial under .local/context-review")
    args = parser.parse_args()
    spec, photo, _ = case.verified()
    plan = design(spec, photo)
    if args.register:
        with PLAN.open("xb") as f:
            f.write(packed(plan)+b"\n")
    check(PLAN.read_bytes() == packed(plan)+b"\n", "changed protocol")
    print("verified", len(plan["order"]), "requests", digest(plan), flush=True)
    if args.run:
        import re
        check(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,48}", args.run), "invalid trial name")
        trial = ROOT/".local/context-review"/args.run
        check(trial.resolve() == trial, "redirected trial")
        retry(trial, spec, photo, plan)
        replay(trial, spec, plan)
    elif not args.register and not args.check_plan:
        replay(BASE, spec, plan)
