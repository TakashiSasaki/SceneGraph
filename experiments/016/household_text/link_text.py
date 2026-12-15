"""Reproduce the old appearance assignment, then add OCR without identity labels."""
from evidence import (SOURCE, LABELS, PARAMETERS, compressed, digest, inputs, observation_plan,
                      parse, provenance, publish, read, require, sha, unpacked, validate)
from collections import Counter,defaultdict
from itertools import pairwise
import re
from associate import features, match, link_chain
import numpy as np
from scipy.optimize import linear_sum_assignment
import read_text as text

METHODS = ("appearance","text","unique")
DIRECTIONS = ("forward","backward","mutual")
RULE = dict(confidence=60, word_min=4, digits_min=6, frame_overlap=.80,
            coverage_for_new=.25, weight=.60, base=PARAMETERS)
STATES = ("neither_read","one_read","disjoint","shared_ambiguous","shared_unique")


def tokens(word):
    if word["conf"]<RULE["confidence"]:
        return []
    return [w for w in re.findall("[a-z0-9]+",word["normalized"])
            if len(w)>=RULE["digits_min" if w.isdigit() else "word_min"]]


def inside(box,word):
    x,y,r,b = word
    area = max(0,min(r,box[2])-max(x,box[0]))*max(0,min(b,box[3])-max(y,box[1]))
    return area >= RULE["frame_overlap"]*(r-x)*(b-y)


def attach(obs,images,raw):
    index = defaultdict(list)
    for page in raw:
        if page["status"]!="ok":
            continue
        words = text.ocr.words(page["raw"],*page["size"],page["angle"])
        for pos,word in enumerate(words):
            for token in tokens(word):
                index[page["frame"],tuple(page["rect"] or ())].append(
                    (token,page["ordinal"],pos,word["bbox"]))
    enriched = []
    for row in obs:
        frame = row["frame"]
        named = []
        for node in row["nodes"]:
            rect = text.rect(node["bbox"],images[frame].size)
            evidence = defaultdict(list)
            for source in (rect,()):
                for token,page,pos,box in index[frame,source]:
                    if source or inside(node["bbox"],box):
                        evidence[token].append([page,pos])
            named.append(dict(node,words=dict(evidence)))
        counts = Counter(token for n in named for token in n["words"])
        named = [dict(n,unique=sorted(t for t in n["words"] if counts[t]==1)) for n in named]
        enriched.append(dict(row,nodes=named))
    return enriched


def word_info(first,second):
    a,b = set(first["words"]),set(second["words"])
    shared = sorted(a&b)
    unique = sorted(set(first["unique"])&set(second["unique"]))
    state = ("shared_unique" if unique else "shared_ambiguous" if shared else
             "disjoint" if a and b else "one_read" if a or b else "neither_read")
    return dict(state=state,shared=shared,unique=unique,
                size=[len(a),len(b)],distinct=[len(first["unique"]),len(second["unique"])])


def fraction(info,method,back):
    if method=="appearance":
        return 0.
    words = info["unique" if method=="unique" else "shared"]
    total = info["distinct" if method=="unique" else "size"][int(back)]
    return len(words)/total if total else 0.


def assignment(pairs,method,label,back):
    """Same one-to-one cardinality objective as the original. Apply coverage in the source direction."""
    require(method in METHODS and label in LABELS,"invalid link variant")
    if method=="appearance":
        view = [dict(p,a=p["b"],b=p["a"]) if back else p for p in pairs]
        return {(p["b"],p["a"]) if back else (p["a"],p["b"]) for p in match(view,"appearance",label)}
    values = {}
    for p in pairs:
        if label=="same" and not p["same"]:
            continue
        credit = fraction(p["evidence"],method,back)
        if not (p["iou"]>=PARAMETERS["position_iou"] or p["rgb"]>=PARAMETERS["appearance"] or
                credit>=RULE["coverage_for_new"]):
            continue
        key = (p["b"],p["a"]) if back else (p["a"],p["b"])
        require(key not in values,"duplicate pair")
        val = p["iou"]+PARAMETERS["rgb_weight"]*p["rgb"]
        values[key] = val+RULE["weight"]*credit
    if not values:
        return set()
    left = {k:i for i,k in enumerate(sorted({k for k,_ in values}))}
    right = {k:i for i,k in enumerate(sorted({k for _,k in values}))}
    weights = np.zeros((len(left),len(right)))
    bonus = 2*min(weights.shape)+1
    for (a,b),v in values.items():
        require(0<=v<2,"cardinality priority")
        weights[left[a],right[b]] = bonus+v
    x,y = linear_sum_assignment(weights,maximize=True)
    selected = set(zip(x,y))
    return {(b,a) if back else (a,b) for a,b in values if (left[a],right[b]) in selected}


def original():
    old = {}
    for row in unpacked(SOURCE/"links.jsonl.gz"):
        if row["method"]!="appearance":
            continue
        key = tuple(row[k] for k in ("group","condition","start","end","label"))
        require(key not in old,"repeated original")
        old[key] = {(p["a"],p["b"]) for p in row["accepted"]}
    return old


def indexed(observations):
    by = defaultdict(dict)
    for row in observations:
        key = row["group"],row["condition"]
        f = row["frame"]
        require(f not in by[key],"duplicate observed frame")
        by[key][f] = row["nodes"]
    return by


def pairs_with_text(before,after,edge):
    first,second = [{n["id"]:n for n in ns} for ns in (before,after)]
    return [dict(p,evidence=word_info(first[p["a"]],second[p["b"]]))
            for p in features(before,after,edge)]


def associate(plan,obs):
    previous = original()
    result = []
    for (group,condition),nodes in indexed(obs).items():
        for edge in plan["motion"]:
            start,end = edge["start"],edge["end"]
            pairs = pairs_with_text(nodes[start],nodes[end],edge)
            lookup = {(p["a"],p["b"]):p for p in pairs}
            for label in LABELS:
                base = previous.pop((group,condition,start,end,label))
                for method in METHODS:
                    forward = assignment(pairs,method,label,False)
                    backward = assignment(pairs,method,label,True)
                    if method=="appearance":
                        require(base==forward,"original appearance mismatch")
                    for direction,accepted in zip(DIRECTIONS,(forward,backward,forward&backward),strict=True):
                        selected = []
                        for pair in sorted(accepted):
                            p = lookup[pair]
                            selected.append(dict(a=p["a"],b=p["b"],same=p["same"],iou=round(p["iou"],7),
                                                 rgb=round(p["rgb"],7),evidence=p["evidence"],
                                                 credit=[round(fraction(p["evidence"],method,k),7)
                                                         for k in (False,True)]))
                        link_chain([start,end],nodes,{(start,end):selected})
                        result.append(dict(group=group,condition=condition,label=label,method=method,
                            direction=direction,start=start,end=end,accepted=selected,
                            forward_only=len(forward-backward),backward_only=len(backward-forward)))
    require(not previous,"missing baseline comparison")
    return result


def produce(folder):
    plan,images,obs = observation_plan()
    raw = text.load(folder/"ocr",images,obs)
    enriched = attach(obs,images,raw)
    links = associate(plan,enriched)
    states = Counter("unique" if n["unique"] else "ambiguous_only" if n["words"] else "no_usable_text"
                     for row in enriched for n in row["nodes"])
    meta = dict(inputs=inputs(obs),ocr=sha(folder/"ocr/manifest.json"),methods=list(METHODS),
                directions=list(DIRECTIONS),rule=RULE,observations=states,pair_sets=len(links),
                accepted=sum(len(r["accepted"]) for r in links),
                code=provenance(["read_text.py","link_text.py"]))
    files = {"observations.jsonl.gz":compressed(enriched),"links.jsonl.gz":compressed(links)}
    return meta,files


def verify(folder):
    source = folder/"prediction"
    meta,files = produce(folder)
    saved = validate(source,files)
    require(saved==dict(meta,files={k:digest(v) for k,v in files.items()}),"prediction replay differs")
    return read(SOURCE/"schedule.json"),unpacked(source/"observations.jsonl.gz"),unpacked(source/"links.jsonl.gz")


if __name__=="__main__":
    dest,check = parse(__doc__)
    details,files = produce(dest)
    publish(dest/"prediction",details,files,check)
    print(details["observations"],details["pair_sets"],details["accepted"])
