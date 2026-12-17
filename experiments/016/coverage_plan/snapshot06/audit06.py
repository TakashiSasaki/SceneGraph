"""Map verified photo results to the original ledger, independent split unchanged."""
import argparse
from collections import Counter
from evidence06 import HERE, Sources, check, fixed, grid, storage_pairs
from audit05 import packed, tsv, digests

OUT = HERE.parent / "reports/progress-06"
FULL = "開発出力あり"


def ledger(prior, number):
    updated = {
        "development/track/-/-/appearance+text+parent/-/-": (
            "補助試験のみ", "A09", "同じ合成24配置。2しきい値と4種類の読取、外観と親の有無。実写の同一性を除く",
            "render_tracks/context/reports/evidence.jsonl.gz")
    }
    for name in ("all-sampled", "parent+adjacent+nearest3"):
        updated[f"development/pairs/-/-/{name}/-/-"] = (
            "補助試験のみ", "A07", "収納24枚の固定候補。2生成順で照合。開閉前後の追跡を除く",
            "pruning/storage/reports/photos.jsonl.gz")
    for stage, name, prev, needs in (
        ("box", "0.20", FULL, 1), ("box", "0.30", FULL, 1),
        ("scope", "full", FULL, 1), ("scope", "local", FULL, 1),
        ("scope", "subdivide1", "当該試験未確認", 2),
        ("scope", "subdivide2", "当該試験未確認", 3),
        ("scope", "tile", "補助試験のみ", 4),
    ):
        if number >= needs:
            updated[f"development/{stage}/-/-/{name}/-/-"] = (
                prev, "C02", f"合成の入れ子収納6枚。2しきい値が揃った{number}組まで。画像ごとの未完成を含む",
                "scope_grid/pairs/")
    rows = []
    for original in prior:
        key, old = original["condition_id"], original["判定05"]
        tag, note, path, new = "", "", "", old
        if key in updated:
            prev, tag, note, path = updated.pop(key)
            check((original["split"], old), ("development", prev), key)
            new = FULL
        rows.append(dict(**original, 判定06=new, 追試=tag, 補足06=note, 資料06=path))
    check(updated, {}, "unassigned IDs")
    hold = [x for x in rows if x["split"] == "independent"]
    check(Counter(x["判定06"] for x in hold), {"独立実写不足": 231}, "holdout")
    check(len(rows), 501, "scope")
    return rows


def report(rows, stats, sources):
    dev = [x for x in rows if x["split"] == "development"]
    check(len(dev), 270, "development")
    before, after = (Counter(x["判定" + k] for x in dev) for k in ("05", "06"))
    table = "\n".join(f"|{s}|{before[s]}|{after[s]}|{after[s]-before[s]:+d}|" for s in sorted(before | after))
    totals = Counter()
    lines = []
    for row in stats:
        k = row["block"]
        totals.update({n: v for n, v in row.items() if n != "block"})
        lines.append(f"|[{k}](../../../../scope_grid/pairs/{k}/conditions.tsv)|{row['ok']}/36|"
                     f"{row['hits']}|{row['paths']}|{row['comparisons']}|{row['tasks']}|")
    return f"""# 実験016　写真の検証を反映した第6版

[501条件](ledger.tsv) ｜ [前回](../../progress-05/REPORT.md) ｜ [照合した{sources}ファイル](sources.tsv) ｜ [再現手順](../../../snapshot06/README.md)

**独立231行は全て保留。** 同じ現物を追える別の24場面×3時点、未使用240問、独立審査が必要。開発270行は以下の通り。「開発出力あり」は条件に該当する保存結果の存在を示し、予定数の消化や精度達成を意味しない。

|開発行の区分|前回|今回|差|
|---|---:|---:|---:|
{table}

## [A07　絞り込み](../../../../pruning/storage/RESULTS.md)

同じ写真24枚、8経路、2種類の生成順、組を選ぶ8方法で3,072件を照合し、全ペア・親と左右と近傍3の2行を更新した。各生成順の全組で4,778要求、絞り込み後は1,669要求。各方法の192件中、前段失敗100、候補なし32、1〜20個37、21個以上23。開閉をまたぐ同一性は別途必要。

[主語先での判定](../../../../still_storage/subject_order/RESULTS.md)の4,829応答と比較した864グラフ、[検索](../../../../still_storage/search/)の54方式×24問×4規則、[幾何による選別](../../../../still_storage/resolve/RESULTS.md)の4,608件、[重複統合](../../../../still_storage/resolve/duplicates/RESULTS.md)の14,688件は同じ素材の分析。検索の元の動画条件に振り替えない。

[全写真を横断した検索](../../../../still_storage/search/across/README.md)では1,296グラフ、46,656対象、同一の問いをまとめた42,768検索を検算した。独立した写真や動画検索の条件は増やさない。

## [A09　外観・文字・親による同一性](../../../../render_tracks/context/RESULTS.md)

同じ24配置144コマで32条件、計768試行。各条件の近接852組、異時点834組の記録を確認。文字読取3,282回と再実行が一致した。領域外の表示が出た4件から採用された文字はない。該当する追跡1行だけを更新した。[時点を指定した検索](../../../../render_tracks/context/query/RESULTS.md)30,720件と[移動の追試](../../../../render_tracks/context/reappear/RESULTS.md)72条件×24配置×12組も同じ合成データの分析。

## [C02　範囲と深さ](../../../../scope_grid/RESULTS.md)

両しきい値を再照合した先頭{len(stats)}/12組。1組は単体2条件とDINO併用4条件を同じ6枚で評価した36グラフ。合成1配置の6枚で各条件の母数は直接関係66本、2段の包含32区間。両端の種類と位置も必要。各列は6条件の延べ件数。工程記録には再利用・内部処理・失敗も含む。

|モデル・初期タイル・深さ|完成|正しい直接関係|正しい2段|対比較|工程記録|
|---|---:|---:|---:|---:|---:|
{chr(10).join(lines)}
|合計|{totals['ok']}/{totals['graphs']}|{totals['hits']}|{totals['paths']}|{totals['comparisons']}|{totals['tasks']}|

[数値表](blocks.tsv)は0.20・0.30が未照合の組を含まない。初期タイルなしでも区画の切り出しがあり、1要求12件は全景の総数上限と別。深さ2の初期タイルなし0.20は[C01の結果](../../../../stage_audit/RENDER_RESULTS.md)を使用。C01の150グラフ・4,791工程を重ねて加算しない。動画14本のK2や再検索の原条件、現物の移動・履歴はこの集計の対象外。

前回の資料と判定を残し、追加の証拠を確認できた行だけに追記した。写真枚数・動画数の再調査と全501条件の再実行は実施していない。
""".encode()


def collect(number):
    src = Sources()
    prior = fixed(src)
    storage_pairs(src)
    stats = grid(src, number)
    rows = ledger(prior, number)
    files = {"ledger.tsv": tsv(rows), "blocks.tsv": tsv(stats),
             "sources.tsv": tsv([dict(path=k, sha256=v) for k, v in sorted(src.index.items())]),
             "REPORT.md": report(rows, stats, len(src.index))}
    return {**files, "checksums.json": packed(digests(files))}


def publish(files, dest, save):
    if save:
        dest.mkdir(exist_ok=False, parents=True)
        for name, body in files.items():
            with (dest / name).open("xb") as stream:
                stream.write(body)
    check(digests({k: (dest / k).read_bytes() for k in files}), digests(files), "snapshot mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("preview", "create", "replay"))
    parser.add_argument("--blocks", type=int, required=True, choices=range(1, 13))
    args = parser.parse_args()
    result = collect(args.blocks)
    if args.command == "preview":
        print(result["REPORT.md"].decode())
    else:
        if args.blocks not in (3, 6, 12):
            parser.error("use preview for partial depth groups")
        publish(result, OUT / f"{args.blocks:02}", args.command == "create")
        print(args.command, args.blocks, digests(result)["checksums.json"])
