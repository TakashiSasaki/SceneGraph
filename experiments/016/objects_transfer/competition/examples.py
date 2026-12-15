"""Expose linked evidence for the 20 losses without opening compressed JSON manually."""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path

from score import m
from blind import OUT, OLD, digest, key, need, official, packed, publish, read, rec, sha


def checked(path, code):
    data = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    need(digest(data) == code, "changed source " + str(path))
    return data


def extract():
    lock = read(OUT/"scores/receipt.json")
    need(lock["prediction_lock"] == sha(OUT/"predictions/lock.json"), "changed prediction lock")
    rows = checked(OUT/"scores/changes.tsv.gz", lock["decoded_sha256"]["changes.tsv.gz"])
    pool_lock = read(OUT/"predictions/lock.json")
    pools = checked(OUT/"predictions/pools.jsonl.gz", pool_lock["serialized_sha256"])
    batches = {(x["id"], x["form"], x["cut"]): x for x in map(json.loads, pools.splitlines())}
    need(len(batches) == 1680, "incomplete candidate archive")
    need(sha(OLD/"attempts.jsonl.gz") == official()["files"]["attempts.jsonl.gz"], "changed trace")
    attempts = {r["task"]: r["path"] for r in map(json.loads, gzip.decompress(
        (OLD/"attempts.jsonl.gz").read_bytes()).splitlines()) if r["selected"]}
    out = []
    for row in csv.DictReader(io.StringIO(rows.decode("utf8")), delimiter="\t"):
        if row["condition"] != "bare-30-80-refill" or row["comparison"] != "same_cut":
            continue
        need(row["reason"] == "different_label" and row["change"] == "lost", "different change")
        b = batches[row["id"], "bare", 30]
        items = {key(node): (k, node) for k, node in enumerate(b["sequence"], 1)}
        loss_order, loss = items[row["source"]]
        keep_order, kept = items[row["blocking_source"]]
        marker = b["selection"]["80-refill"]["suppressed"][row["source"]]
        need(loss_order <= 24 and keep_order < loss_order and marker["iou"] >= .80
             and marker["by"] == row["blocking_source"] and loss["label"] == row["label"]
             and kept["label"] == row["blocking_label"], "bad blocker trace")

        def result_path(node):
            return attempts[rec.tid("bare", row["id"], node["source"][0])]

        out.append(dict(id=row["id"], gt=row["gt"], label=row["label"], gold=row["golden"],
                        area=row["area"], occlusion=row["occlusion"], multiplicity=row["multiplicity"],
                        original_iou=row["iou"], lost_rank=loss_order, lost_box=m.rectangle(loss),
                        lost_score=loss["score"], lost_index=loss["source"][1], lost_path=result_path(loss),
                        winner=kept["label"], state=row["blocking_state"], winner_rank=keep_order,
                        winner_box=m.rectangle(kept), winner_score=kept["score"], winner_index=kept["source"][1],
                        winner_path=result_path(kept), difference=kept["score"]-loss["score"], overlap=marker["iou"]))
    need(len(out) == 20, "different count")
    return sorted(out, key=lambda r: (r["id"], int(r["gt"])))


def generate(save):
    data = m.encode(extract())
    receipt = dict(script=sha(Path(__file__)), parent=sha(OUT/"scores/receipt.json"), table=digest(data))
    publish(OUT/"examples", {"lost.tsv": data, "receipt.json": packed(receipt)+b"\n"}, save)
    print("verified losses", digest(data))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    generate(cli.parse_args().save)
