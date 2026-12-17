"""Search catalog projections. No answers, scene labels or source question IDs."""
from itertools import groupby
import re
from design import m, require, CUES, ORDERS

EXTRA = {"青い": {"blue", "navy", "cyan"}, "赤い": m.COLORS["red"]}


def image_index(g):
    edges = {(e["subject_id"], e["predicate"], e["object_id"]) for e in g["edges"]
             if e["predicate"] in m.ASKED}
    require(g["outcome"] == "ok" or not (g["nodes"] or g["edges"]), "failed graph")
    nodes = []
    for n in g["nodes"]:
        entry = {k: n.get(k) for k in ("id", "label", "bbox", "color", "text")}
        entry.update(category=m.category(n), parent=m.route(n["id"], edges),
                     neighbor=m.route(n["id"], edges, True))
        nodes.append(entry)
    return dict(image=g["id"], sha256=g["image"], outcome=g["outcome"], nodes=nodes)


def strength(n, query, cue):
    require(cue in CUES, cue)
    if n["category"] != query["label"]:
        return None
    code = query["code"]
    match = m.code_in(n, code)
    hint = query["hint"]
    palette = m.COLORS.get(hint, set())
    if cue != "parsed" and hint in ("top_left", "bottom_left", "bottom_center"):
        palette = next((v for word, v in EXTRA.items() if word in query["ja"]), palette)
    color = bool(palette.intersection(re.findall(r"\w+", m.norm(n.get("color")))))
    if cue == "strict" and ((code and not match) or (palette and not color)):
        return None
    x, y = m.center(n)
    spatial = {"top_left": x+y, "bottom_left": x-y, "bottom_center": abs(x-.5)-y}.get(hint, 0)
    return (-int(match), -int(color), spatial)


def retrieve(images, query, cue, order):
    require(order in ORDERS, order)
    require(len({x["sha256"] for x in images}) == len(images), "duplicate source")
    cards = []
    for g in images:
        entries = []
        for n in g["nodes"]:
            key = strength(n, query, cue)
            if key is not None:
                entries.append((key, n["id"], n))
        for r, (base, ident, n) in enumerate(sorted(entries, key=lambda x: x[:2]), 1):
            path, links, status = n["neighbor" if query["adjacent"] else "parent"]
            prefix = dict(plain=0, spread=r, linked=int(status != "answered"))[order]
            cards.append(dict(image=g["image"], node=ident, local=r, priority=(prefix, *base),
                              path=path, links=links, status=status))
    hashes = {g["image"]: g["sha256"] for g in images}
    cards.sort(key=lambda x: (x["priority"], hashes[x["image"]], x["node"]))
    # Break ties by source, never reorder equal-priority nodes within one photo.
    start = 1
    for _, group in groupby(cards, lambda x: x["priority"]):
        values = list(group)
        for _, run in groupby(enumerate(values, start), lambda pair: pair[1]["image"]):
            tied = list(run)
            for offset, (rank, card) in enumerate(tied):
                card.update(rank=rank, best=start+offset, worst=start+offset+len(values)-len(tied))
        start += len(values)
    return cards
