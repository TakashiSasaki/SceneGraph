"""Reference-only diagnosis after rank scoring. This script creates no predictions."""
import argparse
import csv
import gzip
import io
import json

from common import HERE, load, need, normalize, rows, save, sha
from rank import overlap
from score import at_least_half


def inspect(t, words, refs, primary):
    token = normalize(t["text"])
    matches = [r for r in refs if normalize(r["utf8_string"]) == token]
    same = [r for r in matches if r["image_id"] == t["ann_id"].split("_")[0]]
    here = [r for r in words if r["image"] == t["image"]]
    geometry = [r for r in here if at_least_half(r["bbox"], t["bbox"])]
    exact = [r for r in geometry if normalize(r["raw"]) == token]
    locals_ = [r for r in here if normalize(r["raw"]) == token]
    best_iou = max((overlap(r["bbox"], t["bbox"]) for r in locals_), default=0)
    need(bool(exact) == primary["any_word"], "suppression removed a valid region")
    diagnosis = ("first" if primary["word1"] else "lower_rank" if exact else
                 "other_transcription" if geometry else "no_overlapping_word")
    return dict(id=t["id"], token=token, annotation=t["ann_id"], reference_count=len(matches),
                within_photo=len(same), matching_ocr_boxes=len(locals_), max_iou=round(best_iou, 4),
                overlapping_ocr_boxes=len(geometry), outcome=primary["outcome"], diagnosis=diagnosis)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()
    for name,h in load(HERE / "frozen.json").items():
        need(sha(HERE / name) == h, "changed input")
    words = json.loads(gzip.decompress((HERE / "ocr.json.gz").read_bytes()))["words"]
    refs = rows(HERE / "words.jsonl")
    primary = {r["id"]:r for r in rows(HERE/"scores.jsonl") if r["method"]=="all"}
    checks = [inspect(t, words, refs, primary[t["id"]]) for t in rows(HERE / "truth.jsonl")]
    out = io.StringIO()
    writer = csv.DictWriter(out, list(checks[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(checks)
    save(HERE/"diagnosis.tsv", out.getvalue().encode(), args.save)
    print(len(checks), "anchors,", sum(r["reference_count"] > 1 for r in checks), "with competitors")


if __name__ == "__main__":
    main()
