# 完成したグラフに物品と箱が残ったのに、なぜ探せなかったか

[合成の入れ子収納](../experiments/016/scope_grid/RESULTS.md)の全432グラフで、正式な採点に使えたのは44グラフ。中身の種類と位置が合い、親箱も同じ基準で対応したのは**延べ9件だけ**だった。全てQwen単体で扱ったP7ボトル。それらのグラフにはボトルを主語にした辺が1本もなかった。

[9件の物体IDと辺](results/item-edges.tsv) ｜ [関係の種類別の分母](results/direct-edges.tsv) ｜ [候補をまとめる前の比較](CONTENTS.md) ｜ [候補を組み直した場合](PARENT_OPTIONS.md)

## 分母を確認する

1配置の3時点、2視点で撮った6枚の直接関係は画像順に14、12、7、7、14、12件。合計66件のうち中身から箱へ20件、箱から箱へ24件、何かの上にある16件、場所にある6件。全72条件で4,752件のうち、直接の包含は3,168件、そのうち中身が子なのは1,440件。どの分母にも同じ物品が繰り返し登場する。

|中身→箱|総数|完成グラフに含まれる正解|両方の位置が一致|両方の種類と位置が一致|親・述語・向きも一致|
|---|---:|---:|---:|---:|---:|
|Qwen側|720|140|112|9|0|
|Gemma側|720|30|24|0|0|

各モデルに単体とDINO併用を含む。分母は正解側の関係数。完成グラフ中でも、物体が欠けた場合は失敗に含めた。位置だけでの対応と、種類を要求する対応はそれぞれ別に計算している。

## 9件のうち、モデルが本当に親を選べたのはどの入力か

1. 最終グラフで対応した物品IDと親IDを、関係の[再確認の要求](../experiments/016/scope_grid/OPPORTUNITY.md)までたどった。**8件では同じ両端が選択肢にあり、上限に達せず正常な応答があった**。残る1件は画像01で、物品の対応IDが候補時点の `n86` から採点時の `n38` に変わった。この1件は同じIDで選べたという集計に入れない。
2. 8件のうち6件が移動後の画像05。タイルなしで追加分割0、1、2段の[再確認要求が重複](../experiments/016/scope_grid/repeated_inputs/RESULTS.md)しており、全景と局所の各1種類にまとまった。残る2件は移動前の画像01。**別々の要求は4種類、画像は2枚、物品は同じボトル1本**だった。
3. 採用したグラフのボトルに接続した辺を照合した。9件中、全景5件では他の物体からボトルに向かう辺だけがあった。局所4件には接続した辺自体がなかった。例えば画像01の全景では親箱 `n11` がボトル `n25` の上にあるという辺で、求める `n25 inside n11` と述語も向きも違った。全てが単純な向きの反転だったとは言えない。

この結果は該当する9件の最終グラフについての診断。全候補での再確認の成否、未完成のグラフ、他の物品や実写での成功率とは分けて扱う。[別試験で出力の順序を変えた結果](cases/box/order/RESULTS.md)も参照。

## Gitの記録から追試する

[軽量クローン手順1](MINIMAL.md)を `master` で実行し、リポジトリの先頭で次を実行する。1行目は軽量クローンだけに必要。配布ZIPやGPUは不要。Python 3.12の標準ライブラリを使う。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-direct-edges.txt | git sparse-checkout add --stdin
py -3.12 -B -X utf8 -S reproduce/direct_edges.py
py -3.12 -B -X utf8 -S reproduce/test_direct_edges.py
~~~

[検算コード](direct_edges.py)は保存済みの物体対応に基づき、正解と予測グラフのID、画像、直接の関係、同じ要求に入った候補、反復要求を照合する。末尾は `9 typed item pairs, 8 same usable IDs, 4 distinct requests`。物体の割り当て自体を計算し直す場合は[再採点の手順](README.md)を使う。

## 72条件の表も照合する

2026年12月26日に全24試行の比較表が揃った。上記の手順に加え、[再採点用の環境](README.md)を用意する。次の `$p` は `reproduce/replay.txt` を導入したPythonを指す。通常のクローンでは最初の行を省ける。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-grid.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/direct_edges.py --tables
~~~

[全条件の比較](../experiments/016/scope_grid/reports/REPORT.md)・集計・比較明細を元の集計関数で再作成し、保存された3ファイルと比較する。末尾が `72 conditions and 1,224 paired comparisons verified` なら一致。
