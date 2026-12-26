# 016の途中の記録と出力の照合

[追試の方法](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-checkpoints-20261227/reproduce/inventory/checkpoints/README.md) ｜ [8実行の台帳](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-checkpoints-20261227/reproduce/inventory/checkpoints/runs.tsv) ｜ [配布物の照合値](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-checkpoints-20261227/reproduce/assets.json)

実験016の8実行を別ディレクトリに固定しました。台本に沿った検索の動作確認、合成画像のDINO出力、実写の初回認識、最初の1コマの段階処理、準備のみの旧設定を区別できます。

|ZIP名|内容|
|---|---|
|016-script|用意した観測を使った検索と採点。36処理|
|016-demo-inputs|合成の元画像288枚と評価用ファイル5件|
|016-synth-dino|検出器の保存配列1,440件と4条件の出力1,152件|
|016-ego-base|動画から選んだ2組の8コマの初回認識。128出力|
|016-frame-first|同じ先頭コマでQwenとGemmaが行った60処理。4出力|
|016-render-plan|旧版の登録だけ。2設定、計72件は未出力|
|016-checkpoint-logs|停止済みのサーバー6回分のログ|

7 ZIPで155,224,977バイトです。ログを除く6 ZIPは `checkpoints` で取得できます。すべての画素と先頭フレームの再現には以前の配布物 `finder-evidence`、`render`、`016-requery-media` も使います。[EgoVizの出典と利用条件](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-checkpoints-20261227/reproduce/releases/evidence-requery-20261226.md)を確認してください。

同じ登録の途中と終了後は別の収録時点です。未出力・不完全・正常出力を区別し、過去の配布版と重ねて集計しないでください。
