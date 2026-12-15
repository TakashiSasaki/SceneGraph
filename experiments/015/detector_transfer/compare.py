"""Read-only comparison of pilot repeats and the 32 other development images."""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
sys.path.insert(0, str(FOLDER.parent))
from evaluate_detector import SIDES, VARIANTS, changes
from evaluate_core import HERE, bootstrap_weights
from detector import iou
from sg_log import packed, sha

GT = HERE.parent / "003" / "annotations.jsonl"
BOXES = HERE.parents[1] / ".local" / "data" / "openimages" / "bbox.csv"
META = ("size", "occluded", "occluded_strict", "same_class", "label", "side")
PINS = [GT, BOXES, HERE / "dataset/dev8.jsonl", HERE / "dataset/dev40.jsonl"]


def index(rows):
    ids = {x["id"]: x for x in rows}
    if len(ids) != len(rows):
        raise ValueError("duplicate image")
    return ids


def read_rows(path):
    return index([json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()])


def ref_boxes(ids):
    boxes = defaultdict(list)
    with BOXES.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            if row["ImageID"] not in ids or row["Confidence"] != "1":
                continue
            if any(row[k] != "0" for k in ("IsGroupOf", "IsDepiction", "IsInside")):
                continue
            boxes[row["ImageID"], row["LabelName"]].append((
                reader.line_num,
                [float(row[k]) for k in ("XMin", "YMin", "XMax", "YMax")], row["IsOccluded"]))
    return boxes


def join_box(official, bbox):
    ranked = sorted(((iou(box, bbox), line, flag) for line, box, flag in official), reverse=True)
    good = [(s, line, f) for s, line, f in ranked if s >= .90]
    strict = [(s, line, f) for s, line, f in ranked if s >= .99]

    def flag(rows):
        return rows[0][2] if len(rows) == 1 and rows[0][2] in ("0", "1") else "unknown"

    return dict(n_boxes=len(ranked), best_iou=ranked[0][0] if ranked else "",
                source_line=good[0][1] if len(good) == 1 else "",
                occluded=flag(good), occluded_strict=flag(strict),
                same_class=("multiple" if len(ranked) >= 2 else "single") if len(good) == 1 else "unknown")


def metadata(gt, boxes):
    result = {}
    for name, record in gt.items():
        for j, side in enumerate(SIDES, 1):
            mid = record["original"][f"LabelName{j}"]
            label = record[side]["label"]
            bbox = record[side]["bbox"]
            a, b, c, d = bbox
            area = (c-a)*(d-b)
            result[name, side] = dict(id=name, group=record["group"], side=side, label=label, mid=mid,
                                      area=area, size="lt1" if area < .01 else "lt5" if area < .05 else "ge5",
                                      **join_box(boxes[name, mid], bbox))
    return result


def validate(report, expected, meta):
    if (report["phase"] != f"dev{len(expected)}" or report["run_id"] != report["phase"]+"-v1"
            or not report["first_attempt"] or report["images"] != list(expected)
            or set(report["rows"]) != set(VARIANTS)):
        raise ValueError("wrong cohort or variants")
    for key, rows in report["rows"].items():
        if list(index(rows)) != list(expected):
            raise ValueError("misaligned detector images")
        for row in rows:
            for side in SIDES:
                ref = meta[row["id"], side]
                obs = row[side]
                if (row["group"] != ref["group"] or obs["label"] != ref["label"]
                        or not math.isclose(obs["area_fraction"], ref["area"], abs_tol=1e-12)):
                    raise ValueError("target changed")
            if row["p"] != row["n"] * (row["n"] - 1) // 2:
                raise ValueError("inconsistent candidate size")
            a, b = (row[s]["matches"] for s in SIDES)
            if (row["endpoints"] != bool(a)+bool(b) or
                    row["both"] != any(i != j for i in a for j in b)):
                raise ValueError("inconsistent matches")
        for x in ("both", "endpoints"):
            if sum(r[x] for r in rows) != report["variants"][key][x]:
                raise ValueError("inconsistent totals")
    for step in ("d08", "v03"):
        if list(index(report[step]["rows"])) != list(expected):
            raise ValueError("misaligned extra images")


def repeat(old, new):
    pairs = []
    for v in VARIANTS + ["d08", "v03"]:
        def get(r):
            return index(r["rows"][v] if v in VARIANTS else r[v]["rows"])
        previous, current = get(old), get(new)
        for name, before in previous.items():
            after = current[name]
            diff = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
            pairs.append(dict(variant=v, id=name, identical=not diff, changed_fields=",".join(diff),
                              **{x+"_same": before[x] == after[x] for x in ("status", "n", "both", "endpoints")
                                 if x in before}))
    return pairs


def estimate(part, key, rows, refs, weights):
    c = changes(refs, rows, weights)
    d = lambda k: sum(r[k] for r in rows)
    return dict(part=part, variant=key, images=len(rows), boxes=d("n"), pairs=d("p"),
                failed=sum(r["status"] != "ok" for r in rows), empty=d("normal_empty"),
                before=d("before_cap_valid_both"), cap_loss=sum(r["before_cap_valid_both"]
                              and r["status"] == "ok" and not r["both"] for r in rows),
                endpoints=d("endpoints"), both=d("both"), gained=len(c["gained_both"]),
                lost=len(c["lost_both"]), delta=c["both_delta"],
                low=c["both_ci95"][0], high=c["both_ci95"][1],
                both03=sum(r["sensitivity"]["0.3"]["both"] for r in rows),
                both07=sum(r["sensitivity"]["0.7"]["both"] for r in rows),
                gain_ids=",".join(c["gained_both"]), loss_ids=",".join(c["lost_both"]))


def stratify(part, key, rows, refs, metadata):
    counts = defaultdict(Counter)
    for cur, base in zip(rows, refs, strict=True):
        for side in SIDES:
            record = metadata[cur["id"], side]
            now = bool(cur[side]["matches"])
            prior = bool(base[side]["matches"])
            for dim in META:
                counts[dim, record[dim]].update(dict(targets=1, prior=int(prior), found=int(now),
                    gain=int(now and not prior), loss=int(prior and not now),
                    failed=int(cur["status"] != "ok"), cap=int(cur[side]["result"] == "over_cap")))
    return [dict(part=part, variant=key, dimension=k, value=v, **x)
            for (k, v), x in sorted(counts.items())]


def extras(part, report, ids):
    c = [x for r in report["d08"]["rows"] if r["id"] in ids for x in r["crops"]]
    p = [r for r in report["v03"]["rows"] if r["id"] in ids]
    return dict(part=part, images=len(ids), crops=len(c), repeated=sum(x["repeated"] for x in c),
                target_crops=sum(x["matches_target"] for x in c),
                target_repeated=sum(x["matches_target"] and x["repeated"] for x in c),
                **{k:sum(x[k] for x in p) for k in ("pairs", "both", "target_in_subset", "edges", "hit", "reverse")},
                bidirectional=sum(x["hit"] and x["reverse"] for x in p))


def render(table):
    out = io.StringIO()
    fields = list(dict.fromkeys(k for row in table for k in row))
    w = csv.DictWriter(out, fields, quoting=csv.QUOTE_ALL, delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    return out.getvalue().encode("utf8")


def build(pilot):
    small, full = [read_rows(p) for p in PINS[2:]]
    if len(small) != 8 or len(full) != 40 or not all(full[i] == x for i, x in small.items()):
        raise ValueError("unexpected split")
    for x in full.values():
        if sha(HERE / "dataset" / x["path"]) != x["sha256"]:
            raise ValueError("source photo mismatch")
    gt = read_rows(GT)
    if gt.keys() != full.keys():
        raise ValueError("reference ids")
    meta = metadata(gt, ref_boxes(gt))
    tables = defaultdict(list)
    pins = list(PINS)

    def measure(expected):
        f = HERE / "measurements" / f"dev{len(expected)}-v1-detector.json"
        pins.append(f)
        r = json.loads(f.read_bytes())
        validate(r, expected, meta)
        return r

    first = measure(small)
    jobs = [("original8", first, set(small))]
    if not pilot:
        now = measure(full)
        tables["repeats"] = repeat(first, now)
        jobs += [("repeat8", now, set(small)), ("other32", now, full.keys()-small.keys()),
                 ("all40", now, set(full))]
    for part, report, ids in jobs:
        by_key = {v:[r for r in data if r["id"] in ids] for v, data in report["rows"].items()}
        base = by_key["D00"]
        if sorted(Counter(r["group"] for r in base).values()) != [len(ids)//4]*4:
            raise ValueError("incorrect strata")
        w = bootstrap_weights(base)
        for key in VARIANTS:
            cur = by_key[key]
            tables["comparisons"].append(estimate(part, key, cur, base, w))
            tables["endpoints"].extend(stratify(part, key, cur, base, meta))
        tables["repeat_and_phrase"].append(extras(part, report, ids))
    tables["annotations"] = [r for r in meta.values() if not pilot or r["id"] in small]
    files = {k+".tsv":render(v) for k, v in tables.items()}
    files["inputs.json"] = packed({f.name:sha(f) for f in pins+[Path(__file__)]})+b"\n"
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    folder = FOLDER / "reports" / ("pilot" if args.pilot else "full")
    files = build(args.pilot)
    if args.save:
        folder.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        dest = folder / name
        if args.save and not dest.exists():
            with dest.open("xb") as f:
                f.write(data)
        if dest.read_bytes() != data:
            raise ValueError("different file: "+name)
        print(name, data.count(b"\n"), sha(dest))


if __name__ == "__main__":
    main()
