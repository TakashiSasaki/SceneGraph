"""Build an offline P7 comparison from verified source images, exact requests and replies."""
import argparse
import base64
from collections import Counter
import json
import re

import p7
from p7 import case, log, require

TEMPLATE = p7.HERE / "p7_view.html"
FLAGS = ("child_retained", "child_typed", "parent_retained", "parent_typed",
         "exact", "typed", "unique", "compatible", "outer", "reverse")
COLUMNS = ("task", "arm", "main", "extra", "parent_shown", "compatible_shown", "outcome",
           *FLAGS, "issues", "incoming", "blank", "duplicates", "bad_kind", "seconds", "attempt", "payload_sha256", "response_sha256")


def diagnostics(reply, accepted):
    rows = (reply.get("data") or {}).get("nodes", [])
    nodes = [n for n in rows if isinstance(n, dict) and isinstance(n.get("id"), str)]
    ids = Counter(n["id"] for n in nodes)
    incoming = [e for e in reply["edges"] if e["object_id"] == p7.TARGET] if accepted else []
    return dict(incoming=incoming,
                blank=[n["id"] for n in nodes if not (n.get("label") or "").strip()],
                duplicates=[k for k, n in ids.items() if n > 1],
                bad_kind=[n["id"] for n in nodes if n.get("kind") not in p7.st.base.KINDS])


def response(reply, outcome, result, reason):
    # Text from the server is never used as markup or inserted into the TSV.
    return dict(outcome=outcome, result=result, text=reply.get("text"), reason=reason,
                digest=reply.get("response_sha256"), seconds=reply.get("seconds"),
                **diagnostics(reply, outcome == "ok"))


def collect(folder, jobs, ref, comparison):
    _, _, originals, _ = case.collect()
    data = dict(run=folder.name, config=comparison["config_sha256"], images={}, tasks={},
                original={}, targets=[p7.TARGET, p7.PARENT, p7.OUTER])
    table = [COLUMNS]
    for row in comparison["rows"]:
        task = row["task"]
        meta, spec, raw, nodes = jobs[task]
        require(meta["task"] == task and task not in data["tasks"], "unexpected task")
        require(log.digest(raw) == meta["image"], "input image changed")
        if meta["image"] not in data["images"]:
            kind = "png" if raw.startswith(b"\x89PNG") else "jpeg"
            data["images"][meta["image"]] = "data:image/"+kind+";base64,"+base64.b64encode(raw).decode()
        path = p7.selected(folder, {"selected_attempt_id": row["attempt"]})
        reply = log.read(path/"output.json")["result"] or {}
        shown = [dict(id=x["id"], label=x["label"], bbox=x["bbox"], score=x["score"]) for x in nodes]
        result = row["result"]
        require((result is not None) == (row["outcome"] == "ok"), "unknown status")
        data["tasks"][task] = dict(meta=meta, prompt=spec["prompt"], nodes=shown, attempt=row["attempt"],
                                   **response(reply, row["outcome"], result, row["reason"]))
        view = meta["view"]
        if task == "G/registered-same/"+view:
            original, prev = originals[view]
            require(original == spec and meta["payload"] == prev["payload_sha256"], "changed GPU input")
            out = log.read(case.DIR / (view+"-output.json"))
            flags = p7.interpret("G", prev, nodes, ref)
            data["original"][view] = response(prev, out["outcome"], flags, prev.get("error") or out["error"])
        table.append((task, meta["arm"], len(meta["primary"]), len(meta["extra"]), int(meta["parent_shown"]),
                      int(bool(meta["compatible_ids"])), row["outcome"],
                      *(int((result or {}).get(k, False)) for k in FLAGS), (result or {}).get("issues", ""),
                      *(len(data["tasks"][task][k]) for k in ("incoming", "blank", "duplicates", "bad_kind")),
                      row["seconds"] if row["seconds"] is not None else "", row["attempt"],
                      meta["payload"], reply.get("response_sha256", "")))
    require(data["tasks"].keys() == jobs.keys(), "missing task")
    for task, item in data["tasks"].items():
        peer = data["tasks"].get(("G" if task.startswith("Q/") else "Q")+task[1:])
        if peer:
            require(peer["meta"]["payload"] == item["meta"]["payload"] and
                    peer["nodes"] == item["nodes"] and peer["prompt"] == item["prompt"], "model inputs differ")
    require(all(len(line) == len(COLUMNS) and all(re.fullmatch(r"[a-zA-Z0-9_./][a-zA-Z0-9_./+-]*|", str(s))
                                                for s in line) for line in table), "unsafe cell")
    return data, "".join("\t".join(map(str, r))+"\n" for r in table).encode("ascii")


def render(data):
    template = TEMPLATE.read_text(encoding="utf8")
    require(template.count("__P7_DATA__") == 1, "bad template")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return template.replace("__P7_DATA__", payload.replace("<", "\\u003c").replace(">", "\\u003e")
                            .replace("&", "\\u0026")).encode("utf8")


def reports(folder):
    jobs, ref = p7.design()
    require(log.read(p7.PLAN) == [j[0] for j in jobs.values()], "design changed")
    cfg = p7.config(jobs, log.read(folder/"manifest.json")["config"]["threads"])
    results = p7.evaluate(folder, jobs, ref, cfg)
    require(log.read(folder/"comparison.json") == results, "different comparison")
    data, tsv = collect(folder, jobs, ref, results)
    require(len(data["tasks"]) == 64 and len(data["original"]) == 2, "incomplete experiment")
    return {"review.html": render(data), "trials.tsv": tsv}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--check", action="store_true", help="compare first trial with the two files in Git")
    args = cli.parse_args()
    require(re.fullmatch("[A-Za-z0-9_-]{1,32}", args.label), "bad label")
    folder = p7.OUTPUT / ("cpu-p7-"+args.label)
    require(folder.resolve() == folder, "redirected trial")
    if args.check:
        require(args.label == "first", "use first for comparison with Git")
        dest = case.DIR
    else:
        dest = p7.ROOT / ".local/p7-review" / folder.name
    require(dest.resolve() == dest, "redirected output")
    files = reports(folder)
    if not args.check:
        dest.mkdir(exist_ok=True, parents=True)
    for filename, body in files.items():
        path = dest / filename
        require(path.resolve() == path, "redirected report")
        if not args.check and not path.exists():
            with path.open("xb") as f:
                f.write(body)
        require(path.read_bytes() == body, "report changed "+filename)
        print(log.digest(body), path)


if __name__ == "__main__":
    main()
