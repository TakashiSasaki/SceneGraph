"""Exploratory use of unambiguous field names, with and without single-node rejection."""
from collections import Counter
from copy import deepcopy
import argparse
import json
from fence import unwrap
from replay import HERE, EXP, RUN, LOCK, check, core, read, packed, digest, sha, alias, parse, vision
from sg_log import stream_rows


def adapt(data):
    # Paired identifiers are kept in their original order. Never infer a missing label or ID.
    d = alias(deepcopy(data), "both")
    if not isinstance(d,dict) or not isinstance(d.get("edges"),list) or not isinstance(d.get("nodes"),list):
        return d
    for e in d["edges"]:
        if not isinstance(e,dict):
            continue
        if {"source","target"}<=e.keys() and not {"subject_id","object_id","from","to"}.intersection(e):
            e.update(subject_id=e["source"],object_id=e["target"])
        if "pred" in e and "predicate" not in e:
            e["predicate"] = e["pred"]
    return d


def partial(model, data):
    if not isinstance(data,dict) or not isinstance(data.get("nodes"),list) or len(data["nodes"])>12:
        return data, []
    counts = Counter(n["id"] for n in data["nodes"] if isinstance(n,dict) and isinstance(n.get("id"),str))
    keep, omitted = [], []
    for pos,n in enumerate(data["nodes"]):
        try:
            if not isinstance(n,dict) or not isinstance(n.get("id"),str) or counts[n["id"]]!=1:
                raise ValueError("missing or duplicate id")
            vision.normalize(model,dict(nodes=[n],edges=[]),True)
        except (KeyError, ValueError, TypeError, IndexError, AttributeError) as ex:
            omitted.append((pos,str(ex)))
        else:
            keep.append(n)
    return dict(data,nodes=keep), omitted


def generate(m):
    evidence = HERE/m/"unwrapped.jsonl"
    receipt = read(HERE/m/"unwrapped.json")
    check(receipt["cases"] == sha(evidence) and receipt["code"] == sha(HERE/"fence.py"), "different first replay")
    gt_path = EXP/"dataset/evaluation/dev40-annotations.jsonl"
    ref = read(LOCK.parent/"dev40-v1.json")
    check(ref["annotation_sha256"]==sha(gt_path) and sha(core.ALIASES)==ref["aliases_sha256"], "labels changed")
    gt = {x["id"]:x for x in stream_rows(gt_path)}
    cases = []
    for row in stream_rows(evidence):
        if row["no"]!=1:
            continue
        out = read(RUN/row["path"]/"output.json")
        raw = out["result"]["text"]
        check(digest(raw.encode())==row["raw_text_sha256"],"wrong raw output")
        record = dict(id=row["id"],attempt=row["attempt"])
        try:
            content = adapt(json.loads(unwrap(raw)))
        except ValueError:
            content = None
        for mode in ("aliases", "partial"):
            data, removed = partial(m,content) if mode=="partial" else (content,[])
            parsed = parse(m, json.dumps(data), "strict", out["outcome"])
            nodes, edges = parsed["nodes"], parsed["edges"]
            g = gt[row["id"]]
            d = core.detect(g,nodes)
            hits, rev, _, _ = core.match(g,d,edges)
            record[mode] = dict(parsed=parsed, removed=removed, counts=dict(
                with_nodes=int(bool(nodes)), discarded=len(removed), boxes=len(nodes),
                endpoint_matches=d["endpoints"], both=int(d["both"]), edges=len(edges),
                hits=int(bool(hits)), reverse=int(bool(rev)), rejected_edges=len(parsed["issues"]),
                affected=int(bool(removed)), invalid=int(parsed["status"]!="ok")))
        cases.append(record)
    check(len(cases)==len(gt)==len({x["id"] for x in cases})==40, "wrong set")
    summary = {}
    for mode in ("aliases","partial"):
        totals = Counter()
        for x in cases:
            totals.update(x[mode]["counts"])
        summary[mode] = totals
    data = b"".join(packed(r)+b"\n" for r in cases)
    return dict(counts=summary, code=sha(__file__), source=sha(evidence), cases=digest(data)),data


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save",action="store_true")
    save = cli.parse_args().save
    for m in "QG":
        result, details = generate(m)
        for file,blob in [("partial.json",packed(result)+b"\n"),("partial.jsonl",details)]:
            path = HERE/m/file
            if save and not path.exists():
                with path.open("xb") as f:
                    f.write(blob)
            check(path.read_bytes()==blob,"changed outcomes")
        print(m,result["counts"],digest(result))
