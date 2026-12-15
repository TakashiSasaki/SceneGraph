"""D08 replay, post-hoc geometry controls and public evidence. All files stay in recheck/."""
import argparse
from collections import defaultdict
import csv
import gzip
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from trace_d08 import (FOCUS, HERE, NAME, OI, PIN, ROOT, audit, core, detector, digest,
                       dx, packed, replay, require, sha)
from compare import crop_summary

OFFSETS = HERE / "offsets.jsonl"
OFFSETS_PIN = "fe64c2b6215dfdddbe2aad8dd1481350db0fd501690d383c4f550bcf1e66afe7"
REPORT = HERE / "reports"
ARMS = ("official", "local_ok", "subpixel")


def public_boxes(images):
    # Seek to the 40 development image ranges only. No external or held-out annotations.
    refs = audit.references(images)
    source = audit.pinned()["files"]
    names_path = OI / "classes.csv"
    require(sha(OFFSETS) == OFFSETS_PIN and sha(names_path) == source[names_path.relative_to(ROOT).as_posix()],
            "annotation sources changed")
    with names_path.open(encoding="utf-8-sig", newline="") as f:
        names = dict(csv.reader(f))
    boxes = defaultdict(list)
    verification = []
    ids = {p["id"] for p in images}
    for loc in map(json.loads, OFFSETS.read_bytes().splitlines()):
        i = loc["image"]
        require(i in ids and loc["name"] in ("bbox.csv", "validation-annotations-human-imagelabels.csv"),
                "unexpected source range")
        with (OI / loc["name"]).open("rb") as f:
            header = f.readline()
            f.seek(loc["offset"])
            data = f.read(loc["end"]-loc["offset"])
        require(digest(data) == loc["sha256"], "selected public annotation block changed")
        for n, row in enumerate(csv.DictReader(io.StringIO((header+data).decode("utf-8-sig"))), loc["line"]):
            require(row["ImageID"] == i, "annotation image mismatch")
            label = names.get(row["LabelName"], "")
            if loc["name"] == "bbox.csv":
                if row["Confidence"] != "1" or row["IsGroupOf"] == "1" or row["IsDepiction"] == "1":
                    continue
                bbox = [float(row[k]) for k in ("XMin", "YMin", "XMax", "YMax")]
                boxes[i].append(dict(label=label, line=n, mid=row["LabelName"], bbox=bbox,
                                     occluded=int(row["IsOccluded"]), truncated=int(row["IsTruncated"])))
                k = core.norm(label)
                if k in audit.CLASSES:
                    require(n in refs[i, k]["box_lines"], "wrong bounding box line")
            elif label in ("Cattle", "Horse"):
                require(i == FOCUS and row["Source"] == "verification", "wrong evidence")
                verification.append(dict(image=i, label=label, line=n, confidence=int(row["Confidence"])))
    require({v["label"]: v["confidence"] for v in verification} == {"Horse": 0, "Cattle": 1}
            and refs[FOCUS, "horse"]["negative_lines"] == [313568], "absence changed")
    return refs, boxes, verification


def controls(rect, size, seed):
    # Inverse of unclipped margin .20 on each side, ignoring outward rounding and clipping.
    whole = dx._mapped([0, 0, 1, 1], rect, size)
    centered = dx._mapped([1/7, 1/7, 6/7, 6/7], rect, size)
    return detector.iou(seed, whole), detector.iou(seed, centered)


def common_boxes(seed, test, label, boxes):
    return [r["line"] for r in boxes if core.norm(r["label"]) == label
            and min(detector.iou(seed, r["bbox"]), detector.iou(test, r["bbox"])) >= .5]


def assess_crop(x, arm, boxes):
    require(arm in ARMS, "unrecognized condition")
    active = arm == "subpixel" or (x["parent"] if arm == "official" else x["local"]) == "ok"
    proposal = (x["diagnostic"] if arm == "subpixel" else x["best"]) if active else None
    seed, kind = x["seed"]["bbox"], x["seed"]["label"]
    whole, centered = controls(x["rect"], x["size"], seed)
    common, top = [], None
    if proposal:
        b = proposal["mapped"]
        common = common_boxes(seed, b, kind, boxes)
        top = max(((detector.iou(b, r["bbox"]), r["line"], r["label"]) for r in boxes), default=None)
    peak = proposal["iou"] if proposal else 0.
    return dict(arm=arm, image=x["image"], seed=x["seed"]["id"], label=kind, state=x["state"],
                parent=x["parent"], local=x["local"], full=int(x["full"]),
                image_area=x["area_ratio"], eligible=int(active), any_box=int(bool(proposal)),
                peak=peak if active else "NA", repeated=int(peak >= .5) if active else "NA",
                crop_iou=whole, center_iou=centered, matched_lines=common,
                closest_iou=top[0] if top else "NA", closest_line=top[1] if top else "NA",
                closest_label=top[2] if top else "NA", task=x["task"])


def summarize(rows):
    for arm in ARMS:
        selected = [x for x in rows if x["arm"] == arm]
        for tag in ("all", "full", "partial", "presence_evidence", "absent", "unknown", "parent_invalid"):
            subset = [r for r in selected if tag in ("all", r["state"], "full" if r["full"] else "partial")
                      or (tag == "parent_invalid" and r["parent"] == "invalid")]
            valid = [r for r in subset if r["eligible"]]
            for threshold in (.5, .8):
                hits = [r for r in valid if r["peak"] >= threshold]
                yield dict(arm=arm, subset=tag, threshold=threshold, seeds=len(subset), eligible=len(valid),
                           any_box=sum(r["any_box"] for r in valid), repeated=len(hits),
                           both_on_same_public_box=sum(bool(r["matched_lines"]) for r in hits),
                           repeat_with_other_top_box=sum(r["closest_iou"] >= .5 and
                               core.norm(r["closest_label"]) != r["label"] for r in hits),
                           whole_crop=sum(r["crop_iou"] >= threshold for r in valid),
                           centered=sum(r["center_iou"] >= threshold for r in valid),
                           model_only_vs_whole=sum(r["peak"] >= threshold > r["crop_iou"] for r in valid),
                           whole_only_vs_model=sum(r["crop_iou"] >= threshold > r["peak"] for r in valid))


def invalid_rows(records):
    for x in records:
        for t in x["traces"]:
            if t["stage"] == "invalid_coordinate":
                g = t["geometry"]
                yield dict(image=x["image"], seed=x["seed"]["id"], label=x["seed"]["label"],
                           state=x["state"], index=t["index"], score=t["decoded"]["score"],
                           raw_cxcywh=t["decoded"]["cxcywh"], raw_xyxy=t["decoded"]["corners"],
                           crop=x["rect"], pixel_xyxy=t["decoded"]["xyxy"], sides=g["outside"],
                           over_px=g["over_px"], tolerance_px=g["tolerance_px"], outside_photo=g["outside_photo"],
                           mapped_unclipped=g["projected"], mapped_clipped=g["alternative"],
                           clipped_iou=x["diagnostic"]["iou"], task=x["task"])


def case_analysis(x, boxes, verification):
    seed = x["seed"]
    result = x["best"]
    require(x["image"] == FOCUS and x["state"] == "absent" and seed["label"] == "horse"
            and x["full"] and x["crop_sha256"] != x["image_sha256"] and result, "case changed")
    neighbors = [dict(**r, seed_iou=detector.iou(seed["bbox"], r["bbox"]),
                      repeat_iou=detector.iou(result["mapped"], r["bbox"])) for r in boxes]
    neighbors.sort(key=lambda r: -r["repeat_iou"])
    alternatives = [dict(**n) for n in x["neighbors"] if n["iou"] >= .8]
    require(neighbors[0]["label"] == "Cattle" and neighbors[0]["line"] == 158374, "unexpected nearest class")
    return dict(image=x["image"], size=x["size"], seed=seed, result=result, competing=alternatives,
                public=neighbors, verification=verification, task=x["task"], source=x["seed_response"],
                query_response=x["response"], bundle=x["bundle"], photo_sha256=x["image_sha256"],
                crop_sha256=x["crop_sha256"])


def analyze(records, images, official, refs, boxes, verification):
    check = []
    absent = []
    for r in records:
        ref = refs[r["image"], r["seed"]["label"]]
        require((r["state"], r["direct"], r["class_row"]) == (ref["state"], ref["direct"], ref["line"]),
                "wrong public classification")
        if r["state"] == "absent":
            absent.append(r)
        check.append(dict(image=r["image"], label=r["seed"]["label"], state=r["state"], direct=r["direct"],
                          status=r["parent"], candidates=r["comparisons"],
                          repeated=r["best"] is not None and r["best"]["iou"] >= .5))
    require(audit.tabulate(list(crop_summary(check))) == official, "D08 metrics differ")
    case, = absent
    case_result = case_analysis(case, boxes[case["image"]], verification)
    by_crop = [assess_crop(x, arm, boxes[x["image"]]) for arm in ARMS for x in records]
    result = {"summary.tsv": audit.tabulate(list(summarize(by_crop))),
              "by_crop.tsv": audit.tabulate(by_crop),
              "invalid.tsv": audit.tabulate(list(invalid_rows(records))),
              "horse.json": packed(case_result) + b"\n",
              "trace.jsonl.gz": b"".join(packed(x)+b"\n" for x in records)}
    exports = [v for x in records for v in x["traces"]]
    seal = dict(scope=NAME, parent_sha256=PIN, offsets=OFFSETS_PIN,
                code={name: sha(HERE / name) for name in ("review.py", "trace_d08.py")},
                images=len(images), crops=len(records), queries=10*len(images)+len(records),
                local_candidates=len(exports), score_max_error=max(t["decoded"]["score_error"] for t in exports),
                exact_pixel_boxes=len(exports), decoded_sha256={k: digest(v) for k, v in result.items()})
    result["receipt.json"] = packed(seal)+b"\n"
    return result


def publish(data, save):
    require(REPORT.resolve() == REPORT, "unexpected destination")
    if save and not REPORT.exists():
        with TemporaryDirectory(dir=HERE) as tmp:
            stage = Path(tmp)/"report"
            stage.mkdir()
            for name, raw in data.items():
                (stage/name).write_bytes(gzip.compress(raw, mtime=0) if name.endswith(".gz") else raw)
            stage.rename(REPORT)
    require(REPORT.is_dir() and {p.name for p in REPORT.iterdir()} == set(data), "report incomplete")
    for k, v in data.items():
        actual = (REPORT/k).read_bytes()
        require((gzip.decompress(actual) if k.endswith(".gz") else actual) == v, "report drift " + k)


def run(save):
    records, images, official = replay()
    outputs = analyze(records, images, official, *public_boxes(images))
    publish(outputs, save)
    print("verified", NAME, "D08", digest(outputs["receipt.json"]))
    for line in outputs["summary.tsv"].decode().splitlines():
        if "\tall\t" in line or line.startswith("arm\t"):
            print(line)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    run(parser.parse_args().save)
