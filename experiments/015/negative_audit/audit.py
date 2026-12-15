"""CPU audit of externally verified absences, duplicate candidates and unreviewed relation proposals."""
from collections import Counter,defaultdict
import argparse
import csv
from io import StringIO
from itertools import combinations
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from sources import (HERE,EXP,ROOT,OLD,CLASSES,SIDES,INPUT_FILES,core,det,dev_inputs,reference,
                     archive_predictions,dev_predictions,require,hashed,merge,packet,packed,sha,digest)

# Existing labels and IoU criterion, no fitted thresholds or new image selection.
OLD_D = ("D","D040","D050","D060","D070","Dtop6")
DEV_D = ("D00","D01-forward","D02-no-article","D03-020","D03-040","D03-050","D05-suppress")
RELATION_ONLY = ("D_to_Q","Q_to_Q","Q_to_G","V03")
TYPES = ("absent","presence_evidence","unknown","conflict")
PROGRAMS = [HERE/"sources.py",HERE/"audit.py"]+[EXP/n for n in
            ("evaluate_core.py","evaluate_detector.py","graphs.py","sg_log.py","detector.py")]
PROGRAMS += [OLD/"run_qwen.py",OLD/"run_dino.py"]


def close(x):
    return x>=.50 or math.isclose(x,.50,rel_tol=1e-15)


def typed(nodes,table,i):
    return Counter(table[i,core.norm(n["label"])]["state"] for n in nodes)


def overlap_details(n,others,gt,boxes):
    label,rect = core.norm(n["label"]),n["bbox"]
    side = []
    for s in SIDES:
        ref = gt[s]
        v = core.iou(rect,ref["bbox"])
        if close(v):
            side.append((s,ref["label"],v))
    ordinary = [b for b in boxes if not b["group"] and not b["depiction"]]
    same = [v for v in ordinary if close(core.iou(rect,v["bbox"]))]
    similar,different = [],[]
    for k in others:
        if k["uid"]==n["uid"]:
            continue
        if core.iou(rect,k["bbox"])>=.8:
            (similar if core.norm(k["label"])==label else different).append(k["uid"])
    return dict(endpoint=[s for s,k,v in side if k==label],
                overlaps_other_endpoint=[k for s,k,v in side if k!=label],
                overlaps_other_iou=[round(v,6) for s,k,v in side if k!=label],
                same_box_lines=[b["line"] for b in same],duplicate_neighbors=similar,
                competing_neighbors=different)


def node_analysis(split,i,name,row,gt,table,boxes,traces):
    nodes,status = row["nodes"],row["status"]
    ok = status=="ok"
    require(ok or not nodes,"failed output must not be included")
    detection = core.detect(gt,nodes)
    stats = Counter(assigned_endpoints=detection["endpoints"],both=int(detection["both"]),
                    multiple_at_endpoint=sum(len(detection[s]["matches"])>1 for s in SIDES),
                    processed=int(ok),failed=int(not ok),empty=int(ok and not nodes),
                    candidates=len(nodes),pairs=detection["p"])
    stats.update({"nodes_"+k:v for k,v in typed(nodes,table,i).items()})
    absent,detail = [],[]
    key = dict(split=split,method=name,image=i)
    for label in CLASSES:
        evidence = table[i,label]
        hit = [n for n in nodes if core.norm(n["label"])==label]
        status_class = evidence["state"]
        stats["eligible_"+status_class] += int(ok)
        stats["emitted_"+status_class] += int(ok and bool(hit))
        stats["repeated_"+status_class] += int(len(hit)>1)
        if status_class=="absent":
            trace = [t for t in traces.get((i,name),[]) if t.get("label")==label]
            absent.append(dict(**key,label=label,human_lines=evidence["negative_lines"],status=status,
                     count=len(hit) if ok else "NA",node_ids=[n["uid"] for n in hit],
                     scores=[n.get("score") for n in hit],boxes=[n["bbox"] for n in hit],
                     trace_counts=Counter(t["state"] for t in trace),
                     trace_peak=max((t["score"] for t in trace),default=None),source=row["source"]))
        for n in hit:
            diagnosis = overlap_details(n,nodes,gt,boxes[i,label])
            support = bool(diagnosis["same_box_lines"] or diagnosis["endpoint"])
            stats["box_supported"] += int(support)
            stats["other_endpoint_overlap"] += int(bool(diagnosis["overlaps_other_endpoint"]))
            stats["same_neighbor"] += int(bool(diagnosis["duplicate_neighbors"]))
            stats["different_neighbor"] += int(bool(diagnosis["competing_neighbors"]))
            detail.append(dict(**key,label=label,state=status_class,node=n["uid"],bbox=n["bbox"],
                        score=n.get("score"),**diagnosis,source=row["source"]))
    stats["absent_images"] = int(any(a["count"] not in (0,"NA") for a in absent))
    stats["same_iou08_pairs"] = 0
    for a,b in combinations(nodes,2):
        if core.iou(a["bbox"],b["bbox"])>=.8:
            stats["same_iou08_pairs" if a["label"]==b["label"] else "different_iou08_pairs"] += 1
    require(stats["candidates"]==sum(stats["nodes_"+k] for k in TYPES) and
            sum(stats["eligible_"+k] for k in TYPES)==10*int(ok),"class accounting mismatch")
    return dict(**key,status=status,stats=stats,detection=detection),absent,detail


def changed(base,other,table,gt):
    """Never count a missing output as a reduction. Distinguish first class appearance from extra boxes."""
    if base["status"]!="ok" or other["status"]!="ok":
        return Counter(unpaired=1)
    i = gt["id"]
    a,b = base["nodes"],other["nodes"]
    x,y = core.detect(gt,a),core.detect(gt,b)
    diff = Counter(paired=1,boxes_before=len(a),boxes_after=len(b),both_before=int(x["both"]),both_after=int(y["both"]))
    for side in SIDES:
        old,new = bool(x[side]["matches"]),bool(y[side]["matches"])
        diff["endpoint_gain"] += int(new and not old)
        diff["endpoint_loss"] += int(old and not new)
    diff["both_gain"] += int(y["both"] and not x["both"])
    diff["both_loss"] += int(x["both"] and not y["both"])
    for k in CLASSES:
        kind = table[i,k]["state"]
        left,right = (sum(core.norm(n["label"])==k for n in ns) for ns in (a,b))
        diff[kind+"_gain"] += int(not left and bool(right))
        diff[kind+"_loss"] += int(bool(left) and not right)
        diff[kind+"_boxes_before"] += left
        diff[kind+"_boxes_after"] += right
        diff[kind+"_paired"] += 1
    return diff


def combine(base,addition,table,gt):
    i = gt["id"]
    if base["status"]!="ok" or addition["status"]!="ok":
        return packet([],"unavailable","unpaired"),Counter()
    merged,trace = merge(base["nodes"],addition["nodes"])
    counted = Counter()
    for n,choice in zip(addition["nodes"],trace,strict=True):
        require(n["uid"]==choice["uid"],"altered merge order")
        suffix = "_accepted" if choice["kept"] else "_suppressed"
        counted["D"+suffix] += 1
        counted[table[i,n["label"]]["state"]+suffix] += 1
    packet_ = packet(merged,"posthoc_merge",source=base["source"]+addition["source"])
    require(len(merged)==len(base["nodes"])+counted["D_accepted"],"lost base node")
    return packet_,counted


def overlaps_vrd(example,vrd):
    return [r["line"] for r in vrd if r["predicate"]==example["predicate"] and
             all(r[s]["label"]==example[s]["label"] and close(core.iou(r[s]["bbox"],example[s]["bbox"]))
                 for s in SIDES)]


def relation_check(split,i,name,r,gt,examples,vrd,table):
    if r["edges"] is None or r["status"]!="ok":
        return []
    nodes = {n["uid"]:n for n in r["nodes"]}
    absence = [e for e in r["edges"] if any(table[i,nodes[e[k]]["label"]]["state"]=="absent"
                                          for k in ("subject_id","object_id"))]
    rows = []
    for x in [dict(gt,kind="positive",candidate_id="selected"),*examples]:
        det_ = core.detect(dict(x,id=i,group=gt["group"]),r["nodes"])
        found,_,_,_ = core.match(x,det_,r["edges"])
        output = [[e["subject_id"],e["predicate"],e["object_id"]] for e in found]
        examined = "NA"
        if "examined" in r:
            decisions = [dict(e,subject_id="D/"+e["subject_id"],object_id="D/"+e["object_id"])
                         for e in r["examined"]]
            examined = bool(core.match(x,det_,decisions)[0])
            require(not found or examined,"V03 result without selected pair")
        rows.append(dict(split=split,method=name,image=i,kind=x["kind"],candidate=x["candidate_id"],
              review="selected_positive" if x["kind"]=="positive" else "pending",
              both=int(det_["both"]),subject=det_["subject"]["matches"],object=det_["object"]["matches"],
              predicate=x["predicate"],matching_vrd_lines=overlaps_vrd(x,vrd),
              examined=examined,hit=int(bool(found)),matching_edges=output,
              image_edges=len(r["edges"]),image_edges_with_absent_label=len(absence),
              ignored_edges=r["ignored_edges"],source=r["source"]))
    return rows


def summary(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["split"],r["method"]].append(r)
    fields = ("processed failed empty candidates assigned_endpoints both multiple_at_endpoint eligible_absent "
              "emitted_absent absent_images nodes_absent repeated_absent eligible_unknown emitted_unknown nodes_unknown "
              "eligible_presence_evidence emitted_presence_evidence nodes_presence_evidence eligible_conflict "
              "nodes_conflict box_supported other_endpoint_overlap same_iou08_pairs different_iou08_pairs pairs").split()
    result = []
    for (split,name),items in groups.items():
        c = Counter()
        for x in items:
            c.update(x["stats"])
        result.append(dict(split=split,method=name,planned=len(items),**{k:c[k] for k in fields}))
    return result


def comparisons(groups):
    fields = ("paired unpaired boxes_before boxes_after endpoint_gain endpoint_loss both_before both_after "
              "both_gain both_loss absent_paired absent_boxes_before absent_boxes_after absent_gain absent_loss "
              "unknown_gain unknown_loss unknown_boxes_before unknown_boxes_after D_accepted D_suppressed "
              "absent_accepted absent_suppressed unknown_accepted unknown_suppressed").split()
    return [dict(split=split,base=base,other=other,**{k:counts[k] for k in fields})
            for (split,base,other),counts in groups.items()]


def label_table(rows,candidates,table):
    cohorts = defaultdict(list)
    by = defaultdict(list)
    for r in rows:
        if r["status"]=="ok":
            cohorts[r["split"],r["method"]].append(r)
    for c in candidates:
        by[c["split"],c["method"],c["label"]].append(c)
    out = []
    for (split,name),items in cohorts.items():
        for label in CLASSES:
            targets = [v["detection"][s] for v in items for s in SIDES if v["detection"][s]["label"]==label]
            candidates_ = by[split,name,label]
            states = Counter(table[v["image"],label]["state"] for v in items)
            out.append(dict(split=split,method=name,label=label,images=len(items),selected=len(targets),
                matched=sum(bool(t["matches"]) for t in targets),multi=sum(len(t["matches"])>1 for t in targets),
                absent=states["absent"],absent_hit=len({v["image"] for v in candidates_ if v["state"]=="absent"}),
                unknown=states["unknown"],unknown_hit=len({v["image"] for v in candidates_ if v["state"]=="unknown"}),
                boxes=len(candidates_),overlaps_other=sum(bool(v["overlaps_other_endpoint"]) for v in candidates_)))
    return out


def analyze(gt,sub,negative,table,boxes,vrd,old,dev,traces):
    examples = defaultdict(list)
    for x in negative:
        examples[x["image_id"]].append(x)
    observations,absences,candidates,relations = [],[],[],[]
    matched = defaultdict(Counter)
    for split,source,models,d_variants in (("old40",old,("Q","G"),OLD_D),
                                          ("dev8",dev,("OQ","OG","JQ","JG"),DEV_D)):
        for i,entries in source.items():
            g = gt[i]
            for name,r in entries.items():
                if r["edges"] is not None:
                    relations.extend(relation_check(split,i,name,r,g,examples[i],vrd[i],table))
                if name in RELATION_ONLY:
                    continue
                item,absent,details = node_analysis(split,i,name,r,g,table,boxes,traces if split=="dev8" else {})
                observations.append(item)
                absences.extend(absent)
                candidates.extend(details)
                if name not in models and name!=d_variants[0]:
                    matched[split,d_variants[0],name].update(changed(entries[d_variants[0]],r,table,g))
            for m in models:
                for d in d_variants:
                    fused,counts = combine(entries[m],entries[d],table,g)
                    name = m+"+"+d
                    counts.update(changed(entries[m],fused,table,g))
                    matched[split,m,name].update(counts)
                    if d==d_variants[0]:
                        item,absent,details = node_analysis(split,i,name,fused,g,table,boxes,{})
                        observations.append(item)
                        absences.extend(absent)
    review = defaultdict(list)
    for r in relations:
        review[r["split"],r["method"],r["kind"]].append(r)
    outcomes = []
    for (split,name,kind),items in review.items():
        outcomes.append(dict(split=split,method=name,kind=kind,n=len(items),both=sum(x["both"] for x in items),
              hit=sum(x["hit"] for x in items),pending=sum(x["review"]=="pending" for x in items),
              also_vrd=sum(bool(x["matching_vrd_lines"]) for x in items),
              examined=sum(x["examined"] for x in items) if name=="V03" else "NA",
              image_edges_with_absent_label=sum(x["image_edges_with_absent_label"] for x in items)
                                           if kind=="positive" else "NA"))
    return {"classes.tsv":[dict(dev8=int(i in sub),**r) for (i,_),r in table.items()],
            "summary.tsv":summary(observations),"paired.tsv":comparisons(matched),
            "labels.tsv":label_table([r for r in observations if "+" not in r["method"]],candidates,table),
            "absences.tsv":absences,"relations.tsv":outcomes,"relation_cases.tsv":relations,
            "nodes.tsv":candidates}


def tabulate(rows):
    content = StringIO()
    output = csv.DictWriter(content,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    output.writeheader()
    for row in rows:
        output.writerow({k:packed(v).decode() if isinstance(v,(dict,list)) else v for k,v in row.items()})
    return content.getvalue().encode()


def run(name,verify):
    require(re.fullmatch("[a-zA-Z0-9_-]+",name),"bad output name")
    folder = HERE/"reports"/name
    require(folder.resolve()==folder,"unexpected output location")
    if verify:
        require(folder.exists(),"nothing to verify")
    files = hashed(INPUT_FILES+PROGRAMS)
    gt,img,sub,neg = dev_inputs()
    table,boxes,vrd = reference(gt,neg)
    old,inputs = archive_predictions(img)
    dev,traces,source = dev_predictions(gt,sub,old)
    out = analyze(gt,sub,neg,table,boxes,vrd,old,dev,traces)
    require(files==hashed(INPUT_FILES+PROGRAMS) and
            all(sha(EXP.parent/k)==h for k,h in inputs.items()),"changed data")
    rendered = {k:tabulate(v) for k,v in out.items()}
    receipt = dict(scope="development only, label verification and unreviewed candidate audit",
         schema=1,source=source,files=files,aliases=core.CONFIG["class_aliases"],legacy=inputs,
         classes=CLASSES,grouping="exact negatives only, positive boxes and VRD veto",
         common_iou=.5,merge_iou=.8,rows={k:len(v) for k,v in out.items()},
         hashes={k:digest(v) for k,v in rendered.items()})
    rendered["receipt.json"] = packed(receipt)+b"\n"
    if folder.exists():
        for key,data in rendered.items():
            require((folder/key).read_bytes()==data,"report differs "+key)
    else:
        folder.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=folder.parent) as tmp:
            stage = Path(tmp)/"report"
            stage.mkdir()
            for k,v in rendered.items():
                with (stage/k).open("xb") as stream:
                    stream.write(v)
            stage.rename(folder)
    print("Verified" if verify else "Saved",name,Counter(r["state"] for r in out["classes.tsv"]))
    print("split method processed endpoints both absent-classes absent-nodes unknown-nodes different-label-pairs")
    for r in out["summary.tsv"]:
        print(*(r[k] for k in ("split","method","processed","assigned_endpoints","both","emitted_absent",
                              "nodes_absent","nodes_unknown","different_iou08_pairs")))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    run(args.name,args.check)
