# 写真1枚から36方式をCPUで再実行した記録

[比較結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-cpu-20261221/reproduce/results/CPU.md)に元のGPU試行から変わった物体候補、向きと種類が一致する関係、処理時間をまとめました。1枚の動作確認です。モデルの精度を推定するための標本ではありません。

- 1,019件の処理と36方式の採点を完了しました。モデルの要求、生応答、検出配列、切り出し、採点、終了したサーバー3回分の記録を収録しています。
- `cpu-first36.zip` は41,660,571バイト、復元先3,997ファイルです。[台帳](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-cpu-20261221/reproduce/assets.json)のSHA-256と個々のファイルを照合します。元の試行は[最初のリリース](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)の3個のZIPを使います。
- [軽量な取得手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-cpu-20261221/reproduce/MINIMAL.md)の手順1で `--branch master` を `--branch evidence-cpu-20261221` に替え、手順2の環境を用意して以下を実行します。検算にGPUやモデルの重みは必要ありません。

~~~powershell
& $p -B -X utf8 reproduce/restore.py smoke cpu-first36
& $p -B -X utf8 reproduce/cpu_still.py first36 --verify
& $p -B -X utf8 reproduce/compare_cpu.py first36 --compare reproduce/results/cpu-first36.json
~~~

末尾の照合値は `10e0c14f1477bb8294caadb6811331b940a3d3e785d4e56f56d4c4778a9866f7` です。別途[自分で推論し直す](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-cpu-20261221/reproduce/CPU.md)場合は、上の復元先とは別のラベルを指定してください。

使用写真はbhaven撮影の[Doggy Dash 2010, Sacramento](https://www.flickr.com/photos/bhaven/4672687844)、[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)です。切り出し、拡大縮小、JPEGの再圧縮を含みます。[元画像のクレジット](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-cpu-20261221/experiments/003/ATTRIBUTION.md)を確認してください。
