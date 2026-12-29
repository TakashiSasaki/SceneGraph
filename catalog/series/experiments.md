# 全体 の分析資料

[総目次](../README.md) ｜ [問いから探す](../questions.md) ｜ [収録した版 f549e1e5](https://github.com/TakashiSasaki/SceneGraph/tree/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8)

[完了した範囲と速報](experiments.md#status) ｜ [調べ終えた問いと残る検証](experiments.md#roadmap)

<a id="status"></a>

## 完了した範囲と速報

**進行中**　[実験015・016 進捗と再開地点](../../experiments/PROGRESS.md)

**利用法**　観測時点は各追記の日付で確認。実行番号と最新の保存ファイルで進行中の範囲を照合する。　[原文 5〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/PROGRESS.md?plain=1#L5-L7)

進捗・暫定結論と実行順の照合。計画行、画像、モデル呼出しを別の単位として読む。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[development-01.txt](../../experiments/development-01.txt)|-|`-`|

<details><summary>報告の表を開く　6表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`status-e44d7e02-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/CONCLUSIONS.md?plain=1#L11-L20)|8場面で、次に何を試すか|8|[関連 CONCLUSIONS.md](../../experiments/CONCLUSIONS.md)|
|[`status-L18`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/PROGRESS.md?plain=1#L18-L29)|開始時の工程表|10|[主資料 PROGRESS.md](../../experiments/PROGRESS.md)|
|[`status-48d8ca60-L58`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/RESULTS_IN_PROGRESS.md?plain=1#L58-L62)|静止画でどこまで分かるか|3|[関連 RESULTS_IN_PROGRESS.md](../../experiments/RESULTS_IN_PROGRESS.md)|
|[`status-48d8ca60-L81`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/RESULTS_IN_PROGRESS.md?plain=1#L81-L87)|画像で確認できる例|5|[関連 RESULTS_IN_PROGRESS.md](../../experiments/RESULTS_IN_PROGRESS.md)|
|[`status-48d8ca60-L93`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/RESULTS_IN_PROGRESS.md?plain=1#L93-L100)|何を変えると改善するか|6|[関連 RESULTS_IN_PROGRESS.md](../../experiments/RESULTS_IN_PROGRESS.md)|
|[`status-48d8ca60-L104`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/RESULTS_IN_PROGRESS.md?plain=1#L104-L113)|各場面の確認先|8|[関連 RESULTS_IN_PROGRESS.md](../../experiments/RESULTS_IN_PROGRESS.md)|

</details>

**関連文書**

- [収納した物を後から探す実験の中間報告](../../experiments/RESULTS_IN_PROGRESS.md)　`RESULTS_IN_PROGRESS.md`
- [収納した物をあとで見つけるための判断](../../experiments/CONCLUSIONS.md)　`CONCLUSIONS.md`

**分析の問い**　[まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps) ｜ [最初から現在まで問いと評価方法はどう変わったか](../questions.md#history)

<a id="roadmap"></a>

## 調べ終えた問いと残る検証

**計画**　[残りの実験計画 静止画で物品と収納関係を正しく記録できるか](../../experiments/REMAINING.md)

**設計**　開発40枚の36条件を同一画像で対応付け、検出と関係を分けてから収納8場面に移す計画。　[原文 9〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/REMAINING.md?plain=1#L9-L15)

収納検索の到達条件と未完の比較を確認する。予定件数は観測数に含めない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[plan_check.py](../../experiments/plan_check.py)|-|`-`|
|[analysis/additional-times.tsv](../../experiments/analysis/additional-times.tsv)|1007|`registration_sha256 package run path sha256 field unit subject attempt outcome seconds`|
|[analysis/audit.py](../../experiments/analysis/audit.py)|-|`-`|
|[analysis/code-links.tsv](../../experiments/analysis/code-links.tsv)|3403|`registration_sha256 run link config_package declared_in declared_sha256 field sha256`|
|[analysis/code-versions.tsv](../../experiments/analysis/code-versions.tsv)|209|`sha256 bytes source revision blob package path`|
|[analysis/early-settings.tsv](../../experiments/analysis/early-settings.tsv)|70|`batch_id series batch model mode candidate rows kind configuration_files first_file checked_fields seeds settings_index_sha256`|
|[analysis/early.tsv](../../experiments/analysis/early.tsv)|14|`series setup code report batches rows main timed untimed time_fields no_time request_file response_file parent_text`|
|[analysis/early_settings.py](../../experiments/analysis/early_settings.py)|-|`-`|
|[analysis/exceptions.tsv](../../experiments/analysis/exceptions.tsv)|4|`registration_sha256 package path sha256 line task_id attempt_id start_utc end_utc outcome recovered error later_ok later_seconds`|
|[analysis/guide.py](../../experiments/analysis/guide.py)|-|`-`|
|[analysis/runs.tsv](../../experiments/analysis/runs.tsv)|315|`run registration_sha256 config_zip config evidence result_zip result result_sha256 timing_zip clock time_values starts ends timed_attempts attempt_us`|
|[analysis/source_index.py](../../experiments/analysis/source_index.py)|-|`-`|
|[analysis/test_handoff.py](../../experiments/analysis/test_handoff.py)|-|`-`|
|[analysis/topics.tsv](../../experiments/analysis/topics.tsv)|10|`topic title questions goal studies`|
|[analysis/replayed.tsv](../../experiments/analysis/replayed.tsv)|38|`series script args result reference_sha256 normalized_sha256`|
|[analysis/replay_saved.py](../../experiments/analysis/replay_saved.py)|-|`-`|
|[analysis/model_files.py](../../experiments/analysis/model_files.py)|-|`-`|
|[analysis/model-files.tsv](../../experiments/analysis/model-files.tsv)|48|`scope model source repository revision key sha256`|
|[analysis/archive_outputs.py](../../experiments/analysis/archive_outputs.py)|-|`-`|
|[analysis/tum_local_crops.py](../../experiments/analysis/tum_local_crops.py)|-|`-`|
|[analysis/artifacts.tsv](../../experiments/analysis/artifacts.tsv)|299|`run registration_sha256 packages first_attempt starts ends timed attempt_us requests results extra_files bytes derived_crop derived_wire utc_short unresolved …`|
|[analysis/clock-steps.tsv](../../experiments/analysis/clock-steps.tsv)|36|`run registration_sha256 task attempt first last start end utc_seconds duration_s status before after delta_ms overhead_s`|

<details><summary>報告の表を開く　16表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`roadmap-14a6f6db-L12`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/PLAN_REVIEW.md?plain=1#L12-L18)|当初の要望と実績|5|[関連 PLAN_REVIEW.md](../../experiments/PLAN_REVIEW.md)|
|[`roadmap-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/REMAINING.md?plain=1#L11-L17)|実行順と終了条件|5|[主資料 REMAINING.md](../../experiments/REMAINING.md)|
|[`roadmap-L23`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/REMAINING.md?plain=1#L23-L32)|収納の静止画をどう選ぶか|8|[主資料 REMAINING.md](../../experiments/REMAINING.md)|
|[`roadmap-908e9eca-L19`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/ROADMAP.md?plain=1#L19-L29)|着手順と判定|9|[関連 ROADMAP.md](../../experiments/ROADMAP.md)|
|[`roadmap-908e9eca-L37`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/ROADMAP.md?plain=1#L37-L47)|何をもって「実験し尽くした」とするか|9|[関連 ROADMAP.md](../../experiments/ROADMAP.md)|
|[`roadmap-908e9eca-L55`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/ROADMAP.md?plain=1#L55-L61)|実用判定と終了判定|5|[関連 ROADMAP.md](../../experiments/ROADMAP.md)|
|[`roadmap-fa94172c-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/analysis/EXPERIMENTS.md?plain=1#L9-L24)|001〜014 物体が見えたあと、関係が残るまで|14|[関連 EXPERIMENTS.md](../../experiments/analysis/EXPERIMENTS.md)|
|[`roadmap-fa94172c-L41`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/analysis/EXPERIMENTS.md?plain=1#L41-L47)|016 見える物から、探し物の場所まで|5|[関連 EXPERIMENTS.md](../../experiments/analysis/EXPERIMENTS.md)|
|[`roadmap-fa94172c-L51`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/analysis/EXPERIMENTS.md?plain=1#L51-L60)|8場面で混同しやすいもの|8|[関連 EXPERIMENTS.md](../../experiments/analysis/EXPERIMENTS.md)|
|[`roadmap-aff633c3-L18`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/analysis/PLAN.md?plain=1#L18-L27)|分担案|8|[関連 PLAN.md](../../experiments/analysis/PLAN.md)|
|[`roadmap-146116f1-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/analysis/README.md?plain=1#L9-L17)|最初の10分で読む資料|7|[関連 README.md](../../experiments/analysis/README.md)|
|[`roadmap-a5d715a5-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/analysis/RECORDS.md?plain=1#L7-L12)|追試で設定・所要時間・結果を探す|4|[関連 RECORDS.md](../../experiments/analysis/RECORDS.md)|
|[`roadmap-a5d715a5-L20`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/analysis/RECORDS.md?plain=1#L20-L24)|分析対象を確定した時点の追加分|3|[関連 RECORDS.md](../../experiments/analysis/RECORDS.md)|
|[`roadmap-a5d715a5-L30`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/analysis/RECORDS.md?plain=1#L30-L36)|保存結果から実際に再現した範囲|5|[関連 RECORDS.md](../../experiments/analysis/RECORDS.md)|
|[`roadmap-a5d715a5-L142`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/analysis/RECORDS.md?plain=1#L142-L147)|初期の70組|4|[関連 RECORDS.md](../../experiments/analysis/RECORDS.md)|
|[`roadmap-a5d715a5-L155`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/experiments/analysis/RECORDS.md?plain=1#L155-L159)|015・016で当時のプログラムを見つける|3|[関連 RECORDS.md](../../experiments/analysis/RECORDS.md)|

</details>

**関連文書**

- [GPT-6.1 Terraに渡すゴール文](../../experiments/GOAL.md)　`GOAL.md`
- [実験計画の再点検 静止画を先に、最終判定を事後検索で](../../experiments/PLAN_REVIEW.md)　`PLAN_REVIEW.md`
- [連続撮影から過去の所在を探すための統合実験計画](../../experiments/ROADMAP.md)　`ROADMAP.md`
- [何を知るための実験だったか](../../experiments/analysis/EXPERIMENTS.md)　`EXPERIMENTS.md`
- [分析計画と分担](../../experiments/analysis/PLAN.md)　`PLAN.md`
- [分析担当者への引き継ぎ](../../experiments/analysis/README.md)　`README.md`
- [追試で設定・所要時間・結果を探す](../../experiments/analysis/RECORDS.md)　`RECORDS.md`

**分析の問い**　[まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps)
