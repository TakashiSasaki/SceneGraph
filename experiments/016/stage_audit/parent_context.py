"""Audit which visible child/parent pairs can be selected under the fixed 12+3 C01 request."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import gzip
import json
import re

import replay as rp
from replay import HERE, EXP, Source, digest, lines, packed, read, render, require, s, sha
import scoring

POLICIES = ("base12","registered","any_near","label_near","largest","cover")
HOLDERS = frozenset("box drawer compartment container bin tray basket cabinet room table desk crate shelf rack case".split())


def area(n):
    a,b,c,d = n["bbox"]
    return (c-a)*(d-b)


def covers(n,x):
    a,b,c,d = n["bbox"]
    u,v = s.center(x)
    return area(n)>area(x) and a<=u<=c and b<=v<=d


def parent_hint(n):
    return (n["kind"] in ("area","furniture","container") or
            bool(HOLDERS.intersection(re.findall(r"[a-z]+",n["label"].casefold()))))


def alternate(group,pool):
    own = {n["id"] for n in group}
    extra = [n for n in pool if n["id"] not in own]
    def near(rows):
        return s.context_for(group,[dict(n,kind="container") for n in rows])
    largest = sorted(extra,key=lambda n:(-area(n),n["id"]))[:3]
    # Reward coverage of different, smaller primaries. No class, image IDs, or truth in the ordering.
    evidence = {n["id"]:{x["id"] for x in group if covers(n,x)} for n in extra}
    picked,seen = [],set()
    rest = extra.copy()
    for _ in range(min(3,len(rest))):
        parent = min(rest, key=lambda n:(-len(evidence[n["id"]]-seen),-len(evidence[n["id"]]),
                                         -int(parent_hint(n)),area(n),n["id"]))
        picked.append(parent)
        rest.remove(parent)
        seen.update(evidence[parent["id"]])
    options = dict(base12=[], registered=s.context_for(group,pool), any_near=near(extra),
                   label_near=near([n for n in extra if parent_hint(n)]), largest=largest,cover=picked)
    ids = {k:[n["id"] for n in v] for k,v in options.items()}
    require(all(len(v)==len(set(v))<=3 and not own.intersection(v) for v in ids.values()), "bad context")
    return ids


def opportunity(nodes, choices, sample):
    truth = {k:v for k,v in sample["objects"].items() if v["pixels"]}
    assignment = scoring.assignment(nodes, list(truth.values()))
    candidates = {k:{n["id"] for n in nodes if scoring.iou(n["bbox"],g["bbox"]) >= .5}
                  for k,g in truth.items()}
    owners = {n:row for row in choices for n in row["primary"]}
    require(len(owners)==len(nodes)==sum(len(r["primary"]) for r in choices),"overlapping groups")
    pairs = []
    budgets = defaultdict(Counter)
    for k,g in truth.items():
        parent = g["parent"]
        if parent not in truth:
            continue
        child_key = assignment.get(k,{}).get("id")
        parent_key = assignment.get(parent,{}).get("id")
        present = bool(child_key and parent_key)
        a,b = candidates[k],candidates[parent]
        overlap = any(i!=j for i in a for j in b)
        matched, possible = {}, {}
        for policy in POLICIES:
            def shares(i,j):
                return i!=j and (j in owners[i]["primary"] or j in owners[i]["extra"][policy])
            matched[policy] = bool(present and shares(child_key,parent_key))
            possible[policy] = any(shares(i,j) for i in a for j in b)
            require(not matched[policy] or possible[policy], "unwitnessed pair")
        if present and not matched["base12"]:
            budgets[owners[child_key]["group"]][parent_key]+=1
        pairs.append(dict(child=k,parent=parent,relation=g["relation"],child_candidate=child_key,
                          parent_candidate=parent_key, both=present,any_both=overlap,shown=matched,
                          possible=possible,child_ids=sorted(a),parent_ids=sorted(b)))
    ceiling = sum(x["shown"]["base12"] for x in pairs)+sum(
        sum(v for k,v in count.most_common(3)) for count in budgets.values())
    require(ceiling<=sum(x["both"] for x in pairs) and
            all(sum(x["shown"][p] for x in pairs)<=ceiling for p in POLICIES),"invalid capacity")
    return pairs,ceiling


def measure(arc,unit,mode):
    ident = unit["meta"]["id"]
    require(arc.sources[ident] == unit["source"], "wrong frame")
    pool = arc.evidence(mode+"-pool/"+ident)[1]
    nodes = pool["nodes"]
    groups = s.choose_groups(nodes,arc.cfg["batch"])
    choices = []
    for i,group in enumerate(groups):
        primary = [n["id"] for n in group]
        extra = alternate(group,nodes)
        scope = primary+extra["registered"]
        traces = {}
        for view in ("global","local"):
            tid = f"{mode}-{view}/relationships/{i}/{ident}"
            req,_,ref,_ = arc.evidence(tid)
            raw = req["prompt"].split("Input boxes use xyxy at 0..1. ",1)[1]
            shown,_ = json.JSONDecoder().raw_decode(raw)
            require([n["id"] for n in shown] == scope and
                    "Only these IDs are primary subjects: "+packed(sorted(primary)).decode()+"." in raw,
                    "different subject/context "+tid)
            traces[view] = dict(task=tid,original=ref,attempt=arc.tasks[tid]["selected_attempt_id"],
                                outcome=arc.tasks[tid]["outcome"])
        choices.append(dict(group=i, primary=primary,extra=extra,trace=traces))
    pairs,ceiling = opportunity(nodes,choices,unit)
    return dict(image=ident,mode=mode,incomplete=bool(pool["incomplete"]),nodes=len(nodes),
                kinds=Counter(n["kind"] for n in nodes),groups=choices,pairs=pairs,ceiling=ceiling)


def summary(items):
    rows = []
    for mode in ("r1","r5"):
        frames = [r for r in items if r["mode"]==mode]
        gs = [g for r in frames for g in r["groups"]]
        pairs = [x for r in frames for x in r["pairs"]]
        require(len(frames)==6 and len(pairs)==66, "different cohort")
        for policy in POLICIES:
            rows.append(dict(mode=mode,policy=policy,groups=len(gs),extra=sum(len(g["extra"][policy]) for g in gs),
                both=sum(x["both"] for x in pairs),shown=sum(x["shown"][policy] for x in pairs),
                gained=sum(x["shown"][policy] and not x["shown"]["registered"] for x in pairs),
                lost=sum(x["shown"]["registered"] and not x["shown"][policy] for x in pairs),
                ceiling=sum(r["ceiling"] for r in frames),any_both=sum(x["any_both"] for x in pairs),
                any_shown=sum(x["possible"][policy] for x in pairs)))
    return rows


def run(model, save):
    pilot = Source("render-pilot-v1")
    arc = rp.open_staged("render",model,pilot.cfg)
    pin = HERE/"reports"/("partial-"+model)/"receipt.json"
    require(read(pin)["inputs"] == arc.pin, "different request logs")
    frames,specs = render.catalog()
    results = []
    for i in arc.sources:
        unit = render.sample(frames[i],specs[i])
        results.extend(measure(arc,unit,k) for k in ("r1","r5"))
    arc.check_pin()
    data={"groups.jsonl.gz":gzip.compress(lines(results),mtime=0),"summary.json":packed(summary(results))+b"\n"}
    source=[Path(__file__),EXP/"render3d_eval/scoring.py",pin,EXP/"staged.py",Path(rp.__file__)]
    data["proof.json"] = packed(dict(run=arc.name,inputs={p.relative_to(EXP).as_posix():sha(p) for p in source},
                                      outputs={k:digest(v) for k,v in data.items()}))+b"\n"
    folder = HERE/"reports"/("context-"+model)
    if save:
        folder.mkdir(exist_ok=True,parents=True)
    for k,body in data.items():
        target=folder/k
        if save and not target.exists():
            with target.open("xb") as f:
                f.write(body)
        require(target.read_bytes()==body,"different result "+k)
    print(model,sha(folder/"proof.json"))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model",choices=["Q","G"])
    cli.add_argument("--save",action="store_true")
    args=cli.parse_args()
    run(args.model,args.save)
