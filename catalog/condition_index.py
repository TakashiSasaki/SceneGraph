"""Crosswalk frozen 015/016 ledgers to inputs, outcomes and related analyses."""
from collections import Counter, defaultdict
import gzip
import posixpath

import condition_proof as proof
from condition_proof import FOLDER, REQ, STATUS, TASKS, check, table

REG = "experiments/016/coverage_plan/"
LATER = REG + "reports/progress-06/12/ledger.tsv"
GOALS = REG + "requirements.tsv"
GRID = "experiments/016/conditions.tsv"
CORE = "experiments/015/conditions.tsv"
SUPPORT = "reproduce/inventory/requery/box/summary.tsv"
NEEDED = (REQ, STATUS, TASKS, LATER, GOALS, GRID, CORE, SUPPORT)
SAFE = {"ok", "empty"}
OUTCOMES = ("ok", "empty", "partial", "failure", "upstream_failed", "not_selected")
BASE_FIELDS = ("experiment", "id", "population", "family", "option", "status", "evidence")
MORE = ("line", "design", "design_line", "cohort", "planned_images", "catalog_id",
        "kind", "command", "task", "field", "detail", "controls", "models", "nodes",
        "relation_model", "method", "solo_method", "original_seven", "expected", "usable",
        "paired", *OUTCOMES, "attempts", "shared", "different_views", "packages", "keyframes",
        "recognition", "index", "ranker", "previous", "supplement", "goals", "questions",
        "followup", "new_source", "new_line", "new_method", "new_frames",
        "new_nonempty", "new_note", "studies")


def indexed(rows, key):
    loc = {row[key]: (i, row) for i, row in enumerate(rows, 2)}
    check(len(rows) == len(loc), "duplicate " + key)
    return loc


def upright(line):
    return {k: line.get(k, "") for k in (*BASE_FIELDS, *MORE)}


def still_route(spec):
    f, phase, cmd = (spec[k] for k in ("family", "phase", "command"))
    normal = {"smoke": "batches", "dev8": "batches", "dev40": "dev", "test": "test"}
    if cmd in ("gate", "followup"):
        return "gaps generalize", "registry dataset"
    if cmd == "human":
        return "negatives gaps", "neg public-audit review"
    if phase in ("time8", "time_test"):
        return "cost", "time workload"
    if phase in ("blank", "legacy", "gold"):
        if phase == "gold":
            return "direction input", "controls gold aux-raw"
        return "negatives dino", "controls aux-raw"
    first = "extend" if cmd == "test-extra" else normal[phase]
    if f.startswith("D"):
        if f == "D07":
            return "tiles dino", first + " tile detector"
        return "dino dino-words", first + " detector dino"
    if f.startswith("BUD"):
        return "budget cost", first + " time extra"
    if f in ("H01", "H02", "T01") or f.startswith("V"):
        return "relay add", first + " factor extra"
    if f.startswith(("H", "T")):
        return "add all-models", first + " extra factor"
    if f.startswith("X") or f == "input":
        return "qwen gemma format", first + " solo plain"
    check(f == "core", "unmapped 015 family " + f)
    return "still add relay", first + " overview factor"


def condition_goals(r):
    stage = r["stage"]
    specific = {"frames": "K02 K04 E01", "query-time": "S03 G04", "capture": "K01 G02",
                "frame-recheck": "K03", "scope": "R04 E01", "box": "R04 E01", "reading": "R05",
                "pairs": "R06 H02", "singletons": "R07", "track": "H01 R07",
                "time": "H04 H03", "diagnostic": "E04"}
    if stage in specific:
        return specific[stage]
    if stage == "search":
        return {"I0":"S01 S05", "I1":"S01 S05", "I2":"S02 S01", "I3":"S01 H02",
                "I4":"S02 S01", "I5":"S03"}[r["index"]]
    check(stage == "record", "unmapped 016 stage " + stage)
    if r["recognition"] == "R5" or "staged" in r["variant"]:
        return "R02 R04"
    if r["recognition"] in ("R3", "R4"):
        return "R03 R01"
    return "R01 E01"


def unique(items):
    return " ".join(dict.fromkeys(items))


def routes(ids, goalmap):
    def collect(field):
        return unique(token for gid in ids.split() for token in goalmap[gid][field].split())
    return collect("questions"), collect("studies")


def major_goals(blobs, links, questions, studies):
    by = indexed(links, "id")
    definitions = indexed(table(blobs[GOALS]), "ID")
    check(definitions.keys() == by.keys() and len(by) == 32, "requirement mapping")
    for key, (i, req) in definitions.items():
        group = by[key][1]
        check(set(group["studies"].split()) <= studies.keys() and
              set(group["questions"].split()) <= questions.keys(), "unknown study or question " + key)
        yield dict(id=key, purpose=req["判定したいこと"], priority=req["優先"],
                   source=GOALS, line=i, original_scope=req["現在確認可能な範囲"],
                   original_gap=req["未達部分"], guidance=group["guidance"],
                   questions=group["questions"], studies=group["studies"])


def followup(r, support):
    # Only mapped if the same input and method have a new report. The generic
    # I5 retrieval protocol also uses other anchors, so the pilot is contextual.
    if r["split"] != "development":
        return {}
    if r["stage"] == "query-time" and r["index"] == "I6" and r["keyframes"] == "K3":
        method = "I6-" + r["variant"].removesuffix("-only")
        scope = "開発1問・全編"
        note = "箱の1問で全コマを確認。空でない応答は正解物品・経路の正しさを示さない。"
    elif r["condition_id"] in {"development/search/K2/R1/" + m + "-one/I5/lexical" for m in "QG"}:
        method = "I5-" + r["variant"][0]
        scope = "関連する予備試験"
        note = "箱の1問で前後の区間を再確認。アンカー選択と再判定のモデルは別の要因。全条件への適用は未確認。"
    else:
        return {}
    n, row = support[method]
    check(int(row["frames"]) == (570 if method.startswith("I6") else 150)
          and 0 <= int(row["nonempty"]) <= int(row["success"]) <= int(row["frames"]),
          "unexpected requery scope")
    return dict(followup=scope, new_source=SUPPORT, new_line=n, new_method=method,
                new_frames=row["frames"], new_nonempty=row["nonempty"], new_note=note)


def video(hist, blobs, goalmap):
    results = indexed(table(blobs[LATER]), "condition_id")
    registered = indexed(table(blobs[GRID]), "condition_id")
    support = indexed(table(blobs[SUPPORT]), "method")
    check(set(hist) == registered.keys() == results.keys(), "mismatched 016 keys")
    for key, prev in hist.items():
        pos, r = results[key]
        loc, spec = registered[key]
        check(all(r[k] == v for k, v in spec.items()) and
              [prev[k] for k in ("population", "family", "option", "status", "evidence")] ==
              [r["split"], r["stage"], r["variant"], r["判定06"], LATER], "changed " + key)
        ids = condition_goals(spec)
        qs, studies = routes(ids, goalmap)
        if spec["split"] == "independent":
            qs = unique(["gaps", *qs.split()])
            studies = unique(["capture", "coverage", *studies.split()])
        update = followup(r, support)
        yield upright(dict(prev, line=pos, design=GRID, design_line=loc, cohort=spec["split"],
                           keyframes=r["keyframes"], recognition=r["recognition"], index=r["index"],
                           ranker=r["ranker"], previous=r["判定05"], goals=ids, supplement=r["補足06"],
                           questions=qs, studies=studies, **update))


def paired_sample(spec, samples):
    def usable(k):
        return {r["image_id"] for r in samples[k] if r["status"] in SAFE}
    own = usable(spec["key"])
    paired = own.copy()
    for target in spec["controls"].split("|"):
        if target:
            other = spec["phase"] + "/" + target
            check(other in samples, "missing control " + other)
            paired &= usable(other)
    return own, paired


def evidence_link(x, loc, spec, root_map, proofs, refs, eligible, assets):
    root, journal = proof.origin(x, spec["command"], root_map)
    aid = x["attempt"]
    if aid:
        row = proofs[aid]
        linked = refs[aid]
        selections = unique(k + "=" + v for k, v in linked)
        path = root + "/raw/" + aid[:2] + "/" + aid + "/output.json"
        source = "output"
    elif x["status"] == "not_selected":
        source, path = "excluded", "-"
    elif x["status"] == "upstream_failed":
        source, path = "upstream", root + "/tasks.jsonl"
    else:
        check(root.endswith("/blank-v1") and not x["event"], "unexpected report " + x["key"])
        source, path = "report", root + "/report.json"
    if not aid:
        linked, selections = [], ""
        row = dict.fromkeys(proof.PROOF_FIELDS, "")
        row["package"] = journal
    payload = row["payload"]
    raw = path.removesuffix("output.json") + payload if payload and payload != "-" else ""
    packages = unique(n for n in (journal, row["package"], row["raw_package"]) if n and n != "-")
    check(set(packages.split()) <= assets, "unavailable output package")
    return dict(key=x["key"], image_id=x["image_id"], status=x["status"],
                usable=int(x["status"] in SAFE), paired=int(x["image_id"] in eligible),
                outcome=x["outcome"], source=source, task_id=x["task_id"], event=x["event"],
                attempt=aid, references=len(linked), different_views=int(len({v for k,v in linked}) > 1),
                also_used=selections if len(linked) > 1 else "",
                evidence_line=loc, journal=journal, packages=packages, output_path=path,
                raw_path=raw, **{k:row[k] for k in proof.PROOF_FIELDS[1:]})


def still(hist, blobs, registrations, assets, files):
    tasks = table(blobs[TASKS])
    status = indexed(table(blobs[STATUS]), "key")
    definitions = indexed(table(blobs[REQ]), "key")
    core = indexed(table(blobs[CORE]), "condition_id")
    root_map = proof.roots(registrations)
    trials = proof.by_attempt(tasks)
    proofs = {k:r for k, (_, r) in indexed(table(gzip.decompress(proof.FIXTURE.read_bytes())), "attempt").items()}
    check(trials.keys() == proofs.keys(), "attempt coverage")
    check(len(core) == 36 and hist.keys() == definitions.keys() == status.keys(), "015 requirements")
    paired, groups, refs = {}, defaultdict(list), defaultdict(list)
    for row in tasks:
        key = row["key"]
        check(key in status and row["status"] in OUTCOMES, "unknown condition or image state")
        groups[key].append(row)
        if row["attempt"]:
            refs[row["attempt"]].append((key, row["status"]))
    for key, (_, spec) in definitions.items():
        samples = groups[key]
        ids = {x["image_id"] for x in samples}
        counts = Counter(x["status"] for x in samples)
        r = status[key][1]
        check(len(samples) == len(ids) == int(r["expected"]) and
              all(counts[name] == int(r[name]) for name in OUTCOMES), "image counts " + key)
        if samples:
            usable, paired[key] = paired_sample(spec, groups)
            check(len(samples) == int(spec["expected_images"]) and len(usable) == int(r["usable"])
                  and len(paired[key]) == int(r["paired"]), "eligible pairs " + key)
        else:
            check(r["status"] in ("manual_check", "review_pending"), "no image records for " + key)
    links = [evidence_link(x, i, definitions[x["key"]][1], root_map, proofs, refs,
                           paired[x["key"]], assets) for i, x in enumerate(tasks, 2)]
    items = defaultdict(list)
    for x in links:
        items[x["key"]].append(x)
    rows = []
    for key, previous in hist.items():
        n, r = status[key]
        i, spec = definitions[key]
        check([previous[f] for f in ("population","family","option","status","evidence")] ==
              [spec["phase"], spec["family"], spec["condition"], r["status"], STATUS]
              and all(spec[k] == r[k] for k in ("kind", "command")), "015 " + key)
        extra = {k:r[k] for k in ("expected", "usable", "paired", *OUTCOMES)}
        extra.update({k:spec[k] for k in ("catalog_id","kind","command","task","field","detail","controls")})
        if spec["condition"] in core:
            target = core[spec["condition"]][1]
            extra.update({k:target[k] for k in ("models","nodes","relation_model","method",
                                               "solo_method","original_seven")})
        elif spec["family"] == "core":
            raise ValueError("unknown core " + key)
        source = posixpath.normpath("experiments/015/" + spec["source"])
        check(source in files, source)
        qs, studies = still_route(spec)
        selected = items[key]
        distinct = {x["attempt"] for x in selected if x["attempt"]}
        check(len(distinct) == sum(bool(x["attempt"]) for x in selected), "duplicate within " + key)
        names = unique(k for x in selected for k in x["packages"].split())
        rows.append(upright(dict(previous, line=n, design=REQ, design_line=i, cohort=spec["population"],
                             planned_images=spec["expected_images"], attempts=len(distinct),
                             shared=sum(x["references"] > 1 for x in selected),
                             different_views=sum(x["different_views"] for x in selected),
                             packages=names, questions=qs, studies=studies, supplement=source, **extra)))
    return rows, links


def join(conditions, blobs, registrations, assets, files, questions, studies, goal_routes):
    goals = list(major_goals(blobs, goal_routes, questions, studies))
    goalmap = {r["id"]: r for r in goals}
    by = {x["id"]: x for x in conditions}
    check(len(conditions) == len(by) == 1218, "historical condition IDs")
    subset = lambda n: {key:x for key,x in by.items() if x["experiment"] == n}
    rows, links = still(subset("015"), blobs, registrations, assets, files)
    rows.extend(video(subset("016"), blobs, goalmap))
    for r in rows:
        check(set(r["studies"].split()) <= studies.keys() and
              set(r["questions"].split()) <= questions.keys(), "unmapped " + r["id"])
    check([x["id"] for x in rows] == list(by), "changed order")
    return rows, links, goals
