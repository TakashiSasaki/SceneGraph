# 実験015の写真と関係を、方式名を伏せて確認する

モデルが提案した「人がボトルを持つ」などの関係を、人が写真で確かめるための資料です。**審査票を作成、復元できることと、人が判定を終えたことは区別します。人手による適合率は未確定です。** [自動採点](../../../experiments/015/RESULTS.md)の主な指標は、あらかじめ指定した関係を回収した写真の数です。

|資料|写真|グラフの評価枠|提案された辺|確認項目|
|---|---:|---:|---:|---:|
|動作確認 `dev8`|8|288|1,335|700|
|開発 `dev40`|40|1,440|5,140|2,695|
|独立 `test`|60|3,060|9,758|4,638|

- 開発8枚は40枚に含まれます。独立60枚は固定36方式と、そのうち事前に選んだ20枚に対する追加試験です。グラフの評価枠には出力が空のものや途中で失敗したものも含みます。
- 同じ写真、両端の枠と名称、述語、向きが同じ辺は1回で確認できます。似ている枠を目視でまとめる処理はありません。判定を集計するときは元の条件別に戻します。出力されなかった物品や辺を、この票から採点することはできません。
- 元の審査票を再構成する[記録](files.json)には表示項目、監査用の対応、試行と画像のSHA-256が含まれます。人の判定、審査者の氏名、メモは含みません。

## 最初に開発写真で試す

[軽量な導入手順](../../MINIMAL.md)の1、2を `master` で実行し、同じPowerShellで続けます。リポジトリ全体を取得した場合は最初の1行を省略します。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-review.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/review_packets.py dev8 --save
& $p -B -X utf8 reproduce/review_packets.py dev8
& $p -B -X utf8 reproduce/review_packets.py dev40 --save
& $p -B -X utf8 reproduce/test_review_packets.py
~~~

`experiments/015/readiness/.local/public-dev8/blind/index.html` をブラウザーで開きます。40枚版は `public-dev40` です。追加のモデルやGPUは不要です。`--save` は足りないファイルを作成し、既存ファイルの差異があれば止まります。省略すると照合だけを行います。

## 独立60枚を復元する

Gitに収録した記録と、追加のJPEG 60枚（約18 MiB）を使用します。

~~~powershell
& $p -B -X utf8 reproduce/restore.py test-images
& $p -B -X utf8 reproduce/restore.py --offline --verify test-images
& $p -B -X utf8 reproduce/review_packets.py test --save
& $p -B -X utf8 reproduce/review_packets.py test
~~~

出力は `experiments/015/readiness/.local/public-test/` です。[匿名化した提示順の生成規則](../../../experiments/015/readiness/review_edges.py)と同じ順序で、画像、ページ、判定前の全項目、元の辺への対応表、集計前の件数を照合します。確認用に[開発画像の出典](../../../experiments/003/ATTRIBUTION.md)と[独立画像の出典](../../../experiments/015/dataset/ATTRIBUTION.md)も取得します。写真には表示時に枠を重ねます。

## 審査と集計

1. 審査時は `blind` 内だけを見ます。`audit` 側の条件名、元のグラフ、正解資料は判定終了まで見せません。公開済みの結果を知っている場合は、その事実も記録します。
2. 審査者IDには仮名を使い、A・Bの物体、名称、位置と、AからBへの関係を確認します。見えず判定できない場合は「不明」を選んで理由を書きます。閉じる前に「判定履歴を保存」を押します。再開には同じIDと保存したJSONLを使います。保存先は審査票フォルダーの外にします。氏名や判定履歴をGitに加える必要はありません。
3. 集計には[元の集計器](../../../experiments/015/review_human.py)を使います。次の例の末尾を保存したファイルの実際のパスに替えます。複数人分を渡す場合は空白で区切ります。

~~~powershell
& $p -B -X utf8 experiments/015/readiness/review_edges.py tabulate public-test "$HOME/Downloads/review-example.jsonl"
~~~

審査者別・項目別の最終判定を使います。3欄のいずれかに誤りがあれば誤り、誤りがなく不明があれば不明です。未審査が残る方式の適合率は算出しません。全て審査した方式は、不明を除く適合率と不明率、不明を全て誤り・全て正解とした範囲で読みます。複数人が同じ項目を見た場合は、判定の組み合わせも出力します。

## 動作検査

3種類を作成済みでChromeがある場合、表示と一時的なテスト入力も検査できます。画像の読み込み、先頭の枠とラベル、未記入時の停止、「不明」の理由、ページ移動、判定履歴の書き出しと読み戻しを確認します。テスト入力は人の判定と混ざらないように破棄します。

~~~powershell
& $p -B -X utf8 reproduce/test_review_packets.py --browser "C:/Program Files/Google/Chrome/Application/chrome.exe" --group all
~~~

## 試行の台帳から組み直す場合

上の資料に加えて[配布台帳](../../ARCHIVES.md)から元の処理記録を復元し、`--from-runs` を使うと、画像や表示ページの検査に加えて、元のグラフから得た項目、対応表、状態別の件数、試行のハッシュも照合できます。追加試験を含む独立60枚では、元の検出配列や親試行の切り出しも検査します。`test` と `test-extra` は合計約1.72 GiBで、同じファイルを再度取得する必要はありません。旧版の軽量取得で `summary.json` がない場合は、最新版の `reproduce/sparse-review.txt` を使って冒頭の1行を再実行します。

~~~powershell
& $p -B -X utf8 reproduce/restore.py --link dev8-v1-records dev40-v1-records
& $p -B -X utf8 reproduce/review_packets.py dev8 --from-runs
& $p -B -X utf8 reproduce/review_packets.py dev40 --from-runs
& $p -B -X utf8 reproduce/restore.py --link test test-extra
& $p -B -X utf8 reproduce/review_packets.py test --from-runs
~~~
