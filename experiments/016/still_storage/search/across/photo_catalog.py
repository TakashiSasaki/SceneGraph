"""Verify original single-photo results, then judge pre-registered catalog searches."""
from collections import Counter, defaultdict
import gzip
from itertools import product
import json
from pathlib import Path
import sys
from design import (HERE, S, CUES, ORDERS, LIMITS, s, c, plan, sha, digest, packed, require, save_or_check)
import rank


def inputs(refs, questions, sources):
    """Bind the same 1,296 images and one-to-one matches to both saved score sets."""
    traces, graphs = {}, {}
    dependencies = {HERE / k for k in ("PROTOCOL.md", "registration.json", "design.py", "rank.py")}
    dependencies.add(Path(__file__))
    for mode in s.MODES:
        folder = HERE.parent / "reports" / mode
        proof = json.loads((folder / "receipt.json").read_bytes())
        dependencies.add(folder / "receipt.json")
        for base, hashes in ((S, proof["sources"]), (folder, proof["files"])):
            for file, h in hashes.items():
                require(sha(base / file) == h, "changed source " + file)
        for row in c.unpack(folder / "evidence.jsonl.gz"):
            key = (row["family"], row["condition"], row["image"])
            require(key not in traces, "duplicate judgment")
            traces[key] = row
    by_image = defaultdict(list)
    for q in questions:
        by_image[q["image"]].append(q)
    for f in s.INPUTS:
        raw, scores, paths = s.load(f)
        dependencies.update(paths)
        for g in raw:
            i, name = g["id"], g["condition"]
            key = (f, name, i)
            old = traces[key]
            _, result = s.audit(g, refs[i], by_image[i], scores[i, name])
            require(key not in graphs and old["sha256"] == g["image"] == sources[i]["sha256"]
                    and all(packed(old[k]) == packed(v) for k, v in result.items()), "changed graph or match")
            graphs[key] = dict(family=f, condition=name, graph=digest(g), source=sources[i]["path"],
                               **rank.image_index(g))
    require(len(graphs) == len(traces) == 1296 and graphs.keys() == traces.keys(), "input coverage")
    return graphs, traces, {p.relative_to(S).as_posix(): sha(p) for p in dependencies}


def hit_at(value, limit):
    return int(0 < value <= limit)


def judge_target(cards, q, prior, same):
    """A node ID alone is not a match. Require the photo too."""
    local = [x for x in cards if x["image"] == q["image"]]
    expected = prior["expected"]
    found = [x for x in local if x["node"] == expected[0]]
    require(len(found) <= 1, "duplicate target node")
    match = found[0] if found else None
    values = s.judge(match, expected, q["predicates"], prior["medium"] == "synthetic") if match else {}
    record = dict(image=q["image"], medium=prior["medium"], scene=prior["scene"],
                  outcome=prior["outcome"], expected=expected[0] or "-", local=len(local),
                  image_rank=local[0]["rank"] if local else 0, rank=match["rank"] if match else 0,
                  best=match["best"] if match else 0, worst=match["worst"] if match else 0,
                  available=int(prior["outcome"] == "ok"), mapped=int(expected[0] is not None))
    for k in LIMITS:
        t = hit_at(record["rank"], k)
        record.update({f"image{k}": hit_at(record["image_rank"], k), f"target{k}": t,
                       f"first{k}": int(t and values["first"]), f"full{k}": int(t and values["full"]),
                       f"certain{k}": hit_at(record["worst"], k), f"possible{k}": hit_at(record["best"], k)})
    if same:
        require([x["node"] for x in cards] == prior["order"], "original ranking")
        for n in (1, 3):
            old = prior["predictions"]["top" + str(n)]
            require(all(record[k+str(n)] == int(any(v[k] for v in old)) for k in ("target", "first", "full")),
                    "original search score")
    return record


def judge_query(cards, targets):
    """Shared Japanese query: count each suggestion and path just once."""
    positives = {x["image"] for x in targets}
    extras = [v for v in cards if v["image"] not in positives]
    stats = dict(positives=len(targets), candidates=len(cards), images=len({v["image"] for v in cards}),
                 unlisted=int(bool(extras)), unlisted_guide3=int(any(x["status"] == "answered" for x in extras[:3])))
    for n in LIMITS:
        hits = sum(t[f"target{n}"] for t in targets)
        full = sum(t[f"full{n}"] for t in targets)
        guides = sum(x["status"] == "answered" for x in cards[:n])
        require(0 <= full <= guides and full <= hits <= n, "miscounted results")
        stats.update({f"cards{n}": len(cards[:n]), f"photos{n}": len({x["image"] for x in cards[:n]}),
                      f"guides{n}": guides, f"inspect{n}": guides-full, f"some{n}": int(hits > 0),
                      f"every{n}": int(hits == len(targets)), f"route{n}": int(full > 0)})
    return stats


def batches(groups, rows):
    result = defaultdict(list)
    for row in rows:
        result[tuple(row[k] for k in groups)].append(row)
    return result


def summary(cases, queries):
    keys = ("family", "condition", "scope", "cue", "order", "medium")
    by_target = batches(keys, cases)
    by_query = batches(keys, queries)
    require(by_target.keys() == by_query.keys(), "incomplete request groups")
    targets = ["mapped", "available"] + [k+str(n) for k, n in
               product(("image", "target", "first", "full", "certain", "possible"), LIMITS)]
    counts = ["unlisted", "unlisted_guide3"] + [k+str(n) for k, n in
              product(("cards", "photos", "guides", "inspect", "some", "every", "route"), LIMITS)]
    totals = []
    for group in sorted(by_target):
        meta = dict(zip(keys, group, strict=True))
        items, searches = by_target[group], by_query[group]
        real = meta["medium"] == "real"
        require(len(items) == (16 if real else 8) and
                len(searches) == (16 if real else 4 if meta["scope"] in ("all", "medium") else 8),
                "invalid denominator")
        row = dict(**meta, targets=len(items), queries=len(searches))
        for data, fields in ((items, targets), (searches, counts)):
            row.update({k: sum(x[k] for x in data) for k in fields})
        f, cond, _, cue, order, medium = group
        base = {r["positive"]: r for r in by_target[f, cond, "given", cue, order, medium]}
        for k in ("target1", "target3", "full3", "certain3", "target10"):
            require(all(x[k] <= base[x["positive"]][k] for x in items), "rival images improved local rank")
            row[k + "_lost"] = sum(base[x["positive"]][k] - x[k] for x in items)
        totals.append(row)
    return totals


def run(save=False):
    refs, qs, methods, searches, jobs, sources = plan()
    questions = {q["id"]: q for q in qs}
    graphs, old, pins = inputs(refs, qs, sources)
    cases, requests, ranks = [], [], []
    index = 0
    for (f, name), search, cue, order in product(methods, searches, CUES, ORDERS):
        catalog = [graphs[f, name, i] for i in search["images"]]
        cards = rank.retrieve(catalog, search["query"], cue, order)
        scope = search["scope"]
        meta = dict(family=f, condition=name, request=search["id"], scope=scope, cue=cue, order=order)
        same = (scope, cue, order) == ("given", "parsed", "plain")
        batch = []
        for answer in search["targets"]:
            q = questions[answer]
            prior = old[f, name, q["image"]]
            require(jobs[index] == dict(**meta, positive=answer), "unregistered job")
            record = judge_target(cards, q, prior, same)
            batch.append(record)
            cases.append(dict(**jobs[index], **record))
            index += 1
        require(len({x["medium"] for x in batch}) == 1, "mixed positive group")
        stats = judge_query(cards, batch)
        requests.append(dict(**meta, medium=batch[0]["medium"], **stats))
        ranks.append(packed(dict(**meta, cards=cards)) + b"\n")
    require(index == len(jobs) == 46656 and len(requests) == len(ranks) == 42768, "trial count")
    totals = summary(cases, requests)
    require(len(totals) == 3888, "total coverage")
    files = {"summary.tsv": c.as_tsv(totals),
             "index.jsonl.gz": s.lines([graphs[k] for k in sorted(graphs)]),
             "targets.tsv.gz": gzip.compress(c.as_tsv(cases), mtime=0),
             "searches.tsv.gz": gzip.compress(c.as_tsv(requests), mtime=0),
             "ranked.jsonl.gz": gzip.compress(b"".join(ranks), mtime=0)}
    proof = dict(index=len(graphs), targets=len(cases), searches=len(requests), groups=len(totals),
                 inputs=pins, outcomes=Counter(x["outcome"] for x in graphs.values()),
                 files={k: digest(v) for k, v in files.items()})
    files["receipt.json"] = packed(proof) + b"\n"
    for name, blob in files.items():
        save_or_check(HERE / "reports" / name, blob, save)
    print(len(cases), len(requests), len(totals), proof["outcomes"], digest(proof))


if __name__ == "__main__":
    run("--save" in sys.argv)
