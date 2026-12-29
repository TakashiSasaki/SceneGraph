# DINOを使うと、直接グラフが打ち切られた写真でも関係を出せるか

**2026-12-30 05:07:07 JST**　Qwen・Gemmaの再判定まで実行した。第473工程に入る前に停止。[最終記録・入力・時間・復元手順](../closed/README.md)も参照。

[再判定の比較方法](../PAIRS.md#再判定で出力が増減したコマの比較) ／ [直接生成の結果](../RESULTS.md) ／ [候補を固定した追試](../../../../DIRECT_REPLIES.md#dinoなどの候補を固定して再判定だけをやり直す)

集計済みの画像はQwenが1185枚、Gemmaが1185枚です。TUMの実写1,185枚のうち、各コマで4方式の処理状況が確定した収録をモデル別に集計しました。予備実験と同じ入力は本実験の中で一度だけ数え、予備実験の応答は加えていません。未処理のコマは失敗に含めません。

R3はDINOの枠、R4は判定するモデルの直接グラフとDINO、R6-noDは両モデルの直接グラフ、R6-withDは両モデルの直接グラフとDINOを使います。必要な直接グラフが打ち切りや不合格だと、その方式は要求を送りません。「物体あり」には「関係あり」も含めます。ここで数えているのは形式検査を通った出力のあるコマで、物体名、収納関係、所在検索の正答率は未評価です。

## 両モデルで再判定した同じ写真

戸棚2までの1185枚のうち、各方式で両方に要求を送れた画像に絞った内訳です。方式ごとに対象の写真と候補が変わります。[全コマとの比較](G/through-6/models.tsv)も参照してください。

|方式|両方送信|両方に関係|Qwenのみに関係|Gemmaのみに関係|どちらもなし|
|---|---:|---:|---:|---:|---:|
|R3|1185|905|72|152|56|
|R4|145|104|2|36|3|
|R6-noD|145|128|3|8|6|
|R6-withD|145|118|2|22|3|

## Gemmaの再判定　戸棚2までの1,185枚

**Gemmaで直接生成が打ち切られたのは89枚。DINOの枠だけを候補として使うR3は、このうち89枚を再判定し、物体を残せたのは88枚、関係を残せたのは87枚。** 直接生成が形式不合格だった456枚についても、R3は456枚を再判定し、物体を残せたのは424枚、関係を残せたのは364枚。

Gemmaの再判定4方式、計4,740件のうち実送信は2,115件。打ち切りは1件で、出力上限のみ1件、文脈枠のみ0件、両方0件。前段失敗で送れなかったのは2,625件、候補がなかったのは0件です。

|方式|全コマ|前段失敗|候補なし|送信|打ち切り|不合格|空|物体あり|関係あり|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|[R3-G](G/through-6/summary.tsv)|1185|0|0|1185|0|48|4|1133|1057|
|[R4-G](G/through-6/summary.tsv)|1185|545|0|640|1|12|1|626|619|
|[R6-noD-G](G/through-6/summary.tsv)|1185|1040|0|145|0|0|0|145|136|
|[R6-withD-G](G/through-6/summary.tsv)|1185|1040|0|145|0|0|0|145|140|

直接生成で関係を残したコマと、各方式で関係を残したコマを照合しました。両方で関係ありのコマでも、同じ関係を表すとは限りません。

|方式|両方に関係|再判定のみ|直接生成のみ|うち再判定に未送信|どちらもなし|
|---|---:|---:|---:|---:|---:|
|R3-G|593|464|32|0|96|
|R4-G|606|13|19|0|547|
|R6-noD-G|134|2|491|484|558|
|R6-withD-G|137|3|488|484|557|

GemmaでR3とR4の双方に送信した640枚のうち、関係を残したのはR3で606枚、R4で619枚。送信内容が同一の組はなく、同一要求での本文一致率は計算できません。同じコマでも送る候補が異なる場合があります。

|方式の組|両方送信|左に関係|右に関係|要求が同一|うち本文も同一|
|---|---:|---:|---:|---:|---:|
|R3-G と R4-G|640|606|619|0|0|
|R6-noD-G と R6-withD-G|145|136|140|0|0|

[直接生成との比較、停止区分と費やした秒数](G/through-6/changes.tsv) ／ [条件間で同じコマに絞った集計](G/through-6/paired.tsv) ／ [受理数、関係数、最大トークン数](G/through-6/summary.tsv)

### Gemmaで同じ関係の組が繰り返された件数

打ち切り1件では、単一の関係でも複数の関係の組でも8周の反復は検出されませんでした。受理した2,054件では3周以上の反復が1件あり、8周に達したものはありません。実際の生成は途中で止めていません。

|収録|打ち切り|1件の8回連続|組も含む8周|通常終了して受理|受理しても3周|受理しても8周|
|---|---:|---:|---:|---:|---:|---:|
|机|1|0|0|861|0|0|
|オフィス|0|0|0|745|1|0|
|戸棚|0|0|0|448|0|0|

[方式別と不合格の結果](G/through-6/edge-cycles.tsv) ／ [場面別](G/through-6/edge-scenes.tsv) ／ [応答別の検出位置](G/through-6/edge-prefixes.tsv.gz) ／ [4例と検出方法](../PAIRS.md#一つの関係が続く場合と複数の関係を巡回する場合)

## Qwenの再判定　戸棚2までの1,185枚

**Qwenで直接生成が打ち切られたのは792枚。DINOの枠だけを候補として使うR3は、このうち792枚を再判定し、物体を残せたのは780枚、関係を残せたのは716枚。**

Qwenの再判定4方式、計4,740件のうち実送信は1,868件。打ち切りは4件で、出力上限のみ4件、文脈枠のみ0件、両方0件。前段失敗で送れなかったのは2,872件、候補がなかったのは0件です。

|方式|全コマ|前段失敗|候補なし|送信|打ち切り|不合格|空|物体あり|関係あり|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|[R3-Q](Q/through-6/summary.tsv)|1185|0|0|1185|4|0|98|1083|977|
|[R4-Q](Q/through-6/summary.tsv)|1185|792|0|393|0|0|95|298|226|
|[R6-noD-Q](Q/through-6/summary.tsv)|1185|1040|0|145|0|0|0|145|131|
|[R6-withD-Q](Q/through-6/summary.tsv)|1185|1040|0|145|0|0|6|139|120|

直接生成で関係を残したコマと、各方式で関係を残したコマを照合しました。両方で関係ありのコマでも、同じ関係を表すとは限りません。

|方式|両方に関係|再判定のみ|直接生成のみ|うち再判定に未送信|どちらもなし|
|---|---:|---:|---:|---:|---:|
|R3-Q|0|977|0|0|208|
|R4-Q|0|226|0|0|959|
|R6-noD-Q|0|131|0|0|1054|
|R6-withD-Q|0|120|0|0|1065|

QwenでR3とR4の双方に送信した393枚のうち、関係を残したのはR3で261枚、R4で226枚。送信内容が同じ186件で、本文も一致したのは186件。同じコマでも送る候補が異なる場合があります。

|方式の組|両方送信|左に関係|右に関係|要求が同一|うち本文も同一|
|---|---:|---:|---:|---:|---:|
|R3-Q と R4-Q|393|261|226|186|186|
|R6-noD-Q と R6-withD-Q|145|131|120|0|0|

[直接生成との比較、停止区分と費やした秒数](Q/through-6/changes.tsv) ／ [条件間で同じコマに絞った集計](Q/through-6/paired.tsv) ／ [受理数、関係数、最大トークン数](Q/through-6/summary.tsv)

### Qwenで同じ関係の組が繰り返された件数

打ち切り4件のうち、同一関係の8回連続で2件、複数の関係を単位とした繰り返しも含めると4件で8周を検出。受理した1864件では3周を1件、8周を0件で検出しました。実際の生成は途中で止めていません。

|収録|打ち切り|1件の8回連続|組も含む8周|通常終了して受理|受理しても3周|受理しても8周|
|---|---:|---:|---:|---:|---:|---:|
|机|4|2|4|567|1|0|
|オフィス|0|0|0|606|0|0|
|戸棚|0|0|0|691|0|0|

[方式別と不合格の結果](Q/through-6/edge-cycles.tsv) ／ [場面別](Q/through-6/edge-scenes.tsv) ／ [応答別の検出位置](Q/through-6/edge-prefixes.tsv.gz) ／ [4例と検出方法](../PAIRS.md#一つの関係が続く場合と複数の関係を巡回する場合)

## 再判定でも同じ関係が続いた例

机1の493番はQwen単体で n96 on n96 が続いたコマです。DINOの13候補から再判定すると、主語と目的語は別になりましたが、今度は n12 on n13 が末尾に120件連続しました。入力1,602、出力4,096トークンで止まり、文脈枠には2,494トークン残っています。自己関係だけを禁止しても、この種類の反復は見逃します。

[直接生成](../Q/freiburg1_desk/responses.jsonl.gz) の R1-Q/freiburg1_desk_00000493 と [再判定](Q/freiburg1_desk/responses.jsonl.gz) の R3-Q/freiburg1_desk_00000493 を比較できます。[試行表](Q/freiburg1_desk/outcomes.tsv.gz) の edge_run は末尾に連続した同じ関係の数です。

## 収録ごとの根拠

各欄に処理記録、応答、停止理由と採否があります。送信のなかったコマは処理記録と結果の表で確認できます。

|収録|Qwen|Gemma|
|---|---:|---:|
|机1|[処理](Q/freiburg1_desk/tasks.tsv) ／ [応答](Q/freiburg1_desk/responses.jsonl.gz) ／ [結果](Q/freiburg1_desk/outcomes.tsv.gz)|[処理](G/freiburg1_desk/tasks.tsv) ／ [応答](G/freiburg1_desk/responses.jsonl.gz) ／ [結果](G/freiburg1_desk/outcomes.tsv.gz)|
|机2|[処理](Q/freiburg1_desk2/tasks.tsv) ／ [応答](Q/freiburg1_desk2/responses.jsonl.gz) ／ [結果](Q/freiburg1_desk2/outcomes.tsv.gz)|[処理](G/freiburg1_desk2/tasks.tsv) ／ [応答](G/freiburg1_desk2/responses.jsonl.gz) ／ [結果](G/freiburg1_desk2/outcomes.tsv.gz)|
|机3|[処理](Q/freiburg2_desk/tasks.tsv) ／ [応答](Q/freiburg2_desk/responses.jsonl.gz) ／ [結果](Q/freiburg2_desk/outcomes.tsv.gz)|[処理](G/freiburg2_desk/tasks.tsv) ／ [応答](G/freiburg2_desk/responses.jsonl.gz) ／ [結果](G/freiburg2_desk/outcomes.tsv.gz)|
|オフィス|[処理](Q/freiburg3_long_office_household/tasks.tsv) ／ [応答](Q/freiburg3_long_office_household/responses.jsonl.gz) ／ [結果](Q/freiburg3_long_office_household/outcomes.tsv.gz)|[処理](G/freiburg3_long_office_household/tasks.tsv) ／ [応答](G/freiburg3_long_office_household/responses.jsonl.gz) ／ [結果](G/freiburg3_long_office_household/outcomes.tsv.gz)|
|戸棚1|[処理](Q/freiburg3_cabinet/tasks.tsv) ／ [応答](Q/freiburg3_cabinet/responses.jsonl.gz) ／ [結果](Q/freiburg3_cabinet/outcomes.tsv.gz)|[処理](G/freiburg3_cabinet/tasks.tsv) ／ [応答](G/freiburg3_cabinet/responses.jsonl.gz) ／ [結果](G/freiburg3_cabinet/outcomes.tsv.gz)|
|戸棚2|[処理](Q/freiburg3_cabinet_validation/tasks.tsv) ／ [応答](Q/freiburg3_cabinet_validation/responses.jsonl.gz) ／ [結果](Q/freiburg3_cabinet_validation/outcomes.tsv.gz)|[処理](G/freiburg3_cabinet_validation/tasks.tsv) ／ [応答](G/freiburg3_cabinet_validation/responses.jsonl.gz) ／ [結果](G/freiburg3_cabinet_validation/outcomes.tsv.gz)|

## 集計を照合する

リポジトリ直下で実行します。Pythonの標準ライブラリだけで、元の推論を起動せずに照合できます。

~~~powershell
1..6 | ForEach-Object { python -B -X utf8 -S reproduce/tum_recheck.py --model Q --sequence $_ }
python -B -X utf8 -S reproduce/tum_recheck_overview.py --model Q --through 6
1..6 | ForEach-Object { python -B -X utf8 -S reproduce/tum_recheck.py --model G --sequence $_ }
python -B -X utf8 -S reproduce/tum_recheck_overview.py --model G --through 6
python -B -X utf8 -S reproduce/tum_edge_cycles.py --model Q --through 6
python -B -X utf8 -S reproduce/tum_edge_cycles.py --model G --through 6
~~~

さらに候補の統合、画像を含む要求全体、独立した推論まで照合する場合は[再判定の追試手順](../../../../DIRECT_REPLIES.md#dinoなどの候補を固定して再判定だけをやり直す)を使います。公開された応答からの再集計と、GPUで生成し直す作業は区別します。
