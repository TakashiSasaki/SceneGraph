"""Load and replay prediction-only evidence first. Mask and pose scoring begins afterwards."""
from evidence import (EXP, HERE, LABELS, SOURCE, TRACKS, compressed, digest, old, parse, provenance,
                      publish, read, require, sha, unpacked, validate)
from link_text import DIRECTIONS, METHODS, STATES, indexed, verify, word_info
from collections import Counter, defaultdict
from itertools import pairwise
import csv
import io
import sys


def unit_state(x,y):
    return "unresolved" if x is None or y is None else "same_identity" if x==y else "wrong_identity"


def reference(plan):
    import assess
    import metrics
    import audit
    import survey_reference as ref
    report,tables = audit.evaluate(old.GROUPS,old.DEFAULT)
    audit.store("d-v1",tables,True)
    expected = read(SOURCE/"manifest.json")
    for group,ev in expected["runs"].items():
        record = report["runs"][group]
        require(record["run_id"]==ev["run"] and all(record[k]==ev[k] for k in
                ("manifest","selected_rows","sampling")), "mismatched detector input")
    truth = {r["frame_id"]:r for r in ref.stream_rows(ref.TRUTH)}
    require(len(truth)==len(plan["frames"]) and
            all(all(truth[s["frame_id"]][k]==s[k] for k in ("clip_id","t_ms","sha256"))
                for s in plan["frames"]),"different mask input")
    source = SOURCE.parent/"evaluation"
    meta = read(source/"manifest.json")
    require(meta["mask_correspondence"]==digest(tables["correspondence.csv"])
            and meta["mask_report"]==digest(tables["summary.json"])
            and meta["prediction_manifest"]==sha(SOURCE/"manifest.json")
            and all(sha(source/k)==v for k,v in meta["files"].items()), "changed appearance assessment")
    base = {}
    with (source/"totals.csv").open(encoding="utf-8-sig",newline="") as stream:
        for row in csv.DictReader(stream):
            if row["method"]=="appearance":
                key = row["group"],row["condition"],row["label"],row["cadence"]
                require(key not in base,"duplicate comparison")
                base[key] = row
    return (assess.correspondence(tables["correspondence.csv"]),metrics.motion_rows(plan,truth),base,
            dict(mask_report=meta["mask_report"],mask_correspondence=meta["mask_correspondence"],
                 previous=sha(source/"manifest.json"),truth=sha(ref.TRUTH)))


def frame_data(first,second,owners,gt,start,end):
    """Inspect all shared-text pairs, even those not selected, after track decisions."""
    from metrics import safe_mask
    for node in first:
        for other in second:
            info = word_info(node,other)
            if info["shared"]:
                a,b = node["id"],other["id"]
                x,y = owners[start].get(a),owners[end].get(b)
                safe = bool(x and y and safe_mask(gt[start][x]) and safe_mask(gt[end][y]))
                yield dict(start=start,end=end,a=a,b=b,first_id=x,second_id=y,mask_clear=safe,
                           category=unit_state(x,y),**info)


def trace(nodes,owners,gt,motion):
    matches = []
    for (a,b),edge in sorted(motion.items()):
        for row in frame_data(nodes[a],nodes[b],owners,gt,a,b):
            matches.append(dict(cadences=edge["schedules"],elapsed_ms=edge["dt_ms"],**row))
    return matches


def picked(chains,rows,owners):
    decisions = {}
    for seq in chains:
        for start,end in pairwise(seq):
            for p in rows[start,end]:
                key = (start,end,p["a"],p["b"])
                a,b = owners[start].get(p["a"]),owners[end].get(p["b"])
                require(key not in decisions,"duplicate selected link")
                decisions[key] = dict(start=start,end=end,a=p["a"],b=p["b"],first_id=a,second_id=b,
                                      category=unit_state(a,b),state=p["evidence"]["state"],
                                      shared=p["evidence"]["shared"],unique=p["evidence"]["unique"])
    return decisions


def delta(baseline,variant,info):
    additions = variant.keys()-baseline.keys()
    losses = baseline.keys()-variant.keys()
    changes = []
    counts = {}
    for kind,keys,pool in [("added",additions,variant),("removed",losses,baseline)]:
        for key in sorted(keys):
            changes.append(dict(info,change=kind,**pool[key]))
        for out in ("same_identity","wrong_identity","unresolved"):
            counts[kind+"_"+out] = sum(pool[k]["category"]==out for k in keys)
        counts[kind+"_without_shared"] = sum(not pool[k]["shared"] for k in keys)
    return changes,counts


def state_for(step,lookup):
    if not step["both"]:
        return "undetected"
    a,b = lookup[step["start"]][step["before"]],lookup[step["end"]][step["after"]]
    return word_info(a,b)["state"]


def accumulate(plan,motion,obs,links,reference_rows,expected):
    import metrics
    records = defaultdict(dict)
    for r in links:
        key = tuple(r[k] for k in ("group","condition","label","method","direction"))
        pair = r["start"],r["end"]
        require(pair not in records[key],"repeated pair")
        records[key][pair] = r["accepted"]
    totals,chains_out,changes,states,candidates,transitions = [],[],[],[],[],[]
    for (group,condition),nodes in indexed(obs).items():
        original = dict(group=group,condition=condition)
        gt,owners = metrics.indexes(reference_rows[group,condition],nodes)
        candidates.extend(dict(original,**r) for r in trace(nodes,owners,gt,motion))
        lookup = {f:{n["id"]:n for n in row} for f,row in nodes.items()}
        for label in LABELS:
            for cadence,chains in plan["schedules"].items():
                baseline = {}
                for method in METHODS:
                    directions = {}
                    for direction in DIRECTIONS:
                        info = dict(original,label=label,method=method,direction=direction,cadence=cadence)
                        chosen = records[group,condition,label,method,direction]
                        require(chosen.keys()==motion.keys(),"incomplete motion record")
                        steps,details,paths = [],[],[]
                        for seq in chains:
                            p,d,t = metrics.measure(seq,nodes,chosen,gt,owners,motion)
                            steps.extend(p)
                            details.extend(d)
                            paths.extend(t)
                        total = metrics.summarize(steps,paths)
                        if method=="appearance" and direction=="forward":
                            older = expected.pop((group,condition,label,cadence))
                            require(all(older[k]==("" if v is None else str(v)) for k,v in total.items()),
                                    "previous metrics changed")
                        choices = picked(chains,chosen,owners)
                        counts = Counter(v["category"] for v in choices.values())
                        require(all(total[k]==counts[k] for k in ("same_identity","wrong_identity","unresolved")),
                                "inconsistent association category")
                        if method=="appearance":
                            baseline[direction] = choices
                        edits,difference = delta(baseline[direction],choices,info)
                        changes.extend(edits)
                        directions[direction] = set(choices)
                        state_counts = defaultdict(Counter)
                        for step in details:
                            state = state_for(step,lookup)
                            if step["both"]:
                                transitions.append(dict(info,state=state,**step))
                                state_counts[state]["both"] += 1
                                state_counts[state]["linked"] += int(step["linked"])
                        for cat in STATES:
                            states.append(dict(info,state=cat,opportunities=state_counts[cat]["both"],
                                               linked=state_counts[cat]["linked"],
                                               **{k:sum(x["state"]==cat and x["category"]==k
                                                         for x in choices.values()) for k in
                                                   ("same_identity","wrong_identity","unresolved")}))
                        chains_out.extend(dict(info,**r) for r in paths)
                        totals.append(dict(info,**total,**difference))
                    f,b,m = [directions[k] for k in DIRECTIONS]
                    require(m==f&b,"wrong mutual set")
                    for row in totals[-3:]:
                        row.update(forward_only=len(f-b),backward_only=len(b-f),mutual=len(m))
    require(not expected,"missing baseline row")
    return dict(totals=totals,states=states,changes=changes,shared_candidates=candidates,
                chains=chains_out,transitions=transitions)


def tables(folder):
    plan,obs,links = verify(folder)
    correspondence,motion,baseline,pin = reference(plan)
    import audit
    repeated = len(baseline)
    results = accumulate(plan,motion,obs,links,correspondence,baseline)
    files = {key+".csv":audit.csv_bytes(results[key]) for key in ("totals","states")}
    for key in ("changes","shared_candidates","chains","transitions"):
        files[key+".jsonl.gz"] = compressed(results[key])
    summary = dict(prediction=sha(folder/"prediction/manifest.json"),previous_forward_rows=repeated,
                   source=pin,rows={k:len(v) for k,v in results.items()},
                   scope="YCB-Video development; masks only; IDs within scene",
                   code=provenance(["measure_text.py","../household_tracks/metrics.py",
                                    "../household_tracks/assess.py","../household_eval/audit.py"]))
    return summary,files


if __name__=="__main__":
    folder,check = parse(__doc__)
    meta,files = tables(folder)
    publish(folder/"evaluation",meta,files,check)
    print(meta["rows"])
