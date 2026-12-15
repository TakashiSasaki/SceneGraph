"""Read-only reassembly, request audit, and paired scores for each development panel."""
import argparse
from collections import Counter
import json
import order_plan as plan
from order_plan import BASE, EXP, HERE, ROOT, check, core, digest, g, packed, read, select, sha
from send_order import RUN, material
import vision

AUDIT = "subject-first-1"


def key_order(msg):
    data = json.loads(msg)
    edges = data["edges"]
    return dict(root=list(data), first=Counter(next(iter(edge), "empty") for edge in edges if isinstance(edge, dict)),
                fields=Counter("/".join(edge) for edge in edges if isinstance(edge, dict)))


def verify_attempt(a, req, raw, wire, stage, fp, artifacts):
    base = RUN/a["log_ref"]
    check(base.resolve().is_relative_to(RUN.resolve()) and base.name == a["attempt_id"], "unsafe attempt")
    paths = set()
    for k in a["output_artifact_ids"]:
        art = artifacts[k]
        path = RUN/art["path"]
        check(path.parent == base and art["attempt_id"] == a["attempt_id"] and art["task_id"] == a["task_id"]
              and sha(path) == art["sha256"], "bad archived file")
        paths.add(path.name)
    check({"input.json", "output.json"} <= paths and read(base/"input.json") == req, "attempt inputs")
    obj = read(base/"output.json")
    check(digest([fp, req]) == obj["request_sha256"] == a["request_sha256"] and
          obj["outcome"] == a["outcome"], "attempt output")
    result = obj["result"]
    order = {}
    if result is not None:
        info = req["transport"]
        check({"wire.bin", "response.bin", "wire.json"} <= paths and
              (base/"wire.bin").read_bytes() == wire and
              result["transport"] == read(base/"wire.json") == dict(info, sent=digest(wire)) and
              result["payload_sha256"] == info["original_sha256"] and
              result["response_sha256"] == sha(base/"response.bin"), "HTTP evidence")
        if stage == "P":
            check("crop.jpg" in paths and (base/"crop.jpg").read_bytes() == raw, "different crop")
    if a["outcome"] == "ok":
        response = read(base/"response.bin")["choices"][0]
        msg = response["message"]["content"]
        check(result["text"] == msg and response["finish_reason"] == "stop" and
              result["data"] == json.loads(msg), "different generated content")
        if stage == "joint":
            check(result["nodes"] == vision.normalize(req["model"], result["data"], True), "changed boxes")
        order = key_order(msg)
    if obj.get("error") and "ValueError: " in obj["error"] and "send_order.py" in obj["error"]:
        raise ValueError("transport assertion failed in " + a["attempt_id"])
    return (result if a["outcome"] == "ok" else None), order


def replay(cfg, jobs, keys):
    s = core.Snapshot(RUN)
    check(s.config == cfg and set(s.tasks) == {j["task_id"] for j in jobs}, "trial ledger")
    paths = {v["id"]: ROOT/v["path"] for v in cfg["images"]}
    cases = {t["task_id"]: t for t in jobs if t["task_id"] in keys}
    check(keys == set(cases), "unregistered graph dependency")
    physical = {s.tasks[key].get("reused_from", key) for key in keys}
    arts = {r["artifact_id"]: r for r in core.prefix(RUN/"artifacts.jsonl") if r["task_id"] in physical}
    records, index, cache = {}, {}, {}
    for key, t in cases.items():
        task = s.tasks[key]
        check(task["state"] not in core.PENDING and task["unit_id"] == t["unit"] and
              task["meta"] == dict(parent=t["parent"], baseline_attempt=t["attempt"], phase=t["phase"], arm=t["arm"]),
              "unsettled task or different reference")
        if not t["attempt"]:
            check(task["state"] == "upstream_failed", "source missing")
            index[key] = dict(state="upstream_failed")
            records[key] = (None, None)
            continue
        origin = task.get("reused_from", key)
        previous = {}
        req, raw, wire = material(cfg, t, paths, lambda msg: previous.update(key_order(msg)))
        check(digest([s.fp, req]) == task["request_sha256"] == s.tasks[origin]["request_sha256"], "cache scope")
        if origin not in cache:
            rows = []
            for a in s.history[origin]:
                reply, order = verify_attempt(a, req, raw, wire, t["stage"], s.fp, arts)
                rows.append((reply, dict(id=a["attempt_id"], outcome=a["outcome"], order=order,
                                        seconds=a["duration_s"], path=a["log_ref"])))
            cache[origin] = rows
        rows = cache[origin]
        index[key] = dict(state=task["state"], origin=origin, parent=t["parent"], previous=previous,
                          group="/".join([t["model"], t["stage"], t["arm"]]),
                          source_attempt=t["attempt"], trials=[r[1] for r in rows])
        records[key] = rows[0][0], rows[-1][0]
    return records, index


class Overlay:
    def __init__(self, s, records, arm, view, c):
        self.s, self.records, self.arm, self.view, self.c = s, records, arm, view, c
        self.tasks, self.used = s.tasks, []

    def result(self, tid):
        if tid.startswith("graph/"):
            _, k, ident = tid.split("/")
            if self.arm == "pair":
                return self.s.result(tid, True)
            ps = g.pools(plan.Candidates(self.s), ident)
            return g.summarize(self, plan.SCOPES[k], ident, ps)[1]
        if self.c["method"] == "joint":
            key = self.arm+"/"+tid
        elif self.arm == "global" and "/P/" in tid:
            return self.s.result(tid, True)
        else:
            key = "fields/"+tid
        self.used.append(key)
        return self.records[key][self.view]


def assemble(s, records, ps, ident, c, arm, view):
    overlay = Overlay(s, records, arm, view, c)
    if c["method"] == "joint":
        key = c["nodes"]
        data = overlay.result(g.source_ids(key, ident)[0])
        ns = None if data is None else [dict(x, uid=key+"/"+x["id"], origin=key) for x in data["nodes"]]
        ps = dict(ps, **{key: ns})
    refs, graph = g.summarize(overlay, c, ident, ps)
    return graph, ps[c["nodes"]], sorted(set(overlay.used)), refs


def score(gt, graph, nodes):
    det = core.detect(gt, nodes)
    edges = graph["edges"] if graph else []
    hits, reverse, _, _ = core.match(gt, det, edges)
    failed = len(graph["failed"]) if graph else 0
    issues = Counter(x["reason"] for x in graph["issues"] if x["task_id"] not in graph["failed"]) if graph else {}
    return dict(id=gt["id"], group=gt["group"], state="ok" if graph else "upstream_failed",
                both=det["both"], hit=bool(hits), reverse=bool(reverse), e=len(edges),
                issues=issues, missing=failed, n=len(nodes or []),
                empty=bool(graph and not edges and not failed and not issues))


def total(rows):
    issue = Counter()
    for r in rows:
        issue.update(r["issues"])
    return dict(images=len(rows), upstream=sum(x["state"] != "ok" for x in rows),
                issues=issue, **{k: sum(x[k] for x in rows) for k in ("both", "hit", "reverse", "e", "empty", "missing", "n")})


def compute(s, phase, records):
    report = read(plan.STAMP.parent/"dev40-v1.json")
    gts, ann = core.targets(s)
    check(ann == report["annotation_sha256"] and report["event_seq"] == s.seq and
          sha(core.ALIASES) == report["aliases_sha256"], "different reference")
    early = {x["id"] for x in select("dev8")}
    check(len(gts) == 40 and len(early) == 8 and early <= {x["id"] for x in gts}, "split")
    weights = core.bootstrap_weights(gts)
    rows, summaries = [], {}
    for k, c in plan.SCOPES.items():
        if plan.partition(c) != phase:
            continue
        before = {x["id"]: x for x in report["first"]["rows"][k]}
        for arm in plan.variants(c):
            tag = k+"/"+arm
            xs, first, selected = [], [], []
            for gt in gts:
                ident = gt["id"]
                ps = g.pools(plan.Candidates(s), ident)
                base = s.result("graph/"+k+"/"+ident, True)
                old = score(gt, base, ps[c["nodes"]])
                check(all(old[t] == before[ident][t] for t in ("state", "both", "hit", "reverse", "e", "issues"))
                      and old["missing"] == len(before[ident]["missing"]), "baseline did not reproduce "+k+"/"+ident)
                xs.append(old)
                row = dict(image=ident, condition=k, variant=arm, first8=ident in early, baseline=old)
                for v, view in enumerate(("first", "selected")):
                    graph, nodes, used, refs = assemble(s, records, ps, ident, c, arm, v)
                    next_row = score(gt, graph, nodes)
                    (first if v == 0 else selected).append(next_row)
                    row[view] = dict(score=next_row, graph=graph, requests=used, dependencies=refs)
                rows.append(row)
            strata = {}
            for label in ("first8", "other32", *sorted({x["group"] for x in gts})):
                def keep(x):
                    if label in ("first8", "other32"):
                        return (x["id"] in early) == (label == "first8")
                    return x["group"] == label
                strata[label] = [total([r for r in rr if keep(r)]) for rr in (xs, first, selected)]
            summaries[tag] = dict(base=total(xs), first=total(first), selected=total(selected), strata=strata,
                                  contrast=core.compare(xs, first, weights), retry=core.compare(xs, selected, weights))
    return summaries, rows


def required(s, phase):
    todo = set()
    for pic in s.config["sources"]:
        ident = pic["id"]
        ps = g.pools(plan.Candidates(s), ident)
        for c in plan.FIXED:
            if plan.partition(c) == phase:
                for arm in plan.variants(c):
                    todo.update(a+"/"+t for a, t in plan.claims(s, c, ident, ps, arm))
    return todo


def markdown(phase, summary):
    lines = ["# 静止画の項目順比較　"+phase, "", "[比較規則](../../PROTOCOL.md) ｜ [全計数](summary.json) ｜ [画像別の変化](changes.tsv)", "",
             "開発40枚の各1正例について左が元の順、右が変更後の初回。獲得と喪失は同じ画像で比較。"
             "逆向きは両向きに出た場合も含む。辺数に未審査の予測を含む。"
             "S1では枠も変わり得る。全体の適合率や収納検索の成績は分からない。", "",
             "|方式と変更|両端|関係|獲得|喪失|逆向き|辺数|変更後の再試行込みの関係|",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for k, row in summary["scores"].items():
        a, b = row["base"], row["first"]
        def pair(x):
            return str(a[x])+"→"+str(b[x])
        lines.append(f"|{k}|{pair('both')}|{pair('hit')}|{len(row['contrast']['gains'])}|"
                     f"{len(row['contrast']['losses'])}|{pair('reverse')}|{pair('e')}|{row['selected']['hit']}|")
    lines += ["", "fields は辺の主語を先に、root は物体一覧を先にした。S7の global と pair は全景だけ、ペアだけを変更。"
              "both はそれぞれの2変更を併用。物体検出や説明を前段から取り直す時間は含めていない。"
              "未回収には欠測を含む。全件の試行と順序はローカルの検査表で照合できる。"]
    return ("\n".join(lines)+"\n").encode()


def run(phase, save):
    cfg, jobs = plan.load()
    s = plan.source()
    keys = required(s, phase)
    records, index = replay(cfg, jobs, keys)
    summary, rows = compute(s, phase, records)
    check(len(rows) == {"main": 1200, "dino": 160, "relay": 400}[phase], "wrong panel")
    changes = ["id\tgroup\tcondition\tarm\tbase\tfirst\tselected\tbase_reverse\tfirst_reverse\tfirst_edges\tstatus\n"]
    for row in rows:
        a, b, c = row["baseline"], row["first"]["score"], row["selected"]["score"]
        changes.append("\t".join(map(str, (row["image"], a["group"], row["condition"], row["variant"],
            int(a["hit"]), int(b["hit"]), int(c["hit"]), int(a["reverse"]), int(b["reverse"]), b["e"], b["state"])))+"\n")
    changes = "".join(changes).encode()
    graphs = b"".join(packed(x)+b"\n" for x in rows)
    calls = packed(index)+b"\n"
    dest = HERE/"reports"/phase
    unique = {x["origin"]: x["trials"] for x in index.values() if "origin" in x}
    first_keys = Counter()
    for attempts in unique.values():
        first_keys.update(attempts[0]["order"].get("first", {}))
    layout = {}
    for item in index.values():
        if "trials" not in item:
            continue
        group = layout.setdefault(item["group"], {})
        for name, order in (("previous", item["previous"]), ("first", item["trials"][0]["order"]),
                            ("selected", item["trials"][-1]["order"])):
            sizes = group.setdefault(name, dict(root=Counter(), fields=Counter(), first=Counter()))
            sizes["root"]["/".join(order["root"]) if order else "unobserved"] += 1
            sizes["fields"].update(order.get("fields", {}))
            sizes["first"].update(order.get("first", {}))
    result = dict(version=AUDIT, registration=digest(cfg), phase=phase, scores=summary,
                  cells=len(rows), requests=len(keys), executed_origins=len(unique),
                  actual_first_edge_keys=first_keys, per_request_keys=layout, attempts=sum(len(x) for x in unique.values()),
                  first_outcomes=Counter(x[0]["outcome"] for x in unique.values()),
                  selected_outcomes=Counter(x[-1]["outcome"] for x in unique.values()),
                  graph_sha256=digest(graphs), index_sha256=digest(calls), changes_sha256=digest(changes))
    for path, data in [(BASE/phase/"graphs.jsonl", graphs), (BASE/phase/"index.json", calls),
                       (dest/"summary.json", packed(result)+b"\n"), (dest/"changes.tsv", changes),
                       (dest/"RESULTS.md", markdown(phase, result))]:
        plan.publish(path, data, save)
    print(phase, len(rows), len(keys), len(unique), first_keys, digest(result))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase", choices=plan.PHASES)
    cli.add_argument("--save", action="store_true")
    opt = cli.parse_args()
    run(opt.phase, opt.save)
