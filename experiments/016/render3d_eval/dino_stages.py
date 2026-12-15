"""r22/144 CPU diagnostics. No model or tokenizer. The saved 0.20 frontier is never treated as raw coverage."""
from collections import Counter
import re

import numpy as np
from scipy.special import expit

from reference import base, digest, require, sha
from scoring import LABELS, assignment, iou, norm
from detector_extras import _span_indices
from replay_dino import reduce_image


TAGS = ("furniture", "storage", "electronics", "stationery", "household")
TAGS_ALL = tuple(range(5))
DECODED = (.15,.25,.35)
ANCHORS = ("R2-D","R2-low","R2-cap12")


def conditions():
    """These controls change only the recorded postprocessing, never prompt contents or the model."""
    def add(name, box=.30, text=.25, nms=.50, cap=None, groups=TAGS_ALL, label_policy="native"):
        return dict(name=name,box=box,text=text,nms=nms,cap=cap,groups=list(groups),label_policy=label_policy)
    out = [add("R2-D"), add("R2-low",.20), add("R2-cap12",cap=12)]
    for b in (.30,.20):
        stem = str(round(b*100))
        out.extend(add(f"box{stem}-text{round(t*100)}",b,t) for t in (.15,.35))
        out.extend([add(f"box{stem}-nms70",b,nms=.70),add(f"box{stem}-no-nms",b,nms=None)])
        # Post-hoc lexical control. Score complete vocabulary phrases, never pick a label with the answer key.
        out.append(add(f"box{stem}-phrase25",b,label_policy="best_complete"))
    for idx,name in enumerate(TAGS):
        out.extend([add("only-"+name,groups=[idx]),add("without-"+name,groups=[k for k in TAGS_ALL if k!=idx])])
    return out


def terms(query, offsets):
    """Retain token indices and source spans. Multi-piece words stay one phrase in the evidence."""
    rows = []
    for m in re.finditer(r"[^.]+",query):
        word = m[0].strip()
        if not word:
            continue
        start = m.start() + len(m[0]) - len(m[0].lstrip())
        stop = start + len(word)
        idx = _span_indices(offsets,start,stop)
        require(idx and offsets[idx[0]][0] == start and offsets[idx[-1]][1] == stop,
                "token offsets do not cover the phrase")
        rows.append(dict(word=word,category=LABELS.get(norm(word)),start=start,stop=stop,tokens=idx))
    return rows


def read_group(path, out, query_index):
    require(sha(path)==out["raw_sha256"] and out["min_box_threshold"]==.20 and
            out["query"]==base.VOCAB[query_index], "wrong raw input")
    with np.load(path, allow_pickle=False) as z:
        require(str(z["query"])==out["query"] and str(z["image_sha256"])==out["image_sha256"]
                and z["input_ids"].tolist()==out["input_ids"] and z["offset_mapping"].tolist()==out["offset_mapping"]
                and z["image_size_wh"].tolist()==[out["width"],out["height"]],"raw metadata mismatch")
        logits = z["logits"]
        boxes = z["pred_boxes"]
    require(logits.shape==(900,256) and boxes.shape==(900,4) and not np.isnan(logits).any()
            and np.isfinite(boxes).all(),"invalid raw dimensions")
    # Sigmoid of maximum logit is the exact archived detector's score definition.
    scores = expit(logits.max(axis=1))
    parsed = {r["index"]:r for r in out["rows"]}
    require(len(parsed)==len(out["rows"]) and np.flatnonzero(scores>np.float32(.20)).tolist()==list(parsed)
            and np.flatnonzero(scores>np.float32(.30)).tolist()==[k for k,r in parsed.items() if r["score"]>.30],
            "replay disagrees at score boundary")
    xyxy = np.column_stack([boxes[:,:2]-boxes[:,2:]/2,boxes[:,:2]+boxes[:,2:]/2])
    size = np.array([out["width"],out["height"]]*2)
    err_s,err_px = 0.,0.
    # Above the export threshold use the original GPU floats, including for sorting near-ties.
    points = xyxy.astype(np.float64).clip(0.,1.)
    for k,row in parsed.items():
        require(all(str(t) in row["decoded"] for t in DECODED), "missing decoded strings")
        err_s=max(err_s, abs(float(scores[k])-row["score"]))
        err_px=max(err_px,float(np.max(np.abs(xyxy[k]*size-row["xyxy"]))))
        points[k] = np.clip(np.asarray(row["xyxy"])/size,0.,1.)
    require(err_s<=1e-6 and err_px<=2e-4,"raw scores or coordinates differ")
    spans=terms(out["query"], out["offset_mapping"])
    for v in spans:
        probabilities=expit(logits[:,v["tokens"]])
        v.update(maximum=probabilities.max(axis=1),minimum=probabilities.min(axis=1))
    return dict(group=query_index,points=points,scores=scores,spans=spans,parsed=parsed,output=out,
                max_score_error=err_s,max_pixel_error=err_px)


def normalized(text):
    return text.lower().strip().strip(".")


def complete_word(group, k, cutoff):
    """Use the weakest component score of each phrase; ties follow the original text order."""
    term = max(group["spans"], key=lambda z: z["minimum"][k])
    return term["word"] if term["minimum"][k]>cutoff else ""


def ordered(group_data, cfg):
    items, stats, reason = [], Counter(), {}
    for group in group_data:
        qi = group["group"]
        if qi not in cfg["groups"]:
            continue
        words = {r["word"] for r in group["spans"]}
        for k,row in group["parsed"].items():
            if row["score"]<=cfg["box"]:
                continue
            stats["score_pass"] += 1
            word = (complete_word(group,k,cfg["text"]) if cfg["label_policy"]=="best_complete" else
                    normalized(row["decoded"][str(cfg["text"])]))
            box = group["points"][k].tolist()
            tag = ("empty" if not word else "out_of_list" if word not in words else
                   "invalid_rectangle" if box[0]>=box[2] or box[1]>=box[3] else "eligible")
            stats[tag] += 1
            reason[(qi,k)] = tag
            if tag=="eligible":
                items.append(dict(raw_index=[qi,k],bbox=box,score=row["score"],label=word))
    items.sort(key=lambda n:(-n["score"],n["label"],n["bbox"],n["raw_index"]))
    return items,stats,reason


def post(group_data, cfg):
    items,stats,reason = ordered(group_data,cfg)
    result=[]
    trace={}
    for rank,node in enumerate(items,1):
        overlap,target=max(((iou(node["bbox"],n["bbox"]),n["id"]) for n in result
                            if n["label"].casefold()==node["label"].casefold()),default=(0.,None))
        state = ("nms" if cfg["nms"] is not None and overlap>=cfg["nms"] else
                 "cap" if cfg["cap"] is not None and len(result)>=cfg["cap"] else "kept")
        key = tuple(node["raw_index"])
        stats[state]+=1
        trace[key]=dict(rank=rank,state=state,overlap=overlap,target=target)
        if state=="kept":
            ident="n"+str(len(result)+1)
            trace[key]["id"]=ident
            result.append(dict(node,id=ident))
    require(stats["score_pass"]==sum(stats[k] for k in ("empty","out_of_list","invalid_rectangle","eligible"))
            and stats["eligible"]==sum(stats[k] for k in ("nms","cap","kept")), "postprocess accounting")
    if cfg["nms"]==.50 and cfg["cap"] is None and cfg["groups"]==list(TAGS_ALL) and cfg["label_policy"]=="native":
        existing=reduce_image(None,dict(products=[g["output"] for g in group_data]),cfg,None)["nodes"]
        require([{k:n[k] for k in ("raw_index","bbox","score","label","id")} for n in existing]==result,
                "replay_dino reduction drift")
    return dict(nodes=result,pre=items,stats=stats,reasons=reason,trace=trace)


def reach(nodes, visible):
    """Independent reach and one-to-one acceptance are different questions."""
    hits = assignment(nodes,visible)
    typed = assignment(nodes,visible,require_category=True)
    return dict(assigned=set(hits),typed=set(typed),raw_matches=hits,typed_matches=typed)


def overlaps(g, box):
    left, top, right, bottom = box
    xy=g["points"]
    inter = np.maximum(0,np.minimum(xy[:,2],right)-np.maximum(xy[:,0],left))*np.maximum(
            0,np.minimum(xy[:,3],bottom)-np.maximum(xy[:,1],top))
    denom=(xy[:,2]-xy[:,0])*(xy[:,3]-xy[:,1]) + (right-left)*(bottom-top) - inter
    return np.divide(inter,denom,out=np.zeros_like(inter),where=denom>0)


def raw_evidence(groups,truth):
    """Score an observed target only for attribution, after all postprocessing has been fixed."""
    candidates, group_stats = [], []
    for g in groups:
        qi=g["group"]
        ox=overlaps(g,truth["bbox"])
        idx=np.flatnonzero(ox>=.50)
        relevant=[x for x in g["spans"] if x["category"]==truth["category"]]
        spans=[]
        for term in relevant:
            info={k:term[k] for k in ("word","tokens")}
            if len(idx):
                best=int(idx[np.argmax(term["maximum"][idx])])
                info.update(peak_any=float(term["maximum"][best]),peak_all=float(term["minimum"][idx].max()),
                            row=best,box_score=float(g["scores"][best]),iou=float(ox[best]))
            spans.append(info)
        nearest=int(ox.argmax())
        group_stats.append(dict(q=qi,eligible=len(idx),best_iou=float(ox[nearest]),best_iou_row=nearest,
                    best_score=float(g["scores"][idx].max()) if len(idx) else None,terms=spans))
        for j in idx:
            j=int(j)
            row=g["parsed"].get(j)
            candidates.append(dict(q=qi,index=j,iou=float(ox[j]),
                score=row["score"] if row else float(g["scores"][j]),exported=row is not None,
                prompt_has_class=bool(relevant),decoded=row["decoded"] if row else {}))
    return dict(groups=group_stats,candidates=candidates)


def why(truth, raw, result, reach_info, cfg, semantic=False):
    """Give the first stage where no eligible witness remains, or an assignment conflict at the end."""
    k=truth["id"]
    relevant=[r for r in raw["groups"] if r["terms"] and r["q"] in cfg["groups"]]
    rows=[r for r in raw["candidates"] if r["q"] in cfg["groups"]]
    if semantic and not relevant:
        return "class_not_in_query"
    if not rows:
        return "no_raw_overlap"
    if semantic:
        rows=[r for r in rows if r["prompt_has_class"]]
        if not rows:
            return "no_overlap_in_class_group"
    rows=[r for r in rows if r["exported"]]
    if not rows:
        return "score_at_most_020"
    rows=[r for r in rows if r["score"]>cfg["box"]]
    if not rows:
        return "score_020_to_030"
    pairs=[(r["q"],r["index"]) for r in rows]
    eligible=[pair for pair in pairs if result["reasons"][pair]=="eligible"]
    if not eligible:
        return "blank" if all(result["reasons"][p]=="empty" for p in pairs) else "not_single_vocabulary_entry"
    if semantic:
        eligible=[(r["q"],r["index"]) for r in rows if (r["q"],r["index"]) in eligible and
                  LABELS.get(norm(normalized(r["decoded"][str(cfg["text"])])))==truth["category"]]
        if not eligible:
            return "only_other_labels"
    states={result["trace"][p]["state"] for p in eligible}
    if "kept" not in states:
        return "cap" if "cap" in states else "nms"
    return "assigned" if k in reach_info["typed" if semantic else "assigned"] else "one_to_one_competition"
