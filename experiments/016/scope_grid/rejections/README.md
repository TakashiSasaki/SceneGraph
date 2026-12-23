# Gemmaが生成を始められなかった1件

[比較計画](PLAN.md) ｜ [元の要求](raw/3b/3b88babeabf445d3a3a767ddebd5d55e/input.json) ｜ [切り出し画像](raw/3b/3b88babeabf445d3a3a767ddebd5d55e/crop.jpg) ｜ [実行と後段の対応](event.json) ｜ [要求の復元](../rejection_case.py)

合成の入れ子の5枚目、Gemma単体の局所再確認 `r1-local/review/0/r22_00000004`。2026年12月24日 01:32:09 JSTに、画像と指示を合わせた入力8,416トークンがサーバーの枠8,192を超え、HTTP 400で拒否された。生成の途中で上限に当たった要求とは処理が異なる。

- 13,479文字の指示文に、候補15個の品名7,036文字（最長は `n112` の3,931文字）と前回の回答9個の品名2,918文字が含まれた。文字数とトークン数は異なる。
- この画像の単体・局所の再確認16要求のうち、正常14、形式不正1、入力上限超過1。拒否のあった組から節点や辺を補わず、結合結果には `invalid_graph` の理由と試行先を残す。画像単位の記録は `incomplete`。この組は[全景と局所の初回判定](../views/README.md)のDINO併用分には含めない。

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
