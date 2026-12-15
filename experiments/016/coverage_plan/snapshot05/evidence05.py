"""Keep the original matrix, distinguish tasks, registrations, and development evaluations."""
import gzip
import json
from collections import Counter
from datetime import datetime, timedelta, timezone

from assets05 import E, check, sha


def now():
    return datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds")


def prefix(data, ident, cfg):
    data = data[:data.rfind(b"\n") + 1]
    last = {}
    seq = 0
    for seq, line in enumerate(data.splitlines(), 1):
        event = json.loads(line)
        check((event["run_id"], event["config_sha256"], event["event_seq"]),
              (ident, cfg, seq), ident)
        last[event["task_id"]] = event
    counts = Counter(t["outcome"] if t["state"] == "finished" else t["state"] for t in last.values())
    stages = Counter(t["stage"] + "/" + (t["outcome"] if t["state"] == "finished" else t["state"])
                     for t in last.values())
    return dict(prefix_bytes=len(data), sha256=sha(data), events=seq, tasks=len(last),
                final_utc=event["utc"] if seq else None,
                stages=json.dumps(stages, sort_keys=True),
                outcomes=json.dumps(counts, sort_keys=True),
                records_ok=sum(t["stage"] == "record" and t["state"] == "finished"
                               and t["outcome"] == "ok" for t in last.values()))


def tasks(src, folder, saved=None):
    p = E / folder / "tasks.jsonl"
    if (saved is None and not p.is_file()) or (saved and saved["events"] is None):
        return dict(folder=folder, read_at=saved["read_at"] if saved else now(), prefix_bytes=None,
                    sha256=None, events=None, tasks=None, final_utc=None, stages=None,
                    outcomes="台帳未確認", records_ok=None)
    manifest = src.json(p.parent / "manifest.json")
    cfg = json.dumps(manifest["config"], ensure_ascii=False, sort_keys=True,
                     separators=(",", ":")).encode()
    check(sha(cfg), manifest["config_sha256"], folder)
    with p.open("rb") as stream:
        data = stream.read(saved["prefix_bytes"] if saved else -1)
    result = dict(folder=folder, read_at=saved["read_at"] if saved else now(),
                  **prefix(data, p.parent.name, sha(cfg)))
    if saved:
        check(result, saved, folder)
    return result


def registration(src):
    one = src.json("frame_one/registration/summary.json")
    stage = src.table("frame_stage/plan/runs.tsv")
    dino = src.json("frame_dino/plan/lock.json")
    mix = src.json("frame_mix/plan/summary.json")
    lookup = src.json("stage_lookup/registered.json")
    for name, item in lookup.items():
        for file, digest in item["files"].items():
            src.pin(f"runs/{name}/{file}", digest)
    for file in ("i5_bridge/run.py", "i5_frame/adapter.py", "stage_lookup/README.md",
                 "frame_stage/run_stage.py", "frame_stage/plan/methods.tsv"):
        src.pin(file)
    check([len(one["counts"]), len(stage), len(dino["conditions"]), len(mix["totals"]),
           len(lookup)], [36, 112, 12, 24, 4], "registration")
    check({(r["dataset"], r["model"]) for r in lookup.values()},
          {(ds, model) for ds in ("tum", "ego") for model in "QG"}, "R5")
    actions = {}
    for name in ("solo", "augmented", "individual"):
        directory = "perception_eval/" + ("individual/" if name == "individual" else "")
        path = directory + f"registration/{name}/"
        cfg = src.json(path + "config.json")
        batch = src.lines(path + "tasks.jsonl")
        check(len(batch), cfg["count"], name)
        check(len({r["task_id"] for r in batch}), 408, name)
        actions[directory + ".local/runs/" + cfg["run"]] = dict(Counter(x["condition"] for x in batch))
    info = dict(one_logical=one["logical"], one_unique=one["unique_records"],
                stage_runs=len(stage), dino_queries=dino["new_queries"],
                mixed_new=mix["new_records"], r5=sum(x["records"] for x in lookup.values()),
                actions=actions)
    extra = [
        "objects_transfer/.local/runs/objects-v1", "objects_transfer/batches/.local/runs/groups-v1",
        "objects_replica/record/.local/runs/objects-replica-v1",
        "dense_eval/detector/.local/runs/dense-d-v1", "dense_eval/direct/.local/runs/dense-direct-v1",
        "bin_media/graph_compare/.local/runs/bin-graphs-v1",
        "bin_counts/holdout/direct/.local/runs/bin-wisdom-direct-v1",
        "perception_eval/.local/runs/uniform-v1", "perception_eval/five/.local/runs/five-v1",
        *actions, *("runs/" + name for name in lookup),
        *("frame_stage/runs/" + x["run"] for x in stage)
    ]
    return info, extra, one["counts"], dino["conditions"], mix["totals"]


def ledger(src, sources, journals):
    old = src.table("coverage_plan/reports/progress-04/ledger.tsv")
    matrix = src.table("conditions.tsv")
    previous = src.json("coverage_plan/reports/progress-04/snapshot.json")
    src.pin("conditions.tsv", previous["versions"]["conditions.tsv"])
    check(len(matrix), 501, "matrix")
    check(len({x["condition_id"] for x in matrix}), 501, "ids")
    check([{k: x[k] for k in matrix[0]} for x in old], matrix, "04 -> 05")
    one, dino, mix = sources
    for stage, sub in (("R1", one), ("R2", dino), ("R4", mix)):
        check(set(sub), {x["condition_id"] for x in matrix if x["split"] == "development"
                         and x["stage"] == "record" and x["recognition"] == stage}, stage)
    out = []
    for x in old:
        key, prev = x["condition_id"], x["判定"]
        status, note, evidence = prev, "", ""
        if x["split"] == "development":
            if key in one and "-staged-" in x["variant"]:
                phase = x["keyframes"]
                model = x["variant"][0]
                samples = [t for t in journals if t["folder"].startswith("frame_stage/runs/")
                           and t["folder"].endswith(f"-k2-{model}") and t["events"]]
                status = "登録のみ"
                note = f"計画 {one[key]} コマ。14収録での全件出力・採点を未確認"
                if samples and phase == "K2":
                    status = "一部試行"
                    note += f"。同一モデルの全景・局所共通処理で{len(samples)}本に台帳あり。最初の1コマで全景と局所が確定、枝別の評価は未実施"
                evidence = "frame_stage/plan/runs.tsv"
            elif x["stage"] == "record" and x["recognition"] == "R5":
                status = "登録のみ"
                note = "K2で全景・局所を登録。個別出力は未確認"
                evidence = "stage_lookup/registered.json"
            elif prev == "起点未接続":
                status = "接続準備・実入力未確認"
                note, evidence = "互換処理を準備。14収録の検索結果は未確認", "i5_bridge/run.py + i5_frame/adapter.py"
            elif x["stage"] == "search" and prev == "当該試験未確認":
                note, evidence = "段階検索の実装あり。対象の検索出力は未確認", "stage_lookup/README.md"
            elif key in dino or key in mix or key in one:
                plan, count = (("frame_dino/plan/lock.json", dino[key]) if key in dino else
                               ("frame_mix/plan/summary.json", mix[key]) if key in mix else
                               ("frame_one/registration/summary.json", one[key]))
                note, evidence = f"計画 {count} コマ。既存の判定を維持", plan
        out.append({**{k: x[k] for k in matrix[0]}, "判定04": prev, "判定05": status,
                    "補足05": note, "資料05": evidence, "台帳04の行": len(out) + 2})
    return out


def ints(row, keys):
    return {k: int(row[k]) for k in keys.split()}


def results(src):
    prefix = "objects_replica/score/reports/"
    transfer = {}
    for name in ("reference", "scores"):
        transfer[name] = {x["method"]: ints(x, "images boxes matched absent_pairs absent_emitted unknown_pairs gain loss")
                          for x in src.table(prefix + name + "/main.tsv")
                          if x["method"] in {"S", "S+T", "guard+T"}}
    criteria = src.json(prefix + "scores/criteria.json")
    books = {x["method"]: ints(x, "none first pass") for x in
             src.table("book_graphs/diagnosis/reports/counts.tsv")
             if x["level"] == "cover" and x["method"] in {"R1-G", "R1-Q", "R3-G", "R3-Q", "R4-G"}}
    src.pin("book_graphs/diagnosis/reports/differences.tsv")
    summary = src.json("nested_lookup/reports/all-v1/summary.json")
    rank_data = gzip.decompress(src.read("nested_lookup/reports/all-v1/rankings.jsonl.gz"))
    check(sha(rank_data), summary["rankings"], "nested rankings")
    check(len(rank_data.splitlines()), summary["n"], "nested count")
    nested = {x["condition"]: ints(x, "n top1 top3 tied") for x in
              src.table("nested_lookup/shared_ties/reports/summary.tsv")
              if x["method"] == "id" and x["group"] == "scored" and x["policy"] == "word"}
    check((len(nested), summary["n"]), (16, 4704), "nested")
    for name in ("predictions", "five/predictions", "five_score/tables", "pen/reports",
                 "assessment/detector", "last_seen/tables"):
        folder = "perception_eval/" + name + "/"
        receipt = src.json(folder + "receipt.json")
        for file, digest in (receipt.get("hashes") or receipt["files"]).items():
            src.pin(folder + file, digest)
    tables = "perception_eval/five_score/tables/"
    vision = {x["condition"]: ints(x, "frames ok boxes matched events joint_events both_events forward_events")
              for x in src.table(tables + "summary.tsv")}
    for x in src.table(tables + "search_summary.tsv"):
        if (x["limit"], x["label"], x["rule"]) == ("full", "all", "latest"):
            vision[x["condition"]].update(ints(x, "n unlabelled unverified_offer exact_1 second_1 second_3"))
    check(len(vision), 6, "perception")
    pair, = [x for x in src.table(tables + "search_paired.tsv")
             if [x[k] for k in "limit base base_rule test test_rule metric".split()] ==
             ["full", "five-30", "latest", "single-30", "latest", "second_1"]]
    check(int(pair["gain"]) - int(pair["loss"]), vision["single-30"]["second_1"]
          - vision["five-30"]["second_1"], "five vs single")
    pen = {x["condition"]: ints(x, "positive retained top1")
           for x in src.table("perception_eval/pen/reports/summary.tsv") if x["limit"] == "full"}
    dense = {}
    for name, path in (("detector", "detector/results/summary"), ("caps", "caps/results/caps")):
        rows = src.table("dense_eval/" + path + ".tsv")
        dense[name] = dict(rows=len(rows), best_joint=max(int(x["count_and_geo"]) for x in rows),
                           best_typed=max(int(x["count_and_typed"]) for x in rows))
    direct = src.table("dense_eval/caps/results/direct_by_band.tsv")
    for model in ("C-Q", "C-G"):
        bands = {x["band"]: ints(x, "exact n") for x in direct if x["method"] == model}
        dense[model] = {"all": bands["all"], "20+": {k: sum(bands[b][k] for b in
                        ("20-24", "25-29", "30-33")) for k in ("exact", "n")}}
    bins = {x["policy"] + "-" + x["model"]: ints(x, "n expected matched count_exact joint")
            for x in src.table("bin_media/graph_compare/limits/results/summary.tsv") if x["group"] == "all"}
    reg = src.json("k2_deadline/plan/registry.json")
    delta = [x for x in src.table("k2_deadline/tables/changes.tsv")
             if (x["selection"], x["condition"], x["level"], x["method"], x["rule"]) ==
             ("causal", "R2-geo", "I4", "fusion", "original") and int(x["quarter"]) < 4]
    cut = ints(reg, "changed_earlier_groups complete_causal_groups missing_images")
    cut.update({k: sum(int(x[k]) for x in delta) for k in ("both", "changed")})
    return dict(transfer=transfer, criteria=criteria, books=books, nested=nested, nested_rows=summary["n"],
                perception=vision, pair=pair, pen=pen, dense=dense, bins=bins, deadline=cut)
