# 物品列挙から直接の収納先まで比較する

[判定前に決めた手順](PLAN.md) ｜ [物品の候補を作る手順](../README.md) ｜ [候補を固定した過去の比較](../../RESULTS.md)

## 公開した判定を再現する

[結果](RESULTS.md) ｜ [全936件](trials.tsv) ｜ [回答の重なり](overlap.tsv) ｜ [応答とログ](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-pool-20261222)

[軽量な取得手順](../../../../MINIMAL.md)の手順1・2を使います。公開版に固定するときは `--branch evidence-pool-20261222` を指定します。以下は追加で約13.8 MiB。既に取得済みのZIPがある場合は再利用されます。モデルの再実行はありません。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-locate-first cpu-inventory-first cpu-pool-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-images cpu-locate-first cpu-inventory-first cpu-pool-first
& $p -B -X utf8 reproduce/inventory_links.py first --verify --compare
& $p -B -X utf8 reproduce/location_overlap.py --links
~~~

最後のコマンドは[別の候補枠への対応](../RESULTS.md)も調べます。`overlap.tsv` の `offered` は全ての行で上位3個を対象にした提示の検査です。`trials.tsv` の `offered_both` は位置規則に限り先頭の1個で同じ検査をします。

## 新たに関係を判定する

[写真24枚の物品列挙](../README.md)の試行名を `local` とした場合の手順です。写真とCPU環境を用意した同じ作業フォルダーで実行します。以前の回答は比較対照に必要です。

~~~powershell
& $p -B -X utf8 reproduce/restore.py cpu-locate-first
& $p -B -X utf8 reproduce/test_inventory_links.py -v
& $p -B -X utf8 reproduce/inventory_links.py --inventory local
& $p -B -X utf8 reproduce/inventory_links.py local --inventory local --prepare-only
& $p -B -X utf8 -u reproduce/inventory_links.py local --inventory local
& $p -B -X utf8 reproduce/inventory_links.py local --inventory local --verify
~~~

3行目までは新たな推論はありません。既存の生応答から前段の物品列挙を再計算し、対象候補なし、重複しない要求、以前の試行と共用する要求、追加で送る件数を表示します。4行目で入力を固定し、5行目で実行します。停止時は5行目と同じコマンドを使ってください。独立に全ての固有回答を生成する場合は、別の試行名と `--fresh` を準備時と実行時に指定します。

`.local/cpu-still/cpu-pool-local/` に保存します。論理上の比較数は各写真13候補集合×3種類の判定役で936件です。位置規則は生成を行いません。モデル判定は最大624件です。`design.json` の `cells` と `calls` で条件と生成の対応を追えます。`comparison.json` の `selected` に記録した `reused` が真なら、試行IDは `cpu-locate-first` のものです。同じ応答を何度利用しても別の推論とは数えません。

`rows` の `stage` は、両端の検出と上位3個の候補で正しい組が選べるかを表します。`decision` は実際の判定を保留・欠測・無効・物品・相手・述語・一致に分けます。位置規則は先頭の物品のみ、モデルは最大3個から選ぶので、各行の `offered_both` はそれぞれの制約を反映します。実写の不一致には要確認の案内を含みます。
