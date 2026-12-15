"""Post-hoc consistency of predicted chains against independently fixed per-frame mask matches."""
from collections import Counter, defaultdict
from itertools import pairwise
import math

import numpy as np

from associate import link_chain, norm, overlap, require


def rotation(first,second):
    def matrix(frame):
        q = np.asarray(frame["camera"]["cam_R_w2c"],dtype=float).reshape(3,3)
        require(np.allclose(q@q.T,np.eye(3),atol=.0001) and np.linalg.det(q)>0,"invalid camera rotation")
        return q
    cosine = (float(np.trace(matrix(first) @ matrix(second).T))-1.)/2
    return math.degrees(math.acos(max(-1.,min(1.,cosine))))


def motion_rows(plan,truth):
    frames = {r["frame_id"]:r for r in plan["frames"]}
    result = {}
    for edge in plan["motion"]:
        a,b = edge["start"],edge["end"]
        require(truth[a]["clip_id"]==truth[b]["clip_id"] and
                frames[b]["t_ms"]-frames[a]["t_ms"]==edge["dt_ms"]>0, "wrong endpoints")
        deg = rotation(truth[a],truth[b])
        band = "under5" if deg<5 else "5_to_20" if deg<20 else "20_plus"
        schedules = [key for key,seqs in plan["schedules"].items() if
                     any((a,b) in pairwise(seq) for seq in seqs)]
        result[a,b] = dict(edge,rotation_deg=round(deg,6),band=band,schedules="|".join(schedules))
    return result


def indexes(rows,nodes):
    """All tracks have already been fixed, inputs here include unmatched predictions."""
    gt = defaultdict(dict)
    owner = defaultdict(dict)
    keys = {(f,n["id"]):n for f,ns in nodes.items() for n in ns}
    seen = set()
    for row in rows:
        fid = row["frame_id"]
        require(fid in nodes,"mask of unknown frame")
        if row["status"]!="unassigned":
            physical = row["object_id"]
            require(physical not in gt[fid],"duplicate physical observation")
            gt[fid][physical] = row
        if row.get("pred_id"):
            key = fid,row["pred_id"]
            require(key in keys and key not in seen and keys[key]["bbox"]==row["pred_bbox"] and
                    keys[key]["label"]==row["pred_label"], "detection table changed")
            seen.add(key)
            if row["status"]=="matched":
                owner[fid][row["pred_id"]] = row["object_id"]
    require(seen==set(keys) and set(gt)==set(nodes),"incomplete mask correspondence")
    return gt,owner


def safe_mask(r):
    return bool(r.get("pred_id")) and not (r["other_higher"] or r["other_equal"])


def longest_chain(ids):
    run = longest = 0
    previous = None
    for x in ids:
        run = 0 if not x else run+1 if x==previous else 1
        longest = max(run,longest)
        previous = x
    return longest


def sampled_span(ids,times):
    """Longest observed endpoint span; this says nothing about the intervening video."""
    peak = None
    start = None
    prior = None
    for key,now in zip(ids,times,strict=True):
        if key and key!=prior:
            start = now
        if key:
            peak = max(peak or 0,now-start)
        prior = key
    return peak


def measure(seq,nodes,lookup,gt,owners,motion):
    """Evaluate consecutive transitions and entire continuously sampled tracks separately."""
    tracks = link_chain(seq,nodes,lookup)
    by_pair = []
    records = []
    entities = []
    elapsed = [0]
    object_ids = sorted({p for f in seq for p in gt[f]})
    require(all(sorted(gt[f])==object_ids for f in seq),"sudden change of instance universe")
    for a,b in pairwise(seq):
        elapsed.append(elapsed[-1]+motion[a,b]["dt_ms"])
        selected = lookup[a,b]
        used = {(p["a"],p["b"]) for p in selected}
        forward = {p["a"]:p["b"] for p in selected}
        backward = {p["b"]:p["a"] for p in selected}
        count = Counter(opportunities=0, both=0, same_identity=0, label_changed=0, unresolved=0,
                        failed_pairs=0, source_only=0, target_only=0, neither=0, missed_association=0,
                        wrong_identity=0, selected=len(selected), unequal_recognized=0,
                        robust_both=0,robust_same=0,kind_correct_both=0,kind_and_identity=0,
                        product_and_identity=0,gt_stable_location=0)
        for p in selected:
            x,y = owners[a].get(p["a"]),owners[b].get(p["b"])
            if x is None or y is None:
                count["unresolved"] += 1
            elif x != y:
                count["wrong_identity"] += 1
        for oid in object_ids:
            x,y = gt[a][oid],gt[b][oid]
            if not (x["visible_pixels"] and y["visible_pixels"]):
                continue
            count["opportunities"] += 1
            count["failed_pairs"] += int(not (x["eligible"] and y["eligible"]))
            ax,by = x.get("pred_id"),y.get("pred_id")
            both = bool(ax and by)
            held = both and (ax,by) in used
            same = both and norm(x["pred_label"])==norm(y["pred_label"])
            mask_ok = safe_mask(x) and safe_mask(y)
            correct = both and x["kind_hit"] and y["kind_hit"]
            truth_overlap = overlap(x["gt_bbox"],y["gt_bbox"])
            count.update(both=int(both),same_identity=int(held),label_changed=int(both and not same),
                         missed_association=int(both and not held),unequal_recognized=int(held and not same),
                         source_only=int(bool(ax and not by)),target_only=int(bool(by and not ax)),
                         neither=int(not (ax or by)),robust_both=int(mask_ok),robust_same=int(mask_ok and held),
                         kind_correct_both=int(correct),kind_and_identity=int(correct and held),
                         product_and_identity=int(held and x["product_hit"] and y["product_hit"]),
                         gt_stable_location=int(truth_overlap>=.5))
            records.append(dict(start=a,end=b,object_id=oid,before=ax,after=by,before_label=x.get("pred_label"),
                                after_label=y.get("pred_label"),forward=forward.get(ax),backward=backward.get(by),
                                forward_object=owners[b].get(forward.get(ax)),backward_object=owners[a].get(backward.get(by)),
                                both=both,linked=held,mask_clear=mask_ok,gt_iou=round(truth_overlap,6)))
        require(count["opportunities"]==sum(count[k] for k in ("both","source_only","target_only","neither"))
                and count["selected"]==sum(count[k] for k in ("same_identity","wrong_identity","unresolved")),
                "inconsistent temporal counts")
        by_pair.append(dict(start=a,end=b,band=motion[a,b]["band"],**count))
    for oid in object_ids:
        observations = [gt[f][oid] for f in seq]
        if not all(r["visible_pixels"] for r in observations):
            continue
        ids = [tracks[f].get(r.get("pred_id")) for f,r in zip(seq,observations,strict=True)]
        known = {t for t in ids if t}
        entities.append(dict(start=seq[0],end=seq[-1],object_id=oid,length=len(seq),observations=sum(bool(t) for t in ids),
                             owner_tracks=len(known),fully_seen=all(ids),unbroken=all(ids) and len(known)==1,
                             longest=longest_chain(ids),track_ids=ids,elapsed_ms=elapsed[-1],
                             longest_observed_ms=sampled_span(ids,elapsed)))
    return by_pair,records,entities


def ratio(x,den):
    return x/den if den else None


def summarize(by_pair,entities=None):
    count = Counter()
    for pair in by_pair:
        count.update({k:v for k,v in pair.items() if isinstance(v,int)})
    out = dict(count,frame_pairs=len(by_pair),detected_both=ratio(count["both"],count["opportunities"]),
               continuation=ratio(count["same_identity"],count["opportunities"]),
               conditional=ratio(count["same_identity"],count["both"]),
               robust_conditional=ratio(count["robust_same"],count["robust_both"]))
    if entities is not None:
        spans = [e["longest_observed_ms"] for e in entities if e["longest_observed_ms"] is not None]
        out.update(sequences=len(entities),found_at_least_once=sum(e["observations"]>0 for e in entities),
                   fully_seen=sum(e["fully_seen"] for e in entities),unbroken=sum(e["unbroken"] for e in entities),
                   fragmented=sum(e["owner_tracks"]>1 for e in entities),
                   max_observed_ms=max(spans,default=None),mean_observed_ms_if_found=ratio(sum(spans),len(spans)),
                   mean_longest=ratio(sum(e["longest"] for e in entities),len(entities)))
    return out
