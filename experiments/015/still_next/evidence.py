"""Reconstruct side-by-side evidence for the frozen 36-way development comparisons."""
import argparse
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP))
import evaluate_core as core
from core_checkpoint import snapshot
from core_tables import check, matrix
from sg_log import ROOT, read, sha, packed, digest
from report import publish


def get_run(name):
    base = EXP / ("core_checkpoint/reports" if name == "dev40-v1" else "measurements")
    report = read(base / (name + ".json"))
    tables = read(base / (name + "-tables.json"))
    check(report["run_id"] == name and matrix(report) == tables, "report drift")
    folder = EXP / "runs" / name
    stream = core.prefix
    if name == "dev40-v1":
        stamp = read(base / (name + "-prefix.json"))
        check(sha(folder / "manifest.json") == stamp["manifest"] and stamp["run"] == name, "run changed")
        def stream(path):
            check(path.parent == folder, "foreign journal")
            yield from snapshot.prefix(path, stamp["logs"][path.name], True)
    with patch.object(core, "prefix", stream):
        s = core.Snapshot(folder)
    check(s.seq == report["event_seq"], "changed task count")
    gts, ann = core.targets(s)
    check(ann == report["annotation_sha256"] and sha(core.ALIASES) == report["aliases_sha256"], "scoring drift")
    return s, gts, report, tables, stream


def files(s, stream, need):
    # Group reuses by physical attempt. Never confuse a first response with a retry.
    attempts, refs, found = set(), {}, {}
    for t in sorted(need):
        r = s.tasks[t]
        history = s.history.get(r.get("reused_from", t), [])
        refs[t] = [a["attempt_id"] for a in history]
        for a in history:
            attempts.add(a["attempt_id"])
            found[a["attempt_id"]] = dict(outcome=a["outcome"], paths={})
    for art in stream(s.folder / "artifacts.jsonl"):
        if art["attempt_id"] not in attempts:
            continue
        p = (s.folder / art["path"]).resolve()
        if p.name not in {"input.json", "crop.jpg", "output.json", "response.bin"}:
            continue
        check(p.is_relative_to(s.folder) and sha(p) == art["sha256"], "changed evidence " + str(p))
        paths = found[art["attempt_id"]]["paths"]
        check(p.name not in paths, "ambiguous evidence")
        paths[p.name] = p.relative_to(ROOT).as_posix()
    for a in found.values():
        check({"input.json", "output.json"} <= a["paths"].keys(), "missing request/response")
    return refs, found


def inspect(s, gt, cfg, row):
    ident = gt["id"]
    tid = "graph/" + cfg["condition_id"] + "/" + ident
    closure = s.closure([tid])
    graph = s.result(tid, True) if row["state"] == "ok" else None
    edges = []
    for edge in (graph or {}).get("edges", []):
        refs = {edge["task_id"], edge.get("verification_task_id")} - {None}
        check(refs <= closure, "unlinked edge")
        if all(s.status(t, True) == "ok" for t in refs):
            edges.append(edge)
    return tid, closure, edges


def generate(name):
    s, gts, report, tables, stream = get_run(name)
    src = {r["id"]: r for r in s.config["sources"]}
    rows = {k: {x["id"]: x for x in v} for k, v in report["first"]["rows"].items()}
    retry = {k: {x["id"]: x["hit"] for x in v} for k, v in report["selected"]["rows"].items()}
    data, need = [], set()
    for gt in gts:
        ident = gt["id"]
        path = (ROOT / src[ident]["path"]).resolve()
        check(path.is_relative_to(ROOT) and sha(path) == src[ident]["sha256"], "source mismatch")
        pools, diagnostics = core.pools(s, gt, True)
        item = dict(id=ident, image=path.relative_to(ROOT).as_posix(), group=gt["group"],
                    target=[gt["subject"], gt["predicate"], gt["object"]], pools={}, cells={})
        for key, nodes in pools.items():
            det = diagnostics[key]
            item["pools"][key] = dict(nodes=[[x["uid"], x["label"], x["bbox"]] for x in nodes or []],
                                      subject=det["subject"], object=det["object"])
        for cfg in tables["table"]:
            k = cfg["condition_id"]
            row, det = rows[k][ident], diagnostics[cfg["nodes"]]
            check(row == core.score(s, gt, cfg, True, pools[cfg["nodes"]], det), "score changed " + k)
            tid, closure, edges = inspect(s, gt, cfg, row)
            hit, rev, _, _ = core.match(gt, det, edges)
            check(hit == row["hits"] and bool(rev) == row["reverse"] and len(edges) == row["e"], "edge drift")
            matches = {frozenset((a, b)) for a in det["subject"]["matches"]
                       for b in det["object"]["matches"] if a != b}
            def relevant(t):
                task = s.tasks[t]
                if task["stage"] == "P":
                    return frozenset(task["meta"]["display"].values()) in matches
                return task["stage"] in {"graph", "joint", "objects", "dino_postprocess", "F", "text", "description"}
            links = sorted(t for t in closure if relevant(t))
            check(tid in links, "missing graph")
            need.update(links)
            item["cells"][k] = dict(pool=cfg["nodes"], hit=row["hit"], reverse=row["reverse"],
                selected=retry[k][ident], reasons=row["reasons"], state=row["state"], both=row["both"],
                issues=sum(row["issues"].values()), missing=len(row["missing"]), links=links,
                edges=[[e["subject_id"], e["predicate"], e["object_id"]] for e in edges])
        data.append(item)
    refs, found = files(s, stream, need)
    return dict(run=name, data=data, refs=refs, files=found,
                methods={r["condition_id"]: r["solo_method"] for r in tables["table"]},
                report=digest(report)), tables


def markdown(doc, tables, page, html):
    label = {"gain_endpoints": "両端が新たにそろい回収", "gain_link": "元の両端ありで回収",
             "lost_endpoints": "両端を失い未回収", "lost_link": "両端ありで未回収",
             "both_hit": "両方で回収", "neither_hit": "両方で未回収"}
    link = "../../../" + page.relative_to(ROOT).as_posix()
    lines = ["# DINOの置換・補完で正例の回収が変わった画像", "",
             f"[全{tables['images']}枚・36条件の比較画面]({link}) ｜ [条件表](../core_checkpoint/reports/dev40-v1-tables.md)", "",
             "開発画像の指定正例各1件に対する初回の自動判定。画面はこの作業環境で開く。"
             "主語・目的語の枠、対応した候補、全予測辺、当該ペアの切り出しと応答を同じ画像で比較できる。"
             "各行のリンクで比較する2方式を指定する。該当する増減がない対照では一致・不一致の実例も参照できる。", "",
             "|比較元|比較先|変化|件数|画像IDと指定した述語|", "|---|---|---|---:|---|"]
    for p in tables["primary"]:
        a, b = p["base"], p["other"]
        for change, title in label.items():
            cases = [r for r in p["images"] if r["change"] == change]
            if not cases:
                continue
            examples = cases if change.startswith(("gain_", "lost_")) else cases[:1]
            links = [f"[{r['id']} {r['group']}]({link}#{r['id']}/{a}/{b})" for r in examples]
            lines.append(f"|{a}|{b}|{title}|{len(cases)}|{'、'.join(links)}|")
    lines += ["", "増減は全件、両方で回収または未回収は画像ID順の先頭例。両端が合っても個々の候補は異なることがある。"
              "両向きに当該述語を出した画像は正方向の回収に含め、逆向きありと併記。"
              "辺数や逆向きの数から全体の適合率は推定しない。人手審査の前にはこの診断画面を審査者に見せない。", "",
              f"照合した実試行は{len(doc['files']):,}件。画面のSHA-256は `{digest(html)}`。"]
    return ("\n".join(lines) + "\n").encode()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", choices=["dev8-v1", "dev40-v1"])
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    doc, tables = generate(args.run)
    target = ROOT / ".local/still-evidence" / (args.run + ".html")
    if args.save:
        target.parent.mkdir(parents=True, exist_ok=True)
    template = (HERE / "compare.html").read_bytes()
    check(template.count(b"__EVIDENCE__") == 1, "template")
    html = template.replace(b"__EVIDENCE__", packed(doc).replace(b"<", b"\\u003c"))
    publish(target, html, args.save)
    if args.run == "dev40-v1":
        publish(HERE / "CHANGES.md", markdown(doc, tables, target, html), args.save)
    print(args.run, len(doc["data"])*36, "cells", len(doc["files"]), "attempts", digest(html))


if __name__ == "__main__":
    main()
