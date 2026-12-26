# 全体 の分析資料

[総目次](../README.md) ｜ [問いから探す](../questions.md) ｜ [収録した版 805c1a9c](https://github.com/TakashiSasaki/SceneGraph/tree/805c1a9cac9fb2a02dfe596e53e129aa71afad5d)

[完了した範囲と速報](experiments.md#status) ｜ [調べ終えた問いと残る検証](experiments.md#roadmap)

<a id="status"></a>

## 完了した範囲と速報

**進行中**　[実験015・016 進捗と再開地点](../../experiments/PROGRESS.md)

**利用法**　観測時点は各追記の日付で確認。実行番号と最新の保存ファイルで進行中の範囲を照合する。　[原文 5〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/PROGRESS.md?plain=1#L5-L7)

進捗・暫定結論と実行順の照合。計画行、画像、モデル呼出しを別の単位として読む。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[development-01.txt](../../experiments/development-01.txt)|-|`-`|

<details><summary>報告の表を開く　6表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`status-e44d7e02-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/CONCLUSIONS.md?plain=1#L11-L20)|8場面で、次に何を試すか|8|[関連 CONCLUSIONS.md](../../experiments/CONCLUSIONS.md)|
|[`status-L18`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/PROGRESS.md?plain=1#L18-L29)|開始時の工程表|10|[主資料 PROGRESS.md](../../experiments/PROGRESS.md)|
|[`status-48d8ca60-L58`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/RESULTS_IN_PROGRESS.md?plain=1#L58-L62)|静止画でどこまで分かるか|3|[関連 RESULTS_IN_PROGRESS.md](../../experiments/RESULTS_IN_PROGRESS.md)|
|[`status-48d8ca60-L81`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/RESULTS_IN_PROGRESS.md?plain=1#L81-L87)|画像で確認できる例|5|[関連 RESULTS_IN_PROGRESS.md](../../experiments/RESULTS_IN_PROGRESS.md)|
|[`status-48d8ca60-L93`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/RESULTS_IN_PROGRESS.md?plain=1#L93-L100)|何を変えると改善するか|6|[関連 RESULTS_IN_PROGRESS.md](../../experiments/RESULTS_IN_PROGRESS.md)|
|[`status-48d8ca60-L104`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/RESULTS_IN_PROGRESS.md?plain=1#L104-L113)|各場面の確認先|8|[関連 RESULTS_IN_PROGRESS.md](../../experiments/RESULTS_IN_PROGRESS.md)|

</details>

**関連文書**

- [収納した物を後から探す実験の中間報告](../../experiments/RESULTS_IN_PROGRESS.md)　`RESULTS_IN_PROGRESS.md`
- [収納した物をあとで見つけるための判断](../../experiments/CONCLUSIONS.md)　`CONCLUSIONS.md`

**分析の問い**　[まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps) ｜ [最初から現在まで問いと評価方法はどう変わったか](../questions.md#history)

<a id="roadmap"></a>

## 調べ終えた問いと残る検証

**計画**　[残りの実験計画 静止画で物品と収納関係を正しく記録できるか](../../experiments/REMAINING.md)

**設計**　開発40枚の36条件を同一画像で対応付け、検出と関係を分けてから収納8場面に移す計画。　[原文 9〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/REMAINING.md?plain=1#L9-L15)

収納検索の到達条件と未完の比較を確認する。予定件数は観測数に含めない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[plan_check.py](../../experiments/plan_check.py)|-|`-`|

<details><summary>報告の表を開く　6表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`roadmap-14a6f6db-L12`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/PLAN_REVIEW.md?plain=1#L12-L18)|当初の要望と実績|5|[関連 PLAN_REVIEW.md](../../experiments/PLAN_REVIEW.md)|
|[`roadmap-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/REMAINING.md?plain=1#L11-L17)|実行順と終了条件|5|[主資料 REMAINING.md](../../experiments/REMAINING.md)|
|[`roadmap-L23`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/REMAINING.md?plain=1#L23-L32)|収納の静止画をどう選ぶか|8|[主資料 REMAINING.md](../../experiments/REMAINING.md)|
|[`roadmap-908e9eca-L19`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/ROADMAP.md?plain=1#L19-L29)|着手順と判定|9|[関連 ROADMAP.md](../../experiments/ROADMAP.md)|
|[`roadmap-908e9eca-L37`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/ROADMAP.md?plain=1#L37-L47)|何をもって「実験し尽くした」とするか|9|[関連 ROADMAP.md](../../experiments/ROADMAP.md)|
|[`roadmap-908e9eca-L55`](https://github.com/TakashiSasaki/SceneGraph/blob/805c1a9cac9fb2a02dfe596e53e129aa71afad5d/experiments/ROADMAP.md?plain=1#L55-L61)|実用判定と終了判定|5|[関連 ROADMAP.md](../../experiments/ROADMAP.md)|

</details>

**関連文書**

- [GPT-6.1 Terraに渡すゴール文](../../experiments/GOAL.md)　`GOAL.md`
- [実験計画の再点検 静止画を先に、最終判定を事後検索で](../../experiments/PLAN_REVIEW.md)　`PLAN_REVIEW.md`
- [連続撮影から過去の所在を探すための統合実験計画](../../experiments/ROADMAP.md)　`ROADMAP.md`

**分析の問い**　[まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps)
