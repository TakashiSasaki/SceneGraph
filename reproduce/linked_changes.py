"""Compare choices for the 140 matched requests, counted once even when two widths share them."""
from collections import Counter
import csv

import detector_inputs
import linked
from linked import DIR, OUTPUT, log, locate, require

CHANGES = ("both_invalid", "now_valid", "now_invalid", "unmapped", "subject",
           "started", "withheld", "partner", "predicate", "unchanged")


def difference(a, b, mapping):
    if a["outcome"] != "ok":
        return "both_invalid" if b["outcome"] != "ok" else "now_valid"
    if b["outcome"] != "ok":
        return "now_invalid"
    subject, other = a["subject"], b["subject"]
    left, right = a["link"], b["link"]
    if subject is not None and subject not in mapping:
        return "unmapped"
    if (mapping[subject] if subject is not None else None) != other:
        return "subject"
    if left is None:
        return "unchanged" if right is None else "started"
    if right is None:
        return "withheld"
    if left[2] not in mapping:
        return "unmapped"
    if mapping[left[2]] != right[2]:
        return "partner"
    return "unchanged" if left[1] == right[1] else "predicate"


def classify(inputs, pairs, rows):
    types = {r["photo"]: r["kind"] for r in inputs}
    mappings = {r["photo"]: r["alignment"]["mapping"] for r in pairs}
    require(set(types) == set(mappings) and len(types) == 24, "photo set")
    unique = {}
    for r in rows:
        if r["source"] in ("geometry", "missing"):
            continue
        a, b = r["before"], r["after"]
        task = b["task"]
        require(task == a["task"] and r["source"] == "new", "different request match")
        model, _, form, photo = task.split("/")
        delta = difference(a, b, mappings[photo])
        require(delta in CHANGES, "unknown change")
        record = dict(task=task, photo=photo, medium=r["medium"], model=model, form=form,
                      inputs=types[photo], decision=delta, score=r["status"])
        require(unique.setdefault(task, record) == record, "different shared outcomes")
    require(Counter(x["photo"] for x in unique.values()) ==
            Counter({r["photo"]: int(r["requests"]) for r in inputs}) and len(unique) == 140,
            "unexpected unique requests")
    return [unique[k] for k in sorted(unique)]


def coordinate_differences(detector):
    panel = linked.src.inputs()
    diffs = {}
    for row in detector["pairs"]:
        i = row["photo"]
        shown = row["gpu"]["shown"]
        mapping = row["alignment"]["mapping"]
        if not shown or [mapping.get(x) for x in shown] != row["cpu"]["shown"]:
            continue
        a = {n["id"]: n["bbox"] for n in panel[i]["nodes"]}
        b = {n["id"]: n["bbox"] for n in detector["graphs"][i]["nodes"]}
        values = [abs(round(x,5) - round(y,5)) for k in shown
                  for x,y in zip(a[k], b[mapping[k]], strict=True)]
        diffs[i] = dict(coordinates=len(values), changed=sum(d>0 for d in values),
                        max_delta=format(max(values), ".5f"))
    return diffs


def calculate():
    # Recalculate the paired detector comparison and check both saved input designs.
    inputs, body = detector_inputs.calculate()
    locate.materialize(detector_inputs.det.DIR/"inputs.tsv", body, False)
    original = log.read(linked.ORIGINAL/"comparison.json")
    detector = log.read(OUTPUT/"cpu-detector-first/comparison.json")
    result = log.read(OUTPUT/"cpu-linked-first/comparison.json")
    design = log.read(OUTPUT/"cpu-linked-first/design.json")
    require(design["calls"] == detector["payloads"]["requests"] and
            design["cells"] == detector["payloads"]["cells"], "unpaired design")
    rows, totals = linked.compare(original, detector, design, result["selected"])
    require(rows == result["rows"] and totals == result["totals"], "paired scores changed")
    locate.materialize(DIR/"trials.tsv", linked.table(rows), False)
    diffs = coordinate_differences(detector)
    records = classify(inputs, detector["pairs"], rows)
    for record in records:
        coordinates = diffs.get(record["photo"])
        require(coordinates or record["inputs"] == "selection", "missing matched coordinates")
        record.update(coordinates or dict(coordinates="-", changed="-", max_delta="-"))
    return records


def table(records):
    import io
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(records[0]), delimiter="\t", lineterminator="\n")
    w.writeheader()
    w.writerows(records)
    return f.getvalue().encode("utf8")


if __name__ == "__main__":
    records = calculate()
    locate.materialize(DIR/"choices.tsv", table(records), False)
    for name in ("boxes", "boxes_and_ids", "selection"):
        for model in ("G", "Q"):
            subset = [r for r in records if r["inputs"] == name and r["model"] == model]
            print(name, model, len(subset), dict(Counter(r["decision"] for r in subset)),
                  dict(Counter(r["score"] for r in subset)))
