# 箱を連続撮影した60枚から、最後に見た物を探す

[結果と調べ方](inventory/box-history/README.md) ｜ [推論の記録](inventory/box-history/service/README.md) ｜ [DINOだけの対照](inventory/box-history/control/README.md) ｜ [公開した原データ](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-box-history-20261227)

同じ収録の同じ10問を使います。1・2節は保存済みの結果を照合する手順、3節は重みを取得して再び推論する手順です。Windows PowerShell、Python 3.12を想定しています。作業コピーの外に置いた事前計算データや認証情報に依存しません。

## 1. Gitにある表、順位、モデルの返答を検算する

全体を取得済みなら仮想環境の作成から始めます。計算はリポジトリ直下で行います。

~~~powershell
git clone --depth 1 --filter=blob:none --no-checkout --branch master https://github.com/TakashiSasaki/SceneGraph.git box-replay
Set-Location box-replay
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
Get-Content -Encoding ascii reproduce/sparse-k2.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii reproduce/sparse-pilots.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii reproduce/sparse-box.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv\Scripts\python.exe'
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -B -X utf8 -S reproduce/test_continued_replies.py -q
& $p -B -X utf8 reproduce/test_box_control.py -q
& $p -B -X utf8 reproduce/box_control.py
& $p -B -X utf8 reproduce/test_box_conflicts.py -q
& $p -B -X utf8 reproduce/box_conflicts.py
& $p -B -X utf8 reproduce/box_history.py
& $p -B -X utf8 reproduce/box_orders.py
& $p -B -X utf8 reproduce/box_replay.py
& $p -B -X utf8 reproduce/continued_replies.py box-k2-v1 --decode --prefix
& $p -B -X utf8 reproduce/box_view.py
~~~

- `box_history.py` は1枚、8枚、60枚を残す条件を保存済みの認識結果から組み直します。別実行との比較は同じ画像の9枚だけです。
- `box_conflicts.py` はK4の親候補の競合136件を原出力と照合し、先のDINOの索引8件と検索応答320件に変更がないことを確認します。[検査を直した経緯](inventory/box-history/SEARCH.md)を参照してください。
- `box_replay.py` は保存したベクトルから1,280通りの並び順を再計算します。`box_orders.py` は語句検索と候補を照合します。
- `continued_replies.py` は応答本文からグラフを読み直し、生成の打ち切りや反復を数え直します。前段で止まった処理も残します。CPUで反復を再検査する時間を省く場合は `--prefix` を外します。
- `box_view.py` は配布画面を照合します。写真4枚を内蔵しており、全時点の候補、根拠の時刻、状態を参照できます。

## 2. 動画から全60枚を復元し、要求内容と生の応答を照合する

保存先が空の作業コピーを使ってください。[ZIPの目録](assets.json)のサイズとSHA-256を確認して復元します。既存のファイルと異なる場合は停止します。ログが不要なら、末尾の `016-snapshot-box-k2-v1-logs` と `dispatch-462-466` は省けます。

~~~powershell
$sets = '016-requery-media','016-snapshot-box-k2-v1','016-box-search','016-snapshot-box-k2-v1-logs','dispatch-462-466'
& $p -B -X utf8 -S reproduce/estimate.py @sets
& $p -B -X utf8 -S reproduce/restore.py --link @sets
& $p -B -X utf8 -S reproduce/restore.py --offline --verify @sets
& $p -B -X utf8 reproduce/k2_media.py ego --clip ego_7115c084e3af --store
& $p -B -X utf8 reproduce/repeat_box.py inputs
& $p -B -X utf8 reproduce/recognition_chain.py box-k2-v1 --pixels
& $p -B -X utf8 reproduce/box_history.py --snapshot
& $p -B -X utf8 reproduce/box_replay.py --raw
& $p -B -X utf8 reproduce/continued_replies.py box-k2-v1 --raw --decode --prefix
& $p -B -X utf8 reproduce/box_view.py --local
~~~

最後に `.local/reports/box-history.html` をその場所で開くと全コマを参照できます。DINOの処理を検算する最初の `recognition_chain.py` は必要に応じて固定版のトークナイザーを取得します。再検算時は同じコマンドに `--offline` を追加できます。

認識は `.local/recognition-016/runs/box-k2-v1`、順位付けの生記録は `experiments/016/k2_rank/.local/runs/box-vlm-v1` に復元します。先に公開した検出器だけの実行段階は[別の手順](inventory/box-history/control/README.md)で照合できます。語句検索の `box-v1` と順位付けの `box-v1` は別の処理です。今回の順位付けは `box-vlm-v1` です。

## 3. 同じ入力でモデルを動かし直す

手順2の動画からPNGを作成した上で、[推論用の環境](README.md)をCPUでの照合環境とは別に用意します。`$gpu` はそのPythonです。Windows、NVIDIA GPU、対応ドライバーとCUDA版PyTorchが必要です。公開時の結果を保つため、以下の `trial01` は新しい試行名を使います。英小文字から始め、英小文字、数字、ハイフンの24文字以内で指定します。

~~~powershell
& $gpu -B -X utf8 reproduce/models.py D Q G runtime
& $gpu -B -X utf8 reproduce/repeat_box.py inputs
& $gpu -B -X utf8 reproduce/repeat_box.py run trial01 prepare D
& $gpu -B -X utf8 reproduce/repeat_box.py run trial01 Q G verifyQ verifyG
& $p -B -X utf8 reproduce/repeat_box.py score trial01
~~~

認識は `experiments/016/runs/repeat-box-trial01`、比較は `.local/box-reruns/trial01` に書きます。`original.tsv` の960行で各方式とコマに対する状態・文・ノード・辺の一致を調べます。同じ重みでも生成文や処理時間の一致は保証されません。

検索の順位付けも再実行する場合は、CPU用の環境でE5とSigLIPの[固定ファイル15点](../experiments/016/encoder_assets.json)を取得します。約1.31 GBです。

~~~powershell
& $p -m pip install -r reproduce/inference.txt sentencepiece==0.2.3 protobuf==7.37.0
& $p -B -X utf8 -S reproduce/repeat_cut.py assets
& $p -B -X utf8 -S reproduce/repeat_cut.py assets --verify
& $p -B -X utf8 reproduce/repeat_box.py rank trial01
& $p -B -X utf8 reproduce/repeat_box.py check trial01
~~~

`rank` は試行別にベクトルと順位を作成し、`check` はその試行を検算します。公開時の記録には追記しません。入力写真、抽出した枠、応答や検索結果の利用時は[動画の帰属](../experiments/016/ego_sources.json)を参照してください。Humaid, [EgoViz-120](https://huggingface.co/datasets/humaidtech/EgoViz-120) (2026), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。`ego_7115c084e3af` の `head_left` 動画から静止画を切り出し、画面上で予測枠を重ねます。
