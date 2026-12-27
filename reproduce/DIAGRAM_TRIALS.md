# 連写した合成図で、物品と質問の対応を追試する

[最初に読む表](inventory/diagram-trials/README.md) ｜ [DINOだけの判定](inventory/diagram-series/README.md) ｜ [採点プログラム](../experiments/016/synthetic_eval/README.md) ｜ [結果カタログ](../catalog/README.md)

## Gitから元の判定と座標を再計算する

Windows PowerShell、Python 3.12での手順です。下記のCPUによる計算ではGPUやモデルの重みを使いません。Gitに含めた各段階の記録から、画像と応答の対応、構文検査、物品と枠の一対一の対応、同じ物品の追跡、検索用の索引、質問への回答、集計、閲覧画面の順に検査します。

~~~powershell
git clone --depth 1 --filter=blob:none --no-checkout --branch master https://github.com/TakashiSasaki/SceneGraph.git diagram-repeat
Set-Location diagram-repeat
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
Get-Content -Encoding ascii reproduce/sparse-series.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv\Scripts\python.exe'
& $p -m pip install -r reproduce/requirements.txt
& $p -B -X utf8 reproduce/test_diagram_trials.py -q
foreach ($step in 'Q','G','verifyQ','verifyG') {
    if (Test-Path "reproduce/inventory/diagram-trials/$step/stage.json") {
        & $p -B -X utf8 reproduce/diagram_trials.py $step
        if ($LASTEXITCODE) { throw "照合が失敗しました $step" }
        if ($step -like 'verify*') {
            & $p -B -X utf8 reproduce/diagram_candidates.py $step
            if ($LASTEXITCODE) { throw "入力候補の数が一致しません $step" }
        }
        if ($step -ne 'Q') {
            & $p -B -X utf8 reproduce/diagram_edges.py $step
            if ($LASTEXITCODE) { throw "親の対応が一致しません $step" }
        }
    }
}
& $p -B -X utf8 reproduce/diagram_agreement.py
if ($LASTEXITCODE) { throw "同じ入力での採否が一致しません" }
& $p -B -X utf8 reproduce/diagram_trial_view.py
~~~

- `stage.json` に1段階の開始・終了、画像数、登録ファイルと展開後の検査値を記載しています。実験名、画像のSHA-256、条件、タスク、試行、受け取った返答の対応も検査します。`responses.jsonl.gz` はモデルに渡した内容と返答です。画像は同じハッシュのPNGに置き換えられます。
- `tasks.tsv` には呼び出さなかった処理も残します。1処理1行です。`predictions.jsonl.gz` は各段階の出力だけを含みます。組み合わせの検証では先に計算した候補を復元してから同じ要求を組み立てます。
- `graphs.tsv` と `search.tsv` などの累積表は段階間で足しません。プログラム内部でまだ実行していない条件の欄を用意しても、掲載する結果からは除外します。以前の[8枚の確認](../experiments/016/synthetic_eval/PILOT.md)をここに足していません。
- 既存のDINOの推論記録を含めて照合したい場合は、[図と配列の検算](inventory/diagram-series/README.md#公開版だけでの追試)の手順を使います。合成図の描画、記載した場所、検索用の設問と判定は同じ開発用の台本に基づきます。

## 推論時の全記録と公開した入力を照合する

[最終段階の配布内容](releases/evidence-diagram-trials-20261228.md)と、先に配布した画像 `016-demo-inputs` を取得します。上の手順で用意したPythonでCPU版の追加依存を入れてから実行します。

~~~powershell
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
$packs = @('016-demo-inputs','016-snapshot-synthetic-all-v1',
           '016-snapshot-synthetic-all-v1-logs','dispatch-468-468')
& $p -B -X utf8 -S reproduce/restore.py --link @packs
& $p -B -X utf8 -S reproduce/restore.py --offline --verify @packs
& $p -B -X utf8 reproduce/repeat_diagram_trials.py inputs
& $p -B -X utf8 reproduce/diagram_archive.py
~~~

- 画像ファイル、DINOの1,440配列、モデルへの要求、受け取った応答と4,608件の最終記録を照合します。初回は照合値を固定した検出器のトークナイザーを取得します。取得後は最後のコマンドに `--offline` を付けられます。
- 完了時の記録を `.local/recognition-016/runs/synthetic-all-v1` に復元します。以前の検出器だけの段階とは復元先が異なります。両方を別試行として加算しないでください。
- [同一候補の検算](inventory/diagram-trials/verifyG/same-candidates.tsv)はモデル名を除いて同一の入力であることを確認し、両方の返答が有効なコマで選択した候補IDと辺を比較します。空の候補と前段失敗をモデルへの送信に含めません。指示文を再現することと、GPUで新しく同じ文を生成することは別の検査です。

## 新しい名前を付け、同じ288枚で推論をやり直す

CPUの照合とは別に[推論環境の準備](README.md)を済ませ、そのPythonの場所を `$gpu` とします。原本の重みとランタイムは取得先と照合値を確認できます。初回の `trial01` は別試行を作るたびに変更します。実行中の記録の上書きを防ぐため、推論は `repeat-synthetic-` から始まる別名で保存します。

~~~powershell
& $p -B -X utf8 -S reproduce/restore.py --link 016-demo-inputs
& $p -B -X utf8 -S reproduce/restore.py --offline --verify 016-demo-inputs
& $p -B -X utf8 reproduce/repeat_diagram_trials.py inputs
& $gpu -B -X utf8 reproduce/models.py D Q G runtime
& $gpu -B -X utf8 reproduce/repeat_diagram_trials.py run trial01 D
& $gpu -B -X utf8 reproduce/repeat_diagram_trials.py run trial01 Q G verifyQ verifyG
& $p -B -X utf8 reproduce/repeat_diagram_trials.py score trial01 verifyG
~~~

`D` は検出器を動かす独立の処理です。`Q` と `G` は説明文と直接生成、`verifyQ` と `verifyG` は候補の再判定です。Dの後にQだけ実施した場合は `score trial01 Q` まで計算できます。続けるときは `run trial01 G verifyQ verifyG` とします。追加試行の集計先は `.local/diagram-repeats/trial01/段階名/` です。モデルの出力が異なる場合も独立して採点します。台本からの物品の同一性や正しい親は推論入力に入れていません。
