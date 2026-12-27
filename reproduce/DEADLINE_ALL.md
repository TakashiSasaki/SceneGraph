# 途中の3時点と終端で、動画14本の検索を追試する

[集計結果](inventory/deadlines/README.md) ｜ [比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/evidence-deadlines-20261227/reproduce/inventory/deadlines/view.html) ｜ [新しい配布ファイル](releases/evidence-deadlines-20261227.md) ｜ [先行3本とCPUでの再実行](DEADLINES.md)

検出結果、質問、追跡候補、検索に使ったベクトルはGitに入っています。順位の再計算にモデルの取得は必要ありません。計時や元の応答の確認には該当するZIPを追加します。DINO自体を動かし直す場合は[検出器の追試](K2.md)を参照してください。

## 1　比較表と画面の復元

Windows PowerShellとPython 3.12で、新しい短いパスに取得します。すでに全リポジトリを取得している場合は同一のタグを使い、仮想環境の作成から進めます。ZIPの復元は実行中の実験とは別の場所で行います。

~~~powershell
git clone --depth 1 --filter=blob:none --no-checkout --branch evidence-deadlines-20261227 https://github.com/TakashiSasaki/SceneGraph.git all-cuts
Set-Location all-cuts
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
Get-Content -Encoding ascii reproduce/sparse-k2.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii reproduce/sparse-deadlines.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv\Scripts\python.exe'
& $p -B -X utf8 -S reproduce/test_cut_metrics.py -q
& $p -B -X utf8 -S reproduce/test_deadline_publication.py -q
& $p -B -X utf8 -S reproduce/cut_metrics.py
& $p -B -X utf8 -S reproduce/cut_view.py
~~~

Gitで配布する画面には、先行例の元画像5枚と全14収録の候補の枠が入っています。手元ですべてのコマを確認する場合は第3節に進んでください。

## 2　入力を再構築し、ベクトルから全候補の順序を計算

~~~powershell
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -B -X utf8 reproduce/test_cut_plan.py -q
& $p -B -X utf8 reproduce/cut_workload.py
& $p -B -X utf8 reproduce/cut_reuse.py
& $p -B -X utf8 reproduce/cut_replay.py tum ego box
~~~

- `cut_workload.py` は時刻と検出から、入力・追跡・候補・質問を組み直し、各試行の登録と[入力台帳](inventory/deadlines/schedule.tsv)を検査します。98試行で文9,476件、画像用の説明980件、画像51,680件、計5,289バッチです。同じコマの再利用を含む件数です。
- `cut_reuse.py` は元の得点と並びを確認し、[反復した入力](inventory/deadlines/matches.tsv.gz)を初出のベクトルで置き換え、[差のある順位](inventory/deadlines/reuse-orders.tsv.gz)を検算します。同一収録内の時点順、同じ時点では途中で選定し直す条件を先にします。入力の種類と全文、または画像ID・ハッシュ・枠が同じものだけを照合します。実際のキューの処理順とは別の感度分析です。
- `cut_replay.py` は `tum` の6本、`ego` の7本、`box` の1本、計14本の全98試行を検査します。1試行の40質問条件 × 順位付け4種類で160列、総計15,680列です。終端の14試行は両側で同じため一度だけ含めます。先行3本を足しません。
- [全比較のうち1本だけを検算](DEADLINES.md)する場合は、例えば `cut_replay.py tum --clip freiburg1_desk` とします。箱の第1時点でE5とSigLIPを動かし直す方法も同じページにあります。モデルは固定した配布元から取得してハッシュを確認します。

### 同じ入力のベクトルを初出の値に置き換えた場合

同じ収録内の反復を置き換えると、15,680列中26列で順序が変わりました。先頭はすべて一致しました。候補が空の列を含みます。文・画像の得点、統合した順位、首位が同点になった件数の変化を分けて検査します。

|入力|反復|同じバッチ|同じバッチで数値差あり|別バッチで数値差あり|最大絶対差|
|---|---:|---:|---:|---:|---:|
|E5の文|7,715|1,276|0|188|1.30385160446167e-07|
|SigLIPの説明|840|840|6|0|5.960464477539063e-08|
|SigLIPの切り出し|37,222|798|0|78|1.4901161193847656e-07|

|順位付け|検査列|得点差あり|順序が変化|首位交代|首位の同点数が変化|
|---|---:|---:|---:|---:|---:|
|文字一致|3,920|対象外|0|0|0|
|E5|3,920|810|0|0|0|
|SigLIP|3,920|1,480|14|0|0|
|順位統合|3,920|14|12|0|0|

[入力別の比較](inventory/deadlines/reuse.tsv)と[順位付け別の比較](inventory/deadlines/reuse-effects.tsv)で TUM と EgoViz も分けられます。各試行の入力位置は0始まり、最初に違った順位は1始まりです。入力が同じでも、同時に計算する他の入力が違えば数値は変わり得ます。先に重複を除いて新しいバッチを組んだ場合の所要時間は測っていません。

### 上位3件まで見る場合の検査

[上位候補の一致](inventory/deadlines/reuse-prefix.tsv)は、同じ候補を同じ順で返すかの検査です。候補がない列、1〜2件の列、3件以上の列を分けます。文・画像・順位統合の11,760列で上位3件の順序は一致しました。最初の違いが4位にある列は画像の2列です。これは所在の正解に対する Hit@3 とは別の指標です。

|方式|全列|空|1〜2件|3件以上|変化があった最上位|3位以内で変化|5位以内|10位以内|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|文字一致|3920|1472|516|1932|-|0|0|0|
|E5|3920|0|0|3920|-|0|0|0|
|SigLIP|3920|0|0|3920|4|0|2|2|
|順位統合|3920|0|0|3920|13|0|0|0|

同一内容のバッチで差があった6件はすべて同じ箱のSigLIPの説明です。保存済みのベクトルで差を確認しました。違いが生じた原因は未特定です。どの収録でどの比較に起きたかは、`matches.tsv.gz` の `batch_equal=1` と `equal=0` を組にして追えます。

## 3　処理時間、原画、応答の照合

先に容量を確認します。照合は同じタグの `reproduce/assets.json` に従います。途中で止まった場合は同じ場所で同じ取得コマンドを実行できます。

~~~powershell
$cpu = 'deadline-cpu','016-bin-video'
& $p -B -X utf8 -S reproduce/estimate.py @cpu
& $p -B -X utf8 -S reproduce/restore.py --link @cpu
& $p -B -X utf8 -S reproduce/restore.py --offline --verify @cpu
& $p -B -X utf8 -S reproduce/cut_timing.py
$media = '016-inventory','016-requery-media','k2-video','k2-detection'
& $p -B -X utf8 -S reproduce/estimate.py @media
& $p -B -X utf8 -S reproduce/restore.py --link @media
& $p -B -X utf8 -S reproduce/restore.py --offline --verify @media
& $p -B -X utf8 reproduce/k2_media.py all --store
& $p -B -X utf8 reproduce/cut_replay.py box --raw --store-box
& $p -B -X utf8 reproduce/cut_replay.py tum ego --raw
& $p -B -X utf8 -S reproduce/cut_view.py --local
~~~

`deadline-cpu` は先行14試行と追加77試行の3個のZIPを選びます。箱の7試行は以前の `016-bin-video` から復元します。公開した再実行用の `deadline-recheck` は別の台帳です。新規の入力計算と数え直しが混ざらないようにしてください。

原画はTUM・EgoVizの2,277枚と、箱の途中でだけ使う12枚の計2,289枚です。復元後に `.local/reports/deadlines.html` を同じフォルダー構成のままブラウザーで開きます。実際の物品と所在の確認は[撮影計画](../experiments/016/capture_plan/README.md)が別に必要です。[各素材の提供者と利用条件](../experiments/016/MATERIALS.md)も確認してください。

`dispatch-458-461` は4工程の開始・終了と標準出力の記録です。上の順位検査や時間の再集計には不要です。一部の `summary.json` は途中のスナップショットなので、完了は各 `receipt.json` と終了イベントで確認します。
