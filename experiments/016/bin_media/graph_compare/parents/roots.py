"""Prediction-only parent diagnostics. No input annotation, score or labels from the provider."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import counts

MODES = ("native","flip_inside","flip_all","vote","vote_flip",
         "unrestricted","unrestricted_flip","peer","peer_flip")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def area(node):
    a,b,c,d = node["bbox"]
    return (c-a)*(d-b)


def plausible(child, parent):
    a,b,c,d = child["bbox"]
    x,y,r,s = parent["bbox"]
    return area(parent)>area(child) and x<(a+c)/2<r and y<(b+d)/2<s


def key(edge):
    return edge["subject_id"],edge["predicate"],edge["object_id"]


def orient(edges,mode):
    check(mode in MODES,"unknown diagnostic")
    full = mode=="flip_all" or mode.endswith("_flip")
    result = []
    for edge in edges:
        x,p,y = key(edge)
        if (p=="inside" and mode=="flip_inside") or (full and p in counts.PARENT_EDGES):
            x,y = y,x
        result.append((x,p,y))
    return result


def choose(nodes,edges,options,peer,mode):
    if mode.startswith("peer"):
        return peer if peer in nodes else None
    default = options[0] if options else None
    if not mode.startswith(("vote","unrestricted")):
        return default
    order = list(options)
    if mode.startswith("unrestricted"):
        order += sorted(set(nodes)-set(options),key=lambda n:(-area(nodes[n]),n))
    votes = Counter(y for x,p,y in edges if p=="inside")
    winner = max(order,key=lambda n:votes[n],default=None)
    return winner if votes[winner] else default


def resolve(edges,root):
    """Same rule as counts.by_edge with an explicit root. Cycles take priority over multiple parents."""
    parents = defaultdict(set)
    direct = defaultdict(set)
    for x,p,y in edges:
        if p in counts.PARENT_EDGES:
            parents[x].add(y)
        if root==y and p in ("inside","on"):
            direct[x].add(p)
    chain = set()
    todo = {root} if root is not None else set()
    while todo:
        k = todo.pop()
        chain.add(k)
        todo.update(parents[k]-chain)
    conflicts = {n:"cycle" if n in chain else "multiple_parents" for n in direct
                 if n in chain or len(parents[n])>1}
    support = sorted(n for n in direct if n not in conflicts and "inside" in direct[n])
    return dict(root=root,conflicts=conflicts,support=support if root else None,
                direct={n:sorted(v) for n,v in direct.items()},ancestors=sorted(chain),
                multiple=sorted(n for n in direct if len(parents[n])>1))


def candidate_reason(node,main,edges,kept):
    if node not in kept:
        return "omitted"
    if not main["root"]:
        return "no_root"
    if node==main["root"]:
        return "selected_as_root"
    if node in main["support"]:
        return "accepted"
    if "inside" in main["direct"].get(node,[]):
        return main["conflicts"][node]
    if (main["root"],"inside",node) in edges:
        return "outgoing_inside"
    if any(x==node and p=="inside" for x,p,y in edges):
        return "different_target"
    if "on" in main["direct"].get(node,[]):
        return "on_only"
    if (main["root"],"on",node) in edges:
        return "outgoing_on"
    return "no_direct_link"


def classify(raw,nodes,main,options):
    accepted,issues,seen,detail = [],[],set(),[]
    root = main["root"]
    for pos,e in enumerate(raw,1):
        x,p,y = key(e)
        check(p in ("inside","on"),"unexpected predicate in frozen R3")
        missing = x not in nodes or y not in nodes
        if missing:
            reason = "missing_node"
        elif x==y:
            reason = "self"
        elif key(e) in seen:
            reason = "duplicate"
        else:
            accepted.append(e)
            seen.add(key(e))
            if not root:
                reason = "no_root"
            elif root==y:
                reason = main["conflicts"].get(x,"accepted")
            elif root==x:
                reason = "outgoing"
            else:
                reason = "other"
        decoded = reason not in ("missing_node","duplicate","self")
        if not decoded:
            issues.append(e)
        detail.append(dict(index=pos,subject=x,subject_label=nodes.get(x,{}).get("label"),predicate=p,
            target=y,target_label=nodes.get(y,{}).get("label"),decoded=decoded,reason=reason,
            subject_is_option=x in options,target_is_option=y in options,
            larger_enclosing_target=plausible(nodes[x],nodes[y]) if decoded else None,
            larger_enclosing_subject=plausible(nodes[y],nodes[x]) if decoded else None))
    return accepted,issues,detail


def analyze(graph,peer,raw,pool):
    """The peer's root is mapped through the same DINO candidate IDs, never a matched object ID."""
    condition = graph["condition"]
    nodes = {n["id"]:n for n in graph["nodes"]}
    check(condition in ("R3-Q","R3-G") and len(nodes)==len(graph["nodes"])
          and graph["outcome"]=="ok","wrong graph")
    check(nodes.keys()<=pool.keys() and all(n["bbox"]==pool[k]["bbox"] for k,n in nodes.items()),
          "retained ID has different location")
    options = counts.main_bin(graph["nodes"])
    native = counts.derive(graph)
    check(native==graph["counts"],"original selection changed")
    peer_root = counts.main_bin(peer["nodes"])
    peer_id = peer_root[0] if peer_root else None
    variants = {}
    for mode in MODES:
        edges = orient(graph["edges"],mode)
        root = choose(nodes,edges,options,peer_id,mode)
        variants[mode] = resolve(edges,root)
    main = variants["native"]
    orig = native["graph"]
    check((orig["main_parent"],orig["conflicts"],native["inside"]["support"],orig["direct_edges"])==
          (main["root"],main["conflicts"],main["support"],main["direct"]),"different parent rule")
    good,bad,details = classify(raw,nodes,main,options)
    check(good==graph["edges"] and bad==graph["evidence"]["issues"],"raw edge partition mismatch")
    original = orient(graph["edges"],"native")
    reasons = {k:candidate_reason(k,main,original,nodes) for k in sorted(pool)}
    check(sorted(k for k,v in reasons.items() if v=="accepted")== (main["support"] or []),
          "candidate attribution")
    candidates = []
    for ident in sorted(pool):
        item = nodes.get(ident)
        ref = item or pool[ident]
        x,y,r,b = ref["bbox"]
        candidates.append(dict(node=ident,bbox=ref["bbox"],dino_label=pool[ident]["label"],kept=item is not None,
            label=item and item["label"],kind=item and item["kind"],central=x<=.5<=r and y<=.5<=b,
            named=bool(counts.BIN_WORDS.search(item["label"].replace("_"," "))) if item else None,
            rank=1+options.index(ident) if ident in options else None,main=ident==main["root"],
            peer_main=ident==peer_id,area=area(ref),reason=reasons[ident],
            inside_in=sum(y==ident and p=="inside" for x,p,y in original),
            inside_out=sum(x==ident and p=="inside" for x,p,y in original)))
    return dict(options=options,peer=peer_id,candidates=candidates,edges=details,variants=variants)
