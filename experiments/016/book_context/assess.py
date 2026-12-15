"""Check locked predictions first. Join public word boxes only for evaluation."""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path

from context import (GROUP, HERE, MEDIA, MODES, POLICIES, READ, REPORT, checked, digest,
                     execute, iou, need, normalize, output, pack)

REFS = {
    "raw": "e9edb1bd961cd1033520fa9a6af3e58d1d79c819c473753469cbb5ccc46644a2",
    "clean": "9fafca9dde32f531a0360d18d2e5a7897315a379f398fe0dc24511a99554db28",
    "original": "ae763d6d0868bbe45200f7774b61403ec7b035255f77b8210630d4d864d63950",
}
METRICS = ("returned", "image1", "word1", "word3", "any_word")


def references():
    old = {k: json.loads(checked(READ / name, REFS[k]))
           for k, name in [("raw", "summary.json"), ("clean", "clean-summary.json")]}
    need(old["raw"]["sources"] == old["clean"]["sources"], "reference mismatch")

    def rows(name):
        raw = checked(MEDIA / name, old["raw"]["sources"]["books_media/" + name])
        return [json.loads(line) for line in raw.splitlines()]

    mapping = {r["openimages_id"]: r["id"] for r in rows("credits.jsonl")}
    sizes = {r["id"]: r["size"] for r in map(json.loads, (MEDIA / "inputs.jsonl").read_bytes().splitlines())}
    labels = {}
    for r in rows("words.jsonl"):
        if r["utf8_string"] != ".":
            image = mapping[r["image_id"]]
            w, h = sizes[image]
            x, y, dx, dy = r["bbox"]
            labels[r["id"]] = dict(image=image, token=normalize(r["utf8_string"]),
                                   bbox=[x/w, y/h, (x+dx)/w, (y+dy)/h])
    targets = {r["id"]: r for r in rows("truth.jsonl")}
    need(len(labels) == 567 and len(targets) == 24 and sum(t["kind"] == "volume"
                                                            for t in targets.values()) == 5, "label counts")
    for t in targets.values():
        ann = labels[t["ann_id"]]
        need(ann["image"] == t["image"] and ann["token"] == normalize(t["text"])
             and iou(ann["bbox"], t["bbox"]) > 1 - 1e-9, "wrong word " + t["id"])
    scores = checked(MEDIA / "scores.jsonl", REFS["original"])
    orig = [r for r in map(json.loads, scores.splitlines()) if r["method"] == "all"]
    need(len(orig) == 24, "original scores")
    totals = {}
    for k, v in old.items():
        totals[k] = v["groups"][GROUP]["totals"]
        totals[k]["original"] = {m: sum(r[m] for r in orig) for m in METRICS}
    return targets, labels, totals


def overlap(w, ref):
    return iou(w["bbox"], ref["bbox"]) if w["image"] == ref["image"] else 0


def evaluation(words, target, labels, trial, p):
    ids = trial["orders"][p]
    q = trial["query"]
    need(q["term"] == normalize(target["text"]), "wrong query term")
    first = words[ids[0]] if ids else None
    first_pos = next((j for j, k in enumerate(ids, 1) if overlap(words[k], target) >= .5-1e-12), 0)
    top_match = bool(ids) and first["image"] == target["image"]
    alternate = []
    if first and first_pos != 1:
        alternate = [a for a, ref in labels.items()
                     if ref["token"] == q["term"] and overlap(first, ref) >= .5-1e-12]
    scores = trial["score"].get(p, {})
    base = trial["orders"]["base"]
    ties = [uid for uid in base if words[uid]["conf"] == words[base[0]]["conf"]]
    near = trial["swap"] if p == "near_swap" else q["context"]
    return dict(id=target["id"], target=target["ann_id"], image=target["image"], kind=target["kind"],
                token=q["raw"], context=" ".join(near), policy=p, count=len(ids),
                returned=int(bool(ids)), image1=int(top_match), word1=int(first_pos == 1),
                word3=int(0 < first_pos <= 3), any_word=int(first_pos > 0), position=first_pos,
                volume=int(first_pos == 1 and target["kind"] == "volume"),
                first=ids[0] if ids else "", raw=first["raw"] if first else "",
                photo=first["image"] if first else "", confidence=first["conf"] if first else "",
                iou=round(overlap(first, target), 6) if first else "", other_word=" ".join(alternate),
                supported=len(scores), first_score=scores.get(ids[0], 0) if ids else 0,
                first_changed=int(ids[:1] != base[:1]), order_changed=int(ids != base),
                base_tie=len(ties), base_tie_images=len({words[k]["image"] for k in ties}),
                any_base_tie_hit=int(any(overlap(words[k], target) >= .5-1e-12 for k in ties)))


def compare(block, targets, labels, old):
    run, mode, words = block["run"], block["mode"], block["words"]
    queries = block["targets"]
    need(len(queries) == 24 and set(targets) == {t["id"] for t in queries}, "missing question")
    base, details, summary = {}, [], []
    for p in POLICIES:
        scores = []
        for t in queries:
            r = evaluation(words, targets[t["id"]], labels, t, p)
            if p == "base":
                base[t["id"]] = r
            ref = base[t["id"]]
            need(ref["any_word"] == r["any_word"], "changed attainable set")
            if p.startswith("tie_"):
                need(ref["confidence"] == r["confidence"], "tie changed confidence")
            r["gain"] = int(r["word1"] > ref["word1"])
            r["loss"] = int(r["word1"] < ref["word1"])
            r["base_position"] = ref["position"]
            r["photo_gain"] = int(r["image1"] > ref["image1"])
            r["photo_loss"] = int(r["image1"] < ref["image1"])
            r["promoted"] = int(0 < r["position"] < ref["position"])
            r["demoted"] = int(r["position"] > ref["position"] > 0)
            scores.append(r)
            details.append(dict(run=run, mode=mode, **r))
        summed = {k: sum(x[k] for x in scores)
                  for k in METRICS + ("volume", "photo_gain", "photo_loss", "gain", "loss",
                                      "promoted", "demoted", "first_changed", "order_changed")}
        if p == "base":
            need(all(summed[k] == old[run][mode][k] for k in METRICS), "baseline counts " + mode)
        summary.append(dict(run=run, mode=mode, policy=p, **summed,
                            with_support=sum(x["supported"] > 0 for x in scores),
                            other_word=sum(bool(x["other_word"]) for x in scores),
                            changed=" ".join(x["id"] for x in scores if x["first_changed"]),
                            gained=" ".join(x["id"] for x in scores if x["gain"]),
                            lost=" ".join(x["id"] for x in scores if x["loss"])))
    return details, summary


def tabulate(rows):
    buf = io.StringIO()
    out = csv.DictWriter(buf, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return buf.getvalue().encode("utf8")


def main(save):
    blocks = execute()
    targets, labels, old = references()
    summary, details = [], []
    for block in blocks:
        d, s = compare(block, targets, labels, old)
        summary += s
        details += d
    need(len(details) == 2*len(MODES)*len(POLICIES)*24, "missing conditions")
    results = {"summary.tsv": tabulate(summary), "queries.tsv.gz": tabulate(details),
               "twos.tsv": tabulate([x for x in details if x["token"] == "2" and x["run"] == "raw"])}
    for name, content in results.items():
        path = REPORT / name
        if name.endswith(".gz"):
            if save and not path.exists():
                output(path, gzip.compress(content, mtime=0), True)
            need(gzip.decompress(path.read_bytes()) == content, "query scores changed")
        else:
            output(path, content, save)
    output(REPORT / "scored.json", pack(dict(scores=len(details), refs=REFS,
                                              frozen=digest((REPORT / "frozen.json").read_bytes()),
                                              code=digest(Path(__file__).read_bytes()),
                                              decoded_sha256={k: digest(v) for k, v in results.items()})), save)
    print("verified", len(details), "query results,", len(summary), "totals")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    main(cli.parse_args().save)
