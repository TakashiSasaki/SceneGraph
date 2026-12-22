[結果と限界](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-detector-20261222/reproduce/cases/location/detector/RESULTS.md) ｜ [再推論の手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-detector-20261222/reproduce/cases/location/detector/README.md) ｜ [照合用SHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-detector-20261222/reproduce/assets.json)

同じ24枚のGPU・CPU検出を比較しました。位置規則で正解したのは両方とも実写4/16問、合成1/8問。Gemma・Qwen用の140要求の中に両試行で完全に一致するものはありませんでした。グラフの再構成と、新しい入力での関係の選択は別に検証します。

追加ファイル `cpu-detector-first.zip` は23,129,966バイト、1,375ファイル分です。元のGPU照会と写真の資料を含めると合計約54.6 MiB。[軽量な導入手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-detector-20261222/reproduce/MINIMAL.md)で `--branch evidence-detector-20261222` を指定し、手順1・2の後に実行します。保存結果の検算にモデル、GPU、PyTorchは不要です。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-source cpu-detector-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-source cpu-detector-first
& $p -B -X utf8 reproduce/location_detector.py --original
& $p -B -X utf8 reproduce/location_detector.py first --verify --compare
& $p -B -X utf8 reproduce/detector_inputs.py
~~~

CPU版の検出は456件終了。集計時の保存形式の扱いを修正した上で、元の台帳と検出配列を再使用しました。[取得した素材と変更内容](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-detector-20261222/reproduce/RELEASE.md)を参照してください。
