# 実験016　箱の再検索と生成設定を変更した反復試験

[取得と検算](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-requery-20261226/reproduce/inventory/requery/README.md) ｜ [再検索の結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-requery-20261226/reproduce/inventory/requery/box/summary.tsv) ｜ [机の予備試験](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-requery-20261226/reproduce/inventory/requery/desk/summary.tsv) ｜ [反復試験](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-requery-20261226/reproduce/inventory/repetition/README.md) ｜ [配布ファイルの SHA-256](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-requery-20261226/reproduce/assets.json)

「箱を最後に見た場所」を2本の動画で調べた。EgoViz は対象の時刻を絞る質問、全体への直接質問、Grounding DINO が提示した枠の確認を比較。TUM は1枚の索引から周囲を再検索する予備試験。応答形式の失敗や上限終了を含む。実物の所在について独立した正解はない。

|取得時の指定|内容|
|---|---|
|`016-requery`|2件の実行の記録。EgoViz 2,580要求と検出570件、TUM 362要求。起点、依存関係、応答、時間も記録|
|`016-repeat`|家庭用品3枚、室内6枚、合成6枚の計15枚に対する変更条件120件の生応答と記録。元条件60件の個票と合わせて比較|
|`016-requery-media`|再検索用の映像2本と、室内の反復・段階試験に使った6枚の PNG。48,332,609 バイト|
|末尾が `-logs` の5 ZIP|終了した実行のサーバー出力。数表の確認では省略できる|

11 ZIPで計107,731,136バイト、索引11,065件。ログと映像・画像を除くと5 ZIPで58,973,714バイト、索引11,047件。家庭用品と合成のカラー画像やマスクは[以前の資料](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-requery-20261226/reproduce/RECOGNITION.md)を使う。モデルの重みは含まない。動画やログをダウンロードせずに採否や候補を再集計できる。

室内の6枚は既存の `finder-evidence` と同一の画像で、これを既に復元済みであれば同じファイルを照合する。

## 動画と静止画の出典

- Humaid, [EgoViz-120](https://huggingface.co/datasets/humaidtech/EgoViz-120)（2026）の「Unloading and placing box on shelf」。収録 g159、s368、7115c084e3af。頭部左目の映像のみを取り出して再圧縮せず MP4 に格納した。[取得記録](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-requery-20261226/experiments/016/ego_attribution.json) ／ [照合値](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-requery-20261226/experiments/016/ego_sources.json)
- J. Sturm ほか、[TUM RGB-D SLAM Dataset and Benchmark](https://cvg.cit.tum.de/data/datasets/rgbd-dataset)（IROS 2012）。配布元の freiburg1_desk の RGB 動画をそのまま収録した。別途[6本の収録](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-requery-20261226/experiments/016/tum_sources.json)から1枚ずつを選び、元の解像度の RGB 画像を PNG 化した。
- 両データセットは [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。再利用時は出典、作者、ライセンス、加工内容を引き継いでください。動画はいずれも映像1ストリームのみ。元の全センサーや音声は含めていない。
