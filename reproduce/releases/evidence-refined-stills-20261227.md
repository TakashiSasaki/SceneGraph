# 静止画38枚でDINO・Qwen・Gemmaを組み合わせた場合の候補、関係、検索順位

[比較と画像の表示方法](https://github.com/TakashiSasaki/SceneGraph/tree/master/reproduce/inventory/public-stills/refine) ｜ [CPUで照合・GPUで追試](https://github.com/TakashiSasaki/SceneGraph/blob/master/reproduce/REFINED_STILLS.md) ｜ [カタログから分析する](https://github.com/TakashiSasaki/SceneGraph/blob/master/catalog/questions.md#refine-photo)

- `016-final-public-v1.zip` は38枚 × 16条件の台帳、検出配列、元の要求・応答と出力。以前の384件を含む608件の結果を収録。
- `016-final-public-v1-logs.zip` は同じ実行のログ。
- `dispatch-467-467.zip` は467番目の工程の起動と終了の記録。
- [原画38枚](https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-20261221/016-images.zip)と[出所と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/master/experiments/016/public_media/assets.jsonl)は以前と共通です。

Gitの中の集計は別実行の検出7条件も含む23方式です。正例での1位一致はDINOで42問中21問、Qwenで再判定すると17問、Gemmaで17問です。未確認326問を不在扱いしていません。競合した親子関係だけを除いた試算は元の採点と分けています。
