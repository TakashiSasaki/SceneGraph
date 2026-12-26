# 合成の入れ子収納と室内画像で段階別の処理を追試する

同じ画像から、列挙した物品、DINO が見つけた候補、親との関係を選んだ結果、再確認後のグラフを区別する。[比較方法](../experiments/016/stage_audit/README.md) ｜ [合成の結果](../experiments/016/stage_audit/RENDER_RESULTS.md) ｜ [実際の集計表](../experiments/016/stage_audit/reports/render/REPORT.md)

|知りたいこと|検算する範囲|読むときの注意|
|---|---|---|
|入れ子で位置や親子関係がどこで失われたか|合成6枚、150行、内部4,791タスク|配置は1つ。3時点と2視点で同じ物品が繰り返し写る|
|室内6収録で既存の4条件に候補が残ったか|TUM 各1枚、24行、60問×4条件×4段階の検索|同じ収録への問い、同じ問いへの検索段階は別々の正解事例ではない|

[再生用の短いプログラム](stage_replay.py)は元の採点器を読み取り専用で呼び出す。サーバー起動コマンドに記録された実行ファイル名は、記録時点の絶対パスと照合する。クローン先の名前や場所には依存しない。重みの指定、入力画像、切り出し、依存関係、応答や検出配列、保存済みの結果との比較は、元の処理と同じ。モデルや OCR の新しい推論は行わない。

## 準備

別の作業用ディレクトリで[軽量取得の手順1と2](MINIMAL.md)を実施する。以下は PowerShell と Python 3.12 の例。フルクローンの場合は `sparse-checkout` の行を省く。

~~~powershell
Get-Content -Encoding ascii reproduce/sparse-stage.txt | git sparse-checkout add --stdin
$p = '.venv/Scripts/python.exe'
& $p -m pip install -r reproduce/replay.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
~~~

## 合成の6枚を再採点する

公開済みの7 ZIP、998,411,494バイト。 `016-inventory` 内の一語ずつの検出結果、`grid-config` 内の登録内容を使う。グリッド全体のダウンロードは不要。途中の候補が1件でも残った画像、最後まで有効だった画像、空のまま終わった画像を分けて読む。

~~~powershell
$packs = 'grid-config','render','render-r22','render-pilot-v1','016-inventory','render-stage-Q-v2','render-stage-G-v2'
& $p -B -X utf8 -S reproduce/estimate.py @packs
& $p -B -X utf8 -S reproduce/restore.py --link @packs
& $p -B -X utf8 reproduce/stage_replay.py render --controls
& $p -B -X utf8 reproduce/stage_replay.py render
& $p -B -X utf8 experiments/016/stage_audit/test_stage_audit.py -q
~~~

対照の30行・5条件を確認し、最後に [summary.json](../experiments/016/stage_audit/reports/render/summary.json) と [visible.jsonl.gz](../experiments/016/stage_audit/reports/render/visible.jsonl.gz) を含む結果を照合する。検算結果は `checked render 150 rows 4791 tasks`。最終関係や位置の分母には、全画像を含む場合と有効な画像だけの場合がある。

## 室内の対照を確かめる

[再検索の映像と室内の6枚](releases/evidence-requery-20261226.md) と、既存の台帳・応答を使う。計147,760,054バイト。TUM の[元映像と出典](../experiments/016/MATERIALS.md)および[元の4条件の結果](../experiments/016/measurements/tum-pilot-v1-full.json)を参照。

~~~powershell
& $p -B -X utf8 -S reproduce/restore.py --link 016-observations 016-requery-media
& $p -B -X utf8 reproduce/stage_replay.py tum --controls
~~~

`verified baseline tum 24 4` を確認する。これは各クリップの1枚に対して単体モデルから作った候補の再計算で、全コマの探索や収納先の正解率を検証する手順とは範囲が異なる。

## 机・戸棚・オフィスの段階処理と日本語の検索を確かめる

[実写6枚の比較](inventory/tum-stages/README.md)と[段階ごとの原表](../experiments/016/stage_audit/reports/tum/REPORT.md)が対象です。上記の準備を済ませてから、プロジェクトのルートで実行します。保存済みの応答・検出配列・埋め込みを使い、モデルを新たに起動せずに照合します。

~~~powershell
& $p -B -X utf8 -S reproduce/restore.py --link 016-observations 016-requery-media tum-stages
& $p -B -X utf8 -S reproduce/restore.py --offline --verify 016-observations 016-requery-media tum-stages
& $p -B -X utf8 -S reproduce/test_tum_lookup.py -q
& $p -B -X utf8 -S reproduce/tum_cost.py
& $p -B -X utf8 -S reproduce/tum_density.py
& $p -B -X utf8 -S reproduce/tum_lookup.py
& $p -B -X utf8 -S reproduce/tum_view.py
& $p -B -X utf8 reproduce/stage_replay.py tum
& $p -B -X utf8 reproduce/stage_replay.py tum --lookup both
~~~

- [処理費用](tum_cost.py)はモデルの終了、試行、GPUの観測、DINOの共通入力まで突き合わせます。[枠と再確認](tum_density.py)は120行の矩形・親の関係と64回の再確認の生応答を検査します。
- [順位比較](tum_lookup.py)はGitに含まれる検索表だけで実行できます。32認識方式×60問×2段階×4検索方式の15,360行と、方式の組合せごとの増減を検算します。[比較画面](tum_view.py)は復元した画像の照合値を確認し、公開HTMLを再構成して比較します。
- [元の集計器での追試](stage_replay.py)では、対照と中間段階を含む144行と内部2,088タスクを照合します。`--lookup both` では Qwen と Gemma の追加条件で各960件の文字検索と各480件の順位の入力、従来条件の2,880件を再生します。
- [配布内容](releases/evidence-tum-stages-20261227.md)にある停止済みのサーバーログと実行順も調べる場合は、別途 `016-tum-service-logs` と `dispatch-399-442` を復元できます。HTMLに収録した6枚の出典は[映像台帳](../experiments/016/tum_sources.json)にあります。
