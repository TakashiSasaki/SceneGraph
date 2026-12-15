"""Frame-local, category-blind box assignment, then masks, names, code and parent checks."""
from collections import Counter, defaultdict
import re
import unicodedata
import numpy as np
from scipy.optimize import linear_sum_assignment

from reference import PREDICATES, require

ALIASES = {
    "room": ["room", "部屋"], "shelf": ["shelf", "shelves", "棚板", "棚"],
    "rack": ["rack", "storage rack", "ラック"], "bookshelf": ["bookshelf", "bookcase", "本棚"],
    "desk": ["desk", "table", "work desk", "テーブル", "机", "長机", "作業机"],
    "sofa": ["sofa", "couch", "ソファ"], "box": ["box", "storage box", "bin", "箱", "収納箱", "小箱"],
    "monitor": ["monitor", "computer monitor", "モニター"], "keyboard": ["keyboard", "キーボード"],
    "book": ["book", "本"], "notebook": ["notebook", "ノート"], "battery": ["battery", "電池"],
    "can": ["can", "tin can", "缶"], "phone": ["phone", "smartphone", "cell phone", "携帯電話", "スマートフォン"],
    "cup": ["cup", "mug", "coffee mug", "カップ", "マグカップ"], "bottle": ["bottle", "water bottle", "ボトル", "瓶"],
}


def norm(s):
    return " ".join(unicodedata.normalize("NFKC", s or "").casefold().split())


LABELS = {norm(w): k for k, names in ALIASES.items() for w in names}


def iou(a, b):
    inter = max(0., min(a[2],b[2])-max(a[0],b[0])) * max(0., min(a[3],b[3])-max(a[1],b[1]))
    if not inter:
        return 0.
    return inter / ((a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - inter)


def assignment(nodes, visible, threshold=.50, require_category=False):
    """Maximum cardinality first, total IoU second. No text, category, confidence or identity term."""
    if not nodes or not visible:
        return {}
    overlap = np.array([[iou(n["bbox"], g["bbox"]) if not require_category
                         or LABELS.get(norm(n["label"])) == g["category"] else 0.
                         for g in visible] for n in nodes])
    weights = np.where(overlap >= threshold, min(overlap.shape)+1+overlap, 0.)
    pred, ref = linear_sum_assignment(weights, maximize=True)
    return {visible[j]["id"]: nodes[i] for i,j in zip(pred, ref) if weights[i,j] > 0}


def mask_hits(mask, bbox, index):
    """Count native surface pixels inside the proposed rectangle, by pixel center."""
    h, w = mask.shape
    x, y, r, b = [int(np.ceil(p*q-.5)) for p,q in zip(bbox,(w,h,w,h))]
    return int((mask[y:b,x:r] == index).sum())


def oracle(sample):
    """Perfect visible rectangles as a bookkeeping test. Text and roles are also supplied."""
    visible = [o for o in sample["objects"].values() if o["pixels"]]
    ids = {g["id"]: f"p{i}" for i,g in enumerate(visible)}
    nodes = [dict(id=ids[g["id"]], bbox=g["bbox"], label=g["category"], kind=g["role"], text=g["code"] or "")
             for g in visible]
    edges = [dict(subject_id=ids[g["id"]], predicate=g["relation"], object_id=ids[g["parent"]])
             for g in visible if g["parent"] in ids]
    return dict(condition="visible-oracle", nodes=nodes, edges=edges, outcome="ok", text="")


def groups(g, many):
    yield "all"
    yield g["role"]
    yield "category/" + g["category"]
    if g["id"] == "focus":
        yield "focus"
    if g["pixels"]:
        yield "size/" + ("1-63" if g["pixels"] < 64 else "64-1023" if g["pixels"] < 1024 else "1024+")
        if many:
            yield "same_category"


def score(sample, pred):
    """pred=None is pending. Bad outputs and free text never enter box denominators."""
    objects = sample["objects"]
    visible = [g for g in objects.values() if g["pixels"]]
    out = "pending" if pred is None else pred["outcome"]
    caption = pred is not None and pred["condition"].startswith("R0-")
    ready = out == "ok" and not caption
    nodes = pred["nodes"] if ready else []
    edges = pred["edges"] if ready else []
    proposals = {n["id"]: n for n in nodes}
    require(len(nodes) == len(proposals), "duplicate prediction id")
    for n in nodes:
        l,t,r,b = n["bbox"]
        require(0 <= l < r <= 1 and 0 <= t < b <= 1, "invalid prediction rectangle")
    parents = defaultdict(set)
    for e in edges:
        a,p,b = e["subject_id"], e["predicate"], e["object_id"]
        require(a in proposals and b in proposals and a != b, "invalid prediction edge")
        if p in PREDICATES:
            parents[a].add((p,b))
    near, assignment50, strict = [assignment(nodes, visible, threshold) for threshold in (.30,.50,.70)]
    typed = assignment(nodes, visible, require_category=True)
    reverse = {n["id"]: k for k,n in assignment50.items()}
    counts = Counter(predictions=len(nodes), assigned=len(reverse), unassigned=len(nodes)-len(reverse),
                     storage_edges=sum(len(v) for v in parents.values()), ambiguous_parents=sum(
                     len(v)>1 for v in parents.values()), empty_success=int(ready and not nodes),
                     caption_frames=int(caption and out == "ok"))
    name_counts = Counter(g["category"] for g in visible)
    code_counts = Counter(norm(g["code"]) for g in visible if g["code"])
    details = []
    breakdown = defaultdict(Counter)
    for key, g in objects.items():
        seen = bool(g["pixels"])
        code = norm(g["code"])
        many = seen and name_counts[g["category"]] > 1
        z = Counter(present=1, visible=int(seen), zero=int(not seen),
                    zero_closed=int(not seen and bool(g["closed_ancestors"])),
                    zero_other=int(not seen and not g["closed_ancestors"]),
                    eligible=int(seen and ready), pending_visible=int(seen and out == "pending"),
                    failed_visible=int(seen and out not in ("ok","pending")))
        row = dict(instance=sample["meta"]["clip_id"] + "/" + key, truth_id=key, category=g["category"],
                   role=g["role"], code=g["code"], pixels=g["pixels"], rect=g["rect"],
                   closed_ancestors=g["closed_ancestors"], same_category=many, parent=g["parent"],
                   relation=g["relation"], prediction=None, eligible=bool(z["eligible"]))
        if seen and ready:
            n = assignment50.get(key)
            p = g["parent"]
            endpoints = p in objects and bool(objects[p]["pixels"])
            z.update(at30=int(key in near), matched=int(n is not None), at70=int(key in strict),
                     matched_typed_assignment=int(key in typed),
                     coded=int(bool(code)), unique_code=int(bool(code) and code_counts[code] == 1),
                     parent_visible=int(endpoints), endpoints_matched=int(bool(n) and p in assignment50),
                     unique_assignment=int(bool(n) and sum(iou(n["bbox"],o["bbox"]) >= .5 for o in visible)==1))
            row["typed_prediction"] = typed[key]["id"] if key in typed else None
            if n:
                predicted = LABELS.get(norm(n["label"]))
                correct = predicted == g["category"]
                value = norm(n.get("text"))
                hit = mask_hits(sample["mask"], n["bbox"], g["index"])
                links = sorted(parents.get(n["id"], ()))
                canonical = [(r, reverse.get(t)) for r,t in links]
                exact_code = bool(code and code == value)
                sibling = bool(value and not exact_code and any(
                    other["id"] != key and other["category"] == g["category"] and norm(other["code"]) == value
                    for other in visible))
                z.update(named=int(correct), kind=int(n.get("kind") == g["role"]), mask_touched=int(hit>0),
                    surface_half=int(2*hit >= g["pixels"]), coded_matched=int(bool(code)),
                    code_exact=int(exact_code), code_typed=int(exact_code and correct),
                    typed_unique_code=int(exact_code and correct and code_counts[code] == 1),
                    code_blank=int(bool(code) and not value), code_wrong=int(bool(code and value) and not exact_code),
                    code_of_peer=int(sibling), code_on_uncoded=int(bool(value) and not code),
                    parent_any=int(endpoints and any(dest == p for rel,dest in canonical)),
                    parent_correct=int(endpoints and len(canonical) == 1 and canonical[0][1] == p),
                    edge_correct=int(endpoints and canonical == [(g["relation"], p)]),
                    conflicting=int(len(canonical) > 1))
                row.update(prediction=n["id"], label=n["label"], normalized=predicted, name_correct=correct,
                           text=n.get("text",""), code_correct=exact_code, peer_code=sibling,
                           iou=iou(n["bbox"],g["bbox"]), bbox=n["bbox"], surface_pixels_covered=hit,
                           proposed_parents=links, assigned_parents=canonical, edge_correct=bool(z["edge_correct"]))
        if caption and out == "ok" and code and seen:
            tokens = re.findall("[a-z0-9]+", norm(pred.get("text")))
            z.update(caption_code_visible=1, caption_code_present=int(code in tokens))
        for bucket in groups(g, many):
            breakdown[bucket].update(z)
        details.append(row)
    return dict(outcome=out, ready=ready, counts=counts, breakdown=dict(breakdown), details=details,
                leftovers=[n for n in nodes if n["id"] not in reverse])


def identity(rows):
    """Distinct world objects via *evaluation* assignment. Local detector IDs are not tracking IDs."""
    per_object, pairs = defaultdict(list), defaultdict(list)
    for record in rows:
        for obj in record["details"]:
            per_object[obj["instance"]].append(obj)
            pairs[(obj["instance"],record["meta"]["phase"])].append(obj)
    totals = defaultdict(Counter)
    for entries in per_object.values():
        first = entries[0]
        for key in ("all", first["role"], *(["focus"] if first["truth_id"] == "focus" else [])):
            totals[key].update(physical=1, ever_visible=int(any(r["pixels"] for r in entries)),
                ever_eligible=int(any(r["eligible"] for r in entries)),
                ever_assigned=int(any(r["prediction"] is not None for r in entries)),
                ever_named=int(any(r.get("name_correct") for r in entries)),
                ever_code=int(any(r.get("code_correct") for r in entries)))
    for pair in pairs.values():
        if len(pair) == 2 and all(r["eligible"] for r in pair):
            a, b = pair
            for k in ("all", a["role"], *(["focus"] if a["truth_id"] == "focus" else [])):
                totals[k].update(view_pairs=1, both_assigned=int(all(r["prediction"] for r in pair)),
                                 both_named=int(all(r.get("name_correct") for r in pair)),
                                 both_codes=int(all(r.get("code_correct") for r in pair)))
    return dict(totals)
