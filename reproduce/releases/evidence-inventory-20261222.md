[7通りの検出と位置規則の結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-inventory-20261222/reproduce/cases/location/inventory/RESULTS.md) ｜ [追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-inventory-20261222/reproduce/cases/location/inventory/README.md) ｜ [資料とSHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-inventory-20261222/reproduce/assets.json)

実写16問でDINOにQwenを加えると、指定した物品と相手の同時検出が7→9問、両方を提示できる写真は6→7問。Gemmaを加えても提示数は同じでした。一対一に割り当てた物体IDと、実際に選んだ枠を直接照合した場合の違いを比較しています。

`cpu-inventory-first.zip` は1,507,264バイト、305ファイル分。[軽量な取得手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-inventory-20261222/reproduce/MINIMAL.md)で `--branch evidence-inventory-20261222` を指定して手順1・2を完了後、約12.6 MiBの追加取得で312グラフと反復の検査を再現できます。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-inventory-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-images cpu-inventory-first
& $p -B -X utf8 reproduce/panel_inventory.py first --verify --compare
& $p -B -X utf8 reproduce/inventory_signals.py
& $p -B -X utf8 reproduce/location_overlap.py
~~~

上限で切れた12件も全て収録しています。新たな推論は別の試行名で行います。[出典と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-inventory-20261222/reproduce/RELEASE.md)をご確認ください。
