# 反復と物品の見落としを同じ24枚で調べる

[計画](PLAN.md) ｜ [固定した入力](registration.json) ｜ [作成と実行](../../../../brief.py) ｜ [元の96件](../README.md)

[基本の手順1、2](../../../../MINIMAL.md)を実行して、画像と照会に必要なファイルを取得します。モデルを用意する前に、次のコマンドで48要求すべてのハッシュ、指示の差分、反復の検出、応答を途中で止めた場合の集計を確認できます。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images
& $p -B -X utf8 reproduce/brief.py
& $p -B -X utf8 reproduce/test_inventory_signals.py -v
& $p -B -X utf8 reproduce/test_brief.py -v
~~~

指示文を加えるだけで、物品の名前の長さは強制しません。`brief.py` は品名に関する追記を元の試験の[コード](../../../../../experiments/016/frame_stage/first_retry/probe.py)から読み込みます。元の推論を比較対象にするので、検出から実際に試すときは先行試験の記録も必要です。

## 保存した結果を再確認する

[結果](RESULTS.md) ｜ [追加のZIP](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-brief-20261222)。必要な3つのZIPは合計14,020,754バイト。上記の基本手順1、2を済ませ、以下を実行します。保存したHTTP本文から元の96件と追加48件を照合し、各写真の候補と得失を確認します。モデルは不要です。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-inventory-first cpu-brief-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-images cpu-inventory-first cpu-brief-first
& $p -B -X utf8 reproduce/brief.py first --verify --compare
& $p -B -X utf8 reproduce/test_inventory_signals.py -v
& $p -B -X utf8 reproduce/test_brief.py -v
~~~

## 新しく推論する

Windows x64で上記の手順を済ませてから、[モデルとCPU版の実行環境](../../../../results/CPU.md)を用意します。新たに実行するのは指示を追加した48件です。元の比較相手とDINOの検出候補は保存済みの結果を使います。 `local` は新しい試行名です。実行中断後は同名で再開できます。

~~~powershell
& $p -B -X utf8 reproduce/models.py Q G cpu
& $p -B -X utf8 reproduce/brief.py local --prepare-only
& $p -B -X utf8 -u reproduce/brief.py local
& $p -B -X utf8 reproduce/brief.py local --verify
~~~

保存先は `.local/cpu-still/cpu-brief-local/`。入力は同じでも実行環境によって応答が異なる可能性があり、公開した結果に対する `--compare` は `first` にだけ使用します。
