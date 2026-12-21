# 関係判定の入力を固定したCPU追試

元のGPU試行で使った画像、切り出し、物体ID、候補、説明文から同じ入力を再構成し、GemmaとQwenで483件ずつ関係の判定をやり直しました。全966件のうち、両方とも辺が空の913件を除くと、辺の集合が一致したのは46/53件です。1枚での再現性を調べた試行です。[モデルごとの集計と最終グラフの変化](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-fixed-20261221/reproduce/results/CPU.md#物体候補画像と質問文を固定した追試)を参照してください。

- `cpu-fixed36.zip` は36,081,620バイト、復元先3,867ファイルです。[台帳](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-fixed-20261221/reproduce/assets.json)とSHA-256で照合します。元のGPU試行は[初回のリリース](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)のうち約35 MiBを使います。
- [軽量な取得手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-fixed-20261221/reproduce/MINIMAL.md)の手順1で `--branch master` を `--branch evidence-fixed-20261221` に替え、手順2の環境を用意します。検算にモデルの重みは不要です。

~~~powershell
& $p -B -X utf8 reproduce/restore.py smoke cpu-fixed36
& $p -B -X utf8 reproduce/cpu_fixed.py fixed36 --verify
& $p -B -X utf8 reproduce/compare_fixed.py fixed36 --compare reproduce/results/cpu-fixed36.json
~~~

末尾の照合値は `b268b832914f3ac20a78bc654db5ee8f7b3d24327d198a809db2af606caf1940` です。[画像から検出もやり直した記録](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-cpu-20261221)と別々に検算できます。[自分で推論し直す手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-fixed-20261221/reproduce/CPU.md)も用意しています。

使用写真はbhaven撮影の[Doggy Dash 2010, Sacramento](https://www.flickr.com/photos/bhaven/4672687844)、[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)です。切り出し、拡大縮小、JPEGの再圧縮を含みます。[元画像のクレジット](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-fixed-20261221/experiments/003/ATTRIBUTION.md)を確認してください。
