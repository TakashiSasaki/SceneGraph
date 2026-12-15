# 実験015・016　進捗と再開地点

**目的**　撮影済みの映像・写真から、当時の物品・収納経路・時刻・根拠を検索する。[ゴール文](GOAL.md)と[全体計画](ROADMAP.md)を再開時に読む。推論の実績は[記録仕様](015/RECORDS.md)の台帳と実ファイルから確認する。

## 現在位置

- 2026年12月15日 09:32 JST。実写素材をネットから取得し、合成データを併用。人手審査、独立した収納実写の全条件は未済。新しい状況は末尾へ追記。
- C:\SceneGraph でGPU用実行器を使用する。監視は `Get-Content .local/scenegraph-jobs/development-01/events.jsonl -Tail 3`、各 run の checks・tasks・attempts.jsonl と summary.json を実物照合。停止後の再開は `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。同じキューが生きていれば追加起動しない。次の子プロセスから保留するときは .local/scenegraph-jobs/development-01/pause を作る。
- GPUはRTX 4070 Laptop 8188MiB、開始時0MiB、空きディスク約167GB。開始時に本実験の実行プロセスなし。旧40枚から再集計を確認。test分割から4群各15枚を確保。入力と正解の保存先は015/datasetとそのevaluation。独立推論は未実行。
- 016の公開実写としてTUM RGB-Dの6本を取得（016/tum_sources.json）。室内・机・収納家具の撮影。現物正解や映像間の時系列は仮定しない。合成fixtureの台本を実測に含めない。

## 工程表

| ID | 予定している範囲 | 現在 | 証拠・次の操作 |
|---|---|---|---|
| 0 | 資料、環境、データの確認 | 初期確認済 | [保存済み出力の点検](015/planning_audit.py)。新実行時にもhash確認 |
| 1 | 記録、入力隔離、復旧試験 | 実施中 | test_core.pyで異常終了・欠損行・再利用・ロック・座標変換の3試験通過 |
| 2 | 画像・映像から検索まで | 実施中 | 016合成の台本観測から元コマに戻る試験通過。実モデルの確認中 |
| 3a | 015の単体X01〜X12、D・V・H・T・BUD全行 | 実施中 | dev8-v1のD追加対照から。条件一覧は015/catalog.py |
| 3b | 016の開発8場面と80問 | 一部 | 合成8場面80問の動作確認。実写8場面の整備は未了 |
| 4 | 独立評価の事前固定 | 未着手 | 入力分離、質問、範囲、審査、追試を凍結 |
| 5 | 015の[固定36条件](015/conditions.tsv)、検出、対照、追試 | 未着手 | 固定比較の実行は0/36条件。追加試験は別計上 |
| 6 | 016の独立24場面・240問、K・R・I比較 | 未着手 | 8種類別に撮影回、場面、質問、回答を管理 |
| 7 | 失敗の再現、段階別診断と追試 | 未着手 | 成功と失敗の両方を抽出 |
| 8 | 成績再現、根拠確認、最終報告 | 未着手 | 条件の抜け、未審査、未解決事項を突合 |

## 長時間実行と再開の規則

1. 実行中の条件ごとに `run_id`、作業ディレクトリ、実際に使った起動・監視・再開・再集計コマンド、プロセスIDと開始時刻、ログ、最終更新、作成物の場所を下に記録する。所要時間のある処理は対話と独立に復旧できる単位に分ける。GPUの推論担当と台帳の書き手が重複しないようにする。
2. 要求ごとに状態を追記し、画像または動画区間の完了ごとに保存結果を検証する。ここは各工程・バッチの終了、方針変更、障害発生、中断直前に更新する。次の操作は**実行するコマンドと最初の未完了ID**まで書く。未実装なら修正するファイル・関数・検証方法を書く。
3. 再開したらPIDだけでなく、起動時刻、コマンド、run、台帳の最新行、ログと出力の進行を照合する。稼働中なら二重起動せず監視し、独立した集計・審査準備を進める。停止していれば確定済み出力の検証後、未完了分だけ再開する。変更した条件は別runに分ける。
4. 一時的な通信・保存失敗は原因を確認して同条件で最大2回再試行する。繰り返す障害は失敗例を隔離し、無関係な条件を進める。条件自体を変えた救済実験は別集計。出力が空、途中終了、未呼出、判定不明、未審査を混同しない。
5. 各工程で「次に必要な作業があるか」を全予定と照合する。長時間計算の起動や経過報告を完了にしない。実写不足・人手待ちなどが残る場合、依存しない作業を終えてから必要な入力と残件を報告する。実行環境が停止したときには[再開文](GOAL.md)を使う。文章だけでプロセスや会話の自動再起動を保証するものではない。

## 実行時の追記欄

各更新では、JST日時、工程・run、条件・分割、予定数、成功・正常空・不正・失敗・上流欠測・再利用・未着手、審査済み件数、ログと根拠、障害と対応、次の未完了IDとコマンドを一組にする。論理タスク件数と試行回数を別々に記録する。

### 2026-12-15 09:25 JST

- 015 smoke-v1、旧開発画像1枚。09:23–09:24、PID 10880終了確認。17/53件正常、17試行、失敗・再利用0。36グラフ未処理、未審査。証拠は `015/runs/smoke-v1/` の checks.jsonl、台帳と保存済み応答。次は graphs.py の実装と linksQ linksG assemble。
- 015 dev8-v1 の開始・再開は C:\SceneGraph で `.local/sgg-env/Scripts/python.exe -B -u experiments/015/run_core.py dev8-v1 dev8 prepare Q G DX`。先頭 Q/objects/154bf3c92a7c6d27。監視は `Get-Content experiments/015/runs/dev8-v1/checks.jsonl -Tail 3`。結果は独立評価から分離。
- 016 TUM実写の全8,903フレームを登録、K2の1,185枚を抽出。公開素材と合成の両方を使う方針に更新。物理的な中身・個体識別の真偽は画像上の記録と区別。

### 2026-12-15 09:32 JST

- dev8-v1（PID 2540、09:26:05開始）で Q/G 各24要求正常、D00全8画像の基準検出済、DX実施中。09:31:44の画像区切りまで有効517件（実試行487、再利用30）、失敗0、予定グラフ288件は未着手。動的展開中で階段ごとに分母が増える。人手審査0。グラフの3試験は `.local/sgg-env/Scripts/python.exe -B experiments/015/test_graphs.py` で再確認。
- 09:32:02、development-01 の親15012・キュー7432がGPUロックを待機。先頭は `experiments/016/recognition.py tum-pilot-v1 tum pilot prepare D`。TUM各映像のK2中央1枚、合成各初回中央1枚、公開38枚を開発用に使用。先頭は `D/freiburg1_desk_00000300/0`。各runの predictions.jsonl に結果を保存する。キューは開発の一部で、追試と独立比較を含まない。
- 公開写真は016/public_mediaの出典参照。合成は016/.local/demo-v2、台本観測のK2 80/80は索引の整合テスト限定。K0で一瞬だけ写る24区間を落とすこと、K2で意図的な検出漏れを区別できることを確認。証拠は016/synthetic_checks.jsonと016/.local/report01/evidence.html。

### 2026-12-15 09:38 JST

- 015 dev8-v1 の Q/G/DX は09:34:56終了。1,122試行すべて正常、再利用30件。36条件×8の組立288件はこれから。 `.local/sgg-env/Scripts/python.exe -B experiments/015/evaluate_core.py dev8-v1` で選定した1関係の両端を照合。OQ 6、OG 4、JQ 5、JG 4、D 5、OQ+D 7、OG+D 6、JQ+D 6、JG+D 6（各8枚）。未審査。グラフはQ/G推論と組立後に再集計。
- 016 で D 検出・後処理は実写動画6コマ54件、合成8枚72件、公開38枚342件、全て正常。016/measurements/*-D.json で3群を分けて集計。公開写真のうち原注釈626枠を使った照合では 0.30 → 0.20 で候補457 → 834、同名かつIoU 0.5以上の枠66 → 73、正例のある42検索で上位1件の枠一致21 → 20。未注釈を偽陽性扱いせず、所在や網羅的な検出精度の推定には使わない。
- キューは09:37:35から tum-pilot-v1 のQ/G（先頭 R0-Q/freiburg1_desk_00000300）を実行。次はsmoke-v1のリンクと組立。EgoViz-120は8本を選び `.local/sgg-env/Scripts/python.exe -B experiments/016/ego_media.py` で取得中。初回1本の左目映像570コマの元時刻を照合。取得後は同じPythonで `experiments/016/ego_video.py` を実行。出典とMCAP内容は正解を含むため推論に渡さない。

### 2026-12-15 09:49 JST

- 09:45:38、tum-pilot-v1 のQ/Gが終了。78要求中70正常、6打切り、2無効、残る48は併用条件。原本は016/runs/tum-pilot-v1。 `.local/sgg-env/Scripts/python.exe -B experiments/016/audit_output.py tum-pilot-v1` と同じPythonで `experiments/016/process_predictions.py tum-pilot-v1`。現時点の監査と検索を016/measurements/tum-pilot-v1-{first,base}.jsonに固定。Qの自由記述・同時生成の各3件で打切り、G同時生成2件に空の物体名。複数の直接の親を持つ例あり。6本各1コマ、同じ対象が動く評価は未済。
- 09:45:51に追加比較を読み込んでキューを再開。親9832・キュー14172。実行履歴で先行4行を照合、09:46:00 PID 2284がsmoke-v1 linksQを開始。Qの新規要求483件を先に登録。次はlinksG、assemble、続いてsynthetic-pilot-v1。開発8枚D00〜D08・V03は[開発報告](015/DEV8_DETECTOR.md)と生出力再生成一致。36条件はこの時点で未集計、未審査。
- 016の[公開写真のしきい値](016/measurements/DINO.md)は初回2条件を保存値から再現、追加4条件を別探索で実施。全38枚で一致。両しきい値0.20で正例枠79/626、上位3候補の位置一致21/42。再現監査済み、人手判定とは別。
- EgoViz-120は8本全て取得、左目原映像のみ7,959コマで時刻一致、K2 915枚をPNG書出し中。016/ego_attribution.jsonにクレジットと取得条件、ego_frames.jsonlに採否。OCR専用は `.local/sgg-env/Scripts/python.exe -B experiments/016/ocr.py tum-ocr-v1 tum pilot` で30件完了、同じPythonで `experiments/016/ocr.py public-ocr-v1 public all` 実行中。画像単位で確定済みを再利用。

### 2026-12-15 09:58 JST

- 015 smoke-v1 09:55:06終了。初回1,019件正常、欠測・再試行・再利用0。Q/Gのリンク各483件、組立36件。1正例は全候補集合で対象犬との最大IoUが0、回収0。24グラフは辺が0、予測は全方式で76件、厳密一致を統合して46件未審査。結果は015/measurements/smoke-v1.json。再集計は `.local/sgg-env/Scripts/python.exe -B experiments/015/evaluate_core.py smoke-v1`、審査票は `experiments/015/.local/review-smoke-v1/blind/index.html`、再生成は `experiments/015/review_human.py smoke-v1 新規出力先` を同じPythonで実行。1枚の動作確認を評価母集団に加えない。
- 016 synthetic-pilot-v1 は09:55:06から親12520がQ/Gを実行。09:58:16時点80試行（79正常、1打切り、88未実行）。次は tum-pilot-v1 のverifyQ/G。公開動画計25本のうち開発14本、独立候補11本。[素材と条件](016/MATERIALS.md)を参照。EgoVizの915枚はPNGと元画素を照合済み。
- 公開OCR 190件、TUMの全画面30件は正常。TUMの検出領域87件に対する12方向のOCRは1,044件正常（960試行、84再利用）。`experiments/016/ocr_regions.py tum-crop-v1 tum-pilot-v1`。初回の本ではGがOpenCVを読めたが、OCRでは同じ文字列の一致なし。[点検ページ](016/.local/review-v1/index.html)で44画面を確認可能。分割した一人称映像は本ページに含めない。
- 公開38枚の追加順位付けは public-rank-v1 でSentencePiece不足を検出し、依存を隔離導入。別run public-rank-v2を `.local/sgg-env/Scripts/python.exe -B experiments/016/rerank.py public-rank-v2 public-v1 R2-D R2-low R2-geo R2-cap12` で実行中。実行条件を分け、元の推論を変更しない。
