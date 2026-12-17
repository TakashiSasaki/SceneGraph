"""Build reciprocal candidates with no access to masks, assignments or mobility flags."""
from collections import defaultdict
import gzip
import io
from itertools import combinations
import json
from pathlib import Path
import sys
from PIL import Image
from reappear_plan import (POLICIES, HERE, am, rm, pd, tr, np, packed, require, digest, sha, stable, register)

OUT = HERE/"predictions"


def hist(pixels):
    indexes = (pixels.astype(np.int32) >> 5) @ np.array([64,8,1],dtype=np.int32)
    values = np.bincount(indexes.reshape(-1),minlength=512)
    return np.sqrt(values/values.sum())


def describe(frames, evidence):
    result = {}
    for f in frames:
        path = rm.image_file(f["id"])
        require(sha(path)==f["sha256"], "changed input")
        with Image.open(path) as im:
            pixels = np.asarray(im.convert("RGB"))
        for n in f["nodes"]:
            x,y,r,b = rm.rect(n["bbox"])
            marks = evidence[n["uid"]]
            i = marks["selected"]["both"]
            chosen = marks["alternatives"][i] if i is not None else dict(value="",score=0)
            result[n["uid"]] = dict(n, hist=hist(pixels[y:b,x:r]), text=chosen["value"], confidence=chosen["score"])
    return result


def similarity(x,y):
    overlap, rgb = pd.inputs.iou(x["bbox"],y["bbox"]), tr.visual(x,y)
    # Deterministic sum of the same 512 components for each pair.
    distribution = round(float(np.sum(x["hist"]*y["hist"])),12)
    gate = 2 if x["kind"] != y["kind"] else int(x["label"] != y["label"])
    return (gate, overlap, rgb, distribution, tr.equal_text(x,y), min(x["confidence"],y["confidence"]))


def score(values, policy):
    gate, overlap, rgb, hist_match, equal, confidence = values
    constraint, measure, reading = policy
    if gate > constraint or reading == "strict" and equal < 0:
        return None
    adjust = (1.8 if reading == "strict" else .2 if reading == "bonus" and confidence >= 70 else 0) if equal > 0 else 0
    if measure == "position_rgb":
        # Follow feature addition order in A09 for the two exact controls.
        return overlap + adjust + .35*rgb
    if measure == "rgb":
        return rgb + adjust
    if measure == "histogram":
        return hist_match + adjust
    require(measure == "combined", "unknown measure")
    return .6*rgb + .4*hist_match + .05*overlap + adjust


def choose(values):
    """Descending score, then stable UID. No second alternative means no measured lead."""
    order = sorted(values)
    if not order:
        return [[],None,0]
    gap = order[1][0]-order[0][0] if len(order)>1 else None
    return [[k for _,k in order[:3]], gap, sum(x==order[0][0] for x,_ in order)]


def select(xids,yids,pairs,policy):
    left, right = defaultdict(list), defaultdict(list)
    for (x,y), values in pairs.items():
        val = score(values,policy)
        if val is not None:
            left[x].append((-val,y))
            right[y].append((-val,x))
    return dict(forward={x:choose(left[x]) for x in xids},reverse={y:choose(right[y]) for y in yids})


def encode(frames, features, name, cid, scores, ranks):
    nodes = describe(frames, features["observed"])
    for a,b in combinations(frames,2):
        if b["t_ms"]-a["t_ms"] <= tr.WINDOW:
            continue
        xids, yids = [[n["uid"] for n in f["nodes"]] for f in (a,b)]
        pairs = {(x,y):similarity(nodes[x],nodes[y]) for x in xids for y in yids}
        header = dict(detector=name,clip=cid,before=a["id"],after=b["id"])
        scores.write(packed(dict(**header,x=xids,y=yids,values=list(pairs.values())))+b"\n")
        for gate, measure, reading in POLICIES:
            num = ("label","kind","any").index(gate)
            result = select(xids,yids,pairs,(num,measure,reading))
            ranks.write(packed(dict(**header,gate=gate,measure=measure,reading=reading,**result))+b"\n")


def run(save):
    sources, trials = register()
    with gzip.open(am.DEST/"features.jsonl.gz","rb") as fp:
        features = {(row["detector"],row["clip"]):row for row in map(json.loads,fp)}
    roster = []
    scores, ranks = io.BytesIO(), io.BytesIO()
    with gzip.GzipFile(fileobj=scores,mode="wb",mtime=0,compresslevel=4) as s, \
         gzip.GzipFile(fileobj=ranks,mode="wb",mtime=0,compresslevel=4) as r:
        for name,db in sources.items():
            for cid,crew in db["clips"].items():
                encode(crew["frames"], features[name,cid], name,cid,s,r)
                roster.extend((name,cid,*p) for p in POLICIES)
    require(trials == roster, "roster mismatch")
    files = {"scores.jsonl.gz":scores.getvalue(), "ranks.jsonl.gz":ranks.getvalue()}
    proof = dict(roster=sha(HERE/"plan.json"), code=sha(Path(__file__)), tasks=len(trials),
                 source=sha(am.DEST/"features.jsonl.gz"),
                 fields=["gate","iou","rgb","histogram","text","min_confidence"],
                 ranking=["top_three","gap","ties"], files={k:digest(v) for k,v in files.items()})
    files["proof.json"] = packed(proof)+b"\n"
    for k, v in files.items():
        stable(OUT/k,v,save)
    print(len(trials), digest(proof), {k:len(v) for k,v in files.items()})


if __name__ == "__main__":
    run("--save" in sys.argv)
