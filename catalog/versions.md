# 実行記録の版と公開範囲

[カタログ](README.md) ｜ [設定ごとに最後の記録](latest-runs.tsv) ｜ [時点別の全記録](runs.tsv) ｜ [集計からログ末尾への変化](journals.md) ｜ [016の出力と未出力](records.md) ｜ [共通集計以外の資料](src/archive_other.tsv) ｜ [検算方法](METHOD.md)

実行記録334件のうち、設定ファイルが同じで収録時点が複数あるものは15組です。最も新しい記録を残すと315件です。設定が違えば同名でも別々にしています。条件別の計時や同じ画像の再利用もあるので、これは独立した実験数を表しません。

最後の記録で共通集計があるものは267件です。共通集計がなくても、配布ZIPから43件のタスク履歴と5件の別形式の完了記録を確認できます。設定以外を確認できなかったものは0件です。

登録ファイルと共通集計が両方とも同じ場合、配布先が違っても1件です。[ZIP別の収録先](src/archive_runs.tsv)はすべて残し、実行一覧では小さいZIPを先に案内します。例えば家庭用品の反復24件は最初の台帳と個別の配布版で同じ試行です。

**TUMの最終記録**　`tum-k2-v1` のZIPは検出と後処理の10,665件を収録しています。[工程472の追加ファイル](../reproduce/inventory/direct-replies/tum/closed/README.md)はGitで配布しており、8,723件の追加試行と5,497件の未送信を確認できます。両方で同じ設定です。

## 同じ設定を何度か収録したもの

一番右は記録を収録したZIPです。復元できる範囲はその時点までで、追試に画像など別のZIPを使う場合があります。件数は各時点の共通集計に残った未終了タスクです。対象を絞った実験では使わない段階が残るため、未終了タスクと今後の実行予定は一致しません。

|実行名|古い時点からの未終了数|最後の記録日時（UTC）|最後の記録の公開状況|最新の配布ZIP|
|---|---|---|---|---|
|`box-anchor-v1`|64 → 0|2026-12-26 18:34:47|公開済み|[016-snapshot-box-anchor-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-pilots-20261227)|
|`box-k2-v1`|720 → 0|2026-12-27 03:06:48|公開済み|[016-snapshot-box-k2-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-box-history-20261227)|
|`box-requery-v2`|2580 → 0|2026-12-26 13:11:26|公開済み|[016-snapshot-box-requery-v2](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-requery-20261226)|
|`ego-pilot-v1`|96 → 64 → 0|2026-12-26 18:28:53|公開済み|[016-snapshot-ego-pilot-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-pilots-20261227)|
|`household-common-v1`|192 → 0|2026-12-26 07:05:10|公開済み|[016-snapshot-household-common-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`i5-tum-q03-v1`|362 → 0|2026-12-26 13:31:02|公開済み|[016-snapshot-i5-tum-q03-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-requery-20261226)|
|`render-pilot-v1`|40 → 0|2026-12-26 04:06:39|公開済み|[016-snapshot-render-pilot-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`scene-v1`|432 → 0|2026-12-26 06:21:49|公開済み|[016-snapshot-scene-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`storage-v1`|648 → 0|2026-12-26 06:45:38|公開済み|[016-snapshot-storage-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`synthetic-all-v1`|3456 → 0|2026-12-27 17:17:36|公開済み|[016-snapshot-synthetic-all-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-diagram-trials-20261228)|
|`synthetic-pilot-v1`|64 → 0|2026-12-26 18:20:57|公開済み|[016-snapshot-synthetic-pilot-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-pilots-20261227)|
|`extra-views-v1`|648 → 432 → 0|2026-12-27 19:53:35|公開済み|[016-final-extra-views-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-render-rechecks-20261228)|
|`public-v1`|356 → 224 → 0|2026-12-27 03:41:42|公開済み|[016-final-public-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-refined-stills-20261227)|
|`render-v1`|1586 → 1048 → 0|2026-12-27 19:15:53|公開済み|[016-final-render-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-render-rechecks-20261228)|
|`tum-k2-v1`|14220 → 0|2026-12-29 20:07:04|[Gitで公開済み](../reproduce/inventory/direct-replies/tum/closed/README.md)|[k2-detector-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-k2-detection-20261227)|

## 共通集計がない場合の読み方

タスク履歴では各IDの最終状態を使い、完了時の応答状態と選択された試行を突き合わせました。抜粋の `first-retry-source` は6件の応答を含みます。対応する44試行全体は `016-frame-first` で確認できます。後者には44件の入力・処理済み結果と35件のHTTP応答があり、残り9件はモデルに送らない演算です。結果の数値を読む際は、正しさを示す指標と処理状態を区別してください。

|履歴|配布ZIP|全タスク|完了|正常出力|失敗出力|未終了|
|---|---|---:|---:|---:|---:|---:|
|`cut-ego-7115c084e3af-1-causal`|[deadline-recheck](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadline-first-20261227)|7|7|7|0|0|
|`cut-ego-7115c084e3af-1-control`|[deadline-recheck](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadline-first-20261227)|6|6|6|0|0|
|`fs-v1-ego-ego_7115c084e3af-k2-G`（抜粋）|[first-retry-source](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-field-order-20261226)|44|44|39|0|0|
|`cut-ego-3c98e43f3b38-1-causal`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|27|27|27|0|0|
|`cut-ego-3c98e43f3b38-1-control`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|16|16|16|0|0|
|`cut-ego-548ffd5a1110-1-causal`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|18|18|18|0|0|
|`cut-ego-548ffd5a1110-1-control`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|18|18|18|0|0|
|`cut-ego-5bfeca930b5b-1-causal`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|16|16|16|0|0|
|`cut-ego-5bfeca930b5b-1-control`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|16|16|16|0|0|
|`cut-ego-5bfeca930b5b-2-causal`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|23|23|23|0|0|
|`cut-ego-5bfeca930b5b-2-control`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|24|24|24|0|0|
|`cut-ego-6f90e1a282fc-1-causal`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|20|20|20|0|0|
|`cut-ego-6f90e1a282fc-1-control`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|13|13|13|0|0|
|`cut-ego-7115c084e3af-1-causal`|[016-bin-video](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|7|7|7|0|0|
|`cut-ego-7115c084e3af-1-control`|[016-bin-video](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|6|6|6|0|0|
|`cut-ego-7115c084e3af-3-causal`|[016-bin-video](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|14|14|14|0|0|
|`cut-ego-7115c084e3af-3-control`|[016-bin-video](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|14|14|14|0|0|
|`cut-ego-98db41049fc1-1-causal`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|15|15|15|0|0|
|`cut-ego-98db41049fc1-1-control`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|15|15|15|0|0|
|`cut-ego-98db41049fc1-2-causal`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|25|25|25|0|0|
|`cut-ego-98db41049fc1-2-control`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|25|25|25|0|0|
|`cut-ego-f050810aa8ba-1-causal`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|11|11|11|0|0|
|`cut-ego-f050810aa8ba-1-control`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|9|9|9|0|0|
|`cut-ego-f050810aa8ba-2-causal`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|26|26|26|0|0|
|`cut-ego-f050810aa8ba-2-control`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|26|26|26|0|0|
|`cut-ego-f537360837b8-1-causal`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|24|24|24|0|0|
|`cut-ego-f537360837b8-1-control`|[deadline-cpu-ego](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|24|24|24|0|0|
|`cut-freiburg1-desk-1-control`|[deadline-cpu-first](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadline-first-20261227)|24|24|24|0|0|
|`cut-freiburg3-cabinet-1-causal`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|11|11|11|0|0|
|`cut-freiburg3-cabinet-1-control`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|11|11|11|0|0|
|`cut-freiburg3-cabinet-2-causal`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|18|18|18|0|0|
|`cut-freiburg3-cabinet-2-control`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|18|18|18|0|0|
|`cut-freiburg3-cabinet-3-causal`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|22|22|22|0|0|
|`cut-freiburg3-cabinet-3-control`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|22|22|22|0|0|
|`cut-freiburg3-cabinet-validation-1-causal`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|10|10|10|0|0|
|`cut-freiburg3-cabinet-validation-1-control`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|10|10|10|0|0|
|`cut-freiburg3-cabinet-validation-2-causal`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|15|15|15|0|0|
|`cut-freiburg3-cabinet-validation-2-control`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|14|14|14|0|0|
|`cut-freiburg3-cabinet-validation-3-causal`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|22|22|22|0|0|
|`cut-freiburg3-cabinet-validation-3-control`|[deadline-cpu-tum](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-deadlines-20261227)|22|22|22|0|0|
|`box-v1`|[016-bin-video](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|27|27|27|0|0|
|`causal-v1`|[016-bin-video](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|9|9|9|0|0|
|`ego-v1`|[016-bin-video](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|13|13|13|0|0|
|`prefix-v1`|[016-bin-video](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|9|9|9|0|0|
|`public-rank-v1`|[016-observations](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|82|8|7|1|74|
|`tum-staged-q-v2-search`|[016-tum-encoders](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-tum-stages-20261227)|11|11|11|0|0|

## 検索・画像の別形式の完了記録

個別の実行のほか、検索の後処理や視点の追加なども含みます。表には記録自体に明記された数値を載せました。空欄は対象数を表示していない記録です。同じ画像や同じ検索要求を別の条件で数えた行を合算しないでください。

|実行または処理|完了記録|収録数|配布ZIP|
|---|---|---|---|
|`search-v1`|`complete.json`|16,632 順位列|[016-snapshot-scene-v1](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`household-rank-mix-v1-filters`|`seal.json`||[016-household-lookup](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`household-rank-mix-v1-global`|`seal.json`||[016-household-lookup](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`household-rank-solo-v1-filters`|`seal.json`||[016-household-lookup](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`household-rank-solo-v1-global`|`seal.json`||[016-household-lookup](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`household-search-combined-v1`|`complete.json`||[016-household-lookup](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`household-search-solo-v1`|`complete.json`||[016-household-lookup](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)|
|`overhead-v1`|`complete.json`|18 画像|[016-render-views](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-render-direct-20261226)|
|`canonical`|`complete.json`|144 画像|[016-render-views](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-render-direct-20261226)|
|`render3d-v2`|`complete.json`|144 画像|[render](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|
|`second-pass-v1`|`complete.json`|36 画像|[016-render-views](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-render-direct-20261226)|
|`chunks-v1`|`seal.json`|360 件|[016-retrieval](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|
|`probe-v1`|`complete.json`|648 順位列|[016-retrieval](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|
|`translation-rank-long-v1`|`complete.json`||[016-retrieval](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|
|`translation-rank-v1`|`complete.json`||[016-retrieval](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|
|`video-index-v1`|`complete.json`|3,089 画像|[016-retrieval](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|
|`video-ocr-v1`|`complete.json`|3,089 画像|[016-retrieval](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|
|`video-search-long-v1`|`complete.json`||[016-retrieval](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|
|`video-search-v1`|`complete.json`||[016-retrieval](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)|
