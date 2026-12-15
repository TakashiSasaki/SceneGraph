"""Materialize the reviewed 015 sample. Re-running verifies existing files without replacing them."""
import csv
import io
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from dataset import (CACHE, CLASSES, EVAL, GROUPS, LABELS, OLD, OUT, RELS, inspect_image,
                     lines, panel, rank, raw_files, read, rows, sha, sheet)


def save(path, content):
    if isinstance(content, str):
        content = content.encode("utf8")
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f"Existing data differ; use a separate version: {path}")
        return
    path.write_bytes(content)


def compact(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def jsonl(path, records):
    save(path, "".join(compact({"schema_version": 1, "run_id": "015-dataset-v1", **r}) + "\n" for r in records))


def template(name, keys, records):
    buf = io.StringIO(newline="")
    out = csv.DictWriter(buf, fieldnames=keys, lineterminator="\n")
    out.writeheader()
    out.writerows(records)
    save(EVAL / name, buf.getvalue())


def filtered(pool, screening):
    seen = set(pool["prior_ids"])
    hashes = set(pool["prior_hashes"])
    records, decisions = [], []
    for group in GROUPS:
        count = 0
        for pos, item in enumerate(pool["items"][group], 1):
            i = item["id"]
            assert item["rank"] == rank(pool["split"], i)
            meta = item["metadata"]
            assert meta["Author"].strip() and meta["License"].startswith("https://creativecommons.org/licenses/by/")
            reason = screening["exclude"].get(i) or item.get("error")
            if i in seen:
                reason = "ID already selected"
            elif item.get("sha256") in hashes:
                reason = "duplicate image bytes"
            decisions.append({"id": i, "group": group, "eligible_position": pos, "rank_hash": item["rank"],
                              "sha256": item.get("sha256"), "accepted": not reason, "reason": reason or "eligible"})
            if not reason:
                records.append(item)
                count += 1
                seen.add(i)
                hashes.add(item["sha256"])
            if i == screening["reviewed_through"][group]:
                break
        if count != 15 or i != screening["reviewed_through"][group]:
            raise ValueError(f"Screening does not establish 15 accepted images for {group}")
    return records, decisions


def image_record(item, p):
    image = inspect_image(p)
    if image["sha256"] != item["sha256"] or (image["width"], image["height"]) != (item["width"], item["height"]):
        raise ValueError(f"Image changed: {p}")
    return {"id": item["id"], "path": Path(os.path.relpath(p, OUT)).as_posix(), **image}


def subset(targets, split, per_group):
    ids = []
    for group in GROUPS:
        candidates = [t["id"] for t in targets if t["group"] == group]
        ids.extend(sorted(candidates, key=lambda i: rank(split, i))[:per_group])
    assert len(ids) == 4 * per_group == len(set(ids))
    return ids


def development():
    targets = lines(OLD / "annotations.jsonl")
    images = [image_record(r, OLD / r["path"]) for r in lines(OLD / "images.jsonl")]
    assert len(images) == len(targets) == 40 and {r["id"] for r in images} == {t["id"] for t in targets}
    sample = subset(targets, "validation", 2)
    jsonl(OUT / "dev40.jsonl", images)
    jsonl(OUT / "dev8.jsonl", [r for r in images if r["id"] in sample])
    jsonl(EVAL / "dev40-annotations.jsonl", targets)
    return images, targets, sample


def other_objects(split, ids):
    directory, sources = raw_files(split)
    with (directory / "classes.csv").open(encoding="utf8", newline="") as stream:
        names = dict(csv.reader(stream))
    boxes = defaultdict(list)
    for r in rows(directory / "bbox.csv"):
        if r["ImageID"] not in ids or r["IsGroupOf"] == "1" or r["IsDepiction"] == "1":
            continue
        name = names.get(r["LabelName"])
        if name in LABELS:
            box = [float(r[k]) for k in ("XMin", "YMin", "XMax", "YMax")]
            if 0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1:
                boxes[r["ImageID"]].append(({"label": LABELS[name], "bbox": box}, r))
    return boxes, sources


def overlap(a, b):
    x, y, u, v = a
    w, z, s, t = b
    intersection = max(0, min(u, s)-max(x, w)) * max(0, min(v, t)-max(y, z))
    return intersection / ((u-x)*(v-y) + (s-w)*(t-z) - intersection)


def candidate(i, a, predicate, b, kind, original=None):
    args = [i, a["bbox"], b["bbox"], predicate]
    key = sha(compact(args).encode())
    return {"candidate_id": key, "image_id": i, "subject": a, "predicate": predicate,
            "object": b, "kind": kind, "source_box": original}


def review(pool, images, targets, sample):
    split = "validation" if pool == "dev" else "test"
    boxes, sources = other_objects(split, set(sample))
    paths = {r["id"]: (OUT / r["path"]).resolve() for r in images}
    evidence, missing = [], []
    for t in targets:
        i, a, b, p = t["id"], t["subject"], t["object"], t["predicate"]
        evidence.append(candidate(i, b, p, a, "reverse"))
        if i not in sample:
            continue
        alternatives = [candidate(i, a, rel, b, "predicate") for rel in RELS.values() if rel != p]
        evidence.append(min(alternatives, key=lambda x: x["candidate_id"]))
        others = []
        for obj, raw in boxes[i]:
            if obj["label"] == b["label"] and max(overlap(x["bbox"], obj["bbox"]) for x in (a, b)) < 0.5:
                others.append(candidate(i, a, p, obj, "alternate_object", raw))
        if others:
            evidence.append(min(others, key=lambda x: x["candidate_id"]))
        else:
            missing.append({"id": i, "reason": "no distinct same-label object in eligible bbox annotations"})
    assert len({e["candidate_id"] for e in evidence}) == len(evidence)
    evidence.sort(key=lambda r: r["candidate_id"])
    jsonl(EVAL / (pool + "-negative-candidates.jsonl"), evidence)
    jsonl(EVAL / (pool + "-missing-alternates.jsonl"), missing)
    template(pool + "-relation-review.csv", ["candidate_id", "judgement", "reviewer", "date", "notes"],
             [{"candidate_id": r["candidate_id"]} for r in evidence])
    template(pool + "-class-review.csv", ["image_id", "class", "judgement", "reviewer", "date", "notes"],
             [{"image_id": i, "class": name} for i in sorted(sample) for name in CLASSES])
    for kind, records in [("relations", evidence), ("targets", targets)]:
        tiles = []
        for r in records:
            i = r.get("image_id") or r["id"]
            caption = r.get("candidate_id", i)[:16]
            tile = panel(paths[i], caption, r)
            tiles.append(tile.replace(paths[i].as_posix(), Path(os.path.relpath(paths[i], EVAL)).as_posix()))
        sheet(EVAL / f"{pool}-{kind}.html", tiles, columns=3)
    return {"split": split, "csv": sources, "sample_ids": sample, "n": len(targets),
            "negative_candidates": dict(Counter(e["kind"] for e in evidence)), "no_alternate": len(missing),
            "class_checks": len(sample) * len(CLASSES)}


def main():
    dev, dev_targets, dev_sample = development()
    screening = read(EVAL / "screening.json")
    split = screening["split"]
    assert split == "test"
    pool = read(CACHE / split / "pool.json")
    selected, decisions = filtered(pool, screening)
    images, targets, metadata = [], [], []
    attribution = ["# 実験015　独立比較用の写真", "",
                   "[Open Images V6](https://storage.googleapis.com/openimages/web/download_v6.html) のtest分割。"
                   "[CVDF](https://github.com/cvdfoundation/open-images-dataset) 配布のJPEGを変更せず保存。"
                   "点検用HTMLでは枠とラベルを別に重ねて表示する。以下は公式メタデータの作者・写真ページ・ライセンス。", ""]
    for row in sorted(selected, key=lambda r: r["id"]):
        i = row["id"]
        source = CACHE / split / "images" / (i + ".jpg")
        dest = OUT / "images" / source.name
        assert sha(source.read_bytes()) == row["sha256"]
        save(dest, source.read_bytes())
        images.append(image_record(row, dest))
        targets.append(row["target"])
        meta = row["metadata"]
        metadata.append({**images[-1], "split": split, "source_url": row["source_url"], "metadata": meta})
        author = meta["Author"].replace("[", "\\[").replace("]", "\\]").replace("\n", " ")
        attribution.append(f'- [{i}]({meta["OriginalLandingURL"]}) — {author} '
                           f'([CC BY {meta["License"].rstrip("/").split("/")[-1]}]({meta["License"]}))')
    assert len(images) == len({r["sha256"] for r in images}) == 60
    assert all(r["exif_orientation"] == 1 and r["metadata"]["Rotation"] in ("", "0.0", "0") for r in metadata)
    sample = subset(targets, split, 5)
    jsonl(EVAL / "annotations.jsonl", targets)
    jsonl(EVAL / "selection.jsonl", decisions)
    jsonl(EVAL / "metadata-exclusions.jsonl", pool["excluded"])
    jsonl(EVAL / "screened-pool.jsonl", ({"id": i, "sha256": digest} for i, digest in sorted(
        {r["id"]: r.get("sha256") for group in pool["items"].values() for r in group}.items())))
    jsonl(OUT / "sources.jsonl", metadata)
    save(OUT / "ATTRIBUTION.md", "\n".join(attribution) + "\n")
    summary = {
        "schema_version": 1, "run_id": "015-dataset-v1", "previous_ids": pool["prior_ids"],
        "previous_hashes": pool["prior_hashes"], "eligible": pool["eligible"],
        "selected": dict(Counter(t["group"] for t in targets)),
        "split": split, "selection_decisions": len(decisions),
        "development": review("dev", dev, dev_targets, dev_sample),
        "independent": review("test", images, targets, sample),
        "human_review": "pending", "image_selection": screening["reviewer"],
    }
    save(EVAL / "summary.json", json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    jsonl(OUT / "images.jsonl", images)
    print(summary["selected"])
    for k in ("development", "independent"):
        print(k, summary[k]["negative_candidates"], "class checks", summary[k]["class_checks"])


if __name__ == "__main__":
    main()
