# 015の要求台帳と再開手順

[ゴール](../../GOAL.md)・[順序と追試規則](../../ROADMAP.md)・[全体計画](../PLAN.md)・[単体](../SINGLE_MODEL.md)・[DINO](../DINO.md)・[評価](../EVALUATION.md)・[記録](../RECORDS.md)を、実行器の条件IDとタスクIDに対応させた。**2026年12月15日10時29分 JST の初回監査時点で、独立60枚の推論は未開始。** 旧8枚の検出・単色画像・正解2物体の試験は実施済み。これらと1枚の試運転は旧40枚全体の比較とは別に集計する。

## 監査の入口

リポジトリ直下の PowerShell で実行する。下の3行はGPUを使わず、実験runを書き換えない。テスト用の台帳はこのフォルダー内の一時ディレクトリだけに作る。手元に原画像、015の実行ファイル、001のモデル資産と002の参照ファイルを置いた環境を使う。

~~~powershell
$py = '.local/sgg-env/Scripts/python.exe'
& $py -B experiments/015/coverage_plan/ledger.py
& $py -B experiments/015/coverage_plan/test_coverage.py -v
& $py -B experiments/015/coverage_plan/audit.py
~~~

- [requirements.tsv](requirements.tsv) の主キーは段階と条件の組。各行の population は [populations.tsv](populations.tsv) の画像集合、task は実行器のID、field は同じ結果内の集計先、controls は同じ段階で照合する対照を示す。DINOの条件名とX系の変種は [catalog.py](../catalog.py) に従う。比較対象・選定候補・事前判断も含む **717行に全301条件ID** が一度以上現れる。行数からモデル呼出数や進捗率を計算しない。
- [sources.json](sources.json) に計画文書、分割、対象正例、負例候補と台帳のSHA-256を保存した。ledger.py はファイル未作成時だけ生成し、変更時は停止する。計画更新は差分を確認して別版に残す。初回の4 run はこの台帳を作る前の記録に遡って突合した。
- [checked-v1/status.tsv](checked-v1/status.tsv) は行ごとの予定・有効・対照まで同じ画像で揃う件数。[画像別21730行](checked-v1/image_tasks.tsv) で task_id、試行ID、成否、再利用元を追える。試行IDが分かれば該当runの raw/先頭2桁/試行ID/ に要求・応答がある。出力ファイルの参照は artifacts.jsonl で確認する。複数要求の集計や判断待ちには単一の試行IDを与えない。
- [checked-v1/audit.json](checked-v1/audit.json) が初回監査の根拠。入力・設定・連番・実行試行・応答・生ファイルの照合結果、初回と採用試行、再試行、集計の対応時点、未割当run、審査、要判断項目を含む。結果ファイルの存在だけで推論済みとしない。
- 最新状況を保存するには次のように未使用名を指定する。実際のrun名が異なるときだけ、段階ごとに --run を足す。別runの一部を足して完了扱いにしない。稼働中は各台帳の読み始めのサイズまでを読み、末尾の途中行を無視する。確定判定には処理停止後に再監査する。

~~~powershell
& $py -B experiments/015/coverage_plan/audit.py --save checked-v2
& $py -B experiments/015/coverage_plan/audit.py --run dev40=dev40-v2 --run test=test-v2
~~~

## 最初に照合した実績

| 保存先 | 実行台帳・生データ | 残りと解釈 |
|---|---|---|
| runs/smoke-v1 | 1,019試行。VLM応答972、D配列10。固定36グラフのうち辺あり12、正常な空24 | 単体14グラフで候補源、要求の依存先と再利用元を追い、別モデル混入なし。1枚だけの結果 |
| runs/dev8-v1 | 1,440タスク中1,122実行、30再利用。VLM応答48、D配列994。D00～D08とV03を実施 | 固定36×8の288グラフは予定のみ。D07タイルのみで2画像の座標不正を検出 |
| diagnostics/blank/blank-v1 | 単色3枚。VLM 12、D 30、旧白紙の3文で45要求。4閾値の集計と旧3文×4閾値の再照合を別に記録 | 実写での不在クラス誤検出率には使わない |
| diagnostics/gold/gold-dev40-v1 | 注釈の2物体だけを与えQ/GのF/Pを各40枚、合計160応答 | 関係判定だけの診断。検出の成否を含む固定36条件には使わない |
| runs/dev40-v1、runs/test-v1 | 初回監査時は両方とも実行記録なし | 固定36×40の1,440グラフと36×60の2,160グラフ、D00、追加対照が未実施 |
| diagnostics/legacy/dog-horse-v1、runs/budget-dev8-v1、runs/budget-test-v1 | 初回監査時は実行記録なし | 犬・馬の再確認4要求とBUD3の独立計時 |

4 run の照合は合計8,755ファイル。初回の実行時に再試行はなかった。D07の2画像は 0be6fd5c4b8b2f0c と 1d7929b66a611ea8。D07全景＋タイルは同じ8枚で処理成立。タイルだけの2件は集計タスク自体の outcome が ok でも、内部で invalid_coordinate を含むので partial とした。[検出の記録](../DEV8_DETECTOR.md)と比較できる。閾値や座標を直した結果は新条件に分ける。

**状態の読み方**　measured は全画像で結果の保存を確認した行で、正解かどうかを表さない。usable は ok と empty の合計、paired は対照すべてでも有効な共通画像数。empty は調べた出力の辺または候補が空。partial は一部欠測や座標不正、failure は試行失敗、upstream_failed は上流失敗。planned は予定登録済み、not_planned は対象runに未登録、not_started はrun未作成。conditional は条件選択待ち。review_pending と manual_check は人の判断・選定記録・集計内容の別確認が必要。初回試行を主値とする採点は各評価器で別途行う。

## 上から実行する作業

実際には稼働中のプロセス、進行表、最新監査を確認し、同じGPU処理を二重起動しない。実行済みの工程は省く。再集計先も未使用名を指定する。

### 1　旧8枚で関係を生成し、審査件数を測る

~~~powershell
& $py -B experiments/015/run_core.py dev8-v1 dev8 linksQ linksG assemble
& $py -B experiments/015/evaluate_core.py dev8-v1 --out experiments/015/measurements/dev8-v1.json
& $py -B experiments/015/review_human.py dev8-v1 experiments/015/.local/dev8-review-v1
~~~

[旧014](../../014/RESULTS_v2.md)の3方式は別途、Dを追加した例、Gemma単体例と併せ、方式を伏せた画面と1項目の審査秒数を点検する。審査資料の生成は未記入の判断を埋めない。

### 2　002で犬を馬とも検出した画像を再確認する

画像ID 71c3ba0d76771bd1 は旧40枚の外。旧002のファイルを保存先にする旧スクリプトは実行しない。新規の [legacy.py](legacy.py) では、画像ハッシュと重みを確認し、4文を先に予定登録して各1回推論する。実推論を行うのは下の中央のコマンドだけ。

~~~powershell
& $py -B experiments/015/coverage_plan/legacy.py dog-horse-v1 --plan-only
& $py -B experiments/015/coverage_plan/legacy.py dog-horse-v1
& $py -B experiments/015/coverage_plan/legacy.py dog-horse-v1 --report-only
~~~

中断時だけ同じIDに --resume を付ける。完了runは上書き不可。結果は diagnostics/legacy/dog-horse-v1/report.json。複数語、dog、woman、horse の順で、保存した閾値前配列と枠・スコアを再検証し、box と text は各0.25、NMSと件数制限なしで比較する。旧結果との照合は順序とラベルの一致、スコア差0.00001以下、画素差0.01以下。注釈犬との最大IoUと、そのときのラベルを全条件で比較する。正解枠と旧予測の読込は推論後の集計に限る。CPUテストでは過去の数値を模した配列で処理を検査しており、新しい推論値は判定しない。

### 3　旧40枚を通し、単体と連携の差を調べる

~~~powershell
& $py -B experiments/015/run_core.py dev40-v1 dev40 prepare Q G DX
& $py -B experiments/015/run_core.py dev40-v1 dev40 linksQ linksG assemble
& $py -B experiments/015/run_extra.py dev40-v1 dev40 soloQ soloG soloAssemble localD
& $py -B experiments/015/run_extra.py dev40-v1 dev40 combineQ combineG combineAssemble
& $py -B experiments/015/evaluate_core.py dev40-v1 --out experiments/015/measurements/dev40-v1.json
& $py -B experiments/015/evaluate_detector.py dev40-v1 --out experiments/015/measurements/dev40-v1-detector.json
& $py -B experiments/015/evaluate_extras.py dev40-v1 --out experiments/015/measurements/dev40-v1-extras.json
~~~

| 台帳の command | 実装と対照 |
|---|---|
| base | Q/Gの物体のみ・同時生成・記述、D00の10文、開発時はDXでD01～08とV03。D03の0.30、D04の0.50、D06の12件、D07の全景はD00、D02のtext 0.25はD01の正順を参照。V03は同じ各組で両方向×4述語と名詞のみの計10要求 |
| links | [固定36条件](../conditions.tsv)を組み立てる。H01の4・H02の12・T01の6参照は対応する同一グラフを使う。A-OQD-PGでは、DなしのA-OQ-PGと、Q判定に戻したA-OQD-PQの双方を照合 |
| solo | [単体追加実装](../solo_extras.py)で各モデルX01～X12。繰返す診断は固定最大6組、X05は先頭4物体の各組。X07は選択肢反転を方向4問と二値8問に分け、X12は独立した反復と3回中2回以上の一致を別々に扱う |
| mix | [連携実装](../combinations.py)でV00～02のD/OQ/OG、H03～12、T02～03、BUD1/2。H09はlocalDが先。T02は40枚中共通8枚。H11の元枠再検証、T02の積と和、T03のDなしでのF/P一致、BUD1のFとPを分ける |
| blank、gold | [補助診断](../CONTROLS.md)の原本照合には run_controls.py blank-v1 blank --report-only と run_controls.py gold-dev40-v1 gold --report-only を使う |

### 4　同費用比較と追試選定を固定する

~~~powershell
& $py -B experiments/015/run_budget.py dev8-v1 budget-dev8-v1 dev8 primary --plan-only
& $py -B experiments/015/run_budget.py dev8-v1 budget-dev8-v1 dev8 primary
~~~

- budget は [BUD3](../BUD3.md) の既定6条件。モデルごとにS3、D置換、D追加を別プロセスで計測する。単独運用時間に起動・保存・終了を含め、失敗・未完・再利用を除く。開発8枚でS3比0.80～1.20の対象があるモデルだけ、S3と該当方式を独立側で再計測する。該当なしなら優劣保留。実行済みの方式だけについて報告する。
- human は dataset/evaluation/ の dev・test の relation-review.csv と class-review.csv。開発は逆向き40、他述語8、同種別個体2、不在候補80で計130件。独立は60、20、3、200で計283件。初回は両方とも署名・日付・判断が揃った行が0。別個体候補なしの開発6件、独立17件は理由付き。未審査は誤りや不在にしない。
- gate は開発の共通8枚で検出、D連携、三者連携から各最大1方式を選ぶ。候補条件、同点処理と両モデル追試は[DINOの選定規則](../DINO.md)に従う。審査が未着のときのD07全景＋タイル、H05のD枠置換、T03は探索用候補として登録した。結果を見て採用した条件は対照も含め、独立推論前に別版へ記録する。
- followup は単体、D併用、三者連携で、見逃しを最も減らす変更と誤案内を最も減らす変更を各1つ選び、同じ開発画像で両方なし・各片方・両方ありを比較する。重複時は次点、同点時はID順。互換性がない場合は理由を残す。具体的な2要因と実行IDが確定するまで手動確認の12行とする。

### 5　独立比較に先立ち不足する実装を補う

初回監査ではOpen Images testの4群各15枚の原画像と正例を照合した。画像の事前確認はアシスタントによる選別。独立した人手による予測判定は未着。dataset/evaluation/freeze.json も未作成。分割・採点・負例・推論設定・追加追試・審査範囲・必要容量と予定表を版管理してから実行する。ファイルの存在だけで決定済みとは判定しない。

**test-extra の実装が必要。** 現在の run_extra.py は test を受け付けない。独立60枚のV00～02・BUD1/2と選定方式、共通20枚のV03、選定された場合だけ同じ20枚のT02を切り分ける。T02の順序2通り、D有無、各モデルのPと積・和まで同じ入力を使う。開発の8枚に固定した抽出やDX全条件を独立60枚へ無条件に適用しない。追加試験の人手審査はこの20枚。固定36条件は原則全画像、全件困難なら事前に共通20枚に固定する。

固定後の36条件・D00と計時のコマンド例。計時は開発で該当方式がある場合のみ。選定した追加条件は別途実行する。

~~~powershell
& $py -B experiments/015/run_core.py test-v1 test prepare Q G D
& $py -B experiments/015/run_core.py test-v1 test linksQ linksG assemble
& $py -B experiments/015/evaluate_core.py test-v1 --out experiments/015/measurements/test-v1.json
& $py -B experiments/015/run_budget.py test-v1 budget-test-v1 test --development budget-dev8-v1
~~~

最後に、失敗・正常な空・未実施・未審査を区別して初回と採用後を再集計する。回収の得失、方向・不正、IoU 0.3/0.5/0.7、glass除外、riding許容、誤り・不明・追加辺の審査、時間と保存量を別に出す。監査は証拠と比較可能範囲の点検までを担い、意味的な正誤・人の判断・モデル採用の結論を自動確定しない。

## 2026年12月15日　素材追加時の版管理

[当初のゴール文](history/initial/GOAL.md)から、[現行ゴール文](../../GOAL.md)に不足分を合成データとネットのフリー素材で補うこと、出典と評価範囲を記録することが加わった。初回の照合でこの変更を検出した。[初回の署名一覧](history/initial/sources.json)を保存し、[現在の署名一覧](sources.json)で変更したのは GOAL.md のSHA-256だけ。条件と画像集合の両TSV、ほかの手順、対象画像、正解、負例、試験の分割は同一。履歴を含む再現では、旧版と現行版を混ぜない。

[現在の登録案](../readiness/reports/pending-v2/registration.json)では差分はゴール文と署名一覧、その全体ハッシュのみ。独立試験の凍結はまだ行っていない。
