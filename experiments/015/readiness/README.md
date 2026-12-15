# 015 独立60枚に進む前の確認

2026年12月15日 13時47分 JST の[実行記録](reports/dev8-core-01/status.json)では開発8枚の288グラフが完了し、全て[照合済み](../DEV8_GRAPHS.md)。審査対象は700件。現在の[登録案](reports/pending-v2/registration.json)の署名は[素材方針の変更](../coverage_plan/README.md)を反映。初版から試験対象と項目は変わっていない。

## 最初の確認時点

2026年12月15日 12時31分 JST の点検。今回の成果物は[登録案と照合記録](reports/pending-v1/registration.json)。新たな独立推論、人手判定、追試の選定、凍結ファイルの作成、GPUキューの変更は行っていない。

## 先に実施すること

1. 進行中の `core dev8-v1 dev8 linksQ linksG assemble` を既存キューで継続する。点検時点で開発8枚の最終グラフは0/288。`summary.json` は段階終了まで古いことがある。`check.py --live` は `tasks.jsonl`、`attempts.jsonl`、`checks.jsonl` の終端まで記録された行から確認する。キューの開始や終了だけで全条件成功と扱わない。
2. 開発8枚の組立後に `isolate.py dev8-v1` と既存の `evaluate_core.py` を実行する。判定量の見積もりには `review_edges.py prepare dev8-v1` を使う。画像数、審査辺数、保存容量、実行時間をもとに独立側の審査範囲を先に決める。[元の計画](../PLAN.md)にある旧014の審査画面3方式、D追加、Gemma単体の人手所要時間も引き続き確認が必要。
3. `budget dev8-v1 budget-dev8-v1 dev8 core`、開発40枚の固定36条件、`localD`、単体追加、連携追加はすべて開発キューにある。二重登録しない。開発40枚の1,440グラフを揃え、[追加試験](../coverage_plan/README.md)と、固定8枚で比較するD・連携・三者の選定根拠を照合する。人手の誤り判定がない間は、[事前指定の3方式](../test_extensions/README.md)を探索用と明示する。
4. [二要因の計12行](reports/pending-v1/followup.tsv) は、単体・D併用・三者のそれぞれについて「見逃しを減らす変更」「誤案内を減らす変更」を選び、両方なし・各片方・両方ありで照合するための未記入表。元台帳の判断待ち12行に対応する。具体的な変更と互換性は未決定で、この12行を実行する共通の処理は現キューにない。同じ開発母集団で選定し、適用できない組には理由を残す。
5. 独立開始前に母集団、採点・負例、条件、追試、審査範囲、分離、費用、必要容量を版管理する。`run_core.py` と `run_budget.py` が確認する `freeze.json` は存在だけ。`test_extensions/run.py` は選定の内容とハッシュも検証する。空のファイルを置いて先に進めない。審査未着が影響するのは人手の精度や選定の確定部分で、開発計算を止める必要はない。

## 旧台帳と現在の実装の差

| 対象 | 照合内容と残る注意点 |
|---|---|
| 固定36 | Qwen・Gemma各7条件、併用22条件。`run_budget.route` の使用モデル集合を全条件で `conditions.tsv` と突合した。1枚の開発試運転で原応答から単体14・併用22と関係要求966件を再生できた。旧8・40枚と独立60枚の完了確認は別に行う。 |
| BUD3 | 旧要求台帳は開発6・独立候補6。キューは `core` で開発36条件。各段階30行分を補い、[全36条件×2段階](reports/pending-v1/timing.tsv)を登録した。開発は8×36件の出力先。独立では各モデルのS3と開発実測比0.80～1.20に入った方式のみ。該当なしなら同費用比較は保留。独立候補36条件を全て走らせる計画ではない。 |
| 追加試験 | [旧監査](../coverage_plan/README.md)の「test-extra の実装が必要」は現時点では解消。[専用実行器](../test_extensions/run.py)がある。`coverage_plan/audit.py` は親の `test-v1` で追加タスクまで探索するため、子を独立に検査する必要がある。`check.py --live` では `test-extra-v1` があれば既存の `score.py --audit-only` を呼び、子の予定、親参照、生ファイルを照合する。 |
| 追加試験の展開 | [仮の5,360件](../preflight/README.md)と照合。親3,180件は基礎360、D00の各語と集約660、固定グラフ2,160。子2,180件は[出力先37種類](reports/pending-v1/separate_run.tsv)。V03は共通20枚、他36種類は60枚。BUD1のF、T03の同意、V03の方向別など同じ出力の派生表は重複実行に含めない。ペア数、再試行数、人手判定件数、単独計時は別。 |
| 選定分岐 | 検出23案＋なし、連携31案＋なし、三者2案＋なしの2,304通りを人工2枚で展開した。選定した変更に直接必要な比較相手、V03とT02の範囲、出力先重複を検証した。推論結果の妥当性や選定の適否はこの試験から判断できない。 |
| 負例と対照 | 白紙等45試行、正解2物体160試行、旧002再確認4試行。方向の補助試験は480試行と別の `role_replay.py` の出力がある。旧キューの集計失敗だけで未推論と扱わない。[負例の範囲](reports/pending-v1/negative_scope.tsv) は開発50関係＋80画像クラス、独立83＋200で、署名・日付・判定の揃った行は双方0件。別個体の候補なしは開発6、独立17。既存の[開発用監査](../negative_audit/README.md)から独立側の真陰性や誤検出率を推定しない。今後の署名済み負例を使った独立側の閾値別不在率や負例の誤辺率は別途集計が必要。 |
| 分離 | [既存の照合](../isolation/replay.py)はCLIの対象が開発3実行で、最終確認では `graph/` 全体を固定グラフとみなす。追加グラフが同居するとこの前提が崩れる。`isolate.py` は既知の追加グラフを区別し、固定条件から他工程への依存、別画像、再利用元の混入、未登録グラフを拒否して元の再生器を使う。X群は元の `_model_only` と実リクエストのモデルでも照合する。X群の各プロンプトの完全再生は行わない。 |

## CPUでの再現

リポジトリ直下から実行する。事前登録の再現は元の要求、入力のハッシュ、既存の予定表、負例候補の対象・審査件数を比較する。独立正例の内容から条件を変更しない。正式な審査やコード更新後は差を確認し、別名で新しい記録を作る。

```powershell
$py = '.local/sgg-env/Scripts/python.exe'
$dir = 'experiments/015/readiness'
& $py -B "$dir/test_readiness.py"
& $py -B "$dir/check.py" --check pending-v2
& $py -B "$dir/check.py" --live
& $py -B "$dir/isolate.py" smoke-v1
& $py -B "$dir/review_edges.py" prepare smoke-v1
```

`--live` は実行中の軽量な状態確認。ディスパッチャと同じ引数・プログラムのSHA-256によるキーと実行ログを比較し、段階の順序や計時の条件数を確認する。実行中の各ログは独立に追記される。件数が僅かにずれる場合は当該段階の終了後に再照合する。全生ファイルの検証は既存の `coverage_plan/audit.py` や `isolate.py`、追加の専用監査を使用する。`--save 別名` は新規保存のみ。既存キューへの書込みや開始は行わない。

`check.py --decision 提案ファイルのパス` では将来の独立判定案の `test_extensions` を検査できる。必須5項目は[既存仕様](../test_extensions/README.md)を用いる。`review_scope` は本アダプタの選択肢で、省略または `all` は固定36の全60枚、`sample20` は事前指定された共通20枚。追加辺は常に共通20枚。ソースの照合も行うときは提案内の任意の `readiness_sha256` に `registration.json` の `components_sha256` を記録する。いずれも推論を許可する処理ではなく、既存実行器がこれを自動的に要求することもない。

## 辺の審査準備

既存 [review_human.py](../review_human.py) の画面・項目識別・判定基準を使用する。独立側は親と子が完了してから、固定と追加を同時に読み出す。試運転1枚の76辺は原画像、両端のラベル・正確な位置、述語、向きが同一の46件にまとまった。実測したのは資料の件数のみ。各人の判定・所要時間は未取得。

```powershell
& $py -B "$dir/review_edges.py" prepare dev8-v1 --save dev8-packet
& $py -B "$dir/isolate.py" test-v1
& $py -B "$dir/review_edges.py" prepare test-v1 --child test-extra-v1 --save paired-v1
& $py -B "$dir/review_edges.py" tabulate paired-v1 path-to-judgments.jsonl
```

対象は採用されたグラフの辺。BUD1のF、T02の積と和、T03の同意、V03も元の出力に戻せる。V00・X02は物体や位置のみで4述語を採点しない。専用子run以外の開発40枚に同居する追加グラフの審査はこのコマンドの対象外。`.local/資料名/blind` のみ審査者に提示し、`audit` 内の条件と元タスク対応は伏せる。元画像を含む資料はローカルに置く。初回応答と再試行後の差は別途[既存の評価器](../evaluate_core.py)で照合する。
