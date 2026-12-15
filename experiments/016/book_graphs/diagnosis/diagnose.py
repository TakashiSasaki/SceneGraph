"""Post-hoc, CPU-only analysis of the frozen book-common-v1 search."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import evaluate as original
import book_search as search
from book_search import EPS, METHODS, area, matches, require

LOCKED = HERE.parent / "reports"
REPORT = HERE / "reports"
LEVELS = ("cover", "local25", "local10", "word")
PHOTO = ("none", "other_only", "tie_loss", "score_loss", "first")
STEPS = (*PHOTO[:-1], "no_region", "rank_loss", "miss", "large", "iou", "pass")


def replay():
    """Reproduce the original reports without writing them. Validate ranks before opening gold."""
    plan = search.prepare()
    original.store(search.HERE, {"plan.json":search.packed(plan)+b"\n"}, False)
    original.store(LOCKED, search.retrieve(plan), False)
    original.store(LOCKED, original.score(plan, LOCKED), False)
    records = {(r["condition"], r["image"]):r for r in search.rows(LOCKED/"evidence.jsonl")}
    ranked = search.rows(LOCKED/"rankings.jsonl")
    queries = search.rows(LOCKED/"queries.jsonl")
    refs, _ = original.references(plan)
    require(len(records) == 96 and len(refs) == 24 and len(queries) == len(ranked) == 600, "scope")
    for a, b in plan["identical_terms"]:
        for m in METHODS:
            x, y = (next(r for r in ranked if (r["method"], r["id"]) == (m,q)) for q in (a,b))
            require(dict(x,id=b) == y, "different candidates for same term")
    src = search.Source(search.RUN)
    require(src.pin == search.read(LOCKED/"rank-lock.json")["source"], "different archive")
    pools, origins = {}, []
    for image, ident in plan["images"].items():
        raw = src.raw(ident)
        for m in search.base.REFINE:
            pool = src.pool(m, ident, raw)
            rec = records[m,image]
            nodes = {n["id"]:n for n in pool["nodes"]}
            returned = {n["id"]:n for n in rec["nodes"]}
            require(len(nodes) == len(pool["nodes"]) and len(returned) == len(rec["nodes"]) and
                    all(i in nodes and n["bbox"] == nodes[i]["bbox"] and n["origin"] == nodes[i]["origin"]
                        for i,n in returned.items()), "candidate identity drift")
            for item in pool["trace"]:
                i = item.get("new_id")
                origins.append(dict(method=m, image=image, status=rec["status"], parent=item["origin"],
                                    parent_node=item["old_id"], node=i, duplicate_of=None if i else item["match"],
                                    retained=(i in returned) if i and rec["outcome"] == "ok" else None))
            pools[m,image] = list(nodes.values())
    for left, right in (("R3-Q","R4-Q"),("R4-G","R6-withD-G")):
        for image in plan["images"]:
            a, b = records[left,image], records[right,image]
            require((a["status"],a["nodes"],pools[left,image]) ==
                    (b["status"],b["nodes"],pools[right,image]), "pool/output equivalence changed")
    src.check_pin()
    return refs, records, ranked, queries, pools, origins


def levels(metric):
    # All gates are nested. An IoU hit alone does not imply 60% word coverage.
    c = metric["hit"]
    s = c and metric["box_area"] < .5 - EPS and metric["ratio"] < 25 - EPS
    t = s and metric["ratio"] < 10 - EPS
    return dict(cover=c, local25=s, local10=t, word=t and metric["iou"] >= .5 - EPS)


def qualify(nodes, word):
    hits = {k:[] for k in LEVELS}
    for n in nodes:
        b = n["bbox"]
        for k, ok in levels(dict(original.compare_box(b, word), box_area=area(b))).items():
            if ok:
                hits[k].append(n["id"])
    return hits


def photo_stage(r):
    if not r["returned"]:
        return "none"
    if r["photo_rank"] is None:
        return "other_only"
    if not r["photo1"]:
        return "tie_loss" if r["possible1"] else "score_loss"
    return "first"


def step(photo, regions, level):
    """Outcome at fixed first rank, including the possibility of a lower *same-photo* hit."""
    if photo != "first":
        return photo
    if not regions:
        return "no_region"
    if levels(regions[0])[level]:
        return "pass"
    if any(levels(r)[level] for r in regions[1:]):
        return "rank_loss"
    if not regions[0]["hit"]:
        return "miss"
    return "iou" if level == "word" and levels(regions[0])["local10"] else "large"


def link_stage(rec, offered, kept, linked, text_nodes):
    """Geometry-only opportunity, independent of top photo ranking and word availability elsewhere."""
    if rec["outcome"] != "ok":
        return rec["status"]
    if offered is not None and not offered:
        return "not_offered"
    if not kept:
        return "no_output_box" if offered is None else "omitted"
    if linked:
        return "linked"
    return "other_node" if text_nodes else "no_link"


def volume_evidence(q, ref, region, refs):
    """Only count independently designated other numbers on the same series photograph."""
    if ref["kind"] != "volume" or region["image"] != ref["image"]:
        return None
    peers = [p for p in region["other_queries"] if p != q and refs[p]["kind"] == "volume"
             and refs[p]["image"] == ref["image"] and refs[p]["text"] != ref["text"]]
    return "both" if peers and region["hit"] else "peer" if peers else "own" if region["hit"] else "neither"


def examine(row, r, refs, records, pools):
    m, q, image = r["method"], r["id"], r["image"]
    base = m.removesuffix("+OCR")
    rec = records.get((base,image))
    require((m,q) == (row["method"],row["id"]) and (rec or m == "OCR"), "misaligned method/id")
    expected = next((p for p in row["photos"] if p["image"] == image), None)
    regions = [n for n in r.get("regions", []) if n["target_photo"]]
    target = refs[q]
    top = r.get("region1")
    status = photo_stage(r)
    first = regions[0] if regions else {}
    case = dict(method=m, id=q, term=r["term"], target=image, status=r["target_status"],
                photo=status, first=r["top_photo"], rank=r["photo_rank"], best=r["best"], worst=r["worst"],
                first_tie=r["tied_first"], direct=bool(expected and expected["direct"]) if rec else None,
                ocr=bool(expected and expected["ocr"]) if "OCR" in m else None,
                label_only_nodes=[n["node"] for n in row["label_only"] if n["image"] == image],
                top_node=top and top["node"], origin=top and top["origin"], source=top and top["source"],
                target_first_node=first.get("node"), target_first_ratio=first.get("ratio"),
                target_first_coverage=first.get("cover"), target_first_iou=first.get("iou"),
                alt_only=r.get("alternate_only1"), target_region_count=len(regions) if r["type"] else None,
                other_query_ids=top and top["other_queries"],
                top_volume=volume_evidence(q,target,top,refs) if top else None)
    paths, numbers = [], []
    for k in LEVELS:
        case[k] = step(status, regions, k) if r["type"] else None
    if r["type"]:
        require((case["cover"] == "pass") == r["cover1"] and
                (case["local25"] == "pass") == r["small_hit1"] and
                bool([n for n in regions if n["hit"]]) == r["cover_any"], "legacy mismatch")
        if r["term"].isdigit():
            for i,region in enumerate(r["regions"],1):
                numbers.append(dict(method=m,id=q,term=r["term"],target=image,photo=region["image"],
                                    photo_rank=region["photo_rank"],region_rank=i,top=(i == 1 and region == top),
                                    node=region["node"],hit=region["hit"],source=region["source"],
                                    volume=volume_evidence(q,target,region,refs),
                                    other_queries=region["other_queries"],other_digits=region["other_numbers"],
                                    other_occurrences=region["other_same_word"]))
    if r["type"] == "graph":
        require(rec["status"] == r["target_status"], "wrong target record")
        pool = pools.get((base,image))
        require((pool is not None) == (base in search.base.REFINE), "missing candidate bank")
        offered = qualify(pool, target["bbox"]) if pool is not None else {}
        kept = qualify(rec["nodes"], target["bbox"])
        direct_ids = [n["id"] for n in rec["nodes"] if matches(n["text"],r["term"])]
        require(bool(direct_ids) == case["direct"], "target text mismatch")
        for k in LEVELS:
            linked = [n["node"] for n in regions if levels(n)[k]]
            require(set(linked) <= set(kept[k]) and
                    (pool is None or set(kept[k]) <= set(offered[k])), "unknown box")
            if m == base:
                require(set(linked) == set(kept[k]) & set(direct_ids), "graph link changed")
            paths.append(dict(method=m,id=q,level=k,photo=status,decision=case[k],
                              geometry=link_stage(rec,offered.get(k),kept[k],linked,direct_ids),
                              eligible_in=offered.get(k), eligible_out=kept[k],direct_ids=direct_ids,
                              qualified_links=linked, target_first=bool(regions and levels(first)[k])))
    return case, paths, numbers


def counts(cases, paths):
    for m in METHODS:
        g = [c for c in cases if c["method"] == m]
        require(len(g) == len({c["id"] for c in g}) == 24, "incomplete method")
        c = Counter(r["photo"] for r in g)
        missing = Counter(r["status"] for r in g if r["photo"] == "none")
        for k in (LEVELS if g[0]["cover"] is not None else ["photo"]):
            decisions = Counter(r.get(k) for r in g)
            geo = [p for p in paths if p["method"] == m and p["level"] == k]
            def available(f):
                return sum(bool(p[f]) for p in geo) if geo and geo[0][f] is not None else None
            require(sum(c[f] for f in PHOTO) == 24 and
                    (k == "photo" or sum(decisions[f] for f in STEPS) == 24), "unknown reason")
            yield dict(method=m, level=k, **{f:c[f] for f in PHOTO},
                       **{f:decisions[f] if k != "photo" else None for f in STEPS[4:]},
                       none_by_status=dict(sorted(missing.items())),
                       tie_win=sum(r["photo"] == "first" and r["first_tie"] for r in g),
                       in_boxes=available("eligible_in"), out_boxes=available("eligible_out"),
                       linked=available("qualified_links"), first_on_target=available("target_first"))


def differences(cases):
    index = {(r["method"],r["id"]):r for r in cases}
    for suffix in ("","+OCR"):
        for model in ("Q","G"):
            for a,b in (("R1","R3"),("R1","R4"),("R6-noD","R6-withD")):
                left,right = [x+"-"+model+suffix for x in (a,b)]
                for k in ("photo",*LEVELS):
                    hit = "first" if k == "photo" else "pass"
                    pairs = [(index[left,q],index[right,q]) for m,q in index if m == left]
                    gain = {y["id"]:x[k] for x,y in pairs if x[k] != hit == y[k]}
                    loss = {y["id"]:y[k] for x,y in pairs if x[k] == hit != y[k]}
                    unchanged = sum(x[k] == hit == y[k] for x,y in pairs)
                    require(len(pairs)==24, "incomplete pair")
                    yield dict(before=left, after=right, level=k, kept=unchanged,
                               gained=len(gain), lost=len(loss), neither=24-unchanged-len(gain)-len(loss),
                               gain_from=gain, loss_to=loss)


def trace_hits(cases, origins, records, changes):
    """Follow winners across paired conditions via immutable (parent,old_id) on one image."""
    index = {(r["method"],r["id"]):r for r in cases}
    # Include suppressed merge inputs with value None, distinguish absent parent from suppression.
    relation = {}
    for r in origins:
        scope = r["method"],r["image"]
        key = r["parent"],r["parent_node"]
        bank = relation.setdefault(scope,{})
        require(key not in bank, "duplicate original ID")
        bank[key] = r["node"]
    for (m,i),r in records.items():
        if m.startswith("R1-"):
            relation[m,i] = {(m,n["id"]):n["id"] for n in r["nodes"]}
    for pair in changes:
        a, b = pair["before"], pair["after"]
        if pair["level"] != "cover" or "OCR" in a:
            continue
        for direction, win, fail, changed in (("gain",b,a,pair["gain_from"]), ("loss",a,b,pair["loss_to"])):
            for q, reason in changed.items():
                c = index[win,q]
                i = c["target"]
                winner = next(n for n in records[win,i]["nodes"] if n["id"] == c["top_node"])
                (key,) = [k for k,v in relation[win,i].items() if v == winner["id"]]
                require(c["origin"] == key[0], "wrong original ID")
                other = relation[fail,i]
                candidate = other.get(key)
                rec = records[fail,i]
                node = next((n for n in rec["nodes"] if n["id"] == candidate), None)
                require(not node or node["bbox"] == winner["bbox"], "parent box changed")
                state = ("not_in_input" if key not in other else "merged_out" if not candidate else
                         rec["status"] if rec["outcome"] != "ok" else "omitted" if not node else
                         "still_matches" if matches(node["text"], c["term"]) else
                         "other_text" if node["text"].strip() else "empty_text")
                yield dict(before=a,after=b,change=direction,id=q,term=c["term"],image=i,
                           parent=key[0],parent_node=key[1],winner=win,winner_node=winner["id"],
                           winner_text=json.dumps(winner["text"],ensure_ascii=False),
                           comparison=fail,decision=reason,status=rec["status"],node=candidate,state=state,
                           text=json.dumps(node["text"],ensure_ascii=False) if node else None)


def table(rows):
    rows = list(rows)
    text = io.StringIO(newline="")
    writer = csv.writer(text, delimiter="\t", lineterminator="\n")
    writer.writerow(rows[0])
    for row in rows:
        require(row.keys() == rows[0].keys(), "unequal columns")
        writer.writerow(["-" if v is None else json.dumps(v,ensure_ascii=False,separators=(",",":"))
                         if isinstance(v,(dict,list)) else v for v in (row[k] for k in rows[0])])
    return text.getvalue().encode()


def build():
    refs, records, ranked, queries, pools, origins = replay()
    cases, paths, numbers = [], [], []
    for row, q in zip(ranked, queries, strict=True):
        case, checks, digits = examine(row,q,refs,records,pools)
        cases.append(case)
        paths.extend(checks)
        numbers.extend(digits)
    require(len(paths) == 20 * 24 * len(LEVELS), "missing graph diagnosis")
    changes = list(differences(cases))
    files = {name+".tsv":table(rows) for name,rows in (
        ("cases",cases), ("paths",paths), ("numbers",numbers), ("origins",origins),
        ("counts",counts(cases,paths)), ("differences",changes),
        ("matched",trace_hits(cases,origins,records,changes)))}
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true",help="create missing tables only")
    args = parser.parse_args()
    output = build()
    original.store(REPORT,output,args.save)
    print("Verified", {name:len(data.splitlines())-1 for name,data in output.items()})
