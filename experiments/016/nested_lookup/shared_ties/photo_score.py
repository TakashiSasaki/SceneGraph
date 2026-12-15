"""Evaluate sealed rankings by distinct photos. AI references are not physical labels."""
import argparse
from collections import Counter
import csv
import gzip
import io
from pathlib import Path
from unittest.mock import patch

from photo_rank import (ARMS,D,METHODS,ALL,EXP,LOOKUP,PREVIOUS,OUT,verify,compute,
                        old,inputs,sha,digest,gzrows,read,packed,require)
import evaluate_ties as parent_score


def baselines(kind,parents):
    directory = ALL if kind=="all" else inputs.D
    summary = read(directory/"summary.json")
    require(summary["rankings"]==digest(gzip.decompress((directory/"rankings.jsonl.gz").read_bytes()))
            and summary["design"]==digest(read(LOOKUP/"plans"/(kind+".json"))),"different ranked trial")
    metrics,cases = old.score(parents)
    lookup = [r for r in gzrows(directory/"cases.jsonl.gz")
              if r["group"].startswith("library/") and "/container/text/" in r["group"]]
    require(lookup==cases and all(summary["metrics"][k]==v for k,v in metrics.items()),
            "ID baseline did not reproduce")
    return {(r["group"].split("/")[1],r["id"]):r for r in cases}


def reach(parent,baseline,record):
    """Classify limits of the first photo, independently of the new similarities."""
    frames = parent_score.unique(parent["hits"])
    refs = set(baseline["refs"])
    top = set(baseline["first_ties"])
    if record["group"]=="unknown":
        return "unscored"
    require(refs,"reference missing")
    if not frames:
        return "no_candidate"
    if refs.isdisjoint(frames):
        return "no_reference_in_candidates"
    if refs.isdisjoint(top):
        return "lower_lexical_score"
    if not record["reachable_hit"]:
        return "different_word"
    return "can_lead"


def legacy_match(outputs):
    proof = read(inputs.REPORT/"proof.json")
    require(proof["program"]==sha(PREVIOUS/"evaluate_ties.py") and
            proof["seal"]==sha(inputs.REPORT/"sealed.json"),"prior evaluator changed")
    def subset(data):
        return [r for r in csv.DictReader(io.StringIO(data.decode()),delimiter="\t")
                if r["condition"] in D and r["policy"]=="word" and r["method"] in METHODS]
    counts = {}
    for name,expected in (("cases.tsv",240),("summary.tsv",80),("scored.tsv",20)):
        path = inputs.REPORT/name
        require(sha(path)==proof["files"][name],"prior score file changed")
        rows = subset(outputs[name])
        require(len(rows)==expected and rows==subset(path.read_bytes()),"DINO score drift in "+name)
        counts[name] = len(rows)
    return counts


def compare(kind,parents,rows):
    source = {digest(r):r for r in parents}
    conditions = ARMS if kind=="all" else D
    lookup = baselines(kind,parents)
    require(len(source)==len(lookup)==len(conditions)*12,"missing question")
    records = []
    reachability = []
    for row in rows:
        prev = source[row["parent"]]
        base = lookup[row["condition"],row["id"]]
        detail = parent_score.join(row,prev,base)
        if row["method"]=="id":
            reachability.append({k:detail[k] for k in ("condition","id","group","candidates","frames",
                                                      "top_frames","can_be_first","reachable","references")} |
                                dict(reason=reach(prev,base,detail)))
        if prev["condition"].startswith("R0-"):
            detail.update(first_object="-",label="-")
        if detail["group"]=="unknown":
            require("hit1" not in detail and "hit3" not in detail,"unknown case scored")
        records.append(detail)
    # The prior aggregator uses these globals only for the final expected-cardinality assertion.
    with patch.multiple(parent_score,CONDITIONS=conditions,POLICIES=("word",),METRICS=METHODS):
        groups = parent_score.group(records)
    scored = [r for r in groups if r["group"]=="scored"]
    outcomes = read((ALL if kind=="all" else inputs.D)/"summary.json")["outcomes"]
    comparison = []
    for cond in conditions:
        diag = Counter(d["reason"] for d in reachability if d["condition"]==cond)
        subset = {r["method"]:r for r in scored if r["condition"]==cond}
        require(sum(diag.values())==12 and diag["unscored"]==3 and
                diag["can_lead"]==subset["id"]["reachable"] and sum(outcomes[cond].values())==30,
                "incomplete photo scope")
        summary = dict(condition=cond,ok=outcomes[cond].get("ok",0),returned=subset["id"]["returned"],
                       movable=subset["id"]["movable"])
        for reason in ("no_candidate","no_reference_in_candidates","lower_lexical_score",
                       "different_word","can_lead"):
            summary[reason] = diag[reason]
        for method in METHODS:
            for k in ("top1","top3"):
                summary[method+"_"+k] = subset[method][k]
        comparison.append(summary)
    outputs = {"cases.tsv":parent_score.tsv(records),"summary.tsv":parent_score.tsv(groups),
               "scored.tsv":parent_score.tsv(scored),"reachability.tsv":parent_score.tsv(reachability),
               "comparison.tsv":parent_score.tsv(comparison)}
    return outputs,legacy_match(outputs)


def save_or_check(save):
    parents,rows = verify()
    outputs,counts = compare("all",parents,rows)
    proof = dict(code=sha(Path(__file__)),scope="development",independent=False,
                 reference="AI frame cues",prior_verified=counts,
                 inputs={p.relative_to(EXP).as_posix():sha(p) for p in (
                     OUT/"sealed.json",ALL/"cases.jsonl.gz",ALL/"summary.json",
                     inputs.REPORT/"proof.json",old.MEDIA/"queries.jsonl")},
                 files={name:digest(blob) for name,blob in outputs.items()})
    for name,blob in outputs.items():
        old.freeze(OUT/name,blob,save)
    old.freeze(OUT/"proof.json",packed(proof)+b"\n",save)
    print("verified",len(parents),"parents",len(rows),"rankings",counts)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    p.add_argument("--d-only",action="store_true",help="dry run against prior DINO scores")
    a = p.parse_args()
    if a.d_only:
        require(not a.save,"read-only diagnostic")
        print(compare("d",*compute("d")[:2])[1],"DINO comparisons reproduced")
    else:
        save_or_check(a.save)
