"""Retrospective score on the frozen rankings. Reuse the earlier 3D evaluation."""
from collections import defaultdict
import gzip
import json
from pathlib import Path
import sys
from unittest.mock import patch

import query_rank as qr
from query_rank import am, pd, lr, search, HERE, DEST, OPTIONS, digest, packed, sha, require, stable
from score_marks import tsv
import lexical_score as ls

OUT = HERE/"reports"


def frozen():
    qr.register()
    evidence = pd.read(DEST/"receipt.json")
    require(evidence["plan"] == sha(HERE/"plan.json") and evidence["ocr"] == sha(am.rm.OUT/"receipt.json")
            and evidence["code"] == sha(Path(qr.__file__)) and evidence["tasks"] == 30720, "changed input")
    def load(name):
        file = DEST / (name+".json.gz")
        require(sha(file) == evidence["files"][file.name], "unverified ranks")
        return json.loads(gzip.decompress(file.read_bytes()))
    return load("scenes"), load("ranked")


def rows(views, ranks):
    with patch.object(lr, "NAMES", list(OPTIONS)):
        detail, groups, summary, proof = ls.evaluate_search(views,ranks)
    require(len(detail) == len(ranks) == 30720, "missing score")
    totals = []
    changes = []
    for key, items in sorted(groups.items()):
        method, form, level, kind = key.split("/")
        _, base, mode = OPTIONS[method]
        original = groups["/".join((base,form,level,kind))]
        meta = dict(condition=method, base=base, ocr=mode, form=form, level=level, kind=kind)
        counts = {k:v for k,v in summary[key].items() if k != "states"}
        counts["with_candidates"] = sum(x["proposed"] > 0 for x in items)
        counts["returned"] = sum(x["proposed"] for x in items)
        counts["states"] = packed(summary[key]["states"]).decode()
        if kind == "identity":
            counts["incorrect_first"] = sum(x["proposed"] > 0 and not x["item_1"] for x in items)
            for field in ("item_1","item_3","when_1","when_3","parent_1","parent_3","exact_1","exact_3"):
                compare = ls.paired(original,items,field)
                counts[field+"_gain"] = len(compare["gained"])
                counts[field+"_loss"] = len(compare["lost"])
                require(counts[field] == compare["common"] + counts[field+"_gain"], "unpaired result")
                if mode != "off":
                    changes.append(dict(**meta,field=field,**compare))
        totals.append(dict(**meta,**counts))
    pairs = defaultdict(dict)
    for x, r in zip(detail, ranks, strict=True):
        for k in ("form","condition","id","level"):
            require(x[k] == r[k], "reordered output")
        raw, base, mode = OPTIONS[r["condition"]]
        pairs[base,r["form"],r["id"],r["level"]][mode] = x
    require(len(pairs) == 7680 and all(len(x)==4 for x in pairs.values()), "incomplete group")
    for (*_, level), group in pairs.items():
        if level == 1:
            require(len({packed({k:v for k,v in x.items() if k!="condition"}) for x in group.values()})==1,
                    "I1 should ignore recognized text")
    return detail, totals, changes, proof


def run(save):
    inputs = frozen()
    detail, totals, changes, truth = rows(*inputs)
    files = {"details.json.gz":lr.zjson(detail), "summary.tsv":tsv(totals),
             "changes.json.gz":lr.zjson(changes)}
    receipt = dict(rank=sha(DEST/"receipt.json"), scripts=[sha(Path(__file__)),sha(Path(ls.__file__)),
                   sha(HERE.parent/"score_marks.py")], labels=truth, rows=len(detail), groups=len(totals),
                   files={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    for name, payload in files.items():
        stable(OUT/name,payload,save)
    print(len(detail), len(totals), digest(receipt))


if __name__ == "__main__":
    run("--save" in sys.argv)
