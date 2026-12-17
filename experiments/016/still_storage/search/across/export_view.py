"""Export the 24-photo queries as a local, read-only evidence viewer."""
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import sys

from design import HERE, S, CUES, ORDERS, c, digest, packed, plan, require, save_or_check, sha
import rank

sys.path.insert(0, str(HERE.parent / "inspect"))
import build


def rows(path):
    with gzip.open(path, "rt", encoding="utf8", newline="") as stream:
        if ".tsv" in path.name:
            yield from csv.DictReader(stream, delimiter="\t")
        else:
            yield from map(json.loads, stream)


def key(x):
    return (x["family"] + "/" + x["condition"], x["request"], x["cue"], x["order"])


def assemble():
    refs, _, methods, requests, _, _ = plan()
    folder = HERE / "reports"
    proof = json.loads((folder / "receipt.json").read_bytes())
    for root, hashes in ((folder, proof["files"]), (S, proof["inputs"])):
        for name, h in hashes.items():
            require(sha(root / name) == h, name)
    photos = build.photos()
    for x in photos.values():
        for k in ("file", "credits"):
            source = (build.HERE / x[k]).resolve()
            require((HERE / x[k]).resolve() == source and source.is_file(), "different photo root")
    queries = {x["id"]: x for x in requests if x["scope"] == "all"}
    methods = [f + "/" + k for f, k in methods]
    images, items = {}, {}
    for row in rows(folder / "index.jsonl.gz"):
        i, name = row["image"], row["family"] + "/" + row["condition"]
        require(row["sha256"] == photos[i]["sha256"] and (i, name) not in images, "media key")
        images[i, name] = row
        items.setdefault(name, {})[i] = dict(status=row["outcome"], graph=row["graph"], nodes={
            n["id"]: {k: n[k] for k in ("label", "text", "color", "bbox")} for n in row["nodes"]})
    require(len(images) == 1296 and len(queries) == 20 and set(items) == set(methods), "index scope")
    scores = {key(x): x for x in rows(folder / "searches.tsv.gz") if x["scope"] == "all"}
    cases = {}
    for x in rows(folder / "targets.tsv.gz"):
        if x["scope"] == "all":
            cases.setdefault(key(x), []).append(x)
    out = {name: {} for name in methods}
    for x in rows(folder / "ranked.jsonl.gz"):
        if x["scope"] != "all":
            continue
        name, qid, cue, order = k = key(x)
        q = queries[qid]
        ts, totals = cases.pop(k), scores.pop(k)
        catalog = [images[i, name] for i in q["images"]]
        cards = rank.retrieve(catalog, q["query"], cue, order)
        require(packed(cards) == packed(x["cards"]) and len(cards) == int(totals["candidates"]),
                "changed list")
        require(sorted(v["positive"] for v in ts) == q["targets"], "missing positive")
        targets = {v["image"]: v for v in ts}
        visible = []
        for card in cards[:10]:
            i, n = card["image"], card["node"]
            t = targets.get(i)
            hit = bool(t and int(t["rank"]) == card["rank"])
            if hit:
                require(t["expected"] == n, "different object")
            require(all(j in items[name][i]["nodes"] for j in card["path"]), "missing path")
            visible.append([i, card["path"], card["links"], card["status"], card["best"], card["worst"],
                            2 if hit and int(t["full10"]) else int(hit)])
        for n in (1, 3, 10):
            require(sum(r[-1] > 0 for r in visible[:n]) == sum(int(t[f"target{n}"]) for t in ts)
                    and sum(r[-1] == 2 for r in visible[:n]) == sum(int(t[f"full{n}"]) for t in ts)
                    and sum(r[3] == "answered" for r in visible[:n]) == int(totals[f"guides{n}"]), "top k")
        out[name].setdefault(qid, {})[cue + "/" + order] = [len(cards), visible, {
            i: [int(t["rank"]), int(t["best"]), int(t["worst"])] for i, t in targets.items()}]
    require(not scores and not cases and all(set(v) == set(queries) and all(
        len(m) == len(CUES)*len(ORDERS) for m in v.values()) for v in out.values()), "incomplete viewer")
    data = dict(photos=photos, methods=methods, queries={k: x["query"] for k, x in queries.items()},
                index=items, results=out, source=sha(folder / "receipt.json"))
    body = b"const SG_CATALOG=" + packed(data).replace(b"<", b"\\u003c") + b";\n"
    receipt = dict(images=len(photos), methods=len(methods), queries=len(queries), index=len(images),
                   rankings=len(queries)*len(methods)*len(CUES)*len(ORDERS), data=digest(body),
                   source=data["source"], export=sha(Path(__file__)), photo=sha(Path(build.__file__)))
    return {"catalog-data.js": body, "view-proof.json": packed(receipt) + b"\n"}


if __name__ == "__main__":
    for k, v in assemble().items():
        save_or_check(HERE / k, v, "--save" in sys.argv)
        print(k, len(v), digest(v))
