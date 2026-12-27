# 合成図288枚の16方式と同じ候補でのQwen・Gemma比較

[全方式の結果と比較画面](https://github.com/TakashiSasaki/SceneGraph/tree/master/reproduce/inventory/diagram-trials) ｜ [Gitの採点・原記録と照合・新しい実行](https://github.com/TakashiSasaki/SceneGraph/blob/master/reproduce/DIAGRAM_TRIALS.md) ｜ [分析項目の一覧](https://github.com/TakashiSasaki/SceneGraph/blob/master/catalog/questions.md)

- `016-snapshot-synthetic-all-v1.zip` に単体と併用の処理記録、要求と応答、検出配列をまとめました。画像288枚 × 16条件で4,608件。記述とグラフ生成で実際に返答があったのは2,913件です。
- `016-snapshot-synthetic-all-v1-logs.zip` にサーバーのログ、`dispatch-468-468.zip` に468番目の工程の開始と終了を収録しました。
- [画像と台本](https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-checkpoints-20261227/016-demo-inputs.zip)は以前と共通です。前に配布した検出器だけの結果と重なる記録があります。

開発用の合成図で見える物品と撮影回の組は388区間です。位置の一致は最大250区間、位置と名前の一致は最大178区間で、該当する方式は異なります。検索に使ったグラフ14方式で、採点できた質問の厳密一致は0問でした。実写写真での評価は別の資料です。
