"""Observe the fixed positive and warnings. Only supplied human decisions can populate errors."""
from collections import Counter, defaultdict
import json

from evidence import EXP, ec, graphs, require, digest, sha, read, tab
from score import human, read_reviews
from sg_log import stream_rows

AUDIT = EXP/"negative_audit/reports/dev-v1"
NEG = EXP/"dataset/evaluation/dev-negative-candidates.jsonl"
FIELDS = ("both","hit","missing_endpoints","miss_after_endpoints","pair_excluded","reverse","other_forward",
          "edges","nonempty","clean_empty","issues","absent_edges","absent_images",
          "unresolved_edges","positive_overlap_edges","errors","unknown","unreviewed")


def references():
    receipt = read(AUDIT/"receipt.json")
    mapping = read(AUDIT/"candidate_receipt.json")
    require(receipt["hashes"]["classes.tsv"] == sha(AUDIT/"classes.tsv")
            and mapping["table"] == sha(AUDIT/"candidate_check.tsv")
            and mapping["candidates"] == sha(NEG)
            and receipt["files"]["experiments/015/dataset/evaluation/dev40-annotations.jsonl"]
            == sha(EXP/"dataset/evaluation/dev40-annotations.jsonl"), "audit references changed")
    labels = {(r["image"],r["label"]):r for r in tab(AUDIT/"classes.tsv")}
    checks = {r["candidate_id"]:r for r in tab(AUDIT/"candidate_check.tsv")}
    candidates = defaultdict(list)
    seen = set()
    for r in stream_rows(NEG):
        uid = r["candidate_id"]
        prior = checks[uid]
        require(uid not in seen and r["image_id"] == prior["image"] and r["kind"] == prior["kind"]
                and r["predicate"] == prior["predicate"] and
                all(json.loads(prior[k]) == r[k] for k in ("subject","object"))
                and prior["decision"] in ("positive_overlap","unresolved"), "different negative control")
        seen.add(uid)
        candidates[r["image_id"]].append(dict(r,decision=prior["decision"]))
    require(len(labels) == 400 and len(seen) == len(checks) == 50 and len(candidates) == 40,
            "wrong control inventory")
    return labels,candidates


def warnings_for(gt, nodes, edges, candidates):
    flagged, overlap = defaultdict(list), defaultdict(list)
    for ref in candidates:
        require(ref["image_id"] == gt["id"], "foreign example")
        row = dict(ref,id=gt["id"],group=gt["group"])
        matches = ec.match(row,ec.detect(row,nodes),edges)[0]
        target = overlap if ref["decision"] == "positive_overlap" else flagged
        for edge in matches:
            target[graphs.edge_key(edge)].append(ref["candidate_id"])
    return flagged,overlap


def measure(src, gt, rec, labels, candidates, cases):
    ident, code = gt["id"],rec["code"]
    require(ident == src["id"], "unpaired frame")
    value,proof = rec["graph"],rec["proof"]
    row = dict(image=ident,group=gt["group"],condition=code,state=proof["state"],proof=proof,
               cases=[],edge_records=[],reasons=[])
    if value is None:
        return dict(row,**dict.fromkeys(FIELDS))
    nodes, edges = value["nodes"],value["edges"]
    lookup = {n["uid"]:n for n in nodes}
    require(len(lookup) == len(nodes) and len({graphs.edge_key(e) for e in edges}) == len(edges)
            and not value.get("failed"), "incomplete or repeated graph elements")
    det = ec.detect(gt,nodes)
    hits, reverse, other, different = ec.match(gt,det,edges)
    excluded = False
    if proof["origin"] == "cpu_pair_subset" and det["both"]:
        possible = {frozenset((a,b)) for a in det["subject"]["matches"]
                    for b in det["object"]["matches"] if a != b}
        asked = {frozenset(v["display"].values()) for v in value["requests"]}
        excluded = not bool(possible & asked)
        require(not (hits and excluded), "unasked target reported as recovered")
    if proof["origin"] == "saved_core":
        require(bool(hits) == proof["detail"]["original_hit"], "first score changed")
    warnings, conflicts = warnings_for(gt,nodes,edges,candidates)
    absent = 0
    for e in edges:
        key = human.case_key(src,e,lookup)
        uid = digest([human.VERSION,key])[:24]
        require(cases.setdefault(uid,key) == key, "review key collision")
        row["cases"].append(uid)
        evidence = []
        for side in ("subject_id","object_id"):
            label = ec.norm(lookup[e[side]]["label"])
            check = labels[ident,label]
            if check["state"] == "absent":
                evidence.append(dict(side=side,label=label,lines=json.loads(check["negative_lines"])))
        absent += int(bool(evidence))
        edge_key = graphs.edge_key(e)
        row["edge_records"].append(dict(case_id=uid, edge=list(edge_key), hit=e in hits, reverse=e in reverse,
                                        absent=evidence, unresolved=warnings.get(edge_key,[]),
                                        positive_overlap=conflicts.get(edge_key,[])))
    issues = Counter(x["reason"] for x in value["issues"])
    if not hits:
        if not det["both"]:
            for side in ("subject","object"):
                if not det[side]["matches"]:
                    row["reasons"].append(side+"_absent")
            if not row["reasons"]:
                row["reasons"].append("same_candidate")
        elif excluded:
            row["reasons"].append("pair_excluded")
        else:
            for test, name in ((reverse,"reverse"),(other,"other_predicate"),(different,"different_pair")):
                if test:
                    row["reasons"].append(name)
            if not row["reasons"]:
                row["reasons"].append("target_not_returned" if edges or issues else "empty")
    return dict(row, nodes=len(nodes), matches={k:det[k]["matches"] for k in ("subject","object")},
                both=int(det["both"]), hit=int(bool(hits)), missing_endpoints=int(not det["both"]),
                miss_after_endpoints=int(det["both"] and not hits), pair_excluded=int(excluded),
                reverse=int(bool(reverse)),
                other_forward=other, edges=len(edges), nonempty=int(bool(edges)),
                clean_empty=int(not edges and not issues), issues=sum(issues.values()), issue_reasons=issues,
                absent_edges=absent, absent_images=int(bool(absent)), unresolved_edges=len(warnings),
                positive_overlap_edges=len(conflicts))


def apply_reviews(units, reviews):
    """A partially reviewed edge inventory has no inferred error count."""
    for series in units.values():
        for u in series:
            if u["state"] != "ok":
                continue
            counts = Counter(reviews.get(uid, "未審査") for uid in u["cases"])
            u.update(unreviewed=counts["未審査"],unknown=counts["不明"],
                     errors=counts["誤り"] if reviews and not counts["未審査"] else None)


def reviews_from(paths, reviewer, cases):
    for f in paths:
        require(f.is_file() and f.read_bytes().endswith(b"\n"), "empty or incomplete review file")
    return read_reviews(paths,reviewer,cases)


def totals(rows):
    observed = [r for r in rows if r["state"] == "ok"]
    result = dict(n=len(rows), observed=len(observed),
                  pending=sum(r["state"] in ("await_recrop","await_source","await_pair") for r in rows),
                  failed=sum(r["state"] in ("failed_first","missing_parent") for r in rows))
    require(sum(result[k] for k in ("observed","pending","failed")) == len(rows), "unknown state")
    for k in FIELDS:
        result[k] = sum(r[k] for r in rows) if all(r[k] is not None for r in rows) else None
    if result["hit"] is not None:
        require(result["hit"]+result["missing_endpoints"]+result["miss_after_endpoints"] == len(rows),
                "miss decomposition mismatch")
    return result


def shifts(left,right):
    require([x["image"] for x in left] == [x["image"] for x in right], "different populations")
    ready = all(r["state"] == "ok" for r in left+right)
    out = dict(ready=int(ready))
    for key in ("hit","reverse","nonempty","absent_images"):
        paired = list(zip(left,right,strict=True))
        out[key+"_gained"] = sum(not a[key] and b[key] for a,b in paired) if ready else None
        out[key+"_lost"] = sum(a[key] and not b[key] for a,b in paired) if ready else None
    for key in ("errors","edges","absent_edges","unresolved_edges"):
        out[key+"_reduction"] = (sum(a[key]-b[key] for a,b in zip(left,right,strict=True))
                                 if ready and all(r[key] is not None for r in left+right) else None)
    return out
