"""Reassemble paired graphs without the detector, then score against locked development references."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import infer as n
from infer import read, require, packed, digest, sha, save_or_check, RUN, HERE, compact
from direction import reverse
from compare import refs, as_tsv, score
from evaluate_core import Snapshot
from sg_log import stream_rows

REPORTS = HERE/"reports"
FIELDS = ("n ok empty ref named nodes typed box all_edges edges refs_typed both hits reverse other_parent "
          "multiple cyclic where found found3 guide first full needs_review wrong_chain misdirected "
          "lists listed members_ok count_ok list_members list_hits list_ae opaque claims").split()


def child(snapshot, artifacts, t, spec, raw, body):
    tid = t["id"]
    task = snapshot.tasks[tid]
    attempt, = snapshot.history[tid]
    aid = attempt["attempt_id"]
    folder = RUN/"raw"/aid[:2]/aid
    require(task["state"] == "finished" and task["selected_attempt_id"] == aid and
            task["stage"] == t["stage"] and task["unit_id"] == t["unit"] and
            task["condition_id"] == t["model"]+t["stage"] and task["meta"] == n.meta(t) and
            task["input_artifact_ids"] == [t["parent"]] and
            attempt["log_ref"] == folder.relative_to(RUN).as_posix(), "wrong child "+tid)
    paths = set()
    for key in attempt["output_artifact_ids"]:
        art = artifacts[key]
        file = RUN/art["path"]
        require(art["task_id"] == tid and art["attempt_id"] == aid and
                file.parent == folder and art["sha256"] == sha(file), "modified file "+tid)
        paths.add(file.name)
    required = {"input.json", "output.json", "wire.bin", "wire.json", "response.bin"}
    if t["stage"] == "P":
        required.add("crop.jpg")
        require((folder/"crop.jpg").read_bytes() == raw, "changed crop")
    require(paths == required and spec == read(folder/"input.json"), "missing files or changed request")
    obj = read(folder/"output.json")
    require(obj["request_sha256"] == task["request_sha256"] == attempt["request_sha256"] ==
            digest([snapshot.fp, spec]) and obj["outcome"] == task["outcome"] == attempt["outcome"] and
            obj["duration_s"] == attempt["duration_s"], "attempt evidence")
    result = obj["result"]
    info = spec["transport"]
    require((folder/"wire.bin").read_bytes() == body and info["wire_sha256"] == digest(body) and
            result["transport"] == read(folder/"wire.json") == dict(info, sent=digest(body)) and
            result["payload_sha256"] == info["original_sha256"], "wire evidence")
    edges = n.response(RUN, folder, spec, obj)
    order = Counter()
    if edges is not None:
        for edge in json.loads(result["text"])["edges"]:
            order[next(iter(edge), "empty") if isinstance(edge, dict) else "invalid"] += 1
    proof = dict(id=tid, parent=t["attempt"], attempt=aid, folder=attempt["log_ref"], model=t["model"],
                 stage=t["stage"], unit=t["unit"], outcome=obj["outcome"], seconds=obj["duration_s"],
                 order=order, issues=result.get("issues"), response=result["response_sha256"], wire=digest(body),
                 usage=result.get("usage"), error=result.get("error"),
                 generated=digest(result["data"]) if edges is not None else None)
    return edges, proof


def replay(baseline):
    cfg, images, links, graphs, deps, tickets = n.load()
    if not baseline:
        snapshot = Snapshot(RUN)
        attempts = list(stream_rows(RUN/"attempts.jsonl"))
        require(snapshot.config == cfg and snapshot.tasks.keys() == links.keys() and
                len(attempts) == 2*len(tickets) and
                Counter((x["task_id"],x["event"]) for x in attempts) ==
                Counter((k,event) for k in links for event in ("start","end")), "scope or retry")
        starts = {a["task_id"]:a for a in attempts if a["event"]=="start"}
        require(all(a["attempt_id"] == snapshot.tasks[k]["selected_attempt_id"] and
                    a["request_sha256"] == snapshot.tasks[k]["request_sha256"] for k,a in starts.items()),
                "attempt start")
        artifacts = {x["artifact_id"]: x for x in stream_rows(RUN/"artifacts.jsonl")}
    old, new, proofs = {}, {}, []
    for t in tickets:
        k = t["id"]
        actual, spec, raw, body, old[k] = n.material(cfg, images, links[k])
        require(actual == t, "different request "+k)
        if baseline:
            continue
        new[k], proof = child(snapshot, artifacts, t, spec, raw, body)
        parent = n.SOURCE/links[k]["path"]
        prior = read(parent)["result"]
        proof.update(parent_generated=digest(prior["data"]), mapping=t["mapping"],
                     sources=read(parent.with_name("input.json"))["source_scope"],
                     parent_edges=len(old[k]), edges=None if new[k] is None else len(new[k]),
                     changed=old[k] != new[k])
        proofs.append(proof)
    for g in graphs:
        require(n.assemble(g, deps[g["task_id"]], old) == g, "old graph drift")
    return graphs, deps, new, proofs


def direction(row):
    return {(x["id"], kind) for x in row["objects"] for kind in ("hit","reverse") if x.get(kind)}


def repeated(proofs):
    groups = defaultdict(list)
    for t in proofs:
        groups[t["model"],t["wire"]].append(t)
    result = []
    for (model,body),items in groups.items():
        if len(items) == 1:
            continue
        images = {t["unit"] for t in items}
        origins = {tuple(t["sources"]) for t in items}
        require(model=="Q" and len(images)==len(origins)==1 and
                len({t["mapping"] for t in items})==len(items), "mixed input group")
        result.append(dict(model=model,wire=body,image=items[0]["unit"],sources="|".join(items[0]["sources"]),
                           calls=len(items),parent_distinct=len({t["parent_generated"] for t in items}),
                           subject_distinct=len({t["generated"] for t in items if t["outcome"]=="ok"}),
                           failed=sum(t["outcome"]!="ok" for t in items)))
    require(len(groups)==4082 and len(result)==148 and sum(t["calls"] for t in result)==895 and
            all(t["parent_distinct"]==1 for t in result), "different repetition pattern")
    return result


def evaluate(graphs, deps, new, proofs, baseline):
    archive, previous, folder = reverse.load("transfer")
    require(packed(archive) == packed(graphs), "scored panel")
    reference, questions = refs()
    grouped = defaultdict(list)
    for q in questions:
        grouped[q["image"]].append(q)
    totals, items, outputs, scores = defaultdict(Counter), [], [], []
    for graph in graphs:
        unit, condition = graph["id"], graph["condition"]
        before = previous[unit,condition]
        steps = deps[graph["task_id"]]
        variants = {"original":graph, "reverse":reverse.transform(graph,"reverse")[0]}
        if not baseline:
            changed = n.assemble(graph, steps, new)
            variants["subject"] = dict(changed, run_id=RUN.name)
        for variant, g in variants.items():
            row = score(g, reference[unit], grouped[unit])
            if variant != "subject":
                reverse.controls(before, row, variant)
            elif row["status"] != "relation_failed":
                require(graph["nodes"] == g["nodes"] and graph["outcome"] == g["outcome"], "changed nodes")
                for key in ("nodes","typed","box","both","found","found3"):
                    require(row["counts"][key] == before["counts"].get(key,0), "changed assignment "+key)
            supported = direction(row)
            forward = {k for k,p in supported if p == "hit"}
            backward = {k for k,p in supported if p == "reverse"}
            reference_hits = {k for k,p in direction(before) if p == "hit"}
            counts = Counter({k:row["counts"].get(k,0) for k in FIELDS})
            counts.update(bidirectional=len(forward & backward), forward_only=len(forward-backward),
                          reverse_only=len(backward-forward), gain=len(forward-reference_hits),
                          loss=len(reference_hits-forward), relation_failed=int(row["status"]=="relation_failed"),
                          upstream_failed=int(row["status"]=="upstream_failed"))
            require(counts["hits"] == len(forward) and counts["reverse"] == len(backward) and
                    counts["n"] == counts["ok"]+counts["relation_failed"]+counts["upstream_failed"],
                    "direction or state")
            for medium in (row["medium"],"all"):
                totals[medium,condition,variant].update(counts)
            meta = dict(variant=variant, condition=condition, medium=row["medium"], image=unit)
            items.append(dict(**meta, scene=row["scene"], status=row["status"], **counts,
                              gained="|".join(sorted(forward-reference_hits)) or "-",
                              lost="|".join(sorted(reference_hits-forward)) or "-"))
            outputs.append(dict(variant=variant, dependencies=steps, graph=g))
            scores.append(dict(variant=variant, **row))
    rows = [dict(medium=m,condition=k,variant=v,**vals) for (m,k,v),vals in sorted(totals.items())]
    if baseline:
        require(len(items)==576 and not proofs and not new, "unexpected inference in baseline")
        return {}
    require(len(items)==864 and len(proofs)==len(new)==sum(n.EXPECTED.values()), "missing calls")
    files = {"summary.tsv":as_tsv(rows), "images.tsv":as_tsv(items), "graphs.jsonl.gz":compact(outputs),
             "repeated_inputs.tsv":as_tsv(repeated(proofs)),
             "details.jsonl.gz":compact(scores), "calls.jsonl.gz":compact(proofs)}
    receipt = dict(plan=sha(n.CONFIG), code=sha(Path(__file__)), prior=sha(folder/"receipt.json"),
                   repetitions=sha(HERE/"INPUTS.md"),
                   control=sha(Path(reverse.__file__)), outcomes=Counter(t["outcome"] for t in proofs),
                   responses=len(new), graphs=len(items), files={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(receipt)+b"\n"
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--baseline", action="store_true")
    flags.add_argument("--save", action="store_true")
    args = parser.parse_args()
    files = evaluate(*replay(args.baseline), args.baseline)
    for name, blob in files.items():
        save_or_check(REPORTS/name, blob, args.save)
    print("baseline and reversal verified" if args.baseline else digest(files["receipt.json"]))
