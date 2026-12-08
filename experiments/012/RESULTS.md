# 実験012：物体数を与えない自由記述

2026-12-08 JST。011で実際に使用した342枚のcropを再利用。モデルには画像と固定の自由文promptのみを渡し、対象個数・ID・ラベル・BBox・関係名を渡さない。枠やIDも画像上に描かない。正解BBox由来の40枚と、004でQwenが生成した先頭4候補の2〜4物体組302枚を011と同じ順に実行した。

011と比べ、プロンプトの2か所の `{count} ` を削除し、他の文章と画像・モデル・出力形式・温度・seed・上限は同じ。新prompt：`Focus on the relevant objects in this image. What are those objects, and what visible relationships exist among them? Describe their roles in plain English. If the objects or their relationship are ambiguous, say so. Do not invent details.` Qwen3-VL 4B Q4_K_M・F16 mmproj・llama-server b12751・context4096・temperature0・seed20261208・max_tokens512・cache_prompt false。回答形式はschemaを強制しない自由文。

## 実行結果

| 対応する同一crop | 物体数あり（011） | 物体数なし（012） |
|---|---:|---:|
| 正解2物体crop：完了 | 40/40 | 38/40 |
| Qwen候補crop：完了 | 301/302 | 290/302 |
| 全342件：途中終了 | 1 | 14 |
| 正解2物体crop：HTTP要求時間中央値 | 1.87秒 | 3.95秒 |
| Qwen候補crop：HTTP要求時間中央値 | 2.05秒 | 4.25秒 |

途中終了は出力512 tokens上限に達した件数。画像読込、base64化、サーバー起動、候補生成とcrop作成はHTTP時間に含めない。全342回答の生成トークン中央値は個数あり144.5、なし324.5。Qwen候補に対する全組のHTTP時間を画像ごとに合算した中央値は21.53秒→39.76秒、要求合計は011が740.06秒、012が1482.31秒（oracle含む）。実行日・順序・生成量の違いも含み、厳密な性能差の因果推定ではない。全応答でcached tokens報告は0。GPU全体の2秒間隔の最大は4483 MiBで短いピークは見逃し得る。終了後0 MiB。

## 内容の比較と限界

011で結果を見た後に作成した同じ語彙辞書を使う補助診断では、正解2物体の40画像中、回答全文に正例の両物体に対応する語が現れたのは個数あり36、なし37。最初の文では26と15。ペアの全文共起は両方35、ありのみ1、なしのみ2、どちらも2。途中終了は共起なしとしている。**語の共起は正しい対象選択・個体同定・関係の種類・方向の正答ではない。** 長い回答は関係のない箇所でも語が出やすく、`glass` 等の多義語も過大計上する。最初の文への言及数もモデルが対象として選んだことの確実な証拠ではない。

Qwen候補302組を画像単位で「いずれかの組に両ラベル語が出る」と集約すると個数あり38/40、なし39/40だが、多数の組を試すため偶然の一致を含みうる。同じ組に正解両端のBBox候補が存在し、かつ全文に両ラベル語が現れる画像はどちらも22/40。これらも関係正答やprecisionではない。詳細・語彙辞書・全自由文は `analysis.json`、対応群の数値は `comparison.json` に保存。

例として正解person on chairの group 0013 は、個数ありでpersonとchairを選び座っていると説明、個数なしでもpersonがchairに座ると述べた。正解person wearing hatの group 0020 は、個数ありではmanとhorseを注目対象とする一方、man wearing hatも文章中で言及し、個数なしでもmanのhatを述べた。どの語を正解とみなすかには対象個体と方向の審査が必要。

**正しい物体選択率や関係回収率の比較は、人手による個体・向きの確認が終わるまで未確定。** [対応画像と両回答の審査ページ](review.html)、空欄の `review.csv`、[審査基準](REVIEW_GUIDE.md) を用意した。011の `review.csv` とは別であり、実行中・作業中の011審査表を変更していない。group_indexは共通なので、011の既存審査を転記するときは基準とIDを照合する。空欄やuncertainを正解／誤りと決めつけない。再利用画像40枚の探索的試験で、一般化性能やprecisionは測定していない。

## 再現

固定計画・実行スクリプトは `e96517b`。[011の記録](../011/RESULTS.md)と[003の環境](../003/REPRODUCE.md)を準備。画像・作者は[003/ATTRIBUTION.md](../003/ATTRIBUTION.md)、011の `crops/` をそのまま使い、SHA-256を照合する。モデルはGit外、[取得元・hash](../001/results/qwen-4b/model.json)に記録。`run.py` の実行時SHA-256（LF bytes）`793515b6703b2876be436847a512aa9df146544e905654887cb81626d121ed34`。

```powershell
.local/sgg-env/Scripts/python.exe experiments/012/run.py
.local/sgg-env/Scripts/python.exe experiments/012/analyze.py
.local/sgg-env/Scripts/python.exe experiments/012/verify.py
.local/sgg-env/Scripts/python.exe experiments/012/compare.py
.local/sgg-env/Scripts/python.exe experiments/012/make_review.py
.local/sgg-env/Scripts/python.exe experiments/012/aggregate_reviews.py
```

別作業コピーで実行する。`run.py` は結果を上書き、`make_review.py` は012のreview.csvを空欄で作り直すので入力済みの表に実行しない。`aggregate_reviews.py` は人手CSVを上書きせず、空欄・uncertainを保留として別JSONに出力。`analyze.py` の003関数importは003の集計を再生成する。`runs/` は342要求のprompt・画像hash・生応答・出力・設定・時間・ログ、`verification.json` は個数だけを削除したprompt・画像hash・生成設定の照合結果。`analysis.json` と `comparison.json` は語彙共起と対応画像の補助集計である。
