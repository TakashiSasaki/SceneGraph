"""Position-first one-to-one assignment. Product terms are catalog matches, not OCR or brand claims."""
from collections import Counter
import math
import re
import unicodedata

import numpy as np
from scipy.optimize import linear_sum_assignment

from survey_reference import CATEGORIES, NAMES, require, survey


def norm(label):
    s = unicodedata.normalize("NFKC", label).casefold().strip().strip(".")
    return " ".join(re.sub(r"[-_]", " ", s).split())


def canonical_name(name):
    return norm(name.split("_", 1)[1])


# No fuzzy matching, token containment, use of OCR fields, or scene-specific lookup.
PRODUCTS = {norm(name):i for i,name in enumerate(survey.PRODUCTS,1)}
for i,name in enumerate(NAMES,1):
    for form in (norm(name), canonical_name(name)):
        require(PRODUCTS.setdefault(form,i) == i, "catalog phrase collision")
KIND = {s:s for s in CATEGORIES}
KIND.update({"tin can":"can", "soda can":"can", "cardboard box":"box", "plastic bottle":"bottle",
             "glass bottle":"bottle", "coffee mug":"mug", "electric drill":"drill", "marker pen":"marker",
             "缶":"can", "箱":"box", "ボトル":"bottle", "瓶":"bottle", "バナナ":"banana",
             "ピッチャー":"pitcher", "ボウル":"bowl", "マグカップ":"mug", "ドリル":"drill",
             "ブロック":"block", "はさみ":"scissors", "マーカー":"marker", "クランプ":"clamp", "レンガ":"brick"})
MULTIPLE = {k for k,n in Counter(CATEGORIES).items() if n>1}


def terms(label):
    s = norm(label)
    item = PRODUCTS.get(s)
    return (CATEGORIES[item-1] if item else KIND.get(s)), item


def offered(queries):
    vocab = {term.strip() for q in queries for term in q.split(".") if term.strip()}
    return {terms(s)[0] for s in vocab}, {terms(s)[1] for s in vocab}


def iou(a,b):
    if a is None or b is None:
        return 0.
    inter = max(0,min(a[2],b[2])-max(a[0],b[0])) * max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter / ((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)


def assign(refs, nodes, threshold=.5, key="bbox"):
    """Maximum match count, then total IoU. The object IDs only establish deterministic tie order."""
    if not nodes or not refs:
        return {}
    truth = sorted(refs,key=lambda x:x["id"])
    pred = sorted(nodes,key=lambda x:x["id"])
    vals = np.array([[iou(g[key],n["bbox"]) for n in pred] for g in truth])
    weights = np.where(vals>=threshold, min(vals.shape)+1+vals, 0.)
    a,b = linear_sum_assignment(weights,maximize=True)
    return {truth[i]["id"]:pred[j] for i,j in zip(a,b) if weights[i,j]}


def ratio(n,d):
    return n/d if d else None


def mask_metrics(mask,bbox,pixels):
    h,w = mask.shape
    x,y,r,b = [math.ceil(v*size-.5) for v,size in zip(bbox,(w,h,w,h))]
    hit = int(mask[y:b,x:r].sum())
    total = (r-x)*(b-y)
    return {"inside":hit, "coverage":ratio(hit,pixels), "box_fill":ratio(hit,total),
            "box_mask_iou":ratio(hit,pixels+total-hit)}


def competitors(visible, key, bbox, own):
    """Diagnose the fixed box match, never use mask evidence to reassign it."""
    rivals = [(mask_metrics(g["visible_mask"],bbox,g["pixels"])["box_mask_iou"],g["id"])
              for g in visible if g["id"] != key]
    best,other = min(rivals,key=lambda x:(-x[0],x[1])) if rivals else (None,None)
    return dict(other_mask_id=other,other_mask_iou=best,
                other_minus_own=(best-own if other else None),
                other_higher=bool(other and best>own),other_equal=bool(other and best==own),
                other_best_ties=sum(value==best for value,_ in rivals))


def oracle(sample):
    return dict(condition="visible-control", outcome="ok",
                nodes=[dict(id="p"+str(i),label=g["product"],bbox=g["bbox"])
                       for i,g in enumerate(sample["objects"]) if g["pixels"]])


def prediction(n):
    if not n:
        return {}
    kind,item = terms(n["label"])
    return dict(pred_id=n["id"],pred_label=n["label"],pred_category=kind,pred_product_id=item,
                pred_bbox=n["bbox"],pred_text=n.get("text"),pred_score=n.get("score"),
                raw_index=n.get("raw_index"))


def score(sample,row,queries):
    outcome = row["outcome"]
    ok = outcome == "ok"
    require(not row["condition"].startswith("R0-"), "free text has no boxes")
    require(ok or not row["nodes"], "failed predictions must not have results")
    nodes = row["nodes"]
    require(len(set(n["id"] for n in nodes)) == len(nodes), "duplicate prediction id")
    for n in nodes:
        x,y,r,b = n["bbox"]
        require(0<=x<r<=1 and 0<=y<b<=1 and isinstance(n["label"],str) and n["label"].strip(),
                "invalid node")
    objects = sample["objects"]
    visible = [g for g in objects if g["pixels"]]
    same = Counter(g["category"] for g in visible)
    low, primary, strict = [assign(visible,nodes,t) for t in (.30,.50,.70)]
    projected = assign(visible,nodes,key="full_bbox")
    kinds,products = offered(queries)
    context = {k:sample[k] for k in ("frame_id","clip_id","scene_id","image_id","t_ms")}
    context.update(condition=row["condition"],outcome=outcome,source_ref=row.get("source_ref"))
    details = []
    for g in objects:
        key = g["id"]
        v = bool(g["pixels"])
        eligible = v and ok
        n = primary.get(key)
        multi = g["category"] in MULTIPLE
        d = dict(context,gt_id=g["gt_id"],object_id=key,obj_id=g["obj_id"],gt_name=g["name"],
                 gt_category=g["category"],gt_product=g["product"],gt_bbox=g["bbox"],
                 gt_projected_bbox=g["full_bbox"],visible_pixels=g["pixels"],
                 projected_pixels=g["all_pixels"],fraction=g["fraction"],multiple_products=multi,
                 outside_frame_pixels=g.get("outside_frame_pixels"),bop_fraction=g.get("bop_fraction"),
                 same_kind_in_frame=same[g["category"]]>1,offered_kind=g["category"] in kinds,
                 offered_product=g["obj_id"] in products,eligible=eligible,
                 status="zero" if not v else "failed" if not ok else "matched" if n else "missed",
                 id30=low.get(key,{}).get("id"),id70=strict.get(key,{}).get("id"),
                 projected_id=projected.get(key,{}).get("id"),**prediction(n))
        if n:
            b = n["bbox"]
            label = norm(n["label"])
            kind = d["pred_category"] == g["category"]
            product = d["pred_product_id"] == g["obj_id"]
            d.update(iou=iou(g["bbox"],b),projected_iou=iou(g["full_bbox"],b),
                     kind_hit=kind,product_hit=product,
                     specific_hit=product and label!=g["category"],
                     source_name_hit=label in (canonical_name(g["name"]),norm(g["name"])),
                     ambiguity=sum(iou(other["bbox"],b)>=.5 for other in visible),
                     **mask_metrics(g["visible_mask"],b,g["pixels"]))
            d.update(competitors(visible,key,b,d["box_mask_iou"]))
            d.update({"projected_"+k:v for k,v in mask_metrics(g["projected_mask"],b,g["all_pixels"]).items()})
        details.append(d)
    used = {n["id"] for n in primary.values()}
    for n in nodes:
        if n["id"] not in used:
            overlap = max((iou(n["bbox"],g["bbox"]) for g in visible),default=0.)
            details.append(dict(context,**prediction(n),status="unassigned",
                                best_iou=overlap,duplicate_candidate=overlap>=.5))
    return details


def summarize(rows):
    refs = [d for d in rows if d["status"]!="unassigned"]
    seen = [d for d in refs if d["visible_pixels"]]
    eligible = [d for d in seen if d["eligible"]]
    matched = [d for d in eligible if d["status"]=="matched"]
    extra = [d for d in rows if d["status"]=="unassigned"]
    multi = [d for d in eligible if d["multiple_products"]]
    cnt = dict(present=len(refs),visible=len(seen),zero=len(refs)-len(seen),eligible=len(eligible),
               failed_visible=len(seen)-len(eligible),at30=sum(bool(d["id30"]) for d in eligible),
               matched=len(matched),at70=sum(bool(d["id70"]) for d in eligible),
               projected_matches=sum(bool(d["projected_id"]) for d in eligible),
               ambiguous=sum(d["ambiguity"]>1 for d in matched),
               mask_compared=sum(bool(d["other_mask_id"]) for d in matched),
               mask_other_higher=sum(d["other_higher"] for d in matched),
               mask_equal=sum(d["other_equal"] for d in matched),
               offered_kind=sum(d["offered_kind"] for d in eligible),
               offered_product=sum(d["offered_product"] for d in eligible),
               kind_hit=sum(d["kind_hit"] for d in matched),product_hit=sum(d["product_hit"] for d in matched),
               specific_hit=sum(d["specific_hit"] for d in matched),
               source_name_hit=sum(d["source_name_hit"] for d in matched),
               multi_eligible=len(multi),multi_matched=sum(d["status"]=="matched" for d in multi),
               multi_product_hit=sum(bool(d.get("product_hit")) for d in multi),
               covered_half=sum(d["coverage"]>=.50 for d in matched),
               covered_pixels=sum(d["inside"] for d in matched),
               visible_pixels=sum(d["visible_pixels"] for d in eligible),
               mean_mask_coverage_matched=ratio(sum(d["coverage"] for d in matched),len(matched)),
               mean_box_mask_iou_matched=ratio(sum(d["box_mask_iou"] for d in matched),len(matched)))
    cnt.update(position_per_visible=ratio(len(matched),len(seen)),position_per_eligible=ratio(len(matched),len(eligible)),
               kind_per_eligible=ratio(cnt["kind_hit"],len(eligible)),
               product_per_eligible=ratio(cnt["product_hit"],len(eligible)),
               kind_given_match=ratio(cnt["kind_hit"],len(matched)),
               multi_product_per_eligible=ratio(cnt["multi_product_hit"],len(multi)))
    if refs:
        cnt.update(frames=len({d["frame_id"] for d in refs}),
                   failed_frames=len({d["frame_id"] for d in refs if d["outcome"]!="ok"}))
    cnt.update(predictions=len(matched)+len(extra),unassigned=len(extra),
               competing=sum(d["duplicate_candidate"] for d in extra))
    return cnt


def groups(d):
    if d["status"]=="unassigned":
        return
    yield "scene/"+d["clip_id"]
    yield "kind/"+d["gt_category"]
    yield "item/"+d["gt_name"]
    yield "fraction/"+("zero" if not d["visible_pixels"] else
                       "below_0.25" if d["fraction"]<.25 else "0.25_to_0.5" if d["fraction"]<.5 else "0.5_plus")
    if d["visible_pixels"] and d["same_kind_in_frame"]:
        yield "same_kind_in_frame"
