# 静止画40枚で項目順を変えて再推論する

[保存した予測の再採点](README.md)に加え、実験015の元の40枚、検出候補と切り出しを使って、JSON出力欄の順を変えた要求を再送できる。44通り、1,760グラフの開発試験。元の推論で説明が打ち切られた1件も登録に残し、その説明からの抽出は実行しない。Grounding DINOの検出は元の記録を使う。

[実行用コード](../repeat_order.py) ｜ [元の計画](../../experiments/015/field_order/PROTOCOL.md) ｜ [各段階の規模](../../experiments/015/field_order/README.md)

## 1　モデルを起動せず入力を確認する

Windows x64で[軽量クローンの手順1・2](../MINIMAL.md)を `master` に対して実行し、同じPowerShellで続ける。最初の2行は軽量クローン専用。元の応答、切り出し、台帳は `dev40` の3 ZIP、合計1,998,877,464バイトから復元する。モデルや追加試行の応答はこの3 ZIPに含まれない。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-order.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-order-raw.txt | git sparse-checkout add --stdin
$p = ".\.venv\Scripts\python.exe"
& $p -B -X utf8 reproduce/restore.py dev40 --link
& $p -B -X utf8 reproduce/repeat_order.py first prepare
& $p -B -X utf8 reproduce/test_repeat_order.py
~~~

`prepare` は登録済みのコード、元の台帳、画像40枚、比較の全1,760件と要求27,309件を再構成し、ハッシュを照合する。段階、モデル、要求の種類、並べ方で分けた16群から1件ずつ、元の送信データも復元する。全ての入力を検査するには次の行を追加する。元の説明を使えない1件を除く27,308件について、元の画像または切り出し、保存された応答、変更前の送信内容のハッシュを確認し、変更後の送信内容を組み立てる。実際に送信された内容との比較は、保存応答を使った検算の範囲となる。

~~~powershell
& $p -B -X utf8 reproduce/repeat_order.py first prepare --all-inputs
~~~

## 2　モデルと実行環境を照合する

推論に進む場合は、Windows上のNVIDIA GPUと `nvidia-smi` が必要。下のコマンドで [GPU用の環境](../README.md)を別途用意する。既に同じ環境があれば `$gpu` を指定し、最後の行から確認できる。重みは配布元から取得。元の実行記録に合わせてDINOも照合する。

~~~powershell
py -3.12 -m venv .local/gpu-venv
$gpu = ".\.local\gpu-venv\Scripts\python.exe"
& $gpu -m pip install --index-url https://download.pytorch.org/whl/cu124 torch==2.6.0+cu124 torchvision==0.21.0+cu124
& $gpu -m pip install -r reproduce/inference.txt -r reproduce/replay.txt
& $gpu -B -X utf8 reproduce/models.py D Q G runtime
& $gpu -B -X utf8 reproduce/repeat_order.py first runtime
~~~

`runtime` は入力台帳と実行環境の版、ファイルのSHA-256を確認する。例えば `torch 2.6.0+cpu` と表示されたら、CPU検算用の環境が優先されていないか、`$gpu` と `PYTHONPATH` を確認する。この段階ではモデルは起動しない。

## 3　同じ候補・設定で新たに推論する

他のGPU処理が終了してから実行する。長時間を要する。前段で実行した同じペアを後段で利用するため、同じラベルで順番に実行する。各段階でQwenとGemmaをそれぞれまとめて処理し、その段階の結果を採点して照合する。

~~~powershell
foreach ($phase in 'main','dino','relay') {
    & $gpu -B -X utf8 -u reproduce/repeat_order.py first run --phase $phase
    if ($LASTEXITCODE) { throw "Stopped at $phase" }
}
~~~

- 別の再試行は `first` を別の英数字に変えて手順1の `prepare` から開始する。中断した試行は同じラベル、同じ段階の `run` から続けられる。
- 試行先は `.local/repeat-order-first/field-order-v1/`。要求台帳は `requests.jsonl`、応答は `inference/`、各段階の採点表は `reports/<段階>/` にできる。元の公開結果や元の `.local/field-order-v1/` は書き換えない。
- 新しい試行の結果を同じ環境で再検査するには `& $gpu -B -X utf8 reproduce/repeat_order.py first verify --phase main`。該当の段階を指定し、モデルを再起動せずに照合する。
- 入力や設定が一致しても、異なるGPUやモデル実行環境で全ての応答が一致するとは限らない。新しい入口からGPUで全44通りを実行し直す検証は未実施。
