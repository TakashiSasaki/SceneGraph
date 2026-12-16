"""Compare same-count 12-subject layouts on frozen candidate IDs. No model is called."""
from collections import Counter
from pathlib import Path
import argparse
import gzip
import json

import numpy as np

import parent_context as pc
from replay import EXP, HERE, Source, digest, lines, packed, read, require, s, sha

BATCH = 12
ORDERS = ("top", "left", "input", "split", "layers")
HINTS = ("none", "registered", "enclose")


def layout(nodes, order):
    """Keep all IDs. Only the last group can be short, even after recursive splits."""
    def chop(seq):
        return [seq[i:i+BATCH] for i in range(0, len(seq), BATCH)]

    def split(seq):
        if len(seq) <= BATCH:
            return seq
        centers = [s.center(n) for n in seq]
        axis = max((0, 1), key=lambda i: max(c[i] for c in centers) - min(c[i] for c in centers))
        ranked = sorted(seq, key=lambda n: (s.center(n)[axis], s.center(n)[1-axis], n["id"]))
        left = ((len(seq)+BATCH-1)//BATCH//2)*BATCH
        return split(ranked[:left]) + split(ranked[left:])

    if order == "top":
        return s.choose_groups(nodes, BATCH)
    if order == "left":
        return chop(sorted(nodes, key=lambda n: (*s.center(n), n["id"])))
    if order == "input":
        return chop(nodes)
    if order == "split":
        return chop(split(nodes))
    require(order == "layers", "unknown ordering")
    # Preserve later near-duplicates in the next pass, without deleting or relabelling IDs.
    primary, repeated = [], []
    for n in sorted(nodes, key=lambda n: -n.get("score", 0.0)):
        duplicate = any(pc.scoring.iou(n["bbox"], p["bbox"]) >= .75 for p in primary)
        (repeated if duplicate else primary).append(n)
    return chop(split(primary) + split(repeated))


def enclose(nodes, group):
    """Rank parents by coverage of tight, larger boxes, then suppress similar supplemental IDs."""
    own = {n["id"] for n in group}
    options = [n for n in nodes if n["id"] not in own]
    if not options:
        return []
    p = np.asarray([n["bbox"] for n in options], dtype=float)
    c = np.asarray([n["bbox"] for n in group], dtype=float)
    def area(a):
        return (a[:, 2]-a[:, 0])*(a[:, 3]-a[:, 1])
    ratio = area(c)[None, :] / area(p)[:, None]
    lengths = np.minimum(p[:, None, 2:], c[:, 2:]) - np.maximum(p[:, None, :2], c[:, :2])
    frac = np.prod(np.maximum(0., lengths), axis=2) / area(c)[None, :]
    # Each child votes for a larger parent with >=80% containment and <=2/3 relative area.
    vote = np.where((frac >= .80) & (ratio <= 2/3), frac * np.sqrt(ratio), 0.)
    selected = []
    used = np.zeros(len(group))
    for _ in range(3):
        gain = np.maximum(vote - used, 0.).sum(axis=1)
        if gain.max() <= 0:
            break
        i = min(np.flatnonzero(gain == gain.max()), key=lambda i: (-options[i].get("score", 0.), options[i]["id"]))
        picked = options[i]
        selected.append(picked["id"])
        used = np.maximum(used, vote[i])
        for j in np.flatnonzero(gain > 0):
            if pc.scoring.iou(picked["bbox"], options[j]["bbox"]) >= .75:
                vote[j] = 0.
    return selected


def group_ids(nodes, order):
    result = []
    for group in layout(nodes, order):
        ids = [n["id"] for n in group]
        extra = dict(none=[], registered=[n["id"] for n in s.context_for(group, nodes)],
                     enclose=enclose(nodes, group))
        require(all(len(v)==len(set(v))<=3 and set(v).isdisjoint(ids) for v in extra.values()),
                "invalid supplemental candidates")
        result.append(dict(primary=ids, extra=extra))
    counted = Counter(x for row in result for x in row["primary"])
    require(len(counted)==len(nodes) and counted==Counter(n["id"] for n in nodes)
            and len(result)==(len(nodes)+BATCH-1)//BATCH, "subjects lost, duplicated or over budget")
    return result


def score(groups, pairs, hint):
    scopes = {}
    for g in groups:
        offered = set(g["primary"] + g["extra"][hint])
        for child in g["primary"]:
            scopes[child] = offered - {child}
    fixed, flexible = [], []
    for i, x in enumerate(pairs):
        if x["both"] and x["parent_candidate"] in scopes[x["child_candidate"]]:
            fixed.append(i)
        if any(scopes[child].intersection(x["parent_ids"]) for child in x["child_ids"]):
            flexible.append(i)
    require(set(fixed)<=set(flexible), "missing candidate")
    return dict(extra=sum(len(g["extra"][hint]) for g in groups), fixed=fixed, flexible=flexible)


def analyze(nodes, record):
    pairs = record["pairs"]
    registered = record["groups"]
    require(len(nodes)==record["nodes"], "mismatched candidate count")
    rows = []
    for order in ORDERS:
        gs = group_ids(nodes, order)
        if order == "top":
            require([g["primary"] for g in gs]==[g["primary"] for g in registered] and
                    [g["extra"]["registered"] for g in gs]==[g["extra"]["registered"] for g in registered],
                    "request grouping changed")
        stats = {hint:score(gs,pairs,hint) for hint in HINTS}
        if order == "top":
            for name, field in (("registered","registered"), ("none","base12")):
                for k, p in (("fixed","shown"), ("flexible","possible")):
                    require(stats[name][k]==[i for i, x in enumerate(pairs) if x[p][field]], "baseline changed")
        rows.append(dict(image=record["image"], mode=record["mode"], order=order, groups=gs, stats=stats))
    return rows


def summary(records, rows):
    out = []
    for mode in ("r1","r5"):
        ref = {r["image"]:r["pairs"] for r in records if r["mode"]==mode}
        require(len(ref)==6 and sum(map(len,ref.values()))==66, "wrong cohort")
        for order in ORDERS:
            units = [r for r in rows if (r["mode"],r["order"])==(mode,order)]
            require(Counter(u["image"] for u in units)==Counter(ref.keys()), "missing view")
            for hint in HINTS:
                totals = Counter()
                for u in units:
                    v = u["stats"][hint]
                    totals.update(groups=len(u["groups"]), extra=v["extra"])
                    for i, x in enumerate(ref[u["image"]]):
                        found = i in v["fixed"]
                        was = x["shown"]["registered"]
                        flex = i in v["flexible"]
                        totals.update(fixed=found, gained=found and not was, lost=was and not found, flexible=flex)
                        totals[x["relation"]] += int(found)
                        totals["possible_"+x["relation"]] += int(flex)
                out.append(dict(mode=mode, order=order, hint=hint, **totals))
    return out


def run(model, save):
    root = HERE/"reports"/("context-"+model)
    proof = read(root/"proof.json")
    for rel, h in proof["inputs"].items():
        require(sha(EXP/rel)==h, "changed context input "+rel)
    for rel, h in proof["outputs"].items():
        require(sha(root/rel)==h, "changed context output "+rel)
    arc = pc.rp.open_staged("render",model,Source("render-pilot-v1").cfg)
    pin = read(HERE/"reports"/("partial-"+model)/"receipt.json")
    require(arc.name==proof["run"] and pin["inputs"]==arc.pin and arc.cfg["batch"]==BATCH, "wrong run")
    records = [json.loads(l) for l in gzip.decompress((root/"groups.jsonl.gz").read_bytes()).splitlines()]
    rows = []
    for rec in records:
        nodes = arc.evidence(rec["mode"]+"-pool/"+rec["image"])[1]["nodes"]
        rows.extend(analyze(nodes, rec))
    arc.check_pin()
    data = {"layout.jsonl.gz":gzip.compress(lines(rows), mtime=0), "summary.json":packed(summary(records,rows))+b"\n"}
    data["receipt.json"] = packed(dict(script=sha(Path(__file__)), source=sha(root/"proof.json"),
        outputs={k:digest(v) for k,v in data.items()}))+b"\n"
    dst = HERE/"reports"/("layout-"+model)
    if save:
        dst.mkdir(exist_ok=True, parents=True)
    for name, body in data.items():
        p = dst/name
        if save and not p.exists():
            with p.open("xb") as f:
                f.write(body)
        require(p.read_bytes()==body, "result changed "+name)
    print(model, sha(dst/"receipt.json"))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model",choices=["G","Q"])
    cli.add_argument("--save",action="store_true")
    args = cli.parse_args()
    run(args.model,args.save)
