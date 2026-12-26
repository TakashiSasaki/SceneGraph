# 実験016　動画14本のDINO検出と過去の所在検索

[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/evidence-k2-detection-20261227/reproduce/inventory/k2-detection/view.html) ｜ [撮影履歴と検索の差](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-k2-detection-20261227/reproduce/inventory/k2-detection/SEARCH.md) ｜ [検出と実行時間](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-k2-detection-20261227/reproduce/inventory/k2-detection/README.md) ｜ [追試コマンド](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-k2-detection-20261227/reproduce/K2.md)

TUM 6収録とEgoViz 8収録の同じ10種類の質問を使い、画像の選択、検出しきい値、上位12枠の制限、位置からの親の推定を比較しました。TUMの60問では中央の1枚で15問、毎秒の記録で42問、変化周辺も加えた履歴で43問に候補が現れました。物品や場所の正答率は未判定です。

- Gitの表だけで主試行8,960件、中央の1枚1,120件と各比較を再計算できます。比較画面にはTUMの7枚を収録しました。
- 今回の7 ZIPの合計は1,764,595,421バイトです。検出配列と応答は `k2-detection`、動画は追加12本の `k2-video` と既出2本の `016-requery-media`、実行記録は `dispatch-452-457` を指定します。[容量・SHA-256と取得先](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-k2-detection-20261227/reproduce/assets.json)を参照してください。
- 主試行2,100枚から8,400件の検出結果、途中の締切で初めて必要になる177枚から354件の追加結果を収録しました。配列11,385件を再構成できます。主試行はDINOの完了時点を保存し、未実行だったQwenとGemmaの予定を残しました。
- GPUで新たに推論する場合はモデルを別に取得します。全件の再推論による機器間の一致は未確認です。

[TUM RGB-D](https://cvg.cit.tum.de/data/datasets/rgbd-dataset) は J. Sturm, N. Engelhard, F. Endres, W. Burgard, D. Cremers, A Benchmark for the Evaluation of RGB-D SLAM Systems, IROS 2012。[動画別の出典](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-k2-detection-20261227/experiments/016/tum_sources.json)。[EgoViz-120](https://huggingface.co/datasets/humaidtech/EgoViz-120) は Humaid, EgoViz-120 (2026)。[原資料](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-k2-detection-20261227/experiments/016/ego_attribution.json)から head_left の動画と時刻を抽出しました。両者とも [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。PNGを抽出し、比較画面では表示時に枠を重ねます。
