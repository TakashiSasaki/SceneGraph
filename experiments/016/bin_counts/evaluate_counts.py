"""Recheck locked decisions before opening bin_media references and compare paired visible instances."""
import argparse
from collections import Counter
import csv
import gzip
import io
from pathlib import Path

from freeze import (be, generate, need, read, sha, lines, digest, packed, fixed, rules,
                    HERE, ROOT, MEDIA, DATASETS, LOCK)
import review_counts

REPORT = HERE/"reports-v1"
OLD = "R2-D"
THRESHOLDS = ("0.3","0.5","0.7")


def tsv(rows):
    rows = list(rows)
    f = io.StringIO()
    writer = csv.DictWriter(f,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue().encode()


def source_scores(tag, plan, raw, fp):
    docs = be.after(tag,plan)
    scores = [be.score(r,docs[r["id"]]) for r in raw]
    folder = MEDIA/"reports"/plan["run"]
    summary = read(folder/"summary.json")
    need(summary["provenance"] == fp and summary["reference"] == be.GOLD[tag]
         and summary["details"] == digest(lines(scores)) == sha(folder/"details.jsonl")
         and summary["tag"] == tag and summary["development"] and summary["class_agnostic"],
         "different original results or annotations")
    for key,original in summary["groups"].items():
        c,v = key.split("/")
        need(original == be.summarize([x for x in scores if x["condition"] == c and x["view"] == v]),
             "original group changed")
    for key,original in summary["subgroups"].items():
        c,v,s = key.split("/")
        need(original == be.summarize([x for x in scores if x["condition"] == c and x["view"] == v
                                       and x["selection"] == s]),"original subgroup changed")
    return docs,dict(annotation=be.GOLD[tag],summary=sha(folder/"summary.json"),details=summary["details"])


def hits(row, threshold="0.5"):
    return {x["object_id"] for x in row["scores"][threshold]["pairs"]}


def movement(row,base):
    need((base["id"],base["sha256"],base["expected"]) == (row["id"],row["sha256"],row["expected"]),
         "different paired frame")
    a,b = hits(base),hits(row)
    return dict(added=sorted(b-a),lost=sorted(a-b),exact_gain=int(row["count_exact"] and not base["count_exact"]),
                exact_loss=int(base["count_exact"] and not row["count_exact"]),
                lost30=sorted(hits(base,"0.3")-hits(row,"0.3")),
                lost70=sorted(hits(base,"0.7")-hits(row,"0.7")),
                error_change=row["absolute_error"]-base["absolute_error"])


def diagnosis(doc,original,score,trace):
    """Partition unmatched base predictions, then report overlap and size of missed annotated objects."""
    nodes = original["nodes"]
    objects = doc["objects"]
    occupied = {r["object_id"]:r for r in score["scores"]["0.5"]["pairs"]}
    unassigned = set(score["scores"]["0.5"]["unassigned"])
    removed = {v["index"]:v for v in trace["removed"]}
    records = []
    for i,n in enumerate(nodes):
        if n["id"] not in unassigned:
            continue
        box = n["bbox"]
        best = max(objects,key=lambda obj:rules.iou(box,obj["bbox"]))
        proximity = rules.iou(box,best["bbox"])
        removal = removed.get(i,{})
        leader = removal.get("leader",i)
        role = removed.get(leader,{}).get("reason","kept")
        if proximity >= .5-1e-12:
            need(best["id"] in occupied,"unassigned proposal and object could be matched")
            reason = "duplicate_same" if n["label"] == occupied[best["id"]]["label"] else "duplicate_other"
        elif role in ("large","group","border"):
            reason = role
        elif proximity >= .30-1e-12:
            reason = "near"
        else:
            reason = "other"
        records.append(dict(candidate=n["id"],label=n["label"],closest=best["id"],iou=proximity,
                            reason=reason,removal=removal.get("reason","kept"),leader=nodes[leader]["id"]))
    detail = []
    for x in objects:
        overlap = max((rules.iou(x["bbox"],o["bbox"]) for o in objects if x["id"]!=o["id"]),default=0.)
        area = rules.area(x["bbox"])
        peak = max((rules.iou(n["bbox"],x["bbox"]) for n in nodes),default=0.)
        detail.append(dict(object=x["id"],max_overlap=overlap,overlap=overlap>=.1,
                           normalized_area=area,small=area<.01,matched=x["id"] in occupied,
                           best_iou=peak,competing=x["id"] not in occupied and peak>=.5-1e-12))
    need(len(records)==len(unassigned) and len(nodes)-len(objects)==len(records)-len(score["scores"]["0.5"]["missed"]),
         "unexplained count difference")
    return dict(unassigned=records,objects=detail)


def report_row(decision, selected, doc, base_node, base, anchor):
    value = be.score(selected,doc)
    need(value["successful"] and value["id"]==decision["id"]
         and digest(selected["nodes"])==decision["after"] and digest(base_node["nodes"])==decision["before"],
         "wrong decision binding")
    for t in THRESHOLDS:
        need(len(hits(value,t)) <= len(hits(base,t)), "subset cannot increase maximum matching")
    trace = decision["trace"]
    chosen = [base_node["nodes"][k] for k in trace["selected"]]
    need(chosen == selected["nodes"], "wrong retained candidates")
    baseline_ids = {p["candidate"]:p["object_id"] for p in base["scores"]["0.5"]["pairs"]}
    removed = []
    for event in trace["removed"]:
        n = base_node["nodes"][event["index"]]
        leader = base_node["nodes"][event["leader"]] if "leader" in event else None
        original_object = baseline_ids.get(n["id"])
        removed.append(dict(id=n["id"],reason=event["reason"],label=n["label"],
                       other_label=bool(leader and leader["label"] != n["label"]),
                       paired_before=original_object,retained_match=(original_object in hits(value)
                       if original_object is not None else None)))
    detail = (diagnosis(doc,base_node,base,trace) if decision["policy"]==rules.PRIMARY else None)
    return dict(source=decision["source"],policy=decision["policy"],selected_ids=[n["id"] for n in chosen],
                vs_parent=movement(value,base), vs_D=movement(value,anchor), removed=removed,
                diagnosis=detail,**value)


def summary(rows):
    a = be.summarize(rows)
    removed = Counter(e["reason"] for r in rows for e in r["removed"])
    pred,total,covered = a["proposed"],a["all_instances"],a["covered"]["0.5"]
    need(len(rows)==a["count_returned"] and len({r["id"] for r in rows})==len(rows),"incomplete cell")
    return dict(images=len(rows),objects=total,proposed=pred,matched30=a["covered"]["0.3"],matched50=covered,
                matched70=a["covered"]["0.7"],unassigned=pred-covered,missed=total-covered,
                count_exact=a["count_exact"],supported_exact=a["supported_exact"],
                exact_but_missing=a["count_exact"]-a["supported_exact"],
                count_low=sum(r["count"]<r["expected"] for r in rows),
                count_high=sum(r["count"]>r["expected"] for r in rows),empty=sum(r["count"]==0 for r in rows),
                mae=round(a["mae"],6),bias=round((pred-total)/len(rows),6),
                gained_vs_parent=sum(len(r["vs_parent"]["added"]) for r in rows),
                lost_vs_parent=sum(len(r["vs_parent"]["lost"]) for r in rows),
                gained_vs_D=sum(len(r["vs_D"]["added"]) for r in rows),
                lost_vs_D=sum(len(r["vs_D"]["lost"]) for r in rows),
                count_gain_vs_D=sum(r["vs_D"]["exact_gain"] for r in rows),
                count_loss_vs_D=sum(r["vs_D"]["exact_loss"] for r in rows),
                mae_better_vs_D=sum(r["vs_D"]["error_change"] < 0 for r in rows),
                mae_worse_vs_D=sum(r["vs_D"]["error_change"] > 0 for r in rows),
                removed_duplicate=removed["duplicate"],removed_large=removed["large"],
                removed_group=removed["group"],removed_border=removed["border"],
                removed_outside=removed["outside_estimate"],
                cross_label=sum(e["other_label"] for r in rows for e in r["removed"]))


def breakdown(rows):
    unconstrained = [v for r in rows for v in r["diagnosis"]["unassigned"]]
    objects = [v for r in rows for v in r["diagnosis"]["objects"]]
    removed = [e for r in rows for e in r["removed"]]
    partition = Counter(v["reason"] for v in unconstrained)
    need(sum(partition.values())==sum(len(v["diagnosis"]["unassigned"]) for v in rows),"unexplained proposals")
    result = dict(images=len(rows),objects=len(objects),unassigned=len(unconstrained),competing=sum(
                  x["competing"] for x in objects))
    for key in ("duplicate_other","duplicate_same","large","group","border","near","other"):
        result[key] = partition[key]
    for key in ("overlap","small"):
        for yes,no in ((True,key),(False,"not_"+key)):
            subset = [o for o in objects if o[key] == yes]
            result[no] = len(subset)
            result[no+"_matched"] = sum(x["matched"] for x in subset)
    for small,size in ((True,"small"),(False,"larger")):
        for overlap,group in ((True,"overlap"),(False,"apart")):
            subset = [o for o in objects if o["small"]==small and o["overlap"]==overlap]
            result[size+"_"+group] = len(subset)
            result[size+"_"+group+"_matched"] = sum(x["matched"] for x in subset)
    for key in ("duplicate","large","group","border"):
        matched = [e for e in removed if e["reason"]==key and e["paired_before"] is not None]
        result[key+"_assigned_removed"] = len(matched)
        result[key+"_assigned_still_covered"] = sum(e["retained_match"] for e in matched)
    return result


def slices(rows):
    for tag in DATASETS:
        subset = [r for r in rows if r["source"]==tag]
        yield tag,"all",subset
        if tag == "wisdom":
            for k in ("view","selection"):
                for value in sorted({r[k] for r in subset}):
                    yield tag,value,[r for r in subset if r[k]==value]


def comparisons(rows):
    groups,diagnostics,paired = [],[],[]
    for tag,part,subset in slices(rows):
        for parent,policy in sorted({(r["condition"],r["policy"]) for r in subset}):
            values = [r for r in subset if r["condition"]==parent and r["policy"]==policy]
            head = dict(dataset=tag,part=part,parent=parent,policy=policy)
            groups.append(dict(head,**summary(values)))
            if policy == rules.PRIMARY:
                diagnostics.append(dict(head,**breakdown(values)))
            if tag == "wisdom" and part=="all":
                for scene in sorted({r["scene"] for r in values}):
                    high,low = sorted([r for r in values if r["scene"]==scene], key=lambda u:u["view"])
                    need(high["view"]=="high-res" and low["view"]=="low-res","wrong scene pairing")
                    paired.append(dict(head,scene=scene,reference_high=high["expected"],reference_low=low["expected"],
                                       count_high=high["count"],count_low=low["count"],
                                       both_exact=int(high["count_exact"] and low["count_exact"]),
                                       both_supported=int(high["supported_exact"] and low["supported_exact"])))
    return groups,diagnostics,paired


def frame(row):
    return dict(dataset=row["source"],scene=row["scene"],view=row["view"],image=row["id"],
                selection=row["selection"],parent=row["condition"],policy=row["policy"],expected=row["expected"],
                count=row["count"],absolute_error=row["absolute_error"],matched50=len(hits(row)),
                unassigned=len(row["scores"]["0.5"]["unassigned"]),missed=len(row["scores"]["0.5"]["missed"]),
                count_exact=int(row["count_exact"]),supported=int(row["supported_exact"]),
                gained_vs_D="|".join(row["vs_D"]["added"]),lost_vs_D="|".join(row["vs_D"]["lost"]))


def build():
    entries,prior,plans,meta = generate(False)
    # No annotation file is opened until every policy's decisions match the frozen inventory.
    docs,provenance = {},{}
    for tag in DATASETS:
        checked,proof = source_scores(tag,plans[tag],prior[tag],meta["source"][tag])
        docs.update(checked)
        provenance[tag] = proof
    need(len(docs)==30 and sum(r["quantity"] for r in docs.values())==205,"reference coverage")
    original = {(r["id"],r["condition"]):r for data in prior.values() for r in data}
    baselines = {k:be.score(v,docs[v["id"]]) for k,v in original.items()}
    rows = []
    for choice,r in entries:
        key = (r["id"],r["condition"])
        rows.append(report_row(choice,r,docs[r["id"]],original[key],baselines[key],baselines[r["id"],OLD]))
    groups,diagnostics,paired = comparisons(rows)
    files = {"summary.tsv":tsv(groups),"diagnosis.tsv":tsv(diagnostics),"frames.tsv":tsv(map(frame,rows)),
             "paired_views.tsv":tsv(paired),"details.jsonl.gz":gzip.compress(lines(rows),mtime=0),
             "compare.html":review_counts.render(ROOT,REPORT,docs,original,rows)}
    receipt = dict(post_hoc=True,development=True,inference_calls=0,decisions=digest(meta),rows=len(rows),
                   policy_file=sha(LOCK/"manifest.json"),prior=provenance,primary=rules.PRIMARY,
                   script=sha(Path(__file__)),presentation=sha(HERE/"review_counts.py"),
                   files={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    return files


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    flag = cli.parse_args()
    blobs = build()
    fixed(REPORT,blobs,flag.save)
    print("verified",REPORT.name,digest(blobs["receipt.json"]))
