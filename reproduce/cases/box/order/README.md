# 物品と箱の向きが逆になる原因を調べる

[試験の設計](PLAN.md) ｜ [P7の画像と元の応答](../README.md) ｜ [順序を変えて送る処理](../../../p7_order.py)

JSONをキー名の辞書順で送ると、辺の中では `object_id` が `subject_id` より先に来ます。ボトルを箱の中に入っていると判定してほしいのに、元のGemmaは逆向きに出力しました。この試験では主語と目的語のどちらを先に書かせるか、物品と関係のどちらを先に書かせるかを別々に変えます。

## 公開結果を検算する

[結果](RESULTS.md) ｜ [比較画面](review.html) ｜ [判定表](trials.tsv) ｜ [生応答](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-order-20261222)

正しい親候補を与えた8入力に対して、関係の主語を先に出力させると、Gemmaは正しい親だけを記録できた回数が0件から4件になりました。Qwenは同じ変更で0件のままでした。同じ合成画像の全景と切り抜きで比べた結果です。比較画面は手元で開けます。

[軽量な導入手順](../../../MINIMAL.md)の手順1・2を使ってください。試行時のデータを固定する場合は手順1のブランチを `evidence-order-20261222` にします。以下はCPUでの再集計です。重みやGPUは不要です。ZIPを2個、計17,949,166バイト取得します。

~~~powershell
& $p -B -X utf8 reproduce/restore.py cpu-p7-first cpu-order-first
& $p -B -X utf8 reproduce/restore.py --offline --verify cpu-p7-first cpu-order-first
& $p -B -X utf8 reproduce/p7_order.py first --verify --compare
& $p -B -X utf8 reproduce/p7_order_report.py first --check
~~~

`original text matches 24 / 24` と表示され、前回と重なる入力の判定を確認できます。最後に比較画面と判定表を生応答から生成してGitにある版とバイト単位で比較します。

## 準備と実行

[軽量な導入手順](../../../MINIMAL.md)の手順1と2で新しい `master` を使用します。最初の2行で固定した要求と照合し、テスト用の応答で送信と再開を確認できます。

~~~powershell
& $p -B -X utf8 reproduce/p7_order.py
& $p -B -X utf8 -m unittest discover -s reproduce -p test_p7_order.py -v
~~~

[96要求](design.json)の照合値は `791ca7aa6c51f76faf6db6c8993562a6d437007a2851232bc9873f670a8cf25a` です。画像はGitに含まれます。Windows x64でCPUを使って推論し直す場合は次を実行します。

~~~powershell
& $p -B -X utf8 reproduce/models.py Q G cpu
& $p -B -X utf8 reproduce/p7_order.py local --threads 4 --prepare-only
& $p -B -X utf8 -u reproduce/p7_order.py local --threads 4
& $p -B -X utf8 reproduce/p7_order.py local --verify
~~~

別試行は別のラベルで実行します。停止したときは同じラベルを指定すると、すでに終了した要求を照合したうえで再開します。`.local/cpu-still/cpu-order-local/comparison.json` に集計、`raw` の各試行フォルダーに条件を含む入力、HTTP本文 `wire.bin`、生応答 `response.bin`、判定を保存します。

`observed.first` は応答で先頭だった配列、`observed.subjects` と `observed.objects` は各項目が先頭だった辺の数です。無効な応答でもJSONとして読めればこの検査を行います。辺を1本も返さない場合は辺の順序を確認できません。
