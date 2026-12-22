"""Inspect the exact model inputs generated from the two detector trials. No inference."""
from collections import Counter
from pathlib import Path
import sys

import location_detector as det
from location_detector import locate, src, log, require


def group(a, b, mapping):
    if not a["shown"] and not b["shown"]:
        return "no_subject"
    for key in ("shown", "ranked"):
        left, right = a[key], b[key]
        if key == "ranked":
            left, right = left[:3], right[:3]
        if [mapping.get(x) for x in left] != right:
            return "selection"
    return ("boxes" if a["shown"] == b["shown"] and a["ranked"][:3] == b["ranked"][:3]
            else "boxes_and_ids")


def variants(item, spec, nodes):
    prefix, marker, suffix = spec["prompt"].rpartition(" Candidates: ")
    require(marker, "no candidates")
    options = [nodes[x] for x in item["shown"]]
    def body(digits):
        return [dict(id=n["id"], label=n["label"], xyxy=[round(v, digits) for v in n["bbox"]])
                for n in options]
    require(log.packed(body(5)).decode() == suffix, "wrong candidate prompt")
    def variant(part):
        return dict(spec, prompt=prefix + marker + log.packed(part).decode())
    return {str(d): variant(body(d)) for d in (5, 4, 3, 2)} | {
        "no_xy": variant([dict(id=n["id"], label=n["label"]) for n in options])}


def calculate():
    folder = det.OUTPUT / "cpu-detector-first"
    panel = src.inputs()
    report = det.replay(folder, panel, det.requests(panel), det.config(4))
    require(report == log.read(folder/"comparison.json"), "different comparison")
    revised = {i: dict(panel[i], nodes=g["nodes"], edges=g["edges"], graph=log.digest(g))
               for i, g in report["graphs"].items()}
    before, a = src.design(panel)
    after, b = src.design(revised)
    require(before == log.read(src.PLAN) and after["calls"] == report["payloads"]["requests"]
            and after["cells"] == before["cells"] == report["payloads"]["cells"]
            and set(a) == set(b) and len(a) == 140, "upstream inputs changed")
    rows = []
    for pair in report["pairs"]:
        i = pair["photo"]
        x, y = before["cases"][i], after["cases"][i]
        kind = group(x, y, pair["alignment"]["mapping"])
        keys = [k for k, (m, _, _) in a.items() if m["photo"] == i]
        same = Counter({key: 0 for key in ("5", "4", "3", "2", "no_xy")})
        ids = lambda p: {n["id"]: n for n in p[i]["nodes"]}
        for k in keys:
            (ma, sa, ia), (mb, sb, ib) = a[k], b[k]
            require(ia == ib and ma["image"] == mb["image"] and ma["model"] == mb["model"]
                    and ma["form"] == mb["form"], "wrong pair")
            v1, v2 = variants(x, sa, ids(panel)), variants(y, sb, ids(revised))
            require(v1["5"] == sa and v2["5"] == sb, "prompt drift")
            for key in same:
                same[key] += int(v1[key] == v2[key])
        require((kind == "no_subject") == (not keys), "unexpected missing request")
        rows.append(dict(photo=i, medium=pair["medium"], kind=kind, old=len(x["shown"]),
                         new=len(y["shown"]), requests=len(keys), **same))
    require(sum(r["5"] for r in rows) == report["payloads"]["shared"] == 0, "unexpected reuse")
    head = list(rows[0])
    data = [head, *[[row[k] for k in head] for row in rows]]
    return rows, "".join("\t".join(map(str, x))+"\n" for x in data).encode()


if __name__ == "__main__":
    require(len(sys.argv) == 1, "no arguments")
    records, data = calculate()
    locate.materialize(det.DIR/"inputs.tsv", data, False)
    for kind in ("boxes", "boxes_and_ids", "selection", "no_subject"):
        subset = [r for r in records if r["kind"] == kind]
        print(kind, len(subset), "photos", {k: sum(r[k] for r in subset)
              for k in ("requests", "5", "4", "3", "2", "no_xy")})
