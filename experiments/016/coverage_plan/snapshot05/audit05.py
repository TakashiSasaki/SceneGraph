"""05 is a dated audit; replay verifies observed byte prefixes instead of reading future work."""
import argparse
import csv
import io
import json
from collections import Counter

from assets05 import PLAN, Sources, check, inventory, sha
from evidence05 import ledger, now, registration, results, tasks

OUT = PLAN / "reports/progress-05"


def packed(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def tsv(rows):
    f = io.StringIO()
    writer = csv.DictWriter(f, list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows({k: "-" if v is None else v for k, v in row.items()} for row in rows)
    return f.getvalue().encode()


def report(f):
    j = f["journals"]
    a, b, g = f["assets"], f["results"], f["registration"]
    lines = []
    put = lines.append
    put("# 実験016　開発進捗 第5版\n")
    put(f"読取期間 {f['start']} 〜 {f['end']}（JST）。[前回](../../PROGRESS04.md)は17時33分の台帳。"
        "登録・実行途中・採点済みを区別し、前回以降に確認した資料を追記した。"
        "件数は現物の所在や同一個体を正しく答えられる割合を示さない。\n")
    put("## 第4版からの差分\n")
    put("|対象|04|05|増減|\n|---|---:|---:|---:|")
    for name, x, y in zip(("実写収録", "写真（動画からの抽出を除く）", "合成画像"), (36, 178, 486), a["totals"]):
        put(f"|{name}|{x}|{y}|{y-x:+}|")
    put("\n25収録は [Perception Test](../../../perception_media/CREDITS.md)。動画全17,540コマから保存1,204枚、検出620枚。"
        "同一行動の別視点、動画の抽出静止画、マスクは別件に数えない。61収録は TUM 6、EgoViz 8、収納5、"
        "外部候補11、日用品3、開封3、今回の25。別収録の場所・撮影者が重なる可能性がある。"
        "写真は既存52、箱30、別配置40、収納用品56と追加60。合成は台本288・3D 144・追加54・公開32。\n")
    put(f"既存の照合器で延べ{a['checked_baseline']:,}ファイルを検査。"
        "[出典とファイルの照合記録](sources.tsv)に追加の原本、抽出画像、選定表、取得済みの部分書庫、"
        "照合資料のSHA-256を保存。238写真のバイト列に重複なし。"
        "公開元の現時点の配布状況、全書庫の未取得部分、画像の意味的な重複やライセンスの再審査は対象外。\n")
    put("## 元の501条件\n")
    put("|開発270行|04|05|増減|\n|---|---:|---:|---:|")
    d, e = f["previous"], f["current"]
    for name in sorted(set(d) | set(e), key=lambda n: (-e.get(n, 0), n)):
        x, y = d.get(name, 0), e.get(name, 0)
        put(f"|{name}|{x}|{y}|{y-x:+}|")
    put("\n[501行台帳](ledger.tsv)は元の条件ID・順番を照合し、[04の行](../progress-04/ledger.tsv)を併記。"
        "R1段階別24行とR5の2行は登録を確認。K2で共通処理を試行したモデルの行には「一部試行」を付けた。"
        "I5の4行は接続準備まで。検索40行と再分割2行は当該出力未確認。"
        "既存の開発出力あり72行にも部分試験がある。資料追加や試行を全件の完了に換算していない。\n")
    put("**独立231行は全て保留。** 24場面×3時点、現物台帳、未使用240問、独立した人の確認がそろっていない。"
        "外部11本も既に開発に利用。公開注釈やAIの参考コマはこれらを代替しない。\n")
    put("## 追加25動画のDINO検出と検索\n")
    put("|入力と閾値|枠 /2246|同時 /70|幾何の順方向 /70|1位 1秒以内 /65|1位 同じ時刻 /65|未注釈への提示 /60|\n|---|---:|---:|---:|---:|---:|---:|")
    for threshold in ("30", "20"):
        for method in ("grouped", "five", "single"):
            k = method + "-" + threshold
            r = b["perception"][k]
            put(f"|{k}|{r['matched']}|{r['both_events']}|{r['forward_events']}|{r['second_1']}|"
                f"{r['exact_1']}|{r['unverified_offer']}|")
    put("\n[同じ5語で比較](../../../perception_eval/five_score/RESULTS.md)。grouped は50語を10語ずつ、five は対象5語を一括、"
        "single は対象5語を1語ずつ照会。30・20は0.30超・0.20超。同じ620枚で、各3,100・620・3,100照会。"
        "70動作にはふりも含み、同じコマでの両対象の注釈は68動作にある。"
        "幾何の包含や同時一致は実際の出し入れを保証しない。検索は全編から時刻優先で選び、公開最終注釈以前の1秒以内と枠の一致が主判定。"
        f"0.30超の five → single で同時一致が16件増えても、検索は{b['pair']['gain']}問増・{b['pair']['loss']}問減。"
        f"動画単位の復元抽出で検索差の中央95%は{b['pair']['lo']}〜{b['pair']['hi']}ポイント。"
        "未注釈への提示は誤答と決めない。\n")
    put("## 第4版の課題を再点検\n")
    put("|収納用品|単語別 S|10語の結果も追加 S+T|競合を除き追加 guard+T|未確認の組|\n|---|---:|---:|---:|---:|")
    for name in ("reference", "scores"):
        group = b["transfer"][name]
        values = [f"{r['matched']}/{r['boxes']}・{r['absent_emitted']}/{r['absent_pairs']}"
                  for r in (group[m] for m in ("S", "S+T", "guard+T"))]
        put(f"|{group['S']['images']}枚|" + "|".join(values) + f"|{group['S']['unknown_pairs']}|")
    put("\n[追試](../../../objects_replica/score/README.md)は、種別とIoU 0.5以上で一対一に対応した公開枠・明示不在の組への出力。"
        "前者が多く後者が少ないほど良い。新60枚で S+T は2枠増。競合除外と追加を組み合わせると S 比で明示不在への出力が1組減り、正例は2枠増・7枠減。"
        "未確認を明示不在に合算しない。\n")
    c = b["deadline"]
    put(f"- [K2の締切](../../../k2_deadline/README.md)以前で選び直すと14収録×3時点のうち{c['changed_earlier_groups']}/42で選択が変化。"
        f"全コマのDINO出力がある1本でR2-geo・I4融合の先頭が{c['changed']}/{c['both']}変化。"
        "残り13本は未評価。変化の方向に正誤は付けていない。")
    book = b["books"]
    put("- [本棚](../../../book_graphs/diagnosis/README.md)8枚24問。先頭の写真一致・指定語の60%以上被覆は " +
        "、".join(f"{k} {book[k]['first']}・{book[k]['pass']}" for k in ("R1-Q", "R3-Q", "R1-G", "R3-G", "R4-G")) +
        "。GemmaのR1からR4で落ちた7問は元枠が残り、語の変化・空欄・順位で外れた。巻の同定は別問題。")
    put("- [実写箱30枚](../../../bin_media/graph_compare/limits/README.md)。全位置と数が揃った枚数は "
        + "、".join(k + " " + "→".join(str(b["bins"][k + "-" + v]["joint"]) for v in ("base", "C-Q", "C-G"))
                   for k in ("original", "full")) + "（上限なし→Qwen上限→Gemma上限）。公開可視205個体を対象とした事後探索。")
    z = b["dense"]
    put(f"- [公開合成32枚](../../../dense_media/)は可視{a['visible']}個・非可視{a['hidden']}個。"
        f"全位置と数が揃った画像数の最大はDINO {z['detector']['rows']}条件で{z['detector']['best_joint']}枚、"
        f"個数上限の比較{z['caps']['rows']}行で{z['caps']['best_joint']}枚。"
        "直接の個数一致は " + "、".join(f"{k} {z[k]['all']['exact']}/32（20個以上 {z[k]['20+']['exact']}/24）"
                                       for k in ("C-Q", "C-G")) + "。")
    put("- [開封3本30枚](../../../nested_lookup/shared_ties/)の16方式で、締切を隠した全体検索の語彙一致・ID順。"
        "AI参考コマに合う1位・3位以内は " +
        "、".join(f"{k} {b['nested'][k]['top1']}・{b['nested'][k]['top3']}" for k in ("R1-Q", "R1-G", "R2-D")) +
        "。12問中9問が対象。未確認3問は除外し、締切だけで9問合う条件は用いなかった。\n")
    put("## 実行途中と未検証\n")
    put("[選択した実行台帳](runs.tsv)には各読取時点の最終改行までの長さ、SHA-256、集計値を保存。"
        "最終状態はタスク単位で、要求成功数・最終画像数・判定済み数は異なる。running は台帳上の状態であり、稼働確認ではない。\n")
    for row in j:
        if row["events"] and "objects-v1" in row["folder"]:
            put(f"- 収納用品の元56枚の台帳は {row['stages']}。planned は予定で、結果未確認。")
        elif row["events"] and (row["folder"].startswith("frame_stage") or "interactions-" in row["folder"]):
            stages = json.loads(row["stages"])
            record = {k: v for k, v in stages.items() if k.startswith("record/")}
            put(f"- {row['folder']} の状態 {row['outcomes']}。"
                f"うち最終記録は {json.dumps(record, sort_keys=True)}。")
    put("- 段階別K2で両モデルとも同じ収録の最初の1コマについて全景と局所の各1件が確定。"
        "Qwenは2件とも正常。Gemmaは物体抽出段で3件打ち切り、最終記録は2件とも不完全。"
        "記録がない場合とは区別した。判定はこの試行の範囲に限る。")
    put(f"- 実写14本の段階別実行は予定{g['stage_runs']}本。R1の重複除外後の計画{g['one_unique']:,}レコード、"
        f"R2追加{g['dino_queries']:,}照会、R4追加{g['mixed_new']:,}レコード、R5は{g['r5']:,}レコード登録。"
        "入力や候補を共有するので加算不可。")
    put("- 25動画のQ/G単体、QD/GD、QS/GSは各204件の登録を照合。台帳を未確認の群は " +
        "、".join("/".join(sorted(g["actions"][row["folder"]], reverse=True)) for row in j
                 if row["folder"] in g["actions"] and not row["events"]) +
        "。注釈70動作の検出試験とは集計単位が異なる。")
    put("\n[実行手順と対象範囲](../../snapshot05/README.md) ／ [集計根拠](snapshot.json)。進行中の別作業や新しい実行台帳は自動反映しない。")
    return ("\n".join(lines) + "\n").encode()


def counters(rows):
    dev = [x for x in rows if x["split"] == "development"]
    hold = [x for x in rows if x["split"] == "independent"]
    check((len(dev), len(hold)), (270, 231), "splits")
    check({x["判定05"] for x in hold}, {"独立実写不足"}, "independent")
    return dict(previous=dict(Counter(x["判定04"] for x in dev)),
                current=dict(Counter(x["判定05"] for x in dev)))


def collect(saved=None):
    start = saved["start"] if saved else now()
    src = Sources()
    assets = inventory(src)
    metrics = results(src)
    reg, paths, *data = registration(src)
    prior = {x["folder"]: x for x in saved["journals"]} if saved else {}
    if saved:
        check(set(prior), set(paths), "run list")
    runs = [tasks(src, path, prior.get(path)) for path in paths]
    rows = ledger(src, data, runs)
    facts = dict(start=start, end=saved["end"] if saved else now(), assets=assets,
                 results=metrics, registration=reg, journals=runs, **counters(rows))
    sources = [dict(path=k, sha256=v) for k, v in sorted(src.index.items())]
    return {"snapshot.json": packed(facts), "REPORT.md": report(facts),
            "runs.tsv": tsv(runs), "ledger.tsv": tsv(rows), "sources.tsv": tsv(sources)}


def digests(files):
    return {name: sha(blob) for name, blob in files.items()}


def verify(out=OUT, replay=False):
    expected = json.loads((out / "checksums.json").read_bytes())
    check(set(expected), {"snapshot.json", "REPORT.md", "runs.tsv", "ledger.tsv", "sources.tsv"}, "scope")
    entries = {name: (out / name).read_bytes() for name in expected}
    check(digests(entries), expected, "saved files")
    facts = json.loads(entries["snapshot.json"])
    check(sha(report(facts)), expected["REPORT.md"], "report")
    rows = list(csv.DictReader(io.StringIO(entries["ledger.tsv"].decode()), delimiter="\t"))
    for key, value in counters(rows).items():
        check(facts[key], value, key)
    if replay:
        check(digests(collect(facts)), expected, "reconstructed snapshot")
    return facts


def create(out=OUT):
    if out.exists():
        raise FileExistsError(out)
    files = collect()
    out.mkdir(exist_ok=False)
    for name, data in {**files, "checksums.json": packed(digests(files))}.items():
        with (out / name).open("xb") as stream:
            stream.write(data)
    return verify(out)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=["preview", "create", "check", "replay"])
    args = cli.parse_args()
    if args.command == "preview":
        print(collect()["REPORT.md"].decode())
    else:
        f = create() if args.command == "create" else verify(replay=args.command == "replay")
        print(args.command, f["end"], f["assets"]["totals"], f["current"])
