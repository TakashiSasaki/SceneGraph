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
