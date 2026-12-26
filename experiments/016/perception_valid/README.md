# 別の公開動画で検出と所在検索を再検証する

[対象と判定基準](PLAN.md) ｜ [動画の選び方](media/PLAN.md) ｜ [最初の25動画での検出と検索](../perception_eval/five_score/RESULTS.md) ｜ [候補の順位の変更](../perception_eval/credible/RESULTS.md)

[Google DeepMind Perception Test](https://github.com/google-deepmind/perception_test) の公開 Valid 分割を使う。Copyright 2022 DeepMind Technologies Limited. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。映像から時刻を保持して抽出し、公開注釈を検証用に抽出したもの。動画の選定と公開注釈による検証は、現物確認や独立した質問、第三者による案内確認とは別に扱う。

## 同じ基準を使えることの検査

`search/check_train.py` は訓練側の25動画から以前の順位と採点を再現する。5語一括と先行条件の計1,500質問、単語別の裏付け500質問の順位はすべて一致。検出と検索の17表も一致した。検出条件と順位を同一実行にまとめたため検索明細1表は行順を除いて照合し、残り16表と順位はバイト単位で照合した。1行欠けた入力は拒否した。新しい動画の成績は含まない。

## 再現

```powershell
$p = '.local/sgg-env/Scripts/python.exe'
$x = 'experiments/016/perception_valid'
& $p -B "$x/search/check_train.py"
& $p -B "$x/detector/validate_detector.py" check
& $p -B "$x/detector/validate_detector.py" derive
& $p -B "$x/search/rank_valid.py"
& $p -B "$x/search/score_valid.py"
```

初回のみ、動画と復号画像を用意して `check` の前に `freeze`、`check` の後に `D` を実行する。`derive` と2つの検索処理は初回に `--save` を付け、次に付けずに再実行する。推論するのは `D` のみ。台帳と生配列は `detector/.local/runs/detector-valid-v1`、試行の記録と採用した候補は `detector/predictions`。全スコアは `search/tables`。原順位は `search/rankings` に保存してから正解を開く。

同じ時刻のどの枠を選んだかは `search_queries.tsv.gz` の動画、質問時点、品目、条件、順位規則から照合し、`orders.jsonl.gz` のノード、要求と生配列の行に戻る。裏付けの規則は `control_queries.tsv.gz` と `controls.jsonl.gz` に分離。動作の表は開発側と同じ5組だけの場合と、他の組も含めた `expanded_` を区別する。

[検証25本の検索結果と採点の修正履歴](RESULTS.md)。選定記録の照合を検査するには `& $p -B "$x/search/test_selection.py"`。
