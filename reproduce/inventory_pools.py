"""Combine visible candidates without answers. Score only after every pool and shortlist is frozen."""
from collections import Counter, defaultdict
from itertools import combinations

import locate_inputs as src
from locate_inputs import S, log, metric, relations, require

CAPS = (12, 24)
ARMS = ("D",) + tuple(keys + str(n) for n in CAPS for keys in ("Q", "G", "QG", "DQ", "DG", "DQG"))
SPLITS = ("real", "synthetic")


def split(arm):
    require(arm in ARMS, "unknown pool")
    return ("D", None) if arm == "D" else (arm[:-2], int(arm[-2:]))


def same_type(a, b):
    left, right = metric.category(a), metric.category(b)
    if left is not None or right is not None:
        return left is not None and left == right
    word = metric.norm(a["label"])
    return bool(word) and word == metric.norm(b["label"])


def combine(parts):
    """The fixed D, Q, G priority applies only across sources. Keep within-source detections."""
    nodes, trace, failed = [], [], []
    for source, result in parts:
        if result["outcome"] != "ok":
            require(not result["nodes"], "partial nodes from a failed source")
            failed.append(source)
            continue
        earlier = list(nodes)
        for n in result["nodes"]:
            key = ("" if source == "D" else "z" + source) + n["id"]
            matches = [(metric.iou(n["bbox"], x["bbox"]), x["id"]) for x in earlier if same_type(n, x)]
            overlap, other = max(matches, default=(0., None))
            kept = overlap < .80
            trace.append(dict(source=source, original=n["id"], proposed=key, kept=kept, iou=overlap,
                              duplicate_of=None if kept else other))
            if kept:
                nodes.append(dict(n, id=key))
    require(len({n["id"] for n in nodes}) == len(nodes), "duplicate ID")
    edges, _ = relations.spatial(nodes)
    return dict(nodes=nodes, edges=edges, failed=failed, trace=trace,
                outcome="upstream_failed" if len(failed) == len(parts) else "ok")


def prepare(panel, calls):
    indexed = {c["task"]: c for c in calls}
    require(len(indexed) == len(calls) == len(panel) * 4, "missing or duplicate inventory")
    pools = {}
    for i, p in sorted(panel.items()):
        for arm in ARMS:
            keys, cap = split(arm)
            parts = [(s, dict(nodes=p["nodes"], outcome="ok") if s == "D"
                      else indexed[f"{s}/{cap}/{i}"]) for s in keys]
            combined = combine(parts)
            view = dict(query=p["query"], nodes=combined["nodes"], edges=combined["edges"])
            case = src.candidates(view)
            if arm == "D":
                require(view["nodes"] == p["nodes"] and view["edges"] == p["edges"], "DINO control changed")
            pools[arm + "/" + i] = dict(arm=arm, photo=i, image=p["photo"]["sha256"], **combined, case=case)
    return pools


def evidence():
    lock = log.read(S / "evaluation/lock.json")
    refs = {x["id"]: x for x in src.checked_rows(S / "evaluation/reference.jsonl", lock["reference"])}
    queries = defaultdict(list)
    for q in src.checked_rows(S / "evaluation/queries.jsonl", lock["queries"]):
        queries[q["image"]].append(q)
    return refs, queries


def score(pool, ref, queries):
    pred = dict(id=pool["photo"], condition=pool["arm"], nodes=pool["nodes"],
                edges=pool["edges"], outcome=pool["outcome"])
    result = metric.score(pred, ref, queries)
    case = pool["case"]
    q, = [x for x in queries if x["kind"] == "where"]
    ans, = [x for x in result["answers"] if x["id"] == q["id"]]
    require(ans["candidate_order"] == case["ranked"] and
            case["adjacent"] == (q["predicates"][0] == "left_of"), "query mismatch")
    a, b = ans["expected"][:2]
    target = [a, q["predicates"][0], b]
    offered = a in case["ranked"][:3] and b in case["shown"]
    if not a:
        stage = "no_subject"
    elif not b:
        stage = "no_partner"
    elif a not in case["ranked"][:3]:
        stage = "subject_rank"
    elif not offered:
        stage = "partner_rank"
    else:
        stage = "offered"
    require(offered == (stage == "offered"), "inconsistent target opportunity")
    names = {t["proposed"]: t["source"] for t in pool["trace"] if t["kept"]}
    result.update(target=target, target_sources=[names.get(a), names.get(b)], stage=stage, where=ans)
    result["counts"].update(both_requested=int(a is not None and b is not None),
                            detected_requested=int(a is not None), offered=int(offered),
                            absent_sources=len(pool["failed"]), partial=int(bool(pool["failed"]) and pred["outcome"] == "ok"),
                            removed=sum(not t["kept"] for t in pool["trace"]))
    return result


def compare(pools):
    # No reference boxes or expected answers are used in prepare().
    frozen = log.digest(pools)
    refs, queries = evidence()
    totals = defaultdict(Counter)
    rows = {}
    for key, pool in pools.items():
        i = pool["photo"]
        result = score(pool, refs[i], queries[i])
        rows[key] = result
        totals[result["medium"] + "/" + pool["arm"]].update(result["counts"])
    changes = {}
    for medium, n in zip(SPLITS, (16, 8)):
        ids = sorted(i for i, r in refs.items() if r["medium"] == medium)
        require(len(ids) == n and all(totals[medium + "/" + m]["n"] == n for m in ARMS), "wrong denominator")
        for before, after in combinations(ARMS, 2):
            for field in ("both_requested", "offered", "first", "full"):
                left = {i for i in ids if rows[before + "/" + i]["counts"][field]}
                right = {i for i in ids if rows[after + "/" + i]["counts"][field]}
                changes["/".join([medium, before, after, field])] = dict(
                    gain=sorted(right - left), loss=sorted(left - right), shared=sorted(left & right))
    require(frozen == log.digest(pools), "scoring altered the inputs")
    return dict(pools_sha256=frozen, pools=pools, rows=rows, totals=dict(totals), changes=changes)


def table(report):
    keys = ("n ok empty partial absent_sources removed ref named nodes box typed official official_hit duplicate_boxes "
            "refs_typed both hits reverse other_parent detected_requested both_requested found found3 offered "
            "guide first full needs_review misdirected wrong_chain lists listed count_ok members_ok list_members "
            "list_hits opaque claims").split()
    lines = ["\t".join(["medium", "source", *keys])]
    for medium in SPLITS:
        for arm in ARMS:
            row = report["totals"][medium + "/" + arm]
            lines.append("\t".join([medium, arm, *(str(row.get(k, 0)) for k in keys)]))
    return ("\n".join(lines) + "\n").encode()
