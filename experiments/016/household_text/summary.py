"""Paired gain/loss report. Count condition cells, not independent trials."""
from evidence import digest, parse, provenance, publish, read, require, sha, stable, unpacked, validate
from collections import Counter
import csv
from itertools import product


def read_table(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream))


def paired(totals,selected):
    cases = []
    for v in selected:
        key = tuple(v[n] for n in ("group","condition","label","cadence","direction"))
        b = totals[key]
        require(all(b[k]==v[k] for k in ("opportunities","both","sequences","failed_pairs")),
                "different input denominator")
        cases.append((b,v))
    summary = dict(conditions=len(cases))
    for col in ("same_identity","wrong_identity","unresolved","unbroken","fragmented","robust_same"):
        diffs = [int(v[col])-int(b[col]) for b,v in cases]
        summary[col] = dict(more=sum(d>0 for d in diffs),equal=diffs.count(0),less=sum(d<0 for d in diffs),
                            delta_sum=sum(diffs),minimum=min(diffs),maximum=max(diffs))
        if col in ("same_identity","wrong_identity","unresolved"):
            added = sum(int(v["added_"+col]) for b,v in cases)
            removed = sum(int(v["removed_"+col]) for b,v in cases)
            require(added-removed==sum(diffs),"change mismatch")
            summary[col].update(added=added,removed=removed)
    summary["directional_disagreement"] = sum(int(v["forward_only"])+int(v["backward_only"]) for b,v in cases)
    summary["cells_disagree"] = sum(float(v["forward_only"])+float(v["backward_only"])>0 for b,v in cases)
    return summary


def summarize(folder):
    judged = folder/"evaluation"
    inspect = folder/"word_locations"
    m = validate(judged,["totals.csv","states.csv","changes.jsonl.gz","shared_candidates.jsonl.gz",
                         "transitions.jsonl.gz","chains.jsonl.gz"])
    words = validate(inspect,["word_locations.jsonl.gz"])
    require(words["scores"]==sha(judged/"manifest.json"),"stale word locations")
    rows = read_table(judged/"totals.csv")
    base = {tuple(v[n] for n in ("group","condition","label","cadence","direction")):v
            for v in rows if v["method"]=="appearance"}
    require(len(rows)==1080 and len(base)==360, "incomplete experiment")
    delta = {}
    presence = {}
    observed = unpacked(inspect/"word_locations.jsonl.gz")
    for fit,cadence in product(("any","same"),("stride2","target15","adjacent","chronological")):
        for method,direction in product(("appearance","text","unique"),("forward","backward","mutual")):
            group = [v for v in rows if v["cadence"]==cadence and v["direction"]==direction
                     and v["method"]==method and v["label"]==fit]
            require(len(group)==15,"missing condition")
            k = "/".join([cadence,fit,method,direction])
            delta[k] = paired(base,group)
            tag = "/".join([method,fit,direction])
            used = [r for r in observed if cadence in r["cadences"].split("|") and tag in r["selected"]]
            presence[k] = Counter(r["category"]+"/"+r["state"]+"/"+
                                  ("supported" if r["mask_support"] else "unverified") for r in used)
    summary = dict(inputs=dict(scores=sha(judged/"manifest.json"),location=sha(inspect/"manifest.json")),
                   note="Repeated scenes, frames and objects across 15 conditions. Counts are paired differences.",
                   code=provenance(["summary.py"]))
    return summary,{"paired.json":stable(delta),"text_links.json":stable(presence)}


if __name__=="__main__":
    folder,check = parse(__doc__)
    meta,files = summarize(folder)
    publish(folder/"summary",meta,files,check)
