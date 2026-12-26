# 実験001から016までの結果を分析する前の確認

2026年12月26日 JST ｜ [対象のGit版](https://github.com/TakashiSasaki/SceneGraph/tree/evidence-field-order-20261226) ｜ [実行中の実験と再開地点](../../experiments/PROGRESS.md)

全16実験に結果文書がある。画像を再利用した比較、処理の失敗、人手の判定がないものを区別し、後で最初の実験からたどれるようにした。以降の実行結果はこの時点の数値には含まれない。

この版以降の計測には [実写36枚でのコマ・枠の検索](scene-v1/README.md)、[時刻を指定する収納15問](storage-v1/README.md)、[家庭用品の位置・種類と商品検索](household-v1/README.md)、[単体と併用の成否](recognition/README.md)、[合成8場面144枚での単体とDINOの比較](render-v1/README.md)、[反復を抑える設定の比較](repetition/README.md)、[質問時に再検索するコマの比較](requery/README.md) がある。固定時点の集計と区別する。

|探すもの|表と範囲|
|---|---|
|各実験の入口|[グループ別の件数とパス](evidence-field-order-20261226/groups.tsv)。番号付き16実験、共通資料、追試資料の18区分|
|途中の調査や派生実験|[文書一覧](evidence-field-order-20261226/documents.tsv)。結果、失敗原因、比較手順、計画などMarkdown 548件|
|個別の出力、集計、画像、コード|[全ファイル一覧](evidence-field-order-20261226/files.tsv.gz)。対象版の experiments と reproduce 配下31,182ファイル。GitのオブジェクトID、パス、サイズを記録|
|元の要求と未完の箇所|[条件一覧](evidence-field-order-20261226/conditions.tsv)。015の717行と016の501行は別の評価表で、進捗率の分母として合算しない|
|Gitに同梱しない実験資料|[20リリース94 ZIP](evidence-field-order-20261226/packages.tsv)。SHA-256、取得量と展開量、収録ファイル数。[復元の手順](../ARCHIVES.md)|
|照合状況|[当時の検査結果](evidence-field-order-20261226/receipt.json)と[作成・検査コード](../result_inventory.py)。Gitのファイル数は独立した出力数や推論回数とは異なる|

[条件の掛け合わせと残り時間の計算](WORKLOAD.md)では、入れ子収納の72条件、実写の単体と併用、動画の36条件を分け、どの推論が所要時間を左右するかを照合できます。

[正常な空グラフと処理失敗の内訳](recognition/README.md)では、実写36枚と箱の動画8枚の説明・直接生成を、生応答176件から照合できます。

## 実験ごとの入口

|実験|調べたこと|分析時に分けるもの|
|---|---|---|
|[001](../../experiments/001/RESULTS.md)|36枚の予備比較|実写、2Dと3Dの合成。厳格な形式検査の結果と内容の正誤|
|[002](../../experiments/002/FAILURE_ANALYSIS.md)|001の失敗原因と追加条件|既存出力の再判定、追加推論、実行できなかった条件|
|[003](../../experiments/003/RESULTS.md)|静止画40枚の関係検出|1枚1正例。以後の開発用に再利用|
|[004](../../experiments/004/RESULTS.md)|前段検出と関係の失敗原因|予測した物体と正解の物体を与えた条件|
|[005](../../experiments/005/RESULTS.md)|枠の入力方法|正解由来の枠、検出器由来の枠|
|[006](../../experiments/006/RESULTS.md)|候補を2件にそろえた枠の与え方|候補数を固定した比較と通常の候補列挙|
|[007](../../experiments/007/RESULTS.md)|Qwenのモデル・量子化構成を比較|004の保存結果と新しい推論|
|[008](../../experiments/008/RESULTS.md)|2〜4物体の切り出しと全景|元の画像IDと複数の組|
|[009](../../experiments/009/RESULTS.md)|関係の一括列挙と個別質問|[暫定負例](../../experiments/009/NEGATIVE_REVIEW.md)は独立確認前|
|[010](../../experiments/010/RESULTS.md)|質問の方向、ID、表現|009の負例20枚を再利用|
|[011](../../experiments/011/RESULTS.md)|切り出しと個数を与える自由記述|[判定票](../../experiments/011/review.csv)342行の評価欄は未記入|
|[012](../../experiments/012/RESULTS.md)|同じ切り出しから個数を省く|[比較票](../../experiments/012/review.csv)342行の評価欄は未記入。011と同じ画像|
|[013](../../experiments/013/RESULTS.md)|Gemma、Qwen、DINOの枠を比較|対象80物体と、両端がそろう40画像|
|[014](../../experiments/014/RESULTS_v2.md)|QwenとGemmaの記述・選択・抽出12方式|同じ40枚の自動採点。前段が打ち切られた場合の欠測も残す|
|[015](../../experiments/015/RESULTS.md)|単体・連携・DINO・出力順|[開発40枚と独立60枚](../../experiments/015/replication/INDEPENDENT.md)を分ける。[出力順44通り](../order/PAIRED.md)は開発側|
|[016](../../experiments/016/RESULTS.md)|8場面の収納、所在と履歴の検索|[入れ子の比較](../../experiments/016/scope_grid/reports/REPORT.md)、[出し入れ](../../experiments/016/perception_eval/individual/RESULTS.md)、[最終目撃](../../experiments/016/perception_valid/RESULTS.md)、[撮影と独立評価](../../experiments/016/capture_plan/README.md)の母集団と正解を分ける|

## 分析に必要な残りの記録

1. **物体と関係の回収**。015の[親・追加を突合した表](../../experiments/015/replication/RECONCILE.md)では717行中、測定済み632、一部欠損35、規則による選外20、負例審査待ち8、判断や資料の確認22。一部欠損35行には未着手・実行中の要求は残っていない。142参照が部分欠損、12参照が当該処理の失敗、39参照が前段の失敗。これらを落とすと回収率が高く見える。再実験する際も元の失敗を保持する。
2. **誤案内や記述内容の正しさ**。009〜012の暫定負例、自由文は人手の確認状況を残す。015の負例候補は開発130件・独立283件で、審査結果に依存する[組み合わせの確認](../../experiments/015/factorial/README.md)がある。未注釈の提案を一律に誤りとした適合率は出せない。
3. **動画の条件比較**。016の[第6版の登録台帳](../../experiments/016/coverage_plan/reports/progress-06/12/REPORT.md)で開発270行のうち出力あり78、補助試験のみ110、一部試行4、登録のみ26、当該試験未確認40、接続準備4、撮影不足3、台本・正解対照5。「出力あり」は条件の全件終了を表さない。後から完了した公開動画は上記の別報告で確認し、同じ試験として二重に数えない。
4. **現物を正しく探せるか**。独立231行は実写不足で保留。現物と収納経路を追える8種類×3場面×3時点、未使用240問と独立した審査が必要。合成・公開資料の出力だけでは追跡できない個体や見えない移動がある。実験キューが完了してもこの点は残る。

## 表の検算

標準ライブラリだけを使う。保存済み索引だけなら次の1行で検査できる。

~~~powershell
py -3.12 -B -X utf8 -S reproduce/result_inventory.py --index-only
~~~

履歴の揃ったクローンでは `--index-only` を外す。対象コミットの木と集計ファイルを読み、件数、条件ID、評価欄、015と016の照合記録を確認して保存した表と比較する。履歴を限定したクローンでは、この版を `git fetch origin tag evidence-field-order-20261226` で取得する。部分クローンではGitのオブジェクト取得が発生し得る。

この索引では個別の回答や画像の再採点はしていない。[公開版の追試](../README.md)と[生の記録からの検算](../ARCHIVES.md)は別途実施する。独立評価、探索的比較、同一入力の追試の区別を保つため、対象コミットは更新せず、次の区切りでは別の版で記録する。
