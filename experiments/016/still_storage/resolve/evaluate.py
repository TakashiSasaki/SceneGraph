"""Replay C02-independent storage path controls on the locked transfer and subject-order outputs."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
from policy import (HERE, S, m, c, proposals, select, triples, registration, require,
                    sha, save_or_check, packed, digest)
import search_saved as search

SRC = S/"subject_order/reports"
DEST = HERE/"reports"
FIELDS = ("ok nodes typed box both hits reverse edges all_edges other_parent multiple cyclic "
          "found found3 guide first full needs_review wrong_chain lists listed members_ok count_ok claims").split()
EXTRA = ("asked_edges", "unambiguous", "top3_full", "top3_review", "top3_wrong",
         "target_any", "path_nodes", "pointed", "pointed_ambiguous", "pointed_cycle")


def read(path):
    return json.loads(path.read_bytes())


def archived():
    seal = read(SRC/"receipt.json")
    require(seal["graphs"] == 864 and seal["responses"] == 4829 and
            seal["plan"] == sha(S/"subject_order/registration.json") and
            seal["prior"] == sha(S/"reports/transfer/receipt.json") and
            all(sha(SRC/k) == v for k,v in seal["files"].items()), "source hashes")
    index = {}
    for x,y in zip(c.unpack(SRC/"graphs.jsonl.gz"), c.unpack(SRC/"details.jsonl.gz"), strict=True):
        graph, variant = x["graph"], x["variant"]
        unit = graph["id"], graph["condition"], variant
        require(unit==(y["id"],y["condition"],y["variant"]) and unit not in index
                and digest(graph)==y["source"], "source mismatch")
        index[unit] = graph, {k:v for k,v in y.items() if k!="variant"}
    require(len(index)==864, "incomplete source")
    return index


def upper(order, expected, links, predicates, complete):
    """Target selected in hindsight. Never used as input to the resolver."""
    target = expected[0]
    if target is None:
        return dict(rank=None, path=[], relations=[], status="unavailable", full=False)
    require(target in order, "typed target missing from ranked list")
    path, relations, status = m.route(target, links, predicates[0]=="left_of")
    rank = order.index(target)+1
    card = dict(rank=rank,path=path,links=relations,status=status)
    outcome = search.judge(card,expected,predicates,complete)
    return dict(rank=rank,path=path,relations=relations,status=status,full=outcome["full"])


def assess(graph, previous, ref, questions, geom, policy):
    edges = select(graph["edges"],geom,policy)
    obj = dict(graph,edges=edges)
    row = m.score(obj,ref,questions)
    if policy=="raw":
        require(packed(row)==packed(previous), "raw comparison does not reproduce reference scores")
    for k in ("ok","box","typed","both","found","found3","nodes"):
        require(row["counts"].get(k,0)==previous["counts"].get(k,0), "changed candidates "+k)
    require([(x["id"],x["matched"],x["typed"]) for x in row["objects"]] ==
            [(x["id"],x["matched"],x["typed"]) for x in previous["objects"]], "assignment shift")
    q, = (r for r in questions if r["kind"]=="where")
    answer, = (a for a in row["answers"] if a["id"]==q["id"])
    pred, expected = q["predicates"], answer["expected"]
    complete = ref["complete"]
    order,cards = search.candidates(obj,q["label"],q["code"],q["hint"],pred[0]=="left_of")
    require(order == answer["candidate_order"], "rank mismatch")
    head,_ = search.result(cards,cards[:1],expected,pred,complete,graph["outcome"]=="ok")
    three,_ = search.result(cards,cards,expected,pred,complete,graph["outcome"]=="ok")
    require(head["full"]==answer["full"] and three["target"]==answer["found3"], "search drift")
    links = triples(edges)
    pointed = upper(order,expected,links,pred,complete)
    require(head["full"] <= three["full"] <= int(pointed["full"]) <= int(None not in expected),
            "rank bound violated")
    matches = {x["id"]:x["typed"] for x in row["objects"]}
    unique = []
    for x in row["objects"]:
        if not x.get("hit"):
            continue
        a, p, b = x["typed"], x["predicate"], matches[x["target"]]
        at = m.parents_of(links, {"left_of"} if p=="left_of" else m.PARENTS)
        if at[a]=={(p,b)} and (b,p,a) not in links:
            unique.append(x["id"])
    counts = {k:row["counts"].get(k,0) for k in FIELDS}
    counts.update(asked_edges=len(links),unambiguous=len(unique),top3_full=three["full"],
                  top3_review=three["review_cards"],top3_wrong=three["bad_cards"],
                  target_any=int(pointed["rank"] is not None),path_nodes=int(None not in expected),
                  pointed=int(pointed["full"]),pointed_ambiguous=int(pointed["status"]=="ambiguous"),
                  pointed_cycle=int(pointed["status"]=="cycle"))
    require(set(counts)==set(FIELDS+list(EXTRA)), "wrong fields")
    return dict(medium=ref["medium"],scene=ref["scene"],status=row["status"],**counts), dict(
        source=digest(graph), output=digest(obj), edges=edges, answers=row["answers"],
        direct=[x["id"] for x in row["objects"] if x.get("hit")], unambiguous=unique,
        top3=cards, pointed=pointed)


def paired(cases):
    index = {(x["image"],x["condition"],x["variant"],x["policy"]):x for x in cases}
    totals = defaultdict(Counter)
    gains = defaultdict(lambda:defaultdict(list))
    require(len(index)==len(cases)==4608,"unpaired cells")
    for key,x in index.items():
        i, cond, v, k = key
        group = cond, v, k, x["medium"]
        totals[group]["images"] += 1
        for field in FIELDS+list(EXTRA):
            totals[group][field] += x[field]
        for base, variant, policy in (("raw",v,"raw"),("geometry","original","geometry")):
            old = index[i,cond,variant,policy]
            for field in ("full","needs_review","wrong_chain","top3_full","members_ok","pointed"):
                diff = x[field] - old[field]
                require(diff in (-1,0,1), "non-binary contrast")
                if diff:
                    gains[group][field+"_"+base+("_gain" if diff>0 else "_loss")].append(i)
    out = []
    for key,values in sorted(totals.items()):
        cond, v, k, medium = key
        require(values["images"] == (16 if medium=="real" else 8), "denominator")
        extra = {name:"|".join(sorted(ids)) for name,ids in gains[key].items()}
        out.append(dict(condition=cond, variant=v, policy=k, medium=medium, **values, **extra))
    require(len(out)==384,"groups")
    return out


def run(save):
    plan = registration()
    source = archived()
    refs,questions = c.refs()
    grouped = defaultdict(list)
    for q in questions:
        grouped[q["image"]].append(q)
    details, cases, geometry, symmetric = [], [], {}, {}
    for cell in plan:
        i,cond,v,k = (cell[field] for field in ("image","condition","variant","policy"))
        graph, prior = source[i,cond,v]
        require(graph["image"]==cell["sha256"] and refs[i]["id"]==i,"wrong source")
        pin = digest(graph["nodes"])
        if pin not in geometry:
            geom, trace = proposals(graph["nodes"])
            geometry[pin] = dict(nodes=graph["nodes"], edges=geom, trace=trace)
        geom = geometry[pin]["edges"]
        stats,proof = assess(graph,prior,refs[i],grouped[i],geom,k)
        if k=="undirected" and v!="subject":
            if v=="original":
                symmetric[i,cond] = proof["edges"]
            else:
                require(symmetric[i,cond] == proof["edges"], "orientation-free control changed")
        cases.append(dict(**cell,**stats))
        details.append(dict(**cell,geometry=pin,**proof))
    require(len(symmetric)==288 and len(geometry)>1,"missing geometric controls")
    summary = paired(cases)
    files = {"summary.tsv":c.as_tsv(summary),
             "cases.tsv.gz":gzip.compress(c.as_tsv(cases),mtime=0),
             "evidence.jsonl.gz":search.lines(details),
             "geometry.jsonl.gz":search.lines(dict(key=k,**v) for k,v in geometry.items())}
    receipt = dict(design=sha(HERE/"design.json"), source=sha(SRC/"receipt.json"),
                   score=sha(Path(__file__)), search=sha(Path(search.__file__)), code=sha(Path(c.__file__)),
                   cases=len(cases), groups=len(summary), geometry=len(geometry),
                   hashes={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    for name,data in files.items():
        save_or_check(DEST/name,data,save)
    print(len(cases),len(summary),len(geometry),digest(receipt))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    run(args.save)
