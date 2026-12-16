"""Audit C01 split requests, repeated triples, and child-parent visibility at the leaves."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re

import parent_context as pc
from replay import EXP, HERE, Source, digest, lines, packed, read, require, sha


def repeats(out):
    """Inspect fully written triples for repetition only. Never count these as predictions."""
    edges = out.get("data",{}).get("edges")
    if edges is None:
        text = out.get("text","")
        start = re.match(r'^\s*\{\s*"edges"\s*:\s*\[\s*',text)
        if not start:
            return None
        pos = start.end()
        decoder = json.JSONDecoder()
        edges = []
        while pos < len(text) and text[pos]=="{":
            try:
                triple,end = decoder.raw_decode(text,pos)
            except json.JSONDecodeError:
                break
            edges.append(triple)
            delim = re.match(r"\s*,\s*",text[end:])
            if not delim:
                break
            pos = end + delim.end()
    counts = Counter((z["subject_id"],z["predicate"],z["object_id"]) for z in edges)
    return dict(written=len(edges),distinct=len(counts),repeated=len(edges)-len(counts),
                most=counts.most_common(1))


def request(arc,line):
    tid = line["task"]
    req,out,ref,_ = arc.evidence(tid)
    task = arc.tasks[tid]
    status = line["outcome"]
    require(status==task["outcome"] and ref==line["original"] and
            line["attempt"]==task["selected_attempt_id"], "attempt mismatch")
    boxes = req["prompt"].split("Input boxes use xyxy at 0..1. ",1)[1]
    ids = [n["id"] for n in json.JSONDecoder().raw_decode(boxes)[0]]
    require(set(line["primary"])<=set(ids) and len(set(ids))==len(ids), "unknown primary")
    return dict(task=tid, attempt=line["attempt"], original=ref, image=line["image"], mode=line["mode"],
                stage=line["stage"],path=tid.split("/")[2],primary=line["primary"],scope=ids,
                outcome=status,limited=status=="truncated" or bool(status=="ok" and out.get("hit_limit")),
                seconds=line["seconds"],tokens=out.get("usage",{}).get("completion_tokens"),
                cap=req["settings"].get("max_tokens"),edge_counts=repeats(out))


def family(branch, record, max_depth):
    tree = {x["path"]:x for x in branch}
    roots = [k for k in tree if "." not in k]
    require(len(tree)==len(branch) and len(roots)==1, "bad tree")
    root = tree[roots[0]]
    original = record["groups"][int(roots[0])]
    require(set(root["primary"])==set(original["primary"]) and
            root["scope"]==original["primary"]+original["extra"]["registered"], "unexpected root scope")
    leaves, seen = [], set()

    def descend(path):
        node = tree[path]
        seen.add(path)
        if node["limited"] and path.count(".")<max_depth and len(node["primary"])>1:
            a,b = path+".0",path+".1"
            require(a in tree and b in tree, "missing follow-up")
            require(Counter(tree[a]["primary"]+tree[b]["primary"])==Counter(node["primary"]),
                    "nonconserving split")
            descend(a)
            descend(b)
        else:
            leaves.append(node)

    descend(roots[0])
    require(seen==set(tree), "extra follow-up")
    owners = {k:leaf for leaf in leaves for k in leaf["primary"]}
    require(set(owners)==set(root["primary"]), "changed primary IDs")
    pairs = []
    for x in record["pairs"]:
        i,j = x["child_candidate"],x["parent_candidate"]
        if not x["both"] or i not in owners:
            continue
        leaf = owners[i]
        initial = j in root["scope"]
        require(initial==x["shown"]["registered"], "different parent opportunities")
        final = j in leaf["scope"]
        pairs.append(dict(child=x["child"],parent=x["parent"],relation=x["relation"],
                          subject=i,target=j,path=leaf["path"],initial=initial,final=final,
                          usable=final and leaf["outcome"]=="ok" and not leaf["limited"]))
    return dict(root=root["task"],image=root["image"],mode=root["mode"],stage=root["stage"],
                split=len(branch)>1,complete=all(l["outcome"]=="ok" and not l["limited"] for l in leaves),
                leaves=[l["path"] for l in leaves],requests=branch,pairs=pairs)


def summarize(branches):
    answers = []
    for mode,stage in sorted({(x["mode"],x["stage"]) for x in branches}):
        group = [x for x in branches if (x["mode"],x["stage"])==(mode,stage)]
        calls = [c for x in group for c in x["requests"]]
        cut = [c for c in calls if c["outcome"]=="truncated"]
        repeat = [c for c in cut if c["edge_counts"] and c["edge_counts"]["repeated"]>0]
        follow = [c for c in calls if "." in c["path"]]
        pairs = [p for x in group for p in x["pairs"]]
        def seconds(items):
            return round(sum(c["seconds"] for c in items),3)
        answers.append(dict(mode=mode,stage=stage,roots=len(group),requests=len(calls),follow=len(follow),
            outcomes=Counter(c["outcome"] for c in calls),split=sum(x["split"] for x in group),
            recovered=sum(x["split"] and x["complete"] for x in group),
            complete=sum(x["complete"] for x in group),truncated=len(cut),repetition=len(repeat),
            at_cap=sum(c["tokens"] is not None and c["tokens"]==c["cap"] for c in cut),
            seconds=seconds(calls),cut_seconds=seconds(cut),follow_seconds=seconds(follow),
            both=len(pairs),initial=sum(p["initial"] for p in pairs),final=sum(p["final"] for p in pairs),
            gained=sum(not p["initial"] and p["final"] for p in pairs),
            lost=sum(p["initial"] and not p["final"] for p in pairs),
            usable=sum(p["usable"] for p in pairs)))
    return answers


def run(model,save):
    folder = HERE/"reports"
    prep,ctx = folder/("partial-"+model), folder/("context-"+model)
    receipt = read(prep/"receipt.json")
    proof = read(ctx/"proof.json")
    arc = pc.rp.open_staged("render",model,Source("render-pilot-v1").cfg)
    require(arc.pin==receipt["inputs"] and receipt["run"]==proof["run"]==arc.name, "wrong source")
    require(all(sha(EXP/k)==h for k,h in proof["inputs"].items()), "parent audit changed")
    def load(path,expected):
        require(sha(path)==expected, "mismatched data")
        return [json.loads(b) for b in gzip.decompress(path.read_bytes()).splitlines()]
    calls = load(prep/"calls.jsonl.gz",receipt["files"]["calls.jsonl.gz"])
    frames = load(ctx/"groups.jsonl.gz",proof["outputs"]["groups.jsonl.gz"])
    refs = {(r["image"],r["mode"]):r for r in frames}
    trees = defaultdict(list)
    for line in calls:
        x = request(arc,line)
        trees[x["image"],x["mode"],x["stage"],x["path"].split(".")[0]].append(x)
    branches = [family(v,refs[i,m[:2]],arc.cfg["max_depth"]) for (i,m,_,_),v in sorted(trees.items())]
    summary = summarize(branches)
    for row in summary:
        same = [r for r in frames if r["mode"]==row["mode"][:2]]
        require(row["roots"]==sum(len(r["groups"]) for r in same) and
                row["both"]==sum(x["both"] for r in same for x in r["pairs"]), "missing initial request")
    require(len(summary)==6 and sum(r["requests"] for r in summary)==len(calls), "missing stage")
    arc.check_pin()
    outputs = {"families.jsonl.gz":gzip.compress(lines(branches),mtime=0),"summary.json":packed(summary)+b"\n"}
    outputs["receipt.json"] = packed(dict(script=sha(Path(__file__)),source=sha(ctx/"proof.json"),
                                  outputs={k:digest(v) for k,v in outputs.items()}))+b"\n"
    dst=folder/("splits-"+model)
    if save:
        dst.mkdir(exist_ok=True,parents=True)
    for key,b in outputs.items():
        path=dst/key
        if save and not path.exists():
            with path.open("xb") as f:
                f.write(b)
        require(path.read_bytes()==b,"replay mismatch "+key)
    print(model,sha(dst/"receipt.json"))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model",choices=["G","Q"])
    cli.add_argument("--save",action="store_true")
    args=cli.parse_args()
    run(args.model,args.save)
