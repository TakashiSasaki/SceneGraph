# 実験016　開封画像30枚と16条件の認識・検索を追試する

[CPUで検算する手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-nested-20261226/reproduce/NESTED.md) ｜ [SHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-nested-20261226/reproduce/assets.json) ｜ [各資料の取得記録](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-nested-20261226/experiments/016/nested_media/attribution.jsonl)

開発用の3作品、12問。検出150件、条件別の記録480件、検索4,704順位列と同点比較960順位列を検算できる。元の出力が不正だった場合や、後続の処理に進めなかった場合も追える。AIの参考コマへの一致を測った結果で、実物の所在や正確な在庫数は未確認。

|ファイル|内容|バイト数|
|---|---|---:|
|016-nested-images.zip|抽出した30コマ|3,085,721|
|016-nested-records.zip|台帳・要求・応答・検出配列など1,573ファイル|15,516,649|
|016-nested-logs.zip|完了したQwenとGemmaのサーバーログ4本|55,354|

`restore.py` で `016-nested` を選ぶと最初の2つを復元できる。ログは `016-nested-logs` で追加する。

3作品から指定時刻の映像を抽出し、元の解像度でRGBのPNGに変換した。音声と動画本体は含めていない。再利用時は作品名・作者・出典・利用条件・加工内容を引き継いでください。

- n01 は Samsung Saudi Arabia の [Galaxy Z Fold3: Official Unboxing | Samsung](https://archive.org/details/youtube-JpArpq8yEYY) から10枚。[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) ／ [元の掲載先](https://www.youtube.com/watch?v=JpArpq8yEYY)
- n02 は PSRUK Team の [Playstation Vita Japanese Launch Day Hardware Unboxing (17th Dec)](https://archive.org/details/PlaystationVitaJapaneseLaunchDayHardwareUnboxing17thDec) から12枚。[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)
- n03 は phlogister の [Cheap 100MHz oscilloscope probes from eBay, unpacking, testing](https://archive.org/details/probes_201503) から8枚。[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)
