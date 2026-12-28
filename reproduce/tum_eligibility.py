"""Which frames can reach each 016 candidate recheck?

Derive only the request route, never the response. Cross-check the finished 288
diagram frames without using their recheck outputs as inputs to the decision.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import json

import generation_limits as gl
from generation_limits import check, td, tsv, unique, write_or_verify
from graph_pairs import REFINE, parents

BASE = td.BASE/"paired"
DIAGRAM = gl.DIAGRAM
GOOD = {"nodes","edges","empty","ok"}
BAD = {"truncated","invalid"}


def route(condition, states):
    """A failed parent differs from a valid parent with zero nodes."""
    needs = parents(condition)
    check(condition in REFINE and needs and all(k in states for k in needs), "missing dependency")
    failed = set()
    for name in needs:
        status, count = states[name]
        check(status in GOOD | BAD and count >= 0 and (status not in BAD or count==0),
              "unknown outcome or failed node leakage")
        if status in BAD:
            failed.add(status)
    if failed:
        reason = "mixed" if len(failed)==2 else next(iter(failed))
        return "upstream_failed", reason, False
    positive = {k for k in needs if states[k][1]}
    if not positive:
        return "no_candidates","empty",False
    # The first available candidate is always kept. Later merges cannot empty the list.
    return "reply","ready",positive=={"R2-D"}


def read_predictions(folder, cond):
    with gzip.open(folder/"predictions.jsonl.gz","rb") as f:
        return unique((r for r in map(json.loads,f) if r["condition"]==cond),"frame_id")


def diagrams():
    inputs = {"R2-D":read_predictions(td.di.BASE/"diagram-series","R2-D")}
    inputs.update({"R1-"+m:read_predictions(DIAGRAM/m,"R1-"+m) for m in "QG"})
    check(all(len(data)==288 for data in inputs.values()), "incomplete diagram records")
    for (frame,), detector in sorted(inputs["R2-D"].items()):
        states = {}
        for name, lookup in inputs.items():
            pred = lookup[frame,]
            check(pred["id"]==detector["id"] and pred["sha256"]==detector["sha256"] and
                  pred["task_id"]==name+"/"+pred["id"], "changing diagram identity")
            states[name] = pred["outcome"],len(pred["nodes"])
        check(states["R2-D"][0]=="ok","unexpected DINO failure")
        yield detector, states, int(0)


def tum(through):
    part = BASE/f"through-{through}"
    frames = gl.read_table(part/"frames.tsv")
    clips = td.indices(through)
    check(Counter(s["clip"] for s in frames)=={c:td.CLIPS[c] for c in clips},"incomplete paired set")
    unique(frames,"frame")
    by = unique(td.rows(part/"calls.tsv.gz"),"attempt")
    detector = read_predictions(td.DETECTOR,"R2-D")
    for row in frames:
        d = detector[row["frame"],]
        check(d["outcome"]=="ok" and d["sha256"]==row["image"] and d["clip_id"]==row["clip"]
              and d["task_id"]==row["dino_task"] and len(d["nodes"])==int(row["D_nodes"]),
              "different DINO record")
        states = {"R2-D":("ok",len(d["nodes"]))}
        for m in ("Q","G"):
            call = by[row[m+"_attempt"],]
            status, nodes = row[m+"_status"],int(row[m+"_nodes"])
            check(call["task"]=="R1-"+m+"/"+d["id"] and call["source"]==d["sha256"]
                  and status==call["status"] and call["outcome"]==("ok" if status in GOOD else status)
                  and call["kept"]==(str(nodes) if status in GOOD else "-"), "wrong graph dependency")
            states["R1-"+m] = status,nodes
        yield d, states, int(row["pilot"])


def classify(through, validate=False):
    historical = through is None
    if validate:
        from replay_recognition import r
        check(set(REFINE)==set(r.REFINE) and all(parents(c)==r.upstream(c) for c in REFINE),
              "experiment changed recheck dependencies")
    out = []
    for d, states, pilot in (diagrams() if historical else tum(through)):
        for condition in REFINE:
            kind, reason, lone = route(condition, states)
            out.append(dict(clip=d["clip_id"],frame=d["frame_id"],image=d["sha256"],pilot=pilot,
                            condition=condition,task=condition+"/"+d["id"],
                            Q=states["R1-Q"][0],G=states["R1-G"][0],
                            Q_nodes=states["R1-Q"][1],G_nodes=states["R1-G"][1],
                            D_nodes=states["R2-D"][1],route=kind,reason=reason,dino_only=int(lone),
                            observed="-"))
    seen = unique(out,"task")
    if historical:
        actual = [t for m in "QG" for t in gl.read_table(DIAGRAM/("verify"+m)/"tasks.tsv")]
        check(len(seen)==len(actual)==288*8 and set(unique(actual,"task"))==set(seen),"different grid")
        for t in actual:
            row = seen[t["task"],]
            check(t["condition"]==row["condition"] and t["kind"]==row["route"],"route mismatch "+t["task"])
            row["observed"] = t["kind"]
    return out


def aggregate(rows):
    group = defaultdict(list)
    for r in rows:
        for scope in ("all",r["clip"]):
            group[scope,r["condition"]].append(r)
    for (scope,method),batch in sorted(group.items()):
        count = Counter(r["reason"] for r in batch)
        blocked = count["truncated"]+count["invalid"]+count["mixed"]
        check(len(batch)==count["ready"]+count["empty"]+blocked,"unaccounted frame")
        yield dict(clip=scope,condition=method,frames=len(batch),eligible=count["ready"],
                   no_candidates=count["empty"],upstream_failed=blocked,cut_only=count["truncated"],
                   invalid_only=count["invalid"],mixed=count["mixed"],
                   dino_only=sum(r["dino_only"] for r in batch),
                   checked=sum(r["observed"]!="-" for r in batch))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_mutually_exclusive_group(required=True)
    sub.add_argument("--diagram",action="store_true",help="compare predicted routes with the 2,304 recorded outcomes")
    sub.add_argument("--through",type=int,choices=range(1,7),help="TUM, using only priors in paired/through-N")
    p.add_argument("--write",action="store_true")
    p.add_argument("--validate",action="store_true",help="also check the original upstream map")
    args = p.parse_args()
    data = classify(args.through,args.validate)
    where = BASE/("diagram-check" if args.diagram else f"through-{args.through}")
    tabs = {"eligibility.tsv":tsv(list(aggregate(data))), "routes.tsv.gz":tsv(data)}
    write_or_verify(where,tabs,args.write)
    print(len(data),"routes",dict(Counter(r["route"] for r in data)))


if __name__ == "__main__":
    main()
