# 全体 の分析資料

[総目次](../README.md) ｜ [問いから探す](../questions.md) ｜ [収録した版 2cf95e78](https://github.com/TakashiSasaki/SceneGraph/tree/2cf95e781d44b4c0de031636c167725b51ffcb10)

[完了した範囲と速報](experiments.md#status) ｜ [調べ終えた問いと残る検証](experiments.md#roadmap)

<a id="status"></a>

## 完了した範囲と速報

**進行中**　[実験015・016 進捗と再開地点](../../experiments/PROGRESS.md)

**利用法**　観測時点は各追記の日付で確認。実行番号と最新の保存ファイルで進行中の範囲を照合する。　[原文 5〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/experiments/PROGRESS.md?plain=1#L5-L7)

進捗・暫定結論と実行順の照合。計画行、画像、モデル呼出しを別の単位として読む。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[development-01.txt](../../experiments/development-01.txt)|-|`-`|

**関連文書**

- [収納した物を後から探す実験の中間報告](../../experiments/RESULTS_IN_PROGRESS.md)　`RESULTS_IN_PROGRESS.md`
- [収納した物をあとで見つけるための判断](../../experiments/CONCLUSIONS.md)　`CONCLUSIONS.md`

**分析の問い**　[まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps) ｜ [最初から現在まで問いと評価方法はどう変わったか](../questions.md#history)

<a id="roadmap"></a>

## 調べ終えた問いと残る検証

**計画**　[残りの実験計画 静止画で物品と収納関係を正しく記録できるか](../../experiments/REMAINING.md)

**設計**　開発40枚の36条件を同一画像で対応付け、検出と関係を分けてから収納8場面に移す計画。　[原文 9〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/experiments/REMAINING.md?plain=1#L9-L15)

収納検索の到達条件と未完の比較を確認する。予定件数は観測数に含めない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[plan_check.py](../../experiments/plan_check.py)|-|`-`|

**関連文書**

- [GPT-6.1 Terraに渡すゴール文](../../experiments/GOAL.md)　`GOAL.md`
- [実験計画の再点検 静止画を先に、最終判定を事後検索で](../../experiments/PLAN_REVIEW.md)　`PLAN_REVIEW.md`
- [連続撮影から過去の所在を探すための統合実験計画](../../experiments/ROADMAP.md)　`ROADMAP.md`

**分析の問い**　[まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps)
