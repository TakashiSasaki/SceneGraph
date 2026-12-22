[比較結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pool-20261222/reproduce/cases/location/inventory/links/RESULTS.md) ｜ [追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pool-20261222/reproduce/cases/location/inventory/links/README.md) ｜ [資料とSHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pool-20261222/reproduce/assets.json)

DINOの検出にQwenとGemmaの両方を加えた場合、上限24件での直接関係の一致は実写16問中、Qwen判定で5→4問、Gemma判定で3→2問でした。DINOとQwenで物品を列挙し、Qwenが選ぶ条件では6問が一致しました。

`cpu-pool-first.zip` は688,057バイト、456ファイル分です。画像と先行試験を含め約13.8 MiBの追加取得で936件を再集計できます。 [軽量な追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pool-20261222/reproduce/MINIMAL.md)で `--branch evidence-pool-20261222` を指定して、手順1・2に続けて実行してください。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-locate-first cpu-inventory-first cpu-pool-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-images cpu-locate-first cpu-inventory-first cpu-pool-first
& $p -B -X utf8 reproduce/inventory_links.py first --verify --compare
& $p -B -X utf8 reproduce/location_overlap.py --links
~~~

同じ入力で用いた以前の応答も含めて照合します。[画像の出典と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-pool-20261222/reproduce/RELEASE.md)をご確認ください。
