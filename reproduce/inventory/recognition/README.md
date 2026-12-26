# 形式を通過したグラフと、物が記録されたグラフ

2026年12月26日 JST ｜ [入力と条件の違い](../WORKLOAD.md) ｜ [36枚の検索計画](../../../experiments/016/independent_media/scene_probe/README.md) ｜ [認識コード](../../../experiments/016/recognition.py)

**実写36枚では、Qwenは36件とも形式を通過したが、物体が1件以上あるのは4枚。Gemmaは形式を通過した17枚のうち16枚に物体があった。** 物体名・位置・関係の正しさは別の評価を要する。候補が多い方式が正確だとは判断できない。

## 単体の直接生成 R1

[各入力の明細](box-scene/tasks.tsv) ｜ [条件別集計](box-scene/summary.tsv) ｜ [起動時間](box-scene/servers.tsv) ｜ [要求と生応答](box-scene/responses.jsonl.gz)

|入力|判定器|全件|有効で物体あり|有効で空|不正|上限で終了|物体の延べ数|採用した辺の延べ数|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|公開動画11本から36枚|Qwen|36|4|32|0|0|12|7|
|同上|Gemma|36|16|1|15|4|69|54|
|箱の動画1本から8枚|Qwen|8|1|4|0|3|2|0|
|同上|Gemma|8|2|0|6|0|14|11|

左から「物体あり」「空」「不正」「上限」の4列で全件を分ける。物体と辺の延べ数は有効な出力だけを数える。同一物品の重複や映り込みも含み得る。無効な参照、自己参照、重複等で除いた辺は `issues` に別計上した。

- 36枚で双方が有効な物体を1件以上返したのは同じ1枚。Qwenだけ3枚、Gemmaだけ15枚、どちらからも得られないものが17枚。2方式が同じ物を発見したかは未判定。後続の併用で両方の有効な結果が必要な場合、前段の失敗と有効な空出力を分けて追跡する。
- Gemmaの不正15件では全件に空の物品名があり、うち11件は全物品名が空だった。箱8枚の不正6件はすべて全物品名が空。いずれも重複した物体IDは0件。物品名の欠落したノードを削除して採点し直す操作はしていない。
- 箱のQwenでは、上限で終わった3件がすべて4,096トークンに到達した。各応答で、切れる前に読めた132個の関係のうち37個が同じ自己参照だった。ここで数えたものは失敗の診断用で、有効な辺には含めない。

## 単体の説明文 R0 と時間

|入力|モデル|正常に終了|上限で終了|上限終了の合計秒|そのうち1応答で同じ連続4語が出た最大回数|
|---|---|---:|---:|---:|---:|
|実写36枚|Qwen|25|11|632.89|2,032|
|実写36枚|Gemma|36|0|0|該当なし|
|箱8枚|Qwen|2|6|378.73|488|
|箱8枚|Gemma|8|0|0|該当なし|

説明文は大小文字をそろえ、Pythonの `\w+` が拾う単語を4個ずつ1語刻みで数えた。重なりを許す。関係は閉じた平坦なJSONオブジェクトで主語・述語・目的語が揃ったものを数えた。反復の程度を比べる記述統計であり、これだけでは発生原因を確定できない。

サーバーの起動から準備完了までの合計は実写36枚で22.30秒、箱8枚で14.91秒。起動したサーバーごとに1回だけ数えた。箱で上限に達したQwenの9件には約570.74秒を使った。ここに含めるのは台帳の採用試行の処理時間で、全キューの経過時間にはディスクの読み書き、準備、モデル確認、後処理も加わる。

## 再現

[軽量取得の手順1](../../MINIMAL.md)の後、集計を確認するだけなら標準ライブラリで実行できる。

~~~powershell
$d = 'reproduce/inventory/recognition/box-scene'
py -3.12 -B -X utf8 -S reproduce/diagnose_recognition.py --table-only --report $d
py -3.12 -B -X utf8 -S reproduce/test_diagnose_recognition.py
~~~

176応答を読み直して、応答のSHA-256、登録要求、上限で切れたか、空の物体名、採用する物体と関係、反復回数を照合するには、[動画の検算環境](../../PERCEPTION.md)を用意して実行する。モデル本体、GPU、元動画、追加の配布ZIPは不要。処理秒数の再集計には保存値を使う。

~~~powershell
Get-Content -Encoding ascii reproduce/sparse-perception.txt | git sparse-checkout add --stdin
$p = '.venv/Scripts/python.exe'
& $p -B -X utf8 reproduce/replay_recognition.py $d
& $p -B -X utf8 reproduce/test_replay_recognition.py
~~~

元の台帳と入力画像が揃う環境では、次の検査で送信した画像と要求全体も組み直せる。公開用の小さい応答ファイルには元の画像や全実行台帳は含めない。集計生成時に[実写11本の対象画像](../../../experiments/016/independent_media/README.md)と[箱の動画からの入力](../../../experiments/016/frame_one/README.md)についてこの検査を実施した。

~~~powershell
& $p -B -X utf8 -S reproduce/diagnose_recognition.py box-anchor-v1 scene-v1 --scope base --pixels --report $d
~~~

保存対象は指定した範囲で確定済みの試行。実行中の照会には `--report` を付けず、未着手と実行中をまとめて `pending` に残す。後続の併用では候補なし、再利用、前段の失敗などもモデルの生応答と別に数える。

## 併用を始める前の所要時間の見積もり

2026年12月26日14時21分 JST に予測を保存。**1枚につき8条件を登録しても、8回ともモデルを呼ぶとは限らない。** R3 は DINO、R4 は同じモデルの R1 と DINO、R6 は両モデルの R1 を要求し、withD では DINO も使う。どれかが失敗したら前段欠損。すべて有効で全親の物品数がゼロなら候補なし。1件でもあれば、併合の先頭は必ず残る。応答が空になるかどうかは別の問題として残る。

|対象と事前の予測|登録|前段欠損|候補なし|Qwenの呼び出し対象|Gemmaの呼び出し対象|応答待ちの試算|
|---|---:|---:|---:|---:|---:|---:|
|[実写36枚](estimates/scene-v1/calls.tsv)|288|95|5|103|85|45.8分|
|[家庭用品24枚](estimates/household-common-v1/calls.tsv)|192|95|0|48|49|24.0分|

- 所要時間には[既存4実行の試行記録](reference/tasks.tsv)から、実写 TUM 6枚、3Dの6枚、本8枚、棚6枚の R3・R4・R6 系の実測を利用。計208条件のうち前段の失敗81件を除いた127応答は Qwen 66件で平均12.51秒、Gemma 61件で平均17.16秒。形式不正の応答も時間に含む。全体の231応答には単体104件も含む。
- 登録に対して何度実際に呼ばれたかは再利用、失敗と再試行で変わり得る。画像や入力候補数の違い、サーバー準備、台帳の書込み、集計時間は上の試算に反映していない。終端でも前段が失敗した結果は検索評価の分母から外さない。 `summary.json` の `outcomes.pending` には前段欠損も入るため、実行待ちの有無は `states` と `first_open` で確認する。
- [計算手順](../../verification_load.py)は各画像について単体2方式とDINOの出力だけを読み、質問、正解や併用の成績を使わずに分岐を決める。処理時間の予測に使用した26枚のデータと、これから測る対象の母集団は別に集計する。

~~~powershell
py -3.12 -B -X utf8 -S reproduce/verification_load.py scene-v1 household-common-v1
py -3.12 -B -X utf8 -S reproduce/test_verification_load.py
& $p -B -X utf8 reproduce/replay_recognition.py reproduce/inventory/recognition/reference
& $p -B -X utf8 reproduce/test_recognition_chain.py
~~~

## 収納54枚と家庭用品24枚の単体結果

[単体の出力表](storage-household/summary.tsv) ｜ [画像ごと](storage-household/tasks.tsv) ｜ [準備にかかった秒数](storage-household/servers.tsv) ｜ [収納での次段の予測](estimates/storage-v1/calls.tsv) ｜ [時刻付き検索の計画](../storage-v1/PLAN.md)

|画像|R1|物体あり|空|形式不正|上限|物体の延べ数|採用した辺の延べ数|R0説明文の上限|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|収納54枚|Qwen|3|23|0|28|10|7|16|
|同上|Gemma|8|0|45|1|44|36|0|
|家庭用品24枚|Qwen|2|10|0|12|17|0|17|
|同上|Gemma|13|0|9|2|63|57|1|

- それぞれ「物体あり」「空」「形式不正」「上限」の合計が対象枚数。説明とグラフは別々の要求。同じ収録内で重複した物体が写る。物品名、枠、関係、同一性が正しいかはこの表から判断できない。
- 収納ではQwenだけから物体を得た3枚、Gemmaだけの8枚、どちらからも得られなかった43枚。家庭用品では順に2枚、13枚、9枚。両方が有効な非空のグラフを出したものはいずれも0枚。一方、有効な空グラフを含めると両方成功はそれぞれ3枚、6枚になる。両方の単体結果を要求するR6では、前段が欠けたコマを後からDINOで救えない。
- 収納ではGemmaの形式不正45件すべてに品名の空欄があり、43件は全品名が空欄だった。家庭用品の9件は一部だけが空欄。どちらの集合もID重複は0。Qwenの上限に達したグラフは全件に自己参照があった。収納の28件中26件は同じ辺が37回、残る2件は19回出ていた。
- 収納の説明とグラフを合わせたQwen 108件の応答に3,017.24秒。上限に達した44件が2,786.77秒で92.4%を占めた。準備は4.70秒。Gemmaの108件は981.01秒と準備11.78秒。いずれもモデルを一度ずつ起動した。
- 2026年12月26日14時56分 JST、収納の併用処理開始前に次段を試算。計432件のうち前段欠損278件。Qwen対象86件、Gemma対象68件、候補ゼロ0件。4実行の平均を用いた応答時間は約37.4分。R3はどちらも54枚、R4はQwenが26枚、Gemmaが8枚、R6はDINOを加える場合と加えない場合で各モデル3枚ずつが呼び出し対象。

~~~powershell
$d = 'reproduce/inventory/recognition/storage-household'
py -3.12 -B -X utf8 -S reproduce/diagnose_recognition.py --table-only --report $d
py -3.12 -B -X utf8 -S reproduce/verification_load.py storage-v1
& $p -B -X utf8 reproduce/replay_recognition.py $d
~~~

## 追加の併用推論は何回になるか

12月26日18時45分 JST、各条件の併用をキューで開始する前に、前段3種類の記録を固定した。各画像につき8条件。R3はDINOの候補のみを各モデルが確認する。R4は同じモデルの単体結果とDINOの候補を併合する。R6は両モデルの単体結果を前提として、DINO候補を加える場合と加えない場合を各モデルが確認する。前提のどれかが失敗していればその入力では確認を呼ばない。前提が揃っても候補が0件の場合は別に数える。

|対象|画像|比較する記録|前段欠損|候補0|Qwenへの要求|Gemmaへの要求|参考応答時間|
|---|---:|---:|---:|---:|---:|---:|---:|
|[合成8場面の未処理分](estimates/render-v1/calls.tsv)|131|1,048|609|0|240|199|107.0分|
|[合成の別資料](estimates/synthetic-pilot-v1/calls.tsv)|8|64|20|2|20|22|10.5分|
|[箱の動画の代表コマ](estimates/box-anchor-v1/calls.tsv)|8|64|33|0|17|14|7.5分|

- 合成8場面は144枚から予備6枚と[先に8条件を実行した7枚](estimates/render-v1/prior.tsv)を除いた。DINOの候補のみなら両モデルとも131枚、R4ではQwen 71枚・Gemma 30枚、R6ではどの条件も19枚。未処理分に対する呼び出し予測と最終的な全画像の採点は分ける。
- 既存の4実行の平均応答秒数を適用した。先行3資料の呼び出し分岐は全件一致したが、予測秒数と実際は実写36枚で2,747秒と1,550秒、収納54枚で2,243秒と1,389秒、家庭用品24枚で1,441秒と1,144秒。起動、後処理や追加試行は別途必要。先行条件での誤差を新規条件の補正には使っていない。

~~~powershell
py -3.12 -B -X utf8 -S reproduce/test_verification_load.py
py -3.12 -B -X utf8 -S reproduce/verification_load.py render-v1 synthetic-pilot-v1 box-anchor-v1
py -3.12 -B -X utf8 -S reproduce/verification_load.py scene-v1 storage-v1 household-common-v1 --observed
~~~

## EgoVizの代表画像8枚

[単体の集計](ego-pilot/summary.tsv) ｜ [各応答の採否](ego-pilot/tasks.tsv) ｜ [生応答](ego-pilot/responses.jsonl.gz) ｜ [準備時間](ego-pilot/servers.tsv) ｜ [前段から予測した併用の呼び出し](estimates/ego-pilot-v1/calls.tsv)

2026年12月26日19時32分 JST、EgoVizの8動画から各1枚の単体認識が終了。質問を渡してから同じ動画の連続したコマに戻る[再検索](../requery/README.md)とは別の試験。

|モデル|説明の正常 / 8|直接グラフの正常 / 8|正常で空|不正|上限で終了|採用した物体 / 関係|説明＋グラフの秒数|
|---|---:|---:|---:|---:|---:|---:|---:|
|Qwen|4|6|6|0|2|0 / 0|402.3|
|Gemma|8|4|0|4|0|32 / 28|142.9|

「空」「不正」「上限」は直接グラフについて表示した。Qwenは説明4件とグラフ2件の上限終了に計374.8秒を使った。Gemmaの不正4件は全物品名が空。各1回の準備にQwenで5.59秒、Gemmaで5.20秒かかった。

後続の併用64件のうち30件は前段欠損、34件をモデルに問い合わせる予定。R3は各8件、R4はQwen 6件、Gemma 4件。両モデルの単体出力が必要なR6は2枚だけが対象で、DINO候補の有無と判定モデルで各2件、計8件となる。全体でQwen計18件、Gemma計16件。呼び出し対象には空グラフの前段にDINOや他方のモデルから候補が加わる場合を含む。

~~~powershell
py -3.12 -B -X utf8 -S reproduce/diagnose_recognition.py --table-only --report reproduce/inventory/recognition/ego-pilot
py -3.12 -B -X utf8 -S reproduce/verification_load.py ego-pilot-v1
~~~
