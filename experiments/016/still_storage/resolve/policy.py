"""Resolve competing parents without a question, image ID, annotation or additional inference."""
import argparse
from collections import defaultdict
import gzip
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
S = HERE.parent
sys.path.insert(0, str(S/"search"))
from search_saved import m, c, digest, packed, require, save_or_check, sha, stream_rows
sys.path.insert(0, str(S/"vocabulary"))
import relations

VARIANTS = ("original", "reverse", "subject")
POLICIES = ("raw", "agree", "undirected", "resolve", "geometry_first")
PAIRS = [(v, k) for v in VARIANTS for k in POLICIES] + [("original", "geometry")]


def proposals(nodes):
    inputs = [dict(n,label=m.category(n) or m.norm(n["label"])) for n in nodes]
    geom, why = relations.spatial(inputs)
    return geom, why


def triples(edges):
    return {(e["subject_id"],e["predicate"],e["object_id"]) for e in edges if e["predicate"] in m.ASKED}


def by_child(triplets):
    result = defaultdict(set)
    for a,p,b in triplets:
        result[a,p=="left_of"].add((a,p,b))
    return result


def select(edges, geom, policy):
    if policy == "raw":
        return edges
    vlm, rule = triples(edges), triples(geom)
    candidates, spatial = by_child(vlm), by_child(rule)
    require(all(len(x)==1 for x in spatial.values()), "ambiguous geometry")
    if policy == "geometry":
        keep = rule
    elif policy == "agree":
        keep = rule & vlm
    elif policy == "undirected":
        keep = rule & (vlm | {(b,p,a) for a,p,b in vlm})
    elif policy == "resolve":
        keep = (rule & vlm) | {next(iter(opts)) for opts in candidates.values() if len(opts)==1}
    elif policy == "geometry_first":
        keep = rule | {next(iter(opts)) for k,opts in candidates.items() if len(opts)==1 and k not in spatial}
    else:
        raise ValueError("unknown policy")
    require(all(len(x)==1 for x in by_child(keep).values()), "multiple choices survived")
    return [dict(subject_id=a, predicate=p, object_id=b) for a,p,b in sorted(keep)]


def registration(save=False):
    rows = list(stream_rows(S/"transfer/units.jsonl"))
    photos = {x["id"]:x["sha256"] for x in stream_rows(S/"panel/inputs.jsonl")}
    arms = {x["arm"] for x in rows}
    require(len(arms)==12 and len(photos)==24 and len(set(photos.values()))==24 and len(rows)==288 and
            {(x["arm"],x["id"]) for x in rows}=={(a,i) for a in arms for i in photos} and
            all(photos[x["id"]]==x["image"] for x in rows), "different panel")
    plan = [dict(image=x["id"], condition=x["arm"], sha256=x["image"], variant=v, policy=k)
            for x in rows for v,k in PAIRS]
    require(len(set(PAIRS))==16 and len(plan)==4608,"plan")
    raw = gzip.compress(c.as_tsv(plan),mtime=0)
    save_or_check(HERE/"plan.tsv.gz",raw,save)
    paths = (HERE/"PROTOCOL.md", Path(__file__),Path(m.__file__), Path(relations.__file__),
             S/"transfer/units.jsonl", S/"panel/inputs.jsonl", S/"subject_order/registration.json",
             S/"evaluation/lock.json", S/"search/plan.tsv.gz")
    proof = dict(inputs={p.relative_to(S).as_posix():sha(p) for p in paths},
                 cases=len(plan), methods=len(arms), plan=digest(raw))
    save_or_check(HERE/"design.json",packed(proof)+b"\n",save)
    return plan


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    args = parser.parse_args()
    print("verified",len(registration(args.save)),sha(HERE/"design.json"))
