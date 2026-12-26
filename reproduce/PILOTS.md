# 実験016の3試行を手元で再現する

|知りたいこと|対象と根拠|入口|
|---|---|---|
|物品と収納先が正しくつながるか|台本に194物品の正解がある合成図8枚|[図と矢印の照合](inventory/diagrams/README.md)|
|同じ画像で検索方法を替えると先頭が動くか|EgoViz 8収録の各1枚、80問。実物の正解なし|[枠と4種類の順位](inventory/ego-search/README.md)|
|以前の観測から何が見つかるか|1収録の8枚と、同じ映像の別の1枚。質問時刻は一定|[時刻と候補](inventory/box-anchors/README.md)|

3試行合計で入力24枚、16方式の結果384件です。各試行で128件のうち最初の64件は既に公開した段階を含みます。残りの再確認は計192件で、モデルの応答107件、候補がない2件、上流の失敗83件です。今回加わった処理と過去の集計を足すときに重複を除いてください。

## 1　Git の表と出力だけで再集計する

以下は Windows PowerShell の例です。全体を取得済みなら、冒頭の部分取得を飛ばしてリポジトリ直下で仮想環境を用意してください。モデルの重みや GPU は不要です。

```powershell
git clone --filter=blob:none --no-checkout --depth 1 --branch evidence-pilots-20261227 https://github.com/TakashiSasaki/SceneGraph.git pilot-check
Set-Location pilot-check
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
Get-Content -Encoding ascii reproduce/sparse-pilots.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv\Scripts\python.exe'
& $p -m pip install -r reproduce/requirements.txt
& $p -B -X utf8 reproduce/test_pilot_diagrams.py
& $p -B -X utf8 reproduce/test_pilot_queries.py
& $p -B -X utf8 reproduce/pilot_diagrams.py
& $p -B -X utf8 reproduce/ego_lookup.py
& $p -B -X utf8 reproduce/pilot_time.py
& $p -B -X utf8 reproduce/verification_load.py synthetic-pilot-v1 ego-pilot-v1 box-anchor-v1 --observed
```

[図の比較画面](inventory/diagrams/view.html)はこの段階で開けます。各表の照合はファイル内容が変わると停止します。再確認を処理する前の時間見積もりは3試行で約1580秒、実際の応答時間の合計は約1666秒でした。合成図は見積もり628秒に対して974秒、実写8収録は500秒に対して445秒、箱は453秒に対して247秒でした。実行全体の経過時間ではありません。

## 2　公開した原画・推論配列・生応答から照合する

`016-demo-inputs` と `finder-evidence` は[合成図](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-checkpoints-20261227)と[原画](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-finder-20261222)の既存の配布物です。`pilots-8` は[今回の配布物](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-pilots-20261227)の本体です。取得サイズは `estimate.py` で先に確認できます。ファイルごとの照合値を [assets.json](assets.json) で固定しています。

```powershell
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -B -X utf8 reproduce/estimate.py 016-demo-inputs finder-evidence pilots-8
& $p -B -X utf8 reproduce/restore.py --link 016-demo-inputs finder-evidence pilots-8
& $p -B -X utf8 reproduce/restore.py --offline --verify 016-demo-inputs finder-evidence pilots-8
& $p -B -X utf8 reproduce/recognition_chain.py synthetic-pilot-v1 ego-pilot-v1 box-anchor-v1 --pixels
& $p -B -X utf8 reproduce/pilot_diagrams.py --runs
& $p -B -X utf8 reproduce/diagram_view.py
& $p -B -X utf8 reproduce/pilot_replay.py
& $p -B -X utf8 reproduce/ego_view.py --output .local/reports/ego-search.html
& $p -B -X utf8 reproduce/pilot_time.py --runs
& $p -B -X utf8 reproduce/verification_load.py synthetic-pilot-v1 ego-pilot-v1 box-anchor-v1 --source --observed
& $p -B -X utf8 reproduce/repeat_pilots.py released
```

最初の `recognition_chain.py` は、未取得なら DINO に使ったトークナイザーを入手します。取得後は `--offline` を付けて再検算できます。`--link` で復元した入力は書き換えずに使ってください。生ログまで必要な場合は次も実行します。

```powershell
& $p -B -X utf8 reproduce/restore.py --link 016-snapshot-synthetic-pilot-v1-logs 016-snapshot-ego-pilot-v1-logs 016-snapshot-box-anchor-v1-logs dispatch-445-451
```

- 3試行の保存先は `.local/recognition-016/runs/<試行名>` です。各40回の検出配列と128件の出力を再構成します。個別の依頼文、画像、応答と各段階の対応を確認するには `tasks.jsonl` から `attempts.jsonl`、`artifacts.jsonl` と `raw` をたどれます。
- `pilot_replay.py` は入力と CPU の計算記録から、EgoViz の文字検索4,000件と、保存したベクトルを使う2,560件 × 4方式の並び順を再構成します。E5 や SigLIP の重みは使いません。実写8枚の比較画面は作成した `.local/reports/ego-search.html` を開いてください。
- `repeat_pilots.py released` は公開した384出力を新しい実行にも使う採点処理に通します。合成図の物品別表、実写の文字検索、撮影順に使う写真を変えた比較を固定版と照合します。

## 3　元モデルで改めて推論する場合

[Windows と NVIDIA GPU 用の手順](README.md)に従い、CPU での照合環境とは別に推論用の Python を準備してください。`$gpu` はその実行ファイルです。画像は手順2の `016-demo-inputs` と `finder-evidence` を復元します。

```powershell
& $gpu -B -X utf8 reproduce/models.py D Q G runtime
& $gpu -B -X utf8 reproduce/repeat_pilots.py inputs
foreach ($sample in 'diagrams', 'ego', 'anchors') {
    & $gpu -B -X utf8 reproduce/repeat_pilots.py run sample01 $sample prepare D
    if ($LASTEXITCODE) { throw "Failed to detect $sample" }
    & $gpu -B -X utf8 reproduce/repeat_pilots.py run sample01 $sample Q G verifyQ verifyG
    if ($LASTEXITCODE) { throw "Failed to infer $sample" }
}
& $gpu -B -X utf8 reproduce/repeat_pilots.py score sample01
```

検出器はそのプロセスの最後で動かす必要があります。上の2コマンドに分けた書き方は公開当初のタグでも使えます。修正版は段階を省略した場合もこの2組に分割し、先の実行が失敗した場合はそこで止まります。

別の実行名を使う場合は `sample01` を小文字の英字で始まる24文字以内の英数字・ハイフンに置き換えてください。結果は `experiments/016/runs/repeat-<sample>-sample01`、出力の照合値と採点は `.local/reports/pilots/sample01` に分かれます。同じ名前で再開できます。写真の検出、記述と直接生成、候補再確認を試行単位で続けて実行するため、初回の実験とは処理順や起動回数が異なる場合があります。実写の埋め込み順位は手順2の保存ベクトルを使った検証に限ります。

公開前の検査は、元画像の照合、処理の振り分け、保存された応答からの再構成、同じ採点処理での集計の一致までです。この再推論コマンドを別の GPU で一から実行したときの出力の一致は未確認です。
