"""Trace C02 R5 names from the VLM vocabulary to the actual DINO queries and chosen boxes."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

from overlap import HERE, FRAME_IDS, TRIALS, s, score, grid_pairs, opportunity, m, require, tsv


def word_kind(name):
    return m.category({"label":name})


def includes(word, category):
    # Extra context only. A compound does not gain a typed match by this test.
    phrase = m.norm(word)
    return any(re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", phrase)
               for w, cls in m.ALIASES.items() if cls == category)


def explain(queried, successful, near, typed):
    require(not typed or near, "typed without candidate")
    require(not near or successful, "candidate without successful query")
    require(not successful or queried, "success without query")
    if typed:
        return "matched"
    if near:
        return "not_matched"
    if successful:
        return "no_candidate"
    if queried:
        return "failed"
    return "not_asked"


def call_map(parent, child, active, original, key):
    vocab_id = "r5-words/" + key
    vocab = opportunity.response(parent, original[vocab_id])
    names = vocab["names"]
    require(len(names) == len(set(names)), "vocabulary duplicate")
    if child.threshold == 20:
        calls = {tid:e for tid,e in original.items() if e["stage"] == "grounding" and e["id"] == key}
    else:
        source = opportunity.response(child, active["proposed/" + key])
        require(source["run"] == parent.name and source["threshold"] == .3 and
                source["operator"] == "threshold_projection" and vocab_id in source["requests"], "different source")
        calls = {}
        for tid, entry in source["requests"].items():
            e = original[tid]
            require((e["source_ref"], e["attempt"], e["request"], e["id"]) ==
                    (entry["path"], entry["selected"], entry["request"], key), "unlinked projection")
            if tid != vocab_id:
                calls[tid] = e
    for j, name in enumerate(names):
        for i, rect in enumerate(vocab["rects"]):
            e = calls[f"dino/{i}/{j}/{key}"]
            require(e["rect"] == rect and e["query"] == name + ".", "lost initial request")
    require(all(e["stage"] == "grounding" and e["query"][-1:] == "." for e in calls.values())
            and {e["query"][:-1] for e in calls.values()} == set(names), "unexpected query")
    return names, calls, len(vocab["incomplete"]), original[vocab_id]["source_ref"]


def verify_choice(parent, n, calls):
    event = calls[n["origin"]]
    require(event["query"] == n["label"] + "." and event["outcome"] == "ok", "origin drift")
    raw = opportunity.response(parent, event)
    row, = [r for r in raw["rows"] if r["index"] == n["raw_index"]]
    require(raw["query"] == event["query"] and row["score"] == n["score"] and
            n["decoded"] == row["decoded"], "wrong score or decoded label")
    return dict(origin=n["origin"], query=event["query"], row=n["raw_index"], file=event["source_ref"],
                score=n["score"], decoded=n["decoded"], candidate=n["id"])


def inspect(case, parent, child, active, original):
    key = case["image"]
    names, calls, missing, vocab = call_map(parent, child, active, original, key)
    pool = active["r5-pool/" + key]
    require(case["evidence"] == pool["source_ref"] and case["sha256"] == pool["files"]["output.json"],
            "changed pool")
    nodes = opportunity.response(child, pool)["nodes"]
    by_id = {n["id"]:n for n in nodes}
    require(len(by_id) == len(nodes) == case["nodes"] and
            all(calls[n["origin"]]["query"] == n["label"] + "." for n in nodes), "unlinked ID")
    requests = defaultdict(list)
    for e in calls.values():
        requests[word_kind(e["query"][:-1])].append(e)
    items = []
    for o in case["objects"]:
        if o["group"] != "item":
            continue
        check = o["checks"]["0.50"]
        choices = {}
        for stage in ("position", "typed"):
            chosen = check[stage]
            if chosen:
                n = by_id[chosen["id"]]
                require(chosen["label"] == n["label"] and chosen["bbox"] == n["bbox"], "changed match")
                choices[stage] = verify_choice(parent, n, calls)
        cls = o["category"]
        same = requests[cls]
        success = sum(e["outcome"] == "ok" for e in same)
        has = bool(check["nearest_same"])
        require(has == any(word_kind(n["label"]) == cls for n in nodes), "candidate count")
        reason = explain(bool(same), success > 0, has, bool(check["typed"]))
        items.append(dict(id=o["id"], category=cls, reason=reason, choices=choices,
                          requests=len(same), successful=success, terms=[w for w in names if word_kind(w)==cls],
                          partial=[w for w in names if word_kind(w)!=cls and includes(w,cls)]))
    return dict(**child.parameters(), parent=parent.name, image=key, vocab=vocab, names=names,
                missing=missing, calls=len(calls), pool=pool["source_ref"], items=items)


def summary(batch):
    require([x["image"] for x in batch]==FRAME_IDS, "frame order")
    objects = [o for x in batch for o in x["items"]]
    require(len(objects)==20, "different contents")
    c = Counter(o["reason"] for o in objects)
    p = [o["choices"]["position"] for o in objects if "position" in o["choices"]]
    return dict(run=batch[0]["run_id"], words=sum(len(x["names"]) for x in batch),
                unfinished=sum(bool(x["missing"]) for x in batch), calls=sum(x["calls"] for x in batch),
                asked=sum(bool(o["requests"]) for o in objects), not_asked=c["not_asked"],
                partial_only=sum(bool(o["partial"]) and not o["requests"] for o in objects),
                failed=c["failed"], no_candidate=c["no_candidate"], not_matched=c["not_matched"], matched=c["matched"],
                positions=len(p), empty=sum(not z["decoded"]["0.25"] for z in p))


def read_events(t):
    path = score.REPORTS / t.name
    f = path / "events.jsonl.gz"
    receipt = s.read(path / "receipt.json")
    require(receipt["hashes"][f.name]==s.sha(f), "modified source")
    events = {e["task"]:e for e in grid_pairs.decode(f.read_bytes())}
    require(len(events)==receipt["tasks"], "missing requests")
    return events


def run(n, save):
    path = HERE / "reports" / f"{n:02d}"
    base = s.read(path/"proof.json")
    require(all(s.sha(path/k)==h for k,h in base["hashes"].items()), "modified cases")
    cases = grid_pairs.decode((path/"cases.jsonl.gz").read_bytes())
    indexes = {(x["run_id"],x["image"]):x for x in cases if x["mode"]=="r5"}
    require(len(indexes)==n*12, "unexpected panel")
    profiles = score.register()
    table, details = [], []
    for idx in range(0,n*2,2):
        parent = TRIALS[idx]
        original = read_events(parent)
        for t in TRIALS[idx:idx+2]:
            _, stamp = grid_pairs.verified(t, profiles[t.name])
            require(base["inputs"][t.name]["trial"] == stamp, "checkpoint changed")
            active = original if t == parent else read_events(t)
            batch = [inspect(indexes[t.name,key],parent,t,active,original) for key in FRAME_IDS]
            table.append(summary(batch))
            details.extend(batch)
    files = {"items.jsonl.gz":score.compressed(details),"table.tsv":tsv(table)}
    proof = dict(source=s.sha(path/"proof.json"), code=s.sha(Path(__file__)),
                 plan=s.sha(HERE/"QUERIES.md"), hashes={k:s.digest(v) for k,v in files.items()})
    files["receipt.json"]=s.packed(proof)+b"\n"
    for file, data in files.items():
        score.publish(path/"queries"/file,data,save)
    print(n,len(details),sum(len(x["items"]) for x in details),s.digest(proof))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("blocks", type=int, choices=(9,12))
    cli.add_argument("--save",action="store_true")
    args = cli.parse_args()
    run(args.blocks,args.save)
