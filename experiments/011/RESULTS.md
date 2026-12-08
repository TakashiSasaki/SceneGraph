# 実験011：切り出し画像と物体数だけによる自由文の関係説明

2026-12-08 JST。対象物体のID・ラベル・BBoxはQwenへのプロンプトに含めず、枠やIDも画像に描かず、切り出した画像と物体数のみを与えた。指示は `Focus on the {count} relevant objects in this image. What are those {count} objects, and what visible relationships exist among them? Describe their roles in plain English. If the objects or their relationship are ambiguous, say so. Do not invent details.`。関係語彙・構造化schemaは制約しない。

## 実施条件と結果

| 切り出し範囲の決定 | 物体数 | 画像・組数 | 完了 | 中央HTTP要求時間 |
|---|---:|---:|---:|---:|
| 正解関係の両端BBox | 2 | 40 | 40 | 1.87秒 |
| Qwen自身の検出結果 | 2 | 173 | 173 | 1.79秒 |
| Qwen自身の検出結果 | 3 | 104 | 104 | 2.54秒 |
| Qwen自身の検出結果 | 4 | 25 | 24 | 2.94秒 |

Qwen 4物体の1件（group 211）は同じ文章を繰り返し上限512 tokensで途中終了し、完了扱いしない。正解2物体の40件を先に処理し、続けてQwenの候補302組を処理した。Qwen候補は004の保存済み単体出力の先頭最大4ノードをそのまま使う。出力順は信頼度順とは限らない。同じ画像の2〜4物体の全組合せをそれぞれ試した。GT bbox IoU≥0.5・ラベルで判定すると、Qwen候補のいずれかに対象の両端が揃うのは23/40画像。ただし、候補が揃ってもモデルに対象を指定できているわけではない。

## 自由文の分析と限界

正解2物体40画像のうち、回答全文に正例の両ラベルの類義語が出現したのは36画像、回答の先頭文に両ラベルの類義語が出現したのは26画像だった。これらは**物体選択率や関係の回収率ではない**。物体名が出ても別個体、所有格や背景への言及である場合があり、述語・方向・否定も判定していない。使用した語彙辞書は実行中に出力を見た後に作成した事後的な補助診断で、`analysis.json` に辞書と全文を保存した。例えば `woman's hat and her glasses` はwomanとhatを含むが、回答が選んだ対象をpersonとhatと断定できない。一般語glassをwine glassに含めるなど多義語の過大計上もある。

Qwen候補全302組を画像単位で統合すると、対象両端を含む候補群があり、かつ同じ候補群の全文に両ラベルの類義語が出たのは22/40画像、先頭文に出たのは17/40画像。複数の組で最大値をとるため共起数は増えやすく、関係の正答や前回のエッジ回収数とは比較できない。対象両端が候補に存在しない画像の回答にも、偶然その語が現れることがある。

具体例：

* 正解 `person holding dog` の group 0000 は「person and dog」を選んだが、犬が人の近くを歩いているという説明で、対象個体も含めて正しいholding関係を確認できない。
* 正解 `person on chair` の group 0013 はpersonとchairを挙げ、「person is seated on the chair」と方向を明示した。自由文とGTが対応する可能性のある例で、対象BBoxとの独立した人手照合が必要。
* 正解 `person wearing hat` の group 0020 は注目物体をmanとhorseと説明しつつ、本文中でmanがhatを着用しているとも述べた。語の共起、選択対象、関係の言及は区別が必要。

**正確な対象選択率・関係正答率はまだ算出していない。** 対象外物体がcropに残るうえ、自然文だけでは同一カテゴリのどの個体を指すか曖昧なためである。正解対象と元画像・実際のcrop・全文を並べた[審査ページ](review.html)と、`review.csv` を保存。左の元画像上の緑・赤枠は審査用のGTであり、モデルに渡したcropには枠・ID・ラベルは描いていない。利用者による先頭40件の独立確認は進行待ち。未確認・不明を誤答または正答と決めつけない。

## コストと記録

同一Qwen3-VL 4B Q4_K_M、F16 mmproj、llama-server b12751、温度0、seed20261208、context4096、出力最大512 tokens、cache_prompt false。全342応答で報告されたcached tokensは0。HTTP要求時間はQwen候補302組で計663.45秒、40画像単位で合算した中央値21.53秒（候補生成、画像読込・切出し、base64化、モデル起動は除く）。GPU全体の2秒間隔サンプル最大4483 MiBで、短いピークは見逃す可能性がある。終了後GPU使用0 MiB。

入力・runnerは `cca4838` で固定。語彙共起の評価規則は出力を見た後に作成したため、事前固定評価とは区別する。[PLAN.md](PLAN.md) 参照。元画像と画像出典・作者は[003/ATTRIBUTION.md](../003/ATTRIBUTION.md)、モデルの取得元・hashは[model.json](../001/results/qwen-4b/model.json)。モデル重みはGit外。実行時SHA-256（LF bytes）：`run.py` `ef9b88b7c2d5d6b0f844236acb3cfdb57521570ebeb5de6df69c0b0643cc9362`、`prepare.py` `0a9059223fd55b52713ccdcb8501cab1f181a43b67fd8e27cc8e441b9738461b`。

`crops/` は実際の342入力画像、`groups.jsonl` は元画像・bbox・切出座標・hashと候補由来を記録。`runs/` に各要求のprompt・画像hash・条件、生応答、自由文、終了状態、時間、server log・GPUサンプルを保存。`verification.json` は全入力hashと、送信promptが物体数だけを変えた固定文でschema制約がないことを照合した結果。`analysis.json` は事後的な語彙共起と全自由文である。`review.csv` は人手確認用（yes/no/uncertain、未入力は未確認）、`aggregate_reviews.py` は回答が記入された場合に未確認・不明を保持した集計を行う。

## 追試

[003の環境手順](../003/REPRODUCE.md)に従いモデルとb12751を準備し、004のQwen単体出力と008のoracle cropを使う。結果、画像、審査表を上書きするので別の作業コピーで実行する。

```powershell
.local/sgg-env/Scripts/python.exe experiments/011/prepare.py
.local/sgg-env/Scripts/python.exe experiments/011/run.py
.local/sgg-env/Scripts/python.exe experiments/011/analyze.py
.local/sgg-env/Scripts/python.exe experiments/011/verify.py
.local/sgg-env/Scripts/python.exe experiments/011/make_review.py
.local/sgg-env/Scripts/python.exe experiments/011/aggregate_reviews.py
```

`make_review.py` はレビュー表を空欄で新規作成するため、入力済みの表に対して実行しない。`aggregate_reviews.py` は既存のreview.csvを読み取るだけで表を上書きしない。`analyze.py` は003のscore関数をimportするため003の集計も再生成する。画像処理はPillow 13.0.0、JPEG quality 95／subsampling 0。語彙共起や今回の40画像の値を一般性能やprecisionと扱わない。
