# 静止画40枚の関係判定44通りとGemmaの反復試験

[比較結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-field-order-20261226/reproduce/order/PAIRED.md) ｜ [配布台帳](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-field-order-20261226/reproduce/assets.json) ｜ [モデルで再実行する方法](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-field-order-20261226/reproduce/order/REPEAT.md)

開発用の同じ40枚で、主語と目的語を出力する順序を変えた試験の全1,760件がそろいました。登録した27,309要求のうち25,176件に実際に推論を行い、2,132件は同じ要求の結果を再利用しました。前段の説明が得られなかった1件も集計に残しています。今回の追加分は7 ZIP、118,484,600バイトです。モデルの重みは含みません。

## 静止画の関係を検算する

少量のGitファイルで[採点をやり直す手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-field-order-20261226/reproduce/order/README.md)があります。以下は元の応答も確認する場合です。[少量取得の手順1・2](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-field-order-20261226/reproduce/MINIMAL.md)のクローンで `--branch master` を `--branch evidence-field-order-20261226` に変え、リポジトリの先頭で実行します。完全なクローンでは sparse-checkout は不要です。

~~~powershell
Get-Content -Encoding ascii reproduce/sparse-order.txt,reproduce/sparse-order-labels.txt,reproduce/sparse-order-raw.txt | git sparse-checkout add --stdin
$p = ".\.venv\Scripts\python.exe"
& $p -B -X utf8 reproduce/restore.py dev40 field-order --link
& $p -B -X utf8 reproduce/replay_order.py --restore-inputs
& $p -B -X utf8 reproduce/check_order.py main dino relay
& $p -B -X utf8 reproduce/order_labels.py --source git main dino relay
& $p -B -X utf8 reproduce/pair_order.py
~~~

空のキャッシュでは既存の3 ZIPを含め2,112,679,879バイト取得します。全て展開し入力を復元する場合は空き容量を約25 GiB以上見込んでください。送信本文25,176件と切り出し24,378件を元の画像と要求から再作成し、元のハッシュと照合します。生の回答を作り直すことはありません。試行の索引と全グラフも照合します。

## Gemmaの品名の反復を調べる

先頭の1枚から選んだ6領域に3種類の変更を加え、18要求を保存しました。[結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-field-order-20261226/experiments/016/frame_stage/first_retry/RESULTS.md)と[別名での再実行](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-field-order-20261226/reproduce/FIRST_RETRY.md)も参照。こちらは単独なら2 ZIP、1,519,214バイトです。

~~~powershell
Get-Content -Encoding ascii reproduce/sparse-first-retry.txt | git sparse-checkout add --stdin
& $p -m pip install -r reproduce/replay.txt
& $p -B -X utf8 reproduce/restore.py first-retry
& $p -B -X utf8 reproduce/replay_first_retry.py source
& $p -B -X utf8 reproduce/replay_first_retry.py verify
~~~

実行ログも確認する場合は `reproduce/restore.py field-order-v1-logs first-retry-v1-logs dispatch-362-366 dispatch-367-370` を同じPythonで実行します。停止済みのサーバーと終了した工程だけを収録しました。

静止画はOpen Imagesの[開発40枚と作者の一覧](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-field-order-20261226/experiments/003/ATTRIBUTION.md)に基づき、比較用に切り出しました（[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)）。動画はHumaidのEgoViz-120（2026）から左カメラの先頭フレームを抽出し、物品名の比較に使用しました（[出典と加工](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-field-order-20261226/experiments/016/ego_attribution.json)、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)）。
