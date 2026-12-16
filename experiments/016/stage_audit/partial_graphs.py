"""Separate graph availability, malformed nodes and parent assignment using frozen C01 outputs."""
import argparse
from collections import Counter, defaultdict
import gzip
from pathlib import Path
import replay as rp
from replay import HERE, EXP, Source, digest, lines, packed, render, require, s, sha
import scoring
from collect_stage import recipe

POLICIES = ("registered", "valid_calls", "unique_nodes", "single_parent")


def screen(model, scope, data):
    """Quarantine every occurrence of a duplicated ID and never fill a missing label."""
    known = {n["id"] for n in scope}
    ids = Counter(n["id"] for n in data["nodes"])
    blank = {n["id"] for n in data["nodes"] if not n["label"].strip()}
    duplicate = {k for k, v in ids.items() if v != 1}
    other = {n["id"] for n in data["nodes"] if n["kind"] not in s.base.KINDS or n["id"] not in known}
    blocked = blank | duplicate | other
    clean = [n for n in data["nodes"] if n["id"] not in blocked]
    stats = dict(blank=sorted(blank), duplicate=sorted(duplicate), other=sorted(other),
                 emitted=len(data["nodes"]), kept=len(clean))
    return s.base.decode(model,dict(nodes=clean,edges=data["edges"]),scope), stats


def subjects(groups, path):
    idx, *sub = map(int, path.split("."))
    nodes = groups[idx]
    for branch in sub:
        require(branch in (0,1) and len(nodes)>1, "bad child")
        k = (len(nodes)+1)//2
        nodes = nodes[:k] if branch == 0 else nodes[k:]
    return nodes


def one_parent(graph):
    # Decide using only the links whose endpoints survived the merge.
    choices = defaultdict(set)
    for e in graph["edges"]:
        if e["predicate"] in scoring.PREDICATES:
            choices[e["subject_id"]].add((e["predicate"],e["object_id"]))
    safe = [e for e in graph["edges"] if len(choices[e["subject_id"]]) <= 1
            or e["predicate"] not in scoring.PREDICATES]
    return s.accepted_graph(graph["nodes"],safe)


def reconstruct(arc, group, events, pool, batch, photo, stage):
    key = group+"/"+stage+"-merged/"+photo
    saved = arc.evidence(key)[1]
    groups = s.choose_groups(pool,batch)
    require([[n["id"] for n in g] for g in groups] == saved["group_ids"], "wrong primary sets")
    calls, ordinary, clean = [], [[],[]], [[],[]]
    for e in events:
        tid = e["task"]
        method, name, path, image = tid.split("/")
        require((method, name, image) == (group,stage,photo), "unpaired calls")
        primary = subjects(groups,path)
        scope = primary + s.context_for(primary,pool)
        ids = {n["id"] for n in primary}
        req, out, ref, _ = arc.evidence(tid)
        line = "Only these IDs are primary subjects: "+packed(sorted(ids)).decode()+"."
        require(line in req["prompt"], "wrong primary ids")
        status = e["outcome"]
        info = dict(task=tid, mode=group, stage=stage, image=image, attempt=e["attempt"],
                    outcome=status, original=ref, primary=sorted(ids), seconds=e["seconds"],
                    blank=[], duplicate=[], other=[], removed=0, reason=out.get("error"))
        calls.append(info)
        if status not in ("ok","invalid"):
            continue
        checked, flags = screen(arc.cfg["model"],scope,out["data"])
        info.update(**flags,removed=flags["emitted"]-flags["kept"])
        if status == "ok":
            require(not info["removed"] and all(out[k]==v for k,v in checked.items()),"unexpected clean graph")
        else:
            require(info["removed"]>0 and out["error"]=="duplicate id or malformed label",
                    "unexplained rejection "+tid)
        for target in (ordinary,clean) if status == "ok" else (clean,):
            target[0].extend(n for n in checked["nodes"] if n["id"] in ids)
            target[1].extend(v for v in checked["edges"] if v["subject_id"] in ids)
    valid, unique = [s.accepted_graph(*z) for z in (ordinary,clean)]
    require(all(saved[k]==v for k,v in valid.items()),"different stored graph "+key)
    for a in (valid,unique):
        require(len(a["nodes"]) == len({n["id"] for n in a["nodes"]}), "same primary ID twice")
    return calls, dict(valid_calls=valid,unique_nodes=unique,single_parent=one_parent(unique))


def measure(unit, group, graph):
    score = scoring.score(unit,dict(condition=group,nodes=graph["nodes"],edges=graph["edges"],outcome="ok"))
    table = score["breakdown"]["all"]
    metrics = {k:table.get(k,0) for k in ("visible","matched","named","code_exact","parent_visible",
                                           "endpoints_matched","edge_correct","conflicting")}
    metrics.update(nodes=len(graph["nodes"]),edges=len(graph["edges"]),wrong_parent=0,unknown_parent=0,
                   reversed=0,typed_edge=0,wrong_predicate=0)
    matched = {r["prediction"]:r for r in score["details"] if r["prediction"] is not None}
    links = []
    for e in graph["edges"]:
        if e["predicate"] not in scoring.PREDICATES:
            continue
        a,b = matched.get(e["subject_id"]),matched.get(e["object_id"])
        if not a or not b:
            kind = "unknown_parent"
        elif a["parent"] == b["truth_id"]:
            kind = "correct" if e["predicate"] == a["relation"] else "wrong_predicate"
        elif b["parent"] == a["truth_id"]:
            kind = "reversed"
        else:
            kind = "wrong_parent"
        if kind!="correct":
            metrics[kind]+=1
        elif a["edge_correct"] and a["name_correct"] and b["name_correct"]:
            metrics["typed_edge"]+=1
        links.append(dict(**e,status=kind,child=a["truth_id"] if a else None,parent=b["truth_id"] if b else None))
    metrics["storage_edges"] = len(links)
    require(metrics["typed_edge"]<=metrics["edge_correct"]<=metrics["endpoints_matched"], "inconsistent matches")
    return metrics,links


def frame(arc,unit,events):
    row = unit["source"]
    i,m = row["id"], arc.cfg["model"]
    require(arc.sources[i]==row, "different frame")
    calls, views = [], []
    for method in ("r1-global","r1-local","r5-global","r5-local"):
        c = s.condition(m,method)
        pool = arc.evidence(method[:2]+"-pool/"+i)[1]
        earlier = list(pool["incomplete"])
        final = arc.row(c+"/"+i)
        for stage in (("relationships","review") if method.startswith("r1") else ("relationships",)):
            subset = [e for e in events if e["id"]==i and e["task"].startswith(method+"/"+stage+"/")]
            observed, graphs = reconstruct(arc,method,subset,pool["nodes"],arc.cfg["batch"],i,stage)
            calls.extend(observed)
            phase = arc.evidence(method+"/"+stage+"-merged/"+i)[1]
            earlier.extend(phase["incomplete"])
            graphs["registered"] = dict(nodes=[],edges=[]) if earlier else graphs["valid_calls"]
            is_final = stage=="review" or method.startswith("r5")
            if is_final:
                require(final["outcome"]==("incomplete" if earlier else "ok") and
                        all(final[k]==graphs["registered"][k] for k in ("nodes","edges")), "wrong terminal selection")
            for policy in POLICIES:
                graph = graphs[policy]
                metrics, links = measure(unit,c,graph)
                views.append(dict(image=i,mode=method,stage=stage,final=is_final,policy=policy,
                                  original_incomplete=bool(earlier),unresolved=earlier.copy(),metrics=metrics,
                                  nodes=graph["nodes"],links=links,graph=digest(graph)))
    return calls,views

def run(model,save):
    pilot = Source("render-pilot-v1")
    arc = rp.open_staged("render",model,pilot.cfg)
    events = rp.replay(arc)
    calls, views = [], []
    frames, specs = render.catalog()
    for i in arc.sources:
        a,b = frame(arc,render.sample(frames[i],specs[i]),events)
        calls.extend(a)
        views.extend(b)
    expect = {e["task"] for e in events if e["stage"] in ("relationships","review")}
    require({x["task"] for x in calls}==expect and len(calls)==len(expect) and len(views)==144, "coverage drift")
    summary, defects = [], []
    for mode,stage in sorted({(v["mode"],v["stage"]) for v in views}):
        key = dict(mode=mode,stage=stage)
        only = lambda r: (r["mode"],r["stage"])==(mode,stage)
        group = [r for r in calls if only(r)]
        bad = [r for r in group if r["outcome"]=="invalid"]
        defects.append(dict(**key, requests=len(group), outcomes=Counter(r["outcome"] for r in group),
                            only_blank=sum(bool(x["blank"]) and not x["duplicate"] and not x["other"] for x in bad),
                            only_duplicate=sum(bool(x["duplicate"]) and not x["blank"] and not x["other"] for x in bad),
                            both=sum(bool(x["duplicate"] and x["blank"]) for x in bad),
                            seconds=round(sum(r["seconds"] or 0 for r in group),3)))
        for pol in POLICIES:
            chosen = [r for r in views if only(r) and r["policy"]==pol]
            require(len(chosen)==len(arc.sources)==6,"frames missing")
            counts = {k:sum(r["metrics"][k] for r in chosen) for k in chosen[0]["metrics"]}
            summary.append(dict(**key,policy=pol,incomplete=sum(v["original_incomplete"] for v in chosen),**counts))
    arc.check_pin()
    pilot.check_pin()
    data = {"calls.jsonl.gz":gzip.compress(lines(calls),mtime=0),
            "graphs.jsonl.gz":gzip.compress(lines(views),mtime=0),"counts.json":packed(summary)+b"\n"}
    receipt = dict(run=arc.name, inputs=arc.pin, source=digest(events), defects=defects, code=sha(Path(__file__)),
                   recipe=digest(recipe()),files={k:digest(v) for k,v in data.items()})
    data["receipt.json"] = packed(receipt)+b"\n"
    folder = HERE/"reports"/("partial-"+model)
    if save:
        folder.mkdir(exist_ok=True,parents=True)
    for k,v in data.items():
        path = folder/k
        if save and not path.exists():
            with path.open("xb") as fh:
                fh.write(v)
        require(path.read_bytes()==v,"changed computation "+k)
    print(model,len(calls),len(views),sha(folder/"receipt.json"))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model",choices=["Q","G"])
    cli.add_argument("--save",action="store_true")
    args = cli.parse_args()
    run(args.model,args.save)
