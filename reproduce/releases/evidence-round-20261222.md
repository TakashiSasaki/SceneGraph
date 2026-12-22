[比較結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-round-20261222/reproduce/cases/location/linked/rounding/RESULTS.md) ｜ [追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-round-20261222/reproduce/cases/location/linked/rounding/README.md) ｜ [資料とSHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-round-20261222/reproduce/assets.json)

DINOの検出を固定し、関係を尋ねる座標の桁数を比べました。5桁で過去と同じ入力を再推論した76件は生成本文が一致しました。3桁ではCPU検出を使ったQwenが実写3→5問、Gemmaが3→4問、合成8問はどの条件も1問が一致しました。

追加ZIPは817,342バイト、588ファイル分。先行する写真と記録を含めると5本合計約35.2 MiBです。 [軽量な追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-round-20261222/reproduce/MINIMAL.md)で `--branch evidence-round-20261222` を指定して、手順1・2に続けて実行してください。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-locate-first cpu-detector-first cpu-linked-first cpu-round-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-images cpu-locate-first cpu-detector-first cpu-linked-first cpu-round-first
& $p -B -X utf8 reproduce/rounding.py first --verify --compare
& $p -B -X utf8 reproduce/rounding_checks.py
& $p -B -X utf8 reproduce/test_rounding.py -v
~~~

検出した装置にかかわらず、関係判定にはCPUを使いました。すでに結果を調べた開発写真24枚での比較です。[画像の出典と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-round-20261222/reproduce/RELEASE.md)をご確認ください。
