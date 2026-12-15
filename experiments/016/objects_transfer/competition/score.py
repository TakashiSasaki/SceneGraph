"""Score only after replaying and byte-checking the frozen candidate lists."""
import argparse
from collections import Counter, defaultdict
import csv
import io
from pathlib import Path

from blind import (OUT, OLD, CAP, CUTS, POLICIES, FORMS, condition, compare_official, freeze,
                   key, need, official, packed, publish, replay, sha, digest, rec)
import matching as m


def load_gold(original):
    lock = official()
    need(sha(replay.TRUTH) == lock["truth"] and sha(Path(m.__file__)) == lock["alignment"],
         "changed labels or matching code")
    refs = {r["id"]: r for r in rec.stream_rows(replay.TRUTH)}
    counts = Counter()
    for ref in refs.values():
        parts = [ref[k] for k in ("present", "absent", "unknown")]
        need(Counter(x for group in parts for x in group) == Counter(rec.LABELS), "ambiguous label partition")
        counts.update({k: len(ref[k]) for k in ("present", "absent", "unknown", "boxes")})
    need(counts == dict(present=72, absent=42, unknown=446, boxes=127), "changed population")
    for name, raw in m.tables(original, refs).items():
        compare_official(name, raw)
    return refs


def image(ref, unit, policy):
    from blind import materialize
    nodes = materialize(unit, policy)["nodes"]
    boxes = ref["boxes"]
    links, best = m.matches(boxes, nodes)
    matches = {t: m.Result(ref["id"], "ok", dict(m.grouped(boxes)), dict(m.grouped(nodes)),
                           set(indices), set(ref["absent"])) for t, indices in links.items()}
    # Pure localization is a separate one-to-one assignment; do not sum it with class-checked matches.
    any_label = [[m.overlap(m.coords(b), m.coords(n)) for n in nodes] for b in boxes]
    geometry = m.assign(any_label, .50)
    need(len(geometry) >= len(links[.50]), "invalid localization count")
    hits = {k: (nodes[j], overlap) for k, (j, overlap) in links[.50].items()}
    by_label = {k: [nodes[i] for i in v] for k, v in m.grouped(nodes).items()}
    selected = unit["selection"][policy]
    return dict(results=matches, by_label=by_label, hits=hits, best=best, geometry=len(geometry),
                selected=selected, unit=unit, known=set(ref["present"]), unknown=set(ref["unknown"]),
                predicted={n["source"]: n for n in nodes})


def reason(node, destination):
    src = node["source"]
    tag = destination["unit"]["states"][src]
    if tag == "below_threshold":
        return "score", None
    if src in destination["selected"]["suppressed"]:
        blocked = destination["selected"]["suppressed"][src]
        return "different_label", destination["predicted"][blocked["by"]]
    if src in destination["predicted"]:
        return "assignment", None
    need(tag in ("accepted", "clip"), "unexpected boundary or NMS change " + tag)
    return "cap", None


def changes(before, after, ref, tag):
    """Which prior assigned candidate disappeared and which gained candidate was absent before?"""
    ident = ref["id"]
    freq = Counter(x["label"] for x in ref["boxes"])
    for j in sorted(before["hits"].keys() ^ after["hits"].keys()):
        gained = j in after["hits"]
        src, dst = (after, before) if gained else (before, after)
        b = ref["boxes"][j]
        n, sim = src["hits"][j]
        reason_tag, other = reason(n, dst)
        competing = bool(dst["best"][j] >= .5)
        yield dict(**tag, id=ident, gt=j+1, label=b["label"], change="gained" if gained else "lost",
                   **m.factors(b, freq[b["label"]]), reason=reason_tag, alternate_overlap=int(competing),
                   source=n["source"], node_score=n["score"], iou=sim, golden=m.rectangle(b),
                   prediction=m.rectangle(n), blocking_source=other["source"] if other else "-",
                   blocking_score=other["score"] if other else "-", blocking_label=other["label"] if other else "-",
                   blocking_state=("present" if other["label"] in src["known"] else
                                   "unknown" if other["label"] in src["unknown"] else "absent") if other else "-")


def compare(group, ref_map, before, after, head, out):
    delta = Counter()
    for ident, ref in ref_map.items():
        a, b = before[ident], after[ident]
        paired = m.paired(a["results"][.5], b["results"][.5])
        for k in ("gain", "loss", "new_absent", "cleared_absent", "complete_gain", "complete_loss"):
            delta[k] += paired[k]
        tag = dict(**head, comparison=group)
        changed = list(changes(a, b, ref, tag))
        need(paired["gain"] + paired["loss"] == len(changed), "changed target accounting")
        for x in changed:
            delta[x["change"]+"_"+x["reason"]] += 1
        out["changes"].extend(changed)
        for k in sorted(set(ref["absent"])):
            x, y = a["by_label"].get(k, []), b["by_label"].get(k, [])
            if bool(x) != bool(y):
                desc, other = reason((x or y)[0], b if x else a)
                out["absent_changes"].append(dict(**tag, id=ident, label=k,
                    change="cleared" if x else "new", before_count=len(x), after_count=len(y),
                    reason_for_first=desc, source=(x or y)[0]["source"],
                    blocking_label=other["label"] if other else "-"))
    metrics = ("gain loss new_absent cleared_absent complete_gain complete_loss lost_score lost_different_label "
               "lost_assignment lost_cap gained_score gained_different_label gained_assignment gained_cap").split()
    out["paired"].append(dict(**head, comparison=group, **{k: delta[k] for k in metrics}))
    return {k: delta[k] for k in metrics[:4]}


def summarize(refs, cases, head, out):
    parts = list(cases.values())
    rows = [v["results"][.5] for v in parts]
    summary = dict(**head, **m.counts(rows))
    summary.update(matched30=sum(len(x["results"][.3].matched) for x in parts),
                   matched70=sum(len(x["results"][.7].matched) for x in parts),
                   geometry50=sum(x["geometry"] for x in parts),
                   known_pairs=sum(len(x["known"] & x["by_label"].keys()) for x in parts),
                   unknown_pairs=sum(len(x["unknown"] & x["by_label"].keys()) for x in parts),
                   unknown_boxes=sum(len(x["by_label"].get(k, [])) for x in parts for k in x["unknown"]),
                   suppressed=sum(len(x["selected"]["suppressed"]) for x in parts),
                   refill=sum(x["selected"]["refill"] for x in parts))
    for k in rec.LABELS:
        out["classes"].append(dict(**head, label=k, **m.counts([v.subset(k) for v in rows]),
            unknown_pairs=sum(k in x["unknown"] and k in x["by_label"] for x in parts),
            unknown_eligible=sum(k in x["unknown"] for x in parts)))
    for i, x in cases.items():
        out["assignments"].append(dict(**head, id=i, geometry50=x["geometry"],
            present=sorted(x["known"] & x["by_label"].keys()),
            unknown=sorted(x["unknown"] & x["by_label"].keys()),
            absent={k: [n["source"] for n in x["by_label"].get(k, [])] for k in sorted(refs[i]["absent"])},
            matched={str(j+1): dict(source=n["source"], iou=sim) for j, (n, sim) in x["hits"].items()}))
    return summary


def run(save):
    prior, blocks = freeze()
    refs = load_gold(prior)
    grouped = defaultdict(dict)
    for x in blocks:
        grouped[x["form"], x["cut"]][x["id"]] = x
    out = defaultdict(list)
    for form in FORMS:
        baseline = {i: image(refs[i], x, "keep") for i, x in grouped[form, 30].items()}
        for cut in CUTS:
            pool = grouped[form, cut]
            need(pool.keys() == refs.keys(), "missing image")
            variants = {p: {i: image(refs[i], x, p) for i, x in pool.items()} for p in POLICIES}
            for policy, cases in variants.items():
                head = dict(condition=condition(form, cut, policy), form=form, score=f"{cut/100:.2f}", policy=policy)
                stats = summarize(refs, cases, head, out)
                stats.update(compare("same_form_030", refs, baseline, cases, head, out))
                if policy != "keep":
                    compare("same_cut", refs, variants["keep"], cases, head, out)
                if policy.endswith("-refill"):
                    compare("vs_fixed", refs, variants[policy[:2]+"-fixed"], cases, head, out)
                out["summary"].append(stats)
    for r in out["summary"]:
        if r["score"] != "0.30" or r["policy"] != "keep":
            continue
        ref, = [t for t in csv.DictReader(io.StringIO((OLD/"summary.tsv").read_text(encoding="utf8")), delimiter="\t")
                if t["scope"] == "all" and t["iou"] == "0.50" and t["condition"] == r["form"]+"-clip1px-24"]
        need(all(str(r[k]) == value for k, value in ref.items() if k not in ("scope", "condition", "iou")),
             "official main score changed")
    for r in out["summary"]:
        baseline = next(t for t in out["summary"] if t["form"] == r["form"] and t["score"] == "0.30"
                        and t["policy"] == "keep")
        need(r["matched"] == baseline["matched"] + r["gain"] - r["loss"]
             and r["absent_emitted"] == baseline["absent_emitted"] + r["new_absent"] - r["cleared_absent"],
             "pair arithmetic")
    files = {name+(".tsv" if name in ("summary", "paired") else ".tsv.gz"): m.encode(rows)
             for name, rows in out.items() if name != "assignments"}
    files["assignments.jsonl.gz"] = b"".join(packed(r)+b"\n" for r in out["assignments"])
    seal = dict(script=sha(Path(__file__)), prediction_lock=sha(OUT/"predictions/lock.json"),
                truth=official()["truth"], scorer=official()["alignment"],
                rows={k: len(v) for k, v in out.items()}, decoded_sha256={k: digest(v) for k, v in files.items()})
    files["receipt.json"] = packed(seal)+b"\n"
    publish(OUT/"scores", files, save)
    print("verified official scores and", seal["rows"], digest(files["receipt.json"]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    run(cli.parse_args().save)
