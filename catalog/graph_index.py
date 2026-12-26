"""Recover the two annotated endpoints and direction of every recorded 015 primary graph."""
import gzip
import json
import math

from condition_proof import SRC, check, digest, table
from early_benchmark import ANNOTATIONS, INDEX, OTHERS, PHASE_DATA, read_examples
from graph_capture import FIXTURE

ALIASES = "experiments/003/config.json"
SIDES = ("subject","object")


def targets(blobs):
    def rows(path):
        return {v["id"]:v for v in read_examples(blobs[path])}
    labels = rows(ANNOTATIONS) | rows(OTHERS+"evaluation/annotations.jsonl")
    test = rows(OTHERS+"images.jsonl")
    images = rows(INDEX) | test
    credits = rows(INDEX) | rows(OTHERS+"sources.jsonl")
    check(labels.keys()==images.keys() and len(labels)==100, "target image list")
    photos = {r["sha256"]:r for r in table((SRC/"test_ranges.tsv").read_bytes())}
    check(len(photos) == 60, "test photo ranges")
    result = {}
    for k, r in labels.items():
        pic = images[k]
        fields = dict(image_id=k, width=pic["width"], height=pic["height"], subject=r["subject"]["label"],
                      predicate=r["predicate"], object=r["object"]["label"])
        for side in SIDES:
            for coord, v in zip(("x1","y1","x2","y2"), r[side]["bbox"], strict=True):
                fields[side+"_"+coord] = v
        item = credits[k]
        meta = item["metadata"]
        check(item["sha256"]==pic["sha256"] and meta["ImageID"]==k and
              meta["OriginalLandingURL"].startswith(("https://","http://")) and
              meta["License"]=="https://creativecommons.org/licenses/by/2.0/", "credit " + k)
        fields.update(title=meta["Title"], author=meta["Author"], page=meta["OriginalLandingURL"],
                      license=meta["License"])
        ref = photos.get(pic["sha256"])
        check(bool(ref) == (k in test), "source picture " + k)
        fields.update(zip_offset=int(ref["offset"]) if ref else "",zip_length=int(ref["length"]) if ref else "")
        fields["image_sha256"] = pic["sha256"]
        result[k] = fields
    return labels, result


def overlap(a,b):
    def area(r):
        return max(0, r[2]-r[0])*max(0, r[3]-r[1])
    common = area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))
    union = area(a)+area(b)-common
    return common/union if union else 0


def normalized(value, aliases):
    word = value.strip().lower()
    return aliases.get(word, word)


def candidates(ground, raw, ref, aliases, pool_id, owner):
    found = {s:{} for s in SIDES}
    rows = []
    unique = set()
    for uid,label,box,score in raw:
        a,b,c,d = box
        check(uid not in unique and 0 <= a < c <= 1 and 0 <= b < d <= 1, uid)
        unique.add(uid)
        row = dict(pool_id=pool_id, uid=uid, label=label, x1=a,y1=b,x2=c,y2=d,
                   detector_score=score if score is not None else "")
        for side in SIDES:
            target = ground[side]
            iou = overlap(box, target["bbox"])
            same = normalized(label,aliases) == normalized(target["label"],aliases)
            if same:
                found[side][uid] = iou
            row[side+"_iou"] = iou
            row[side+"_match"] = int(same and (iou >= .5 or math.isclose(iou,.5,rel_tol=1e-15)))
        row["source_attempt"] = owner
        rows.append(row)
    check(len(rows)==ref["n"], "candidate count " + pool_id)
    matched = {}
    for side in SIDES:
        vals = found[side]
        best = max(vals, key=vals.get, default=None)
        matches = {r["uid"] for r in rows if r[side+"_match"]}
        check(ref[side]["label"]==ground[side]["label"] and ref[side]["best_id"] == best and
              ref[side]["iou"] == vals.get(best,0) and sorted(matches)==ref[side]["matches"],
              "candidate evaluation " + pool_id)
        matched[side] = matches
    check(ref["both"]==any(u!=v for u in matched["subject"] for v in matched["object"]),
          "endpoint pair " + pool_id)
    return rows, matched, unique


def classify(s,p,o,match,expected,aliases):
    same = normalized(p,aliases)==normalized(expected,aliases)
    forward = s in match["subject"] and o in match["object"]
    reverse = s in match["object"] and o in match["subject"]
    if forward and reverse and same:
        return "both"
    if forward:
        return "forward" if same else "other_predicate"
    if reverse:
        return "reverse" if same else "other_reverse"
    return "other_pair"


def direction(edges):
    pos = any(e["role"] in ("forward","both") for e in edges)
    neg = any(e["role"] in ("reverse","both") for e in edges)
    return "both" if pos and neg else "forward" if pos else "reverse" if neg else "neither"


def collect(trials, steps, index, blobs):
    import lineage
    raw = {}
    with gzip.open(FIXTURE,"rb") as f:
        for line in f:
            aid, nodes, edges = json.loads(line)
            check(aid not in raw, aid)
            raw[aid] = nodes, edges
    labels, pics = targets(blobs)
    config = json.loads(blobs[ALIASES])
    assigned = {(x["key"],x["image_id"]):x for x in trials if x["target_hit"]!=""}
    graphs, nodes, edges = [], [], []
    for phase, path in PHASE_DATA.items():
        stats = json.loads(blobs[path])
        check(stats["aliases_sha256"] in {digest(blobs[ALIASES]),
              digest(blobs[ALIASES].replace(b"\r\n",b"\n").replace(b"\n",b"\r\n"))}, "aliases " + phase)
        measured = stats["selected"]
        keys = [(phase+"/"+method,row) for method, rows in measured["rows"].items() for row in rows]
        # A relation call can fail even when the matching candidate pool exists in a sibling graph.
        pools, known = {}, {}
        for key, r in keys:
            trial = assigned[key,r["id"]]
            tag = r["pool"],r["id"]
            if trial["attempt"]:
                ns = raw[trial["attempt"]][0]
                before, owner = pools.setdefault(tag, (ns,trial["attempt"]))
                check(before == ns, "changed pool " + key)
        for pool, rows in measured["detector_rows"].items():
            for det in rows:
                tag = pool,det["id"]
                pid = "/".join((phase, *tag))
                ns, owner = pools.get(tag, ([], ""))
                check(bool(owner) == (det["status"]=="ok"), "pool state " + pid)
                ns, sides, uids = candidates(labels[det["id"]], ns, det, config["class_aliases"], pid, owner)
                known[tag] = pid, sides, uids, owner
                nodes.extend(ns)
        for key, r in keys:
            image = r["id"]
            t = assigned.pop((key,image))
            a = t["attempt"]
            pid, matches, uids, owner = known[(r["pool"],image)]
            root, = lineage.selected(t, steps, index)
            run = steps[root].run
            allowed = lineage.closure((root,), steps)
            relations = raw.pop(a)[1] if a else []
            per_image, hits = [], []
            for i,(s,p,o,task,v) in enumerate(relations,1):
                check(s in uids and o in uids and s!=o, "edge " + key)
                src = index[run,task]
                verify = index[run,v] if v else ""
                check(src in allowed and steps[src].outcome=="ok" and
                      (not v or (verify in allowed and steps[verify].outcome=="ok")), "edge provenance "+key)
                role = classify(s,p,o,matches,labels[image]["predicate"],config["predicate_aliases"])
                if role in ("forward","both"):
                    hits.append((s,p,o,task,v))
                per_image.append(dict(key=key,image_id=image,edge=i,subject_id=s,predicate=p,object_id=o,
                                      role=role,verification_step=verify,source_step=src))
            check([(h["subject_id"],h["predicate"],h["object_id"],h["task_id"],
                    h.get("verification_task_id","")) for h in r["hits"]] == hits, "forward "+key)
            state = direction(per_image)
            check(state == r["direction"] and len(per_image)==r["e"] and bool(r["hit"])==bool(hits)
                  and bool(r["reverse"])==(state in ("reverse","both")), "edge scoring "+key)
            t["target_direction"] = state if a else "missing"
            graphs.append(dict(key=key,image_id=image,phase=phase,pool_id=pid,nodes=len(uids),
                               edges=len(per_image),status=t["status"],direction=t["target_direction"],
                               forward_only=int(state=="forward"),both_directions=int(state=="both"),
                               selected_hit=int(r["hit"]),reject_issue_hit=int(r["sensitivity"]["reject_issue_response"]),
                               both_endpoints=int(r["both"]),calls=t["calls"],reason=t["target_reason"],
                               attempt=a,pool_attempt=owner,root_step=root))
            edges.extend(per_image)
    for x in trials:
        x.setdefault("target_direction","")
    check(not raw and not assigned and len(graphs)==3924, "unmatched primary graph")
    return dict(graph_nodes=nodes, graph_edges=edges, graph_targets=list(pics.values()), graph_results=graphs)
