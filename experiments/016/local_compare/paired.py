"""Compare IDs in the same frame and proposal pool. No assignment by label, no reference answers."""
from collections import Counter, defaultdict
import unicodedata
from records import require

FIELDS = ("label", "kind", "color", "text")
PARENTS = {"on", "inside", "part_of", "located_in"}


def norm(value):
    return " ".join(unicodedata.normalize("NFKC", value or "").casefold().split())


def comparison(a, b):
    if not norm(a) and not norm(b):
        return "both_blank"
    if not norm(a) or not norm(b):
        return "one_blank"
    return "same" if norm(a) == norm(b) else "different"


def relations(graph):
    return {(e["subject_id"], e["predicate"], e["object_id"]) for e in graph["edges"]}


def parents(edges):
    out = defaultdict(set)
    for a, p, b in edges:
        if p in PARENTS:
            out[a].add((p, b))
    return out


def conflicts(edges):
    groups = parents(edges)
    multi = {a: [list(z) for z in sorted(g)] for a, g in sorted(groups.items()) if len(g) > 1}
    cyclic = set()
    for a in groups:
        pending, visited = [a], set()
        while pending:
            kid = pending.pop()
            if kid in visited:
                continue
            visited.add(kid)
            for _, parent in groups.get(kid, set()):
                if parent == a:
                    cyclic.add(a)
                pending.append(parent)
    return dict(multiple_parents=multi, cycle_members=sorted(cyclic))


def indicators(pool, left, right, names=("Q", "G")):
    """All retained ID alternatives survive. Exact edge agreement can itself be inconsistent."""
    lookup = {n["id"]: n for n in pool}
    ids, answers, edge_sets = [], [], []
    for graph in (left, right):
        answer = {n["id"]: n for n in graph["nodes"]}
        require(len(answer) == len(graph["nodes"]) and answer.keys() <= lookup.keys()
                and all(n["bbox"] == lookup[k]["bbox"] for k, n in answer.items()), "mixed proposal IDs")
        es = relations(graph)
        require(len(es) == len(graph["edges"]) and all(a in answer and b in answer and a != b for a, p, b in es),
                "bad edges")
        ids.append(set(answer))
        edge_sets.append(es)
        answers.append(answer)
    counts = Counter(candidates=len(pool))
    candidates = []
    for k, n in lookup.items():
        supporters = [m for m, keys in zip(names, ids) if k in keys]
        fields = {}
        if len(supporters) == 2:
            for f in FIELDS:
                status = comparison(*(answer[k].get(f) for answer in answers))
                counts[f + "_" + status] += 1
                fields[f] = status
        candidates.append(dict(id=k, bbox=n["bbox"], origin=n["origin"], original=n["label"],
            supported_by=supporters, attributes=fields,
            readings={m: {f: ans[k].get(f) for f in FIELDS} for m, ans in zip(names, answers) if k in ans}))
    edges = [dict(subject_id=a, predicate=p, object_id=b,
                  supported_by=[m for m, es in zip(names, edge_sets) if (a, p, b) in es])
             for a, p, b in sorted(set.union(*edge_sets))]
    for category, sets in (("nodes", ids), ("edges", edge_sets)):
        l, r = sets
        counts.update({category + "_both": len(l & r), category + "_union": len(l | r),
                       category + "_" + names[0] + "_only": len(l - r),
                       category + "_" + names[1] + "_only": len(r - l)})
    counts["nodes_neither"] = len(pool) - counts["nodes_union"]
    groups = [parents(e) for e in edge_sets]
    disputed = {}
    for k in sorted(set(groups[0]) & set(groups[1])):
        a, b = groups[0][k], groups[1][k]
        if a != b:
            disputed[k] = "partial_overlap" if a & b else "disjoint"
    counts["parent_sets_differ"] = len(disputed)
    counts["parent_sets_disjoint"] = list(disputed.values()).count("disjoint")
    screens = {}
    for name, es in (*zip(names, edge_sets), ("both", set.intersection(*edge_sets)),
                     ("union", set.union(*edge_sets))):
        screens[name] = conflicts(es)
        for key, values in screens[name].items():
            counts[name + "_" + key] = len(values)
    graphs = {}
    for method, least in (("both", 2), ("union", 1)):
        graphs[method] = dict(nodes=[n for n in candidates if len(n["supported_by"]) >= least],
                              edges=[e for e in edges if len(e["supported_by"]) >= least],
                              conflicts=screens[method])
    return dict(counts=dict(counts), candidates=candidates, edges=edges, conflicts=screens,
                parent_disputes=disputed, graphs=graphs)


def changes(before, after):
    """NoD is an invariant prefix of withD under recognition.merge; reject any ID drift."""
    old, new = before["pool"], after["pool"]
    require(old["nodes"] == new["nodes"][:len(old["nodes"])]
            and old["trace"] == new["trace"][:len(old["trace"])]
            and all(n["origin"] == "R2-D" for n in new["nodes"][len(old["nodes"]):]), "non-prefix D run")
    extra = {n["id"] for n in new["nodes"][len(old["nodes"]):]}
    records = {}
    for method in ("Q", "G", "both", "union"):
        x, y = [r["outputs"][method] if method in ("Q", "G") else r["result"]["graphs"][method]
                for r in [before, after]]
        l, r = [{n["id"] for n in g["nodes"]} for g in (x, y)]
        a, b = relations(x), relations(y)
        new_edges = {e for e in b - a if extra & {e[0], e[2]}}
        records[method] = dict(nodes_added_D=sorted((r-l) & extra), nodes_added_old=sorted((r-l) - extra),
            nodes_lost=sorted(l-r), edges_added_D=[list(e) for e in sorted(new_edges)],
            edges_added_old=[list(e) for e in sorted((b-a) - new_edges)],
            edges_lost=[list(e) for e in sorted(a-b)])
    return dict(added_D_ids=sorted(extra), by_policy=records)
