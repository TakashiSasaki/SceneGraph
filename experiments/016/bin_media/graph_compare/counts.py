"""Prediction-only support sets. No reference inventory, query answer or geometric inference."""
from collections import defaultdict
import re

BIN_WORDS = re.compile(r"\b(?:bin|box|crate|basket|tote|tray|container|compartment|drawer|tub|carton|case)\b",re.I)
PARENT_EDGES = {"inside","on","located_in","part_of"}


def main_bin(nodes):
    candidates = []
    for n in nodes:
        x,y,r,b = n["bbox"]
        if not (x<=.5<=r and y<=.5<=b):
            continue
        named = bool(BIN_WORDS.search(n["label"].replace("_"," ")))
        if named or n.get("kind")=="container":
            candidates.append((int(not named),-(r-x)*(b-y),n["id"]))
    return [ident for _,__,ident in sorted(candidates)]


def by_edge(nodes,edges):
    options = main_bin(nodes)
    root = options[0] if options else None
    parents = defaultdict(set)
    for e in edges:
        if e["predicate"] in PARENT_EDGES:
            parents[e["subject_id"]].add(e["object_id"])
    # Only relations emitted by the graph count. Reject any direct child whose parent chain is contradictory.
    chain = set()
    stack = [root] if root else []
    while stack:
        current = stack.pop()
        if current not in chain:
            chain.add(current)
            stack.extend(parents.get(current,()))
    direct = defaultdict(set)
    for e in edges:
        if e["object_id"]==root and e["predicate"] in {"inside","on"}:
            direct[e["subject_id"]].add(e["predicate"])
    conflicts = {key:"cycle" if key in chain else "multiple_parents"
                 for key in direct if key in chain or len(parents[key])>1}
    inside = sorted(k for k,v in direct.items() if k not in conflicts and "inside" in v)
    wide = sorted(k for k in direct if k not in conflicts)
    return dict(main_parent=root,options=options,conflicts=conflicts,inside=inside,inside_or_on=wide,
                direct_edges={k:sorted(v) for k,v in direct.items()})


def derive(row):
    c = row["condition"]
    ok = row["outcome"]=="ok"
    def selection(state,support=None,count=None):
        return dict(state=state,support=support,count=len(support) if support is not None else count)
    if c.startswith("C-"):
        return dict(direct=selection("returned" if ok else row["outcome"],count=row["direct_count"] if ok else None))
    out = {"all":selection("returned",[n["id"] for n in row["nodes"]]) if ok else selection(row["outcome"])}
    if c=="R2-D":
        return out
    relation = by_edge(row["nodes"],row["edges"])
    for rule in ("inside","inside_or_on"):
        if not ok:
            out[rule] = selection(row["outcome"])
        elif not relation["main_parent"]:
            out[rule] = selection("parent_unavailable")
        else:
            support = relation[rule]
            out[rule] = selection("returned" if support else "no_valid_links",support)
    out["graph"] = relation
    return out
