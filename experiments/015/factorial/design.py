"""Prospective dev40 2 x 2 design. Registry metadata only, no outcomes or models."""
from collections import Counter
import csv
from itertools import combinations
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP))
import evaluate_core as ec
import evaluate_extras as ee
from catalog import FIXED

CORE = {c["condition_id"]: c for c in FIXED}
GROUPS = ("solo", "with-D", "three")
CELLS = ("neither", "recall", "errors", "both")
REGISTRY = EXP/"coverage_plan/requirements.tsv"


def require(test, message):
    if not test:
        raise ValueError(message)


def registry():
    with REGISTRY.open(encoding="utf8", newline="") as f:
        dev = [r for r in csv.DictReader(f, delimiter="\t") if r["phase"] == "dev40"]
    cells = {r["key"] for r in dev if r["command"] == "followup"}
    expected = {f"dev40/{g}-{c}" for g in GROUPS for c in CELLS}
    require(cells == expected, "unexpected followup ledger")
    arms = {}
    for r in dev:
        if r["family"] != "core" and r["command"] not in ("solo", "mix"):
            continue
        code = r["condition"]
        require(code not in arms and r["task"].split("/")[1] == code.partition(":")[0]
                and r["task"].endswith("/{id}"), "graph ledger mismatch " + code)
        arms[code] = r
    require(len(CORE) == 36 and CORE.keys() <= arms.keys(), "missing core arm")
    return arms


def scope(code):
    if code in CORE:
        return {"Q":"solo", "G":"solo", "Q+D":"with-D", "G+D":"with-D",
                "Q+G+D":"three", "Q+G":"two"}[CORE[code]["models"]]
    family = code.split("-")[0]
    if family.startswith("X"):
        return "solo"
    if family.startswith("H"):
        return "own-view" if code.endswith(":own") else "with-D"
    if family == "T03":
        return "two" if "-noD" in code else "three"
    return "control"


def exclusion(row):
    c, family = row["condition"], row["family"]
    if row["population"] != "dev40" or row["expected_images"] != "40":
        return "different_population"
    if family in ee.NO_RELATION:
        return "no_relation"
    if family.startswith("V"):
        return "geometry_control"
    if family.startswith("BUD"):
        return "budget_control"
    if family in ee.PAIR_SAMPLE | {"X05"} or (family == "X09" and not c.endswith("-full")):
        return "restricted_sample"
    if family == "X12" and ("-S3-" in c or row["task"].startswith("graph/")):
        return "restricted_sample" if "-S3-" in c else "individual_repeat"
    if family == "H12" and c.endswith("-source"):
        return "source_breakdown"
    return ""


def contrasts(arms):
    pairs = ec.contrasts(CORE)
    for pair, labels in ee.contrasts(arms).items():
        pairs.setdefault(pair, []).extend(labels)
    rows = []
    for (a, b), labels in sorted(pairs.items()):
        g = scope(b)
        why = exclusion(arms[a]) or exclusion(arms[b])
        if a in ("A-OQD-PQ","A-OGD-PG") and b == "H03-"+a[-1]+"-iou80":
            why = "same_merge_policy"
        if not why and g not in GROUPS:
            why = "control_target"
        if not why and g == "solo" and scope(a) != "solo":
            why = "mixed_baseline_for_solo"
        if not why and g == "with-D" and scope(a) in {"two", "three"}:
            why = "other_vlm_in_baseline"
        rows.append(dict(group=g, base=a, change=b, factors="|".join(sorted(set(labels))),
                         selection=why or "eligible"))
    return rows


def recipe(code):
    """Only compose axes with a known mapping. Missing mapping is not evidence of incompatibility."""
    if code in CORE:
        c = CORE[code]
        return dict(family="core", nodes=c["nodes"], judge=c["relation_model"], method=c["method"])
    if code.startswith("H05-"):
        _, model, box, crop = code.split("-")
        return dict(family="H05", model=model, box=box, crop=crop)
    if code.startswith("T03-"):
        _, model, v = code.split("-", 2)
        method = v.partition(":")[2] if ":" in v else v if v.endswith("-agree") else "adjudicate"
        return dict(family="T03", model=model, D=not v.startswith("noD"), method=method)
    return None


def merge_axes(a,b,c):
    """H03 cap/IoU, H10 source and H12 pair selection can vary on H02-P."""
    for m in "QG":
        if a not in (f"A-O{m}D-P{m}",f"H03-{m}-iou80"):
            continue
        settings = {}
        for code in (b,c):
            if code.startswith(f"H03-{m}-plus"):
                field = "cap"
            elif code.startswith(f"H03-{m}-iou"):
                field = "iou"
            elif code.startswith(f"H10-{m}-"):
                field = "source"
            elif code.startswith(f"H12-{m}-"):
                field = "pairs"
            else:
                return
            if field in settings:
                return "conflicting_axes", "", field
            settings[field] = code.split("-")[-1]
        if settings.get("iou") == "iou80":
            return "same_reference", "", "H03-iou80-is-H02-policy"
        name = "candidate-" + m + "-" + "-".join(settings[k] for k in sorted(settings))
        return "subset_pairs", name, "merge_then_pairs|" + "|".join(sorted(settings))


def compose(a, b, c, arms):
    adjusted = merge_axes(a,b,c)
    if adjusted:
        return adjusted
    r, s, t = [recipe(x) for x in (a,b,c)]
    if a in CORE and b in CORE and c in CORE and all(scope(x)=="solo" for x in (a,b,c)):
        # A full Q/G swap changes both stages together, not the candidate method.
        model = CORE[a]["models"]
        if CORE[b]["models"] != model or CORE[c]["models"] != model:
            swap, other = (b,c) if CORE[b]["models"] != model else (c,b)
            if CORE[swap]["solo_method"] == CORE[a]["solo_method"] and CORE[other]["models"] == model:
                code = next(k for k,v in CORE.items() if v["models"]==CORE[swap]["models"]
                            and v["solo_method"]==CORE[other]["solo_method"])
                return "registered", code, "swap_entire_solo_pipeline"
    if None in (r,s,t) or not r["family"] == s["family"] == t["family"]:
        # These complete candidate builders replace each other. Composing them
        # would require a new order, tie-break and conflict rule.
        builders = {"H03","H04","H05","H06","H07","H08","H09","H10"}
        if all(x.split("-")[0] in builders for x in (b,c)):
            return "spec_needed", "", "candidate_order_and_conflict_policy"
        if any(x.startswith("H12") for x in (b,c)):
            return "spec_needed", "", "pair_sample_on_changed_pool"
        return "spec_needed", "", "different_or_unmapped_recipes"
    left, right = [{k for k in r if r[k] != v[k]} for v in (s,t)]
    if left & right:
        return "conflicting_axes", "", "|".join(sorted(left & right))
    prod = {**r, **{k:s[k] for k in left}, **{k:t[k] for k in right}}
    existing = [code for code in arms if recipe(code) == prod]
    require(len(existing) <= 1, "ambiguous composition")
    if existing:
        return "registered", existing[0], ""
    if prod["family"] == "core":
        m, nodes, method = prod["judge"], prod["nodes"], prod["method"]
        if method in ("verify", "text") and nodes == "J"+m:
            if method == "verify":
                return "derive_verify", "candidate-J"+m+"-verify", f"C-F{m}|B-J{m}-P{m}"
            return "new_text", "candidate-J"+m+"-text", f"{m}/description|J{m}"
        if method in ("F","P"):
            return "new_link", f"candidate-{nodes}-{method}{m}", f"{nodes}|{method}|{m}"
    return "spec_needed", "", str(prod)


def checked_composition(g, a, b, c, arms):
    action, name, detail = compose(a,b,c,arms)
    if action == "registered" and scope(name) != g:
        return "group_change", name, f"{g}->{scope(name)}"
    return action,name,detail


def prospective(rows, arms):
    options = {}
    for x in rows:
        if x["selection"] == "eligible":
            options.setdefault((x["group"],x["base"]), []).append(x["change"])
    for (g,a), changes in sorted(options.items()):
        for b,c in combinations(sorted(changes), 2):
            action, name, detail = checked_composition(g,a,b,c,arms)
            yield dict(group=g, base=a, change1=b, change2=c, action=action, both=name,
                       detail=detail, purpose="prospective_only")


def rank(rows, group, stats):
    """No ranking on incomplete denominators. Unknown is retained, never classified as false."""
    pool = [x for x in rows if x["selection"] == "eligible" and x["group"] == group]
    require(pool, "no candidate changes for " + group)
    codes = {x[key] for x in pool for key in ("base", "change")}
    if not all(c in stats and stats[c]["pending"] == 0 for c in codes):
        return None, None, "await_dev40"
    def choose(metric, omit=""):
        def value(x):
            delta = stats[x["change"]][metric] - stats[x["base"]][metric]
            return delta if metric == "hits" else -delta
        candidates = sorted((x for x in pool if x["change"] != omit),
                            key=lambda x: (-value(x), x["change"], x["base"]))
        if candidates:
            x = candidates[0]
            return dict(base=x["base"], change=x["change"], delta=value(x))
    left = choose("hits")
    if any(stats[c]["unreviewed"] for c in codes):
        return left, None, "await_review"
    if not any(stats[c].get("predicted",1) for c in codes):
        return left, None, "no_reviewable_predictions"
    right = choose("errors", left["change"])
    return left, right, "ranked" if right else "no_distinct_error_change"


def cells(rows, arms, stats):
    for group in GROUPS:
        left, right, state = rank(rows, group, stats)
        choices, reason = {}, ""
        if left and right:
            if left["base"] != right["base"]:
                state, reason = "no_common_control", left["base"] + "|" + right["base"]
            else:
                a, b, c = left["base"], left["change"], right["change"]
                state, d, reason = checked_composition(group,a,b,c,arms)
                choices = dict(neither=a, recall=b, errors=c, both=d)
        used = {x[k] for x in (left,right) if x for k in ("base","change")}
        warnings = [k for k in ("unknown","failed_images") if any(stats[c][k] for c in used)]
        if any(x and x["delta"] <= 0 for x in (left,right)):
            warnings.append("nonpositive_delta")
        for cell in CELLS:
            yield dict(key=f"dev40/{group}-{cell}", group=group, cell=cell, state=state,
                       recall_base=(left or {}).get("base",""), recall_change=(left or {}).get("change",""),
                       recall_gain=(left or {}).get("delta",""), errors_base=(right or {}).get("base",""),
                       errors_change=(right or {}).get("change",""), errors_reduced=(right or {}).get("delta",""),
                       condition=choices.get(cell,""), reason=reason, caution="|".join(warnings),
                       expected_images=40)


def describe(arms, rows):
    possible = list(prospective(rows,arms))
    eligible = [r for r in rows if r["selection"] == "eligible"]
    return dict(arm_count=len(arms), eligible_arms=len({r[k] for r in eligible for k in ("base","change")}),
                pair_count=len(rows), eligible_pairs=Counter(r["group"] for r in eligible),
                pair_screen=Counter(r["selection"] for r in rows), prospective_pairs=len(possible),
                plans=Counter(p["action"] for p in possible))
