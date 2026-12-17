"""Project observed text onto boxes, form local tracks, rank cross-time alternatives."""
from collections import Counter, defaultdict
from itertools import combinations
import gzip
import io
from pathlib import Path
import re
import sys

import read_marks as rm
from read_marks import pd, tracking as tr, HERE, ROOT, OUT, digest, packed, require, sha, stable

DEST = HERE / "predictions"


def token(word):
    value = re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", word["normalized"])
    if word["conf"] >= 40 and re.fullmatch("[a-z0-9]{2,16}", value):
        return value


def within(word, box):
    x, y, r, b = word
    a, c, u, v = box
    overlap = max(0, min(r, u)-max(x, a)) * max(0, min(v, b)-max(y, c))
    return a <= (x+r)/2 <= u and c <= (y+b)/2 <= v and overlap >= .6*(r-x)*(b-y)


def marks(node, ids, data):
    options = []
    for ask in ids:
        for j, word in enumerate(data[ask]["words"]):
            text = token(word)
            scene = ask != ids[-1]
            if text and (not scene or within(word["bbox"], node["bbox"])):
                options.append(dict(source="scene" if scene else "crop", request=ask, index=j,
                                    value=text, score=word["conf"]))
    options.sort(key=lambda x: -x["score"])
    selected = {k: next((j for j,x in enumerate(options) if k in (x["source"], "both")), None)
                for k in rm.MODES}
    return dict(alternatives=options, selected=selected, requests=ids)


def prepare(name, frames, whole, regions, data):
    observed, parent = {}, {}
    for f in frames:
        require(len(whole[f["id"]]) == 4, "missing full image")
        for n in f["nodes"]:
            ids = whole[f["id"]] + [regions[name+"/"+n["uid"]]]
            observed[n["uid"]] = marks(n, ids, data)
        nodes = [dict(id=n["uid"], bbox=n["bbox"], kind=n["kind"]) for n in f["nodes"]]
        for edge in pd.base.geometry(nodes):
            uid = edge["subject_id"]
            require(uid not in parent and edge["predicate"] == "inside", "ambiguous geometry")
            parent[uid] = edge["object_id"]
    return dict(observed=observed, parent=parent)


def apply(frames, proposals, source):
    result = []
    for f in frames:
        nodes = {}
        for n in f["nodes"]:
            uid = n["uid"]
            choices = proposals["observed"][uid]
            idx = choices["selected"][source]
            text = "" if idx is None else choices["alternatives"][idx]["value"]
            nodes[uid] = dict(n, text=text)
        for uid, n in nodes.items():
            parent = proposals["parent"].get(uid)
            if parent:
                p = nodes[parent]
                n["parent"] = dict(uid=parent, relation="inside", label=p["label"], text=p["text"], bbox=p["bbox"])
        result.append(dict(f, nodes=list(nodes.values())))
    return result


def pick_one(rows, counts, other):
    key = rows[0] if rows else None
    return dict(order=[x["id"] for x in rows],
                ties=sum(x["score"] == key["score"] for x in rows) if key else 0,
                tentative=bool(key and key["text"] == 1 and counts == 1 and other == 1))


def across(a, b, mode):
    require(a["clip_id"] == b["clip_id"] and b["t_ms"] - a["t_ms"] > tr.WINDOW, "time window")
    scores, conflicts, ranks = [], [], []
    for x in a["nodes"]:
        for y in b["nodes"]:
            if (x["kind"], x["label"]) != (y["kind"], y["label"]):
                continue
            reason, s = tr.features(x, y, mode, cut=True)
            if s is None:
                require(reason == "text_conflict", "unexpected rejection")
                conflicts.append([x["uid"], y["uid"]])
            else:
                scores.append(dict(before=x["uid"], after=y["uid"], **s))
    for left, right, u, v in ((a,b,"before","after"), (b,a,"after","before")):
        occurrences = [Counter((n["kind"], n["text"]) for n in f["nodes"]) for f in (left,right)]
        available = defaultdict(list)
        for row in scores:
            available[row[u]].append(dict(id=row[v], text=row["text"], score=row["score"]))
        lookup = {}
        for x in left["nodes"]:
            k = (x["kind"], x["text"])
            options = sorted(available[x["uid"]], key=lambda x: (-x["score"], x["id"]))
            lookup[x["uid"]] = pick_one(options, *(c[k] for c in occurrences))
        ranks.append(lookup)
    return dict(before=a["id"], after=b["id"], evidence=scores, conflicts=conflicts,
                forward=ranks[0], reverse=ranks[1])


def predict(crew, proposals, cell):
    mode, source = cell["mode"], cell["ocr"]
    frames = apply(crew["frames"], proposals, source)
    local = {d: tr.associate(frames, mode, d) for d in tr.DIRECTIONS}
    local["mutual"] = tr.mutual(frames, local["forward"], local["reverse"])
    for prediction in local.values():
        prediction["links"] = [list(x) for x in sorted(prediction["links"])]
    if source == "off" and mode in ("text", "appearance"):
        gold = crew["solutions"]["position" if mode == "text" else mode]
        require(all(gold[k] == local["forward"][k] for k in ("links", "tracks")), "local control")
    distant = [across(a, b, mode) for a,b in combinations(frames,2) if b["t_ms"]-a["t_ms"] > tr.WINDOW]
    require(len(distant) == 12, "long comparisons")
    return dict(**cell, local=local, distant=distant)


def run(save):
    sources, cells, tasks, regions, data = rm.checked()
    whole = defaultdict(list)
    for t in tasks:
        if t["kind"] == "scene":
            whole[t["frame"]].append(t["id"])
    outputs, features = io.BytesIO(), io.BytesIO()
    count = 0
    with gzip.GzipFile(fileobj=outputs, mode="wb", mtime=0, compresslevel=5) as dst, \
         gzip.GzipFile(fileobj=features, mode="wb", mtime=0) as obs:
        for name, db in sources.items():
            for cid, crew in db["clips"].items():
                pts = prepare(name, crew["frames"], whole, regions, data)
                obs.write(packed(dict(detector=name, clip=cid, **pts))+b"\n")
                for cell in cells:
                    if cell["detector"] == name:
                        dst.write(packed(dict(clip=cid, **predict(crew, pts, cell)))+b"\n")
                        count += 1
    require(count == 768, "trial count")
    files = {"features.jsonl.gz": features.getvalue(), "links.jsonl.gz": outputs.getvalue()}
    receipt = dict(ocr=sha(OUT/"receipt.json"), cells=count, script=sha(Path(__file__)),
                   files={k: digest(v) for k, v in files.items()})
    files["proof.json"] = packed(receipt)+b"\n"
    for k, v in files.items():
        stable(DEST/k, v, save)
    print(count, digest(receipt), {k: len(v) for k,v in files.items()})


if __name__ == "__main__":
    run("--save" in sys.argv)
