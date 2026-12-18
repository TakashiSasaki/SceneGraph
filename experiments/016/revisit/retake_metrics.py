"""Within-photo matches, followed by within-layout changes. No inference uses this module."""
from collections import Counter
from retake_evidence import require
from scoring import assignment, iou, LABELS, norm


def size(pixels):
    return "hidden" if not pixels else "1-63" if pixels<64 else "64-1023" if pixels<1024 else "1024+"


def match(truth, prediction):
    nodes = prediction["nodes"]
    visible = [g for g in truth.values() if g["pixels"]]
    by_id = {n["id"]:n for n in nodes}
    require(len(by_id)==len(nodes), "duplicate prediction")
    plain = assignment(nodes, visible)
    typed = assignment(nodes, visible, require_category=True)
    edges = {(e["subject_id"],e["predicate"],e["object_id"]) for e in prediction["edges"]}
    require(len(edges)==len(prediction["edges"]) and all(a in by_id and b in by_id and a!=b
                                                        for a,_,b in edges), "malformed edge")
    objects = {}
    for key, g in truth.items():
        p = g["parent"]
        pair = bool(g["pixels"] and p in truth and truth[p]["pixels"])
        both = key in typed and p in typed
        link = both and (typed[key]["id"],g["relation"],typed[p]["id"]) in edges
        objects[key] = dict(id=key, role=g["role"], category=g["category"], pixels=g["pixels"],
                            size=size(g["pixels"]), bbox=g["bbox"], parent=p, predicate=g["relation"],
                            pos=key in plain, typed=key in typed, pair=pair, both=both, link=link,
                            pos_node=plain[key]["id"] if key in plain else None,
                            pos_label=plain[key]["label"] if key in plain else None,
                            typed_node=typed[key]["id"] if key in typed else None,
                            typed_iou=iou(g["bbox"],typed[key]["bbox"]) if key in typed else None)
    return objects


def counts(g):
    return Counter(present=1, visible=int(g["pixels"]>0), located=int(g["pos"]), typed=int(g["typed"]),
                   pair=int(g["pair"]), both=int(g["both"]), direct=int(g["link"]),
                   inside=int(g["pair"] and g["predicate"]=="inside"),
                   both_inside=int(g["both"] and g["predicate"]=="inside"),
                   correct_inside=int(g["link"] and g["predicate"]=="inside"))


def common(a,b):
    require(a["id"]==b["id"] and a["role"]==b["role"] and a["category"]==b["category"],
            "identity mismatch")
    x,y = bool(a["pixels"]),bool(b["pixels"])
    flags = Counter(shared=1, joint=int(x and y), appears=int(not x and y),
                    disappears=int(x and not y), unseen=int(not x and not y))
    if x and y:
        for name in ("pos","typed"):
            state = ("both" if a[name] else "gain") if b[name] else ("loss" if a[name] else "neither")
            flags[name+"_"+state] += 1
        flags["same_parent" if a["parent"]==b["parent"] else "new_parent"] += 1
    return flags


def prior_region(old, now, nodes):
    """Is there still support for the old type at the former region? Not a tracking decision."""
    if not old["pixels"]:
        return dict(eligible=False)
    rect = old["bbox"]
    occupants = [k for k,g in now.items() if g["pixels"] and
                 g["category"]==old["category"] and iou(rect,g["bbox"])>=.50]
    hits = [n["id"] for n in nodes if LABELS.get(norm(n["label"]))==old["category"]
            and iou(rect,n["bbox"])>=.50]
    original = old["id"] in occupants
    reason = "self" if original else "other" if occupants else "no_visible_same_type"
    return dict(eligible=True, occupants=occupants, hits=hits, reason=reason)


def prior_counts(old, prior):
    if not prior["eligible"]:
        return Counter(old_hidden=1)
    support = bool(prior["hits"])
    kind = prior["reason"]
    z = Counter(old_visible=1, old_typed=int(old["typed"]), supported=int(support),
                supported_both=int(support and old["typed"]))
    z[kind] += 1
    z[kind+"_support"] += int(support)
    z[kind+"_typed_both"] += int(support and old["typed"])
    return z


def changes(before, after, m, nodes):
    """Compare the same view across occasions. New IDs never inherit the removed object's state."""
    phase = m["visit"]
    delta = set(m["changed"])
    same = before.keys() & after.keys()
    gone = before.keys() - after.keys()
    added = after.keys() - before.keys()
    require(gone==({"focus"} if phase in ("removed","new") else set()) and
            added==({"replacement"} if phase=="new" else set()) and
            (gone|added)<=delta and delta<=set(before)|set(after), "unexpected inventory transition")
    for k in sorted(same|gone|added):
        prev, cur = before.get(k), after.get(k)
        rec = dict(id=k, role=(prev or cur)["role"], category=(prev or cur)["category"])
        stat = Counter()
        if k in same:
            action = "moved" if k in delta else "static"
            stat.update(common(prev,cur))
            if action=="static":
                require(prev["parent"]==cur["parent"], "unregistered parent change")
        elif k in gone:
            action = "taken" if phase=="removed" else "old_at_replacement"
            stat.update(removed=1)
        else:
            action = "added"
            stat.update(added=1, added_visible=int(cur["pixels"]>0), added_pos=int(cur["pos"]),
                        added_typed=int(cur["typed"]))
        if action in ("moved","taken","old_at_replacement"):
            rec["prior"] = prior_region(prev, after, nodes)
            stat.update(prior_counts(prev, rec["prior"]))
        yield dict(rec, action=action, counts=dict(stat))


def views(full, close):
    """Separately measure new visibility and recovery among objects already visible in the wide shot."""
    require(full.keys()==close.keys(), "different inventory between views")
    for key in full:
        a,b = full[key],close[key]
        stat = common(a,b)
        stat.update(any_visible=int(bool(a["pixels"] or b["pixels"])), wide_visible=int(a["pixels"]>0),
                    wide_typed=int(a["typed"]), either_typed=int(a["typed"] or b["typed"]),
                    new_visible_typed=int(not a["pixels"] and b["typed"]),
                    wide_pos=int(a["pos"]), either_pos=int(a["pos"] or b["pos"]))
        yield a["role"], stat
