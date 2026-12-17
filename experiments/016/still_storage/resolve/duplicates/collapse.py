"""Merge only directly overlapping, known same-category detections in one stored graph."""
import argparse
from collections import defaultdict
from itertools import product
import gzip
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from policy import S, m, c, require, sha, save_or_check, digest, packed, registration as previous

OPTIONS = [("none",0,"raw"), *product(("first","last"),(95,90,75,50),("carry","drop"))]


def register(save=False):
    cells = [x for x in previous() if x["policy"]=="raw"]
    plan = [dict(image=r["image"], sha256=r["sha256"], condition=r["condition"], variant=r["variant"],
                 priority=p, threshold=t, links=l) for r in cells for p,t,l in OPTIONS]
    require(len(plan)==14688 and len(cells)==864 and len(set(OPTIONS))==len(OPTIONS)==17, "design")
    data = gzip.compress(c.as_tsv(plan),mtime=0)
    save_or_check(HERE/"plan.tsv.gz",data,save)
    proof = dict(cases=len(plan),plan=digest(data),source=sha(S/"subject_order/reports/receipt.json"),
                 design=sha(HERE.parent/"design.json"),code=sha(Path(__file__)),
                 protocol=sha(HERE/"PROTOCOL.md"))
    save_or_check(HERE/"design.json",packed(proof)+b"\n",save)
    return plan


def aliases(nodes, priority, threshold):
    require(priority in ("first","last") and threshold in (95,90,75,50), "condition")
    selected = defaultdict(list)
    result = {}
    for x in nodes if priority=="first" else reversed(nodes):
        key, name = x["id"], m.category(x)
        require(key not in result,"duplicate source ID")
        matches = [(m.iou(x["bbox"],n["bbox"]),n["id"]) for n in selected[name]] if name else []
        best, dest = max(matches,key=lambda x:x[0],default=(0,None))
        if best < threshold/100:
            dest, best = key, 1.0
            selected[name].append(x)
        result[key] = dict(dest=dest, iou=best, category=name)
    require(all(result[a["dest"]]["dest"] == a["dest"] for a in result.values()), "transitive suppression")
    return result


def project(graph, option):
    p, t, mode = option
    require(option in OPTIONS, "unknown condition")
    if mode=="raw":
        return graph, {}, []
    move = aliases(graph["nodes"],p,t)
    nodes = [n for n in graph["nodes"] if move[n["id"]]["dest"]==n["id"]]
    seen, edges, trace = {}, [], []
    for e in graph["edges"]:
        x, r, y = e["subject_id"], e["predicate"], e["object_id"]
        a, b = move[x]["dest"], move[y]["dest"]
        if mode=="drop" and (x!=a or y!=b):
            trace.append("dropped")
        elif a==b:
            trace.append("self")
        elif (a,r,b) in seen:
            trace.append("duplicate:"+str(seen[a,r,b]))
        else:
            seen[a,r,b] = len(edges)
            trace.append(len(edges))
            edges.append(dict(subject_id=a,predicate=r,object_id=b))
    return dict(graph,nodes=nodes,edges=edges), {k:v for k,v in move.items() if k!=v["dest"]}, trace


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    args = cli.parse_args()
    print(len(register(args.save)), sha(HERE/"design.json"))
