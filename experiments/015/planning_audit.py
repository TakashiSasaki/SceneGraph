"""Read historical outputs for experiment 015 planning. No inference or writes."""
import csv
import json
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import mean

EX = Path(__file__).resolve().parents[1]
DATA = EX.parent / ".local/data/openimages"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(name):
    with (DATA / name).open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def validation_pool(old):
    # Same group filters as 003/prepare_data.py, before downloads and visual checks.
    with (DATA / "classes.csv").open(encoding="utf-8") as stream:
        names = dict(csv.reader(stream))
    eligible = {r["ImageID"] for r in rows("images.csv")
                if r["License"].startswith("https://creativecommons.org/licenses/by/") and r["Author"]}
    excluded = set(old) | {f.stem for f in DATA.glob("*.jpg")}
    for name in ("core_real_manifest", "extra_real_manifest"):
        excluded.update(r["id"] for r in read(EX / "001" / (name + ".json"))["records"]
                        if r["dataset"].startswith("openimages"))
    people = {"Man", "Woman", "Boy", "Girl", "Person"}
    objects = {"Dog", "Bicycle", "Horse", "Chair", "Bottle", "Cup", "Coffee cup", "Wine glass", "Mug"}
    groups = {k: set() for k in ("holding", "person_on", "wearing", "object_on")}
    for row in rows("vrd.csv"):
        i, rel = row["ImageID"], row["RelationshipLabel"]
        if i not in eligible or i in excluded:
            continue
        a, b = names.get(row["LabelName1"]), names.get(row["LabelName2"])
        if a in people and rel == "holds" and b in objects:
            groups["holding"].add(i)
        elif a in people and rel in ("on", "ride") and b in {"Horse", "Bicycle", "Chair"}:
            groups["person_on"].add(i)
        elif a in people and rel == "wears" and b in {"Fedora", "Sun hat", "Cowboy hat"}:
            groups["wearing"].add(i)
        elif a in objects and rel == "on" and b == "Table":
            groups["object_on"].add(i)
    print("validation pool", {k: len(v) for k, v in groups.items()},
          "distinct", len(set.union(*groups.values())), "excluded IDs", len(excluded))


def iou(a, b):
    def area(x):
        return (x[2] - x[0]) * (x[3] - x[1])
    intersection = 1
    for j in (0, 1):
        intersection *= max(0, min(a[j+2], b[j+2]) - max(a[j], b[j]))
    return intersection / (area(a) + area(b) - intersection)


def merge(base, dino):
    result = list(base)
    for node in sorted(dino, key=lambda n: (-n["score"], n["label"], n["bbox"])):
        if not any(n["label"] == node["label"] and iou(n["bbox"], node["bbox"]) >= 0.8
                   for n in result):
            result.append(node)
    return result


def count_candidates(targets):
    aliases = read(EX / "003/config.json")["class_aliases"]
    counts = Counter()
    shared = 0
    for target in targets:
        i = target["id"]
        source = {
            "JQ": read(EX / "004/runs/direct1536" / f"{i}-direct.json"),
            "OG": read(EX / "013/runs/gemma" / f"{i}.json"),
            "D": read(EX / "003/runs/dino" / f"{i}.json"),
        }
        assert len({r["image_sha256"] for r in source.values()}) == 1
        pools = {}
        for name, record in source.items():
            assert record["status"] == "ok"
            nodes = record.get("graph", record)["nodes"]
            pools[name] = [dict(n, label=aliases.get(n["label"], n["label"]), key=(name, n["id"]))
                           for n in nodes]
        for name in ("JQ", "OG"):
            expanded = merge(pools[name], pools["D"])
            pools[name+"+D"] = expanded
            pools[name+"+2"] = expanded[:len(pools[name])+2]
        unique = set()
        for name, nodes in pools.items():
            ends = [{n["key"] for n in nodes if n["label"] == t["label"] and iou(n["bbox"], t["bbox"]) >= 0.5}
                    for t in (target["subject"], target["object"])]
            counts[name, "hits"] += sum(map(bool, ends))
            counts[name, "both"] += any(a != b for a in ends[0] for b in ends[1])
            pairs = {tuple(sorted((a["key"], b["key"]))) for a, b in combinations(nodes, 2)}
            counts[name, "pairs"] += len(pairs)
            unique.update(pairs)
        shared += len(unique)
    print("pool  objects  both  pairs")
    for name in pools:
        print(name, *(counts[name, k] for k in ("hits", "both", "pairs")))
    total = sum(n for (k, field), n in counts.items() if field == "pairs" and not k.endswith("+2"))
    print("five historical pools, pairs before / after sharing by source IDs", total, shared)
    return total, shared


def costs(total, shared, size):
    means = []
    for model in ("qwen", "gemma"):
        root = EX / "014/runs/pairs_v2/choice" / model
        records = [read(p) for p in root.glob("*.json")]
        assert len(records) == 1102 and all(r["status"] == "ok" for r in records)
        elapsed = mean(r["seconds"] for r in records)
        means.append(elapsed)
        edges = []
        for r in records:
            content = json.loads(r["response_text"])["choices"][0]["message"]["content"]
            edges.extend(json.loads(content)["edges"])
        loops = sum(e["subject_id"] == e["object_id"] for e in edges)
        print(model, "mean HTTP seconds", round(elapsed, 4), "raw edges", len(edges), "self", loops)
    for n in (total, shared):
        print("60-image projection for five pools only, choice requests / HTTP hours",
              round(n * 2 * 60 / size), round(n * sum(means) * 60 / size / 3600, 2))


if __name__ == "__main__":
    targets = [json.loads(line) for line in (EX / "003/annotations.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len({t["id"] for t in targets}) == len(targets) == 40
    costs(*count_candidates(targets), len(targets))
    if all((DATA / f).exists() for f in ("classes.csv", "images.csv", "vrd.csv")):
        validation_pool(t["id"] for t in targets)
    else:
        print("validation pool skipped (local Open Images CSV files unavailable)")
