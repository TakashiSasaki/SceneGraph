"""Check recorded settings for the main cohorts in 001-014 at the pinned Git revision."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import PurePosixPath as P
import sys

from audit import CAT, emit, read, require, table
from source_index import BASE

sys.path.insert(0, str(CAT))
import evidence


def key(r):
    return tuple(r[col] if col != "candidate" or r["series"] != "010" else "-"
                 for col in ("series", "batch", "model", "mode", "candidate", "max_tokens"))


def setting(r):
    if r["request"] != "-":
        return "request", r["request"]
    if r["series"] == "001":
        if r["model"] == "PGSG":
            return "per_output", r["path"]
        return "batch", str(P(r["path"]).with_name("config.json"))
    require(r["series"] in ("003", "004") and r["model"] in ("Grounding DINO", "RelTR"), r["path"])
    return "experiment", "experiments/" + r["series"] + "/config.json"


def inspect(r, info, kind):
    if kind == "request":
        config = info.get("request_settings", info)
        require(isinstance(info.get("prompt"), str) and info["prompt"].strip(), r["request"])
        require(str(config["max_tokens"]) == r["max_tokens"], r["request"])
        return config, ("model", "temperature", "seed", "max_tokens")
    if kind == "per_output":
        return info, ("max_length", "beams", "sampling", "seed", "tokenizer_hypothesis")
    if kind == "batch":
        if r["model"].startswith("Qwen"):
            return info, ("model_manifest", "prompt", "temperature", "context", "max_tokens")
        if r["model"] == "RelTR":
            return info, ("preprocess", "top_k", "threshold", "model_source")
        return info, ("prompt", "box_threshold", "text_threshold", "model_source_manifest")
    if r["model"] == "RelTR":
        return info["reltr"], ("threshold", "top_k")
    return info["dino"], ("box_threshold", "text_threshold", "max_nodes", "nms_iou")


def inspect_batches():
    first = read(CAT / "src/early_records.tsv.gz")
    main = [r for r in first if r["purpose"] == "main"]
    catalog = {key(r): r for r in table("early-batches") if r["purpose"] == "本試験"}
    groups = defaultdict(list)
    for r in main:
        groups[key(r)].append(r)
    require(groups.keys() == catalog.keys(), "main cohort list")
    paths = sorted({setting(r)[1] for r in main})
    files = evidence.tree(BASE, evidence.partial_clone())
    if evidence.partial_clone():
        evidence.fetch_missing(files, paths, False)
    blobs = evidence.batch(files, paths)
    result = []
    for key_fields, records in sorted(groups.items()):
        batch = catalog[key_fields]
        require(len(records) == int(batch["records"]), batch["id"])
        refs = set()
        styles = set()
        seeds = set()
        params = set()
        for r in records:
            kind, path = setting(r)
            config, required = inspect(r, json.loads(blobs[path]), kind)
            require(all(k in config and config[k] is not None for k in required), path)
            require(r["seconds"] != "-" and r["git_blob"] == files[r["path"]]["git_blob"], r["path"])
            if "seed" in config:
                seeds.add(str(config["seed"]))
            params.add(" ".join(required))
            refs.add(path)
            styles.add(kind)
        require(len(styles) == len(params) == 1, batch["id"])
        result.append(dict(batch_id=batch["id"], series=batch["series"], batch=batch["batch"],
                           model=batch["model"], mode=batch["mode"], candidate=batch["candidate"],
                           rows=len(records), kind=styles.pop(), configuration_files=len(refs),
                           first_file=min(refs), checked_fields=params.pop(), seeds=" ".join(sorted(seeds)) or "-"))
    return sorted(result, key=lambda r: r["batch_id"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    items = inspect_batches()
    emit("early-settings.tsv", items, args.write)
    counts = Counter()
    for r in items:
        counts[r["kind"]] += r["rows"]
    print("main", sum(counts.values()), dict(counts))
