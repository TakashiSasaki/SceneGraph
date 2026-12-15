"""Offline 016 development audit. Read-only access to raw recognition results, no inference."""
import argparse
from collections import Counter, defaultdict
import csv
import io
from itertools import combinations
import json
from pathlib import Path
import re

import survey_reference as reference
import survey_score as score
from survey_reference import HERE, EXP, MEDIA, TRUTH, catalog, digest, load, packed, read, require, sha, survey
import records
from records import Archive

DEFAULT = ("R2-D", "R2-low", "R2-cap12")
GROUPS = list(survey.PROMPTS)
OUTPUT = HERE / "reports"


def selected(names):
    aliases = {survey.name(k):k for k in GROUPS}
    if names == ["all"]:
        return list(GROUPS)
    if names == ["truth"]:
        return ["truth"]
    chosen = [aliases.get(k,k) for k in names]
    require(chosen and len(set(chosen)) == len(chosen) and all(k in GROUPS for k in chosen),
            "choose truth, all or one or more unique household groups")
    return chosen


def validate_detector(arc, row, queries):
    condition,ident = row["condition"],row["id"]
    tid = row["task_id"]
    parents = [f"D/{ident}/{i}" for i in range(len(queries))]
    require(arc.tasks[tid]["parent_task_ids"] == parents,"detector parents")
    inputs = []
    for p,query in zip(parents,queries,strict=True):
        _,raw,_,_ = arc.evidence(p)
        require(raw["query"] == query and raw["image_sha256"] == row["sha256"] and
                raw.get("raw_sha256") and (raw["width"],raw["height"]) == (640,480), "wrong query or input")
        inputs.append(raw)
    args = dict(threshold=.2 if condition=="R2-low" else .3,cap=12 if condition=="R2-cap12" else None)
    req,result,_,_ = arc.evidence(tid)
    require(req == dict(condition=condition,**args,inputs=[arc.tasks[p]["response_artifact_id"] for p in parents]),
            "postprocess parameters")
    nodes,trace = survey.r.detector_nodes(inputs,**args)
    require(nodes == row["nodes"] and trace == result["trace"],"detector replay")


def checked_row(arc, condition, ident):
    tid = condition+"/"+ident
    require(tid in arc.pred,"incomplete run, missing "+tid)
    row = arc.row(tid)
    if row["outcome"]!="ok":
        return row
    if condition in survey.R2:
        validate_detector(arc,row,arc.cfg["queries"])
    else:
        inputs = survey.r.upstream(condition) if condition in survey.r.REFINE else []
        parents = [k+"/"+ident for k in inputs]
        require(arc.tasks[tid]["parent_task_ids"] == parents, "model parent IDs")
        pool = None
        req,result,_,_ = arc.evidence(tid)
        if parents:
            pool,trace = survey.r.merge([(k,checked_row(arc,k,ident)["nodes"]) for k in inputs])
            if not pool:
                require(req==dict(no_candidates=True,parents=parents) and not row["nodes"], "empty pool")
                return row
        model = condition[-1]
        expected = survey.r.graph_request(model,arc.raw(ident),pool)
        if parents:
            expected.update(source_scope=inputs,trace=trace)
        require(req == expected and result.get("response_sha256"),"image or graph prompt")
        decoded = survey.r.decode(model,result["data"],pool)
        require(all(decoded[k] == result[k] for k in decoded), "graph replay")
    return row


def read_run(group, conditions, samples):
    if group=="truth":
        require(conditions==["visible-control"], "control only")
        return {"visible-control":[score.oracle(s) for s in samples]}, {}
    folder = EXP / "runs" / survey.name(group)
    require((folder / "predictions.jsonl").is_file() and (folder / "predictions.jsonl").stat().st_size>0,
            "no exported predictions for "+folder.name)
    rows,cfg = survey.plan(group)
    require(read(folder/"sampling.json") == cfg, "sampling or prompt drift")
    require(all(c in cfg["conditions"] and not c.startswith("R0-") for c in conditions),
            "unsupported box condition")
    arc = Archive(folder)
    require(arc.cfg["dataset"] == "ycb-video" and arc.cfg["selection"] == "fixed_"+digest(cfg)[:20]
            and arc.cfg["sources"] == rows and arc.cfg["queries"] == cfg["queries"] and
            arc.cfg["conditions"] == cfg["conditions"] and
            read(folder/"manifest.json")["split"] == "development", "run scope")
    require(arc.cfg["code"]["recognition.py"] == sha(Path(survey.r.__file__)), "recognition code changed")
    preds = {k:[checked_row(arc,k,s["id"]) for s in samples] for k in conditions}
    # Pin the selected evidence only. A later Q/G export must not invalidate earlier D results.
    tasks = set()
    def dependencies(tid):
        if tid not in tasks:
            tasks.add(tid)
            for parent in arc.tasks[tid]["parent_task_ids"]:
                dependencies(parent)
    for series in preds.values():
        for r in series:
            dependencies(r["task_id"])
    result_hashes = {}
    for tid in sorted(tasks):
        task = arc.tasks[tid]
        if task["state"] in ("finished","reused"):
            arc.evidence(tid)
        else:
            require(task["state"] == "upstream_failed", "nonterminal dependent task")
        result_hashes[tid] = [task["state"],task.get("outcome"),task.get("selected_attempt_id"),
                              [arc.art[k]["sha256"] for k in task.get("output_artifact_ids",[])]]
    arc.check_pin()
    return preds,dict(run_id=arc.name,manifest=arc.pin["manifest.json"],sampling=sha(folder/"sampling.json"),
                      evidence_tasks=len(tasks),evidence_sha256=digest(result_hashes),selected_rows=digest(preds))


def csv_bytes(rows):
    require(rows, "empty table")
    fields = list(dict.fromkeys(k for row in rows for k in row))
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf,fieldnames=fields,lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k:packed(v).decode() if isinstance(v,(list,dict)) else v for k,v in row.items()})
    return buf.getvalue().encode("utf-8-sig")


def given(group,condition):
    if group=="truth":
        return "visible-control", []
    if condition.startswith("R2"):
        return "prompted-"+group,survey.PROMPTS[group]
    if condition.startswith("R1"):
        return "free-label",[]
    if condition.startswith("R6-noD"):
        return "VLM-candidates",[]
    return "D-candidates",[]


def paired(runs):
    result = []
    for (a,aa),(b,bb) in combinations(runs.items(),2):
        if a[0]!=b[0] and a[1]!=b[1]:
            continue
        require(aa.keys() == bb.keys(),"unaligned frames")
        usable = [key for key in aa if aa[key]["eligible"] and bb[key]["eligible"]]
        for metric in ("pred_id","kind_hit","product_hit","multi_product"):
            counts = Counter()
            for key in usable:
                if metric=="multi_product" and not aa[key]["multiple_products"]:
                    continue
                field = "product_hit" if metric=="multi_product" else metric
                left,right = bool(aa[key].get(field)),bool(bb[key].get(field))
                counts["both" if left and right else "only_a" if left else "only_b" if right else "neither"] += 1
            result.append(dict(group_a=a[0],condition_a=a[1],group_b=b[0],condition_b=b[1],
                               metric="location" if metric=="pred_id" else metric,eligible=sum(counts.values()),
                               both=counts["both"],only_a=counts["only_a"],only_b=counts["only_b"],
                               neither=counts["neither"]))
    return result


def evaluate(groups,conditions):
    samples,stats = load()
    details,metrics,strata,frames = [],[],[],[]
    provenance,match_sets = {},{}
    for group in groups:
        predictions,provenance[group] = read_run(group,conditions,samples)
        for condition,series in predictions.items():
            mode,queries = given(group,condition)
            head = dict(group=group,condition=condition,label_source=mode,
                        run_id=provenance[group].get("run_id"))
            rows = []
            subsets = defaultdict(list)
            for sample,row in zip(samples,series,strict=True):
                data = [dict(head,**d) for d in score.score(sample,row,queries)]
                frames.append(dict(head,frame_id=sample["frame_id"],outcome=row["outcome"],
                                   **score.summarize(data)))
                rows.extend(data)
                for d in data:
                    for key in score.groups(d):
                        subsets[key].append(d)
            stats_row = score.summarize(rows)
            require(stats_row["present"] == stats["objects"] and
                    stats_row["predictions"] == sum(len(r["nodes"]) for r in series), "denominator drift")
            if group=="truth":
                require(stats_row["matched"] == stats_row["kind_hit"] == stats_row["product_hit"] ==
                        stats_row["visible"] and stats_row["covered_pixels"] == stats["visible_pixels"],
                        "visible control failed")
            metrics.append(dict(head,**stats_row))
            details.extend(rows)
            match_sets[group,condition] = {(d["frame_id"],d["object_id"]):d for d in rows if "object_id" in d}
            for key,subset in sorted(subsets.items()):
                values = score.summarize(subset)
                for k in ("predictions","unassigned","competing"):
                    values.pop(k)
                strata.append(dict(head,stratum=key,**values))
    tables = {"totals.csv":csv_bytes(metrics),"frames.csv":csv_bytes(frames),
              "correspondence.csv":csv_bytes(details),"strata.csv":csv_bytes(strata)}
    competition = [{k:d[k] for k in ("group","condition","frame_id","object_id","gt_name","pred_id",
                                     "pred_label","iou","box_mask_iou","other_mask_id","other_mask_iou",
                                     "other_minus_own","other_higher","other_equal","other_best_ties")}
                   for d in details if d["status"]=="matched"]
    if competition:
        tables["mask_comparison.csv"] = csv_bytes(competition)
    pairs = paired(match_sets)
    if pairs:
        tables["paired.csv"] = csv_bytes(pairs)
    report = dict(scope="YCB-Video BOP public test material, 016 development only",
                  protocol="visible rectangle, class-blind assignment @0.50; prompt term comparison only",
                  reference=stats,groups=groups,conditions=conditions,runs=provenance,
                  inputs={f.name:sha(f) for f in (TRUTH,survey.INPUT,MEDIA/"summary.json",MEDIA/"selection.json",
                                                MEDIA/"provenance.json",reference.CLASSES)},
                  code={p.name:sha(p) for p in (Path(__file__),Path(score.__file__),Path(reference.__file__),
                                               Path(survey.__file__),Path(survey.r.__file__),Path(records.__file__))},
                  catalog=catalog(),tables={n:digest(raw) for n,raw in tables.items()},totals=metrics)
    tables["summary.json"] = (json.dumps(report,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
    return report,tables


def store(name,tables,check):
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,70}",name),"invalid report name")
    folder = OUTPUT / name
    require(folder.resolve().is_relative_to(HERE.resolve()),"invalid report path")
    if not check:
        folder.mkdir(parents=True,exist_ok=False)
        for n,data in tables.items():
            with (folder/n).open("xb") as f:
                f.write(data)
    require({f.name for f in folder.iterdir()}==set(tables) and all((folder/n).read_bytes()==data
                for n,data in tables.items()),"report mismatch")
    return folder


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("groups",nargs="+",help="truth | all | common kinds onekind products oneproduct")
    p.add_argument("--conditions",nargs="+",help="default R2-D R2-low R2-cap12")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--save")
    mode.add_argument("--check")
    args = p.parse_args()
    groups = selected(args.groups)
    conditions = args.conditions or (["visible-control"] if groups==["truth"] else list(DEFAULT))
    require(len(set(conditions)) == len(conditions),"duplicate condition")
    report,tables = evaluate(groups,conditions)
    print(report["reference"])
    print("group condition eligible matches kind catalog multi-hit multi-total unassigned failed-frames higher-mask")
    for m in report["totals"]:
        print(*(m[k] for k in ("group","condition","eligible","matched","kind_hit","product_hit",
                               "multi_product_hit","multi_eligible","unassigned","failed_frames","mask_other_higher")))
    if args.save or args.check:
        print("verified",store(args.save or args.check,tables,bool(args.check)))


if __name__=="__main__":
    main()
