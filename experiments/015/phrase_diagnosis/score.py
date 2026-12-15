"""Read only dev40 labels after ranking. Do not turn unqueried V03 pairs into negative predictions."""
import argparse
from collections import Counter
import math
from pathlib import Path
from types import SimpleNamespace

from rank import (EXP, OUT, RUN, RANKS, digest, dx, edge_key, key, load, packed, read,
                  require, save_or_check, sha)
import evaluate_core as core
import evaluate_detector as detector

REFERENCE = EXP / "measurements/dev40-v1-detector.json"
CAPS = (1, 3, 6, 12, 24, "all")
GROUPS = ("holding", "person_on", "wearing", "object_on")


def tsv(rows):
    keys = list(rows[0])
    require(all(list(r) == keys for r in rows), "columns differ")
    return ("\t".join(keys) + "\n" + "".join("\t".join(
        "-" if v is None else str(v) for v in r.values()) + "\n" for r in rows)).encode()


def select(order, cap):
    return set(order if cap == "all" else order[:cap])


def chance(n, good, k):
    """Probability of at least one target, sampling non-directed pairs without replacement."""
    k = min(k, n)
    return 1 - math.comb(n-good, k)/math.comb(n, k)


def possible(det):
    return {key(a,b) for a in det["subject"]["matches"] for b in det["object"]["matches"] if a != b}


def assess_edges(gt, det, edges):
    hits, rev, other, _ = core.match(gt, det, edges)
    return dict(edges=len(edges), hit=int(bool(hits)), reverse=int(bool(rev)), other=int(bool(other)),
                relaxed=int(bool(core.match(gt, det, edges, riding=True)[0])))


def details(pair, decision):
    d = int(decision["subject_id"] == pair["local"][1]["id"])
    pred = decision["predicate"]
    scores = pair["scores"]
    forward, nouns, reverse = scores[d][pred], scores[d]["and"], scores[1-d][pred]
    rev, = [e for e in pair["decisions"] if e["subject_id"] == decision["object_id"]
            and e["predicate"] == pred]
    # Numeric differences are diagnostic only when the original assignment was ambiguous.
    def delta(other):
        if forward["score"] is not None and other["score"] is not None:
            return forward["score"] - other["score"]
    return dict(decision=decision, reverse_decision=rev, forward=forward, nouns=nouns, reverse=reverse,
                noun_gap=delta(nouns), reverse_gap=delta(reverse),
                accepted=[r for r in pair["decisions"] if r["reason"]=="accepted"])


def prepare(row, gt, original, baseline):
    require(row["id"] == gt["id"] == original["id"] == baseline["id"], "unpaired image")
    det = core.detect(gt, detector.all_nodes(row["nodes"]))
    require(all(det[k] == baseline[k] for k in ("both", "endpoints", "p", "n")) and
            all(det[k]["matches"] == baseline[k]["matches"] for k in detector.SIDES),
            "endpoint drift")
    targets = possible(det)
    require(bool(targets) == det["both"] and targets <= set(row["pairs"]), "wrong pair set")
    fixed = set(row["subset"])
    require(fixed == select(row["rank"]["hash"], 6), "original pairs")
    groups = [row["subset"][k] for k in row["rank"]["hash"][:6]]
    reproduced = detector.phrases(gt, det, dict(pairs=groups, edges=row["edges"]), "ok")
    require(reproduced == original and original["target_in_subset"] == bool(targets & fixed),
            "V03 score differs")
    row.update(gt=gt, det=det, targets=targets)
    valid = sorted(targets & fixed)
    reasons = []
    target_detail = []
    for k in valid:
        pair = row["subset"][k]
        for decision in core.match(gt, det, pair["decisions"])[0]:
            reasons.append(decision["reason"])
            target_detail.append(dict(id=row["id"], pair=k, predicate=gt["predicate"], group=gt["group"],
                                      **details(pair, decision)))
    first_rank = {a: min((r for r,k in enumerate(row["rank"][a], 1) if k in targets), default=None)
                  for a in RANKS}
    def rule(m):
        return assess_edges(gt, det, row["rules"][m]["edges"])["hit"]
    loss = ("endpoints" if not targets else "selection" if not valid else
            "hit" if original["hit"] else "decision")
    record = dict(id=row["id"], group=gt["group"], subject=gt["subject"]["label"],
                  relation=gt["predicate"], object=gt["object"]["label"],
                  subject_state=baseline["subject"]["result"], object_state=baseline["object"]["result"],
                  pairs=det["p"], target=",".join(sorted(targets)), chosen=",".join(valid),
                  stage=loss, reason=",".join(reasons), reverse=int(original["reverse"]),
                  V01=rule("V01"), V02=rule("V02"), **first_rank)
    return record, target_detail


def comparison(data, arm, cap):
    totals = Counter()
    scores = {m: Counter() for m in ("V01", "V02", "V03")}
    for r in data:
        selected = select(r["rank"][arm], cap)
        base = select(r["rank"]["hash"], cap)
        evaluated = set(r["subset"])
        gt, det = r["gt"], r["det"]
        hits = selected & r["targets"]
        totals["pairs"] += len(selected)
        totals["same_label"] += sum(r["pairs"][k]["same"] for k in selected)
        totals["hash_overlap"] += len(selected & evaluated)
        totals["eligible"] += int(bool(hits))
        totals["gain"] += int(bool(hits) and not base & r["targets"])
        totals["loss"] += int(not hits and bool(base & r["targets"]))
        totals["known"] += int(bool(hits & evaluated))
        totals["unseen"] += int(bool(hits - evaluated))
        totals[gt["group"]] += int(bool(hits))
        totals["random"] += chance(det["p"], len(r["targets"]), len(selected))
        for m in scores:
            edges = r["edges"] if m == "V03" else r["rules"][m]["edges"]
            used = [e for e in edges if edge_key(e) in selected]
            match = assess_edges(gt, det, used)
            scores[m].update(match)
            if m == "V03":
                totals["v03_upper"] += int(bool(match["hit"] or hits - evaluated))
    return dict(arm=arm, k=cap, pairs=totals["pairs"], logical=10*totals["pairs"],
                same_label=totals["same_label"], already_tested=totals["hash_overlap"],
                target_images=totals["eligible"], gain=totals["gain"], loss=totals["loss"],
                **{g: totals[g] for g in GROUPS}, random_expected=round(totals["random"], 4),
                target_tested=totals["known"], target_unseen=totals["unseen"],
                **{f"{m}_{k}": scores[m][k] for m in ("V01", "V02")
                   for k in ("edges", "hit", "other", "relaxed")},
                V03_observed=scores["V03"]["hit"], V03_upper=totals["v03_upper"])


def fixed_comparison(data):
    out, cases = [], []
    for scope in ("all", "hash6", "target3"):
        for m in (("V01", "V02") if scope == "all" else ("V01", "V02", "V03")):
            totals = Counter()
            for r in data:
                chosen = set(r["pairs"] if scope == "all" else r["subset"])
                if scope == "target3":
                    chosen &= r["targets"]
                gt, det = r["gt"], r["det"]
                edges = r["edges"] if m == "V03" else r["rules"][m]["edges"]
                filtered = [e for e in edges if edge_key(e) in chosen]
                totals.update(assess_edges(gt, det, filtered))
                totals["target_images"] += int(bool(chosen & r["targets"]))
                totals["pairs"] += len(chosen)
                totals["pairs_with_edges"] += len({edge_key(e) for e in filtered})
                if scope == "hash6":
                    for k in r["rank"]["hash"][:6]:
                        local = [e for e in filtered if edge_key(e) == k]
                        cases.append(dict(id=r["id"], pair=k, method=m, target=int(k in r["targets"]),
                            predicted=",".join(e["subject_id"]+"-"+e["predicate"]+"-"+e["object_id"] for e in local),
                            **assess_edges(gt, det, local)))
            out.append(dict(scope=scope, method=m, **totals))
    return out, cases


def score(save):
    meta, data = load()
    spec = read(RUN/"manifest.json")["config"]
    require(meta["config"] == digest(spec) and spec["phase"] == "dev40", "wrong split")
    gts, gt_sha = core.targets(SimpleNamespace(config=spec))
    prior = read(REFERENCE)
    require(prior["first_attempt"] and prior["run_id"] == meta["run"]
            and prior["config_sha256"] == meta["config"] and prior["annotations_sha256"] == gt_sha
            and prior["aliases_sha256"] == sha(core.ALIASES)
            and prior["timing"]["V03"]["journal"] == meta["cost"], "wrong baseline")
    images, details_rows = [], []
    for r, gt, previous, baseline in zip(data, gts, prior["v03"]["rows"], prior["rows"]["D00"], strict=True):
        image, detail = prepare(r, gt, previous, baseline)
        images.append(image)
        details_rows.extend(detail)
    budgets = [comparison(data, arm, cap) for arm in RANKS for cap in CAPS]
    comparison_rows, pair_rows = fixed_comparison(data)
    require(len(data) == 40 and len(pair_rows) == 720 and len(details_rows) == 3,
            "wrong development data")
    counts = Counter(i["stage"] for i in images)
    by_group = {g: Counter(i["stage"] for i in images if i["group"] == g) for g in GROUPS}
    gates = Counter()
    for r in data:
        for item in r["subset"].values():
            for decision in item["decisions"]:
                if decision["reason"] == "ambiguous_or_unaligned":
                    triple = details(item, decision)
                    gates["+".join(k for k in ("forward", "nouns", "reverse")
                                   if triple[k]["status"] in ("unaligned", "ambiguous"))] += 1
    files = {"images.tsv": tsv(images), "budgets.tsv": tsv(budgets),
             "fixed.tsv": tsv(comparison_rows), "pairs.tsv": tsv(pair_rows),
             "target.jsonl": b"".join(packed(r)+b"\n" for r in details_rows)}
    info = dict(phase="dev40", program=sha(Path(__file__)), scorer=sha(EXP/"evaluate_detector.py"),
                reference=sha(REFERENCE), annotation=gt_sha, inputs=sha(OUT/"frozen.json"),
                stages=counts, groups=by_group, ambiguous=gates, reasons=prior["v03"]["reason"],
                phrase_scores=prior["v03"]["scores"], files={k: digest(v) for k,v in files.items()})
    save_or_check({**files, "assessment.json": packed(info)+b"\n"}, save)
    print(counts, gates)
    print(files["fixed.tsv"].decode())
    print(tsv([r for r in budgets if r["k"] == 6]).decode())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", action="store_true")
    score(p.parse_args().save)
