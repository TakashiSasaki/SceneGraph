"""Post-hoc follow-up. Compare context before/after suppression on exactly the same saved OCR."""
import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path

from context import (REPORT, digest, evidence, execute, iou, need, normalize, output, pack,
                     score, sources)


def read_id(w):
    return w["image"], w["pass"], w.get("source"), w.get("angle")


def groups(ids, words):
    result = []
    for k in ids:
        w = words[k]
        for cluster in result:
            head = words[cluster[0]]
            if head["image"] == w["image"] and iou(head["bbox"], w["bbox"]) >= .5:
                cluster.append(k)
                break
        else:
            result.append([k])
    return result


def medoid(cluster, words):
    # Select an observed rectangle. Do not average the coordinates, confidence or string.
    def cost(k):
        return sum(1 - iou(words[k]["bbox"], words[v]["bbox"]) for v in cluster)
    return min(cluster, key=cost)


def restrict(ordered, supports, terms):
    if not terms or len(ordered) <= 1:
        return ordered
    return [k for k in ordered if supports.get(k)]


def variant(block, run, mode, words, passes, frames, sizes, queries, *_):
    need(block["run"] == run and block["mode"] == mode, "block mismatch")
    by_term = defaultdict(list)
    for w in words:
        by_term[normalize(w["raw"])].append(w)
    saved = {}
    results = []
    for t in block["targets"]:
        q = queries[t["id"]]
        terms = q["context"]
        idx = {term: defaultdict(list) for term in terms}
        for term in terms:
            for v in by_term[term]:
                idx[term][v["image"]].append(v)
        candidates = sorted(by_term[q["term"]],
                            key=lambda w: (-w["conf"], w["image"], passes.index(w["pass"]), w["index"]))
        lookup = {w["uid"]: w for w in candidates}
        saved.update(lookup)
        all_ids = list(lookup)
        clusters = groups(all_ids, lookup)
        heads = [g[0] for g in clusters]
        need(heads == t["orders"]["base"], "suppression drift")
        scores, same, supports = {}, {}, {}
        for k, w in lookup.items():
            local = {term: {w["image"]: [v for v in idx[term][w["image"]] if read_id(v) == read_id(w)]}
                     for term in terms}
            for name, index, acc in [("all", idx, scores), ("same", local, same)]:
                hit = evidence(w, terms, index, frames, sizes, {})
                value = score("near", hit, terms)
                if value:
                    acc[k] = value
                    supports.setdefault(k, {})[name] = {
                        a: b["exact"]["uid"] for a, b in hit.items() if b["exact"]["gap"] <= 3}
        after = sorted(heads, key=lambda k: -scores.get(k, 0))
        need(after == t["orders"]["near"], "late context differs")
        representatives = {g[0]: medoid(g, lookup) for g in clusters}

        def early(acc):
            ids = sorted(all_ids, key=lambda k: -acc.get(k, 0))
            return [g[0] for g in groups(ids, lookup)]

        variants = dict(base=heads, near=after, early=early(scores), same_read_early=early(same),
                        medoid=[representatives[k] for k in heads],
                        near_medoid=[representatives[k] for k in after],
                        abstain=restrict(after, scores, terms))
        need(all(len(set(v)) == len(v) and set(v) <= set(all_ids) for v in variants.values()),
             "not a fixed candidate")
        results.append(dict(id=t["id"], query=q, clusters=clusters, support=supports,
                            all_scores=scores, same_scores=same, orders=variants))
    ids = {k for t in results for s in t["support"].values() for matches in s.values() for k in matches.values()}
    saved.update({w["uid"]: w for w in words if w["uid"] in ids})
    return dict(run=run, mode=mode, words=saved, targets=results)


def freeze(save):
    rows = [variant(b, *args) for b, args in zip(execute(), sources(), strict=True)]
    raw = b"".join(pack(row) for row in rows)
    path = REPORT / "suppression.jsonl.gz"
    if save and not path.exists():
        output(path, gzip.compress(raw, mtime=0), True)
    need(gzip.decompress(path.read_bytes()) == raw, "suppression drift")
    output(REPORT / "suppression-lock.json",
           pack(dict(rankings=digest(raw), frozen=digest((REPORT / "frozen.json").read_bytes()),
                     code=digest(Path(__file__).read_bytes()))), save)
    print("verified", len(rows), "blocks before scoring", digest(raw))
    return rows


def assess(rows, save):
    from assess import references, overlap, tabulate

    targets, _, legacy = references()
    details, summary = [], []
    for block in rows:
        words = block["words"]
        metrics = defaultdict(list)
        for t in block["targets"]:
            ref = targets[t["id"]]
            ids = [k for g in t["clusters"] for k in g]
            hits = {k: overlap(words[k], ref) for k in ids}
            best = max(hits.values(), default=0)
            best_id = max(hits, key=hits.get) if best else ""
            sup = next((g[0] for g in t["clusters"] if best_id in g), "")
            for policy, order in t["orders"].items():
                first = order[0] if order else ""
                pos = next((j for j, k in enumerate(order, 1) if hits[k] >= .5-1e-12), 0)
                if policy == "base":
                    original_hit = pos == 1
                    original_photo = bool(first) and words[first]["image"] == ref["image"]
                wrong = bool(first) and pos != 1
                s = dict(run=block["run"], mode=block["mode"], policy=policy, id=t["id"], target=ref["ann_id"],
                         raw=len(ids), common_photo=sum(words[k]["image"] == ref["image"] for k in ids),
                         best_iou=round(best, 6), best=best_id, head=sup, head_iou=round(hits.get(sup, 0), 6),
                         attainable_raw=int(best >= .5-1e-12), kept=len(order), first=first,
                         first_iou=round(hits.get(first, 0), 6), position=pos, returned=int(bool(first)),
                         image1=int(bool(first) and words[first]["image"] == ref["image"]),
                         word1=int(pos == 1), word3=int(0 < pos <= 3), any_word=int(pos > 0), wrong=int(wrong),
                         gain=int(not original_hit and pos == 1), loss=int(original_hit and pos != 1),
                         withheld_wrong=int(bool(t["orders"]["base"]) and not original_hit and not first),
                         withheld_photo=int(original_photo and not first))
                metrics[policy].append(s)
                details.append(s)
        for p, scores in metrics.items():
            sums = {k: sum(x[k] for x in scores)
                    for k in ("returned", "image1", "word1", "word3", "any_word", "attainable_raw",
                              "wrong", "gain", "loss", "withheld_wrong", "withheld_photo")}
            if p == "base":
                prior = legacy[block["run"]][block["mode"]]
                need(all(prior[k] == sums[k] for k in ("returned", "image1", "word1", "word3", "any_word")),
                     "baseline metrics changed")
            summary.append(dict(run=block["run"], mode=block["mode"], policy=p, **sums,
                                gained=" ".join(x["id"] for x in scores if x["gain"]),
                                lost=" ".join(x["id"] for x in scores if x["loss"])))
    output(REPORT / "suppression.tsv", tabulate(summary), save)
    raw = tabulate(details)
    path = REPORT / "suppression-queries.tsv.gz"
    if save and not path.exists():
        output(path, gzip.compress(raw, mtime=0), True)
    need(gzip.decompress(path.read_bytes()) == raw, "suppression scores changed")
    print("verified", len(details), "follow-up results", digest(raw))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("rank", "score"))
    cli.add_argument("--save", action="store_true")
    opt = cli.parse_args()
    if opt.stage == "rank":
        freeze(opt.save)
    else:
        assess(freeze(False), opt.save)
