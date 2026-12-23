"""Use original proposal labels only for empty strings in otherwise usable rejected records."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import compare as old
from register import op, stages, plan, s, require
from context_error import rejection
from diagnostic_proof import publish_result as publish
from design import BY_ID, TRIALS
import evaluate_response as ev
import recover

POLICIES = ("collapse", "nodes", "labels", "unique")
NAMES = [t.name for t in TRIALS if t.model == "G" or t == TRIALS[0]]


def recover_labels(model, scope, data):
    source = {n["id"]: n for n in scope}
    grouped = defaultdict(list)
    for n in data["nodes"]:
        grouped[n["id"]].append(n)
    control, flags = recover.reform(model, scope, data)
    rescued, patched = {}, []
    for k, group in grouped.items():
        n = group[0]
        if k in flags["contradictory"] or k not in source or n["kind"] not in s.base.KINDS:
            continue
        if not n["label"].strip():
            name = source[k]["label"]
            if not name.strip():
                continue
            rescued[k] = name
            n = dict(n, label=name)
        patched.append(n)
    new = s.base.decode(model, dict(nodes=patched, edges=data["edges"]), scope)
    require(all(n in new["nodes"] for n in control["collapse"]["nodes"]) and
            all(e in new["edges"] for e in control["collapse"]["edges"]), "source loss")
    return control["collapse"], new, rescued


def replay(t, events, mode, image, stage, pool, used):
    lookup = {n["id"]: n for n in pool}
    require(len(lookup) == len(pool), "duplicate pool")
    choices, extra = {}, []

    def load(path, main, aux):
        key = f"{mode}/{stage}/{path}/{image}"
        e = events[key]
        require(e["stage"] == stage and e["id"] == image and key not in used, "unexpected call")
        used.add(key)
        out, limited = op.load_call(t, e, main, aux)
        if e["outcome"] == "invalid":
            raw = op.response(t, e)
            require(raw["error"] == "duplicate id or malformed label", "unexpected issue")
            original, changed, rescued = recover_labels(t.model, [lookup[k] for k in main+aux], raw["data"])
            choices[key] = original, changed
            extra.append(dict(task=key, path=e["source_ref"], attempt=e["attempt"], primary=main,
                              auxiliary=aux, candidates=rescued, original=original, changed=changed))
        elif e["outcome"] == "http_error":
            rejection(t, e)
            require(out is None and not limited, "rejected request must have no graph")
            choices[key] = None, None
        else:
            require(e["outcome"] in ("ok", "truncated"), "unexpected outcome")
            choices[key] = out, out
        return key, out, limited

    _, leaves, base = op.trace_groups(pool, s.choose_groups(pool, 12), t.max_depth, load)
    target = {v["task"]: set(v["primary"]) for v in leaves.values()}
    require(all(z["task"] in target for z in extra), "intermediate invalid")
    original = op.response(t, events[f"{mode}/{stage}-merged/{image}"])
    require(all(original[k] == v for k, v in base.items()), "merged output drift")
    graphs = {}
    for index, policy in enumerate(("collapse", "labels")):
        nodes, edges = [], []
        for key, pair in choices.items():
            out = pair[index]
            if key not in target or not out:
                continue
            nodes.extend(n for n in out["nodes"] if n["id"] in target[key])
            edges.extend(e for e in out["edges"] if e["subject_id"] in target[key])
        require(len(nodes) == len({n["id"] for n in nodes}), "repeated primary")
        graphs[policy] = s.accepted_graph(nodes, edges)
    graphs["nodes"] = s.accepted_graph(graphs["labels"]["nodes"], graphs["collapse"]["edges"])
    graphs["unique"] = recover.unambiguous(graphs["labels"])
    rescued = {k for z in extra for k in z["candidates"] if k in z["primary"]}
    after = {n["id"] for n in graphs["labels"]["nodes"]}
    before = {n["id"] for n in graphs["collapse"]["nodes"]}
    require(after - before == rescued and not before - after, "inconsistent inheritance")
    return graphs, rescued, extra


def triples(graph):
    return {(e["subject_id"], e["predicate"], e["object_id"]) for e in graph["edges"]}


def measure(ref, graph, baseline, rescued, previous):
    scores, mapped = ev.measure(ref, graph)
    recovered = [k for k, v in mapped.items() if v["typed"] in rescued]
    hits = {k for k, v in mapped.items() if v.get("typed_hit")}
    new = triples(graph) - triples(baseline)
    prior = {k for k, v in previous.items() if v.get("typed_hit")}
    scores.update(graphs=1, filled=len(rescued), matched_filled=len(recovered),
                  item_filled=sum(op.GROUPS[ref["nodes"][k]["category"]] == "item" for k in recovered),
                  added=len(new), removed=len(triples(baseline)-triples(graph)),
                  gain=len(hits-prior), loss=len(prior-hits))
    detail = dict(scores=scores, matches=mapped, filled=sorted(rescued), gained=sorted(hits-prior),
                  lost=sorted(prior-hits), added=sorted(new), removed=sorted(triples(baseline)-triples(graph)),
                  graph=s.digest({k: graph[k] for k in ("nodes", "edges")}))
    return detail


def audit(t, save):
    rows, events, upstream = old.source(t, plan()["tasks"][t.name])
    controls = {r["task"]: r for r in rows}
    refs = op.score.references()
    checked, tasks, reports, changes = set(), set(), [], []
    totals = defaultdict(Counter)
    for row in rows:
        mode, image, stage, policy = row["task"].split("/")
        if policy != "collapse":
            continue
        require(stage in stages(mode), "unknown stage")
        pool = op.response(t, events[f"{mode[:2]}-pool/{image}"])["nodes"]
        graphs, rescued, detail = replay(t, events, mode, image, stage, pool, checked)
        changes.extend(detail)
        for label in POLICIES:
            graph = graphs[label]
            rec = measure(refs[image], graph, graphs["collapse"], rescued if label != "collapse" else set(),
                          row["matches"])
            if label == "collapse" or t.model == "Q":
                prior = controls[f"{mode}/{image}/{stage}/" + ("unique" if label == "unique" else "collapse")]
                require(rec["graph"] == prior["graph"] and rec["matches"] == prior["matches"], "control drift")
            task = "/".join((mode, image, stage, label))
            require(task not in tasks, "duplicate task")
            tasks.add(task)
            totals[mode, stage, int(row["final"]), label].update(rec["scores"])
            reports.append(dict(task=task, final=row["final"], **rec))
    require(checked == {k for k, e in events.items() if e["stage"] in ("relationships", "review")},
            "missing verification")
    require(len(reports) == len(totals)*6 == (144 if t.threshold == 20 else 48), "incomplete panel")
    summary = [dict(mode=m, stage=g, final=f, policy=p, **v) for (m, g, f, p), v in totals.items()]
    files = {"summary.tsv": op.tsv(summary), "changes.jsonl.gz": op.score.compressed(changes),
             "details.jsonl.gz": op.score.compressed(reports)}
    proof = dict(trial=t.name, calls=len(checked), parent=upstream, graphs=len(reports),
                 code={p.name: s.sha(p) for p in (Path(__file__), HERE/"PLAN.md", Path(old.__file__),
                                                  Path(ev.__file__), Path(recover.__file__))},
                 hashes={k: s.digest(data) for k, data in files.items()})
    files["proof.json"] = s.packed(proof) + b"\n"
    for k, data in files.items():
        publish(HERE / "reports" / t.name / k, data, save)
    print(t.name, len(reports), len(checked), len(changes), "filled",
          sum(r["filled"] for r in summary if r["policy"] == "labels"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("trial", choices=NAMES)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    audit(BY_ID[args.trial], args.save)
