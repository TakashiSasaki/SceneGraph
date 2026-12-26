# 同じ画像で何が変わったか

[問いから選ぶ](questions.md) ｜ [対象・対照・生出力](conditions.md) ｜ [元画像に関係を重ねる](graphs.md) ｜ [収納の36問](cases.md) ｜ [撮影画像の重複](cohorts.md)

**[検索画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html)** して「画像別比較」を開きます。同じ実験と同じ対象区分に限定して、どの画像で両方が当たり、どの画像で片方だけが当たったかを確認できます。方式名と評価条件を変えるときは[実験別の案内](#sources)も参照してください。

## 何を知りたいかで表を選ぶ

|知りたいこと|使う表|比較の単位|
|---|---|---|
|条件ごとの対象数と関係の回収数|[方式別](score-methods.tsv)|188行。実験・区分・方式の組|
|同じ総数でも成功した画像は違うか|[2方式の比較](pair-counts.tsv.gz)|2,656組。片方だけが正解した件数も掲載|
|差が出た写真、判定、理由|[画像別](scores.tsv.gz)と[対象の関係](scored-images.tsv)|5,684行。開発40枚と独立60枚。動作確認や開発8枚で重複する写真もある|
|最初の実験からのモデル、条件、上限、保存先|[初期14実験の実行一覧](early-batches.tsv)と[全記録](src/early_records.tsv.gz)|142区分、14,281件。再利用元や診断をたどる|
|切り出しの個数を指示するとどう変わるか|[011・012の記述](descriptions.tsv)|同一342組の2条件。語への言及と関係の回収は別の評価|
|抽出結果の欠測はどこで生じたか|[014の未実施38件](omitted.tsv)|記述の打ち切りなどで抽出を行わなかった親を特定|

## 最初に見る比較

|実験・対象|左の方式|右の方式|両方|左のみ|右のみ|どちらも未回収|計|
|---|---|---|---:|---:|---:|---:|---:|
|013・dev40|`gemma`|`qwen`|19|1|15|5|40|
|014・dev40|`direct_gemma`|`direct_qwen`|9|0|10|21|40|
|014・dev40|`choice_gemma`|`choice_qwen`|19|4|0|17|40|
|015・dev40|`A-OQ-PQ`|`A-OQD-PQ`|6|0|3|31|40|
|015・test|`A-OQ-PQ`|`A-OQD-PQ`|14|0|0|46|60|

- **013** は選んだ関係の両端の物体を検出できたかだけを比較します。Qwenの出力は004、DINOは003からの再利用です。
- **014** は004由来のQwenの候補を共通に使います。全景の直接判定ではQwenだけが回収した画像が10枚、ペア別の選択ではGemmaだけが回収した画像が4枚あります。モデル単体の検出力の比較には使えません。
- **015** はQwenにDINO候補を足す比較の一例です。開発側では追加で3枚を回収し、独立側ではどちらも同じ14枚を回収しました。ほかの候補生成、判定法、収納写真も別に確認します。

1画像につき固定した正例1関係を使う探索的評価です。未注釈の辺をすべて誤りとする適合率は出せません。未完・前段失敗も元集計の分母に残します。元の画像が同じでも、正解枠を渡した比較と、枠の検出から始めた比較では意味が違います。2,656組は同じ出力を何度も使います。最良の1組の差だけで一般化したり、独立した2,656実験として検定したりしないでください。

## 必要な行だけ取り出す

Python 3.11以降の標準ライブラリで、クローンのルートから実行できます。追加のモデルや画像は不要です。

~~~powershell
python -X utf8 catalog/query.py methods --where series=014 --columns method,images,both,hit,missing
python -X utf8 catalog/query.py --compare 014 dev40 choice_gemma choice_qwen --where result=left_only --columns image_id,subject,predicate,object,left_reason,right_reason
python -X utf8 catalog/query.py --compare 013 dev40 gemma qwen --where result=right_only --limit 3
python -X utf8 catalog/query.py --compare 015 test A-OQ-PQ A-OQD-PQ --metric both --limit 3
python -X utf8 catalog/query.py early --where series=014 --where mode=extract_pair --columns group,candidate,model,parent_record,path --limit 2
python -X utf8 catalog/query.py early --where series=010 --where direction=1 --columns image_id,batch,swap,mode,answer,response --limit 4
python -X utf8 catalog/query.py omitted --where mode=extract_full --columns image_id,candidate,model,parent_record
~~~

比較の識別子は `series phase left right` の順です。対象区分は `dev40`、015のみ `smoke`、`dev8`、`test` もあります。`--metric both` は各方式が両端の物体を捉えたか、`hit` は指定した向き・述語での回収、`reverse` は015での逆向きの出力です。比較表の `both` 列は選んだ指標を左右両方式が満たした数です。点数表の同名列とは単位が異なります。

### 原記録まで戻る

- 003〜014では `scores` の `records` が採点対象の相対パスです。複数ある場合は縦棒区切り。`early` の `path` を引き、同じ行の `request` と `response` で入出力を確認できます。JSONL・配列ファイルでは `part` と1始まりの `item` で対象を選びます。グループ番号 `group` は元の記録どおりです。
- 015の `scores` は `selected.rows` の各方式の1始まりの行です。4区分ですべて初回と選択結果の採点行が一致したため、一度だけ収録。`archive_key` と `image_id` を[画像別の追試表](conditions.md)の `key` と `image_id` に合わせます。
- `scores` の `outputs` は判定に対応する保存結果数。008は対象の組が作れず0件の例、014は記述が未完で後段を実施しなかった例があります。全試行数や全モデルの呼び出し回数ではありません。情報がない欄は `-`。008の両端は候補に両物体が含まれるかを指します。
- 014の抽出元は `parent_record` でたどれます。本試験4,530件と動作確認16件で、GitのLFを記録時のCRLFとしてメモリー上で読み、記述のSHA-256を照合。本試験の全景2件、ペア17件の記述が未完で、2モデル分の抽出38件が未実施です。未実施の抽出は14,281件に加えていません。

<a id="sources"></a>
## 実験001〜014の出力を選ぶ

同じモデルで同じ入力を何度も測った時間列も1件の記録として保持します。起動ログや重みの読込だけのファイルは試行数に含めません。時間を比較するときは `time_kind` の定義を揃えてください。初期画像のうちCOCOは[復元手順](../experiments/001/REPRODUCE.md)を参照。001の `synthetic_01`・`synthetic_03`・`synthetic_07` は画像が同一です。元のIDと画像のハッシュを両方保持しています。

|実験|本試験の保存件数|その他の保存件数|分析の入口|注意点|
|---|---:|---:|---|---|
|001|180|23|[Qwen 2B・4B、RelTR、PGSG、DINO の出発点](series/001.md#pilot)|最初の比較。画像単位の処理記録に、起動や計測を繰り返した記録もある。異なる単位の時間を合算しない。|
|002|0|28|[有効な出力を形式判定で落としていないか](series/002.md#failure)|出力上限や文面の診断。入力を限定しているので複数画像に対する精度の推定には使わない。|
|003|160|4|[実写40枚で物体と有向関係を照合する基準](series/003.md#base)|全景からの直接生成、候補を渡す方式、RelTRを比較。生成上限に達した記録も分母に入れる。|
|004|160|0|[候補の取りこぼしと関係の失敗を切り分ける](series/004.md#follow)|候補数、文面、上限を変えた条件。同じ画像を使った003と独立の標本にはならない。|
|005|120|0|[枠・ラベル・数値座標の渡し方](series/005.md#bbox)|正解の枠、DINOの枠と枠の表示方法。候補自体を渡した影響を切り分ける。|
|006|160|0|[候補を2件に揃えた枠の表示と重なり](series/006.md#overlap)|2候補の条件を揃えて数値と画像上の枠を比較。元の画像と書き込んだ画像のハッシュを区別する。|
|007|40|2|[Qwen4 35B Q2_K と Qwen3-VL 4B Q4_K_M](series/007.md#qsize)|Qwen4と、004の保存結果を使ったQwen3-VLの比較。Qwen3-VLの出力は再計数しない。|
|008|828|40|[全景と2〜4物体の切り出し](series/008.md#crop)|同じ物体組の全景と切り出しを比較。複数の組から得た画像別の結果と要求数を別に読む。|
|009|1,917|360|[関係列挙と述語・方向別の質問](series/009.md#yesno)|まとめて列挙する方法と述語・方向を個別に問う方法。追加の負例審査の状態に注意。|
|010|160|80|[ID順、正逆方向、質問表現による偏り](series/010.md#wording)|IDの入替、方向、選択肢の表現を変えた試験。回答の偏りは対象関係の回収率と区別する。|
|011|342|0|[個数だけ指定して切り出し画像を自由記述](series/011.md#with-count)|個数を指定した自由記述。ラベルの言及は物体の同一性や関係の正しさを保証しない。|
|012|342|0|[同じ切り出しを物体数の指定なしで記述](series/012.md#no-count)|011と同じ切り出しを個数なしで記述。打ち切りを含めて比較する。|
|013|40|1|[Gemma 4 E4B・Qwen・DINO の枠を比較](series/013.md#three)|指定関係の両端の物体検出。Qwenは004、DINOは003の保存出力を再利用。辺の採点はない。|
|014|9,098|196|[Qwen と Gemma で記述・抽出・直接判定を分担](series/014.md#pipelines)|全方式で004のQwen候補を共用。全景、ペアの切り出し、記述からの抽出を比較。v2を本試験とし、未完の記述に依存する欠測を残す。|

015は[独立60枚](../experiments/015/replication/INDEPENDENT.md)と[開発用](../experiments/015/replication/DEVELOPMENT.md)を参照。収納先の検索とシーングラフの正確さを併せて見る場合は、[8場面の収納試験](cases.md)も開いてください。
