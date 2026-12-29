# 実写の同じコマで比較するQwen・Gemma・DINO

[比較の手順](PAIRS.md) ｜ [コマごとの結果](paired/through-6/frames.tsv) ｜ [停止理由](paired/through-6/summary.tsv) ｜ [グラフの採否](paired/through-6/validity.tsv) ｜ [出力上限を延ばした別実験](../../generation-stops/extensions/README.md)

**同じ1,185枚で物体を残したのはQwenが207枚、Gemmaが640枚でした。関係まで残ったのはQwenが0枚、Gemmaが625枚でした。** 全6収録の1,185枚に対する4,740応答を照合しました。 対象は、開発用映像の各コマを独立した静止画として処理した結果です。正しい物体や収納関係を検出した件数、追跡や所在検索の成績はまだこの表からは分かりません。

## 出力が長引いた主な理由

グラフの打ち切りは2モデルで合計881件です。すべて出力上限の4,096トークンに達し、今回のサーバーで設定した8,192トークンの文脈枠には空きがありました。説明文も含めると、全4,740応答のうち1,634件が出力上限で停止しました。文脈枠が先に尽きた例も、両方に同時に達した例もこの直接生成にはありません。

|直接グラフ|打ち切り／1,185枚|入力＋出力|文脈枠の残り|打ち切り分の処理時間／全体|
|---|---:|---:|---:|---:|
|Qwen|792枚（66.8%）|438＋4,096|3,658|45,334秒／46,127秒（98.3%）|
|Gemma|89枚（7.5%）|268＋4,096|3,828|6,124秒／20,587秒（29.7%）|

- [Qwenの792件](../../generation-stops/README.md#実写1185枚の集計)では、791件で末尾の同じ自己関係が37回、残る1件でIDだけが異なる同じ物体が65回続きました。
- Gemmaの89件では、物体名の中での完全反復が78件、文字情報の中は2件でした。[残る9件](paired/through-6/nonperiodic.tsv)のうち7件は同じ相手と述語で主語のIDが49〜95件続き、1件は一つの物体名に684個の連番、1件は一つの名前に同じ単語が495回ありました。
- 上限の到達は停止箇所です。無限に続くことや、延ばせば正しいグラフになったことを示すものではありません。[同じ画像で反復抑制を変えた予備実験](../../generation-stops/penalty/README.md)では、打ち切りを避けても空のグラフが残る例がありました。[出力上限を延ばした別実験](../../generation-stops/extensions/README.md)では、最後まで書けた例も、反復が続いた例もありました。
- 処理時間は各要求の実測値の合計を秒単位に丸めました。GPUが実際に計算した時間や、一定の方法で確実に短縮できる時間とは異なります。

## 同じ写真で、どちらが物体や関係を返したか

各収録のリンクからHTMLを保存して開きます。画像上で物体を選ぶと位置が対応する枠が分かります。モデルが別々の物体名を与える場合や、片方が空のコマも確認できます。

|収録・画像を保存|枚数|Qwenに物体|Gemmaに物体|両方に物体|どちらにも物体なし|Qwenに関係|Gemmaに関係|どちらにも関係なし|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|[机1](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk.html)|89|1|64|1|25|0|63|26|
|[机2](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk2.html)|94|4|54|1|37|0|51|43|
|[机3](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg2_desk.html)|348|7|207|3|137|0|203|145|
|[オフィス](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg3_long_office_household.html)|368|2|245|2|123|0|244|124|
|[戸棚1](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg3_cabinet.html)|156|97|46|38|51|0|41|115|
|[戸棚2](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg3_cabinet_validation.html)|130|96|24|23|33|0|23|107|

|対象|コマ数|双方に物体|Qwenだけ|Gemmaだけ|どちらもなし|双方に関係|Qwenだけに関係|Gemmaだけに関係|両方とも関係なし|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|全体|1185|68|139|572|406|0|0|625|560|
|追加分|1179|66|138|570|405|0|0|621|558|
|予備と同じ入力|6|2|1|2|1|0|0|4|2|

[集計表](paired/through-6/counts.tsv)の「予備と同じ入力」は本実験でその写真をもう一度処理したときの出力です。予備実験の応答そのものは含みません。予備と同じ入力と追加分の合計が全体です。過去の集計版は足しません。前後の時刻で同じ物体が写ることがあるため、コマ数を独立な物体数とみなしません。

## 収録ごとに異なるグラフの失敗

机の3収録とオフィスの899枚では、Qwenが物体を残せたのは14枚、Gemmaは570枚でした。戸棚の286枚ではQwenが193枚、Gemmaが70枚で、物体が出たコマ数の多いモデルが入れ替わりました。戸棚でグラフが打ち切られたのはQwenが11枚、Gemmaが5枚。Gemmaで最後まで生成しながら形式不合格となったのは211枚でした。関係が残ったのはQwenが0枚、Gemmaが64枚です。

|収録|枚数|Qwen打ち切り|不合格|空|物体あり|Gemma打ち切り|不合格|空|物体あり|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|机1|89|84|0|4|1|5|20|0|64|
|机2|94|90|0|0|4|4|36|0|54|
|机3|348|337|0|4|7|35|106|0|207|
|オフィス|368|270|0|96|2|40|83|0|245|
|戸棚1|156|7|0|52|97|3|107|0|46|
|戸棚2|130|4|0|30|96|2|104|0|24|

同じ行の枚数が各モデルの分母です。各モデルの4列は重なりません。収録により差が大きかったので追加した集計です。場面、見えている物体、画角も変わるため、差の原因を戸棚そのものと断定することはできません。[空欄と不採用関係も含む表](paired/through-6/validity.tsv)では sample が all、clip が各収録名の行を使います。

## 上限による停止と、通常終了後の不合格

上限によるグラフの打ち切りはQwenで792件、Gemmaで89件。通常終了後の不合格はそれぞれ0件と456件でした。

|処理|要求|出力上限|文脈枠|両方|通常終了後の不合格|受理|反復の兆候あり／打ち切り|処理秒|うち打ち切り秒|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Qwen説明|1185|750|0|0|0|435|750 / 750|43203|42419|
|Qwenグラフ|1185|792|0|0|0|393|792 / 792|46127|45334|
|Gemma説明|1185|3|0|0|0|1182|3 / 3|7430|200|
|Gemmaグラフ|1185|89|0|0|456|640|69 / 89|20587|6124|

[全応答のトークン数・時刻・反復の記録](paired/through-6/calls.tsv.gz)では、出力上限は指定した生成数、文脈枠は入力と出力の合計を比較しています。両方は同時に到達した件数で、前の2列に含めません。反復の兆候は[先に決めた条件](PAIRS.md)のうち1つ以上に当たった件数で、停止理由と重なります。0 / 0 は該当する打ち切りがなかったことを示します。処理秒は要求ごとの所要時間の合計で、モデルの準備時間は含みません。

|グラフ|名前が全て空|一部が空|他の不合格|受理した空の出力|物体だけ|関係あり|本文の関係数|自己関係|未登録の端点|その他の不採用|採用関係数|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Qwen|0|0|0|186|207|0|324|324|0|0|0|
|Gemma|400|52|4|0|15|625|5667|2|216|0|5449|

不合格の3列はコマ数です。関係数は受理したグラフだけを対象とし、同じ物体を両端に指定した関係や同じ関係の重複は除きます。[採否を判定した根拠](paired/through-6/graph-checks.tsv.gz)には試行IDがあります。空欄の内訳は最初の20枚を見てから追加した探索的な比較です。

## 同じ写真で異なる箇所を繰り返したとき

[机1の233番で実際の出力を並べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/frame-233.html) ／ [同一コマの打ち切り](paired/through-6/cut-pairs.tsv) ／ [反復の周期](paired/through-6/periods.tsv) ／ [各試行](paired/through-6/period-calls.tsv.gz)

同じコマで両方のグラフが打ち切られたのは61枚、Qwenだけが731枚、Gemmaだけが28枚、どちらも打ち切られなかったのは365枚です。両方が打ち切られたうち、Qwenで同じ関係が末尾に8件以上続き、Gemmaで64文字以内の周期を持つ反復が起きたものは45枚でした。

- 机1の233番では、Qwenの最後の37関係が n96 on n96 でした。Gemmaは異なる関係を5件書いた後、1つ目の物体名に _black を1,935回続けました。両者とも出力4,096で、文脈の空きはQwenで3,658、Gemmaで3,828トークンです。反復が永久に続くことを証明したわけではありません。
- 机1の271番では135文字が89回続き、長さ64文字までの末尾検査では見つかりませんでした。この例を見た後に追加した周期の長さに制限を設けない検査では、Gemmaのグラフの打ち切り89件のうち80件で末尾の反復が見つかりました。従来の文字列検査だけと比べて11件増え、元の複数の検査のどれでも検出できなかったうち11件を拾いました。受理されたグラフへの新たな警報は0件でした。

## 完全な繰り返しで説明できない打ち切り

Gemmaのグラフで打ち切られた89件のうち、末尾の完全反復が物体名の中に収まるものは78件、文字情報の中は2件です。末尾の完全反復がない9件のうち1件では、同じ値の中で数が1ずつ増える列が32個以上続きました。受理された640件にもこのような連番が3件あります。繰り返しの兆候だけで、出力が終わらないかどうかや記述が正しいかどうかは決まりません。

[画像ごとの測定値](paired/through-6/pattern-details.tsv.gz) ／ [終了状態別の集計](paired/through-6/pattern-summary.tsv) ／ [具体例と測り方](PAIRS.md#連番や同じ単語が続く場合)

Gemmaの打ち切り89件のうち4件は、書き終えた物体が既に形式検査に通りません。上限を延ばして同じ文章に続きを足しても、既存の不備は残ります。ほかの85件も、延長だけで直るかは未検証です。[オフィスの6例](PAIRS.md#物体名の空欄が既に確定した打ち切り) ／ [末尾の完全反復がなかった全件](paired/through-6/nonperiodic.tsv)

## 前段の打ち切りはどの再判定に影響するか

TUMの1,185枚から再判定に送れるのは、DINOの枠を使うR3で1,185枚、R4のQwenで393枚、Gemmaで640枚、両方のグラフとDINOを使うR6-withDで145枚です。8方式で計3,983件が入力条件を満たしています。ここでは前段の記録から判定しています。[再判定を実際に行った結果](rechecks/README.md)も併せて確認してください。

|再判定|入力を送れる|うちDINO由来だけ|候補なし|前段の打ち切りだけで除外|前段の不合格だけで除外|両方で除外|
|---|---:|---:|---:|---:|---:|---:|
|DINO → 各モデル|1,185|1,185|0|0|0|0|
|Qwen と DINO → Qwen|393|186|0|792|0|0|
|Gemma と DINO → Gemma|640|0|0|89|456|0|
|両グラフ → 各モデル|145|0|0|584|220|236|
|両グラフと DINO → 各モデル|145|0|0|584|220|236|

各モデルと書いた行は、Qwenに送る場合とGemmaに送る場合のそれぞれの枚数です。必須のグラフが不合格だと、DINOの枠を加える方式でも再判定には進みません。空でも合格したグラフなら、DINOだけが候補を持つ場合に続行できます。

[入力を決める手順](PAIRS.md#上限に達したコマはどの再判定に使えるか) ／ [8方式別の集計](paired/through-6/eligibility.tsv) ／ [コマごとの理由](paired/through-6/routes.tsv.gz) ／ [合成図で実績と照合した結果](paired/diagram-check/eligibility.tsv)

## 枠の位置と物体名の一致

|枠の組|位置が対応するコマ|対応した組|うち名前が一致|
|---|---:|---:|---:|
|QwenとGemma|67|87|22|
|DINOとQwen|206|241|22|
|DINOとGemma|628|2394|829|

DINOは標準の検出結果です。[同じコマでの枠の対応](paired/through-6/matches.tsv.gz)はIoUが0.50以上の一対一の割り当てを使いました。QwenとGemmaの対応枠を両端に持ち、述語と向きが一致した関係は合計0件です。位置や名称が一致していても、正しいと判断するには画像との照合が必要です。

Gemmaが残した6104枠の名称のうち3093枠はDINOに指定した50語に含まれません。IoUが0.50以上の候補のいずれかに名前が一致したのは889枠でした。[名称の集計](G/through-6/names.tsv)と[全候補](G/through-6/candidates.tsv.gz)で確認できます。大文字小文字と前後の空白を除く完全一致で、同義語はまとめません。

## 画像と生の応答

- 机1　[Qwen](Q/freiburg1_desk/tasks.tsv) ／ [Gemma](G/freiburg1_desk/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk.html)
- 机2　[Qwen](Q/freiburg1_desk2/tasks.tsv) ／ [Gemma](G/freiburg1_desk2/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk2.html)
- 机3　[Qwen](Q/freiburg2_desk/tasks.tsv) ／ [Gemma](G/freiburg2_desk/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg2_desk.html)
- オフィス　[Qwen](Q/freiburg3_long_office_household/tasks.tsv) ／ [Gemma](G/freiburg3_long_office_household/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg3_long_office_household.html)
- 戸棚1　[Qwen](Q/freiburg3_cabinet/tasks.tsv) ／ [Gemma](G/freiburg3_cabinet/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg3_cabinet.html)
- 戸棚2　[Qwen](Q/freiburg3_cabinet_validation/tasks.tsv) ／ [Gemma](G/freiburg3_cabinet_validation/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg3_cabinet_validation.html)

[Qwen全収録の本文を比較（HTML）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/through-6/view.html) ／ [Gemmaの収録分の本文を比較（HTML）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/G/through-6/view.html) ／ [Qwenの詳細](Q/README.md)

試行表と同じ場所に responses.jsonl.gz、timing.tsv があります。画像の出典は [TUM RGB-D](https://cvg.cit.tum.de/data/datasets/rgbd-dataset)、J. Sturm, N. Engelhard, F. Endres, W. Burgard, D. Cremers, IROS 2012、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)です。

## 集計を再現する

[追試の手順](../../../DIRECT_REPLIES.md)に従って Python と perception.txt の環境を用意します。次は公開済みの応答と各コマの縮小画像で検算するコマンドです。生成モデルを起動しません。

~~~powershell
python -B -X utf8 reproduce/tum_direct.py G --through 6 --validate
python -B -X utf8 reproduce/tum_pairs.py --through 6
python -B -X utf8 reproduce/tum_graph_audit.py --through 6
python -B -X utf8 reproduce/tum_same_frame.py --through 6
python -B -X utf8 -S reproduce/tum_text_periods.py --through 6
python -B -X utf8 -S reproduce/tum_model_context.py --through 6
python -B -X utf8 -S reproduce/tum_eligibility.py --diagram
python -B -X utf8 -S reproduce/tum_eligibility.py --through 6
python -B -X utf8 -S reproduce/tum_numbered_output.py --through 6
python -B -X utf8 reproduce/tum_names.py G --through 6
python -B -X utf8 reproduce/tum_pair_view.py --through 6
~~~

元の画像を復元したときは tum_pairs.py と tum_pair_view.py に --pixels を指定して、同じ入力から要求や表示画像を照合できます。GPUを使う再推論は repeat_tum_direct.py で別の実行先を指定します。

最終収録の最後の応答は2026年12月29日 13:53 JSTに記録されました。
