[比較結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-brief-20261222/reproduce/cases/location/inventory/brief/RESULTS.md) ｜ [追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-brief-20261222/reproduce/cases/location/inventory/brief/README.md) ｜ [資料とSHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-brief-20261222/reproduce/assets.json)

品名を1〜3語にする指示を追加したところ、Gemmaの打ち切りは24枚中4→8枚、Qwenの生成量は22,926→15,452トークン。実写で物品と相手の両方を提示できた写真は、Gemmaが2→0枚、Qwenが1→0枚。DINOとQwenを組み合わせると7枚を保った。

この追加分は850,357バイト。画像と先行実験を合わせて3つのZIPで14,020,754バイト（約13.4 MiB）、491ファイル。 [軽量な追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-brief-20261222/reproduce/MINIMAL.md)で `--branch evidence-brief-20261222` を指定して、手順1・2に続けて実行してください。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-inventory-first cpu-brief-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-images cpu-inventory-first cpu-brief-first
& $p -B -X utf8 reproduce/brief.py first --verify --compare
& $p -B -X utf8 reproduce/test_inventory_signals.py -v
& $p -B -X utf8 reproduce/test_brief.py -v
~~~

再集計はモデル不要。実写は開発中の仮注釈で、関係を生成モデルに再判定させる実験は別の記録です。[画像の出典と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-brief-20261222/reproduce/RELEASE.md)をご確認ください。
