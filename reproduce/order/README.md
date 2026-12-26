# 静止画40枚で関係の向きを検算する

[9種類の候補と2モデルを比較した結果](PAIRED.md) ｜ [後半の10通り](../../experiments/015/field_order/reports/relay/RESULTS.md) ｜ [実験015の計画](../../experiments/015/field_order/PROTOCOL.md) ｜ [最初の30通り](../../experiments/015/field_order/reports/main/RESULTS.md) ｜ [DINOの4通り](../../experiments/015/field_order/reports/dino/RESULTS.md) ｜ [DINOを加えた効果の検討](../../experiments/015/order_check/DINO.md)

たとえば「人が犬を抱く」と「犬が人を抱く」は向きが違います。出力するJSONの欄の順を変えたとき、同じ画像の指定正例がどう変わったかを検算します。画像ごとに1件の正例を使い、両端の物体の種類と位置、述語、向きがすべて合えば回収です。

[元の候補から再推論する手順](REPEAT.md)も用意しています。新しい試行の応答と採点表は別フォルダーに記録します。

## 手順

[少量取得の手順1・2](../MINIMAL.md)で用意したフォルダーで実行します。完全なクローンなら最初の行は省けます。追加のZIP、画像、モデル、GPUは不要です。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-order.txt | git sparse-checkout add --stdin
$p = ".\.venv\Scripts\python.exe"
& $p -B -X utf8 reproduce/check_order.py main dino relay
& $p -B -X utf8 experiments/015/order_check/paired_dino.py
& $p -B -X utf8 reproduce/test_check_order.py
~~~

1. [検算コード](../check_order.py)は `main` の1,200件、`dino` の160件、`relay` の400件を読みます。各比較で元の順、変更後の初回、変更後の採用結果を突き合わせます。開発40枚のうち先行8枚と残る32枚、関係群ごとの内訳、変化した画像のID、対応のある差の区間、各要求のキー順の集計も照合します。出力末尾は `distinct recorded attempts across these panels: 25176` です。
2. [DINOとの組合せ](../../experiments/015/order_check/paired_dino.py)では、候補をDINOに置き換える場合と追加する場合を、出力順ごとに単体と比較します。元の40枚を4群内で10,000回復元抽出し、[公開値](../../experiments/015/order_check/reports/paired-dino.json)とバイト単位で照合します。
3. [テスト](../test_check_order.py)では逆方向への書き替え、二重計上、候補外の物体ID、欠測の扱いなどを確かめます。

## 読み方

下の6通りは同じ候補を使って全ペアを判定した比較です。左は目的語を先に、右は主語を先に出力した場合の件数です。各行で40枚を繰り返し使っています。

|物体候補|関係判定|正しい向きで回収|逆向きも出た画像|
|---|---|---:|---:|
|Qwen|Qwen|6 → 16|7 → 1|
|DINO|Qwen|5 → 13|9 → 1|
|Qwen＋DINO|Qwen|9 → 18|8 → 3|
|Gemma|Gemma|1 → 11|10 → 1|
|DINO|Gemma|6 → 14|8 → 1|
|Gemma＋DINO|Gemma|2 → 19|16 → 1|

**Gemma＋DINOの2→19は出力順の効果を見た比較です。** 主語を先にしたままDINOの追加を比べる場合、Gemmaでは11→19、Qwenでは16→18です。逆向きは同じ画像で正しい辺も出た場合を含みます。全予測の適合率や、別の収納写真での成功率は分かりません。

## 検算できる範囲

- [登録表](../../experiments/015/field_order/cells.tsv)から画像、方式、変更、依存する要求群を照合します。各フォルダーの `graphs.jsonl.gz` と `index.json.gz` は元のグラフと試行索引をそのまま圧縮したものです。展開後のSHA-256を当時の各 `summary.json` と照合します。採点済みの列は、物体と辺から採点し直した後に比較します。
- 変更前の辺と枠は[開発40枚の予測](../graphs/dev40-v1.jsonl.gz)から読みます。変更前の構文エラーと欠測の内訳だけは[当時の集計](../../experiments/015/core_checkpoint/reports/dev40-v1.json)を使います。変更後の出力が得られなかった1件も分母に含めます。
- `main` の実試行4,372件と `dino` の8,869件には共通する1,667件があり、試行IDで重複を除きます。照合対象はそれぞれ4,949要求、9,091要求です。2段階の数を単純に加算すると重複が生じます。
- ここでは保存したグラフと試行索引を使います。生のHTTP応答からの再構築と、モデルを起動しての再推論は別の作業です。後半の `relay` 10通りは20,176要求、実試行18,266件。3段階を通して試行IDを数えると25,176件です。

## 追加注釈を含む72件で比べる

同じ写真で公開済みの別の関係も拾えるかを調べます。上の「手順」に続けて実行します。Gitだけで検算する最初の4行に配布ZIPは要りません。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-order-labels.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/order_labels.py main dino relay
& $p -B -X utf8 reproduce/test_order_labels.py
& $p -B -X utf8 experiments/015/order_check/test_score.py
~~~

[正例88行](../../experiments/015/known_relations/references.jsonl)で、両端の物体の種類と述語が同じで枠の重なりが大きい注釈をまとめます。両端のIoUがともに0.90以上の場合に72件です。各画像内で1本の予測辺を最大1件の正例に対応させます。IoUの基準を0.80、0.95、1.00にした集計も照合します。予測と正解の枠を照合する基準はすべて0.50です。

|候補|Qwenによる判定|Gemmaによる判定|
|---|---:|---:|
|判定モデル自身|8 → 23|1 → 19|
|DINOで置換|9 → 19|6 → 24|
|判定モデルにDINOを追加|12 → 27|3 → 30|

左は目的語先、右は主語先です。主語先でDINOを**追加**する効果を読むには、右側の値を縦に比べます。比較した40枚は同じなので、独立した画像が72枚に増えたわけではありません。別に[不在と明記された7組](absent.json)を使い、その種類を含む辺も集計します。未注釈の辺の正誤は不明です。

### 同じ候補IDでQwenとGemmaの関係判定を比較する

前節までのGitファイルを使います。候補9通り×判定2通りのほか、主語・述語・目的語の全てが一致する辺の共通部分と、両者の辺の和集合も集計します。

~~~powershell
& $p -B -X utf8 reproduce/pair_design.py
& $p -B -X utf8 reproduce/pair_order.py
& $p -B -X utf8 reproduce/test_pair_order.py
~~~

[比較表の作り方](PAIR_PLAN.md)と[結果](PAIRED.md)。画像別4,320行、比較303行、交互作用154行と入出力のハッシュが一致するかを確認します。テストでは不正なIDや逆向きも検査します。

### 配布元に戻って照合する

次の1行目だけが[Open Imagesの公式配布元](https://storage.googleapis.com/openimages/web/download_v6.html)からCSVを4ファイル、合計約50.6 MiB取得します。各ファイルを[当時のSHA-256](../../experiments/015/known_relations/inputs.json)と照合し、元の行番号、枠、関係、不在の種類がGitの記録と一致することを確かめます。2行目は保存済みCSVを再検査します。古い配布URLを利用できない場合も、上のGitだけの検算は実行できます。

~~~powershell
& $p -B -X utf8 reproduce/order_labels.py --source download main dino relay
& $p -B -X utf8 reproduce/order_labels.py --source offline main dino relay
~~~

変更後の初回と採用時を合わせて `main` は2,400件、`dino` は320件の画像別の対応と、表の240行と32行を照合します。[各画像の対応](../../experiments/015/order_check/reports/dino/by_image.jsonl.gz)と[集計表](../../experiments/015/order_check/reports/dino/summary.tsv)を個別に確認できます。

## 44通りの比較の作り方を元の予測から確認する

開発40枚の元の物体候補から、質問と組合せが登録通りだったかを再計算できます。上の「手順」に続けて実行します。ここで必要なZIPは `dev40-v1-records`（約128.5 MiB）だけです。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-order-raw.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py dev40-v1-records --link
& $p -B -X utf8 reproduce/replay_order.py --verify-plan
~~~

[登録コード](../../experiments/015/field_order/order_plan.py)を読み、元の条件ごとに物体候補の組を作り直します。全1,760件と、重複を整理した要求27,309件が登録時のSHA-256と一致することを確かめます。元の説明が打ち切られて抽出できなかった1件も登録に残ります。

この検査は対象を決める手順までです。全44通りの採点は上の手順で実施します。

## 生の応答からグラフを再構築する

[配布版の手順](../releases/evidence-field-order-20261226.md)で `dev40` と `field-order` を復元します。台帳に記録されたハッシュを照合して、送信本文と切り出し画像だけを再作成します。モデルを起動せずに、実試行25,176件の保存済み応答をたどれます。

### 公開版からの復元結果

2026年12月26日 JST、[公開した版](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-field-order-20261226)のコミット `6fd55996` を別のフォルダーで取得し、モデルの重みを使わずに確認しました。作成側の生応答フォルダーを参照する必要はありません。

|検査|確認できたこと|
|---|---|
|40枚からの登録の作り直し|44通り、計1,760件の組と登録要求27,309件が一致。実行は25,176件、再利用は2,132件、前段の欠損は1件|
|入力の復元|送信本文25,176件、切り出し24,378枚のSHA-256が一致。合計9,210,708,217バイト分を再作成|
|保存応答から再構築|通常1,200件、DINOを含む160件、モデル間連携400件のグラフ、試行の対応と採点結果が一致|
|採点の検算|2種類の見方で計3,520行、方式ごとの集計352行を照合。[共通候補を使う比較](PAIRED.md)の303対比と154交互作用も一致|

同じ要求が複数の方式に現れるので、方式ごとの要求数を足して実行回数にはできません。モデルの再推論で同じ文字列を得られるか、正例のない物や関係がすべて正しいかは、この検算で判断していません。
