"""Second pass only. Read fixed links, then verify the official-mask evaluation and score identities."""
import argparse
from collections import defaultdict
import csv
import io
import json
from pathlib import Path
import re
import sys

import predict
from predict import EXP, HERE, compressed, digest, folder, read, require, save, sha, unpacked
from associate import LABELS, METHODS, CADENCES, norm
import metrics

sys.path.insert(0,str(EXP/"household_eval"))


def correspondence(data):
    results = defaultdict(list)
    for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        r = {k:v or None for k,v in row.items()}
        if r.get("visible_pixels") is not None:
            r["visible_pixels"] = int(r["visible_pixels"])
        for name in ("pred_bbox","gt_bbox"):
            if r.get(name):
                r[name] = json.loads(r[name])
        for name in ("eligible","kind_hit","product_hit","other_higher","other_equal"):
            if r.get(name) is not None:
                require(r[name] in ("True","False"),"invalid truth flags")
                r[name] = r[name]=="True"
        results[r["group"],r["condition"]].append(r)
    return results


def frozen(name):
    stage = folder(name)/"prediction"
    meta = read(stage/"manifest.json")
    require(meta["parameters"]==predict.PARAMETERS and meta["methods"]==list(METHODS)
            and meta["labels"]==list(LABELS) and meta["cadences"]==list(CADENCES)
            and meta["inputs"]==sha(predict.survey.INPUT)
            and meta["code"]=={p.name:sha(p) for p in predict.SCRIPTS},"changed prediction protocol")
    require(set(meta["files"])=={"observations.jsonl.gz","links.jsonl.gz","schedule.json"}
            and all(sha(stage/k)==v for k,v in meta["files"].items()),"modified tracking file")
    plan = read(stage/"schedule.json")
    obs = unpacked(stage/"observations.jsonl.gz")
    links = unpacked(stage/"links.jsonl.gz")
    return meta,plan,obs,links


def scores(meta,plan,obs,links,correspondences,truth):
    motion = metrics.motion_rows(plan,truth)
    input_nodes = defaultdict(dict)
    lookup = defaultdict(dict)
    for row in obs:
        key = row["group"],row["condition"]
        frame = row["frame"]
        require(frame not in input_nodes[key],"duplicate frame")
        input_nodes[key][frame] = row["nodes"]
    for row in links:
        key = row["group"],row["condition"],row["method"],row["label"]
        edge = row["start"],row["end"]
        require(edge not in lookup[key],"duplicate edges")
        lookup[key][edge] = row["accepted"]
    require(set(correspondences)==set(input_nodes)=={(g,c) for g in meta["groups"] for c in meta["conditions"]},
            "prediction/reference coverage")
    require(len(lookup)==len(input_nodes)*len(METHODS)*len(LABELS),"incomplete tracking modes")
    totals,bands,details,sequences,frames = [],[],[],[],[]
    for (group,condition),nodes in input_nodes.items():
        gt,owners = metrics.indexes(correspondences[group,condition],nodes)
        for method in METHODS:
            for label in LABELS:
                chosen = lookup[group,condition,method,label]
                require(chosen.keys()==motion.keys(),"incomplete pair set")
                for cadence,chains in plan["schedules"].items():
                    info = dict(group=group,condition=condition,method=method,label=label,cadence=cadence)
                    pairs,paths = [],[]
                    for seq in chains:
                        p,records,entities = metrics.measure(seq,nodes,chosen,gt,owners,motion)
                        pairs.extend(p)
                        paths.extend(entities)
                        details.extend(dict(info,**r) for r in records)
                    totals.append(dict(info,**metrics.summarize(pairs,paths)))
                    sequences.extend(dict(info,**r) for r in paths)
                    frames.extend(dict(info,**r) for r in pairs)
                    for band in ("under5","5_to_20","20_plus"):
                        subset = [r for r in pairs if r["band"]==band]
                        if subset:
                            bands.append(dict(info,band=band,**metrics.summarize(subset)))
    rows = label_deltas(details)
    return dict(totals=totals,bands=bands,transitions=details,chains=sequences,
                intervals=frames,camera=list(motion.values()),label_deltas=rows)


def label_deltas(details):
    keys = ("group","condition","method","cadence")
    items = defaultdict(lambda:defaultdict(dict))
    for row in details:
        head = tuple(row[k] for k in keys)
        unit = row["start"],row["end"],row["object_id"]
        cell = items[head][unit]
        require(row["label"] not in cell,"duplicate label policy result")
        cell[row["label"]] = row
    result = []
    for head,units in items.items():
        both = any_only = same_only = changed = 0
        for policies in units.values():
            require(set(policies)==set(LABELS),"missing label policy")
            a,b = policies["any"],policies["same"]
            require(a["both"]==b["both"],"label changed detector inputs")
            both += int(a["linked"] and b["linked"])
            any_only += int(a["linked"] and not b["linked"])
            same_only += int(b["linked"] and not a["linked"])
            changed += int(a["linked"] and not b["linked"] and
                           norm(a["before_label"])!=norm(a["after_label"]))
        result.append(dict(zip(keys,head),opportunities=len(units),both_linked=both,any_only=any_only,
                           same_only=same_only,neither=len(units)-both-any_only-same_only,any_only_label_changed=changed))
    return result


def evaluate(name,source):
    meta,plan,obs,links = frozen(name)
    # Ground truth is opened only after loading and checking every prediction file.
    import audit
    import survey_reference as ref
    report,tables = audit.evaluate(meta["groups"],meta["conditions"])
    if source:
        require(re.fullmatch("[a-zA-Z0-9_-]{1,64}",source),"invalid source")
        audit.store(source,tables,True)
    for group,evidence in meta["runs"].items():
        other = report["runs"][group]
        require(other["run_id"]==evidence["run"] and all(other[k]==evidence[k] for k in
                ("manifest","selected_rows","sampling")), "mismatched raw predictions")
    truth = {r["frame_id"]:r for r in ref.stream_rows(ref.TRUTH)}
    require(all(all(truth[s["frame_id"]][k]==s[k] for k in ("clip_id","t_ms","sha256"))
                for s in plan["frames"]), "mismatched RGB source")
    evaluated = scores(meta,plan,obs,links,correspondence(tables["correspondence.csv"]),truth)
    out = {k+".csv":audit.csv_bytes(evaluated[k]) for k in ("totals","bands","camera","label_deltas")}
    out.update({k+".jsonl.gz":compressed(evaluated[k]) for k in ("transitions","chains","intervals")})
    provenance = dict(scope="YCB-Video BOP development only; object IDs are local to each clip",
                      prediction_manifest=sha(folder(name)/"prediction"/"manifest.json"),
                      source=source,mask_report=digest(tables["summary.json"]),
                      mask_correspondence=digest(tables["correspondence.csv"]),
                      code={p.name:sha(p) for p in (Path(__file__),Path(metrics.__file__))},
                      rows={k:len(v) for k,v in evaluated.items()},
                      files={k:digest(v) for k,v in out.items()})
    out["manifest.json"] = (json.dumps(provenance,indent=2,sort_keys=True)+"\n").encode()
    return out,provenance


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name")
    p.add_argument("--source",help="optional household_eval report to verify against, e.g. d-v1")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--check",action="store_true")
    args = p.parse_args()
    files,proof = evaluate(args.name,args.source)
    dest = folder(args.name)/"evaluation"
    save(dest,files,args.check)
    print("verified",dest,proof["rows"])
