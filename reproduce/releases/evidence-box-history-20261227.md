# 箱を撮影した60枚から、物品を16方式で記録・検索

[比較と分析用の表](https://github.com/TakashiSasaki/SceneGraph/tree/evidence-box-history-20261227/reproduce/inventory/box-history) ｜ [追試の手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-box-history-20261227/reproduce/BOX_HISTORY.md) ｜ [比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/evidence-box-history-20261227/reproduce/inventory/box-history/view.html)

- `016-snapshot-box-k2-v1` は箱を撮った同一映像について、Grounding DINO、Qwen、Gemmaとその組み合わせの960件の出力、要求、応答、前段で止まった記録を含みます。サーバーのログは `016-snapshot-box-k2-v1-logs` に分けました。
- `016-box-search` は候補を並べるためのCPU処理の記録です。`dispatch-462-466` は、60枚に対する追加認識、語句検索とその照合、順位の計算とその照合の5工程を収録しています。初回のK4の検査で止まった記録と、同一コマの親候補の競合136件を残して検査し直した記録も含みます。
- 末尾1枚・間隔を空けた8枚・全60枚に対し、同じ時刻に同じ10問を尋ねます。同じ映像、同じ予測を使い回すので、1本の結果として解釈してください。物品の所在と時刻の人手による正解は未確認です。

Gitだけで1,280通りの並び順と語句検索の集計を検算できます。原動画は既存の `016-requery-media` にあります。同じタグの `reproduce/assets.json` と `reproduce/restore.py` を使用します。動画の出典はHumaid, [EgoViz-120](https://huggingface.co/datasets/humaidtech/EgoViz-120), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。原画は動画から切り出し、比較画面では予測枠を重ねています。
