"""Re-score the checked-in predictions. No GPU, server, model weights or network calls."""
import argparse
from collections import Counter
import csv
import gzip
from pathlib import Path
import hashlib
import json
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent / "experiments"
GRID = EXP / "016/scope_grid"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_bytes())


def records(path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rb") as f:
        return [json.loads(line) for line in f]


def table(path):
    with path.open(encoding="utf8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def unique(rows, field):
    by_id = {r[field]:r for r in rows}
    require(len(by_id) == len(rows), "duplicate "+field)
    return by_id


def predictions(name):
    return HERE/"graphs"/(name+".jsonl.gz")


def still(run):
    base = EXP / "015"
    sys.path.insert(0, str(base))
    import evaluate_core as e
    cfg = unique(table(base/"conditions.tsv"), "condition_id")
    test = run == "test-v1"
    gt = unique(records(base/"dataset/evaluation"/("annotations.jsonl" if test else "dev40-annotations.jsonl")), "id")
    hashes = unique(records(base/"dataset"/("images.jsonl" if test else "dev40.jsonl")), "id")
    shots = unique(records(predictions(run)), "id")
    require(len(cfg)==36 and len(gt)==(60 if test else 40) and shots.keys()==gt.keys()==hashes.keys(), "image set")
    computed = {}
    for key, shot in shots.items():
        require(shot["run"] == run and shot["sha256"] == hashes[key]["sha256"] and
                shot["graphs"].keys()==cfg.keys() and set(shot["pools"])==set(e.POOL_NAMES), "condition set "+key)
        for cid, graph in shot["graphs"].items():
            require(graph["pool"]==cfg[cid]["nodes"], "candidate pool "+cid)
            nodes = shot["pools"][graph["pool"]] or []
            ids = {n["uid"] for n in nodes}
            edges = graph["edges"]
            require(len(ids)==len(nodes) and all({x["subject_id"],x["object_id"]}<=ids for x in edges), "invalid edge")
            det = e.detect(gt[key],nodes)
            hits, reverse, _, _ = e.match(gt[key],det,edges)
            computed[cid,key] = dict(endpoints=det["endpoints"], both=det["both"], hit=bool(hits),
                                     reverse=bool(reverse), e=len(edges))
    saved = read(base/"measurements"/(run+".json"))["selected"]["rows"]
    expected = {(cid,x["id"]):x for cid,rows in saved.items() for x in rows}
    require(len(computed)==sum(map(len,saved.values())) and computed.keys()==expected.keys(), "case count")
    for pair, result in computed.items():
        for k,value in result.items():
            require(expected[pair][k]==value, f"{pair} {k}: {value} != {expected[pair][k]}")
    print(f"{run}: {len(shots)} images x {len(cfg)} conditions = {len(computed)} matched records")
    for method in ("A-OQ-PQ","A-OQD-PQ","A-OG-PG","A-OGD-PG","B-JGD-PQ"):
        subset = [r for (cid,_),r in computed.items() if cid==method]
        print(" ",method,"both",sum(x["both"] for x in subset),"hit",sum(x["hit"] for x in subset),
              "forward only",sum(x["hit"] and not x["reverse"] for x in subset),
              "edges",sum(x["e"] for x in subset))
    return computed


def nested():
    sys.path.insert(0,str(EXP/"016/still_storage"))
    import metric
    gt = unique(records(predictions("r22-reference")),"id")
    design = table(GRID/"registration/units.tsv")
    require(len(gt)==6 and len(design)==432 and len({(x["run_id"],x["task_id"]) for x in design})==432,
            "grid design")
    totals = Counter()
    trials = sorted({r["run_id"] for r in design})
    included = 0
    for name in trials:
        folder = GRID/"reports"/name
        if not predictions(name).is_file():
            require(not (folder/"receipt.json").exists(), "missing prediction copy "+name)
            continue
        seal = read(folder/"receipt.json")
        original = gzip.decompress(predictions(name).read_bytes())
        require(hashlib.sha256(original).hexdigest() == seal["pin"]["predictions.jsonl"], "prediction checksum "+name)
        source = unique([json.loads(line) for line in original.splitlines()], "task_id")
        desired = {x["task_id"] for x in design if x["run_id"]==name}
        require(desired <= source.keys() and len(desired)==seal["records"], "incomplete run "+name)
        report = folder/"results.jsonl.gz"
        require(hashlib.sha256(report.read_bytes()).hexdigest()==seal["hashes"][report.name], "changed report")
        expected = {r["condition"]+"/"+r["id"]:r for r in records(report)}
        require(desired==expected.keys(), "different evaluation scope "+name)
        for key in sorted(desired):
            row = source[key]
            ref = gt[row["id"]]
            require(row["sha256"] == ref["sha256"] and row["run_id"]==name, "wrong source image")
            result = metric.score(row,ref,[])
            fixed = expected[key]
            require(all(fixed[k]==v for k,v in result.items() if k!="counts") and
                    all(fixed["counts"][k]==v for k,v in result["counts"].items()), "score differs "+name+" "+key)
            totals.update(result["counts"])
        included += 1
    require(included>0 and totals["n"]>0, "no scored runs")
    print(f"C02: {included}/{len(trials)} runs, {totals['n']}/{len(design)} graphs re-scored, "
          f"{totals['ok']} complete, {totals['hits']} correct directed relations")
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",choices=("015","016","both"),nargs="?",default="both")
    args = parser.parse_args()
    if args.experiment != "016":
        for run in ("dev40-v1","test-v1"):
            still(run)
    if args.experiment != "015":
        nested()
