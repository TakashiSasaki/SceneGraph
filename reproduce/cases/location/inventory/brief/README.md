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
