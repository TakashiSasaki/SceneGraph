# 物体検出、グラフの生成、日本語での検索を別々に検算する

[条件の組み合わせ](inventory/WORKLOAD.md) ｜ [保存した応答の配布版](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226) ｜ [収録物とSHA-256](assets.json) ｜ [実験001〜016の索引](inventory/README.md)

合計120枚を使った4回の実行で、画像1枚につきGrounding DINO Tinyに5組の語を渡し、説明・単体・併用の16通りの記録を残した。DINOの検出配列は600件、条件別の記録は1,920件。前段の欠損や打ち切りも含む。各方式を集計するときは同じ入力に対する繰り返しを区別する。

|実行名|対象|照合できること|
|---|---|---|
|[scene-v1](inventory/scene-v1/README.md)|公開動画11本から36枚|原文36問と各1件の言い換え、231方式。16,632順位列のコマと選んだ枠|
|[storage-v1](inventory/storage-v1/README.md)|収納5系列の頭部44枚と手首10枚|締切時刻付きの15問、頭部のみと両視点、85方式。2,550順位列と最後に見たコマ|
|[household-common-v1](inventory/household-v1/README.md)|YCB-Videoの3場面24枚|物品の可視外接枠・種類・商品名に関する14方式の比較。RGBと可視・投影マスクを含む|
|[render-pilot-v1](../experiments/016/render_input.py)|合成画像6枚|試行した全条件の認識記録。残りのレンダリング画像とは別の台帳|

各試験に正解の範囲がある。検索の対象コマが上位に入ること、対応する物品の枠が合うこと、正しい収納先が分かることを分ける。ここで実物の現在地や独立した収納場所での精度は測っていない。

## 1　準備する

Windows、PowerShell、Python 3.12での手順。[軽量取得の手順1と2](MINIMAL.md)を行い、リポジトリ直下で実行する。公開時点に固定するならクローン時の `--branch master` を `--branch evidence-recognition-20261226` にする。フルクローンでは先頭の2行を省く。共通の集計だけを読みたい場合は各行のリンク先に軽量な追試手順がある。

~~~powershell
$lists = 'sparse-workload','sparse-probes','sparse-perception','sparse-storage-search'
$lists | ForEach-Object { Get-Content -Encoding ascii "reproduce/$_.txt" } | git sparse-checkout add --stdin
$p = '.venv/Scripts/python.exe'
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
~~~

## 2　台帳・応答・検出配列を復元する

`016-snapshots` には4実行の本体と家庭用品の画像・マスク、家庭用品の併用条件の検索データが入っている。サーバー出力のテキストログは別の4ファイルに分けた。詳細なログを読まない場合は `$packs = @('016-snapshots')` だけでもよい。ZIPを取得する前に、見積もりコマンドで必要容量を調べられる。

~~~powershell
$packs = @('016-snapshots',
  '016-snapshot-scene-v1-logs','016-snapshot-storage-v1-logs',
  '016-snapshot-household-common-v1-logs','016-snapshot-render-pilot-v1-logs')
& $p -B -X utf8 -S reproduce/estimate.py @packs
& $p -B -X utf8 -S reproduce/restore.py --link @packs
& $p -B -X utf8 -S reproduce/restore.py --offline --verify @packs
~~~

同じ内容に対してハードリンクを作れない環境では `--link` を外す。復元後のファイルは編集しないこと。以前に配布したDINOのみの台帳や、本実験の作業中の記録と衝突しないよう、今回の台帳は `.local/recognition-016/runs` に復元する。展開先に既存の異なる内容があると復元を中止する。

## 3　CPUで再構成する

初回に配布元から検出器の `tokenizer.json` を取得して登録したSHA-256を確認する。以降は `recognition_archive.py` に `--offline` を付けられる。次の処理はモデル重みの読み込みや新しい応答の生成を行わない。

~~~powershell
$runs = @('scene-v1','storage-v1','household-common-v1','render-pilot-v1')
& $p -B -X utf8 reproduce/recognition_archive.py @runs
& $p -B -X utf8 reproduce/household_masks.py
& $p -B -X utf8 reproduce/household_lookup.py mix
& $p -B -X utf8 reproduce/storage_search.py --source
& $p -B -X utf8 -S reproduce/verification_load.py scene-v1 storage-v1 household-common-v1 --observed --source
~~~

- [検出と応答の照合](recognition_chain.py)では生の配列から候補を作り直し、候補の併合、モデルに渡した要求、応答を解釈したグラフ、前段失敗による未実行を照合する。
- [実写の順位](recognition_archive.py)と[収納の順位](storage_search.py)は保存されたCPUベクトルから作り直す。埋め込みモデルを再実行した場合の数値一致は要件に含めていない。
- [可視マスクとの対応](household_masks.py)では正解対照、単体2方式、併用8方式と、DINOの4方式も加えた一括比較を再計算する。
- [併用時の呼び出し数](verification_load.py)は単体条件の出力から見積もる。分岐の一致と、時間の予測誤差は別々に確認する。

### 家庭用品の単体と併用で検索結果を比べる

`household_lookup.py mix` は、家庭用品の併用8方式で検出した候補について、日本語の質問から録画内の順位、候補の絞り込み、3録画全体での順位を復元する。単体側は従来配布の `016-observations`（約95 MiB）にもデータがある。両方の索引を再作成するには次の2行も実行する。

~~~powershell
& $p -B -X utf8 -S reproduce/restore.py --link 016-observations
& $p -B -X utf8 reproduce/household_lookup.py solo mix
& $p -B -X utf8 -S reproduce/household_pairs.py
~~~

[検索の照合処理](household_lookup.py)は登録した重みの一覧とコード、入力、E5とSigLIPのベクトルのハッシュを確認し、保存ベクトルを使って順位を計算し直す。モデル重みの実ファイルは参照しない。全順位の照合後、元の採点器で場面内と場面横断、候補の絞り込み、可視マスクとの競合を含む各16ファイルの内容を比較する。正解の注釈がない品は不在として数えない。

## 4　元の画素を含めて照合する

家庭用品は手順2で元画像も取得済み。収納と合成の入力には既存の2個のZIPも使用する。公開動画の36枚だけは[配布元と抽出時刻](../experiments/016/independent_media/README.md)から再作成する。動画11本は計634,857,105バイト。元の動画が入手できないときも手順3までは実行できる。

~~~powershell
& $p -B -X utf8 reproduce/recognition_archive.py --offline --pixels household-common-v1
& $p -B -X utf8 -S reproduce/restore.py --link 016-history render
& $p -B -X utf8 reproduce/recognition_archive.py --offline --pixels storage-v1 render-pilot-v1
& $p -B -X utf8 experiments/016/independent_media/acquire.py
& $p -B -X utf8 experiments/016/independent_media/acquire.py --check
& $p -B -X utf8 reproduce/recognition_archive.py --offline --pixels scene-v1
~~~

入力のSHA-256とモデルに渡した画像を含む要求を確認する。`scene-v1` は36枚のハッシュ名のPNGを専用コピーとして用意し、元の検索処理で全順位と採点を照合する。

新しくモデルを動かす場合は、[推論用環境](inference.txt)、[モデルの取得](infer.py)、[実写の実行手順](../experiments/016/independent_media/scene_probe/README.md)、[収納](../experiments/016/storage_run.py)、[家庭用品](../experiments/016/household_run.py)、[合成](../experiments/016/render_input.py)の各登録条件を参照する。実験の台帳にはモデル設定と実行環境、要求、応答、試行時間を記録している。生成のやり直しでは同じ応答になるとは限らない。

## 出典と加工

- [実写の出典と作者](../experiments/016/independent_media/attribution.jsonl)ごとの表示と利用条件を参照。動画から対象時刻の画像を選定し、検出・説明・検索結果を作成した。
- [収納の出典と加工](../experiments/016/storage_media/attribution.jsonl)はHumaid Tech Inc.（2026）のEgoViz-120、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。頭部と手首の時刻を合わせて画像を選定した。
- [YCB-Videoの出典と加工](../experiments/016/household_media/README.md)はBOP配布から選定したRGBおよび注釈。[両著作権表示とMIT License](../experiments/016/household_media/YCB_LICENSE.txt)は画像とともに保持する。
- 合成画像の計画・生成と入力の対応は[レンダー入力](../experiments/016/render_input.py)と `render` に収録した記録を参照。
