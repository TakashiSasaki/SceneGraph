# 日用品3枚で、JSONの出力順と自己参照を調べる

[既存の反復対照](../measurements/household-repeat-v1-plan.json)で指定した各収録の先頭1枚を使う。対象は `y049_00000300`、`y050_00000240`、`y059_00000233`。Qwen と Gemma で各3枚、各モデルに3種類の変更を加え、**新規18要求を実行前に固定**した。[展開した要求](requests.jsonl)と[計画・ハッシュ](plan.json)を参照。無変更の6件は `household-common-v1` の R1-Q/G を再利用する。

この調査のきっかけは、y049 の元の R1-Q が4,096トークンで打ち切られたこと。生の先頭キーは `edges` で、完全に読めた132本が全て自己参照だった。同じ3要素の組が最多37回現れ、重複の超過は計36本。読み取れた完全な物体ノードは0件。実際にこの入力で失敗したことを見てから選んだ変更なので、開発用の切り分けとして扱う。

## 4条件の違い

|条件|送信するルートの properties 順|子要素の properties 順|比較範囲|
|---|---|---|---|
|baseline|edges、nodes|キー名の昇順|既存の6応答。元の送信形式を再生成してハッシュを照合|
|root|nodes、edges|キー名の昇順|ルートだけを入れ替える|
|root_and_fields|nodes、edges|[元の記述順](../recognition.py)|root に加え、ノードと辺の属性も並べ替える|
|relations|nodes、relations|キー名の昇順|edges という名前だけを relations へ変更。名称変更も含む別の診断|

- 通常の [vision.py](../../015/vision.py) は全階層のキーを [packed](../../015/sg_log.py) でソートして送信する。順序の変更には [先行の順序試験](../schema_order.py) のシリアライズ処理を再利用した。root と root_and_fields は、送信直前まで通常の処理を通し、送信バイトの指定箇所だけ並べ替える。元のJSONに戻してキーをソートした SHA-256 は基準と同じ。`required` を含む配列の並びは変えない。
- root_and_fields ではノードを `id, label, kind, color, text, bbox`、辺を `subject_id, predicate, object_id` の順にする。比較用の昇順は `bbox, color, id, kind, label, text` と `object_id, predicate, subject_id`。
- relations はルートのキーと `required` 内の同じ名前を変更し、キーを従来どおりソートする。元と異なる SHA-256 になる。生出力と応答の `data` に元の名前を保存し、デコードする際だけ `relations` を `edges` として扱う。変更した名前をモデルが出力したかも確認する。
- 画像のバイト列、英語プロンプト、モデル・実行環境のハッシュ、上限4,096、温度0、シード、反復ペナルティ1.0を揃える。元の送信は当時の `payload_sha256` と同じ内容を再構成する。当時のネットワーク通信の記録はない。追加条件では HTTP クライアントに渡したバイト列を `wire.bin` に保存し、実際に準備された HTTP 本文と一致することを確かめる。`wire.json` は元のハッシュ、ソート後のハッシュ、実送信本文のハッシュとキー順を記録する。サーバーが内部で再ソートするか、生成順を拘束するかは仮定しない。
- 各条件は同じ順で1回ずつ実施する。サーバーの起動時期や実行順の影響、試行間のばらつきは分離できない。別の [簡潔化・反復ペナルティの対照](../household_repeat.py) は混ぜない。

## 操作手順

リポジトリのルートから実行する。`prepare` は親の固定された入力と構成だけで全18要求を先に展開する。GPU や正解のマスクは使わない。`check` はこの再生成を行い、保存した `plan.json` と `requests.jsonl` の一致を確認する。この作業コピーでは `prepare` は実施済み。新しい作業コピーで台帳を作成する場合に再実行する。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/schema_order'
& $p -B -X utf8 "$d/run_household.py" prepare
& $p -B -X utf8 "$d/run_household.py" check
& $p -B -X utf8 "$d/test_household_order.py" -v
~~~

テストはこのディレクトリの一時領域で模擬応答を使う。実際の送信処理で作った本文、順序が指示と違う応答、relations の変換、途中で切れた配列、実行済み9件を再送しない再開、18件未満での監査停止、改変検知、公開枠での集計処理を確認する。テストの数値は実測に使わない。

次のうち GPU を起動する段階は `execute` のみ。先に元の6件が全て出力されている必要がある。`execute --model Q` と `execute --model G` の2回に分けることもできる。モデルを起動する前に、[読取専用の台帳検証](../local_compare/records.py)で元の各要求、入力画像、送信ハッシュ、選択された応答と生データを確認し、`baseline.jsonl` に対応を固定する。

~~~powershell
& $p -B -X utf8 "$d/run_household.py" execute
& $p -B -X utf8 "$d/run_household.py" audit
& $p -B -X utf8 "$d/run_household.py" score
& $p -B -X utf8 "$d/run_household.py" verify
~~~

専用の台帳は `.local/household-schema-v1/` に置く。書込みロックと既存の GPU 排他ロックを使用し、ニューラルモデルの実行時は元の構成とファイルハッシュを照合する。実行中の中断は同じコマンドで再開し、選択済み応答を再送しない。条件間の結果の使い回しは無効。打ち切り・不正は失敗として残す。必要な生データが失われているときや元台帳の更新中は監査が止まる。監査と再集計は親・子両台帳を読み取り専用で検証する。

## 記録と判定

1. `audit` で元6件と新規18件を再確認し、`reports/responses.jsonl` と `reports/audit.json` を固定する。`probe.first` は実際の先頭キー、`root` は確認できた順序。`fields` には要素の実際の属性順、回数、送信順への一致が入る。空の配列で属性順は不明。打ち切り時には最後まで読めた配列要素だけを数える。`self_count` は自己参照、`peak_edge` は同じ三つ組の最多出現数、`repeated_edges` は重複の超過分。`valid_raw_nodes` は個別にデコードできたノード数で、採点可能な物体数とは別に記録する。
2. `score` は監査ファイルの再現後に限り、[既存の採点器](../household_eval/survey_score.py)と[出典・マスク検証](../household_eval/survey_reference.py)を読み込む。打ち切り・不正な応答のノードや辺は採点に使用しない。成功しても空のグラフは物体回収0件。正規化された枠と可視枠を IoU 0.5 以上で一対一に対応させる。IoU 0.3、0.7、品目、カテゴリ、可視画素の被覆も別途集計する。見える物体全てを分母にした `position_per_visible` と成功応答だけの `position_per_eligible` を区別する。辺の自己参照を除いても、収納関係そのものの正しさはこの物体正解から判定できない。
3. `reports/cases.tsv` は全24行、`objects.jsonl` は物体と未対応予測の明細、`summary.json` は8群の合計と同一モデル・同一画像ごとの18比較。`paired` に位置対応を得た・失った個体、打ち切りなどの成否、自己参照・有効枠数の増減を残す。`verify` は全出力を再計算して一致を検証する。既存ファイルと異なる結果は上書きしない。

## 最初の3枚の結果

[24件のコマ別判定](reports/cases.tsv)　｜　[回答の原本への参照](reports/responses.jsonl)　｜　[対応の得失](reports/summary.json)。各条件の分母は3枚の可視物体15件。空欄による不正や打切りを失敗のまま分母に含めた。

|モデル・出力順|正常 / 3|打切り|不正|正常空|採用枠|位置一致|種類も一致|商品辞書一致|自己参照を含む生の辺のうち自己参照の数|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Qwen 元|1|2|0|1|0|0|0|0|264|
|Qwen 物体が先|3|0|0|1|15|8|5|1|0|
|Qwen 物体が先・内部順も変更|2|1|0|1|6|3|0|0|0|
|Qwen 関係をrelationsに改名|3|0|0|1|15|8|5|1|0|
|Gemma 元|1|0|2|0|5|5|3|1|0|
|Gemma 物体が先|2|0|1|0|17|9|4|1|0|
|Gemma 物体が先・内部順も変更|3|0|0|0|21|12|1|0|2|
|Gemma 関係をrelationsに改名|2|0|1|0|17|9|4|1|1|

Qwenで物体を先にすると、撮影y049とy050で元の自己参照の連続を回避して位置が3件、5件合った。y059は全条件で正常に空のグラフを返した。物体を先にして内部の並びも変えた場合、y050は自己参照がなくても打切りになった。Gemmaは両方の並びを変えると位置の対応が最も多くなった一方で種類の一致が3件から1件に減った。出力の成功件数だけでは検索の向上は分からない。

## 残る21枚の追加確認

最初の3枚の結果を確認後、[21枚の要求表](remaining/requests.jsonl)に、物体だけ先頭と、物体と内部順の両方を変える試験を両モデルに各21件、計84件登録。42件の無変更の結果は元の試行を照合して使う。変更しない場合の結果はすでに調べており、未使用の独立標本とはしない。改名は名称自体も変わるので、ここでは順序だけを評価する2条件に限定した。各試行の送信本文をwire.binから再生してから残りの105件を照合する。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/schema_order'
& $p -B "$d/remaining.py" check
& $p -B "$d/remaining.py" execute
& $p -B "$d/remaining.py" audit
& $p -B "$d/remaining.py" score
& $p -B "$d/remaining.py" verify
~~~

上記は再実行時の順序。自動キューの同じ処理が動いている間は実行状況を参照する。
