"""One photograph, one matching. Scoring never changes the saved graph."""
from collections import Counter,defaultdict
import re
import sys

from panel import EXP, require, digest
sys.path.insert(0,str(EXP/"render3d_eval"))
from scoring import assignment, LABELS, norm, iou

ALIASES = {**LABELS, **{k:k for k in ("vase","counter","coffee maker","whiteboard","laptop","tablet",
           "mouse","pallet","candy","hook","bolt","compartment","bead","terminal","fruit","jar")}}
ALIASES.update({"container":"box","plastic bin":"box","plastic box":"box","crate":"box",
                "plastic crate":"box","small load carrier":"box","storage bin":"box","tote":"box",
                "spine":"book","book spine":"book","bookcase shelf":"shelf","shelf board":"shelf",
                "countertop":"counter","kitchen counter":"counter","coffee machine":"coffee maker",
                "white board":"whiteboard","apple":"fruit","lime":"fruit","glass jar":"jar",
                "computer mouse":"mouse","wireless mouse":"mouse","cellphone":"phone",
                "chocolate":"candy","wrapped candy":"candy","wooden pallet":"pallet",
                "laptop computer":"laptop","metal can":"can","tin":"can","soda can":"can",
                "computer keyboard":"keyboard","wire ferrule":"terminal","ferrule":"terminal"})
COLORS = {"green":{"green","lime","teal","turquoise"},"red":{"red","crimson"},
          "purple":{"purple","violet"},"yellow":{"yellow"},"white":{"white"},"silver":{"silver","gray","grey"}}
PARENTS = {"inside","on","located_in","part_of"}
ASKED = PARENTS|{"left_of"}


def category(n):
    return ALIASES.get(norm(n["label"]))


def code_in(node,code):
    return bool(code and re.search(r"(?<!\w)"+re.escape(norm(code))+r"(?!\w)",norm(node.get("text"))))


def typed_assignment(nodes,refs,threshold=.5):
    links = {}
    groups = {g["category"] for g in refs if g["category"]}
    for name in groups:
        links.update(assignment([n for n in nodes if category(n)==name],
                                [x for x in refs if x["category"]==name],threshold))
    return links


def center(n):
    x,y,r,b = n["bbox"]
    return (x+r)/2,(y+b)/2


def rank_query(nodes,label,code,hint):
    """A constrained query router. It cannot see target IDs, matched edges or reference boxes."""
    def key(n):
        x,y = center(n)
        if hint in COLORS:
            pref = -int(bool(COLORS[hint].intersection(re.findall(r"\w+",norm(n.get("color"))))))
        elif hint=="top_left":
            pref = x+y
        elif hint=="bottom_left":
            pref = x-y
        elif hint=="bottom_center":
            pref = abs(x-.5)-y
        else:
            pref = 0
        return (-int(code_in(n,code)),pref,n["id"])
    return [n["id"] for n in sorted([n for n in nodes if category(n)==label],key=key)]


def parents_of(edges,relations=PARENTS):
    parents = defaultdict(set)
    for a,p,b in edges:
        if p in relations:
            parents[a].add((p,b))
    return parents


def cyclic(edges):
    links = parents_of(edges)
    active,finished = set(),set()
    def visit(node):
        if node in active:
            return True
        if node in finished:
            return False
        active.add(node)
        if any(visit(other) for _,other in links.get(node,())):
            return True
        active.remove(node)
        finished.add(node)
        return False
    return any(visit(node) for node in links)


def route(key,edges,adjacent=False):
    """Return a single supported chain, never tie-break incompatible parents."""
    parents = parents_of(edges,{"left_of"} if adjacent else PARENTS)
    path,links = [key],[]
    while path[-1] in parents:
        choices = parents[path[-1]]
        if len(choices)!=1:
            return path,links,"ambiguous"
        p,b = next(iter(choices))
        if b in path:
            return path,links,"cycle"
        path.append(b)
        links.append(p)
        if adjacent:
            break
    return path,links,"answered" if links else "unknown"


def where(q,nodes,edges,typed,complete):
    order = rank_query(nodes,q["label"],q["code"],q["hint"])
    ref = [typed[k]["id"] if k in typed else None for k in q["path"]]
    target = ref[0]
    path,links,status = route(order[0],edges,q["predicates"][0]=="left_of") if order else ([],[],"not_found")
    guide = status=="answered"
    first = guide and path[:2]==ref[:2] and links[0]==q["predicates"][0]
    # For incomplete real reference graphs only the specified path segment is checked.
    full = bool(first and path[:len(ref)]==ref and links[:len(ref)-1]==q["predicates"]
                and (not complete or len(path)==len(ref)))
    if not complete and guide and not full:
        status = "needs_review"
    return dict(id=q["id"],candidate_order=order,reported=path,relations=links,
                expected=ref,status=status,found=bool(order and order[0]==target),
                found3=target in order[:3],guide=guide,first=first,full=full,
                misdirected=bool(complete and guide and not first),
                wrong_chain=bool(complete and guide and not full))


def inventory(q,mapping,edges):
    """An anchor given by pointing, not free text. Never count a missing parent as an empty one."""
    a = q["anchor"]
    if a not in mapping:
        return dict(id=q["id"],status="anchor_missing")
    anchor = mapping[a]["id"]
    predicted = {x for x,p,b in edges if b==anchor and p in PARENTS}
    if q["kind"]=="unknown":
        contents = [x for x,p,b in edges if b==anchor and p=="inside"]
        return dict(id=q["id"],status="claim" if contents else "no_claim",children=sorted(contents))
    expected = {mapping[x]["id"] for x in q["members"] if x in mapping}
    matched = len(predicted.intersection(expected))
    return dict(id=q["id"],status="answered",anchor=anchor,reported=sorted(predicted),
                count=len(predicted),expected=q["count"],expected_found=sorted(expected),matched=matched,
                count_ok=len(predicted)==q["count"],members_ok=len(predicted)==matched==q["count"],
                absolute_error=abs(len(predicted)-q["count"]))


def score(graph,ref,queries,threshold=.5):
    i = graph["id"]
    require(ref["id"]==i and all(x["image"]==i for x in queries),"image pairing")
    refs = list(ref["nodes"].values())
    nodes = graph["nodes"]
    ok = graph["outcome"]=="ok"
    require(ok or (not nodes and not graph["edges"]),"failed output with graph")
    ids = {n["id"] for n in nodes}
    require(len(ids)==len(nodes),"duplicate node")
    for n in nodes:
        x,y,r,b = n["bbox"]
        require(0<=x<r<=1 and 0<=y<b<=1,"invalid box")
    raw = [(e["subject_id"],e["predicate"],e["object_id"]) for e in graph["edges"]]
    require(all(x in ids and b in ids for x,p,b in raw),"dangling edge")
    edges = {e for e in raw if e[1] in ASKED}
    directed = {e for e in edges if e[1] in PARENTS}
    parents = parents_of(directed)
    position = assignment(nodes,refs,threshold)
    typed = typed_assignment(nodes,refs,threshold)
    mapped = {v["id"]:k for k,v in typed.items()}
    typed_ref = [g for g in refs if g["category"]]
    region = [g for g in refs if g["box_basis"]=="dataset"]
    official = assignment(nodes,region,threshold)
    count = Counter(n=1,ok=int(ok),empty=int(ok and not nodes),ref=len(refs),named=len(typed_ref),
              nodes=len(nodes),box=len(position),typed=len(typed),official=len(region),official_hit=len(official),
              edges=len(directed),all_edges=len(raw),dup_edges=len(raw)-len(set(raw)),
              self_edges=sum(a==b for a,p,b in raw),other_edges=len(set(raw)-directed),
              multiple=sum(len(x)>1 for x in parents.values()),
              cyclic=int(cyclic(directed)),
              duplicate_boxes=sum(any(category(n)==category(m) and iou(n["bbox"],m["bbox"])>=.8
                                      for m in nodes[:idx]) for idx,n in enumerate(nodes)))
    details = []
    for g in refs:
        k,b,p = g["id"],g["parent"],g["relation"]
        a = position.get(k)
        t = typed.get(k)
        row = dict(id=k,category=g["category"],bbox=g["bbox"],matched=a and a["id"],
                   typed=t and t["id"],iou=iou(a["bbox"],g["bbox"]) if a else 0,
                   target=b,predicate=p,box_basis=g["box_basis"])
        if g["code"]:
            row["code"] = bool(t and code_in(t,g["code"]))
            count.update(codes=1,code_hit=int(row["code"]))
        if b:
            count["refs_edges"]+=1
            bx = bool(a and b in position and (a["id"],p,position[b]["id"]) in edges)
            row["box_edge"] = bx
            count["box_edges"]+=int(bx)
            if g["category"] and ref["nodes"][b]["category"]:
                count["refs_typed"]+=1
                both = bool(t and b in typed)
                hit = both and (t["id"],p,typed[b]["id"]) in edges
                rev = both and (typed[b]["id"],p,t["id"]) in edges
                wrong = bool(t and p in PARENTS and any(y in mapped and mapped[y]!=b
                                    for _,y in parents.get(t["id"],set())))
                row.update(both=both,hit=hit,reverse=rev,other_parent=wrong)
                count.update(both=int(both),hits=int(hit),reverse=int(rev),other_parent=int(wrong))
        details.append(row)
    for g in ref["words"]:
        word = [n for n in nodes if code_in(n,g["text"])]
        # A word mainly contained by a detected book is different from localizing the text itself.
        x,y = center(g)
        count.update(words=1,word_any=int(bool(word)),word_book=int(any(category(n)=="book" and
            n["bbox"][0]<=x<=n["bbox"][2] and n["bbox"][1]<=y<=n["bbox"][3] for n in word)))
    qa = []
    for q in queries:
        if q["kind"]=="where":
            ans = where(q,nodes,edges,typed,ref["complete"])
            count["where"]+=1
            for name in ("found","found3","guide","first","full","misdirected","wrong_chain"):
                count[name]+=int(ans[name])
            count["needs_review"]+=int(ans["status"]=="needs_review")
        else:
            ans = inventory(q,position,directed)
            if q["kind"]=="unknown":
                count.update(opaque=1,claims=int(ans["status"]=="claim"),no_claim=int(ans["status"]=="no_claim"))
            else:
                answered = ans["status"]=="answered"
                count.update(lists=1,listed=int(answered),count_ok=int(ans.get("count_ok",False)),
                             members_ok=int(ans.get("members_ok",False)),list_members=q["count"],
                             list_hits=ans.get("matched",0),list_ae=ans.get("absolute_error",0))
        qa.append(ans)
    return dict(id=i,scene=ref["scene"],medium=ref["medium"],condition=graph["condition"],
                status=graph["outcome"],source=digest(graph),threshold=threshold,counts=count,
                objects=details,answers=qa)
