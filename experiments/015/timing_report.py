"""Audit isolated timings and compare each reassembled graph with the ordinary run."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE/"coverage_plan"))
import audit
import evaluate_core as core
from core_tables import check
from sg_log import digest, packed, read, sha, stream_rows
from run_budget import compare


def timing(name, split, ids, selection=None):
    root = HERE/"runs"/name
    trials, proof, eligible = audit.audit_timing(root, split, ids, selection)
    check(proof.get("finished") and (split != "time8" or len(trials) == 36), "incomplete timings")
    cfg = read(root/"manifest.json")["config"]
    measures = read(root/"all_times.json")
    comparison = read(root/"comparison.json")
    valid = [r for r in measures if r["valid_for_comparison"]]
    check(compare(cfg, valid) == comparison, "timing comparison changed")
    events = list(stream_rows(root/"checks.jsonl"))
    check(len(events) == 2*len(measures), "unexpected timing events")
    for i, r in enumerate(measures):
        a, b = events[2*i:2*i+2]
        check(a["event"] == "start" and b["event"] == "end" and
              a["stage"] == b["stage"] == r["condition_id"] and b["seconds"] == r["seconds"] and
              r["result_sha256"] == sha(root/r["directory"]/"result.json") and
              b["measurement_sha256"] == sha(root/r["directory"]/"measurement.json"), "timing receipts")
    return trials, proof, eligible, measures


def collect(phase):
    _, ids = audit.validate_plan()
    trials, proof, eligible, measures = timing("budget-dev8-v1", "time8", ids["time8"])
    name = "dev8-v1"
    if phase == "test":
        check(eligible, "no matched arms")
        trials, proof, _, measures = timing("budget-test-v1", "time_test", ids["time_test"], eligible)
        name = "test-v1"
    orig = core.Snapshot(HERE/"runs"/name)
    gt, annotation = core.targets(orig)
    ref = {t["id"]:t for t in gt}
    table, comparisons = [], []
    seconds = {r["condition_id"]:r["seconds"] for r in measures}
    for m in measures:
        k = m["condition_id"]
        trial = trials[k][0]
        check(trial.cfg["sources"] == orig.config["sources"] and not trial.drift, "source drift")
        check(trial.report["attempts"] == trial.report["finished_attempts"] and
              not trial.report["states"].get("reused"), "unresolved or reused requests")
        totals = Counter()
        for ident in m["ids"]:
            key = "graph/"+k+"/"+ident
            old = orig.result(key, False)
            new = trial.values.get(key)
            def metrics(graph):
                nodes, edges = (graph or {}).get("nodes", []), (graph or {}).get("edges", [])
                hits, rev, _, _ = core.match(ref[ident], core.detect(ref[ident], nodes), edges)
                return dict(sha=digest(graph), present=graph is not None, nodes=digest(nodes), edges=digest(edges),
                            hit=bool(hits), reverse=bool(rev), count=len(edges))
            before, after = metrics(old), metrics(new)
            same = bool(old is not None and old == new)
            comparisons.append(dict(condition=k, id=ident, same=same, before=before, after=after))
            totals.update(dict(same=int(same), old_hits=before["hit"], hits=after["hit"],
                               reverse=after["reverse"], edges=after["count"]))
        check(totals["edges"] == m["edges"], "different edge totals")
        ref_key = "A-O"+m["model"]+"-P"+m["model"]
        ratio = m["seconds"]/seconds[ref_key] if ref_key in seconds else None
        table.append(dict(id=k, reference=ref_key, eligible=k in eligible, ratio=ratio, seconds=m["seconds"],
                          n=len(m["ids"]), bytes=m["bytes"], valid=m["valid_for_comparison"],
                          retries=m["retries"], attempts=trial.report["attempts"], issues=m["issues"],
                          peak_mib=m["sampled_device_peak_mib"], stages=m["stages"], **totals))
    return dict(phase=phase, source=name, annotation=annotation, ledger=proof, eligible=eligible,
                graphs=len(comparisons), equal=sum(x["same"] for x in comparisons),
                rows=table, comparisons=comparisons, total_s=sum(seconds.values()),
                start=measures[0]["started"], end=measures[-1]["ended"])


def render(d):
    rows = d["rows"]
    title = "開発8枚" if d["phase"] == "dev8" else "独立60枚"
    lines = [f"# {title}での独立計時とグラフの再現", "",
             f"[計測規則](../BUD3.md) ｜ [画像別照合と計測記録]({d['phase']}.json)", "",
             f"全{len(rows)}方式を個別に起動し、合計{d['total_s']:,.1f}秒を計測した。"
             f"有効な計時は{sum(x['valid'] for x in rows)}方式。"
             f"要求の再利用は0件、再試行は{sum(x['retries'] for x in rows)}件。"
             f"通常実行と単独計時で組み立てたグラフの全項目が一致したのは{d['equal']}/{d['graphs']}件。"
             "実行時刻、要求ごとの処理時間、試行IDはグラフの比較に含めない。", "",
             "関係判定に使うモデルごとに、物体検出後に全ペアを判定する方式を基準とした。"
             "独立再計時の指定は開発時に0.80～1.20倍に入ったものと基準。"
             "全行とも同じ写真一式を処理し終えるまでの壁時計で、モデルの起動・切替・保存・停止を含む。"
             "回収は各画像で指定した正例1件。辺に未審査のものを含む。推論の再現と正解の回収を別々に数える。", "",
             "|方式|秒|基準比|独立再計時|通常との一致|正例回収|逆向き|辺数|形式指摘|採取時の最大GPU使用MiB|",
             "|---|---:|---:|---|---:|---:|---:|---:|---:|---:|"]
    for x in rows:
        tag = ("基準" if x["id"] == x["reference"] else "対象") if x["eligible"] else "対象外"
        lines.append(f"|{x['id']}|{x['seconds']:.1f}|{x['ratio']:.3f}|{tag}|{x['same']}/{x['n']}|"
                     f"{x['hits']}|{x['reverse']}|{x['edges']}|{x['issues']}|{x['peak_mib']}|")
    lines += ["", "各方式1回の観測。温度、OSのキャッシュ、同時に動くCPU処理や順序の影響は分離していない。"
              "GPU使用量は機器全体の定期観測で、瞬間のピークはサンプルに入らない場合がある。"
              "不正な辺の指摘は除去前の件数。複数の指摘が同じ画像に出ることがある。"]
    return ("\n".join(lines)+"\n").encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["dev8", "test"])
    p.add_argument("--save", action="store_true")
    arg = p.parse_args()
    result = collect(arg.phase)
    for suffix, buf in [(".json",packed(result)+b"\n"), (".md",render(result))]:
        path = HERE/"timing"/(arg.phase+suffix)
        if arg.save and not path.exists():
            path.parent.mkdir(exist_ok=True)
            with path.open("xb") as f:
                f.write(buf)
        check(path.read_bytes() == buf, "report mismatch")
    print(result["graphs"], result["equal"], result["eligible"], digest(result))
