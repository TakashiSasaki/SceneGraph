"""Transfer the fixed 3,072-character gate to a different, previously recorded image panel."""
import argparse
from collections import Counter
from pathlib import Path
import sys

from signals import detect
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "still_storage"))
import compare as c
from base_runs import ALL, VLM, read
from panel import digest, packed, require, sha, save_or_check, stream_rows


def collect():
    folders = {p.name: p for p in ALL}
    base = HERE.parents[1] / "still_storage"
    catalog = {x["id"]: x for x in stream_rows(base / "panel/catalog.jsonl")}
    graphs, costs = c.load_base("all")
    proof = {r["key"]: r for r in c.unpack(base / "baseline/all/receipts.jsonl.gz")}
    rows, used = [], set()
    for g in graphs:
        i, name = g["id"], g["condition"]
        if name not in VLM:
            continue
        rec, = [proof[k] for k in g["receipts"] if proof[k]["task"].startswith(name + "/")]
        require(rec["outcome"] == g["outcome"] and rec["key"] not in used, "wrong evidence")
        used.add(rec["key"])
        row = dict(id=i, medium=catalog[i]["medium"], model=name[-1], condition=name, key=rec["key"],
                   outcome=g["outcome"], status="upstream_failed", attempt="-", chars=0, tokens=0, seconds=0,
                   exact256="-", edge8="-", main="-", length3072=0, delayed="-", remaining=0, source="-")
        if rec["state"] != "upstream_failed":
            path = folders[rec["run"]] / rec["path"]
            x = read(path)
            require(sha(path) == rec["result"] and x["outcome"] == g["outcome"]
                    and rec["attempt"] in costs[i, name] and x["request_sha256"] == rec["input"], "output drift")
            row.update(attempt=rec["attempt"], source=rec["path"])
            y = x["result"]
            if "text" in y:
                require(y["response_sha256"] == rec["response"], "wrong response")
                text = y["text"]
                flags = detect(text)
                length = len(text) >= 3072
                at = max(3072, flags["main"]) if length and "main" in flags else None
                if at:
                    require("main" in detect(text[:at]) and (at == 3072 or "main" not in detect(text[:at-1])),
                            "trigger changed")
                row.update(status="observed", chars=len(text), tokens=y["usage"]["completion_tokens"],
                           seconds=x["duration_s"], exact256=flags.get("exact256", "-"), edge8=flags.get("edge8", "-"),
                           main=flags.get("main", "-"), length3072=int(length), delayed=at or "-",
                           remaining=(len(text)-at if at else 0))
            else:
                require(rec["wire"] is None and not y.get("nodes") and not y.get("edges"), "missing wire response")
                row.update(status="no_candidates")
        rows.append(row)
    require(len(rows) == len(catalog) * len(VLM) == 240, "incomplete comparison")
    return rows


def main(save):
    records = collect()
    groups = {}
    for r in records:
        key = r["medium"], r["model"], r["status"], r["outcome"]
        counts = groups.setdefault(key, Counter())
        counts.update(n=1, length3072=r["length3072"], main=int(r["main"] != "-"), delayed=int(r["delayed"] != "-"),
                      nonempty=int(r["remaining"] > 0), seconds=r["seconds"])
    totals = []
    for (medium, model, status, outcome), v in sorted(groups.items()):
        v["seconds"] = round(v["seconds"], 5)
        totals.append(dict(medium=medium, model=model, status=status, outcome=outcome, **v))
        if status == "observed":
            print(medium, model, outcome, v["n"], v["length3072"], v["main"], v["delayed"])
    files = {"responses.tsv": c.as_tsv(records), "summary.tsv": c.as_tsv(totals)}
    panel = HERE.parents[1] / "still_storage"
    doc = dict(inputs={p.name: sha(p) for p in (HERE / "photos.py", HERE / "signals.py",
                                               panel / "baseline/all/receipt.json", panel / "panel/catalog.jsonl")},
               hashes={k: digest(v) for k, v in files.items()})
    files["proof.json"] = packed(doc) + b"\n"
    for name, data in files.items():
        save_or_check(HERE / "photos" / name, data, save)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    main(parser.parse_args().save)
