# 収納の実写16枚・合成8枚を選んで追試する

24枚だけで物体の検出と関係の再構成を確認できます。元の[配布資料](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)の7つのZIPに分散していたファイルを選び、同じパスで同じ内容になることを全1,392ファイルで検査しました。

- `panel-images.zip`　画像24枚、11,663,133バイト。[出典と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-panel-20261222/reproduce/RELEASE.md)
- `panel-dino.zip`　入力・出力・検出配列456件分、22,476,279バイト。[照会ごとの対応](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-panel-20261222/reproduce/cases/location/detector/design.json)
- [配布ファイルのSHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-panel-20261222/reproduce/assets.json)と[検算・再推論の手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-panel-20261222/reproduce/cases/location/detector/README.md)

[導入手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-panel-20261222/reproduce/MINIMAL.md)の1と2の後、次を実行します。タグは `evidence-panel-20261222` です。この検算はモデルもGPUも使いません。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-source
& $p -B -X utf8 reproduce/location_detector.py --original
& $p -B -X utf8 reproduce/locate.py
~~~

過去のグラフの物体1,364個と辺1,327本を再構成します。これらは採点前の件数です。元の撮影とは独立の追試用写真ではありません。実写の参照には仮注釈があり、追加語の選択に開発時の参照情報を使用しています。
