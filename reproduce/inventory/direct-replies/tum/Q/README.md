# TUMの机や戸棚で、撮影を増やすとQwenのグラフに物体が残るか

[説明とグラフの本文を比較する（保存用HTML）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/through-6/view.html) ｜ [比較条件](../../PROTOCOL.md) ｜ [追試手順](../../../../DIRECT_REPLIES.md) ｜ [DINO標準と他の設定](../../../k2-detection/README.md) ｜ [カタログ](../../../../../catalog/README.md)

**確定した映像6本の1185枚で、Qwenのグラフに物体が残ったのは207枚、うち予備実験に使った6枚を除くと1179枚中204枚でした。** DINO標準は1185枚に検出枠があります。どちらも物体名や収納先が正しいと判定した数ではありません。

開発用TUMの全6収録1,185枚で、Qwenの説明文と直接生成グラフがそろいました。[出力上限と反復の内訳](../../../generation-stops/README.md#実写1185枚の集計)も参照してください。検出器の出力、Gemmaの直接生成、候補を再判定する方式は異なる処理で、未収録の方式を失敗に数えません。

## 画像で確認する

リンク先のHTMLを保存して開きます。開始時は予備実験でも使ったコマです。時刻順の帯の各コマや物体名のボタンを押すと、同じ画像で両方式を見比べられます。画像はRGBから400×300に縮小しJPEGとして収録しました。

|収録|枚数|グラフの上限到達|同じ本文の最多枚数|Qwenに物体あり|うち追加分|DINOに枠あり|対応した枠の組|うち名前も一致|コマ別|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|[机1を開く](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/compare.html)|89|84|82|1|0|89|6|2|[詳細](freiburg1_desk/compared.tsv)|
|[机2を開く](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/freiburg1_desk2/compare.html)|94|90|85|4|4|94|8|1|[詳細](freiburg1_desk2/compared.tsv)|
|[机3を開く](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/freiburg2_desk/compare.html)|348|337|336|7|7|348|16|11|[詳細](freiburg2_desk/compared.tsv)|
|[オフィスを開く](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/freiburg3_long_office_household/compare.html)|368|270|232|2|2|368|10|7|[詳細](freiburg3_long_office_household/compared.tsv)|
|[戸棚1を開く](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet/compare.html)|156|7|52|97|96|156|99|0|[詳細](freiburg3_cabinet/compared.tsv)|
|[戸棚2を開く](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/compare.html)|130|4|30|96|95|130|102|1|[詳細](freiburg3_cabinet_validation/compared.tsv)|

- **机1の10秒**　Qwenの10枠とDINOの11枠のうち、位置で対応したのは6組です。名称も同じだったのは mouse と cable の2組でした。英字の大小と前後の空白は無視しています。同じ範囲を片方が keyboard、他方が notebook と呼ぶ例もあります。
- **机1の追加88枚**　Qwenは84枚で生成上限、4枚で空のグラフになり、物体ありは0枚です。この88枚でDINO標準には延べ936枠がありました。後の5収録で予備画像を除いた1091枚は、物体あり204枚、上限到達705枚です。
- **同じグラフ本文を返した机1の82枚**　入力PNG、復号したRGBの画素、要求は82種類。いずれの応答も自分自身への関係を132件書き終えて上限に達し、グラフとして物体を採用できませんでした。出力が同じになる原因はこれだけでは特定できません。物品と位置が合った件数を数えるには、同じコマに対する正解の注釈も必要です。

## 机の2収録を合わせると何が分かるか

2本目の94枚では、Qwenが物体を返した4枚はいずれも予備実験に含まれないコマです。4枚で延べ37枠、処理後に残った関係は0件でした。標準のDINOと位置で対応したのは8組、名前も合ったのは1組です。[机2のコマ別](freiburg1_desk2/compared.tsv)で、フレーム35、167、180、187の記録を確認できます。番号は元映像の0始まりのフレーム番号です。

- [2本での本文の一致](through-2/matches.tsv)で最多のグラフ本文は、机1で82枚、机2で85枚に共通します。これら167回の呼び出し時間は[要求別の表](through-2/calls.tsv.gz)で計9,541.48秒、2本のグラフに使った時間10,007.05秒の95.3%でした。この95.3%が短縮できるとは限りません。
- 最初の机を見て決めた8関係の規則では、机2で実際に物体の枠を返した4件中3件にも警報が出ます。既存の規則でこの4件への警報は0件でした。[2本目の追加コマだけ](through-2/prefix.tsv)は `sample=other_new` で見られます。このファイルでは最初の2収録に限定しています。

## 分析の入口

|問い|表|注目する列|
|---|---|---|
|単一の代表画像での結果が他の時点にも通用するか|[枚数と結果](through-6/summary.tsv)|`sample=pilot` と `new` で比較。`closed` は全体。`initial_new` は観察の出発点となった1本目の追加分。2本目以降があれば `other_new` に分離|
|同じ物を写した別画像で、グラフと文章は変わるか|[コマ別](through-6/frames.tsv) ／ [同じ本文を返した例](through-6/matches.tsv)|`caption` と `graph`、`graph_body` を対照。隣接コマでも画素が違う場合があるので、同一個体とは限らない|
|DINOとQwenが同じ位置と名前を出すか|[収録・状態別](through-6/alignment.tsv)|`all` は各収録の全コマ、`new` は追加分。`matched` は対応枠の組数、`named` はそのうち名前が一致。`most_repeated` は収録内で最多の同じグラフ本文を返したコマ|
|説明だけが完成するか|[同じコマの組](through-6/pairs.tsv)|`a=R0-Q` と `b=R1-Q` の比較。説明完了は435枚、そのうち説明だけが完了しグラフに物体がないのは248枚|
|生成上限までに使った時間と誤警報|[警報](through-6/prefix.tsv) ／ [要求別](through-6/calls.tsv.gz) ／ [収録別](through-6/clips.tsv)|実行記録はマイクロ秒、収録別は要求時間の合計秒数と開始・終了UTC。検知された場合に実際に短縮できる時間は未計測|

枠の対応は同一コマで矩形のIoUが0.50以上の組を一対一で選び、組数を最大化してからIoUの合計を最大化しました。予備の1本目を調べた後に加えた探索的な集計です。物体名や信頼度は対応を決める条件に使わず、位置と名称の一致は別々に数えます。`boxes.tsv.gz` の相手IDは同じコマの他方の方式を参照します。片方の検出漏れや重複、誤った場所を両者が同じように検出する可能性があります。

## 警報が出ても停止していない理由

Qwenのグラフの上限到達792件のうち、既存の規則は791件、先頭の8つの自己関係を使う規則は763件を途中で検知しました。物体のあるグラフにも警報が出た件数は、それぞれ0件と14件です。[以前の755枚](../../README.md)と同じ条件です。机1で8関係の規則が物体を失うのは、以前の集計にも登場した同じ10秒のコマです。追加の独立した反例に数えないでください。

[先頭329枚の停止理由](../../../generation-stops/README.md)を元の応答で確認できます。机3の先頭146枚はこの収録別集計と照合済みです。異なる標本として足し合わせないでください。

## 机3で物体が現れた時刻

机3の348枚のうち、Qwenの物体が残った7枚は56.933〜62.000秒の5秒余りに集中しました。すべて10個ずつ、合計70個です。これらのコマでは最初に10件の自己関係を書いてから物体が出ました。物体のあるフレームは1708、1710、1715、1740、1770、1830、1860です。[フレーム別の対応](freiburg2_desk/compared.tsv)で確認できます。6枚でDINO標準と16組の枠が対応し、そのうち11組は名前も一致しました。別々の70個を発見したという意味ではありません。

[後半181枚の再確認](../../../generation-stops/through-3/alerts.tsv)では、自己関係8件の時点で止めると、この7枚すべてを失います。16件まで待つと7枚は残り、打ち切り174件も見つかりました。実験は止めずに完了させ、後から同じ本文の途中までを使って調べた結果です。

## オフィスでの結果

Qwenのグラフ368件中、出力上限270件、文脈枠の上限0件、物体あり2件、空96件。採用できる関係のあるコマは0枚でした。Qwenが返した28枠に対し、DINO標準の検出は5,676枠。位置が重なったのは10組で、うち名前が一致したのは7組です。34.000秒と71.500秒の2枚で物体が残りました。34.000秒の10行は同じ2種類を交互に5回書いたものでした。

[オフィスのコマ別](freiburg3_long_office_household/compared.tsv) ／ [停止理由](../../../generation-stops/through-4/cohorts.tsv) ／ [途中で止めた場合の判定](../../../generation-stops/through-4/alerts.tsv)

## 戸棚1での結果

Qwenのグラフ156件中、出力上限7件、文脈枠の上限0件、物体あり97件、空52件。採用できる関係のあるコマは0枚でした。Qwenが返した99枠に対し、DINO標準の検出は1,208枠。位置が重なったのは99組で、うち名前が一致したのは0組です。物体を返した97枚のうち95枚は1個、2枚は2個でした。元の出力にある95件の関係はすべて自己関係でした。

[戸棚1のコマ別](freiburg3_cabinet/compared.tsv) ／ [停止理由](../../../generation-stops/through-5/cohorts.tsv) ／ [途中で止めた場合の判定](../../../generation-stops/through-5/alerts.tsv)

[戸棚1で先頭のコマを開く](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet/compare.html)と、同じような位置の大きな枠に対して、Qwenは箱を指す box、DINOは複数の名前を付けています。99組の対応のIoUは最小0.940、中央値0.983でした。名称の一致は英字の大小と両端の空白を除く完全一致のみです。Qwenが出した file cabinet と storage container はDINOに渡した[照会語](../../../../../experiments/016/recognition.py)にこの形では含まれません。名称が一致しないことだけで誤検出とは判定できません。

開始・終了UTCと処理秒数については[時刻補正の照合記録](clock-steps.tsv)および[検算方法](../../../../DIRECT_REPLIES.md#tumの開始と終了の時刻が前後したときの検算)を参照してください。

## 戸棚2での結果

Qwenのグラフ130件中、出力上限4件、文脈枠の上限0件、物体あり96件、空30件。採用できる関係のあるコマは0枚でした。Qwenが返した118枠に対し、DINO標準の検出は947枠。位置が重なったのは102組で、うち名前が一致したのは1組です。物体を返した96枚中90枚は1個、4枚は2個、2枚は10個でした。通常終了したグラフの関係108件はすべて自己関係でした。

[戸棚2のコマ別](freiburg3_cabinet_validation/compared.tsv) ／ [停止理由](../../../generation-stops/through-6/cohorts.tsv) ／ [途中で止めた場合の判定](../../../generation-stops/through-6/alerts.tsv)

## 枠が重なるのに名前が違うとき

[収録別の名称対応](through-6/names.tsv) ／ [物体ごとの照会候補](through-6/candidates.tsv.gz) ／ [ラベルの組](through-6/labels.tsv)

Qwenの362枠のうち、206枠の名称はDINOに指定した50語に含まれません。IoUが0.50以上の検出が少なくとも1つあるのは275枠で、候補のいずれかと名称が一致したのは32枠でした。一対一の位置対応に絞ると241組中22組です。IoUが0.90以上でも、該当する215枠中199枠でDINOは複数の名前を付けていました。位置が重なるほど物体名が正しいと考えるのは危険です。

`threshold` は全候補を調べるIoUの下限です。`assigned_at_50` と `assigned_name_at_50` は比較用に置いた一対一の対応で、下限を0.50に固定しています。`any_name` は位置の条件を満たす候補のうち1つでも名前が同じ場合に数えます。語彙の判定では大文字小文字と前後の空白を除き、単数と複数、同義語、別の言い方はまとめません。戸棚2では118枠中92枠の名前が照会語に含まれず、位置が対応した102組のうち名前が一致したのは1組でした。

## 元の記録

- 机1　[`freiburg1_desk`](freiburg1_desk/overview.tsv) ／ [矩形](freiburg1_desk/boxes.tsv.gz) ／ [試行](freiburg1_desk/tasks.tsv) ／ [時刻](freiburg1_desk/timing.tsv) ／ [要求と本文](freiburg1_desk/responses.jsonl.gz)
- 机2　[`freiburg1_desk2`](freiburg1_desk2/overview.tsv) ／ [矩形](freiburg1_desk2/boxes.tsv.gz) ／ [試行](freiburg1_desk2/tasks.tsv) ／ [時刻](freiburg1_desk2/timing.tsv) ／ [要求と本文](freiburg1_desk2/responses.jsonl.gz)
- 机3　[`freiburg2_desk`](freiburg2_desk/overview.tsv) ／ [矩形](freiburg2_desk/boxes.tsv.gz) ／ [試行](freiburg2_desk/tasks.tsv) ／ [時刻](freiburg2_desk/timing.tsv) ／ [要求と本文](freiburg2_desk/responses.jsonl.gz)
- オフィス　[`freiburg3_long_office_household`](freiburg3_long_office_household/overview.tsv) ／ [矩形](freiburg3_long_office_household/boxes.tsv.gz) ／ [試行](freiburg3_long_office_household/tasks.tsv) ／ [時刻](freiburg3_long_office_household/timing.tsv) ／ [要求と本文](freiburg3_long_office_household/responses.jsonl.gz)
- 戸棚1　[`freiburg3_cabinet`](freiburg3_cabinet/overview.tsv) ／ [矩形](freiburg3_cabinet/boxes.tsv.gz) ／ [試行](freiburg3_cabinet/tasks.tsv) ／ [時刻](freiburg3_cabinet/timing.tsv) ／ [要求と本文](freiburg3_cabinet/responses.jsonl.gz)
- 戸棚2　[`freiburg3_cabinet_validation`](freiburg3_cabinet_validation/overview.tsv) ／ [矩形](freiburg3_cabinet_validation/boxes.tsv.gz) ／ [試行](freiburg3_cabinet_validation/tasks.tsv) ／ [時刻](freiburg3_cabinet_validation/timing.tsv) ／ [要求と本文](freiburg3_cabinet_validation/responses.jsonl.gz)

画像の出典は [TUM RGB-D](https://cvg.cit.tum.de/data/datasets/rgbd-dataset)、J. Sturm, N. Engelhard, F. Endres, W. Burgard, D. Cremers, IROS 2012、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)です。[入力動画と照合値](../../../../../experiments/016/tum_sources.json)。
