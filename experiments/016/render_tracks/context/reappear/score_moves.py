"""Re-identification diagnostic. Open physical labels only after sealing predictions."""
from collections import Counter, defaultdict
import gzip
from itertools import product
from pathlib import Path
import sys
import rank_moves as m
from rank_moves import am, rm, pd, HERE, OUT, packed, sha, digest, require, stable, POLICIES
import score_marks as s

REPORTS = HERE/"reports"
TAGS = ("all", "moved", "stationary", "parent_changed", "closed_gap", "reappeared")
GATES = ("label","kind","any")


def sealed():
    _, roster = m.register()
    manifest = pd.read(OUT/"proof.json")
    require(manifest["roster"] == sha(HERE/"plan.json") and manifest["code"] == sha(Path(m.__file__))
            and manifest["tasks"] == len(roster) and manifest["source"] == sha(am.DEST/"features.jsonl.gz")
            and all(sha(OUT/k) == h for k,h in manifest["files"].items()), "prediction drift")
    scorer = pd.read(s.REPORTS/"receipt.json")
    require(sha(am.DEST/"proof.json") == scorer["prediction"] and
            all(sha(pd.HERE/"reports"/k)==v for k,v in scorer["labels"].items()), "label drift")
    require(sha(am.DEST/"links.jsonl.gz") == pd.read(am.DEST/"proof.json")["files"]["links.jsonl.gz"],
            "unverified A09 links")
    return roster


def controls():
    base = {}
    for item in s.rows(am.DEST/"links.jsonl.gz"):
        if item["mode"] != "appearance" or item["ocr"] not in ("both", "off"):
            continue
        for q in item["distant"]:
            k = (item["detector"], item["clip"], q["before"], q["after"],
                 "strict" if item["ocr"] == "both" else "none")
            base[k] = {d:{u:(z["order"][:3],z["ties"]) for u,z in q[d].items()} for d in ("forward","reverse")}
    return base


def reference():
    info, pairs = {}, defaultdict(list)
    for name in rm.PIN:
        for rec in s.rows(pd.folder(name)/"details.jsonl.gz"):
            cid = rec["clip"]
            info[name,cid] = rec["mapping"]
            for ident, obj in rec["target"].items():
                for t in obj["transitions"]:
                    if "long" in t["tags"]:
                        pairs[name,cid,t["before"],t["after"]].append(dict(instance=ident,**t))
    return info,pairs


def top(entry):
    return entry[0][0] if entry[0] else None


def confident(x,y):
    return x[1] is not None and y[1] is not None and min(x[1],y[1]) >= .03


def suggestions(result, mapping, counts):
    for left, x in result["forward"].items():
        right = top(x)
        if right is None:
            continue
        quality = s.edge_quality(left,right,mapping)
        counts["forward"].update([quality,"links"])
        y = result["reverse"][right]
        if top(y) == left:
            counts["mutual"].update([quality,"links"])
            if confident(x,y):
                counts["margin"].update([quality,"links"])


def check_transition(pair, item, values, policy):
    x, y = pair["left"], pair["right"]
    record = dict(visible=1)
    if pair["status"] != "matched":
        return record
    a, b = item["forward"][x], item["reverse"][y]
    rank = s.ordinal(a[0],y)
    joint = rank == 1 and top(b) == x
    valid = m.score(values[x,y],policy) is not None
    require(not rank or valid, "unavailable candidate in shortlist")
    record.update(matched=1, eligible=int(valid), first=int(rank == 1), three=int(rank > 0),
                  mutual=int(joint), margin=int(joint and confident(a,b)), top_tie=int(rank == 1 and a[2] > 1))
    return record


def audit():
    expected = sealed()
    controls_left = controls()
    info, pairs = reference()
    offers, metrics = defaultdict(lambda:defaultdict(Counter)), defaultdict(Counter)
    aligned, by_clip = defaultdict(set), defaultdict(Counter)
    stream = s.rows(OUT/"ranks.jsonl.gz")
    count = 0
    checked = Counter()
    for block in s.rows(OUT/"scores.jsonl.gz"):
        name, cid, left, right = (block[k] for k in ("detector","clip","before","after"))
        values = dict(zip(product(block["x"],block["y"]),block["values"],strict=True))
        require(len(values)==len(block["values"]), "repeated pair")
        for gate,measure,reading in POLICIES:
            item = next(stream)
            policy = (GATES.index(gate),measure,reading)
            k = (name,gate,measure,reading)
            checked[name,cid,gate,measure,reading] += 1
            require([item[v] for v in ("detector","gate","measure","reading")] == list(k)
                    and (item["clip"],item["before"],item["after"]) == (cid,left,right)
                    and set(block["x"]) == set(item["forward"]) and set(block["y"]) == set(item["reverse"]),
                    "prediction pairing")
            if gate == "label" and measure == "position_rgb" and reading in ("none","strict"):
                base = controls_left.pop((name,cid,left,right,reading))
                for side in ("forward","reverse"):
                    require(base[side] == {i:(v[0],v[2]) for i,v in item[side].items()}, "rank mismatch")
            suggestions(item,info[name,cid],offers[k])
            for pair in pairs[name,cid,left,right]:
                decision = check_transition(pair,item,values,policy)
                for tag in set(pair["tags"]).intersection(TAGS):
                    metrics[(*k,tag)].update(decision)
                    by_clip[(*k,tag,cid)].update(decision)
                    for field in ("first","three","mutual","margin"):
                        if decision.get(field):
                            aligned[(*k,tag,field)].add((pair["instance"],left,right))
            count += 1
    require(not controls_left and next(stream,None) is None and checked == Counter({k:12 for k in expected}),
            "incomplete comparisons")
    summary, claims, changes, clips = [], [], [], []
    for k in sorted(offers):
        name, gate, measure, reading = k
        meta = dict(detector=name,gate=gate,measure=measure,reading=reading)
        for method in ("forward","mutual","margin"):
            values = offers[k][method]
            require(values["links"]==sum(values[field] for field in ("same","wrong","unknown")), "claims")
            claims.append(dict(**meta,method=method,**values))
        for tag in TAGS:
            cell = metrics[*k,tag]
            require(cell["visible"]==metrics[name,"label","position_rgb","none",tag]["visible"], "denominator")
            for field in ("first","three","mutual","margin"):
                now = aligned[*k,tag,field]
                base = aligned[name,"label","position_rgb","none",tag,field]
                require(cell[field]==len(now), "repeated physical pair")
                changes.append(dict(**meta,tag=tag,metric=field,gain=sorted(now-base),loss=sorted(base-now)))
            summary.append(dict(**meta,tag=tag,**cell))
        require(metrics[*k,"all"]["visible"]==834 and metrics[*k,"moved"]["visible"]==119, "coverage")
    for (name,gate,measure,reading,tag,cid), counts in sorted(by_clip.items()):
        clips.append(dict(detector=name,gate=gate,measure=measure,reading=reading,tag=tag,clip=cid,**counts))
    return summary,claims,changes,clips,count


def run(save):
    summary,claims,changes,clips,n = audit()
    files = {"transitions.tsv":s.tsv(summary),"proposals.tsv":s.tsv(claims),
             "clips.tsv.gz":gzip.compress(s.tsv(clips),mtime=0),
             "changes.jsonl.gz":gzip.compress(b"".join(packed(x)+b"\n" for x in changes),mtime=0)}
    result = dict(predictions=sha(OUT/"proof.json"),source=sha(s.REPORTS/"receipt.json"),
                  scripts=[sha(Path(__file__)),sha(Path(s.__file__))], image_pairs=n,
                  files={k:digest(v) for k,v in files.items()})
    files["receipt.json"] = packed(result)+b"\n"
    for name, content in files.items():
        stable(REPORTS/name,content,save)
    print(n, digest(result))


if __name__ == "__main__":
    run("--save" in sys.argv)
