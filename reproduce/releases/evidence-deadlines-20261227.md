# 質問時刻までの映像で検索する実験の全14本・98試行

[結果と比較表](https://github.com/TakashiSasaki/SceneGraph/tree/evidence-deadlines-20261227/reproduce/inventory/deadlines) ｜ [復元と再集計の手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-deadlines-20261227/reproduce/DEADLINE_ALL.md) ｜ [比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/evidence-deadlines-20261227/reproduce/inventory/deadlines/view.html)

- 追加した `deadline-cpu-tum` はTUM 4本28試行、`deadline-cpu-ego` はEgoViz 7本49試行の要求、応答、ベクトルと実行記録です。`dispatch-458-461` は両方の計算と検算の工程記録です。
- 先に公開したTUM 2本の `deadline-cpu-first` と箱の動画1本の `016-bin-video` も使います。各収録の途中3時点を2方式で比較し、終端を1回だけ含めました。
- 途中の延べ420問で、物品と親の候補を含む順位統合の先頭が112問変化しました。新しい観測へ移ったのは83問、古い観測へ移ったのは29問です。実際の所在の正解は未確認です。

同じタグの `reproduce/assets.json` と `reproduce/restore.py` で検査してください。各条件の集計と記録済みベクトルからの順位計算はGitのみで確認できます。時間計測、画像や生の応答の照合にはZIPも使用します。
