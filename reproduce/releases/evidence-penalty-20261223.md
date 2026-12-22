[比較結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-penalty-20261223/reproduce/cases/location/inventory/penalty/RESULTS.md) ｜ [追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-penalty-20261223/reproduce/cases/location/inventory/penalty/README.md) ｜ [資料とSHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-penalty-20261223/reproduce/assets.json)

Gemmaは元の指示で反復ペナルティを1.0から1.1にすると、生成の完了が20/24枚から24/24枚に増えた。実写で位置の合う物体は35→40件、種類も合う物体は21→5件、対象と相手を両方提示できる写真は2→0枚。Qwenで両方を提示できた実写は1→2枚だった。

追加ZIPは1,706,166バイト。画像と対照2試験を含む4つのZIPは計15,726,920バイト（約15.0 MiB）、797ファイル。 [軽量な追試手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-penalty-20261223/reproduce/MINIMAL.md)で `--branch evidence-penalty-20261223` を指定して、手順1・2に続けて実行してください。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-inventory-first cpu-brief-first cpu-penalty-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-images cpu-inventory-first cpu-brief-first cpu-penalty-first
& $p -B -X utf8 reproduce/penalty.py first --verify --compare
& $p -B -X utf8 reproduce/test_penalty.py -v
~~~

同じ24枚の4条件。新規96要求、既存96要求、DINOを含む7方式での672行を検算します。再集計にモデルは不要です。[画像の出典と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-penalty-20261223/reproduce/RELEASE.md)をご確認ください。
