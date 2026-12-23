# Gemmaが生成を始められなかった1件

[比較計画](PLAN.md) ｜ [元の要求](raw/3b/3b88babeabf445d3a3a767ddebd5d55e/input.json) ｜ [切り出し画像](raw/3b/3b88babeabf445d3a3a767ddebd5d55e/crop.jpg) ｜ [実行と後段の対応](event.json) ｜ [要求の復元](../rejection_case.py)

合成の入れ子の5枚目、Gemma単体の局所再確認 `r1-local/review/0/r22_00000004`。2026年12月24日 01:32:09 JSTに、画像と指示を合わせた入力8,416トークンがサーバーの枠8,192を超え、HTTP 400で拒否された。生成の途中で上限に当たった要求とは処理が異なる。

- 13,479文字の指示文に、候補15個の品名7,036文字（最長は `n112` の3,931文字）と前回の回答9個の品名2,918文字が含まれた。文字数とトークン数は異なる。
- この画像の単体・局所の再確認16要求のうち、正常14、形式不正1、入力上限超過1。拒否のあった組から節点や辺を補わず、結合結果には `invalid_graph` の理由と試行先を残す。画像単位の記録は `incomplete`。この組は[全景と局所の初回判定](../views/README.md)のDINO併用分には含めない。

[単体全体で初回の判定と再確認を比べた916組](REVIEWS.md)で、この失敗が他の条件でも発生するかを調べた。

## 元の入力を検算する

[軽量手順1と2](../../../../reproduce/MINIMAL.md)で `master` を取得したフォルダーから実行する。モデルのダウンロードは不要。入力のSHA-256、画像と送信用の本文、HTTP応答のバイト列、サーバーが返した超過理由が一致することを確かめる。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-context.txt | git sparse-checkout add --stdin
& $p -B -X utf8 experiments/016/scope_grid/rejection_case.py
& $p -B -X utf8 reproduce/recheck_context.py --check-plan
~~~

## CPUで同じ要求と、品名を切り詰めた場合を試す

[CPU追試の準備](../../../../reproduce/CPU.md)の環境で、GemmaとCPU版の実行ファイルを取得する。新しい出力だけを `.local/context-review/local` に書く。既存の試行名は再利用できない。元の記録も他の推論も更新しない。

~~~powershell
& $p -B -X utf8 reproduce/models.py G cpu
& $p -B -X utf8 reproduce/recheck_context.py --run local
~~~

[実行前に登録した4条件](plan.json)のうち `original` はGPUで拒否された送信本文と同一。CPU実行時はサーバーを1回だけ起動しCPU側に全層を置く。入力が通るか、最後まで出力するか、形式が正しいかをそれぞれ確認する。

## 品名を短くした結果

[実行前のコミット](https://github.com/TakashiSasaki/SceneGraph/tree/27b0c05a254c84a28d276654c78e4ee5ad864b29)を別フォルダーに取得し、2026年12月24日にGemma 4 E4B IT Q4_K_MをCPUで1回起動して[4要求](cpu/results.json)を実行した。候補の品名、前回の回答の品名を別々に先頭96文字までとした。

|条件|入力トークン|生成トークン|結果|復号後の節点／辺|
|---|---:|---:|---|---:|
|そのまま|8,416|―|HTTP 400、GPUの拒否応答と同じバイト列|―|
|前回の回答だけ短縮|7,290|902|合計8,192で打ち切り|―|
|候補だけ短縮|3,455|733|復号成功|9／3|
|両方短縮|2,329|733|復号成功|9／3|

**候補側を短くした2条件では生成文が一致したが、1つの収納先を選べなかった。** どちらも暫定回答と同じ順序の9個のIDを返し、同じ3本の `inside` を出力した。対象 `n113` に親 `n48`、`n74`、`n110` を同時に指定しており、直近の親を最大1つとする指示に反する。表の「復号成功」は指定の構造で読み取れたという意味に限る。

次のコマンドで、この表の各行を[CPUの応答本文](cpu/)と照合できる。表示順は条件名、HTTPコード、判定、入力・生成トークン、節点数・辺数・除外した辺の数。`None` は欠測。2行目のテストで、同一の生成文と3つの親を確認する。

~~~powershell
& $p -B -X utf8 reproduce/recheck_context.py
& $p -B -X utf8 experiments/016/scope_grid/test_context_error.py
~~~

## 入力拒否の扱いと既存の結果

本実験の[応答確認](../../stage_audit/replay.py)は、もともとHTTPエラーを判別していた。追加分析では、入力超過を示す応答のコード、種類、入力長、上限、送信内容と応答のハッシュ、処理時間を照合する。未対応のエラーや、拒否に生成結果を併記した記録では検査を止める。

- [生成中の反復](../prefix/audit.py)で入力拒否も1要求として残し、生成トークンは欠測、調べられる文字は0、検知はなしとする。正常に空の結果が生成された場合と分ける。
- [同じ入力の再処理](../repeated_inputs/repeats.py)で拒否の応答本文と種類を記録する。成功した要求の再利用には加えない。
- [ID重複の整理](../response_check/recover.py)と[品名の補完](../response_check/empty/empty_labels.py)では、生成前の拒否を修正できる物体として扱わず、失敗理由を残す。

[変更前のプログラム](https://github.com/TakashiSasaki/SceneGraph/tree/645174ade7cff8dbe4c8956b183e452a3ee604e5/experiments/016/scope_grid)と、[記録した識別値](diagnostic_versions.json)を対応させた。すでに公開した77件の検算記録はファイルごとにSHA-256を固定し、以前と同じ入力・結果を再計算できるかを[照合する](../diagnostic_proof.py)。この照合では指定した旧版から指定した更新版へのプログラムの変更だけを認める。旧記録を書き換えず、新規の記録には[拒否の検査](../context_error.py)と版の照合に使ったプログラムのSHA-256も含める。
