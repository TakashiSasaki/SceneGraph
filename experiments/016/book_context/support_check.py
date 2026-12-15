"""Inspect already locked OCR supports using public word boxes only after ranking."""
import argparse
import gzip
import json
from pathlib import Path

from assess import overlap, references, tabulate
from context import (MEDIA, REPORT, digest, gap, need, normalize,
                     output, pack, checked)


def nearest(target, refs, term, size):
    choices = [(gap(target["bbox"], x["bbox"], size), k) for k, x in refs.items()
               if x["image"] == target["image"] and x["token"] == term]
    return min(choices)[1] if choices else ""


def review(block, targets, labels, sizes):
    words = block["words"]
    for q in block["targets"]:
        ref = targets[q["id"]]
        order = q["orders"]["early"]
        if not order or not q["query"]["context"]:
            continue
        w = words[order[0]]
        for term in q["query"]["context"]:
            key = q["support"].get(w["uid"], {}).get("all", {}).get(term)
            local = nearest(ref, labels, term, sizes[ref["image"]])
            row = dict(run=block["run"], mode=block["mode"], id=q["id"], target=ref["ann_id"],
                       token=q["query"]["term"], first=w["uid"], image=w["image"], context=term,
                       support=key or "", raw="", conf="", gap="", closest_ref=local, match_ref="",
                       match_iou="", nearest_iou="", status="no_support", target_iou=round(overlap(w, ref), 6))
            if key:
                v = words[key]
                need(w["image"] == v["image"] and normalize(v["raw"]) == term, "wrong support")
                candidates = [(overlap(v, x), k) for k, x in labels.items() if x["token"] == term]
                best, annotation = max(candidates, default=(0, ""))
                status = ("unmatched" if best < .5-1e-12 else "other_photo" if v["image"] != ref["image"]
                          else "nearest" if local == annotation else "different_word")
                row.update(raw=v["raw"], conf=v["conf"], gap=round(gap(w["bbox"], v["bbox"], sizes[v["image"]]), 6),
                           match_ref=annotation if best else "", match_iou=round(best, 6),
                           nearest_iou=round(overlap(v, labels[local]), 6) if local else "", status=status)
            yield row


def run(save):
    seal = json.loads((REPORT / "suppression-lock.json").read_bytes())
    checked(Path(__file__).with_name("suppression.py"), seal["code"])
    checked(REPORT / "frozen.json", seal["frozen"])
    raw = gzip.decompress((REPORT / "suppression.jsonl.gz").read_bytes())
    need(digest(raw) == seal["rankings"], "rank changed")
    targets, labels, _ = references()
    sizes = {p["id"]: p["size"] for p in map(json.loads, (MEDIA / "inputs.jsonl").read_bytes().splitlines())}
    rows = [r for line in raw.splitlines() for r in review(json.loads(line), targets, labels, sizes)]
    out = tabulate(rows)
    output(REPORT / "links.tsv", out, save)
    output(REPORT / "links-lock.json", pack(dict(links=digest(out), code=digest(Path(__file__).read_bytes()),
                                                 ranks=seal["rankings"])), save)
    print("verified", len(rows), "links", digest(out))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    run(cli.parse_args().save)
