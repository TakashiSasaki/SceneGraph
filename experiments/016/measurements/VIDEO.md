# 11本のどの場面を見直せばよいか

[質問別の検索と再生](../.local/video-view-v1/index.html) ｜ [元の公開動画と利用条件](../independent_media/README.md) ｜ [36枚に絞った先行試験](PROBES.md)

1秒ごとに原映像からその時刻以降で最初のコマを抜いた。11本の86,237コマから3,089枚。画像選択には質問も照合用のコマも使わない。画像の特徴は SigLIP で計算し、各質問の検索文との類似度で並べた。Qwen と Gemma に渡したのは質問文だけ。どちらも検索文の作成用で、この試験でモデルが映像中の物体や収納経路を認識したとはいえない。

AIが1問につき1つ指定した照合時刻と完全に同じコマが候補にあったのは11/36問、0.5秒以内なら36/36問。指定時刻と離れていても同じ物が写る場合がある。以下は参照との時刻差で、可視期間や正答率は未審査。検索結果を見た36問と11本は以降の調整に対する未使用試験とは数えない。

## 結果

[512トークンで検索文を生成](video-search-long-v1.json)。全列とも36問を分母とし、順位なしも残した。「動画」は1位の動画が一致した件数。右の3列は正しい動画で指定時刻との差が1秒以内となるコマが指定の順位までにあった件数。

|表現|検索文|検索文欠落|動画|1位|3位以内|10位以内|
|---|---|---:|---:|---:|---:|---:|
|原文|日本語そのまま|0|17|0|3|4|
|原文|固定英訳|0|27|1|7|14|
|原文|Qwenで英訳|2|20|1|3|10|
|原文|Gemmaで英訳|3|22|2|4|11|
|原文|Qwenで短く特徴を記述|0|23|2|6|16|
|原文|Gemmaで短く特徴を記述|0|22|1|7|13|
|別表現|日本語そのまま|0|11|0|1|5|
|別表現|固定英訳|0|26|0|3|11|
|別表現|Qwenで英訳|1|18|0|3|11|
|別表現|Gemmaで英訳|3|18|1|2|8|
|別表現|Qwenで短く特徴を記述|0|20|0|3|10|
|別表現|Gemmaで短く特徴を記述|0|23|3|4|12|

- 原文の動画1位で日本語から固定英訳へ変えると、14問はどちらも一致、13問が改善、3問が悪化、6問は両方不一致。9グループを単位に10,000回復元抽出した差の参考95%区間は0〜47.2ポイント。英訳で必ず改善するとは判断できない。
- 同一動画の上位候補から前後3秒の重複を除くと、原文の上位3件に1秒以内の証拠がある件数は、固定英訳で7→5、Qwenの短い記述で6→5。別表現の同じ2方式は3→2、3→1。重複を省くと確認できる時間帯は増えるが、隣のコマを飛ばす損失がある。
- 取り出す時刻に前後3秒の許容幅を与えると、原文の上位3件に対する一致数は固定英訳11、Qwenの短い記述13。3秒範囲の候補を除く処理と、3秒以内を一致とする採点は分ける。
- [128トークン](video-search-v1.json)から512に広げたとき、Gemmaでの英訳は原文で動画1位16→22、1秒以内の3位以内2→4。Gemmaの短い記述は動画1位18→22、1秒以内の3位以内7→7。固定英訳と両Qwen方式の集計は変化なし。

## 再現

作業位置は C:\SceneGraph。原本、モデル、翻訳と画像のベクトルはローカル。動画のSHA、画素、PTS、符号化器、質問順、順位、照合時刻を突合する。新規生成の rank は実行先を未使用の名前にする。既存結果の再計算には score を使う。

~~~powershell
.local/sgg-env/Scripts/python.exe -B experiments/016/probe_video_index.py video-index-v1
.local/sgg-env/Scripts/python.exe -B experiments/016/probe_video_rank.py score video-search-v1
.local/sgg-env/Scripts/python.exe -B experiments/016/probe_video_rank.py score video-search-long-v1 --translations translation-rank-long-v1
.local/sgg-env/Scripts/python.exe -B experiments/016/video_thumbs.py
.local/sgg-env/Scripts/python.exe -B experiments/016/video_view.py video-search-long-v1 experiments/016/.local/video-view-v1
~~~

原映像から全3,089枚を再復号し、抽出コマの時刻とRGBを照合した。表示用に書き出した72文×6条件について、上位・重複除去・時刻差を再計算し、保存された各行と突合した。JavaScriptの構文検査済み。ブラウザーによるこのページの再生確認はローカルファイルの閲覧制限で未実施。

## 上位1件の画像点検

以下は元映像から再抽出した表示画像に対するAIの観察。独立採点には加えない。

|原文をQwenで短く記述|上位1件|読み取れること|
|---|---|---|
|質問02「白い箱に『PiPO』と印刷されている箇所」|[35.000秒](../independent_media/probe_eval/runs/video-index-v1/thumbnails/1188.jpg)|[照合用の69秒](../independent_media/probe_eval/runs/video-index-v1/thumbnails/1222.jpg)から34秒離れても、上部にロゴが読める。単一点だけでは、ほかの有用な候補が不一致になる。|
|質問01「薄い色の布の上で、黒い外装の端を両手で押さえている場面」|[別動画の69.016秒](../independent_media/probe_eval/runs/video-index-v1/thumbnails/1030.jpg)|手と黒い箱はあるが下は木の机。見えている物と周囲の関係を確かめる必要がある。|
|質問16「指先につまんで手前に見せている小さな白い帯」|[81.000秒](../independent_media/probe_eval/runs/video-index-v1/thumbnails/2126.jpg)|照合用の81.600秒と近く、指と白い帯が見える。この後の保管場所はこのコマでは分からない。|
|質問26「トレーの上の一部だけ見えるディスク」|[58.025秒](../independent_media/probe_eval/runs/video-index-v1/thumbnails/3060.jpg)|57.324秒から0.701秒差で時刻条件は通るが、トレーがすでに前へ出て盤面の広い範囲が見える。時刻一致から動作状態の一致を保証できない。|

別表現をGemmaで短く記述した際は、[V](../independent_media/probe_eval/runs/video-index-v1/thumbnails/573.jpg)と[III](../independent_media/probe_eval/runs/video-index-v1/thumbnails/579.jpg)の書棚の画像が1位かつ照合時刻から1秒以内だった。同じ画面にはほかの巻も存在する。画像を当てても文字を読み分けた保証がないため、位置を与えた読取りと、位置を与えない探索を分ける。
