"""Independent CPU audit of 016 render inputs, mask geometry and recognition outputs."""
import argparse
from collections import Counter, defaultdict
import gzip
from itertools import combinations
import re

from reference import DATA, EXP, HERE, ROOT, RUNS, base, catalog, digest, lines, packed, part, partition, read, require, sample, sha, write, stream_rows
from records import Source
from scoring import identity, oracle, score

CONTROL = "visible-oracle"
DETECTORS = ("R2-D", "R2-geo", "R2-low", "R2-cap12")
SCOPES = {"pilot": RUNS[:1], "rest": RUNS[1:], "all": RUNS}
SCRIPTS = [HERE / name for name in ("audit.py", "reference.py", "scoring.py")] + [
    EXP / name for name in ("local_compare/records.py", "recognition.py")]


def rest_seal(sampling, src, frames):
    root = DATA / "canonical"
    seal = read(root / "complete.json")
    require(sha(root / "complete.json") == sampling["seal"] and seal["total"] == 144
            and seal["parent"] == sha(DATA / "complete.json")
            and seal["inputs"] == sha(root / "inputs.jsonl")
            and seal["receipts"] == sha(root / "receipts.jsonl"), "bad rest seal")
    canonical = list(stream_rows(root / "inputs.jsonl"))
    receipts = list(stream_rows(root / "receipts.jsonl"))
    require([r["id"] for r in canonical] == sorted(frames) and len(receipts) == len(frames)
            and [r for r in canonical if r["clip_id"] != "r22"] == list(src.sources.values()), "bad canonical set")
    for row, receipt in zip(canonical, receipts, strict=True):
        require(receipt == read(DATA / (row["id"] + ".receipt.json")) and all(
            row[k] == receipt[k] for k in ("id","frame_id","clip_id","t_ms","sha256","path")),
            "canonical source differs from renderer")


def open_runs(frames, scope):
    inputs = {}
    config = {}
    for name in SCOPES[scope]:
        src = Source(name)
        sample_file = src.folder / "sampling.json"
        sampling = read(sample_file)
        expected = "pilot" if name == RUNS[0] else "rest"
        require(sampling["group"] == expected and sampling["plan"] == digest(read(DATA / "plan.json"))
                and sampling["stage"] == "development" and src.cfg["dataset"] == "render3d"
                and sampling["sources"] == digest(src.cfg["sources"])
                and src.cfg["selection"] == "fixed_" + digest(sampling)[:16], "changed sampling " + name)
        require(all(r["id"] in src.sources and r["condition"] in src.cfg["conditions"] for r in src.pred.values()),
                "prediction outside declared inputs")
        if name == RUNS[1]:
            rest_seal(sampling, src, frames)
        config[name] = dict(fp=src.fp, sampling=sha(sample_file), source_count=len(src.sources),
                            code=src.cfg["code"], assets=digest(src.cfg["assets"]))
        inputs[name] = src
    partition(frames, [(name, list(arc.sources)) for name, arc in inputs.items()])
    if len(inputs) == 2:
        a, b = inputs.values()
        require(all(a.cfg[key] == b.cfg[key] for key in ("assets","conditions","queries","code")),
                "incompatible run recipes")
    return {k: arc for arc in inputs.values() for k in arc.sources}, config


def prediction(src, frame, c, snapshot=None):
    """On replay, ignore any rows published since the original observation, never a changed row."""
    ident = frame["meta"]["id"]
    tid = c + "/" + ident
    require(src.sources[ident] == frame["source"] and c in src.cfg["conditions"], "incompatible source " + tid)
    if snapshot is not None and tid not in snapshot:
        return None, None
    if tid not in src.pred and snapshot is None:
        return None, None
    row = src.row(tid)
    raw = src.raw(ident)
    if c.startswith("R1-") or c == "R2-D":
        src.verify_parent(tid, raw)
    elif c in base.REFINE:
        src.pool(c, ident, raw)
    elif c.startswith("R2-") and row["outcome"] == "ok":
        det = src.verify_parent("R2-D/" + ident, raw)
        require(det["outcome"] == "ok", "detector source unavailable")
        upstream = src.tasks[tid]["parent_task_ids"]
        require(upstream == src.tasks[det["task_id"]]["parent_task_ids"], "detector sequence")
        nodes, _ = base.detector_nodes([src.evidence(t)[1] for t in upstream],
                       threshold=.20 if c == "R2-low" else .30, cap=12 if c == "R2-cap12" else None)
        expected = base.geometry(nodes) if c == "R2-geo" else []
        require(nodes == row["nodes"] and expected == row["edges"], "detector reprocessing " + tid)
    elif c.startswith("R0-") and row["outcome"] == "ok":
        req, obj, _, _ = src.evidence(tid)
        require(req == base.v.request(c[-1],base.DESCRIBE,raw) and row["text"] == obj["text"]
                and obj["response_sha256"], "caption mismatch")
    task = src.tasks[tid]
    fingerprint = digest(dict(prediction=row, task=task, artifacts=[
        src.art[a]["sha256"] for a in task.get("output_artifact_ids", [])]))
    if snapshot is not None:
        require(snapshot[tid] == fingerprint, "published row or artifact changed " + tid)
    return row, fingerprint


def summarize(records):
    by_group, by_scene = defaultdict(Counter), defaultdict(Counter)
    outcomes, counts, labels = Counter(), Counter(), Counter()
    rejected = Counter()
    for r in records:
        outcomes[r["outcome"]] += 1
        counts.update(r["counts"])
        for name, z in r["breakdown"].items():
            by_group[name].update(z)
        m = r["meta"]
        for key in ("scene", "clip_id", "phase", "view"):
            by_scene[key + "/" + str(m[key])].update(r["breakdown"]["all"])
        for ent in r["details"]:
            if ent["prediction"] is not None:
                labels[ent["category"] + " -> " + ent["label"]] += 1
        rejected.update(n["label"] for n in r["leftovers"])
    c = records[0]["condition"]
    capabilities = dict(localization=not c.startswith("R0-"), linked_code=not c.startswith(("R0-", "R2-")),
                        direct_relationship=c == "R2-geo" or not c.startswith(("R0-","R2-")),
                        geometric_hypothesis_only=c == "R2-geo", cross_view_model_identity=False)
    return dict(outcomes=outcomes, counts=counts, groups=dict(by_group), strata=dict(by_scene),
                capabilities=capabilities,
                instances=identity(records), labels=labels, unmatched_labels=rejected)


def paired(records):
    """Use a common success set; retain failures, missing statuses and evidence for every contrast."""
    comparisons = {}
    names = [k for k in records if k != CONTROL and not k.startswith("R0-")]
    for left, right in combinations(names, 2):
        states = Counter()
        pos, typed, items = Counter(), Counter(), Counter()
        for a, b in zip(records[left], records[right], strict=True):
            require(a["meta"] == b["meta"], "unpaired frame")
            states[a["outcome"] + "/" + b["outcome"]] += 1
            if not (a["ready"] and b["ready"]):
                continue
            for x,y in zip(a["details"], b["details"], strict=True):
                require(x["instance"] == y["instance"] and x["eligible"] == y["eligible"], "unpaired ground truth")
                if x["eligible"]:
                    for key, target in (("prediction",pos), ("typed_prediction",typed)):
                        tag = ("both" if x[key] and y[key] else "left" if x[key] else
                               "right" if y[key] else "neither")
                        target[tag] += 1
                        if key == "prediction" and x["role"] == "item":
                            items[tag] += 1
        comparisons[left + "/" + right] = dict(outcomes=states, position=pos, typed=typed, item_position=items)
    return comparisons


def evaluate(scope, conditions, verify_exr=False, snapshot=None):
    frames, specs = catalog()
    require(len(conditions) == len(set(conditions)) and all(c in base.CONDITIONS for c in conditions),
            "duplicate or unsupported conditions")
    keys = sorted(k for name in SCOPES[scope] for k in part(frames, name))
    arcs, config = open_runs(frames, scope) if conditions else ({}, {})
    records = defaultdict(list)
    refs, pinned = {}, {}
    for k in keys:
        unit = sample(frames[k], specs[k], verify_exr)
        refs[k] = dict(receipt=unit["receipt_sha256"], mask=unit["mask_sha256"], image=unit["source"]["sha256"])
        for c in [CONTROL, *conditions]:
            if c == CONTROL:
                pred = oracle(unit)
            else:
                pred, fp = prediction(arcs[k], unit, c, snapshot)
                if pred is not None:
                    pinned[pred["task_id"]] = fp
            result = score(unit, pred)
            if c == CONTROL:
                z = result["breakdown"]["all"]
                require(z["eligible"] == z["matched"] == z["named"] == z["kind"] == z["mask_touched"]
                        and z["coded"] == z["code_exact"] and z["parent_visible"] == z["edge_correct"],
                        "positive control failed " + k)
            result.update(meta=unit["meta"], condition=c, run=arcs[k].name if c != CONTROL else None,
                source_ref=pred.get("source_ref") if pred else None, source_task=pred.get("task_id") if pred else None)
            records[c].append(result)
    if snapshot is not None:
        require(pinned == snapshot, "missing prior results")
    return dict(scope=scope, conditions=conditions, exr_verified=verify_exr, intended=len(keys),
                program={p.relative_to(ROOT).as_posix():sha(p) for p in SCRIPTS}, plan=sha(DATA / "plan.json"),
                inputs=refs, archives=config, selected=pinned, paired=paired(records),
                results={k: summarize(rows) for k, rows in records.items()}), records


def markdown(report):
    z = report["results"][CONTROL]["groups"]
    gt = z["all"]
    lines_out = ["# 3D可視領域と検出の照合", "",
        f"範囲 {report['scope']} の {report['intended']} 枚。物理在庫の延べ {gt['present']} 件のうち "
        f"{gt['visible']} 件に可視画素がある。0画素 {gt['zero']} 件のうち、祖先が閉じている物は "
        f"{gt['zero_closed']} 件。残り {gt['zero_other']} 件は画角外や別の物による遮蔽などを含む。"
        "0画素でも物は存在する。", "",
        "## マスクと台帳の対照", "",
        "|種類|物体コマ|可視|0画素|閉じた祖先あり|両端可視の直接親|コード設定あり・物体可視|",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for name, title in (("item","物品"), ("container","収納箱"), ("furniture","家具・段"),
                        ("area","部屋"), ("focus","注目物"), ("same_category","同種類が複数見える枠")):
        a = z.get(name, Counter())
        lines_out.append("|" + title + "|" + "|".join(str(a[k]) for k in
                         ("present","visible","zero","zero_closed","parent_visible","coded")) + "|")
    lines_out += ["", "## 終了状態と位置", "",
        "|条件|成功画像|未出力|失敗|予測枠|対象可視枠|IoU 0.30|0.50|0.70|半分以上の可視画素を含む|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c, result in report["results"].items():
        o = result["outcomes"]
        f = report["intended"] - o["ok"] - o["pending"]
        a = result["groups"]["all"]
        n = result["counts"]["predictions"]
        vals = [n, a["eligible"], a["at30"], a["matched"], a["at70"], a["surface_half"]]
        show = [str(u) for u in vals] if o["ok"] and not c.startswith("R0-") else ["—"] * 6
        lines_out.append(f"|{c}|{o['ok']}|{o['pending']}|{f}|" + "|".join(show) + "|")
    lines_out += ["", "## 位置に対応付けてから照合", "",
        "|条件|種類一致／対応枠|種類制約で再対応|種別一致／対応枠|物品対応／可視|同型対応／可視|注目物対応／可視|コード一致／設定|直接辺一致／両端可視|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    def ratio(a, b):
        return f"{a}/{b}" if b else "—"
    for c, result in report["results"].items():
        if not result["outcomes"]["ok"] or c.startswith("R0-"):
            continue
        a = result["groups"]["all"]
        groups = [result["groups"].get(k, Counter()) for k in ("item","same_category","focus")]
        supported = c == CONTROL or c == "R2-geo" or not c.startswith("R2-")
        values = [ratio(a["named"],a["matched"]), str(a["matched_typed_assignment"]),
                  ratio(a["kind"],a["matched"]), *[ratio(g["matched"],g["eligible"]) for g in groups],
                  ratio(a["code_exact"],a["coded"]) if not c.startswith("R2-") else "対象外",
                  ratio(a["edge_correct"],a["parent_visible"]) if supported else "対象外"]
        lines_out.append("|" + c + "|" + "|".join(values) + "|")
    lines_out += ["", "## 物理ID単位で少なくとも一度対応した件数", "",
                  "|条件|個体位置／評価対象|個体位置と種類／評価対象|同じ時点の両視点で位置対応／両視点可視|",
                  "|---|---:|---:|---:|"]
    for c, result in report["results"].items():
        if not result["outcomes"]["ok"] or c.startswith("R0-"):
            continue
        m = result["instances"]["all"]
        lines_out.append("|" + c + "|" + "|".join([ratio(m["ever_assigned"],m["ever_eligible"]),
                        ratio(m["ever_named"],m["ever_eligible"]), ratio(m["both_assigned"],m["view_pairs"])]) + "|")
    if report["paired"]:
        lines_out += ["", "## 同じ画像で両条件が成功した場合の位置対応", "",
                      "|左／右|共通画像数|両方対応|左だけ|右だけ|両方未対応|物品で左だけ|物品で右だけ|",
                      "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for key, comparison in report["paired"].items():
            frames = comparison["outcomes"]["ok/ok"]
            left = comparison["position"]
            items = comparison["item_position"]
            nums = [left[k] for k in ("both","left","right","neither")] + [items["left"], items["right"]]
            lines_out.append(f"|{key}|{frames}|" + "|".join(str(n) if frames else "—" for n in nums) + "|")
    lines_out += ["", "visible-oracle は採点処理の正常対照。可視枠・名称・種別・コード・両端が可視の辺を与えた。"
        "同型と注目物は他の集計に含まれる。部屋の可視面も全体の位置集計に含め、物品は別に示した。"
        "物理IDは評価側の対応付けで、モデル自身の再同定を意味しない。"
        "コードは物に設定されている文字で、文字自体の可読性は判定していない。"
        "R2-geoの親は幾何からの仮説。自由文のR0には位置の採点を行わない。", "",
        "[全集計](summary.json)　[個別照合と不一致](matches.jsonl.gz)", ""]
    return "\n".join(lines_out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scope", choices=SCOPES)
    p.add_argument("--conditions", nargs="+", choices=base.CONDITIONS)
    p.add_argument("--verify-exr", action="store_true")
    p.add_argument("--require-complete", action="store_true")
    dest = p.add_mutually_exclusive_group()
    dest.add_argument("--save")
    dest.add_argument("--check")
    a = p.parse_args()
    tag = a.save or a.check
    if tag:
        require(re.fullmatch("[A-Za-z0-9_-]{1,60}", tag), "unsafe output name")
        folder = HERE / "reports" / tag
    if a.check:
        require(not (a.scope or a.conditions or a.verify_exr), "replay uses the saved scope")
        old = read(folder / "summary.json")
        summary, records = evaluate(old["scope"], old["conditions"], old["exr_verified"], old["selected"])
    else:
        summary, records = evaluate(a.scope or "pilot", a.conditions or [], a.verify_exr)
    if a.require_complete:
        require(not any(z["outcomes"]["pending"] for z in summary["results"].values()), "pending rows")
    report = markdown(summary)
    print(report)
    if not tag:
        return
    blob = gzip.compress(lines(row for group in records.values() for row in group), compresslevel=6, mtime=0)
    files = {"matches.jsonl.gz":blob, "REPORT.md":report.encode()}
    summary["sha256"] = {k:digest(v) for k,v in files.items()}
    files["summary.json"] = packed(summary) + b"\n"
    if a.check:
        require(all(sha(folder/k) == digest(v) for k,v in files.items()), "mismatch")
        print("Verified", len(files), "files")
    else:
        folder.mkdir(parents=True,exist_ok=False)
        for name, data in files.items():
            write(folder / name, data)


if __name__ == "__main__":
    main()
