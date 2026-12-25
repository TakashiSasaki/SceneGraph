# 静止画40枚で関係の向きを検算する

[実験015の計画](../../experiments/015/field_order/PROTOCOL.md) ｜ [最初の30通り](../../experiments/015/field_order/reports/main/RESULTS.md) ｜ [DINOの4通り](../../experiments/015/field_order/reports/dino/RESULTS.md) ｜ [DINOを加えた効果の検討](../../experiments/015/order_check/DINO.md)

たとえば「人が犬を抱く」と「犬が人を抱く」は向きが違います。出力するJSONの欄の順を変えたとき、同じ画像の指定正例がどう変わったかを検算します。画像ごとに1件の正例を使い、両端の物体の種類と位置、述語、向きがすべて合えば回収です。

## 手順

[少量取得の手順1・2](../MINIMAL.md)で用意したフォルダーで実行します。完全なクローンなら最初の行は省けます。追加のZIP、画像、モデル、GPUは不要です。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-order.txt | git sparse-checkout add --no-cone --stdin
$p = ".\.venv\Scripts\python.exe"
& $p -B -X utf8 reproduce/check_order.py main dino
& $p -B -X utf8 experiments/015/order_check/paired_dino.py
& $p -B -X utf8 reproduce/test_check_order.py
~~~

1. [検算コード](../check_order.py)は `main` の1,200件と `dino` の160件を読みます。各比較で元の順、変更後の初回、変更後の採用結果を突き合わせます。開発40枚のうち先行8枚と残る32枚、関係群ごとの内訳、変化した画像のID、対応のある差の区間、各要求のキー順の集計も照合します。出力末尾は `distinct recorded attempts across these panels: 11574` です。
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
- ここでは保存したグラフと試行索引を使います。生のHTTP応答からの再構築と、モデルを起動しての再推論は別の作業です。後続の `relay` 10通りはこの34通りに含めていません。
