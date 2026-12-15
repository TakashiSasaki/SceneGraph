"""Visible-instance scoring only. No selection or inference calls."""
from collections import Counter
import numpy as np
from run_dense import ARMS,LABELS,require
import matching


def align(objects,nodes):
    """Maximize number of pairs first and IoU second, independently for both views."""
    for group in (objects,nodes):
        for item in group:
            matching.coords(item)
            require(item["label"] in LABELS,"unregistered type")
    require(len({n["id"] for n in nodes})==len(nodes),"duplicate detection ID")
    left = np.array([r["bbox"] for r in objects],dtype=np.float64).reshape(-1,1,4)
    right = np.array([r["bbox"] for r in nodes],dtype=np.float64).reshape(1,-1,4)
    def area(r):
        return (r[...,2]-r[...,0])*(r[...,3]-r[...,1])
    span = np.minimum(left[...,2:],right[...,2:])-np.maximum(left[...,:2],right[...,:2])
    overlap = np.maximum(span,0).prod(axis=-1)
    matrix = overlap/(area(left)+area(right)-overlap)
    # Resolve exact boundary cases with the existing decimal box policy.
    for i,j in zip(*np.where(abs(matrix-.5)<1e-12)):
        matrix[i,j] = matching.overlap(matching.coords(objects[i]),matching.coords(nodes[j]))
    same = (np.array([x["label"] for x in objects],dtype=str)[:,None]==
            np.array([x["label"] for x in nodes],dtype=str)[None,:])
    eligible = np.where(same,matrix,0.)
    geometry = matching.assign(matrix.tolist(),.5)
    typed = matching.assign(eligible.tolist(),.5)
    require(len(typed)<=len(geometry),"impossible matching")
    def pairs(mapping):
        return [dict(object=objects[i]["index"],candidate=nodes[j]["id"],iou=float(matrix[i,j]),
                     truth=objects[i]["label"],predicted=nodes[j]["label"])
                for i,j in sorted(mapping.items())]
    excluded = []
    used = set(typed.values())
    for j,n in enumerate(nodes):
        if j in used:
            continue
        kind = ("duplicate" if (eligible[:,j]>=.5).any() else
                "other_label" if (matrix[:,j]>=.5).any() else "no_overlap_at_50")
        excluded.append(dict(candidate=n["id"],label=n["label"],reason=kind))
    located = set(geometry.values())
    duplicates = [n["id"] for j,n in enumerate(nodes) if j not in located and (matrix[:,j]>=.5).any()]
    return dict(geometry=pairs(geometry),typed=pairs(typed),unassigned=excluded,
                geometry_duplicates=duplicates,
                missed=[o["index"] for i,o in enumerate(objects) if i not in typed])


def evaluate(record,doc):
    gt,nodes = doc["objects"],record["nodes"]
    valid = record["status"]=="ok"
    require(record["id"]==doc["id"] and record["status"] in ("ok","upstream_failed","invalid")
            and (valid or not nodes) and len(gt)==len({o["index"] for o in gt}),"bad image or outcome")
    trace = align(gt,nodes)
    changes = Counter(e["action"] for e in record.get("changes",[]))
    types = Counter(o["label"] for o in gt)
    models = Counter(o["model"] for o in gt)
    predicted = Counter(n["label"] for n in nodes)
    geo = len(trace["geometry"])
    typed = len(trace["typed"])
    exact = valid and len(nodes)==len(gt)
    per_type = {}
    for kind in LABELS:
        same = [o for o in gt if o["label"]==kind]
        matched = {p["object"] for p in trace["typed"] if p["truth"]==kind}
        repeated = {o["index"] for o in same if models[o["model"]]>1}
        per_type[kind] = dict(instances=types[kind],positive=bool(same),correct=len(matched),
            geometric=sum(p["truth"]==kind for p in trace["geometry"]),
            predicted=predicted[kind],count_exact=valid and types[kind]==predicted[kind],
            repeated=len(repeated),repeated_matched=len(repeated & matched),
            multiple=len(same)>1,all_matched=valid and bool(same) and len(matched)==len(same))
    reasons = Counter(x["reason"] for x in trace["unassigned"])
    return dict(id=record["id"],condition=record["condition"],band=doc["band"],status=record["status"],
                expected=len(gt),hidden=len(doc["hidden"]),ok=valid,empty=valid and not nodes,
                proposed=len(nodes),count=len(nodes) if valid else None,count_exact=exact,
                error=abs(len(nodes)-len(gt)) if valid else None,type_counts_exact=valid and types==predicted,
                geometry=geo,typed=typed,all_geo=valid and geo==len(gt),all_typed=valid and typed==len(gt),
                count_and_geo=exact and geo==len(gt),count_and_typed=exact and typed==len(gt),
                unassigned=len(nodes)-geo,geo_duplicates=len(trace["geometry_duplicates"]),
                same_label_duplicates=reasons["duplicate"],other_label=reasons["other_label"],
                no_overlap=reasons["no_overlap_at_50"],suppressed=record.get("suppressed",0),
                ambiguous=record.get("ambiguous",0),clipped=changes["clip"],omitted=changes["reject"],
                over_cap=record.get("removed_by_cap",0),classes=per_type,trace=trace)


def summarize_rows(rows):
    good = [r for r in rows if r["ok"]]
    counts = Counter(r["status"] for r in rows)
    keys = ("ok","empty","expected","hidden","proposed","count_exact","type_counts_exact","geometry",
            "typed","all_geo","all_typed","count_and_geo","count_and_typed","unassigned","geo_duplicates",
            "same_label_duplicates","other_label","no_overlap","suppressed","ambiguous","clipped","omitted",
            "over_cap")
    return dict(n=len(rows),upstream_failed=counts["upstream_failed"],invalid=counts["invalid"],
                mae=sum(r["error"] for r in good)/len(good) if good else None,
                under=sum(r["count"]<r["expected"] for r in good),over=sum(r["count"]>r["expected"] for r in good),
                **{k:sum(r[k] for r in rows) for k in keys})


def class_rows(rows,kind):
    cells = [r["classes"][kind] for r in rows]
    keys = ("instances","correct","geometric","predicted","positive","count_exact",
            "repeated","repeated_matched","multiple","all_matched")
    return dict(label=kind,n=len(cells),ok=sum(r["ok"] for r in rows),
                multiple_instances=sum(r["instances"] for r in cells if r["multiple"]),
                multiple_matched=sum(r["correct"] for r in cells if r["multiple"]),
                multiple_complete=sum(r["all_matched"] for r in cells if r["multiple"]),
                **{k:sum(r[k] for r in cells) for k in keys})


def contrast(a,b):
    require(len(a)==len(b) and [r["id"] for r in a]==[r["id"] for r in b],"unpaired images")
    common = [(x,y) for x,y in zip(a,b,strict=True) if x["ok"] and y["ok"]]
    out = dict(n=len(a),common=len(common),
               recovered=sum(not x["ok"] and y["ok"] for x,y in zip(a,b,strict=True)),
               lost=sum(x["ok"] and not y["ok"] for x,y in zip(a,b,strict=True)))
    for field in ("error","count_exact","geometry","typed","count_and_typed","unassigned"):
        delta = [y[field]-x[field] for x,y in common]
        sign = -1 if field in ("error","unassigned") else 1
        out[field+"_better"] = sum(v*sign>0 for v in delta)
        out[field+"_worse"] = sum(v*sign<0 for v in delta)
        out[field+"_delta"] = sum(delta)
    return out


def summarize(records,lookup):
    details = [evaluate(r,lookup[r["id"]]) for r in records]
    table = {(r["condition"],r["id"]):r for r in details}
    require(len(table)==len(details)==len(ARMS)*len(lookup),"missing or repeated condition")
    groups,classes,bands,pairs = [],[],[],[]
    ordered = {k:[table[k,i] for i in sorted(lookup)] for k in ARMS}
    for name,rows in ordered.items():
        groups.append(dict(condition=name,**summarize_rows(rows)))
        for kind in LABELS:
            classes.append(dict(condition=name,**class_rows(rows,kind)))
        for band in sorted({r["band"] for r in rows}):
            bands.append(dict(condition=name,band=band,**summarize_rows([r for r in rows if r["band"]==band])))
    for i,(left,spec) in enumerate(ARMS.items()):
        for right in list(ARMS)[i+1:]:
            keys = [k for k in spec if spec[k]!=ARMS[right][k]]
            if len(keys)==1:
                pairs.append(dict(factor=keys[0],left=left,right=right,**contrast(ordered[left],ordered[right])))
    return details,groups,classes,bands,pairs
