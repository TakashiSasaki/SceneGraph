"""As-of catalog queries on the existing 150 crop votes. No evaluation input."""
import argparse
from collections import defaultdict
import gzip
import hashlib
from itertools import pairwise
import json
import os
from pathlib import Path
import sys

for thread_var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[thread_var] = "1"
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "reports"
EXP = HERE.parent
sys.path.insert(0, str(EXP))
from finder import products
from household_tracks import associate as tracker

MODES = ("near", "position", "shift")
CHECKS = ("prefix", "review")
GATES = ("free", "vote")
ARMS = ["direct"] + [f"{m}-{c}-{g}" for m in MODES for c in CHECKS for g in GATES]
require = tracker.require


def sha(b):
    return hashlib.sha256(b).hexdigest()


def packed(o):
    return json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read(path):
    return json.loads(path.read_bytes())


def rows(data):
    return b"".join(packed(x) + b"\n" for x in data)


def save_or_check(files, save):
    if save:
        OUT.mkdir(exist_ok=True)
        require(not any((OUT / k).exists() for k in files), "existing output")
    for name, data in files.items():
        path = OUT / name
        if save:
            with path.open("xb") as f:
                f.write(data)
        require(path.read_bytes() == data, "changed output " + name)


def inputs():
    # The finder validates original 512-token responses, all DINO boxes, pixels,
    # scores of the 21 SigLIP names, and the unscored majority-crop export.
    original = list(products.rows())
    cfg = read(products.RECHECK / "manifest.json")["config"]
    names = products._names(cfg["vocabulary"])
    ids = {p: i for i, p in enumerate(names, 1)}
    source = read(products.EVIDENCE)
    ranked = products._ranked(names)
    clips = defaultdict(dict)
    raw = {}
    for r, item in zip(original, cfg["items"], strict=True):
        key, ref = item["region"], item["source"]
        require(key == r["note"].split()[0] and item["frame"] == r["frame"], "wrong region")
        if ref not in raw:
            raw[ref] = {n["id"]: n for n in read(products.DINO / ref)["result"]["nodes"]}
        d = raw[ref][item["node"]]
        votes = [source["photos"][key]["name"]]
        for model in "QG":
            v = source["wire"][model + "-crop/" + key]
            votes.append(v["answer"] if v["status"] == "ok" else None)
        accepted = products._majority(votes, names)[0]
        hit = ranked.get(key)
        require((hit is None and accepted is None) or
                (hit and hit["label"] == accepted and hit["rank_score"] == d["score"]), "vote drift")
        frame = clips[r["clip"]].setdefault(r["frame"], dict(frame=r["frame"], t=r["t"], clip=r["clip"],
                     path=r["path"], sha256=r["sha256"], nodes={}))
        frame["nodes"][key] = dict(direct=ids.get(accepted), votes=[ids.get(v) for v in votes],
                                   box=d["bbox"], score=d["score"])
    ordered = {k: sorted(v.values(), key=lambda f: f["t"]) for k, v in clips.items()}
    require(len(ordered) == 3 and all(len(s) == 8 for s in ordered.values()), "bad sequences")
    return ordered, [dict(id=ids[p], name=p, aliases=names[p]) for p in names]


def motion(a, b):
    def pixels(f):
        path = products.ROOT / f["path"]
        require(sha(path.read_bytes()) == f["sha256"], "source image")
        with Image.open(path) as im:
            return np.asarray(im.convert("L").resize((320, 240), Image.Resampling.BOX), dtype=float)
    return tracker.shift(pixels(a), pixels(b))


def associations(frames):
    edges = []
    for a, b in pairwise(frames):
        dt = b["t"] - a["t"]
        require(a["clip"] == b["clip"] and dt > 0, "mixed or reversed frames")
        camera = motion(a, b)
        pairs = [dict(a=k, b=j, iou=tracker.overlap(x["box"], y["box"]),
                      adjusted=tracker.overlap(tracker.shifted(x["box"], camera), y["box"]))
                 for k, x in a["nodes"].items() for j, y in b["nodes"].items()]
        position = tracker.match(pairs, "position", "any")
        edges.append(dict(start=a["frame"], end=b["frame"], gap=dt, motion=camera,
                          near=position if dt <= tracker.PARAMETERS["max_near_ms"] else [],
                          position=position, shift=tracker.match(pairs, "camera_shift", "any")))
    return edges


def chains(frames, edges, mode):
    seq = [f["frame"] for f in frames]
    sets = {f["frame"]: [{"id": k} for k in f["nodes"]] for f in frames}
    if len(seq) == 1:
        return [[k] for k in frames[0]["nodes"]]
    choices = {(d["start"], d["end"]): d[mode] for d in edges}
    mapping = tracker.link_chain(seq, sets, choices)
    found = defaultdict(list)
    for f in frames:
        for k in f["nodes"]:
            found[mapping[f["frame"]][k]].append(k)
    return list(found.values())


def flatten(frames):
    return {k: dict(n, frame=f["frame"], clip=f["clip"], t=f["t"])
            for f in frames for k, n in f["nodes"].items()}


def answer(nodes, groups, at, gate):
    """Use names, never locations, from other observations. Do not propagate a propagation."""
    hits = defaultdict(list)
    decisions = {}
    for group in groups:
        donors = [k for k in group if nodes[k]["direct"] is not None]
        labels = {nodes[k]["direct"] for k in donors}
        for k in group:
            n = nodes[k]
            if n["t"] > at:
                continue
            name = n["direct"]
            supports = [k] if name else []
            if not name and len(labels) == 1:
                proposal = next(iter(labels))
                if gate == "free" or proposal in n["votes"]:
                    name, supports = proposal, donors
            if name:
                hits[name].append(k)
            if not n["direct"]:
                decisions[k] = dict(name=name, support=supports,
                                    reason="linked" if name else "conflict" if len(labels) > 1 else
                                           "no_vote" if labels else "no_name")
    for result in hits.values():
        result.sort(key=lambda k: (-nodes[k]["t"], not nodes[k]["direct"], -nodes[k]["score"], k))
    return dict(hits=dict(hits), holds=decisions)


def replay(frames, edges):
    """Rebuild with only the eligible frames. Check the same answer on clipped precomputed tracks."""
    result = []
    nodes = flatten(frames)
    seq = {m: chains(frames, edges, m) for m in MODES}
    for i, frame in enumerate(frames):
        past = frames[:i+1]
        at = frame["t"]
        partial = flatten(past)
        within = associations(past)
        require(within == edges[:i], "future-dependent matches")
        direct = answer(partial, [[k] for k in partial], at, "free")
        methods = {"direct": direct}
        for m in MODES:
            limited = chains(past, within, m)
            clipped = [[k for k in group if k in partial] for group in seq[m]]
            for g in GATES:
                prefix = answer(partial, limited, at, g)
                require(prefix == answer(partial, clipped, at, g), "prefix differs")
                review = answer(nodes, seq[m], at, g)
                require(i + 1 < len(frames) or prefix == review, "end of recording differs")
                methods[f"{m}-prefix-{g}"] = prefix
                methods[f"{m}-review-{g}"] = review
        require(set(methods) == set(ARMS), "arms missing")
        for arm, out in methods.items():
            require(all(k in partial for hits in out["hits"].values() for k in hits), "future geometry")
            require("review" in arm or all(k in partial for d in out["holds"].values()
                                           for k in d["support"]), "future donor")
        result.append(dict(clip=frame["clip"], cutoff=at, through=frame["frame"], methods=methods))
    return result


def freeze(save):
    clips, catalog = inputs()
    links = {k: associations(f) for k, f in clips.items()}
    decisions = [r for k, f in clips.items() for r in replay(f, links[k])]
    files = {"catalog.json": packed(catalog) + b"\n", "frames.json": packed(clips) + b"\n",
             "links.json": packed(links) + b"\n", "rank.jsonl.gz": gzip.compress(rows(decisions), mtime=0)}
    paths = [Path(__file__), Path(products.__file__), Path(tracker.__file__), products.EVIDENCE,
             products.VOTE / "rankings.jsonl", products.RECHECK / "manifest.json",
             EXP / "household_media/inputs.jsonl", EXP / "measurements/household-questions.json"]
    manifest = dict(inputs={p.resolve().relative_to(EXP).as_posix(): sha(p.read_bytes()) for p in paths},
                    arms=ARMS, slots=len(catalog)*len(decisions), files={k: sha(v) for k, v in files.items()})
    files["frozen.json"] = packed(manifest) + b"\n"
    save_or_check(files, save)
    return manifest


def load():
    manifest = read(OUT / "frozen.json")
    for k, digest in manifest["files"].items():
        require(sha((OUT/k).read_bytes()) == digest, "changed ranking " + k)
    return (read(OUT/"frames.json"), read(OUT/"catalog.json"),
            [json.loads(r) for r in gzip.decompress((OUT/"rank.jsonl.gz").read_bytes()).splitlines()])


def lookup(clip, ms, name, method):
    frames, catalog, records = load()
    item, = [r for r in catalog if name.casefold() in r["aliases"]]
    require(clip in frames and ms >= 0, "clip or time")
    options = [r for r in records if r["clip"] == clip and r["cutoff"] <= ms]
    result = dict(clip=clip, through_ms=ms, method=method, product=item["aliases"][0],
                  last_candidate=None, last_direct_name=None, physical_location=None)
    if not options:
        return result
    nodes = flatten(frames[clip])
    r = options[-1]["methods"]
    for arm, field in ((method, "last_candidate"), ("direct", "last_direct_name")):
        order = r[arm]["hits"].get(str(item["id"]), [])
        if order:
            k = order[0]
            hit = nodes[k]
            donors = r[arm]["holds"].get(k, {}).get("support", [k])
            result[field] = dict(key=k, frame=hit["frame"], ms=hit["t"], box=hit["box"],
                                 naming=[dict(key=j, ms=nodes[j]["t"], later=nodes[j]["t"] > ms)
                                         for j in donors])
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    q = p.add_mutually_exclusive_group()
    q.add_argument("--save", action="store_true")
    q.add_argument("--query", nargs=3, metavar=("CLIP", "MS", "NAME"))
    p.add_argument("--method", choices=ARMS, default="near-review-vote")
    args = p.parse_args()
    if args.query:
        c, t, n = args.query
        print(json.dumps(lookup(c, int(t), n, args.method), ensure_ascii=False, indent=2))
    else:
        print(sha(packed(freeze(args.save))))
