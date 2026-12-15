"""Box-only evaluation. No relation labels, physical quantities or negative annotations."""
import math
import re
import unicodedata

import numpy as np
from scipy.optimize import linear_sum_assignment

CARRIER = "small_load_carrier"
CATEGORIES = ("pallet", CARRIER, "stillage")
PROFILES = ("standard","expanded")
STANDARD = {
    "pallet": ("pallet","pallets","wooden pallet","wooden pallets"),
    CARRIER: ("small load carrier","small load carriers"),
    "stillage": ("stillage","stillages"),
}
EXTRA = {
    "pallet": ("wood pallet","wood pallets","plastic pallet","plastic pallets","metal pallet","metal pallets",
               "pallet base","euro pallet","europallet","shipping pallet","パレット","木製パレット"),
    CARRIER: ("box","boxes","bin","bins","crate","crates","container","containers","tote","totes",
              "plastic box","plastic boxes","plastic crate","plastic crates","plastic bin","plastic bins",
              "plastic container","plastic containers","storage box","storage boxes","storage bin","storage bins",
              "storage crate","storage crates","storage container","storage containers","small container",
              "small containers","klt","箱","コンテナ","小型コンテナ","プラスチック箱"),
    "stillage": ("wire cage","wire cages","wire mesh cage","wire mesh cages","pallet cage","pallet cages",
                 "cage pallet","cage pallets","metal cage","metal cages","gitterbox","メッシュパレット"),
}


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def normalize(label):
    return " ".join(re.sub("[-_]", " ", unicodedata.normalize("NFKC",label).casefold().strip().strip(".")).split())


def dictionary(profile):
    need(profile in PROFILES,"unknown class mapping")
    terms = {}
    for cat in CATEGORIES:
        for alias in STANDARD[cat] + (EXTRA[cat] if profile=="expanded" else ()):
            word = normalize(alias)
            need(terms.setdefault(word,cat) == cat,"duplicate meaning")
    return terms


LABELS = {p:dictionary(p) for p in PROFILES}


def category(node, profile):
    return LABELS[profile].get(normalize(node["label"]))


def valid(items, gt=False):
    need(len(items)==len({r["id"] for r in items}),"duplicate box id")
    for row in items:
        box = row["bbox"]
        need(len(box)==4 and all(isinstance(x,(int,float)) and math.isfinite(x) and 0<=x<=1 for x in box)
             and box[0]<box[2] and box[1]<box[3],"invalid xyxy")
        need(row["category"] in CATEGORIES if gt else bool(row["label"].strip()),"invalid class")


def iou(a, b):
    x = max(0,min(a[2],b[2])-max(a[0],b[0]))
    y = max(0,min(a[3],b[3])-max(a[1],b[1]))
    union = sum((p[2]-p[0])*(p[3]-p[1]) for p in (a,b)) - x*y
    return x*y/union


def threshold(value):
    return value >= .5-1e-12


def assign(refs, nodes, mode="geometry"):
    """Maximize the number of legal pairs, then total overlap. ID order breaks exact ties."""
    need(mode in ("geometry",*PROFILES),"unknown mode")
    if not refs or not nodes:
        return []
    gt = sorted(refs,key=lambda t:t["id"])
    candidates = sorted(nodes,key=lambda t:t["id"])
    overlaps = np.asarray([[iou(g["bbox"],t["bbox"]) for t in candidates] for g in gt])
    permitted = threshold(overlaps)
    if mode != "geometry":
        names = [category(n,mode) for n in candidates]
        permitted &= np.asarray([[g["category"]==name for name in names] for g in gt])
    # Any one additional valid edge dominates every possible change in summed IoU.
    weights = np.where(permitted, min(overlaps.shape)+1+overlaps, 0.)
    a,b = linear_sum_assignment(weights,maximize=True)
    return [dict(target=gt[i]["id"], candidate=candidates[j]["id"], iou=float(overlaps[i,j]),
                 category=gt[i]["category"], label=candidates[j]["label"])
            for i,j in zip(a,b) if permitted[i,j]]


def localization(refs, nodes, mode):
    pairs = assign(refs,nodes,mode)
    used = {x["candidate"] for x in pairs}
    found = {x["target"] for x in pairs}
    unmatched = []
    for n in nodes:
        if n["id"] in used:
            continue
        legal = refs if mode=="geometry" else [g for g in refs if g["category"]==category(n,mode)]
        best = max((iou(n["bbox"],g["bbox"]) for g in refs),default=0.)
        if any(threshold(iou(n["bbox"],g["bbox"])) for g in legal):
            reason = "competing_box"
        elif mode!="geometry" and category(n,mode) is None:
            reason = "unmapped_label"
        elif threshold(best):
            reason = "different_type"
        else:
            reason = "below_overlap"
        unmatched.append(dict(id=n["id"],label=n["label"],reason=reason,max_iou=best))
    missed = [g["id"] for g in refs if g["id"] not in found]
    need(len(pairs)+len(missed)==len(refs) and len(pairs)+len(unmatched)==len(nodes),"assignment drift")
    return dict(matches=pairs, unmatched_candidates=unmatched, unmatched_targets=missed)


def cx(row):
    return (row["bbox"][0]+row["bbox"][2])/2


def cy(row):
    return (row["bbox"][1]+row["bbox"][3])/2


def answer(nodes,profile,outcome):
    """No access to published labels or their counts. No cross-class suppression beyond the original model."""
    if outcome != "ok":
        return dict(count=None, left=[], pallet=None, eligible_pallets=[], eligible_carriers=None)
    carriers = [n for n in nodes if category(n,profile)==CARRIER]
    left = sorted(n["id"] for n in carriers if cx(n)<.5)
    pallets = sorted((n for n in nodes if category(n,profile)=="pallet"),key=lambda n:(-cy(n),n["id"]))
    return dict(count=len(left), left=left, pallet=pallets[0]["id"] if pallets else None,
                eligible_pallets=[n["id"] for n in pallets],eligible_carriers=len(carriers))


def derive(refs):
    ids = sorted(g["id"] for g in refs if g["category"]==CARRIER and cx(g)<.5)
    pallets = sorted((g for g in refs if g["category"]=="pallet"),key=lambda g:-cy(g))
    need(pallets and (len(pallets)<2 or cy(pallets[0])>cy(pallets[1])), "no unique lowest pallet")
    return ids,pallets[0]["id"]


def grade(nodes, result, wanted, pallet, profile, global_pairs):
    """Count is evaluated independently from a diagnostic correspondence of the returned support set."""
    index={n["id"]:n for n in nodes}
    left=[index[k] for k in result["left"]]
    support=assign(wanted,left,profile)
    exact=result["count"]==len(wanted)
    distance=None if result["count"] is None else abs(result["count"]-len(wanted))
    subset=dict(expected_count=len(wanted), response=result["count"], count_exact=exact, absolute_error=distance,
                supported=len(support), returned=result["left"], matched=support,
                support_exact=exact and len(support)==len(wanted))
    eligible=result["eligible_pallets"]
    values={n["id"]:iou(n["bbox"],pallet["bbox"]) for n in nodes}
    top=result["pallet"]
    best=max((values[t] for t in eligible),default=0.)
    covered=any(threshold(v) for v in values.values())
    status=("failed" if result["count"] is None else "no_geometry" if not covered else
            "wrong_or_unmapped_class" if not threshold(best) else
            "other_pallet_lower" if not threshold(values.get(top,0.)) else "hit")
    location=dict(expected_id=pallet["id"], returned=top, iou=values.get(top), exact=status=="hit",
                  candidate_available=threshold(best), geometry_available=covered, outcome=status,
                  also_global_match=any(x["candidate"]==top and x["target"]==pallet["id"] for x in global_pairs))
    return subset,location
