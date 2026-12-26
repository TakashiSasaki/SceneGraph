# 016　机、戸棚、オフィスの6枚で物品の記録と検索を追試する

[結果・比較の読み方](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-tum-stages-20261227/reproduce/inventory/tum-stages/README.md) ｜ [入力・応答の復元手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-tum-stages-20261227/reproduce/STAGES.md) ｜ [原画像で比較するHTMLを保存](https://github.com/TakashiSasaki/SceneGraph/raw/evidence-tum-stages-20261227/reproduce/inventory/tum-stages/view.html) ｜ [照合値](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-tum-stages-20261227/reproduce/assets.json)

6収録から各1枚を選び、Qwen と Gemma が物品を列挙した結果、Grounding DINO で探し直した枠、関係確認や再確認の前後を分けて保存しました。60問の日本語で候補の順位を比較できます。候補が出たことだけでは物品の同一性も所在の正しさも判断できません。

|ZIP名|内容|バイト|
|---|---|---:|
|tum-staged-Q-v2|Qwen側829処理、36出力。要求、応答、切り出しと検出配列を含む|18,971,178|
|tum-staged-G-v2|Gemma側1,259処理、36出力。同じ6枚での処理|28,585,400|
|016-tum-encoders|CPUで計算した検索用ベクトルの記録、Qwen側11処理とGemma側166処理|5,197,380|
|016-tum-service-logs|停止済みのモデルサーバー4回分のログ|201,884|
|dispatch-399-442|起動順で399〜442番目までの完了44件のイベントとログ|37,495|

この版では5 ZIP、計52,993,337バイトを追加しました。最初の3 ZIPの復元グループは `tum-stages` です。元画像と対照を含む `016-observations`、`016-requery-media` を合わせた検算には、5 ZIP、計200,514,012バイトを使います。停止ログを含む全7 ZIPは200,753,391バイトです。再集計にはモデルの重みやGPUは不要です。

画像は [TUM RGB-D Dataset](https://cvg.cit.tum.de/data/datasets/rgbd-dataset) から抽出し、比較画面では予測枠を重ねました。[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) ・ [収録別の出典と照合値](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-tum-stages-20261227/experiments/016/tum_sources.json)。J. Sturm, N. Engelhard, F. Endres, W. Burgard, D. Cremers, *A Benchmark for the Evaluation of RGB-D SLAM Systems*, IROS 2012.
