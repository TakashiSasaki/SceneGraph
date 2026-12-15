"""016 A09. Real directional consistency and known-ID synthetic diagnostics, CPU only."""
import argparse
import csv
import gzip
import io
import re

from inputs import HERE, EXP, ROOT, digest, lines, packed, require, sha, write, real_inputs, synthetic_inputs
from tracking import MODES, Params
from score import within, cuts, splice

LABEL = dict(independent="独立", position="位置", text="位置＋文字", appearance="文字＋外観",
             parent="文字＋親", combined="文字＋外観＋親", motion="複合＋移動予測（追加）")
SCRIPTS = [HERE / name for name in ("compare.py", "inputs.py", "tracking.py", "score.py")] + [
    EXP / name for name in ("local_compare/records.py", "bridge.py", "recognition.py", "history.py", "evaluate.py")]


def compressed(rows):
    return gzip.compress(lines(rows), compresslevel=6, mtime=0)


def table(rows, heading, fields, labels):
    out = [heading, "", "|方式|" + "|".join(labels) + "|", "|---|" + "---:|" * len(fields)]
    for mode, z in rows.items():
        out.append("|" + LABEL[mode] + "|" + "|".join(str(z[f]) for f in fields) + "|")
    return out + [""]


def header(frames, pins):
    nodes = [n for f in frames for n in f["nodes"]]
    return dict(frames=len(frames), clips=len({f["clip_id"] for f in frames}), observations=len(nodes),
                with_text=sum(bool(n["text"]) for n in nodes), with_parent=sum(bool(n["parent"]) for n in nodes),
                recipe={p.relative_to(ROOT).as_posix(): sha(p) for p in SCRIPTS}, inputs=pins, params=Params)


def changed_links(frames, records):
    """Small list for human review, one direct link per row. No automatic correctness judgment."""
    refs = {n["uid"]: (f, n) for f in frames for n in f["nodes"]}
    rows = {r["mode"]: r for r in records}
    evidence = {(v["prior"], v["current"]): v for v in rows["combined"]["solutions"]["forward"]["choices"]
                if v["accepted"]}
    pos, combined = [set(rows[m]["solutions"]["mutual"]["links"]) for m in ("position", "combined")]
    output = io.StringIO()
    writer = csv.writer(output, delimiter="\t", lineterminator="\n")
    writer.writerow(["status", "old_ms", "new_ms", "event_1", "event_2", "name", "iou", "appearance",
                     "parent_vote", "image_1", "image_2", "bbox_1", "bbox_2", "old_raw", "new_raw"])
    for a, b in sorted(pos ^ combined):
        x, y = refs[a], refs[b]
        ev = evidence.get((a, b), {})
        writer.writerow(["added" if (a, b) in combined else "lost", x[1]["t"], y[1]["t"], a, b, x[1]["label"],
                         ev.get("iou"), ev.get("rgb"), ev.get("parent"), x[0]["path"], y[0]["path"],
                         x[1]["bbox"], y[1]["bbox"], x[0]["detector_ref"], y[0]["detector_ref"]])
    return output.getvalue().encode()


def real(name):
    frames, predictions, pins = real_inputs(name)
    totals, records = within(frames, preds=predictions, motion=True)
    out = dict(header(frames, pins), dataset="development", identity_reference=False,
               clock="relative clip milliseconds", within=totals, bridge_checks=6)
    tracks = {r["mode"]: set(r["solutions"]["mutual"]["links"]) for r in records}
    baseline = tracks["position"]
    out["changed_vs_position"] = {k: dict(added=sorted(e-baseline), removed=sorted(baseline-e))
                                  for k, e in tracks.items()}
    report = ["# A09　実映像の順逆対応", "",
        f"{name} の {pins['clip']} で K2 の同じ {out['frames']} コマを両方向から処理した。"
        f"R2-Dの延べ{out['observations']}枠に読取文字は{out['with_text']}件。"
        f"R2-geoの幾何学的な親候補は{out['with_parent']}件。個体IDの正解は使っていない。", ""]
    report += table(totals, "## 同じ観測間を結ぶ直接リンク数",
        ("links_forward", "links_reverse", "mutual", "forward_only", "reverse_only", "competing_next",
         "competing_previous", "mutual_tracks"),
        ("順", "逆", "一致", "順だけ", "逆だけ", "次先競合", "前先競合", "一致だけの軌跡数"))
    report += ["## 位置のみと比べた一致リンクの変化", "", "|方式|新規|消失|", "|---|---:|---:|"]
    for mode, d in out["changed_vs_position"].items():
        report.append(f"|{LABEL[mode]}|{len(d['added'])}|{len(d['removed'])}|")
    report += ["", "リンクは時刻の早い枠と遅い枠の組に直して比較する。次先・前先競合は両方向に対応があるのに"
        "相手が異なる起点・終点の数。時刻はクリップ開始からの相対値。異なる時刻に同じ検出IDが現れても同一物とはみなさない。", "",
        "基本6方式に続き、方向依存の感度確認として過去2観測からの移動予測を別に加えた。"
        "独立・位置・文字の順逆は既存 bridge.convert と全割当を照合済み。"
        "方向一致だけでは正しい同定か判断できない。実写で入替・分裂・混入の正誤率は算出しない。", "",
        "[複合条件で変化した枠の組](changes.tsv)　[集計・差分](summary.json)　[元画像の位置・枠・特徴](frames.jsonl.gz)　"
        "[順逆の候補・理由・割当](tracks.jsonl.gz)", ""]
    return out, "\n".join(report), {"frames.jsonl.gz": compressed(frames), "tracks.jsonl.gz": compressed(records),
                                  "changes.tsv": changed_links(frames, records)}


def synthetic():
    frames, truth, pins = synthetic_inputs()
    totals, records = within(frames, truth=truth)
    ranks, hypotheses = cuts(frames, truth)
    out = dict(header(frames, pins), dataset="scripted_synthetic", identity_reference=True,
               within=totals, cuts=ranks, stress={}, clock="scripted; artificial stress times separate")
    files = {"frames.jsonl.gz": compressed(frames), "tracks.jsonl.gz": compressed(records),
             "hypotheses.jsonl.gz": compressed(hypotheses),
             "evaluation.jsonl.gz": compressed([dict(uid=k, physical_id=v) for k, v in sorted(truth.items())])}
    for masked in (False, True):
        variant = "no_text" if masked else "readable"
        test = splice(frames, masked)
        measurements, results = within(test, truth=truth)
        files[variant + ".jsonl.gz"] = compressed(results)
        out["stress"][variant] = measurements
    report = ["# A09　既知IDの合成追跡", "",
        f"合成8場面、{out['clips']}クリップ、全{out['frames']}コマに台本観測{out['observations']}件。"
        "位置・種別・親・読取可能とした文字を台本から与え、対応付けだけを検査した。画像の色は描画済み画像から計算。"
        "検出器、OCR、実写追跡の性能は表さない。1コマだけの緑タグは台本観測外。", ""]
    fields = ("forward_switches", "reverse_switches", "forward_fragmented", "reverse_fragmented",
              "forward_mixed_tracks", "reverse_mixed_tracks", "forward_wrong_links", "reverse_wrong_links",
              "mutual_wrong_links")
    labels = ("順ID変更", "逆ID変更", "順分裂", "逆分裂", "順混入", "逆混入", "順入替", "逆入替", "一致の入替")
    report += table(totals, "## 元の時系列をクリップ内だけで対応", fields, labels)
    e = totals["position"]
    report += [f"クリップ内の実体は延べ{e['forward_true_entities']}件、同じ実体の連続観測は{e['forward_transitions']}組。"
               "各クリップ内の配置はほぼ静止し、中央のクリップはカバーで遮蔽されている。", "",
               "## 実際のカットをまたぐ仮説", "", "T0末尾とT2先頭の物品だけを下に示す。"
               "全候補を残し、両側で同じ種別の中に1件ずつしかない一致文字だけを暫定候補にした。"
               "ここでの文字なしは文字欄の除去を指す。画像自体は変えていない。全候補の親・容器・場所の数値は集計JSONにある。", "",
               "|文字条件|方式|各方向の物品|順1位一致|逆1位一致|順3位内|逆3位内|順暫定|順保留|",
               "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for tag, title in (("readable", "台本文字"), ("no_text", "文字なし")):
        for m in MODES[1:]:
            a, b = (ranks[f"{tag}/{m}/{direction}/item"] for direction in ("forward", "reverse"))
            report.append(f"|{title}|{LABEL[m]}|{a['visible']}|{a['hit1']}|{b['hit1']}|{a['hit3']}|{b['hit3']}|"
                          f"{a['proposed']}|{a['unknown']}|")
    report += ["", "## 誤ってカットを見落とした場合の負例", "",
        "T0最後の2コマとT2先頭の2コマだけを333ミリ秒間隔で仮につないだ。"
        "ここだけが人工の時刻。両方向が同じ相手を選んでいても、別物を結ぶ場合がある。", ""]
    for tag, title in (("readable", "台本文字あり"), ("no_text", "文字欄なし")):
        report += table(out["stress"][tag], "### " + title, fields, labels)
    report += ["ID変更は同じ実体が前回と異なる軌跡に入った回数。分裂は複数軌跡に分かれた実体数、"
               "混入は複数実体を含む軌跡数、入替は別実体を結ぶ直接リンク数。"
               "いずれも遮蔽・時刻制約を正しく扱った実写結果とは分ける。", "",
               "[集計](summary.json)　[入力観測](frames.jsonl.gz)　[個体照合用](evaluation.jsonl.gz)　"
               "[順逆割当](tracks.jsonl.gz)　[カット後候補](hypotheses.jsonl.gz)　"
               "[人工負例](readable.jsonl.gz)　[文字なし負例](no_text.jsonl.gz)", ""]
    return out, "\n".join(report), files


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", choices=("real", "synthetic"))
    p.add_argument("--run", default="box-k2-v1")
    action = p.add_mutually_exclusive_group()
    action.add_argument("--save")
    action.add_argument("--check")
    a = p.parse_args()
    summary, report, files = real(a.run) if a.dataset == "real" else synthetic()
    print(report)
    tag = a.save or a.check
    if tag is None:
        return
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,60}", tag), "unsafe report name")
    folder = HERE / "reports" / tag
    files["REPORT.md"] = report.encode()
    summary["sha256"] = {k: digest(v) for k, v in files.items()}
    files["summary.json"] = packed(summary) + b"\n"
    if a.save:
        folder.mkdir(parents=True, exist_ok=False)
        for k, data in files.items():
            write(folder / k, data)
    else:
        require(all(sha(folder / k) == digest(d) for k, d in files.items()), "reproduction mismatch")
        print("Verified", len(files), "files")


if __name__ == "__main__":
    main()
