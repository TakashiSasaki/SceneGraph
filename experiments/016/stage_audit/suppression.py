"""Post-hoc CPU test of class-agnostic duplicate removal before grouping and containment."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re

import parent_context as ctx
from replay import EXP,HERE,ROOT,require,read,render,sha,lines,packed,digest,s
from scoring import assignment, iou, norm, LABELS

THRESHOLDS = (None,.90,.75,.50)
METHODS = ("kind","word","voted","geometry")
HOLDERS = set("box bin crate container basket tray case drawer compartment".split())
PILOT = HERE/"reports/render"
BASE = EXP/"render3d_eval/reports/detectors-144-v1"
DST = HERE/"reports/suppression"


def compact(nodes, cutoff):
    """Stable high-score suppression; compare only with survivors. Preserve alias provenance."""
    require(len(nodes)==len({x["id"] for x in nodes}),"duplicate ID")
    if cutoff is None:
        return nodes,{n["id"]:[n] for n in nodes}
    members = {}
    chosen = []
    for n in sorted(nodes,key=lambda v:-v["score"]):
        target = next((p["id"] for p in chosen if iou(p["bbox"],n["bbox"])>=cutoff),None)
        if target is None:
            chosen.append(n)
            members[n["id"]] = [n]
        else:
            members[target].append(n)
    ids = [x["id"] for x in nodes]
    require(Counter(x["id"] for g in members.values() for x in g)==Counter(ids),"missing alias")
    return [n for n in nodes if n["id"] in members],members


def holder(node):
    return node["kind"]=="container" or (node["kind"]=="unknown" and
            bool(HOLDERS.intersection(re.findall(r"[a-z]+",norm(node["label"])))))


def predict(nodes,members,rule):
    if rule=="kind":
        return s.base.geometry(nodes)
    if rule=="word":
        return s.base.geometry([dict(n,kind="container" if holder(n) else "item") for n in nodes])
    require(rule in ("geometry","voted"), "bad rule")
    parents = [n for n in nodes if rule=="geometry" or
               sum(holder(m) for m in members[n["id"]])*2>=len(members[n["id"]])]
    parents.sort(key=lambda n:(ctx.area(n),-n["score"],n["id"]))
    edges = []
    for child in nodes:
        x,y,r,b = child["bbox"]
        a = ctx.area(child)
        for p in parents:
            if ctx.area(p)<1.5*a:
                continue
            x1,y1,r1,b1 = p["bbox"]
            if max(0.,min(r,r1)-max(x,x1))*max(0.,min(b,b1)-max(y,y1))>=.8*a:
                edges.append(dict(subject_id=child["id"],predicate="inside",object_id=p["id"]))
                break
    return edges


def check_edges(edges,match,visible,targets,typed):
    inv = {n["id"]:k for k,n in match.items()}
    status = Counter()
    correct = set()
    trace = []
    require(len({e["subject_id"] for e in edges})==len(edges),"ambiguous parent")
    for e in edges:
        a,b = e["subject_id"],e["object_id"]
        require(a!=b and e["predicate"]=="inside","unexpected link")
        x,y = inv.get(a),inv.get(b)
        if x is None or y is None:
            state = "unmatched"
        elif targets.get(x)==y:
            state = "correct"
            correct.add(x)
        elif visible[x]["parent"]==y:
            state = "other_relation"
        elif visible[y]["parent"]==x:
            state = "reversed"
        else:
            state = "other_parent"
        trace.append([a,b,state])
        status[state]+=1
    ladders = {k for k,p in targets.items() if p in targets}
    status.update(predicted=len(edges),typed_correct=sum(k in typed and targets[k] in typed for k in correct),
                  ladders=len(ladders),two_steps=sum(k in correct and targets[k] in correct for k in ladders))
    return dict(counts=status,edges=trace,correct=sorted(correct))


def inspect(nodes,unit,cutoff):
    kept,clusters = compact(nodes,cutoff)
    visible = {k:v for k,v in unit["objects"].items() if v["pixels"]}
    targets = {k:v["parent"] for k,v in visible.items() if v["relation"]=="inside" and v["parent"] in visible}
    match = assignment(kept,list(visible.values()))
    typed = {k for k,n in match.items() if LABELS.get(norm(n["label"]))==visible[k]["category"]}
    both = {k for k,p in targets.items() if k in match and p in match}
    scopes = {}
    groups = s.choose_groups(kept,12)
    for g in groups:
        ids = {n["id"] for n in g+s.context_for(g,kept)}
        for n in g:
            scopes[n["id"]] = ids
    shown = {k for k in both if match[targets[k]]["id"] in scopes[match[k]["id"]]}
    predictions = {key:check_edges(predict(kept,clusters,key),match,visible,targets,typed) for key in METHODS}
    require(all(set(z["correct"])<=both for z in predictions.values()), "impossible containment")
    counts = dict(proposals=len(kept),groups=len(groups),visible=len(visible),located=len(match),typed=len(typed),
                  inside=len(targets),both=len(both),shown=len(shown))
    return dict(threshold=cutoff,counts=counts,assignments={k:n["id"] for k,n in match.items()},typed=sorted(typed),
                both=sorted(both),shown=sorted(shown),methods=predictions,
                clusters={k:[n["id"] for n in v] for k,v in clusters.items() if len(v)>1})


def cases():
    seal = read(PILOT/"audit.json")
    require(all(sha(PILOT/k)==h for k,h in seal["files"].items()),"C01 input drift")
    require(all(sha(ROOT/k)==h for k,h in seal["code"].items()),"C01 version drift")
    ref = read(BASE/"summary.json")
    require(sha(render.DATA/"plan.json")==ref["plan"],"reference changed")
    frames,specs = render.catalog()
    arcs,cfg = render.open_runs(frames,"all")
    require(cfg==ref["archives"] and len(arcs)==144,"source drift")
    pilot = defaultdict(list)
    for v in map(json.loads,(PILOT/"frames.jsonl").read_bytes().splitlines()):
        pool = v["pools"]["r5-pool"]
        pilot[v["id"]].append(("R5-"+v["model"],pool["nodes"],bool(pool["incomplete"]),v["sha256"]))
    for v in map(json.loads,gzip.decompress((PILOT/"observations.jsonl.gz").read_bytes()).splitlines()):
        if v["condition"]=="R2-single-fixed-low":
            require(v["outcome"]=="ok","missing single-word input")
            pilot[v["id"]].append(("single",v["nodes"],False,v["sha256"]))
    require(len(pilot)==6 and all({c for c,*_ in z}=={"single","R5-Q","R5-G"} and len(z)==3
                                  for z in pilot.values()),"pilot drift")
    for k in sorted(arcs):
        unit = render.sample(frames[k],specs[k])
        require(ref["inputs"][k]==dict(receipt=unit["receipt_sha256"],mask=unit["mask_sha256"],
                image=unit["source"]["sha256"]),"changed reference")
        require((unit["meta"]["clip_id"]=="r22")==(k in pilot),"wrong partition")
        for cond in ("R2-D","R2-low"):
            pred,_ = render.prediction(arcs[k],unit,cond,ref["selected"])
            require(pred and pred["outcome"]=="ok","detector unavailable")
            yield unit,cond,pred["nodes"],False
        for cond,nodes,partial,h in pilot.get(k,[]):
            require(unit["source"]["sha256"]==h,"image mismatch")
            yield unit,cond,nodes,partial


def evaluate(unit,cond,nodes,partial):
    rows = [inspect(nodes,unit,t) for t in THRESHOLDS]
    base = rows[0]
    for r in rows:
        def change(stats,was,now,field):
            a,b = set(was),set(now)
            stats[field+"_lost"] = len(a-b)
            stats[field+"_gained"] = len(b-a)
        for name in ("assignments","typed","both","shown"):
            change(r["counts"],base[name],r[name],name)
        for key in METHODS:
            pred = r["methods"][key]
            change(pred["counts"],base["methods"][key]["correct"],pred["correct"],"correct")
    return dict(meta=unit["meta"],condition=cond,nodes_sha=digest(nodes),partial=partial,results=rows)


def summarize(data):
    totals = defaultdict(Counter)
    for z in data:
        scene = z["meta"]["scene"]
        parts = ("r22",) if z["meta"]["clip_id"]=="r22" else ("other","scene-"+str(scene))
        for r in z["results"]:
            for part in parts:
                for method,pred in r["methods"].items():
                    key = (part,z["condition"],r["threshold"],method)
                    c = totals[key]
                    c.update(frames=1,partial=int(z["partial"]))
                    c.update(r["counts"])
                    c.update(pred["counts"])
    output = []
    for (part,cond,cut,method),c in totals.items():
        require(c["correct"]<=c["both"]<=c["inside"] and c["two_steps"]<=c["ladders"],"broken totals")
        require(c["predicted"]==sum(c[x] for x in ("correct","unmatched","other_parent",
                                                  "reversed","other_relation")),"missing error class")
        if part in ("r22","other"):
            require((c["frames"],c["visible"],c["inside"])==((6,72,44) if part=="r22" else (138,2562,787)),
                    "different cohort")
        output.append(dict(part=part,condition=cond,threshold=cut,method=method,**c))
    return output


def run(save):
    data = [evaluate(*v) for v in cases()]
    require(len(data)==306,"expected 2x144 plus 3x6 sources")
    files = {"details.jsonl.gz":gzip.compress(lines(data),mtime=0),"summary.json":packed(summarize(data))+b"\n"}
    code = (PILOT/"audit.json",BASE/"summary.json",Path(__file__),Path(ctx.__file__))
    files["receipt.json"] = packed(dict(inputs={f.relative_to(EXP).as_posix():sha(f) for f in code},
        outputs={k:digest(v) for k,v in files.items()}))+b"\n"
    if save:
        DST.mkdir(exist_ok=True,parents=True)
    for name,b in files.items():
        p = DST/name
        if save and not p.exists():
            with p.open("xb") as f:
                f.write(b)
        require(p.read_bytes()==b, "changed result "+name)
    print(len(data),sha(DST/"receipt.json"))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    run(cli.parse_args().save)
