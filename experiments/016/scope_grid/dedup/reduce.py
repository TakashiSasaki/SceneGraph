"""Compress competing R5 detections before grouping. No reference data or queries are inputs."""
from collections import Counter
import numpy as np

POLICIES = ("raw", "score", "known", "types")


def clusters(nodes, cutoff=.75):
    """Stable, non-transitive greedy clustering. Only previous survivors can collect a member."""
    if not 0 < cutoff <= 1:
        raise ValueError("bad cutoff")
    if not nodes:
        return {}
    ids = [n["id"] for n in nodes]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate ID")
    boxes = np.asarray([n["bbox"] for n in nodes], dtype=np.float64)
    a,b,c,d = boxes.T
    if (not np.isfinite(boxes).all() or np.any(a>=c) or np.any(b>=d) or
            boxes.min()<0 or boxes.max()>1):
        raise ValueError("invalid box")
    areas = (c-a)*(d-b)
    out = {}
    order = np.asarray(sorted(range(len(nodes)),key=lambda k:-nodes[k]["score"]))
    while order.size:
        idx, rest = order[0], order[1:]
        w = np.minimum(c[idx],c[rest])-np.maximum(a[idx],a[rest])
        h = np.minimum(d[idx],d[rest])-np.maximum(b[idx],b[rest])
        inter = np.maximum(0,w)*np.maximum(0,h)
        take = inter/(areas[idx]+areas[rest]-inter) >= cutoff
        out[ids[idx]] = [ids[idx]] + [ids[i] for i in rest[take]]
        order = rest[~take]
    if Counter(i for xs in out.values() for i in xs) != Counter(ids):
        raise ValueError("missing candidate")
    return out


def select(nodes, members, category):
    """Retain original IDs and input order for stable tie breaking."""
    known, multi = set(), set()
    types = {n["id"]:category(n) for n in nodes}
    for lead, group in members.items():
        names = {}
        for k in group:
            if types[k]:
                names.setdefault(types[k],k)
        known.add(next(iter(names.values()),lead))
        multi.update(names.values() if names else [lead])
    if len(known)!=len(members) or not known<=multi:
        raise ValueError("wrong group count")
    return {policy:[n for n in nodes if n["id"] in take] for policy,take in
            zip(POLICIES,(types,members,known,multi),strict=True)}


def links(nodes, holder):
    """Vectorized version of the existing word rule, including strict containment and stable ties."""
    parents = [n for n in nodes if holder(n)]
    if not parents:
        return {}
    a,b,c,d = np.asarray([n["bbox"] for n in parents], dtype=np.float64).T
    areas = (c-a)*(d-b)
    ordered = np.argsort(areas,kind="stable")
    a,b,c,d,areas = (x[ordered] for x in (a,b,c,d,areas))
    result = {}
    for n in nodes:
        x,y,r,bottom = n["bbox"]
        u,v = (x+r)/2,(y+bottom)/2
        hit = np.flatnonzero((areas > (r-x)*(bottom-y)) & (a<u) & (u<c) & (b<v) & (v<d))
        if hit.size:
            result[n["id"]] = parents[ordered[hit[0]]]["id"]
    return result
