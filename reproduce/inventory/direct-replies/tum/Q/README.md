# TUMの机や戸棚で、撮影を増やすとQwenのグラフに物体が残るか

[説明とグラフの本文を比較する（保存用HTML）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/through-1/view.html) ｜ [比較条件](../../PROTOCOL.md) ｜ [追試手順](../../../../DIRECT_REPLIES.md) ｜ [DINO標準と他の設定](../../../k2-detection/README.md) ｜ [カタログ](../../../../../catalog/README.md)

**確定した机の映像1本の89枚で、Qwenのグラフに物体が残ったのは1枚、うち予備実験に使った1枚を除くと88枚中0枚でした。** DINO標準は89枚に検出枠があります。どちらも物体名や収納先が正しいと判定した数ではありません。

公開範囲は開発用のTUM全6収録1,185枚のうち、Qwenの説明文と直接生成グラフが両方確定した収録です。全体の残り1096枚はこの版の集計対象外です。検出器の出力、Gemmaの直接生成、候補を再判定する方式は異なる処理で、未収録の方式を失敗に数えません。

## 画像で確認する

リンク先のHTMLを保存して開きます。開始時は予備実験でも使ったコマです。時刻順の帯の各コマや物体名のボタンを押すと、同じ画像で両方式を見比べられます。画像はRGBから400×300に縮小しJPEGとして収録しました。

|収録|枚数|グラフの上限到達|同じ本文の最多枚数|Qwenに物体あり|うち追加分|DINOに枠あり|対応した枠の組|うち名前も一致|コマ別|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|[机1を開く](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/compare.html)|89|84|82|1|0|89|6|2|[詳細](freiburg1_desk/compared.tsv)|

- **机1の10秒**　Qwenの10枠とDINOの11枠のうち、位置で対応したのは6組です。名称も同じだったのは mouse と cable の2組でした。英字の大小と前後の空白は無視しています。同じ範囲を片方が keyboard、他方が notebook と呼ぶ例もあります。
- **机1の追加88枚**　Qwenは84枚で生成上限、4枚で空のグラフになり、物体ありは0枚です。この88枚でDINO標準には延べ936枠がありました。他の収録はまだこの集計に含めていません。
- **同じグラフ本文を返した机1の82枚**　入力PNG、復号したRGBの画素、要求は82種類。いずれの応答も自分自身への関係を132件書き終えて上限に達し、グラフとして物体を採用できませんでした。出力が同じになる原因はこれだけでは特定できません。物品と位置が合った件数を数えるには、同じコマに対する正解の注釈も必要です。

## 分析の入口

|問い|表|注目する列|
|---|---|---|
|単一の代表画像での結果が他の時点にも通用するか|[枚数と結果](through-1/summary.tsv)|`sample=pilot` と `new` で比較。`closed` は全体。`initial_new` は観察の出発点となった1本目の追加分。2本目以降があれば `other_new` に分離|
|同じ物を写した別画像で、グラフと文章は変わるか|[コマ別](through-1/frames.tsv) ／ [同じ本文を返した例](through-1/matches.tsv)|`caption` と `graph`、`graph_body` を対照。隣接コマでも画素が違う場合があるので、同一個体とは限らない|
|DINOとQwenが同じ位置と名前を出すか|[収録・状態別](through-1/alignment.tsv)|`all` は各収録の全コマ、`new` は追加分。`matched` は対応枠の組数、`named` はそのうち名前が一致。`most_repeated` は収録内で最多の同じグラフ本文を返したコマ|
|説明だけが完成するか|[同じコマの組](through-1/pairs.tsv)|`a=R0-Q` と `b=R1-Q` の比較。説明完了は33枚、そのうち説明だけが完了しグラフに物体がないのは32枚|
|生成上限までに使った時間と誤警報|[警報](through-1/prefix.tsv) ／ [要求別](through-1/calls.tsv.gz) ／ [収録別](through-1/clips.tsv)|実行記録はマイクロ秒、収録別は要求時間の合計秒数と開始・終了UTC。検知された場合に実際に短縮できる時間は未計測|

枠の対応は同一コマで矩形のIoUが0.50以上の組を一対一で選び、組数を最大化してからIoUの合計を最大化しました。予備の1本目を調べた後に加えた探索的な集計です。物体名や信頼度は対応を決める条件に使わず、位置と名称の一致は別々に数えます。`boxes.tsv.gz` の相手IDは同じコマの他方の方式を参照します。片方の検出漏れや重複、誤った場所を両者が同じように検出する可能性があります。

## 警報が出ても停止していない理由

Qwenのグラフの上限到達84件のうち、既存の規則は84件、先頭の8つの自己関係を使う規則は83件を途中で検知しました。物体のあるグラフにも警報が出た件数は、それぞれ0件と1件です。[以前の755枚](../../README.md)と同じ条件です。机1で8関係の規則が物体を失うのは、以前の集計にも登場した同じ10秒のコマです。追加の独立した反例に数えないでください。

## 元の記録

- 机1　[`freiburg1_desk`](freiburg1_desk/overview.tsv) ／ [矩形](freiburg1_desk/boxes.tsv.gz) ／ [試行](freiburg1_desk/tasks.tsv) ／ [時刻](freiburg1_desk/timing.tsv) ／ [要求と本文](freiburg1_desk/responses.jsonl.gz)

画像の出典は [TUM RGB-D](https://cvg.cit.tum.de/data/datasets/rgbd-dataset)、J. Sturm, N. Engelhard, F. Endres, W. Burgard, D. Cremers, IROS 2012、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)です。[入力動画と照合値](../../../../../experiments/016/tum_sources.json)。
