# 反復ペナルティ、指示の変更、その併用

[計画](PLAN.md) ｜ [登録内容](registration.json) ｜ [検証と実行](../../../../penalty.py) ｜ [品名の長さだけを変更](../brief/README.md)

[基本の手順1、2](../../../../MINIMAL.md)を済ませて、次の手順でモデルなしの入力検証とテストを実行できます。各24枚、計192件のうち先行試験の96件は比較用の保存済みの応答です。4条件すべてのHTTP要求のハッシュが異なることを確認します。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images
& $p -B -X utf8 reproduce/penalty.py
& $p -B -X utf8 reproduce/test_penalty.py -v
~~~

比較表を出すときは先行試験2つの生応答も取得します。新しい推論は元の出力を上書きしない別名で行い、途中の失敗と再開も台帳に記録します。

## 保存した結果を再確認する

[結果](RESULTS.md) ｜ [追加のZIP](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-penalty-20261223)。4つのZIP、合計15,726,920バイト。先行2試験と新規96件のHTTP本文、設定と入力を照合して、[要求](calls.tsv)、[写真別結果](trials.tsv)、[集計](totals.tsv)の3表を再現します。モデルは不要です。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-inventory-first cpu-brief-first cpu-penalty-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-images cpu-inventory-first cpu-brief-first cpu-penalty-first
& $p -B -X utf8 reproduce/penalty.py first --verify --compare
& $p -B -X utf8 reproduce/test_penalty.py -v
~~~

## 新しく推論する

Windows x64で上記の手順を済ませてから、[モデルとCPU版の実行環境](../../../../results/CPU.md)を用意します。比較に使う2試験の保存済み出力をそのまま使い、1.1の2条件、計96件を新たに推論します。 `local` は新しい試行名です。実行中断後は同名で再開できます。

~~~powershell
& $p -B -X utf8 reproduce/models.py Q G cpu
& $p -B -X utf8 reproduce/penalty.py local --prepare-only
& $p -B -X utf8 -u reproduce/penalty.py local
& $p -B -X utf8 reproduce/penalty.py local --verify
~~~

保存先は `.local/cpu-still/cpu-penalty-local/`。入力は同じでも実行環境によって応答が異なる可能性があり、公開した結果に対する `--compare` は `first` にだけ使用します。
