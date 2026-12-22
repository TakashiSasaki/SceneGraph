# 収納先を尋ねるときの枠の座標

[比較条件と判定方法](PLAN.md) ｜ [事前に固定した件数とハッシュ](registration.json) ｜ [コード](../../../../rounding.py) ｜ [先行試験](../RESULTS.md)

[軽量な導入手順](../../../../MINIMAL.md)の手順1、2を使います。Windows x64、PowerShell、Python 3.12で、改行を変換しないようにしてください。検出2系列を復元し、過去の判定、元の画像と座標を確認します。次の手順までにGPUやモデルの重みは不要です。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-locate-first cpu-detector-first cpu-linked-first
& $p -B -X utf8 reproduce/rounding.py
& $p -B -X utf8 reproduce/test_rounding.py -v
~~~

推論する場合は次を実行します。モデルとランタイムを配布元から取得して検証し、CPUを4スレッド使って、Gemma、Qwenの順に95件ずつの要求を処理します。実行中に終了した場合は同じ試行名で再開できます。

~~~powershell
& $p -B -X utf8 reproduce/models.py G Q cpu
& $p -B -X utf8 reproduce/rounding.py local --prepare-only
& $p -B -X utf8 -u reproduce/rounding.py local
& $p -B -X utf8 reproduce/rounding.py local --verify
~~~

結果は `.local/cpu-still/cpu-round-local/` に残ります。`comparison.json` 内の `rows` は写真、検出系列、モデル、桁数別の判定です。`prior` の集計は5桁では過去の回答、3桁・2桁では今回の5桁を基準にしています。CPU検出側の `paired` は同じ桁数でのGPU検出側との比較、`same_input` は同じ送信内容で回答を共有した印です。

## 保存した結果を再確認する

[結果](RESULTS.md)と[全288判定](trials.tsv)。[新規190要求の記録](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-round-20261222)は817,342バイトです。5つのZIPを初めて取得する場合は合計36,892,105バイト（約35.2 MiB）、2,862ファイル分です。冒頭で取得した分は再利用します。軽量な追試手順の手順1、2の後、次だけで再集計できます。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-locate-first cpu-detector-first cpu-linked-first cpu-round-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-images cpu-locate-first cpu-detector-first cpu-linked-first cpu-round-first
& $p -B -X utf8 reproduce/rounding.py first --verify --compare
& $p -B -X utf8 reproduce/rounding_checks.py
& $p -B -X utf8 reproduce/test_rounding.py -v
~~~

`rounding_checks.py` では同じ5桁の入力を再実行した76件の本文を照合し、3桁と2桁で回答を共有した組を取り除いた比較も表示します。
