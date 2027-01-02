# 実験015・016　進捗と再開地点

**目的**　撮影済みの映像・写真から、当時の物品・収納経路・時刻・根拠を検索する。[ゴール文](GOAL.md)と[全体計画](ROADMAP.md)を再開時に読む。推論の実績は[記録仕様](015/RECORDS.md)の台帳と実ファイルから確認する。

## 現在位置

2027年1月2日 22:19 JST　**726／1,854工程を確定、残り1,128工程**。工程944〜949でTUMの机のGemma 89枚を完了し、[全景・局所の検索120回答を再計算](018/RESULTS.md#tumの机で工程938と944を比較)。Colabは同じT4でEgoVizの工程1076に移り、前回の26枚分を照合した。PCは工程618で3,893試行まで保存。[残りの集計方法](018/README.md#残りの工程を調べる)で実行中を含めて数える。TPUは[期限を過ぎて起動したバッチ](019/RESULTS.md)の終了を確認し、対話型を別途申請した。

2027年1月2日 20:48 JST　**720／1,854工程を確定、残り1,134工程**。TUMの工程615・616で[60問に対する1,440行の検索順位](018/records/pc-615/)を作成し、元の観測から再計算した。Colabは[工程944の86枚と次の40試行](018/records/sg021-tum-g-20270102-y1/)まで照合。PCでは[工程618の2,344試行](018/records/pc-618/prefix/)まで記録を確保。KaggleはEgoVizの続き `sg018-stage-ego-20270102-b2` を第1版で受理。

2027年1月2日 20:19 JST　**718／1,854工程を確定、残り1,136工程**。KaggleのT4を各2基使った2バッチの7区分を回収。全景・局所の335組、推論8,204件を確認した。[Qwenの3区分と検索結果](018/RESULTS.md#kaggleの2バッチで段階生成を検証)を照合して18工程を追加した。途中の4区分は未加算。Colabの工程944は[x2の85枚と次の19試行](018/records/sg021-tum-g-20270102-x2/)まで照合。PCではTUMの順位再計算616とEgoVizの618を実行中。

2027年1月2日 19:05 JST　**700／1,854工程を確定、残り1,154工程**。[箱の動画で変化点と等間隔の45枚ずつを比べた工程762〜765](018/RESULTS.md#工程762から765までの同数比較)が終了。両モデルで合わせて160回答をGitの記録から再計算し、保存結果と照合した。PCではEgoVizの工程618とTUMの順位計算615、Kaggleでは2バッチを実行中。Colabは[工程944の83枚と84枚目の35試行](018/records/sg021-tum-g-20270102-x1/)まで照合し、同じT4で後続を実行中。

2027年1月2日 18:39 JST　**696／1,854工程を確定、残り1,158工程**。[TUMの全景と局所の比較](018/RESULTS.md#工程613と614でtumの全景と局所を比較)で工程613と614が完了。1,185枚に対する30,568試行から処理結果9,480件を照合した。CPUは順位計算の615、PCのGPUはEgoVizの618を実行中。Colabの944は[w2の82枚と次の54試行](018/records/sg021-tum-g-20270102-w2/)まで保存した。[Kaggleの2バッチ](018/HANDOFF.md)は4基のT4で処理中。

2027年1月2日 14:25 JST　**694／1,854工程を確定、残り1,160工程**。工程613は[PCで27,391試行](018/records/pc-613/prefix/)、工程944は[Colabで74／89枚と75枚目の30試行まで](018/records/sg021-tum-g-20270102-u2/)を照合した。Kaggleは[2バッチを4基のT4で継続](018/HANDOFF.md)。[T4の再利用時の待ち時間](021/README.md#同じt4を引き続き使う場合の待ち時間)を記録し、[L4とT4の固定144件の比較手順](022/README.md#colab-l4との比較用の追試手順)を公開した。L4の同条件の速度は未測定。

2027年1月2日 12:21 JST　**694／1,854工程を確定、残り1,160工程**。[Kaggleの2バッチ](018/HANDOFF.md)は4基のT4で並行実行。PCは[25,882試行](018/records/pc-613/prefix/)、Colabは[72枚と次の10試行まで](018/records/sg021-tum-g-20270102-t1/)を検査した。[実験023](023/)でTUMの71枚の応答を画像別に照合。末尾反復を伴う上限到達868件中865件を早期検知し、正常終了2,498件には強い警告がなかった。これは終了前の検出可能性を検証した再生で、推論時間の短縮は未測定。

2027年1月2日 9:08 JST　**694／1,854工程を確定、残り1,160工程**。KaggleのGPU枠更新後、[EgoVizとTUMの2バッチ](018/HANDOFF.md)を第1版で受理、どちらもスケジューラーで実行中。PCは[工程613の23,265試行](018/records/pc-613/prefix/)、Colabは[工程944の69/89枚、3,378試行](018/records/sg021-tum-g-20270101-r1/)まで検査した。70枚目を途中退避したが正式な台帳には未加算。実験023は[EgoVizの追加検査](023/ego-summary.tsv)と[文字情報の反復](023/text-summary.tsv)の対象を分け、警告だけで打ち切らない運用を維持。

2027年1月2日 6:21 JST　**694／1,854工程を確定、残り1,160工程**。工程613は[PCで21,066試行を保存](018/records/pc-613/prefix/)。T4の工程944は[p2までの3,157試行](018/records/sg021-tum-g-20270101-p2/)を検証した。89枚中65枚と66枚目の35試行まで保存し、q1を処理中。[実験023](023/)は模擬サーバーとの通信で警告が応答終了前に届いた。現行の測定では警告による停止は実施していない。[追試用の照合](018/README.md#全景と局所のペアを追試する)に、画像を1枚ずつ再生成して元のJPEGと比較する手順を追加。

2027年1月2日 0:31 JST　**694／1,854工程を確定、残り1,160工程**。PCの工程613は[16,622試行を保存](018/records/pc-613/prefix/)。T4の工程944は[l2](018/records/sg021-tum-g-20270101-l2/)までに2,606試行を公開し、m1で59枚目を処理。[同時稼働時間](022/RESULTS.md)と[生成中の反復を早期に見つける方法](023/)を公開した。実験023は既存出力の再生で、現在の推論は従来どおり4,096トークン上限で継続。

2027年1月1日 20:06 JST　**694／1,854工程を確定、残り1,160工程**。PCの工程613はQwenの推論を終了し、[全12,440試行とGemmaの先頭474試行](018/records/pc-613/prefix/)を公開。ColabのT4では[工程944のGemma j1](018/records/sg021-tum-g-20270101-j1/)で54／89枚、2,328試行まで保全してj2を続行。両方のグラフが正常だったのは9枚。45枚は少なくとも一方が不完全で、正解率は判定していない。[引き継ぎ](018/HANDOFF.md)で、工程1076をColabの次の候補としてKaggleの割当案から外した。

2027年1月1日 15:56 JST　**694／1,854工程を確定、残り1,160工程**。PCの工程613はQwen 6,381試行を公開。T4の工程944は[Gemma g2](018/records/sg021-tum-g-20270101-g2/)の41枚と42枚目の28試行まで公開し、h1で再開。別枠の[実験022](022/RESULTS.md)で同じ144件の応答時間を比較した。公開した応答原本と、全景で回答が変わった箇所も確認できる。

2027年1月1日 13:41 JST　**694／1,854工程を確定、残り1,160工程**。工程613はQwen 3,539試行を退避。3,538件が正常で1件は無効。工程944は[Gemma f1](018/records/sg021-tum-g-20270101-f1/)の38枚と次の画像の10試行を公開し、同じT4で続行中。[共通の64枚を比較](021/README.md#同じ画像で全景と局所が不完全になった理由)すると、TUM 38枚のうちGemma 31枚、EgoViz 26枚のうち22枚で、物品抽出の生成上限が分割の最深部でも解消しなかった。再集計は `python -B -S -X utf8 experiments/021/matched_limits.py --git`。最新の累積値は[Colab・Kaggleの区間履歴](021/continuations.tsv)と[PCの試行台帳](018/records/pc-613/prefix/)を確認。次のGPU割当候補とCPUでの順位検証は[引き継ぎ](018/HANDOFF.md)に記載した。

2027年1月1日 11:27 JST　**694／1,854工程を確定、残り1,160工程**。PCの[工程610と611](018/RESULTS.md#工程610と611で箱の全景と局所を比較)が終了。箱の60枚で両側が正常だったのはQwen 20枚、Gemma 15枚。284試行と報告書、復元した1,722ファイルを確認した。PCは工程613でTUMの1,185枚に移行。区間の照合は `python -B -S -X utf8 experiments/018/local_prefix.py 613`。Colabでは工程944のe1を実行中。

2027年1月1日 11:12 JST　**692／1,854工程を確定、残り1,162工程**。[工程482](018/records/pc-482/closed/) が終了し、箱の全570枚で両モデルの直接生成・再判定とDINOの出力がそろった。[集計](018/paired/box-path-counts.tsv)と[R6の対応表](018/paired/box-r6.tsv)を参照。PCは工程610・611で全景と局所を比較中。Colabは[工程944のd2](018/records/sg021-tum-g-20270101-d2/)で31／89枚と次の画像の9試行を回収し、T4でe1を実行中。

2027年1月1日 8:05 JST　**691／1,854工程を確定、残り1,163工程**。工程482の510枚の直接生成が両モデルとも終了。[先行60枚と合わせた箱の全570枚](018/RESULTS.md#箱の動画570枚での直接生成)で、R1-Gでは123枚に関係が残り、R1-Qは0枚。R2-geoで座標から推定した収納関係は373枚に出た。実際の収納先の正否は未確認。PCでは同じ工程482の候補再判定が進行中。[工程944のb2](018/records/sg021-tum-g-20270101-b2/)は26／89枚と次の画像の22応答を含め累計1,388件を回収し、ColabのT4でc1を実行中。各工程は途中分を完了数に含めない。

2027年1月1日 5:21 JST　**691／1,854工程を確定、残り1,163工程**。[工程1363〜1368](018/records/sg021-tum-q-20270101-g1/) はTUMの机の映像89枚、Qwenの順不同での新規推論、検証、検索と再計算を終了。K2との比較で生成本文が1,738／1,738件一致した。[入力順と検索の結果](018/RESULTS.md#工程1363から1368までの順序比較)には失敗と空のグラフも区別して記載した。Colabは同じT4で工程944のGemmaをKaggleの保存地点から再開。PCは工程482の箱の物品を処理中。最新の確定点は[区間別の記録](021/continuations.tsv)と[引き継ぎ](018/HANDOFF.md)を参照。

2027年1月1日 1:20 JST　[工程1363のd1](018/records/sg021-tum-q-20270101-d1/) で35/89枚と次の画像の21応答まで確定。c2の未回収分は加算していない。同じT4のd2で続きを処理中。PCの[箱の最初の200枚](018/RESULTS.md#工程482の先頭200枚で反復の集中を確認する)では直接生成197件に自己参照の反復があった。

2027年1月1日 0:07 JST　[工程944のKaggle T4](018/records/sg018-stage-tum-20261231-a4/)で、23枚に加えて次の画像の6応答を保存。継続元はa4。工程1363は[ColabのT4](021/README.md)で、23枚を回収したb1に続いてc2が稼働中。工程482はPCのGPUで並行中。確定685／1,854工程。開始期限を過ぎた[TPU](019/RESULTS.md)は別枠。

2026年12月31日。実験020の[Colab実機試験](020/README.md)で、Gemma 4 E4Bの10枚すべてがKaggle CPUと同じ生成トークン列になった。L4はワーカー全体で185.59秒。v6e-1、v5e-1は作成後の照会で割当を確認できず、速度は未測定。実験019と020は1,854工程の外で記録する。

2026年12月31日 21:51 JST　[工程478〜481](018/records/sg018-rank-ego-20261231-a1/) がKaggle CPUで完了。8動画、80問の検索16,000件・順位2,560件と1,897バッチの記録を照合した。[質問ごとの比較](018/paired/ego-r6-queries.tsv)でDINO追加の前後を追える。計685／1,854工程、残り1,169工程。PCの工程482はQwenの先頭75枚まで保存。

2026年12月31日 20:00 JST　[工程477の全件](018/records/pc-477/closed/)と[617の局所比較用入力](018/records/pc-ego-local-a1/)の検証を終え、681／1,854工程が確定。残り1,173工程。19:56にPCで工程482を開始。[R6の比較](018/paired/refinement-common.tsv)は8動画915枚のうち、両モデルでDINO追加の前後とも正常な192枚と、各段階で対象外になった枚数を分けて読む。

2026年12月31日 15:45 JST　工程477のQwen再判定が915枚で終了し、Gemmaの再判定へ移った。Qwenの1,861要求で正常1,852件、出力上限7件、コンテキスト上限2件。[DINOを追加する前後の対応表](018/paired/refinement-r6.tsv)は両方正常な画像で既存の関係が残ったかも比較できる。正否は未判定。

2026年12月31日 11:22 JST　[短時間の継続](018/records/sg018-stage-tum-20261231-a3/)が終了。TUMの944は23/89枚、1363は12/89枚まで進んだ。再開時はこのa3の結果を指定する。PCの工程477はQwen再判定325枚分まで公開。いずれも途中で、完了は679／1,854工程のまま。

2026年12月31日 11:02 JST　作業再開後、工程477のQwen再判定と並行して[工程1102の登録を照合](018/records/pc-r5-a1/)。計679／1,854工程、残り1,175工程。4組の計画と2,100枚分の画像・要求の対応が一致した。R5の予定8,400件は推論済みの件数に含めない。工程477終了後に、478〜481の検索追試、482の箱の全フレーム化、617の局所判定用入力作成へ進む。

2026年12月31日 10:42 JST時点　[実験018の引き継ぎ](018/HANDOFF.md)に現在地と再開手順を集約。678／1,854工程の完了を照合し、残りは1,176工程。工程477でQwen・Gemma各915枚の自由記述と直接生成、[EgoVizの全80問の比較](018/paired/ego-direct.tsv)まで保存した。進行中のQwen再判定は先頭150枚を公開。Gemma再判定も含めて工程477全体の終了までは完了数に加えない。[実験019](019/RESULTS.md)のTPU診断は別集計。

2026年12月31日 8:09 JST時点　実験018で670／1,854工程の完了を照合した。PCの477はR0・R1の対でQwen全915枚、Gemmaはクリップ単位で533枚まで公開した。直近の[131枚の内訳](018/RESULTS.md#egovizの131枚で直接生成と検索を比べる)は660・661の再計算をGitから確認した。残りの画像と再判定を含む477全体は引き続き未完了。[実験019](019/)はTPUの割り当てとGemmaのJAX推論を試す別集計。CPUの対照を含めて原表の完了数に足さない。

2026年12月31日 5:50 JST時点　[実験018](018/)の追補台帳で664／1,854工程を確認。Kaggleの段階認識はTUMの机でQwenのK2と等間隔用の追加分、EgoVizの1動画でQwenのK2を終え、保存済みの応答から検索も追試した。PCの477はQwenの直接生成を完了し、Gemmaと残りの再判定が進行中または未着手。途中の工程は完了数に含めない。後続の最新件数は `python -B -X utf8 experiments/018/verify.py` で確認する。

次回のKaggle実行では、TUMの944と1363は[机の動画の2回目の結果](018/records/sg018-stage-tum-20261231-a2/result.json)から、EgoVizの1076は[EgoVizの2回目の結果](018/records/sg018-stage-ego-20261230-a2/result.json)から再開する。元画像・モデル・直前の実行IDとZIPのSHA-256を確認する。TUMの938・1531、EgoVizの1070は完了済み。

2026年12月30日　TUM 6本とEgoViz 8本のDINO検出と検索の保存・照合が終了し、原表と合わせ632工程に到達。[検索の追試](018/)はGit管理内のグラフから実行できる。PCの工程477とKaggleでの段階認識は別集計とし、部分結果を完了数に加えない。最新の完了数は `python -B -X utf8 experiments/018/verify.py` で再計算する。

2026年12月30日　工程472の分析用記録を維持したまま、[実験017](017/)で473〜476を完了。[実験018](018/)でPCとKaggleの並列実行を開始した。[追加の完了工程](018/completed.tsv)には成功を確認した番号だけを記録する。順序は前後する。

[集計と例](RESULTS_IN_PROGRESS.md)と末尾の最新の時刻付き記録を参照。途中の表は記録時点の状態。現在の進捗はイベントと実ファイルを突合する。

## 開始時の状態

- 2026年12月15日 09:32 JST。実写素材をネットから取得し、合成データを併用。人手審査、独立した収納実写の全条件は未済。新しい状況は末尾へ追記。
- C:\SceneGraph でGPU用実行器を使用する。監視は `Get-Content .local/scenegraph-jobs/development-01/events.jsonl -Tail 3`、各 run の checks・tasks・attempts.jsonl と summary.json を実物照合。停止後の再開は `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。同じキューが生きていれば追加起動しない。次の子プロセスから保留するときは .local/scenegraph-jobs/development-01/pause を作る。
- GPUはRTX 4070 Laptop 8188MiB、開始時0MiB、空きディスク約167GB。開始時に本実験の実行プロセスなし。旧40枚から再集計を確認。test分割から4群各15枚を確保。入力と正解の保存先は015/datasetとそのevaluation。独立推論は未実行。
- 016の公開実写としてTUM RGB-Dの6本を取得（016/tum_sources.json）。室内・机・収納家具の撮影。現物正解や映像間の時系列は仮定しない。合成fixtureの台本を実測に含めない。

## 開始時の工程表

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

### 2026-12-15 10:14 JST

- 015 blank-v1 全45件正常。[保存値](015/measurements/blank-v1.json)。単色3枚×10語の単語別DINOは0.30で29/30要求が枠を返した。Q/G物体列挙と同時生成は0件。自然画像の誤検出率への外挿を禁止。gold-dev40-v1 は待機。
- 016 synthetic-pilot-v1 のDと単独Q/Gは104試行中100正常、Qの打切り2、形式不備各1、検証64件未実施。[DINOと単体](016/measurements/synthetic-pilot-v1-base.json)。public-rank-v2 は82件正常、再計算照合済み。[検索結果](016/measurements/RETRIEVAL.md)。
- box-k2-v1 のDは10:10:07終了。60コマ540件正常、残り720件。R2の4条件240応答の元記録から照合。[時刻と枠](016/.local/box-trace-v1/index.html)は `.local/sgg-env/Scripts/python.exe -B experiments/016/timeline_review.py box-k2-v1 experiments/016/.local/box-trace-v1` を2回実行して一致。「箱」は基準48/60コマ、低しきい値51/60。box-requery-v1 は準備2件を完了、時刻制限18.967秒で追加3,150件を展開。[再検索](016/REQUERY.md)。
- 016 の実写補助比較では登録済み36問と別表現36文、9方式の648順位列を CPU で生成。順位ハッシュ 5519c0d1c17cdc1de029b52883639170d41cb27e0f79d26ceaee0c12537c830c。別プロセス `.local/sgg-env/Scripts/python.exe -B experiments/016/independent_media/probe_eval/score.py probe-v1` で照合。人手確認は0、機材と現物を確認した24場面には含めない。
- development-01 の親5136は tum-pilot-v1 のverifyG実行中。直近95試行、上流不成立11、未実施20。次は ego-pilot-v1 のD、gold-dev40-v1。[予定](development-01.txt)と `.local/scenegraph-jobs/development-01/events.jsonl`、子プロセスの終了と各 summary.json を照合してから `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。同じ処理の重複起動禁止。

### 2026年12月15日 10:29 JST

- 015 [2物体固定の診断](015/DEVELOPMENT.md)は160/160正常。正しい方向の回収は0～6/40、逆転9～18。追加の方向対照480要求を登録。CPUテストは015が52件、016が13件、補助検索8件と追加検出11件は別に成功。
- 016 [TUM6枚の検証](016/measurements/PILOT.md)は終了。126件中97正常、8失敗、依存失敗21。Ego初回8枚は72/168。登録済み[実写補助試験](016/measurements/PROBES.md)の9条件、[分割](016/measurements/chunks-v1.json)、[自動変換](016/measurements/translation-rank-v1.json)の128トークン比較を実施。translate-probe-v1 は288件中252正常、36打切り。10:14の5519c0…は complete.json のハッシュ。順位列自体は3aedc4dce2a0907f0e01562bc770811d306f0651c6c86ca4c676d41070e441e5。実写補助試験は人手審査0件。
- CPU親11496、子13012は11本から毎秒1枚を符号化中。停止を確認した場合の続きは `.local/sgg-env/Scripts/python.exe -B experiments/016/probe_video_index.py video-index-v1`。各12枚を保存し時刻と画素を照合して再利用。ログは `.local/scenegraph-jobs/video-index-v1.log`。公開資料を5収録追加。016/storage_mediaの頭部44枚と手首10枚を照合し、GPUキューへ追加。
- GPUのscene-v1 はDが324/324正常、全756件中432未実施。box-requery-v1 は起動記録のsys未読込でD開始前に停止。旧設定は凍結、修正版は box-requery-v2 として起動。10:28:48 Dが125/570、I5・I6合計残3,025。キューは1段ずつ予定を再読込。次は storage-v1、translate-long-v1、direction-v1。再開は親6656と実子の終了・ログ・重複なしを確かめて `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。実行中に追加計算が可能でも、GPUは多重起動しない。

### 2026年12月15日 10:54 JST

- 015 [dog-horse-v1](015/DEVELOPMENT.md) 4件を再実行し、異なる2語が同じ対象に反応する例を再現した。方向の対照は480件中180件正常を確認。範囲の[点検表](015/coverage_plan/)と独立試験用の[test_extensions](015/test_extensions/)を追加。独立審査は未了。
- 016 [30件の公開映像資料](016/MATERIALS.md)。storage-v1 は486/1134、[15問の初回](016/storage_media/RESULTS.md)60件と[追試](016/storage_media/FOLLOWUP_RESULTS.md)120件を照合。box-requery-v2 のDは570/570終了、QとGの2,580件は未実施。[箱の呼び方と時刻](016/measurements/BOX.md)と[動画の表示](016/.local/box-trace-v2/index.html)を追加。K2未選択の510枚はbox-gap-v1の入力まで検査。OCRは9領域×4条件36件と追加180件を実行。
- [補助検索](016/measurements/PROBES.md)の512トークン設定と[閲覧ページ](016/.local/probe-view-long-v1/index.html)を追加。11本の毎秒索引3,089枚を作成。video-search-v1 と video-search-long-v1 の各432列を保存・再計算。再集計は `.local/sgg-env/Scripts/python.exe -B experiments/016/probe_video_rank.py score video-search-long-v1 --translations translation-rank-long-v1`。全可視区間の評価は未済。
- 016 [対象範囲](016/coverage_plan/reports/v2/REPORT.md)、[合成の失敗分析](016/synthetic_eval/)に別表。現物照合済みの独立撮影0/24、独立質問0/240。GPU親6656の開発キューは direction-v1、次は region-read-v1 と box-gap-v1。再開は `.local/scenegraph-jobs/development-01/events.jsonl`、各runのsummary.json、現存プロセスを照合し、停止していれば `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

### 2026年12月15日 11:12 JST

- 015の direction-v1 は追加480/480正常、元160件と照合。F/Pの読込漏れで推論後に自動集計が停止し、保存物を[専用の読込処理](015/role_replay.py)で2回再集計した。[方向の結果](015/DEVELOPMENT.md)。主語の説明でGemmaの切り出しは正例3→17、Qwenは6→3。再実行は `.local/sgg-env/Scripts/python.exe -B experiments/015/role_replay.py`。推論済みの段階は再投入しない。
- 016 [毎秒の映像検索](016/measurements/VIDEO.md)を再採点し[432の順位と時刻を再生するページ](016/.local/video-view-v1/index.html)を作成。ブラウザーからのローカル閲覧は未確認。[文字の位置を与えた180件](016/measurements/READING.md)の再計算一致。動画のOCRは親16300がvideo-ocr-v1を処理中、11:12時点で2,585/3,089。標準エラーにTesseract内部の矩形エラーがあり、値を要点検。
- [2モデル合意](016/local_compare/reports/tum-r6-v1/REPORT.md)、[候補の絞り込み](016/pruning/RESULTS.md)、[順逆対応](016/track_compare/README.md)、[履歴と時刻の検査](016/storage_history/RESULTS.md)、[合成の補助診断](016/synthetic_ablation/RESULTS.md)を追加。AI仮注釈、合成、実際のモデル出力を区別。人手による正解判定は未了。
- 不足場面を補う3Dは8種×3配置×3時点×2視点。試作render3d-v1は棚と箱内の位置ずれを発見して取り下げた。内壁・底・高さを全144枚で確認したrender3d-v2はCPU親10124で描画中。12/144枚にマスクと画素照合の記録あり。停止を確認してから `.local/sgg-env/Scripts/python.exe -B experiments/016/render3d/generate.py render3d-v2`。終了後は同じコマンドに --verify を追加。実物の独立撮影や人手判断と区別する。
- 開発キューは親19868で再開。tum-local-v1 のGを実行中、次はr22の6枚、box-gap-v1を続ける。キュー70段。停止後は `.local/scenegraph-jobs/development-01/events.jsonl` とプロセス・各runの保存結果を照合し、先行処理が終了済みなら `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026-12-15 11:35 JST　実写の追加照合と3D全配置

- [素材](016/MATERIALS.md)の方針を更新。公開30収録、写真38枚、015用60枚、合成図288枚に加え、3Dの8種×3配置×3時点×2視点144枚を生成。144枚全てで整合を再確認。全654個体中597個体、物品513点中456点が1画素以上投影。非表示は不在の根拠にならない。旧出力の改行欠落を検出し、個別記録とのバイト一致を確認して canonical のみを新規作成。[質問240問・別表現・画素](016/render3d_queries/README.md)と[入れ子の検索試験](016/measurements/THREE_D.md)を参照。
- [不在ラベル監査](015/negative_audit/RESULTS.md)で旧40枚の既存負例候補50組のうち1組に正例注釈あり、49組未確定。[公開11動画の文字検索](016/video_ocr_rank/RESULTS.md)と[全景・切り出し](016/measurements/LOCAL.md)を再計算。人手審査と独立した24場面は未達。
- render-pilot-v1 78/126、67正常・6不正・5打切り。r22の5問で個体1位は6条件全て0。台本の正しい印字・親を与えると5/5。全配置の台本対照2,400検索を2度照合、原文で個体120/120、厳格な経路105/120、集合の先頭39/48。正解を使って検索処理を診断した値。現実のモデル値と区別。倉庫と入れ子の追加撮影54枚のうち倉庫T2の18枚は完成、残り36枚は生成中。
- 実行キュー86段。親19868で box-gap-v1 の510枚×9条件を処理中、11:34時点で2,925/4,590。次は box-temporal-full-v1、order-v1、render-v1、extra-views-v1。計画変更後の読み込みを確認。停止時はプロセス、.local/scenegraph-jobs/development-01/events.jsonl、該当runのsummaryと生出力を照合し、旧プロセス終了後に限り `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。3Dの再検証は `.local/sgg-env/Scripts/python.exe -B experiments/016/render3d/generate.py render3d-v2 --verify`。

## 2026-12-15 11:52 JST　全コマの検出、履歴検算と追試

- [中間報告と根拠へのリンク](RESULTS_IN_PROGRESS.md)。3Dは144＋54枚が完成、[追加の撮影](016/render3d_queries/RESULTS.md)による可視性と、[正しい個体と辺を与えた1,200件の診断](016/measurements/THREE_D.md)を再計算。誤った参照時刻を使った joined-v1 は棄却し、v2で全基準の一致を確認。独立実写0/24場面、0/240問。
- [実写の箱](016/measurements/BOX.md)で box-gap-v1 のD処理4,590件正常、その他の予約6,120件は未実行。K2の60枚と合わせて570枚、通常・低閾値の14組を集計。照合は `.local/sgg-env/Scripts/python.exe -B experiments/016/replay_temporal.py box-temporal-full-v1 --full` で17ファイル一致。単発でボトルの候補が増えたが、手元に見える例を確認。[再判定](016/bottle_check.py)は41枠×8通りの328件を事前登録。終了後に `.local/sgg-env/Scripts/python.exe -B experiments/016/bottle_report.py --publish`。[人手用資料](016/bottle_review/README.md)は未記入。
- [モデル分離の監査](015/isolation/README.md)では smoke-v1 の単体14・併用22を再構築、dev8は基礎136件を照合。dev8の4,868要求と288グラフは未実行。[独立時の仮台帳](015/preflight/README.md)は5,360行を照合。凍結ファイルは作成せず、独立の推論は未開始。実装済みの[独立追試用実行器](015/test_extensions/README.md)を使う。BUD3は開発8枚で36条件すべてを対象に変更、--plan-only の確認済み。
- キュー87段、親19868で order-v1 実行中（11:51時点28/72）。次は render-v1 残り138枚、extra-views-v1 全54枚、bottle-check-v1 のQとG、入れ子の単語別・タイル、dev8リンク計算。プロセス・events・各runのsummaryと直近のattemptを確認。停止時の再開は先頭の手順。order-v1 完了後に `.local/sgg-env/Scripts/python.exe -B experiments/016/order_eval/evaluate.py --publish` 、同じCLIの --check。3Dの通常検出は[全144枚の採点](016/render3d_eval/README.md)、[DINOの脱落診断](016/render3d_eval/DINO_LOSS.md)と検索のrank、scoreへ進む。

## 2026-12-15 12:01 JST　属性順完了、可視マスク付き公開実写

- [出力項目順](016/measurements/ORDER.md)は新規72要求と基準24要求を別集計。派生54正常、6形式不備、12打ち切り。実写・合成の送信内容を再照合。入れ子でGemmaの両方の順序変更では収納辺13/66、物品と名称0/20。正式な原応答を上書きしない。
- [YCB-Video](016/household_media/README.md)から物体注釈付き実写3場面各8枚・240マスクを抽出して検証。公開33収録。21問と別表現21文を固定し、[商品検索](016/measurements/HOUSEHOLD.md)・[可視枠の採点](016/household_eval/README.md)の対照を再現確認。実写の検出と検索の値は未計測、独立した現物確認と人手審査は未着。
- GPU開発キューは100段、親19868。render-v1 D は138枚中37枚付近。次は追加54枚、ボトルの再確認、YCB-Videoの5語彙、入れ子単語別・タイル、dev8の推論。別途CPU集計を待機中。保存先は render3d_eval/reports/detectors-144-v1、同 dino-loss-144-v1、measurements/search3d-all-d-v1.json と household_eval/reports/d-v1。再開時は実行中プロセス、キュー、各要求・試行とファイルの有無を確認する。未完の推論の再開は冒頭の手順。

## 2026年12月15日 12:13 JST　3D全24配置でのDと検索、実写のボトル候補の再確認

- [3Dの集計](016/measurements/ALL_3D.md)。基準144枚のR2-D・低しきい値・上限12・幾何規則で7,680検索を照合。追加54枚の別角度と検出生得点648,000件も再現。名称・印・親などを与えた19,200件、部屋情報を付けた対照、質問ごとの欠落も再照合。全経路0/120問、撮影情報と机の規則で通常3/120。独立実写での成績ではない。
- [ボトル候補](016/measurements/BOX.md)328要求を再検証、Qwen完了164、Gemma完了100・打切り64。512トークンの328件を別登録。撮影された手と物の区別を人が審査する[画面](016/bottle_review/README.md)を用意済み。
- 102段の開発キュー。YCB-Videoの5群のうちcommonとkindsのD終了、onekind処理中。次はproducts・oneproduct、商品検索、ボトル上限変更、3D個別語・タイル、015 dev8。5群の後に016/household_eval/audit.py all --check d-v1、016/household_phrase.py rank → score、016/household_ambiguity.py household-search-phrase-v1 をCPUで待機。再開時は先に実プロセス、保存先とチェック結果を確認する。

## 2026年12月15日 12:26 JST　商品名の比較、出力上限、採点方法

- [YCBの24枚](016/measurements/HOUSEHOLD.md)で5語彙のD処理1,536要求が完了。5群×3条件と生得点再処理3条件の2,520順位を再現、[画面](016/.local/household-view-d-phrase-v1/index.html)は全選択肢と112参照を単体試験。1語で省略される文字閾値は household_decode.py で復号。一般名と商品名に共通の6語を2群で測った144組は復号一致。再生は同資料の手順。全8コマの同一性は[追跡の比較](016/household_tracks/RESULTS.md)を参照。
- [ボトル上限変更](016/measurements/BOX.md)で512の328要求のうち327完了・1打ち切り。64と512で共に完了した264組はすべて回答同じ。選択・原応答・時間を再検証した。3Dの[名称の選び方](016/render_tracks/LEXICAL.md)では先頭が同一の枠でも全候補の対応で指標が動く。先頭単独の照合を追加。
- [016の進捗監査](016/coverage_plan/reports/progress-01/REPORT.md)は12:15時点。開発270行中72行に該当出力。独立24場面、独立質問240問の達成は0。追加の[前後再検索の起点](016/i5_bridge/README.md)は720組中51組で候補を固定。1コマしかない起点をK2完了とみなさない。
- 108段キューで3Dの1語ずつ・タイル、次に015 dev8-v1の関係判定。拡張3Dの照合は `016/render3d_eval/variants.py --family extended --runs render-single-v1 render-tile-v1 --require-complete --save extended-r22-v1`、保存済みなら `--check extended-r22-v1`。その後YCBのQ/G単体と同じ150領域の全景・局所を追加。household-recheck-v1は全600要求登録、Dで候補だけまとめた対照は採点・再現済。I5の縮小版362件もキューに追加。進行中なら二重に起動しない。

## 2026-12-15 12:47 JST　単語、倉庫、入れ子の検証

- [実写8枚の棚・書籍](016/measurements/BOOKS.md)。追加のOCRは192/192処理を2回。初回の採点器変更で停止した履歴を保持。2回目はTSVと全264順位が元の出力に一致。追加168順位も照合。単語の位置検索は最大4/24。正解位置の切り出しを使った[9,216回の診断](016/books_oracle/README.md)とは分ける。倉庫は[LOCOの6枚](016/rack_media/README.md)で公式299枠、算出質問12問と人手用の候補12問を別に準備。合計は33収録と単独写真52枚。
- [3Dの一覧の再採点](016/measurements/set-order-v1.json)は9,956項目を再生。検索1位と時刻順の取り違えによる差142件はすべて正解情報などを与える診断。学習モデルによる一覧の完全一致は0/48のまま。今後は render_set_order.assess を使用。[r22の追加7条件](016/render3d_eval/reports/extended-r22-v1/REPORT.md)完了・照合済。
- 015 dev8 はQの関係工程中。GPU直列キューは116段、Q→G→組立後に evaluate_core、isolation/replay、readiness/isolate、readiness/review_edges、review_human の順。既存の dev8-v1.json、dev8-packet 等がある場合は保存し直さず照合。次は本棚・倉庫のD、日用品の単体と候補の再確認など。起動中は二重起動しない。
- CPUとの数値比較用に、本棚と倉庫を計216推論＋168後処理で別登録。初回 cpu- はCUDAが見えたため検査で停止。cpu2- の初回は読込中の異常終了を記録。下記の順で読み込むと同じ台帳の中断箇所から進んだ。最初の物体検出は再試行成功。生データは 016/runs/cpu2-*/raw。GPU本試験とは混ぜない。PIDと更新日時を確認して中断時だけ再開する。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B -u -X faulthandler -c "import sys;sys.path.insert(0,'experiments/016');import torch, transformers; from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor; import cpu_detection as c;c.main()" run
& $p -B experiments/015/readiness/check.py --live
~~~

## 2026-12-15 12:56 JST　棚の隣接と収納先を分離

- [隣接と親](016/measurements/NEIGHBORS.md)は4条件×144枚、棚・本棚の36枚について乗せ替えや見切れへの診断も実行。再生とテスト8件が一致。低しきい値の隣接209→597組は同じ647提案を対応し直した差。間の品を飛ばした50組を保留できた条件も、実写での指標とは区別する。
- 015 dev8-v1 のQは2,434件（全景48、局所2,378、記述から抽出8）が正常。Gが進行中。組み立てまでは288グラフの人手評価を始めない。自動進行は126段、倉庫・書籍・日用品の採点と再検証も追加。[追加の組合せ比較](015/factorial/README.md)の候補と実測を区別。
- 016のCPU2実行は倉庫の共通語彙54/54、物流10語一括30/30が完了。1語ずつの84件を処理中、次に書籍216件。GPU実行とは別記。下記は各条件が揃った後に照合。book_regions の出力はCPU2専用とGPU専用で分ける。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B experiments/016/book_regions.py rank --cpu2
& $p -B experiments/016/book_regions.py score --cpu2
& $p -B experiments/016/devices.py rack
& $p -B experiments/016/devices.py book
~~~

## 2026-12-15 13:04 JST　倉庫の小物を分割して再検出

- 初回のCPU2共通語彙と物流語一括は完了。低しきい値で位置のみ16/299件と17/299件、種類も拡張辞書で対応した短辺32px未満はともに0/58件。1語ずつの出力を待って3群を再照合する。倉庫の写真別の出力は [rack_eval](016/rack_eval/README.md)。公開枠がない物や倉庫の実在庫は判定対象外。
- [追加の撮影範囲](016/measurements/rack-windows-plan-v1.json)は6枚の元画像を片辺60%の窓で4分割、30%で16分割した計120枚。全範囲を隙間なく覆う。共通語彙600・物流一括120・1語ずつ1,200の計1,920要求、後処理720件。2閾値と、全体・各分割・併用の7種、同名・同義語・同義語と切断枠除去の3通りで元画像に戻す。組み合わせは126条件×6枚。追加位置・間違った個数・件数が同じでも物が違う例を分ける。テスト5件とCPU2全景2群での対応を確認。実測はこの時点で未開始。
- GPUキュー130段。015ではQ全件・Gの2枚以上完了、次は残りのGと組立、審査と照合。開発8枚の元集計を保存後に下記を実行。1枚の動作確認用では36条件の再計算・5テストを検証済み。保存済みなら照合だけにする。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B experiments/015/core_tables.py dev8-v1 --save
& $p -B experiments/015/core_tables.py dev8-v1
& $p -B experiments/016/test_rack_tiles.py
~~~

## 2026-12-15 13:28 JST　開発8枚の固定36条件を完了、実写の単体処理を継続

- 015 dev8-v1 の台帳 6,308/6,308 件が正常終了。うち再利用570。全288グラフ・関係4,868要求を2経路で原本から照合し、[正例の集計と比較](015/DEV8_GRAPHS.md)も再計算一致。4,868の内訳は全景96、局所4,756、文章16。QwenとGemmaで単体の物体検出にDを追加して全ペアを判定しても選択正例は0→0。[審査準備](015/readiness/.local/dev8-packet/blind/index.html)は700件、開発8枚・延べ1,335辺、審査済0件。別の生成経路と案件一覧・HTMLのバイト一致を確認。独立試験と費用比較は未了。
- [倉庫の実写](016/rack_eval/README.md)で全3語彙×4条件×6枚のCPU・GPU各72件を再照合。GPUの1語ずつ低閾値は261候補で42/299、短辺32px未満は0/58。個数が合ったのに物が違う例は[中間報告](RESULTS_IN_PROGRESS.md)。[日用品の文字追跡](016/household_text/RESULTS.md)は1,080行・OCR4,404件を再生して照合した。長間隔で同じ語が読めた正解の両端0/885組。
- [書籍](016/measurements/BOOKS.md)のGPUの9検出設定×11文字認識×2対象範囲×3順位処理×24問を再照合。最大4/24。CPU側は1語ずつが進行中。完了後に book_regions.py rank --cpu2 と score --cpu2、devices.py book を実施する。
- キュー135段。現在は 016/household_run.py common Q G。冒頭でQwenの説明とグラフがともに上限4096に達した。初回グラフは完結した132辺の全てが自己参照、同じ辺が最多37件。失敗を維持し、3収録で各先頭1枚を取り、短い指示・反復抑制の24要求を追加。015の実際の候補で向きの追試69件も別登録。今の処理を二重に起動しない。ログが止まったら .local/scenegraph-jobs/development-01/events.jsonl と当該runの tasks.jsonl、attempts.jsonl、servers の進捗を突合する。

## 2026-12-15 13:37 JST　CPU2の全再推論・照合終了

- 016 CPU2は 216/216 要求、168/168 後処理。初期の失敗を別に保存。実写倉庫・書籍の全入力でCPUとGPUの両方の生配列を確認。[書籍](016/measurements/BOOKS.md)のDINO領域を優先する比較で、14,256件すべてでCPUとGPUの採点結果が一致。切り出しの実読取は別途照合中。
- 015 [元の予測枠での向き](015/pair_roles/README.md)では主比較6条件×8枚を初回の生応答と照合。重複を除く対象23要求でQwenは逆4・別述語6・空2、Gemmaは逆8・別述語3・空0。別述語を逆向きに返した場合も空と区別する。正しい方向0。正解に照らして組を選ぶ追加69件は独立評価や通常処理の入力に戻さない。
- 直列キュー139段、016の日用品24枚の説明・単体グラフを進行中。続いて単体検索・照合、015役割の追試、倉庫分割、[要求のキー順の診断](016/schema_order/README.md)、反復対策、日用品の再確認へ。キー順診断は先頭3コマ×2モデルの既存出力に対し18要求を登録。4096トークンを超えたものを正常な空出力と見なさない。

## 2026-12-15 13:48 JST　書籍の再読と進捗台帳の版を照合

- [全画面と切り出し](016/book_dino_read/REPORT.md)を各2,799件、2回実行。1語ずつ棚用の低閾値で全枠の再読9/24、書籍だけ7/24。全画面4/24。巻号で増分なし。画像処理の警告24件を除いた再集計も確認。位置・転写の一致数の変化は[集計](016/book_dino_read/warning-effects.json)に残した。
- 015の進捗監査が素材指示追加によるGOAL.mdの差分を検出。旧版と[署名](015/coverage_plan/history/initial/sources.json)を保存し、署名差分がゴール文だけと確認。開発・独立の対象母集団と要求TSVが不変であることを照合。新版 pending-v2、dev8-core-01 を再照合し、coverage_plan 14件、readiness 10件のテスト合格。独立試験の凍結は行っていない。
- 実行は日用品24枚のQwen後半。Gemmaも同じ設定で続け、失敗と空を別々に判定。進捗は静的な報告を上書きせず下記を実行。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B experiments/015/readiness/check.py --live
& $p -B experiments/015/readiness/check.py --check pending-v2
~~~

## 2026-12-15 13:56 JST　日用品の自由記述とグラフの照合

- Qwen単体でR0とR1の各24枚を撮影コマ単位で再生。[応答の診断](016/measurements/household-failures-Q-v1.json)は打切り17・12件。R1は正常でも空10件、残る2枚で17枠・公開注釈との位置一致5件。最初のキーは24件全てedges。打切り12件のうち11件は読み取れた辺が全て自己参照。キー順の影響を別の試験で調べる。
- [画像を選ぶ試験](016/measurements/household-frame-Q-v1.json)は21品×2方式×5検索で210行、各2表現一致。商品名優先の自由記述で先頭9/10問、対象収録内の最後の画像0/15。グラフの文字では5/10、5/15。位置を採点しない条件。全画像を全問に返す対照は最後15/15、注釈外の組に48/48回答。2種のテスト計8件が合格。
- 実行中はGemma同24枚。142段のキューで単体の検索、失敗診断、位置照合のあと、015の向きの追加69要求と倉庫の分割へ続く。単体の集計が終わり次第、下記で再検査。直列のGPUは追加起動しない。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B experiments/016/household_failures.py both
& $p -B experiments/016/household_frame.py score Q G
& $p -B experiments/016/household_eval/audit.py common --conditions R1-Q R1-G --check common-r1-v1
~~~

## 2026-12-15 14:01 JST　日用品の単体検索と位置を再集計

- 016 [追加の公開実写と合成](016/MATERIALS.md)は実写33収録＋52枚、合成486枚。[第2版監査](016/coverage_plan/reports/progress-02/REPORT.md)は13:57まで。独立実写の現物台帳24場面と人手審査は未完了。
- [日用品](016/measurements/HOUSEHOLD.md)で自由記述と一括グラフの全96要求、商品句など5検索×21品×2モデル×2方式、位置を扱う検索168条件問を照合。GemmaはR0正常23、R1正常13・不正9・打切り2。R0では商品名優先で最新画像14/15、R1では最新画像4/15、最新の物体位置まで一致1/15。Qwenは0、5、5。同一収録で別の缶を拾う例を記録。別の[回収処理](016/household_salvage/README.md)は主成績に混ぜない。テスト9件と回収側12件、表示切替2,688件を点検。生出力・採点結果は上記13:56の手順と下記で照合する。
- 015の追加69要求中Qwen36件が正常。Gemmaは進行中。次の工程は役割の採点、倉庫の120切り出し、追加の項目順と反復対策。自動実行中は同じ処理を起動しない。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B experiments/016/household_clock.py
& $p -B experiments/016/household_view.py d phrase solo
node experiments/016/test_household_view.cjs household-view-d-phrase-solo-v1
~~~

## 2026-12-15 14:04 JST　予測枠を使った向きの追試69件を完了

- 015 [元23要求と3つの変更](015/pair_roles/README.md)を生応答から再現。打切り・再試行なし。役割説明でGemmaは指定正例0→7/11、Qwenは0→0/12。A・Bの交換だけならGemmaは2/11、Qwenは4/12。元の順に役割を説明したGemmaの1件で自己参照を除いた。正例に対応する7枚の追加診断。
- 016 倉庫の全1,920推論と720後処理を台帳へ展開し、共通語彙から開始。完了後は自動で結合・全景との照合、項目順と反復の検査へ移る。次のコマンドは照合用。倉庫の再集計はキューで同じ段階を終了後に行う。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B experiments/015/pair_roles/probe.py score dev8-roles-v1 --verify
& $p -B experiments/016/rack_tile_score.py score
~~~

## 2026-12-15 14:13 JST　検索の順位と費用の診断

- [再復号の順位](016/render_phrase/RESULTS.md)は既存19,200件と採点結果を再生し、一対一の競合による不一致と、先頭だけの個別点検を分離。[費用監査](016/cost_audit/README.md)は日用品1,632試行と取得時点の5群のファイルを照合。A01の後続の併用条件は未集計。
- GPU直列は全144段。倉庫の共通600・物流一括120要求と後処理480件完了、物流個別の1,200推論と240後処理を実行中。次は結合と採点、[辺の送信順](015/pair_schema/README.md)92件を追加し、日用品の生成診断へ。倉庫の全条件比較と閲覧は出力が揃ってから照合する。
- CPUの別処理は日用品24コマ・7条件・1,971観測から1,013切り出しを照合中。事前登録した文字422件、画像検索用短文21件。再開時は既存過程を確認し、未完のときだけ同じ run を再開する。確認先は016/runs/household-rank-solo-v1の台帳。独立素材・人手審査の達成ではない。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B experiments/016/household_rank.py solo
& $p -B experiments/016/household_rank_score.py solo
~~~

## 2026-12-15 14:22 JST　倉庫全126条件と日用品7条件での検索

- 016 [実写14動画の入力](016/frame_inputs/README.md)全16,862コマを復号して照合。保存2,610枚と随時復元14,252枚。K2と順不同のK4は各2,100枚、同じIDと時刻の復元を点検。全コマのモデル推論は未了。
- [倉庫](016/measurements/RACK_WINDOWS.md)で追加DINO推論1,920＋後処理720件正常。126×6の順位と2辞書で得失1,512件を再生。全範囲の同名抑制、個別10語・低しきい値の位置と種類は42→72/299。短辺32画素未満0/58。確認画面は2回生成してバイト一致、4,536通りを単体検査。生得点に戻って確認中。
- [日用品の検索](016/measurements/HOUSEHOLD_RANK.md)はCPU144要求成功、1,764順位表×4手法、選別追試56,448件を再生。DINO商品語の個別検出とSigLIPでの画像選別で、得点順の先頭位置15/15、新しい順で最後の位置13/15、未注釈11/48に提示。テスト10件。画像特徴の再推論ではなく保存特徴からの順位再計算。SigLIPの設定IDの警告と実入力の検査を記録。
- 015 辺の先頭項目変更でQ48件が完了、G処理中。直列キューは149段。混合条件にも日用品の順位・選別・表示を追加。再開は冒頭の手順で、結果の確認は次を使う。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B experiments/016/household_select.py solo score
& $p -B experiments/016/rack_window_pairs.py
node experiments/016/test_rack_window_view.cjs
~~~

## 2026-12-15 14:24 JST　関係を主語から書く条件を照合

- 015 [順序だけを変えた試験](015/pair_schema/README.md)で新規92/92件が正常終了し、元と合計184応答を照合。主語先行で正答の得失はQwen16件獲得・1件喪失、Gemma12件獲得・2件喪失。後者で自己参照5辺を除外。変更前後で問題のない応答だけの場合も報告した。
- 日用品の項目順を切り分ける18要求の追試を自動実行中。実際の台帳は 016/schema_order/.local/household-schema-v1。次に反復、日用品の候補別再検査を行う。正解枠で項目順を変えない再実行との対照も準備中。正解を使わない通常のグラフとは別。直列キューが動いている間の再実行は不要。

~~~powershell
& .local/sgg-env/Scripts/python.exe -B experiments/015/pair_schema/schema_probe.py score --verify
~~~

## 2026-12-15 14:29 JST　収録を指定しない検索と物体の出力順

- 016 [3収録をまとめた検索](016/measurements/HOUSEHOLD_RANK.md)は10,584件の再生と3テスト合格。検索対象10品で1位の位置が合ったのはDINO商品語＋SigLIP画像選別で10品、該当収録の集合と各先頭枠まで合ったのは7品。元の収録別条件での5,292件も[別のコード](016/household_rank_review/README.md)で照合。
- [日用品の出力順](016/schema_order/README.md)は元の6件に追加18要求のうち正常15・不正2・打切り1。残り21枚の2条件×2モデルは84件登録と設定再生まで。キュー155段のうち現在は日用品3枚の反復対策を実行中。次は候補150件×2視点×両モデルの再確認と検索、次に出力順の追加84件。要求と応答の保存先は016/schema_order/.local/household-schema-rest-v1。現在のキューと次の実行を突合してから再開する。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
& $p -B experiments/016/household_global.py solo score
& $p -B experiments/016/schema_order/run_household.py verify
& $p -B experiments/016/schema_order/remaining.py check
~~~

## 2026-12-15 14:32 JST　反復対策の監査を修正し、600要求の再確認へ移行

- 016の反復24件が正常18・打切り2・不正4で終端。旧監査がrepeat_last_n=128を再構成できず停止。実行ログ、スクリプトと計画を保持し、[専用監査](016/household_repeat_review.py)で元と合わせて36件の要求と応答を照合。設定の欠落と送信値の改変を拒否するテスト含め3件合格。[結果](016/measurements/HOUSEHOLD.md)を再計算。短い指示でQwenはグラフ3件全て正常空、反復抑制では位置5/15、辺0。
- 旧ディスパッチャの終了を確認後、14:31:55 JSTに同一キューを1回再開。修正版で監査と再集計の正常終了を確認。日用品150候補×2視点×2モデルは600登録、Qwenから進行中。キュー157段。候補の検索、015の[正解枠での順序対照](015/gold_schema/)、016の残り21枚の順序確認へ。未実施は実写の独立評価を含む。まず自動処理のイベントと次の台帳を読む。

~~~powershell
Get-Content .local/scenegraph-jobs/development-01/events.jsonl -Tail 3
Get-Content experiments/016/runs/household-recheck-v1/tasks.jsonl -Tail 1
& .local/sgg-env/Scripts/python.exe -B experiments/016/household_repeat_review.py score
~~~

## 2026-12-15 14:36 JST　倉庫6枚の小型枠、日用品の追加対照

- [倉庫](016/rack_small/)は元126条件と追加48条件を再生。小型58枠のうち、位置が合う生候補54件、元のしきい値を通過0件。0.05超・指定語と同義語で22件、左側予測837個に対して正解71個。9テストを確認。原本と別に保存。再現は `.local/sgg-env/Scripts/python.exe -B experiments/016/rack_small/audit.py`。
- 日用品の再確認600件中Qwen 300件の応答正常、Gemma進行中。次は台帳と出力照合。保存したSigLIPを使い、同じ150枠に対するカタログ21語の最大類似度と、各視点でQwen・Gemmaとの多数決、SigLIPに1者以上が同意、両VLMが同じ商品名の時のみそれを優先する対照も測る。開発データでの追加分析とする。位置で先に対応した固定枠での名前比較と、日本語での検索成功を分ける。キューの再開先に変更なし。

## 2026-12-15 14:41 JST　日用品の未回答原因の追試

- Gemmaの一部が512トークンで打ち切り。起動は --reasoning off だが回答欄が空で別欄に出力がある例を実ログで確認。全600件の初回結果を維持し、[追加72件](016/measurements/HOUSEHOLD_LIMIT.md)を別試験として登録する。全景と切り出しの両方で各3群×4件、変更なし・上限増加・予算ゼロ。途中結果104件の別ディレクトリで計画72行を二度組み立て、重複0、送信0。単体試験3件と、固定枠14方式の4試験に合格。SigLIP 150枠に同率1位なし。
- 164段のキューを再検証。再確認600件の後に商品名・投票の再集計、追加の要求登録、015正解枠160件、016グラフ21枚、追加72件、本棚と倉庫が続く。未到達を実績に含めない。再開時には `Get-Content .local/scenegraph-jobs/development-01/events.jsonl -Tail 3` と `Get-Content experiments/016/runs/household-recheck-v1/tasks.jsonl -Tail 1` を確認する。

## 2026-12-15 14:43 JST　再集計と全コマ対照をキューに反映

- [開発用再集計](015/dev_reports.py)で015の開発8枚の検出・36条件と表のバイト一致を再確認。40枚ではDX直後に検出を保存し、追加試験まで終えた後に再照合、固定条件・追加試験の二度の採点、分離監査と二要因の審査準備へ進む。40枚の推論はまだ待機中。
- 016の箱の全570枚中、K2の60枚を除く510枚はDINOのみ済み。追加で予約済み6,120件のQwen・Gemmaと再確認を実行する段を末尾に入れた。日用品の14方式の候補と根拠にも[閲覧用の出力](016/household_vote_view.py)を追加。175段の入力で重複なし。再確認は450件終端、残り150件の時点。次は送受信照合と日本語検索。再開前の確認先は前項と同じ。
- 再集計の確認は `.local/sgg-env/Scripts/python.exe -B experiments/015/dev_reports.py dev8-v1 core` と末尾を `detector` にしたもの。

## 2026-12-15 14:44 JST　取り出し後の過去検索

- [収納の履歴検査](016/storage_replay/README.md)の表と、u05の24.1秒時点でx・yの直接確認時刻が分かれることを再現。AIの仮注釈による86時点の試験。5本の経過10問×4条件で最終観測とほか1枚の引用は初回2・事後分類1。次は画像を共通にして前後の根拠を求める対照。日用品の再確認460件以上が終端。実写独立と人手の判定不足は継続。
- `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/storage_replay/run.py --query u05 x 24100000000` と同じコマンドで x を y に替えたもの。全表の照合は --query 以降を外す。

## 2026-12-15 14:52 JST　箱内30枚と日用品の照合完了、015順序追試へ

- [日用品の再確認](016/measurements/HOUSEHOLD_RECHECK.md)は600試行、正常553・打ち切り47。送信と応答を再生し、14方式×4条件×21問、全収録と最後の位置を再集計。再現のコマンドは同報告に記載。追加の上限72件は登録済み。
- [実写](016/MATERIALS.md)は33収録、静止画52＋30枚、合成486枚。箱の中の写真で150回のDINOと90出力、270件の割当の再計算が完了。正しい位置と数量がそろうのは12件上限の1枚だけ。再照合は `.local/sgg-env/Scripts/python.exe -B experiments/016/bin_media/bin_eval.py both`。独立実写の現物照合は0/24。
- [015の二要因の開発例](015/factorial/pilot/RESULTS.md)を記録。試験コードの40枚での再適用と[収納の根拠の追加40件](016/storage_replay/prompt_trial/)を含めて183段。015の正解枠160件に移行。次は採点、016残り21枚、上限、収納の順。現在位置は `Get-Content .local/scenegraph-jobs/development-01/events.jsonl -Tail 3` で照合。

## 2026-12-15 14:56 JST　015正解ペアの出力順

- [gold-schema-v1](015/gold_schema/README.md)の新規160/160件が正常、元80件を含む240応答と集計を再照合した。再送では変動0/80。主語先で正解Q6→16、G3→20。両方とも新たな逆向きが2件。物体の提示順が影響する可能性があり、方向診断の入替え条件に同じ変更を加えるための準備へ。再現は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/015/gold_schema/gold_probe.py score --verify`。
- 016の残り21枚×両モデル×2条件を実行中。進み具合は `Get-Content experiments/016/schema_order/.local/household-schema-rest-v1/tasks.jsonl -Tail 1`。上限変更の72件・根拠の40件・本棚などが後続。

## 2026-12-15 15:02 JST　2種類の提示順と箱内のカウントを追加

- 016の順序変更84要求中57件が終端。次は照合後に[015で両物体を入れ替えた80件](015/gold_cross/PROTOCOL.md)、016の上限72件、収納根拠40件。未実施は到達時に台帳を突き合わせる。
- 追加の箱内写真30枚で[直接の個数とグラフ](016/bin_media/graph_compare/)を比較する計画390行を展開。DINO代表30行は前計算を照合して再利用。Q/G単独と再判定の上限360要求を本棚・倉庫の先行試験の後に実行。合計192段を確認。再開時は最新イベントと稼働中プロセスを確認し、既存処理が残る間は再起動しない。

## 2026-12-15 15:09 JST　016の21枚と全24枚の検索

- [順序試験](016/schema_order/README.md)の追加84件は正常77、打切り1、不正6。元を含め126件を照合し、採点と再生に成功。全24枚の6条件×4検索×21品名を再計算し、元の検索結果と一致。位置回収と品名検索は同じ傾向にならない。再生は同README末尾。
- 015の入替80件を実行中。次に[箱内の未使用20配置](016/bin_counts/holdout/)で既存の5問い合わせ×40枚を実行する。最初の30枚で[条件を固定](016/bin_counts/README.md)。この20配置は開発用の別標本である。キュー193段。稼働時は `Get-Content .local/scenegraph-jobs/development-01/events.jsonl -Tail 3` で動作とログを確認する。

## 2026-12-15 15:10 JST　正解ペアの提示順×出力順

- [追試80件](015/gold_cross/README.md)は全て正常終了、再照合済み。通常と逆順の両方で成功する画像は主語先にするとQwen 0→15、Gemma 1→18枚。再現は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/015/gold_cross/cross_probe.py score --verify`。
- 箱内の別標本40枚を実行中。その後はGemmaの上限72要求、収納の時系列の根拠40要求。実写の別標本は同じ配布物内であり、独立した現物正解と分ける。

## 2026-12-15 15:11 JST　箱内40枚の初回を隔離し、別の試験を再開

- bin-wisdom-transfer-v1 は実行器が採点側の archive.py を取り込む際、プロセス内で CUDA_VISIBLE_DEVICES が空になった。DINOの初回31件が全て「Invalid device id」で失敗、raw.npz 0件。15:10:30に転送試験の子PIDとコマンドを照合して停止した。D要求200中31失敗・1件中断（台帳runningのまま）・168件未開始。採否120件中18件は上流失敗・102件は未開始。位置や個数の評価は行わない。原記録は 016/bin_counts/holdout/.local/runs/bin-wisdom-transfer-v1 と .local/scenegraph-jobs/development-01/094-ba01998c83.log に保存。過去実行を保全し、同じ40枚に実行器を分離した別版を用いる。
- 旧キューの終了を確認し、該当行のみ外して15:10:46に1回再開。親18768・子22596で household-limit-v1 の実推論とGPU利用を確認。実行中は `Get-Content experiments/016/runs/household-limit-v1/tasks.jsonl -Tail 1` とキュー履歴を確認し、再起動しない。

## 2026-12-15 15:11 JST　修正版を再登録

- 新規プロセスで bin-wisdom-transfer-v2 を読み込み、採点器・archive・torch を未読、CUDA_VISIBLE_DEVICES は読み込み後も維持、写真の入力署名が初版と同じ a1d74e39… と確認。既存推論を途中で止めず、上限の追試・採点の後に修正版を予約した。確認は `.local/sgg-env/Scripts/python.exe -B experiments/016/bin_counts/holdout/transfer.py check`。運転時は出力先末尾 v2 の attempts.jsonl を確認する。

## 2026-12-15 15:17 JST　上限対照を照合し、別配置で再開

- [Gemmaの上限対照](016/measurements/HOUSEHOLD_LIMIT.md)新規72件は正常64、打切り8（全て変更なし）。元24件を含めて再採点結果が一致。再計算は `.local/sgg-env/Scripts/python.exe -B experiments/016/household_limit_score.py`。追加の276件は未実施。全景と切り出しを別の独立例にしない。
- 40枚でV2の実GPU動作と正常出力を確認。V1は不採用の記録として保持。次はどのコマを引用したかを調べる収納40件、本棚、倉庫と箱。確認は `Get-Content .local/scenegraph-jobs/development-01/events.jsonl -Tail 3`。

## 2026-12-15 15:18 JST　40枚の再計算終了

- [別配置](016/bin_counts/holdout/README.md)の bin-wisdom-transfer-v2 は15:17:09に320/320件が正常終了。DINO 200要求と120件の処理結果。V1の失敗は合算しない。箱内の候補選別の採点は別に確認。実験016の[実写と合成](016/MATERIALS.md)を33収録、静止画122枚、合成486枚に更新した。重複視点と現物の独立性は別に管理する。
- キューのスクリプト署名を突き合わせると98/193段が終了。段数は推論件数や予定実験の割合を表さない。次の根拠引用は `Get-Content experiments/016/storage_replay/prompt_trial/.local/ordered-v1/tasks.jsonl -Tail 1` で確認。

## 2026-12-15 15:20 JST　追加の箱内と収納の根拠を再照合

- [20配置の結果](016/bin_counts/holdout/RESULTS.md)は標準設定の全位置と個数の一致0→4/40枚。再計算と3,240比較を照合。[根拠の追試](016/storage_replay/prompt_trial/README.md)は40/40応答正常、対象の最終直接と別の出来事の両方を引用2→6/40。時間順の全終点はそろわず。再集計は `.local/sgg-env/Scripts/python.exe -B experiments/016/storage_replay/prompt_trial/score.py`。
- キュー101/193段終了の時点。本棚8枚のR0・R1に着手。 `Get-Content experiments/016/runs/book-common-v1/tasks.jsonl -Tail 1`。次は倉庫6枚、箱内30枚。本棚の採点には後続の確認要求も必要。

## 2026-12-15 15:25 JST　上限変更の未使用分を予約

- [追加比較](016/limit_extension/README.md)は元の300件から先行24件を引いた276件に予算0を適用し、残りの打切り39件は上限延長も測る。新規315件。先行分の再計算を避け、4通りの使い方を比較。事前登録済み。キュー197段の署名と重複を点検。進行中の本棚、倉庫と再確認の後に上限変更、その次に本棚の確認と採点を先行させ、箱のグラフ比較に続く。未実施の条件を削っていない。
- 再開前に `Get-Content .local/scenegraph-jobs/development-01/events.jsonl -Tail 3` と各実行台帳の終端を照合する。

## 2026-12-15 15:36 JST　71台帳の監査と本棚の単体試験

- [進捗03](016/coverage_plan/PROGRESS03.md)は15:32時点の71台帳と追加の写真を照合。開発270行中、指定工程の出力が一部でもあるのは72、補助だけ78、該当実験未確認104、残り16は台本・撮影不足・登録のみ・未接続。実写独立の231行は未確認。進度の百分率はこの件数から求めない。
- book-common-v1 は104/168終端、DINO関係72と単体32。Qwenの自由文8枚中7枚打切り、グラフ8枚の応答は正常空。Gemmaの各8件は正常、計106ノード108辺（正解数ではない）。倉庫の単体と再確認が進行中。`Get-Content experiments/016/runs/rack-common-v1/tasks.jsonl -Tail 1` で確認。両方の親が確定してから同じ写真で[順序追試](016/photo_order/)を行う。201段のキューで重複なし。後続の015開発40枚の候補生成と検出採点は、箱30枚のグラフ比較より先に移動。

## 2026-12-15 15:46 JST　倉庫の単体と再確認が終端

- [倉庫の採点](016/rack_eval/reports/gpu-graphs/REPORT.md)を保存し `.local/sgg-env/Scripts/python.exe -B experiments/016/rack_eval/evaluate.py gpu --graphs` で再照合。共通条件は正常88、打切り8、不正3、上流失敗27。共通のDINOから再確認しても位置5件で変化なし。位置と左側の数量の完全一致0。倉庫の上流失敗を空の認識の成功に含めない。
- 全体のスクリプトを照合し106/201段が終了。日用品の上限315件は `Get-Content experiments/016/limit_extension/.local/limit-extension-v1/tasks.jsonl -Tail 1`。上限の後は本棚再確認・採点と本棚倉庫の順序比較、開発40枚の候補へ進む。

## 2026-12-15 15:53 JST　同一コマでI0〜I4の違いを照合

- [日本語検索の比較](016/index_compare/README.md)でTUM 6枚、EgoViz 8枚、同データ内の箱60枚を使い、108索引・3,960行の全順位と生出力を再検証。5試験合格。I1〜I3で元の最終時刻質問を答えた扱いにせず、候補の検索と分離。
- 後続のEgoViz、箱、TUM全編、EgoViz全編でQ/G終了後に保存と照合を追加。209段中106段が終端。日用品の上限延長39件は全て正常。残り276件の推論予算をゼロにした条件が進行中。前節と同じ台帳で追跡。

## 2026-12-15 15:55 JST　候補順位と撮影時刻を照合

- [K2での語・文・画像・融合の比較](016/k2_rank/RESULTS.md)では3,320件の順位を照合。箱の映像で、文字と融合の1位が同じ名に対応した7問中5問は融合のほうが古いコマ。前半のみで抽出をやり直すと融合の先頭が4/10問変わった。未審査。時点を限る場合は抽出工程から制限する。
- 217段の予定にQ/G後の4組の計算と原本照合を登録。既存の同一runのD単独時点は別途退避。

## 2026-12-15 15:57 JST　段階別処理の物品列挙を実行前に修正

- [修正記録と再現](016/STAGED.md)。015用の12件固定語検査が016の物品列挙にかかる不整合を確認。送信バイトと016の判定条件は不変のまま受信処理を分離。試験4件合格、旧runは推論各0のまま保存。新規にQ/G各36行登録。キューの未着手分14行をv2へ更新し、計217段。
- 109段完了時点で追加315件が全件正常終端。保存した4方針の[採点](016/limit_extension/reports/)の再照合中。続いて書籍8枚。

## 2026-12-15 15:58 JST　Gemmaの追加315件を集計・再現

- [全件の上限比較](016/limit_extension/README.md)で4方針の4,704検索と652対応を再計算。切り出しの読み取りは改善しても最終時刻と位置は同数。全景の結果は悪化。初回、先行、今回を含む実測687件。
- 110段終了、本棚で再確認中。進行の参照は `Get-Content experiments/016/runs/book-common-v1/tasks.jsonl -Tail 1`。

## 2026-12-15 16:02 JST　開封と取り出しの追加実写

- [公開3収録](016/nested_media/README.md)を追加。計36収録・静止画122枚と合成486枚。開封3本で[30枚と12問](016/nested_media/gallery.html)を推論前に固定。締切だけで該当9問全ての時刻が合うため、主指標は時刻と収録名を伏せた3本横断。[比較計画](016/nested_lookup/)にDINO版1,248行、同条件を含む全版4,704行。模擬試験5件合格。別途[原本を1秒間隔で検索](016/nested_video/)。
- 110/230段を完了。書籍8枚の再確認後に採点、開封30枚DINOの検出と検索、書籍・倉庫の順序、015の開発40枚へ進む。[段階別処理](016/stage_audit/)のv2採点・照合もキューに追加。監視は `Get-Content .local/scenegraph-jobs/development-01/events.jsonl -Tail 1`。

## 2026-12-15 16:09 JST　日本語で根拠候補を見直す

- [検索画面](016/finder/.local/index.html)と[再構築・検索コマンド](016/finder/)を作成。3,349行、画像161枚、映像21ファイル。AI仮履歴は明示選択に限定。2回目の再構築は全バイト一致、13試験とNodeで7例・130参照を検査。実ブラウザーの表示・映像再生は未確認。
- 110/230段完了。本棚再確認はGemmaへ進行。キューの次は書籍採点と開封動画の検出。

## 2026-12-15 16:14 JST　全編検索で包みと印刷の混同を確認

- [公開開封3本の全編](016/nested_video/)から1秒ごとに1,353コマ。22,291コマの時計と採用分の画素、36検索と分割対照を再現。3本目の末尾の復号警告は保存。[追加168検索](016/nested_cues/)は50文をCPUで符号化、順位と時刻を再照合。携帯ゲーム機の5時点は原画を再確認。再現は `.local/sgg-env/Scripts/python.exe -B experiments/016/nested_cues/cues.py verify`。
- キューは110/230段完了。書籍8枚の再確認でQwen32件が終了し、Gemma処理中。

## 2026-12-15 16:18 JST　本棚の単体・併用を再集計

- [実測600行](016/book_graphs/README.md)を保存し `.local/sgg-env/Scripts/python.exe -B experiments/016/book_graphs/evaluate.py all` で全件照合。168処理のうち正常155、打ち切り7、形式不正6。QwenでDINOの候補を使うと文字被覆が改善、Gemmaでは悪化した。
- 113/230段終了時点で開封映像30枚にDINOを適用中。 `Get-Content experiments/016/nested_media/runs/nested-v1/tasks.jsonl -Tail 1` で処理末尾。続けて開封の検索と本棚・倉庫の出力順序。

## 2026-12-15 16:20 JST　開封30コマのDINOと検索

- [DINO開封資料](016/nested_lookup/README.md)の270処理と1,248行を照合。通常条件183枠、包装3問の先頭が各25コマ同点。低閾値で314枠に増やしても位置・時刻は絞れなかった。再現は `.local/sgg-env/Scripts/python.exe -B experiments/016/nested_lookup/rank.py d score`。
- 117/230段終了。進行中は `Get-Content experiments/016/photo_order/.local/photo-order-v1/tasks.jsonl -Tail 1`、56要求の後に採点と照合がある。

## 2026-12-15 16:30 JST　開封画像の同点と書籍の隣接語を再検証

- [同点の比較と8試験](016/nested_ties/)では切り出しの英語質問で1位が1→3/9問、枠面積の大きい順で上位3件が2→6/9問。[周囲の語と重複除去の14試験](016/book_context/)では巻数の指定枠を拾えても隣の本の語を使う例がある。
- [出力順序の追試](016/photo_order/)の後半。初回の検出条件は変更せず別runで比較中。

## 2026-12-15 16:32 JST　出力順序の照合完了、開発40枚を開始

- [本棚と倉庫](016/photo_order/)で追加56件、再利用28件の採点を終え、`.local/sgg-env/Scripts/python.exe -B experiments/016/photo_order/trial.py verify` で再現。正常68、形式不正9、打ち切り7。
- 121/230段が終了。開発40枚の初期1,680行を登録し、Qwenから処理を開始。`Get-Content experiments/015/runs/dev40-v1/tasks.jsonl -Tail 1` と実行中の子プロセスを確認。続けてGemma、DINOの追加検出、検出採点、その後に箱内30枚のグラフ比較。

## 2026年12月15日 16:49 JST　開発40枚の初回生成終了、DINO検出中

- 015 dev40-v1でQwenは物体40/40、一括40/40、自由記述39/40正常・1件打ち切り、Gemmaは全120件正常。D00からDXを実行中。121/230段完了。終了時にキューが検出測定を自動保存。続いて箱内30枚の比較へ進む。経過は `Get-Content experiments/015/runs/dev40-v1/tasks.jsonl -Tail 1` で照合。
- [旧8枚と残り32枚の比較](015/detector_transfer/)と[不在の照合](015/negative_audit/current/)は開発8枚で再現済み。DINO完了後に `experiments/015/detector_transfer/compare.py --save`、同じコマンドの引数なし、`experiments/015/negative_audit/current/compare.py dev40-v1 --save` と `--check` を実行する。
- [実写の抽出別の比較](016/frame_one/)は36条件149,424行を登録。DINOの1動画で6抽出の全件を照合し、異ラベル競合の360回答を再現。追加のVLM計算は未実施。[履歴検索504通り](016/history_extension/)は保存結果の照合まで終了。独立審査は別。

## 2026年12月15日 16:53 JST　実写14本の一括・段階生成を実行列に接続

- [追加980段の照合](016/frame_one/schedule_jobs.py)と `experiments/015/readiness/check.py --live` で依存関係を確認。実行列は121/1,210段終了。追加のうち784段は検査、集計、再照合。追加予定数と処理済み件数を分け、段数の比から残り時間を換算しない。
- 015開発40枚はD00まで完了し、D01〜D08とV03を処理中。物体のみの一回生成から両端を回収した画像はQwen 30、Gemma 22、D00 28、D00追加でQwen 34、Gemma 32。関係判定は未着手。
- 実行中の処理・箱内30枚・開封30コマの順は変更なし。その直後に箱のK2の先頭1枚で段階生成の試行を照合し、開発40枚の関係判定を先に行うよう順序を変更した。追加試験と独立試験の選定は別工程。最後に残りの実写の抽出別比較へ進む。二重起動しない。

## 2026年12月15日 16:59 JST　開発40枚の要求を事前に復元

- [関係判定の予定](015/detector_transfer/README.md)を展開。27,069件中1件は上流の記述打ち切りで要求を送れない見込み。残る27,068件の相異なる入力は24,936件。開発8枚では4,868件の要求と実記録が一致した。40枚は未照合。
- 121/1,211段終了。D00 40枚の処理完了、D01〜D08・V03は先頭12枚の処理終了。組み立て後の `experiments/015/detector_transfer/links.py dev40-v1 --verify-actual` を追加。実行列にあるため並列に起動しない。

## 2026年12月15日 17:22 JST　開発40枚の検出を再現、箱内写真を処理中

- [015 D00〜D08とV03の検出結果](015/DEV40_DETECTOR.md)。5,040回推論、80再利用、400集約。該当条件の初回結果を保存し、元の台帳から再現。公表不在の整合性と、8枚・残り32枚の内訳を再照合。境界の事後診断は[別表](015/detector_transfer/BOUNDARY.md)。1,440グラフの関係判定は未実施。
- 123/1,211段が終了し、箱内30枚のQwenによる個数・グラフ一括生成を実行中。`Get-Content experiments/016/bin_media/graph_compare/.local/runs/bin-graphs-v1/tasks.jsonl -Tail 1` とディスパッチャのログを確認する。同じ実行列でGemma、両方の再判定、採点と再照合へ進む。
- 追試の準備中。既存のD08の同位置再検出、V03のペア選択を診断し、015の独立60枚とは別に、新規の収納系公開写真で境界補正と冠詞の変更を検証する。

## 2026年12月15日 17:33 JST　公開写真の追加と追試の固定

- [素材一覧](016/MATERIALS.md)を実写36収録・単独写真178枚、合成486枚に更新。Open Imagesの[新しい56枚](016/objects_media/README.md)を再照合。個別127枠・明示不在42組。公式の正負の矛盾0。現物確認付き独立撮影0/24、独立質問0/240は引き続き別扱い。
- [物品検出16条件](016/objects_transfer/README.md)を登録して再照合。1,232要求・896結果、CPUテスト16件成功。開発40枚で保存したD00の生配列400件からも再計算を確認。[関係の句の追試](015/phrase_diagnosis/SPATIAL.md)は2,400件中390件再利用、2,010論理要求を計画済み。両追試ともまだ新規推論前。
- 124/1,222段が終端。箱内の公開写真30枚でQwenの直接個数30件は出力あり、グラフは17正常・13打ち切り。Gemmaを実行中。その後に両モデルの再判定、採点、DINOの収納写真への転用、開封30コマの処理へ進む。0件と未回答の区別を確認。実行記録 `.local/scenegraph-jobs/development-01/events.jsonl` を見る。再開時のみ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026年12月15日 17:54 JST　実際の出し入れ・ふりと時刻締切

- [Perception Test](016/perception_media/README.md)から新規25本。取得、全17,540コマの復号、抽出1,204枚と既存RGBの完全一致0、[注釈の時刻差と1本の末尾例外](016/perception_media/alignment.json)まで確認。016は合計61収録、単独写真178枚、合成486枚。独立実写・人手審査の充足数は増えない。
- [出し入れ試験](016/perception_eval/README.md)のDINO 6,200要求と単体408要求を凍結・再照合。CPUテスト19件通過。併用408件はDINOの結果が揃ってから具体的な候補を固定。GPU未実施。[時刻締切](016/k2_deadline/README.md)で不足する177枚も復元・登録。通常K2後に追加885要求を実行。[独立60枚の準備](015/pretest/README.md)は設定・素材を照合、選定未確定。実験016の[501行の確認](016/coverage_plan/PROGRESS04.md)は17:33時点の資料。
- 126/1,249段終了。箱内30枚の最初の120応答は[再現確認](016/bin_media/graph_compare/failures/README.md)済み。DINO由来30件を加え、Qwen再確認の処理120件中61件が正常・59件は上流失敗。Gemma再確認中。全390件が終端したら報告の保存、バイト比較、初回120件との照合へ。再開は `.local/scenegraph-jobs/development-01/events.jsonl` と実プロセスを確認後、停止時のみ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026年12月15日 18:03 JST　箱内30枚のグラフと候補の再検証

- [箱内比較](016/bin_media/graph_compare/RESULTS.md)390件が終端。DINO参照30、正常200、不正21、打ち切り13、上流失敗126。写真別990件と1,950比較、初回120件の照合を再実行した。[写真・元の応答](016/bin_media/graph_compare/inspect.html)の770リンクを照合。動作の[公開動画25本](016/perception_media/gallery.html)も全17,540コマを再復号し、同じ入力のハッシュを確認した。
- 130/1,249段が完了。次の公開写真56枚のDINOは1,120件中800件以上を処理。進行中の記録は `experiments/016/objects_transfer/.local/runs/objects-v1/tasks.jsonl`。集計と再生成の後は開封30コマのQ/G。上の再開指示を継続し、同一プロセスを二重起動しない。

## 2026年12月15日 18:10 JST　収納用品の検出条件を実測

- [公開56枚](016/objects_transfer/DETECTOR.md)の1,120要求が全て正常終了。生配列との再照合と集計のバイト再現成功。全1,232件のうちQ/G単独112件は別工程。主比較で127個体中52→68、不在ラベルへの候補38→37/42組。追加で[語をまとめる試験](016/objects_transfer/batches/PLAN.md)1,008件を固定して再照合し、[別配置の個数](016/bin_counts/holdout/direct/README.md)80件と共に実行列に追加。
- 開発実行列は133/1,258段終了。開封3本の30コマのQwenから進行中。証拠は `experiments/016/nested_media/runs/nested-v1/tasks.jsonl` と `.local/scenegraph-jobs/development-01/events.jsonl`。次にQ/Gの再判定、検索結果の保存と再照合。前記の通り停止を確認した場合だけ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026年12月15日 18:47 JST　開封の検索と別配置の個数

- [開封実写30枚](016/nested_lookup/ALL.md)の台帳630件が終端。523正常、17打切り、15不正、上流失敗75。全4,704順位と入力・出力・採点の3表を再現。[同点試験](016/nested_lookup/shared_ties/)960順位と[56枚の競合210条件](016/objects_transfer/competition/)の追試を照合。人手による確認は未実施。
- [別20配置](016/bin_counts/holdout/direct/)の直接個数はQ/G全80要求が正常。採点の再現成功。証拠は当該フォルダー内の `reports/bin-wisdom-direct-v1/`。開発実行列142/1,258段まで終了。現在は収納56枚の[複数語の比較](016/objects_transfer/batches/PLAN.md)1,008要求を進行。次は同条件の再集計・重なり照合、015の位置語、016の出し入れ。停止後にログ・プロセスと保存状況を照合し、稼働していない場合のみ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026年12月15日 18:57 JST　検出の語数と合成の高密度箱

- [収納用品の語数](016/objects_transfer/batches/RESULTS.md)1,008追加要求は全件正常。既存1,120件を再照合し、672集約、重なりと公開正解による再集計を検証。[書籍24問の診断](016/book_graphs/diagnosis/README.md)は既存96応答から600順位を照合。前回の[箱内の別配置](016/bin_counts/holdout/direct/RESULTS.md)の全40枚の個別記録を追加。
- [新しい合成箱32枚](016/dense_media/README.md)を取得。20～33個体が見える24枚を含む。可視マスク695個体と非可視1個体を分け、元の画素と24種類のモデル名を照合。合成合計518枚。検出160要求・2,304集約、直接個数と種類別個数128要求の事前照合が終了し、実行列へ追加。実写の独立24場面と人手審査は引き続き未充足。
- 実行列は148/1,266段が終了、015の[位置で選んだ物体ペア](015/phrase_diagnosis/SPATIAL.md)のDINO実測中。次はその再採点、合成の箱、出し入れ25本の順。証拠は `.local/scenegraph-jobs/development-01/events.jsonl` と各実験の台帳。停止時にプロセス・イベント・生データを照合し、未起動の場合のみ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026年12月15日 19:12 JST　句の選択と多数の物体の検出

- 015 [V03追試](015/phrase_diagnosis/SPATIAL_RESULTS.md)2,400論理要求の再現完了。1,980実推論が全件正常、ほか420は既存結果参照・再利用。方向と述語が選択正例に一致したのは3/40。開発40枚の関係推論本体や独立の試験はこれから。
- 016 [開封結果と前後映像](016/nested_lookup/inspect/README.md)、[合成の箱32枚](016/dense_eval/RESULTS.md)を追加。検出160とQ/G直接128が全て正常。検出の2,304集約中39件は座標無効。640件の個数制限を再集計し、6テスト成功。新規[収納用品第2セット](016/objects_replica/media/README.md)は60枚と180枠、1,080要求の照合済み。実験016の素材は公開実写61収録、単独写真238枚、合成518枚。実物の独立台帳と人手審査は引き続き未充足。
- 開発実行列は159/1,271段終了。[出し入れ実写25収録](016/perception_eval/README.md)の検出が実行中。証拠は `experiments/016/perception_eval/.local/runs/uniform-v1/`。次に検出の採点、動作判定への補助入力の固定、第2セットの推論と再現、段階生成、開発40枚の関係判定。停止を確認しイベント・ハッシュ・実ファイル・プロセスと突合してから、未起動の場合のみ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

### 2026年12月15日 19:25 JST　開発14動画の段階別認識と検索

[段階別の検索](016/stage_lookup/README.md)で全景・局所のR1とR5を同じK2 2,100枚、2モデルで比べる。R5を4実行8,400件として先に登録、R1登録28実行のK2部分8,400件と照合した。TUMの既存対照から候補12組、語句480件、I2とI4の順位240件を再現した。CPU8試験合格。R1・R5の実推論全量と全量の検索は未完了。既存の[I5](016/i5_frame/README.md)にも段階別R1の入力を追加し模擬で確認した。各R5の語句提案後、Dの前に空き容量と区画数を点検する。キューは159/1,308工程の終了を照合。追加工程を末尾側に登録したため分母が増えた。

[出し入れ実写25本](016/perception_eval/README.md)はD 2,500件以上/6,200。次は採点と補助入力の固定、収納写真の別60枚、実写1枚の段階別確認、開発40枚の関係推論。生応答は `experiments/016/perception_eval/.local/runs/uniform-v1/`、起動履歴は `.local/scenegraph-jobs/development-01/events.jsonl`。PIDと子プロセス、実ファイル、実行行・スクリプトのハッシュを調べ、停止している場合だけ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。独立実写・人手審査の件数には加算しない。

### 2026年12月15日 19:43 JST　R2とR4のコマ選択を同じ14収録で比較

[箱の570コマ](016/frame_mix/README.md)でDINOの2,850生配列と1,140記録を照合。60枚で7問、570枚で8問に候補を提示。追加は既存のQwen・Gemmaがボトルの有無をともに否定した17.767秒の枠。794件の幾何辺を付加しても提示数は変化なし。[016の追加写真と015の評価の照合](015/source_overlap/reports/REPORT.md)で作者一致の1枚を検出し、[全件と除外後の感度分析](016/objects_replica/sensitivity/README.md)を追試の後に追加した。原採点は変更していない。

14動画の[コマごとのDINO](016/frame_dino/README.md)と[R4](016/frame_mix/plan/summary.json)を登録。DINO新規81,760要求、R4のK2外・再実行は全景一括とグループ全景・局所で101,172レコードを予定。現状は既存の再生とCPU試験で、全数の推論はこれから。キューは159/1,679工程終了。分母が増えたのはこれらの登録と[最終目撃](016/perception_eval/last_seen/PLAN.md)、[根拠確認](016/perception_eval/inspect/README.md)の追加。R5はD前に実際の区画・語数に基づき容量を再確認し、同じ実行内の同一切り出しのみ物理領域を共有する。保存量は[仮定別の試算](016/resources_check/README.md)に追加工程全ての費用を含まない。

次は実写25本の検出（5,450/6,200以上）を完了、最終目撃の順位固定、照合、採点と画像点検、第2セット60枚、段階認識、015開発40枚の関係判定。証拠は `experiments/016/perception_eval/.local/runs/uniform-v1/` と `.local/scenegraph-jobs/development-01/events.jsonl`。再開は起動中のプロセス・ハッシュ・保存記録を照合後、停止している場合のみ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026-12-15 19:54 JST　実写25動画の初回検出と最終目撃

[実測](016/perception_eval/RESULTS.md)の620枚6,200要求すべて成功。4条件2,480出力、1,000検索×3順位を再照合した。単語別の同時一致51/70、最終目撃の1位29/65、3位以内42/65。70動作の画像と公開注釈を確認できる画面を生成。元の比較は候補語と渡し方が同時に変わるため、同じ5語をまとめる620件を別登録した。動作試験の補助408件は元の50語群の候補を固定済み。独立実写評価0/24、独立質問0/240、人手審査未了。

第2群60枚の実写は720/1,080件以上。次は集計・感度分析、5語の対照と再採点、段階認識の検証、015の40枚の関係推論。証拠は `016/perception_eval/predictions`、`016/perception_eval/last_seen/tables`、`.local/scenegraph-jobs/development-01/events.jsonl`。実プロセスと既存の出力を照合し、停止している場合のみプロジェクト直下で `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026-12-15 19:58 JST　実写の第2群の追試と再開

[60枚の追試](016/objects_replica/score/README.md)は1,080/1,080要求成功、240出力を復元、元56枚と新60枚の採点と59枚での感度分析を再確認。追加で2個を拾ったが同じ写真。競合除外は7個を失った。元56枚の追試資料で全件一致の転記2箇所を訂正した。感度分析の保存後、記号を出力する際にCP932で停止したため、ログの出力をUTF-8に変更して未完分から再開。保存済み解析のハッシュは一致し、新規推論なし。別フォルダで再開時の重複防止と同じ文字の出力を検証した。

現行PID 20252→24052、178/1,691段階。次は実写25本5語一括の620件、保存配列と先行14表の再照合、段階認識、015開発40枚の関係判定。動作試験には単語別ヒントの追加408件も登録した。証拠は `016/objects_replica/{record,score,sensitivity}/reports` と `.local/scenegraph-jobs/development-01/events.jsonl`。PIDと引数、最新の出力・台帳で確認し、未起動ならプロジェクト直下で `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026-12-15 20:05 JST　5語をそろえた追試と順位の検証

[一括照会](016/perception_eval/five_score/RESULTS.md)620/620正常、2閾値1,240出力。[同じ5語](016/perception_eval/five_score/tables/search_summary.tsv)の0.30超で一括から単語別にすると、同時一致35→51/70件、1位27→29/65問。先行14表の該当行を復元照合し、全6条件・2締切の順位4,500行を保存した。[ペン診断](016/perception_eval/pen/RESULTS.md)と[裏付けに基づく順位9,500行](016/perception_eval/credible/RESULTS.md)も別途照合。終了時の主な追加規則は1位1増2減。写真群の[失敗と成功の18例](016/objects_replica/comparison/reports/cases.html)も参照。全て開発用。

185/1,694段階まで完了。最初の実写コマのQwenは16/16正常、Gemmaは最初の物体一覧が打切り、分割して処理中。次は実行記録の再検証、015の40枚の関係判定と[追加前の保存](015/core_checkpoint/README.md)。証拠は `016/frame_stage/runs` と `.local/scenegraph-jobs/development-01/events.jsonl`。PID 20252→24052と引数、保存結果を照合し、停止時のみ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026-12-15 20:18 JST　開発40枚の関係判定を開始

[016の開発台帳第5版](016/coverage_plan/reports/progress-05/REPORT.md)では61収録・238写真・合成518枚を検算。先頭コマはQwen 16処理がすべて正常、全景と局所2件とも出力。Gemma 44処理中3件は物品名が閉じないまま打ち切り、両方の最終記録が不完全。[追加の18要求](016/frame_stage/first_retry/README.md)を登録・再確認し、CPUの模擬試行検査に合格。公式Validから別に[動画25本を選定](016/perception_valid/PLAN.md)し、10本取得・復号済み。未使用の実写と質問を人が審査する最終試験は未完了。

187/1,698段階が完了し、`015/runs/dev40-v1/tasks.jsonl` にQwenの関係判定13,535件が登録された。20:18:08時点で270件終了、1件は元工程が失敗、残りは処理中または予定。次はGemmaの関係判定・グラフ作成、元の要求と突合、追加前の保存。元の入力と別の25本の復号・重複検査を並行する。PID 20252→24052、子22384→22192と `.local/scenegraph-jobs/development-01/events.jsonl` を照合し、プロセス停止時のみ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026-12-15 20:29 JST　現在の40枚の後は静止画を優先

ユーザーの追加指示で、継続時は[残りの計画](REMAINING.md)を先に読む。現在の `core dev40-v1 dev40 linksQ linksG assemble` は継続。20:29にQwen 13,535件中1,483終了、13再利用、1前段失敗。Gemmaと組み立ては未着手。続けて要求照合、追加前の保存・再照合、[自動集計](015/still_next/README.md)を実行し、次のGPU処理の直前で区切る。再開後の先頭に静止画の既存19工程を移し、元の予定に削除や重複なし。総工程1,699。計画の確認中は後続の大量実行を開始しない。集計時の `paused` は意図したもの。照合に失敗した場合は `error` として扱う。

[追加実写の公式検証用25本](016/perception_valid/media/README.md)の取得・復号で計86収録、写真238枚、合成518枚。新規の実写25本は18,062コマ、1,237枚の抽出で先行25本との1,489,348組の画像比較に一致・近似候補なし。検出640枚の推論は保留。[実写1枚の全60処理を点検](016/frame_stage/first_audit/README.md)し、[再分割なし・1段・2段の比較](016/frame_stage/depth/RESULTS.md)も保存。3Dの全組み合わせは設計案まで。新しい大規模な追試は追加実行していない。

## 2026-12-15 21:00 JST　作業担当の変更

今後の作業は[残りの計画](REMAINING.md)の **GPT-6.3 Astra / Medium** を標準とする。実際の会話の設定は別途確認し、設定未確認の過去の処理をAstraによるものとしない。現在の推論と完了時の自動照合は同じローカルモデルとスクリプトで続ける。GOAL.md と ROADMAP.md は実験登録時の署名があるため初版の担当者表記を保持した。

## 2026-12-15 23:43 JST　開発40枚の後も静止画を続行

継続の指示を受け、[集計](015/still_next/README.md)を保存し、別プロセスで再照合して、成功時のみ残りに進むように変更。保存済み出力の不一致、停止印の保持と解除を含む3テストに合格。最新の実行順は1,700工程、完了187。23:42にQwen 13,535件終端（再利用1,066、前段失敗1、説明の打切り1）、Gemmaは7,926/13,534終端（再利用495）。これらは要求数であり、正解数ではない。

次は同じPID 20252→24052で関係の残りと組み立て、照合、[静止画の優先計画](REMAINING.md)の計時・追加対照。証拠は `.local/scenegraph-jobs/development-01/events.jsonl` と`experiments/015/runs/dev40-v1`。再開時は予定と実プロセスを照合し、停止中のみ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026-12-15 23:58 JST　収納静止画24枚を固定、DINOの96件を再検証

[静止画8場面](016/still_storage/README.md)は実写16・合成8、[採点・審査用](016/still_storage/gallery.html)の132実写枠と191合成枠、所在等24問・一覧10問・不明2問を固定。実写は公式位置80件、追加仮枠52件で、人手確認は0。DINOの元配列120件から[96出力を照合](016/still_storage/reports/detector/REPORT.md)。0.30→0.20で公式位置15→27/80、合成の厳密な直接関係は1→1/183。候補増と収納先の一致は別。テスト7件が通過した。

[既存336件の照合表](016/still_storage/baseline/units.jsonl)の未終端178件を優先する11工程を、既存の静止画19工程の直後に追加。開発キュー187/1,711完了。23:57に015のQwenは13,535件終端、Gemmaは9,251/13,534件終端。次は残りと組み立て、保存結果の検証、計時。再開時は `.local/scenegraph-jobs/development-01/events.jsonl` と実プロセス、`experiments/015/runs/dev40-v1` を突合して、停止中のみ `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026-12-16 00:04 JST　静止画の分割比較と公開検証の台帳

[入れ子の分割比較](016/scope_grid/README.md)は6画像×72条件を登録。元の2実行に含まれる48出力を含む。別実行の深さ比較は維持し、0.30は0.20の検出配列を利用して必要な分割を再計算する。4テストと設定照合が通過。既存の段階別8工程を静止画側へ移し、新たに81工程を追加。[検証用の実写25本](016/perception_valid/README.md)は640枚の照会7,040件・出力3,840件を登録・照合、動画側に8工程を追加。いずれもまだ推論前。

現行キュー187/1,800完了、015のGemmaは00:03に9,805/13,534終端。次は残りの関係要求、グラフ組み立て、追加前の再集計と計時。`.local/scenegraph-jobs/development-01/events.jsonl` とタスク台帳で停止を確認したときに限り `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。

## 2026-12-16 00:10 JST　独立60枚の評価対象と審査範囲の照合

[独立実行の事前案](015/independent/PROTOCOL.md)で入力60枚、基礎360件、検出660件、固定2,160グラフ、追加2,180出力を検証。重みと実行環境、5項目の束縛、審査対象（固定は全60枚、追加は共通20枚）を確認し、3テスト合格。人手未着のためD07全景とタイル、H05のD枠で再切り出し、T03は探索用。正式な凍結ファイルは未作成。BUD3の開発キャンペーンの読み取り検査は8枚36条件、設定ハッシュ8443f8d4e25f5942aea16499e600c4ff3e4316fd254a375878e6bb80836ba09f。

00:10時点の015開発40枚はQwen 13,535件、Gemma 10,621件が終端。次に40枚を組み立て、保存、再検証、計時、追加対照。全開発報告がそろった時点で[手順](015/independent/PROTOCOL.md)に従い独立側を登録してから実行する。再開コマンドは直前の記録と同じ。

## 2026-12-16 00:13 JST　画像の途中でも処理中の要求を照合

プロジェクト直下で `.local/sgg-env/Scripts/python.exe -B -u experiments/live.py` を実行すると、その時点の工程、実行中PID、要求台帳の終端数、再利用、正常以外の件数、直近の要求と応答時刻をJSTで表示する。読取専用。画像単位のログや段階終了時のsummaryが変わらなくても、要求・応答の時刻が進むかを確認する。工程数の割合は所要時間の割合とは異なる。独立計時は条件ごとの進捗を別に示す。

00:12:55時点でGemma関係10,934/13,534、残り2,600件。直近の応答は正常、PID 24052と22384は稼働。停止や再起動なし。

## 2026-12-16 00:19 JST　収納への適用と再探索の事前規則

[収納向けの適用手順](016/still_storage/TRANSFER.md)を実装。開発40枚の結果を読む前に6系統の規則、候補が不足したときだけ追加で切り出す条件との対応、採点を固定した。テストは両VLM各7方式、三者、同じ処理の再開、前段欠測、選択規則を含む4件合格。開発キューに既存の336出力照合後の8工程を追加し総数1,808。手法の選定と288件の実行はまだ行っていない。

Gemmaは00:18:53に11,646/13,534終端。ログのファイル更新日時と最新の処理時刻は異なることがある。`experiments/live.py` で直近の応答を確認。40枚完了時は `.local/sgg-env/Scripts/python.exe -B experiments/016/still_storage/routed.py freeze` を実施し、`check` で再度照合してから選定台帳を保存する。

## 2026-12-16 00:43 JST　開発40枚の固定36方式を再照合

- 00:35:29にGemmaの関係判定13,534件が全て正常終了。新規12,468件、同じ要求の再利用1,066件。Qwenは13,535件中、新規の正常12,467件と再利用1,066件。記述の打切りによる後段欠測1件、記述からの抽出の打切り1件。00:37:46にグラフ1,440件の処理が終了。組立1,439件、前段欠測1件で、組立済みのうち1件も抽出が欠測。双方とも未回収として残した。D08の形式異常3件は別の検出診断。
- 00:41:33までに[固定36方式](015/core_checkpoint/reports/dev40-v1-tables.md)の保存・再照合と[次の比較の判定](015/still_next/NEXT.md)が完了。各写真に1つ指定した関係の回収は単体の最多がQwen 7、Gemma 5、Qwen検出＋Gemma全景一括とQwen検出＋DINO追加＋Qwen全ペアが各9。全5,140辺の適合率は人手審査前で不明。36方式のどれかで回収した画像は23/40、全てが外した画像は17。再試行の前後で正例の回収数は変わらない。
- [比較画面と増減例](015/still_next/CHANGES.md)を保存し、2,629試行の根拠をたどって再集計とバイト一致を確認した。開発8枚で3テスト合格、両標本の画面で左右切替、絞り込み、画像の読込、幅380pxでの表示を照合。局所環境の `.local/still-evidence/dev40-v1.html` から開ける。再照合は `.local/sgg-env/Scripts/python.exe -B experiments/015/still_next/evidence.py dev40-v1`。
- [収納24枚で試す6方式](016/still_storage/transfer/settings.json)を規則通り固定し、`routed.py check` で288件の台帳と照合。QはB-JQ-PQ、GはB-JG-PG、Q＋GはA-OQ-FG、Q＋DはA-OQD-PQ、G＋DはB-JGD-PG、三者はA-OQD-FG。収納での6方式の結果はまだない。
- キュー193/1,808終了。次のBUD3が00:41:33に開始、最初の2/36条件完了。計時は各方式を個別に起動して開発8枚で行い、別試行の結果を使わない。`.local/sgg-env/Scripts/python.exe -B experiments/live.py` と `.local/scenegraph-jobs/development-01/193-d876d0e979.log` で確認。計時中に同じキューを起動しない。終了後は局所DINO・各単体の詳細・併用に進む。独立60枚は追加条件と分離照合の後。

## 2026-12-16 00:55 JST　向きの失敗を全予測で調べる追試を登録

[開発40枚の失敗分析](015/still_next/OBSERVATIONS.md)にDINO追加で改善した組、置き換えると外した組、同じ生の回答でも方向が変わった組を掲載した。[追試の登録](015/field_order/README.md)は元の物体・入力を照合し、JSONの辺の主語を先に出す場合を比較する。全36方式の変更と、同時生成・再確認の追加対照で1,760グラフ。計27,309要求を登録、説明欠測に伴う未実行1件も含む。登録ハッシュは `ae051ff0a814f9094c803a06ed37031ab7b4e8cd43d1af29f5f79814dc8a270d`。元の応答を再生した全1,760件のグラフ一致、模擬送信、差し替え検知、欠測の扱いを含む4テスト合格。追試の推論はこれから。

キューに10工程を追加し193/1,818工程終了。既存の開発40枚の追加試験の後に単体と全景判定、収納・独立60枚を優先して後半に追加のDINO、全ペアでの連携を実施する。BUD3の独立計時は00:54:55に9/36方式の計測が終了し、10番目のA-D-FGが進行中。S3の±20%に入るかは全計時の後に確定する。確認は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。

## 2026-12-16 02:41 JST　単独計時36方式終了

BUD3は02:37:32に36/36完了。8枚ずつ、起動・終了を含む各方式の実測の合計6,944.5秒。全10,077試行で再利用・再試行なし。実測に対応する288グラフ全てが通常実行の結果と一致した。元の出力に含まれる形式上の問題も再現されており、正答を意味しない。[時間と一致数](015/timing/dev8.md)・[全画像の照合](015/timing/dev8.json)。`.local/sgg-env/Scripts/python.exe -B experiments/015/timing_report.py dev8` で再照合、集計ハッシュ `2c6c899449e56b231ffae63c1efd17c84e0e6699499c5631f7f1bc34ce63450b` 一致。

独立側はQwenの標準A-OQ-PQ（133.7秒）とB-JG-PQ（115.1秒）、Gemmaの標準A-OG-PG（100.8秒）とA-OGD-FG（82.5秒）・A-OQD-FG（87.8秒）の5方式を再計時する。方式ごと1回の計測であり、温度、キャッシュ、並行するCPU処理の影響は未分離。独立試験完了後の比較は `timing_report.py test --save` と引数の `--save` を除く再照合。

キュー194/1,818終了。局所DINO（H09）の工程が02:37:33に起動し、元runの保存ファイルを再確認中。次はX01～X12、併用条件へ進む。実行確認は `.local/sgg-env/Scripts/python.exe -B experiments/live.py` と `.local/scenegraph-jobs/development-01/194-1fc584bfc5.log`。独立側は追加条件・分離検査・2要因の集計後に `experiments/015/independent/launch_plan.py freeze` を実行する。

## 2026-12-16 02:50 JST　局所DINO終了、単体追加試験へ

H09は40枚を走査。照会の発生した29枚を合わせて209要求（Qwenの候補に対して140件、Gemmaに対して69件）、新規192件、同一入力の再利用17件が全て正常。対象となる候補がなかった画像も残す。この時点では関係の改善は未採点。ログは `.local/scenegraph-jobs/development-01/194-1fc584bfc5.log`、dev40-v1のイベント101,203まで。

195/1,818工程終了。02:49:23にsoloQが始まり、X01の自由形式の先頭例でJSONの構文エラーを確認。エラーとして保存し、他のバリエーションを進めている。soloQ・soloG・soloAssembleは同じ工程。続いて併用条件に進む。`.local/sgg-env/Scripts/python.exe -B experiments/live.py`、`.local/scenegraph-jobs/development-01/195-d5d1e650b2.log`、`experiments/015/runs/dev40-v1/attempts.jsonl` で更新時刻を確認する。

## 2026-12-16 06:24 JST　Qwenの単体追加試験を確認

02:49:23～06:19:41、Qwenの40枚・10,960要求を処理。新規9,869、再利用1,091。正常10,874、形式不正39、打ち切り47。X12は1,314件すべて新規。Gemmaは06:19:41に開始。同じキューの工程195で継続中。終了済み工程195/1,818。画像ごとに要求数を動的に決めるため、要求の処理割合と終了画像数を区別する。

[Qwenの保存応答の診断](015/plain_replay/README.md)で元の失敗を保ち、X01の出力項目名だけを統一すると、物体の取り出せた画像が0→29、両端一致が0→27、正例の関係は0→0。形式試験と元の採点は別。追加の打ち切り47件すべてで上限と連続8語の反復を確認。別条件の効果は採点後に確認する。2テスト合格、1,709件の長さの表とX01の40件の再計算が一致。

次は `.local/sgg-env/Scripts/python.exe -B experiments/live.py` でsoloGとsoloAssembleの終了を確認。`experiments/015/plain_replay/replay.py G --save` と `length.py G --save` を実行し、`--save` なしで照合する。続く併用試験の出力と単体の分離を検査する。

## 2026-12-16 09:44 JST　両モデルの単体追加試験の組立終了

Gemmaは06:19:41～09:40:20、40枚で10,006件、新規9,366・再利用640。正常9,965、形式不正41、打ち切り0。Qwenと合わせた追加単体の20,966要求を処理し、09:44:13までに各54条件×2×40枚の4,320グラフ、反復の多数決320件が組立終了。出力の組立終了と、正常な推論・正しい辺とは別に判定する。X12はQwen 1,314件、Gemma 1,206件とも再利用なし。

Gemmaで[形式と長さの再照合](015/plain_replay/README.md)を実施。X01の40件全てにMarkdownの囲みがあり、当初の読み方では形式不正。1つの囲みを外し、source と target など明確な項目名だけを読み替えると物体を取り出せたのは22枚、正例両端一致10枚、関係の回収3枚で、いずれも着用。これは応答を見た後の診断で元の採点を維持する。元の回答・設定と照合したGemmaの長さ表は1,607件で打ち切りなし。形式のテスト4件合格。

196/1,818工程終了。単体組立終了時のイベント176,290、全60,084タスク。併用条件は `.local/scenegraph-jobs/development-01/196-d4dc95cab5.log`、`experiments/015/runs/dev40-v1/checks.jsonl` と `.local/sgg-env/Scripts/python.exe -B experiments/live.py` を参照。全条件の集計は併用の組立後に再照合する。

## 2026-12-16 09:54 JST　単体追加試験の方向と回答を再照合

[118集計と候補順の診断](015/solo_tables/README.md)。先に保存した単体の集計と8,160件の要求・応答を照合し、再計算と4テストが合格。方向別に問うと正例を含む画像はQwen 16、Gemma 18だが、同時に逆も出したものを除くと0、1。方向の選択問題では表示されたBからAが正解の例でQwen 0/12、Gemma 0/5。候補が選ばれる割合、両方向の混在、順序を分けて判断する。

工程196の併用に入る前の台帳の検査中。プロセスの読み込みが増えており二重起動しない。併用後に `experiments/015/summary_solo.py` と `experiments/015/choice_audit.py` を引数なしで正式な集計と照合する。

## 2026-12-16 10:05 JST　併用推論に移行、H09の座標を再計算

09:56:11に保存結果の照合を経てcombineQの推論開始。局所DINO 209要求のうち23件で枠の境界超過、元画像14枚。H09の規則でQwen 10枚、Gemma 7枚の方式入力が不正となる見込み。[局所の境界診断](015/detector_transfer/H09.md)は同じ保存出力から再生成して一致、3テスト合格。事後補正で元のVLMより両端回収が増えたのはGemma 1枚。元の採点と別扱い。

進行は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`（開始記録前の表示、モデル別の処理終了画像数を追加し5テスト合格）。併用後は単体2表の再計算と `experiments/015/detector_transfer/local_boundary.py --check-graphs` を実行し、全80件を照合する。

## 2026-12-16 12:00 JST　Qwenの併用試験が終わりGemmaへ交代

09:56:11～12:00:23のQwenは40枚。イベント176,291～228,920で推論17,771要求（新規12,926、再利用4,845、全件正常）、グラフ1,392件中1,378件を生成。H09の局所DINO 10件、H10のタイル4件は前段不正で欠測。上記の事後補正を元の採点に入れない。12:00:24から同じプロセスでcombineGが稼働。進捗表示の更新エラーはキューのエラーとは別であり、推論と保存の継続を確認。

196/1,818工程が終了。再開時に `.local/sgg-env/Scripts/python.exe -B experiments/live.py` と `.local/scenegraph-jobs/development-01/196-d4dc95cab5.log`、`experiments/015/runs/dev40-v1/checks.jsonl` を確認。併用組立後はキューの再集計・再照合と別に `experiments/015/extra_tables.py --save` と引数なしの照合を行う。全574比較を対象として、両端の新規発見、逆向きを含まない回収、得失を画像単位で確認する。準備中に3テストと単体の初回・採用後197比較ずつで照合。

## 2026-12-16 14:27 JST　開発40枚の併用条件を採点・再照合

12:00:24～14:06:51のGemmaの併用は15,475推論（新規11,122、再利用4,353、全件正常）。グラフ1,392件中1,381件を組み立て、H09の7件とH10の4件は前段不正。14:07:32にモデル間の組立終了。dev40-v1全体はイベント278,253、97,146タスク（新規83,961、再利用13,158、前段不正27）、未実行要求0。正常96,987、打ち切り49、形式不正83、前段不正27。保存資料11,126,718,298バイト。これらは固定・追加グラフと入力・集計などを含む台帳上の件数。

[固定1,440グラフ](015/measurements/dev40-v1-tables.md)、[追加8,104グラフと352件の合意等](015/extra_tables/README.md)を正式集計し、全574比較を初回と採用後に再計算。保存結果と合致、既存の固定集計・単体118集計・選択肢8,160件・H09元の80件も一致。審査用の `experiments/015/readiness/.local/dev40-packet/blind/index.html` を作成し、40枚36方式5,140辺と重複を除いた2,695件の対応、原画像と署名を確認。人手判定は未実施。

[追加の公開正例88行](015/known_relations/README.md)で二次分析し、近接注釈をまとめる3条件と比較。切り捨てで関係を得られなかったC-TQの1枚に物体枠が残ることを追加テストが検出し、全表で同じ扱いに統一。計算を再実行し4テストと全10,288行の元の正例照合が合格。主試験の採点はそのまま。Qwen物体にDINO候補を最大4個追加したときは全てを追加した場合と同じ9/40で、対象ペアは34.5%少なかった。候補の提示順が変わる問題の[追試](015/crop_order/PROTOCOL.md)も登録。全3,580組中1,088組（Qwen 740、Gemma 348）だけ順番を戻し、残りは保存応答を使用。登録照合、3テスト合格。

工程203/1,822終了、現在はモデル間の混入検証。次は分離結果、2要因の集計、出力の項目順、候補順、収納24枚。独立60枚は開発側の検証後に `.local/sgg-env/Scripts/python.exe -B experiments/015/independent/launch_plan.py freeze` と `check` で固定し、既存のキューに組み込む。

## 2026-12-16 15:07 JST　開発40枚の経路検査と二要因の再生

[実験015の経路検査](015/readiness/reports/dev40-v1-278253/status.json)は固定1,440グラフで併用880件が一致。単体は558一致、C-TQの1件が部分一致、同方式1件が前段失敗。29,187件を検証。別途、単体の追加各2,160グラフのQwen 10,960要求とGemma 10,006要求で他モデルの混入を認めず。未達は失敗として残した。

14:55:15、組み合わせ条件の同名同位置の候補に別のIDが付いていたため、再生時の検査が停止した。画面上の `update_up_next` 通知エラーとは別件。画像、入力全体、候補元、ラベル、両端の座標、保存元グラフを照合するよう修正。14:58:14、実行中プロセスの消滅と保存結果を照合してから既存キューを再開。推論のやり直しは0。10テスト合格。開発8枚の旧資料と現行の再計算を比べ、変更は検査コードのハッシュだけで、審査票も一致。

[開発40枚の二要因比較](015/factorial/pilot/DEV40.md)で5,360行中5,181行を初回保存結果から再現。仮の12条件で指定正例を少なくとも1回得たのは14枚。保留179行の内訳は未登録ペア113行、前段の欠測64行、初回打ち切り2行。H05再切り出しの不足は0。出力22,092辺から3,646件の匿名審査資料を作成し、正式な12行の選定は独立した人の判断待ち。保存と再検算は一致。再現コマンドは `.local/sgg-env/Scripts/python.exe -B experiments/015/factorial/pilot/pilot.py dev40-v1 --blind --check dev40-01`。

209/1,822工程が完了。15:07:20、同じキューで項目順の追試が開始。状況は `.local/sgg-env/Scripts/python.exe -B experiments/live.py` と `.local/scenegraph-jobs/development-01/209-36d1d22319.log`、`.local/field-order-v1/inference` で確認する。次に項目順・候補順と収納画像の比較を進め、独立60枚の固定ファイルと投入順を照合する。

## 2026-12-16 15:15 JST　独立60枚の設定を固定

[事前の規則](015/independent/PROTOCOL.md)に従い、`launch_plan.py freeze` と `check` で同じ [登録](015/dataset/evaluation/freeze.json)（SHA-256 `ba91ac09bc2e01b32bee9f354dfee37ca1da37a2f31cef84c81faad69f9ed9d1`）を確認した。開発の保存量11,126,718,298バイト、照合時の空き110.68GiB。独立側のrunが未作成であること、実行中のキューが1本であることを確認。固定36方式×60枚と登録した追加2,180出力、全60枚の主比較と共通20枚の追加審査、BUD3の5方式が対象。D07、H05とT03は人手審査前の既定の追試。開発側で優位と認定していない。

[16工程](015/independent/queue.txt)を版管理してから、計時の保存・照合を加えた18工程を収納の静止画の直後に1度だけ追加。工程番号はログの0始まりで239～256。209/1,840完了。現在は項目順の追試でQwenの500要求が正常に終了。キュー再起動は不要。照合には `.local/sgg-env/Scripts/python.exe -B experiments/015/independent/launch_plan.py check`、状況の確認には `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。監視表示は項目の登録途中と完了を区別し、切り出しの候補順も両モデルに分けた。7テストに合格。

## 2026-12-16 15:28 JST　収納24枚の遮蔽・大きさ別の再計算

[合成8場面の画素](016/still_storage/visibility/pixels.tsv)をBlender CPUで測定。全景の全画素で元の物品番号に一致、218個中可視191個、全遮蔽27個。元の認識器には渡さない。[DINO 96出力](016/still_storage/visibility/DETECTOR.md)の位置照合を3閾値で再生。IoU 0.50は元の全回答と一致し、288行と1,292物体の集計・再現を検証、5テスト合格。0.20に下げると小物119個の位置一致が17→54に増えても名称込みは2件のまま。合成全体の本45冊（本棚44冊、部屋1冊。15:31に画像別集計で訂正）は全ての位置が合っても名称一致は0。次は元のDINO配列から語句の得点と選択時の損失を照合する。

209/1,840工程の位置で項目順のmainが進行中。Qwen 1,500件時点で1,499正常、1件は登録段階で判明していた元の記述欠測。再開時に `.local/sgg-env/Scripts/python.exe -B experiments/live.py` を確認。対応する正式集計が終わった順に `experiments/015/order_check/score.py`（main、crop、dino、relay）と `experiments/016/still_storage/visibility/detail.py`（all、transfer）を各段階で `--save` と引数なしで再生する。前者は同じ画像の保存した元出力同士で384集計・3,840件の差が0、4テスト合格。

## 2026-12-16 15:35 JST　名称を失った段階と同じ枠数での再集計

[収納24枚のDINOの語別診断](016/still_storage/labels/README.md)を追加。120件の生の配列から2つの検出閾値と8種の名称の取り出し方を比較し、624件の段階別記録と384件の予測を保存。事後に同じ候補数に揃えた比較を含む192件の検索も実行。元の出力と閾値ごとの全候補が一致、2つの集計を再実行して一致、5テスト合格。追加のモデル呼び出しは0件。

合成の本はp15の44冊とp09の1冊。前の集計で本棚だけとした内訳は訂正済み。p15で物品名の候補を2位まで残すと40冊を拾えた一方、III巻は候補40件中11番目。実写は27/121のままで、所在質問の物品枠が先頭に来た数は2→1。得点0.20超で語群ごとに最高の1語を採り、標準の画像別枠数に揃えた対照は実写27→33、合成16→46。実写には人手未確認の参照を含み、いずれも開発用。主比較は変更しない。

項目順のmainは209/1,840工程の位置で進行中。15:34:38にQwenの新規正常1,871、再利用正常293、登録時点で判明していた前段欠測1。次はmainの両モデルの実行完了と再検算を確認し、`.local/sgg-env/Scripts/python.exe -B experiments/015/order_check/score.py main --save` と `--save` なしで公開正例全体の追試を行う。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。

## 2026-12-16 15:41 JST　別の公開56枚でDINOの名称候補と誤提示を点検

[実写56枚の名称試験](016/objects_transfer/batches/names/README.md)は1,008要求の保存配列と旧8条件を照合し、4方式で1,792出力、3閾値で5,376件を検証した。確認前に定めた冠詞なし10語一括で、2位までの名前の併記により公開個体38→45/127、明示不在への出力13→15/42組。重なる公開枠をまとめた3通りでも一致数は同じ。2つの集計を再実行して一致、3テスト合格。元画像と照合した2例は報告に記載した。モデルの新規呼び出し0件。

15:41:23に項目順mainのQwen 2,754/3,590。うち2,292新規正常、461再利用、1件は事前登録の前段欠測。キュー稼働中、209/1,840工程のまま。次はGemmaへの切替、mainの再集計、候補順の追試。`.local/sgg-env/Scripts/python.exe -B experiments/live.py` で確認する。

## 2026-12-16 16:25 JST　静止画で主語を先に出す追試のmainを再照合

15:51:05にQwenが3,590件、16:19:13にGemmaが1,359件終了。合計4,949要求中4,372件は新規で初回正常、576件を再利用、Qwen記述欠測1件は前段失敗。22方式に追加8変形、1,200グラフを16:21:52までに再計算して一致。補足の公開正例も初回と採用後で計2,400件を組み立て、4つの近接注釈の閾値で再計算し、保存との一致を確認した。

[主語の順序の実測](015/field_order/OBSERVATIONS.md)でQwen列挙後の全ペア正解6→16/40、Gemma 1→11/40。元の全辺を反転しただけなら7/40と10/40。補足で[72正例](015/order_check/reports/main/summary.tsv)でも8→23、1→19。新たな回収と喪失の生の応答を1組ずつ照合した。再現は `.local/sgg-env/Scripts/python.exe -B experiments/015/field_order/results.py main` と `.local/sgg-env/Scripts/python.exe -B experiments/015/order_check/score.py main`。dinoとrelayの項目順は後続。

213/1,840工程終了。16:22:30にH05の提示順を揃えた試験が始まり16:25:01にQwen 269/740、異常なし。ログ `.local/scenegraph-jobs/development-01/213-d3e91e0224.log` と `.local/sgg-env/Scripts/python.exe -B experiments/live.py` で確認。終了後に同じ補足集計のcrop、公開56枚のVLMと収納24枚の比較へ進む。

### 2026年12月16日 16:39 JST　切り出しと候補順の分離

[H05の追試](015/crop_order/README.md)の全3,580ペアを照合し、順序が変わる1,088件は1,059回の正常な推論と29件の再利用。16:33:46に集計で静的対照を読み落とし `KeyError`（214-b7e15f9c7a.log）。採点時にS3とH05の10条件×40枚をID・状態まで検査する処理に直し、重複実行がないことを確認して16:34:51に再開。推論をやり直さず16:35:08に一致。4テストと[公開注釈での追加集計](015/order_check/reports/crop/summary.tsv)も照合。元の提示順に戻してDINO枠を使うとQwen 3→9/40、Gemma 5→2/40。保持と着用で変わった2例を応答とJPEGまで確認した。再現は `.local/sgg-env/Scripts/python.exe -B experiments/015/crop_order/results.py` と `.local/sgg-env/Scripts/python.exe -B experiments/015/order_check/score.py crop`。

217/1,840工程終了。公開写真56枚のQwenが全て正常、Gemmaは16:39:38に10枚中4正常・5不正・1打切り。先頭2件は空ラベル、3件目は4,096トークンに達した。自動再試行で上書きしない。ログ `.local/scenegraph-jobs/development-01/217-23c1b954cc.log`、確認 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次は `experiments/016/objects_transfer/replay.py all` の照合、収納24枚。

### 2026年12月16日 16:54 JST　収納の語彙・関係と欠測の追加診断

[収納24枚の必要な枠](016/still_storage/coverage/README.md)で、既存DINO 4条件のどれかで物品と最初の関係相手の位置が一致したのは11/24、種類まで一致3/24、質問の関係一致0/24。実写9問と合成の部屋までの経路全8問に語彙が不足していた。`.local/sgg-env/Scripts/python.exe -B experiments/016/still_storage/coverage/bounds.py detector` の再計算、6テストに合格。all、transferはそれぞれの正式比較後に行う。

[14語と幾何規則の追加診断](016/still_storage/vocabulary/PROTOCOL.md)を事前に384照会・384グラフに展開。5テスト、元の96グラフ、登録の再読み込みを確認。構成SHA-256 `af5c5eae868081a00f16c5f3065c101b351b0dd1c1179a9158cb5794322419c0`。現在のキューに4工程を入れ、既存の14方式の再計算後に実行する。開発画像を見た後の追加比較。015の独立試験の18工程の署名・順序と重複なしを再確認（インデックス243～260）。

217/1,844工程終了。公開56枚のGemmaは50件中正常24、不正18、打ち切り8。従来のDINO冠詞付き上限12の2件の不正を含め、正式結果の分母を維持して[欠測診断](016/objects_transfer/recovery/PROTOCOL.md)でも別集計する。8テスト合格。次に `.local/sgg-env/Scripts/python.exe -B experiments/016/objects_transfer/recovery/evaluate.py --save` と引数なしで照合。進行中のPID 4088と台帳は `.local/sgg-env/Scripts/python.exe -B experiments/live.py` で確認。

### 2026年12月16日 17:00 JST　収納用品の公開56枚を完了

16:57:39までに[16条件×56枚の896件](016/objects_transfer/RESULTS.md)と1,232試行の再計算一致を確認。Qwen 56件は生の物体・辺が全て空。Gemmaは27正常、空名を含む不正19、上限打ち切り10。正式な全個体の一致はQwen 0、Gemma 6、調整後DINO 68、同DINOとGemma 43。両方が動いた27枚では同DINOと和集合の差0。正常・不正・打切りを区別した30条件の再集計と9テストも照合した。再現は `.local/sgg-env/Scripts/python.exe -B experiments/016/objects_transfer/replay.py all` と `.local/sgg-env/Scripts/python.exe -B experiments/016/objects_transfer/recovery/evaluate.py`。正常・誤案内候補を含む具体例の応答IDとIoUを報告に記載。

223/1,844工程終了。収納24枚の未実行分を処理中。 `.local/scenegraph-jobs/development-01/223-ca43bf8b74.log` では17:00:47にpublic-v1のQwen 10/10、render-v1 6/7。次は同じ写真のGemma、照合2モデル、全336グラフ再計算。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py` で行う。

### 2026年12月16日 17:06 JST　空回答と空欄に対する段階的な追試を登録

[56枚の追試](016/objects_transfer/inventory/PROTOCOL.md)は、当初の両モデル112件を再利用し、物体と主語を先に出す順序、10語を明記、出力名もその10語に限定の3段階。全写真に同一の10語を使う。336件を `experiments/016/objects_transfer/inventory/plan` で固定し、読み戻し一致（構成 `db5865fd776dc8d4695ddb6b00608482a286a17eaaf997b7947326e7f6453ade`）。模擬応答で本文の一致・改変検出と再送防止等5テストに合格。親の正常・不正・打切りと5対照の45行・840画像行も再現した。実推論はまだ。新しい5工程は収納24枚の全比較の後。これに続く独立18工程（インデックス248～265）は固定した順序、署名と一致。

224/1,849工程終了。PID 4088、224-a8c1ece782.log。17:06:32現在、収納24枚のGemmaは今回追加する17枚のうち5枚処理済み、1正常・4無効または打切り。再開時は `.local/sgg-env/Scripts/python.exe -B experiments/live.py` とキューの最終行で実行有無を照合。次は既定のverifyQ、verifyG、replay_base、compareと追加診断。

### 2026年12月16日 17:34 JST　収納静止画の基本比較とDINO追加語の再現

17:28:25に[基本14方式](016/still_storage/BASE_RESULTS.md)の336グラフが再現。191正常、17不正、15打ち切り、113前段失敗。指定経路0/24、一覧0/10。大きさ・遮蔽の検査と必要な枠の検査は各3つのIoU、方向診断は4通り×336出力で一致。p11の机上4物品の逆向きをQwen・Gemma両方の生応答で確認。正解を見ずに全辺を反転してもR3の指定区間は両モデルとも実写1/16、合成0/8。

[追加14語のDINO](016/still_storage/vocabulary/README.md)は新たな384照会が全て正常。元の96対照と384グラフ、864比較を再現。0.30で追加の位置規則を使うと、実写では元の50語で2区間が一致、7語ずつ追加で3区間が一致し10区間は要確認。合成の追加回収8件は部屋だけで、所在の正解は0。収納24枚の再現手順は両報告末尾に記載。追加語の証拠SHA-256 `76090c016b737d68cb8934295fa58a70a5adb4aece3111802838f7d9e529f13d`。

236/1,849工程完了。17:31:31から015の方式の転用と再探索の288グラフに着手。PID 4088、ログ236-19dc451469.log。17:34:20時点のsourcesQは追加登録前の72要求中49件終端。次は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`、転用結果の正式照合後に `visibility/detail.py transfer`、`coverage/bounds.py transfer`、`direction/reverse.py transfer` で各 `--save` と引数なし照合を行う。

### 2026年12月16日 18:42 JST　収納の転用12方式を完了

18:38:08までに[再探索あり・なしの全288グラフ](016/still_storage/TRANSFER_RESULTS.md)を生の応答から再計算して一致。188正常、100前段失敗。4,829件の関係判定は全件形式上正常。見落とし確認43件のうち9件で切り直した。計144対で予測物体は延べ46増、参照の枠と種類と辺は増減なし。全12方式とも所在24問の指定経路、一覧10問で全物品の正解0件。[逆向きの生の記録](016/still_storage/direction/reports/transfer/raw_edges.tsv)を復号前まで照合。実写Q+Dの19件は5枚に集中し、全て逆向き。合成Q+G+Dの一致1件は両向きだった。報告の末尾5コマンドで再現する。

244/1,849工程完了。18:38:23から56枚の追加試験でQwenを使用。PID 4088、244-4fbecc3d12.log。18:42:24時点、3条件各12件まで終了。次は同じ3条件のGemma、再集計と検査、それから独立60枚の署名検査。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。実行中なら重ねて開始しない。

### 2026年12月16日 18:53 JST　収納の逆方向を切り分ける追試を登録

[追試](016/still_storage/subject_order/PROTOCOL.md)の元の4,829判定で288グラフを再構成し、保存結果と一致。元の向きと全反転の576採点、同じ主語・目的語での再集計、模擬通信・破損検知など5テストと進行表示10テストも合格。[入力の重複](016/still_storage/subject_order/INPUTS.md)は出力との対応を維持し、別の物品IDに同じモデルと本文を使う148組895件の回答のばらつきも確認する。独立評価の18工程（248～265）に変更なし。追試の5工程は277～281に設定。新しい推論は未着手。実行後の再検査は `.local/sgg-env/Scripts/python.exe -B experiments/016/still_storage/subject_order/score.py`。

244/1,854工程が終了。PID 4088に変更なし。Qwen物体抽出の追試は18:52:36に59/168、うち13打ち切り。次のGemma、採点、独立検査は同じキュー。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`、手動で同時起動しない。

### 2026年12月16日 18:58 JST　開発と独立の同一基準での集計

[開発40枚](015/replication/DEVELOPMENT.md)の全36条件、4群、共通8枚、87対、初回・採用後で再集計。全体の10,000回の画像再抽出と元の比較集計が一致し、5テストに合格。新しくモデルを呼んでいない。主比較で増減が逆になった帽子の1枚で4要求の原文と役割を確認した。独立60枚は追加試験の照合まで終えた後、`.local/sgg-env/Scripts/python.exe -B experiments/015/replication/summarize.py test --save`、続けて --save を外して比較表を確認する。開発と独立の母集団は別扱い。

18:58:01に244/1,854工程、PID 4088。Qwen物体追試110/168、17打ち切り。物体名を列挙・制限する2条件でそれぞれ11件に候補が出た。ここでは正誤未集計。次はGemma。再開時は `.local/sgg-env/Scripts/python.exe -B experiments/live.py` で現況を確認する。

### 2026年12月16日 19:06 JST　物体名の条件のQwenが終了

19:03:11に245/1,854工程。Qwenの168件に全て終了記録あり。order 54正常（1枚に物体）・2打切り、list と enum が各47正常（20枚に物体）・9打切り。全56枚で list と enum の回答テキストが完全一致。list 打切り9件の完結した物体633件のうち、位置と名前が有効な603件で同じ写真内の同名・同一座標の重複が537件。[CPUだけの事後診断](016/objects_transfer/inventory/diagnosis/PROTOCOL.md)の5テスト合格。正式な採点では失敗のまま。次は採点完了後に `.local/sgg-env/Scripts/python.exe -B experiments/016/objects_transfer/inventory/diagnosis/analyze.py --save` を実行し、保存後は --save を外して照合。

19:06:31、同じPID 4088で245-4f2381c9d1.log、Gemmaは27/168件終了。再開前に `.local/sgg-env/Scripts/python.exe -B experiments/live.py` で確認する。

### 2026年12月16日 19:39 JST　公開56枚の物体名と出力順の比較を完了

19:34:41にGemmaの168件、19:36:27に[新規336件と元112件の採点・再計算](016/objects_transfer/inventory/README.md)が完了。試行の応答・入力ハッシュと全対照が一致。[打ち切りの診断](016/objects_transfer/inventory/diagnosis/reports/receipt.json)も2回一致。10種類の名称指定はQwen 0→29個、Gemmaは物体を先にして6→32個、さらに指定して46個。文法制限で対象の増加なし。DINO＋Gemmaの物品先行・自由列挙は84/127、明示不在にも37/42組。1枚の本の写真で+10個が集中した。証拠例は比較報告に記載。

19:36:28から015独立試験の事前登録の照合、248/1,854工程終了、PID 4088、248-24110191d7.log。署名検査の次は test-v1 の初期化と物体検出。起動状況の照合は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。

### 2026年12月16日 19:45 JST　独立60枚の実行を開始、公開56枚の得点と語数の比較を再現

19:39:47に独立側の登録 `ba91ac09bc2e01b32bee9f354dfee37ca1da37a2f31cef84c81faad69f9ed9d1` の再照合を通過し test-v1 で360件の画像要求と2,160グラフを登録。249/1,854工程完了。19:45:12、PID 4088の249-a9fa0d14f9.log、Qwenの80/180終了。次にGemma、DINO、linksQ・linksG。進行は `.local/sgg-env/Scripts/python.exe -B experiments/live.py` で確認し、実行中に独立の採点・再選定はしない。

[公開56枚だけの併用166条件](016/objects_transfer/inventory/fusion/README.md)は全9,296件を固定後に採点、24対照、5テスト、保存結果の再計算が一致。追加推論なし。2語ずつのDINOにGemmaを加えると一致81/127個、明示不在32/42組。1語ずつのDINO単独から+16・−3個と不在出力5組減。1枚ずつ除いても+3～15個、不在4～5組減。最良の方式を独立側で選定した結果とは扱わない。

### 2026年12月16日 20:16 JST　独立側の画像処理終了と追加条件の照合方法

20:09:39までに初期処理1,020件の開始・終了が一致。Qwenの記述4件の打切り、Gemmaの共同生成1件の不正、他は正常（DINO照会600・後処理60）。判定時にこの5件を取り除かない。250/1,854工程終了。PID 4088、250-ee3ec74818.log の関係判定は20:15:52現在Qwen 269/18,958件、前段欠測4件。次は同じ工程のGemmaと2,160グラフの構成。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`、進行中は重ねて起動しない。

[追加条件の照合](015/replication/RECONCILE.md)を登録表で検証した。追加2,180出力は台帳の51行・2,940件に対応。T02の16行は未選定。従来の集計だけで子実行を未実施とみなさない。再集計・対応付けのテスト10件に合格。子の採点後に `replication/summarize.py test` と `replication/reconcile.py extra`、計時後に coverage_plan/audit.py で checked-v3 を作り reconcile.py join へ。独立側の採点はまだ。

### 2026年12月16日 23:02 JST　独立側の関係判定がGemmaに交代

22:58:30にQwenの18,958件が終了。新規17,604件（開始・終了の数が一致、再試行なし）、再利用1,350件、前段の打ち切りで4件欠測。ペア18,538、全景360、記述からの抽出55件が正常で計18,953。記述からの抽出で別に1件打ち切り。次にGemmaの判定18,957件が登録され、23:02:21時点49件が正常で新規の応答保存を確認した。

250/1,854工程終了。PID 4088、ログ250-ee3ec74818.logのまま。次は同じ子プロセスの assemble と分離検査。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py` は関係登録中の未確定な分母と判定段階、終了した画像数、追加要求と予定出力を区別するよう改善。表示の13テストに合格。独立試験の署名済みコード、設定、キューに変更なし。

### 2026年12月17日 02:27 JST　独立側でGemmaが終了、全36方式の出力が確定

02:18:03にGemmaの関係判定18,957件が全て正常で終了（新規17,607件、再利用1,350件。ペア18,538・全景359・記述抽出60）。02:20:22に独立60枚×36方式の組み立て終了。正常保存2,150件。Qwenの記述打ち切り4枚から4件、Gemmaの同時生成の異常1枚から6件が欠測。いずれも採点の分母に残す。test-v1の41,095タスクは開始・終了38,381件ずつ、再利用2,700件、前段失敗14件。実行待ち・実行中なし。これは正答数ではない。

251/1,854工程終了。PID 4088、251-a1e3b752e0.logで `015/readiness/isolate.py test-v1 --save` が稼働中。次は --check、追加条件2,180出力、採点。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。台帳と実プロセスを照合し、稼働中の二重起動を避ける。[追加の再集計](015/replication/EXTENSIONS.md)を用意し、模擬データを含む15テストが通過。測定結果の採点後に `015/replication/summarize.py test` と `015/replication/extension_tables.py`、専用計時の終了後に [親子の照合](015/replication/RECONCILE.md)へ。

### 2026年12月17日 02:42 JST　単体と連携の分離検査を再現

02:41:35に [検査結果](015/readiness/reports/test-v1-120571/summary.json)の保存と再計算が終了。単体14方式×60枚で、依存先・要求・組み直した結果が832件一致、1件は一部欠損を含め一致（C-TQの928b86e101653b45）、前段失敗7件。保存した833件で他モデルの混入は検出されなかった。連携22方式×60枚で1,317件一致、前段失敗3件。[方式別の全記録](015/readiness/reports/test-v1-120571/conditions.tsv)。120,571イベントから41,081タスクを再照合。前段失敗は生成成功として扱わない。

254/1,854工程終了。02:41:37に追加実行test-extra-v1のprepare Dが開始（PID 4088）。次はQ・G・組み立て、採点と人手審査用の準備、専用計時。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。追加の初期化後に再開する際は `--resume` を使い、既存の保存結果を上書きしない。

### 2026年12月17日 02:50 JST　所在の確認候補を1件と3件で比較

[開発静止画での事後検索](016/still_storage/search/README.md)。1,008グラフ×4表示の4,032件を照合。Q+D/plainは実写16問で対象の表示5→7問、指定経路はともに0問。語彙診断fixed-30-relationsは指定区間一致3問を維持しつつ、経路を示せる候補が1件だけなら要確認12→2件。ただし16問中11問で表示0件。合成は全方式で0/8。語彙診断384グラフと元応答を再照合し、p03の誤案内をQwenの原応答まで確認。主語先行試験が終了したら `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/still_storage/search/search_saved.py subject --save` で残り1,152件も集計し、--saveなしで再確認。

254/1,854工程終了。02:49:51のtest-extra-v1は出力30/2,180件、出力以外の終端1,396件。PID 4088でDINOの照会を処理中。監視と再開手順は直前の記録を参照。

### 2026年12月17日 03:33 JST　登録した独立の追加出力が確定

03:01:31にDINOの全照会3,600件（新規3,555件・再利用45件）と後処理80件、03:18:25にQwen、03:32:59にGemma、03:33:25にグラフの組み立てが終了。test-extra-v1は2,180/2,180出力（2,100グラフ＋80件）、ペア5,616・全景419を含む全11,815タスクが正常終了。新規11,770件は開始・終了が一致。実行の正常終了と関係の正解を区別。親側の生成失敗10件は残る。

256/1,854工程終了。PID 4088。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次の順序は追加の監査、親と子の採点、照合、審査用の準備、計時。各段階を別途重ねて実行しない。採点がそろい次第 [固定条件の比較](015/replication/README.md)と[追加比較](015/replication/EXTENSIONS.md)の保存・再集計へ。原記録は `experiments/015/runs/test-extra-v1`、実行ログは254-042bc2e3f7.logと255-41b7a4af1e.log。

### 2026年12月17日 03:40 JST　独立60枚の採点と再集計が一致

[固定36方式・追加対照の結果](015/replication/INDEPENDENT.md)。DINOの追加で両端検出はQwen 52→57、Gemma 48→58。関係一致は14→14、6→7枚。逆向き併記を除くと14→13、6→6枚。固定36方式最多はGemma同時生成＋DINOをQwenが判定する17枚、正方向だけは13枚。DINOとラベル規則の36枚は741辺を出した上での回収。画像ごとに指定された1正例だけの集計。人手の適合率は未確定。

固定の比較87対と追加100対を初回・採用試行で再集計し、一致を確認。03:36:41に元採点の照合終了。続いて独立の審査資料を作成。263/1,854工程終了。PID 4088でbudget-test-v1の5方式を単独計時中。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。重い再計算は計時後に実施。次は計時の保存再計算、[追加実行との突合](015/replication/RECONCILE.md)、[段階別の合成画像比較](016/stage_audit/README.md)。

### 2026年12月17日 04:39 JST　専用計時と審査資料の照合、016へ移行

[独立計時](015/timing/test.md)は5方式で3,261.9秒。通常と再計時で生成できた299グラフが完全一致、同じ1件は両側で生成できず、B-JG-PQを有効な時間比較から除外。Gemmaが同じIDを複数の物体に使用したことを原応答で確認。[再現例と失敗の記録](015/replication/INDEPENDENT.md)。独立の審査資料の9,758辺、4,638事例、60枚、対応表を照合。独立人手審査は未実施。

266/1,854工程終了。PID 4088、04:36:29に016のrender-stage-G-v2のproposeへ移行。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。015は親のchecked-v3監査と追加分2,180出力の照合を別々に実行中。両方の保存を確認してから `015/replication/reconcile.py join --audit checked-v3 --save` と --saveなしの再検証。追加の公開正例と負例候補の監査は主比較と区別する。

### 2026年12月17日 04:53 JST　負例候補と公開注釈の追加照合

[独立60枚の追加正例と負例候補](015/replication/public_audit/README.md)を4,860件のグラフと分岐で照合。98正例でQ＋D→Q、G同時生成＋D→Qともに22件。逆方向も出す例を除くと21件と16件。関係候補83件のうち画像1504029bef1d4819の別述語候補が公式の正例と完全に一致。残り82件は未判定。審査範囲の種類200組で公式に不在を確認できたのは2組。再計算3段階と6テストに合格。子実行の[台帳](015/replication/reports/extra/receipt.json)も再計算一致。親監査の終了後にjoinを実施。

稼働中は266/1,854工程終了。PID 4088。Gemmaが合成r22の品名を反復して上限に達する例があり、追加分割は規定通り継続。04:52:35時点で物体列挙24件中12件打ち切り、処理中1件。段階毎の完了画像、照会の累計、出力の欠損を `.local/sgg-env/Scripts/python.exe -B experiments/live.py` に表示するようにした。表示用16テストに合格。現在はpropose、次は同じ実行のDとverify。推論処理には変更なし。

### 2026年12月17日 05:31 JST　015の台帳再照合と独立結果の集約

[015結果](015/RESULTS.md)に独立比較と未実施を集約。[親・追加の結合後](015/replication/reports/checked-v3/receipt.json)は717行中632測定、35一部欠損、20選外、8審査待ち、22個別確認。再実行 `.local/sgg-env/Scripts/python.exe -B experiments/015/replication/reconcile.py join --audit checked-v3` で保存結果と一致した。[タイルの事後検証](015/replication/TILE_REPLAY.md)で1,080件を再現。D07で失った5枚はタイル境界の逸脱で全体が無効。不正な枠だけを除外すると同じ12枠では全景の57枚と一致。元の点数は維持。replicationの19テストに合格。

266/1,854工程終了。PID 4088、render-stage-G-v2の2枚目で領域の追加分割を継続。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次は同じ実行のD、verifyとQでの比較。分割後に得られる情報と打ち切りによる損失を記録し、[段階別採点](016/stage_audit/README.md)と突合する。

### 2026年12月17日 05:45 JST　収納の質問別比較と分割処理の点検

[24問を写真で確認](016/still_storage/search/inspect/index.html)。42方式・1,008グラフ、表示4通り計4,032件の採点と枠を照合。2画面幅で24枚の表示と候補切替を確認。[8場面別の表](016/still_storage/search/inspect/README.md)で上位3件までに対象を拾った方式が1つ以上あるのは実写11/16問、指定区間の一致はp08、p11、p13の3問。合成は0/8。主語先行の12方式は今後の比較。

266/1,854工程終了。PID 4088のrender-stage-G-v2は3枚目。[提案段階の診断](016/stage_audit/BRANCH_COST.md)で完了した最初の2枚を再生。物品列挙124件中51件が最初の品名の反復で上限到達。深さ0→1→2で位置10→16→16/28、コード3→3→4。欠損のある途中の検出も検査した値で、正式な採点と分ける。12テストに合格。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次は提案6枚の完了後 `.local/sgg-env/Scripts/python.exe -B experiments/016/stage_audit/branch_cost.py G --save`、保存なしで照合、Qも同様。

### 2026年12月17日 05:57 JST　検索結果から根拠映像への到達を検査

[検索画面](016/finder/.local/play.html)と[検証手順](016/finder/playback/README.md)。旧カタログ3,349行は再構築一致。親を追う33参照を含め、動画23本で109か所の元のコマと記録画像を画素単位で照合。27か所は丸めでコマ開始前を指定していたため該当区間の中点を使用。AVI 6本には確認用の無音抜粋を追加。2回の再構築で同一ハッシュ。Chromeで7操作例、1,338リンク、181画像、109か所の読込と再生位置を確認。識別・関係の精度は別に評価。[016の開発結果](016/RESULTS.md)と[8場面別の課題](CONCLUSIONS.md)に未確認事項を併記した。

266/1,854工程終了。PID 4088、render-stage-G-v2の提案3枚終了、4枚目で物品列挙中。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次にDへ進んだ時点で `.local/sgg-env/Scripts/python.exe -B experiments/016/stage_audit/branch_cost.py G --save` と読み取り照合。

### 2026年12月17日 06:36 JST　Gemmaの提案6枚を再集計

267/1,854工程終了。06:34:41にPID 4088がrender-stage-G-v2のDに移行。[物品列挙](016/stage_audit/BRANCH_COST.md)は229件中136正常、93打ち切り。打ち切りは品名の反復で全件上限到達。深さ0・1・2の位置一致は29・40・42/72、種類一致6・6・6。途中枠の診断で、5枚の不完全状態は維持。提案の再計算は保存時と同一。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次にDの検出数とverifyの関係・再確認・読取を点検し、Qでの再計算後に両モデルの段階別採点へ進む。

### 2026年12月17日 08:01 JST　Gemmaの確認まで完了、Qwenへ交代

269/1,854工程終了。DINOの327照会が正常終了し、07:55:47にGemmaの最終記録36件が確定。正常7件（関係1件、文字6件）、不完全29件。[関係の部分利用](016/stage_audit/PARTIAL_GRAPHS.md)は関係216件・再確認72件の入出力を照合。関係の93件は品名空欄のみ74、ID重複のみ10、両方9。不正な物品だけを除いて残すと併用・局所で位置一致が12→53/72、正しい収納関係は0/66のまま。再計算一致、16テスト合格。

PID 4088、render-stage-Q-v2の提案3/6枚終了。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次はQ提案完了後に `experiments/016/stage_audit/branch_cost.py Q --save`、verify完了後に `partial_graphs.py Q --save`。それぞれ保存なしで再検証し、キューの正式採点結果と分けて記録する。

### 2026年12月17日 08:11 JST　Qwenの列挙とGemmaの関係判定の入力を再計算

270/1,854工程終了。Qwenの[物品列挙](016/stage_audit/BRANCH_COST.md)は72要求がすべて正常、位置66/72・種類15/72・コード10/72。分割を追加しても一致数は増えなかった。[Gemmaで両端を提示できた組](016/stage_audit/PARENT_CONTEXT.md)は単体11/66、DINO併用4/66。併用は位置が両端で一致した62組のうち58組で、固定対応のIDが同じ要求に入らなかった。面積上位の補助でも箱内の同時提示は2/44のまま。どちらも保存時と再計算が一致、関連20テスト合格。

PID 4088、render-stage-Q-v2のDが3/6枚終了。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次はverify後に `experiments/016/stage_audit/partial_graphs.py Q --save`、次いで `parent_context.py Q --save` を同じPythonで実行し、保存なしで再照合。自動採点と追試の台帳は別。

### 2026年12月17日 08:19 JST　DINO照会が終了、補助枠の効果を他の23配置で確認

271/1,854工程終了。PID 4088、08:17:02からrender-stage-Q-v2のverify。2,363件のDINO照会はすべて正常、統合後は延べ5,215候補。単体18組、併用438組で関係を判定中。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次に同じPythonで `experiments/016/stage_audit/` の `partial_graphs.py Q --save`、`parent_context.py Q --save`、`layouts.py Q --save`、`relation_splits.py Q --save` を順に実行し保存なしで検査する。自動キューの `collect_stage.py` は手動で二重起動しない。

[候補の提示順](016/stage_audit/LAYOUTS.md)はGemma・DINOで親子の同時提示4→35/66、箱内2→26/44。正解数の改善とは区別する。[別の23配置](016/stage_audit/OTHER_LAYOUTS.md)では種類を使えるDINOの従来方式を置き換えても通常閾値で394→380組、低閾値で567→571組。全体に共通の変更は採らない。別の23配置で検出の元台帳・採点と414件を突合、再計算一致。関連29テスト合格。

### 2026年12月17日 11:26 JST　合成C01の推論・採点・再照合が終了

274/1,854工程終了。Qwenのverifyは11:17:21に終了。11:18:14、集計で別処理から取得した最終グラフが集計対象に入らずKeyError。停止前の[署名](016/stage_audit/reports/before-final-fix/render/audit.json)と既存3ファイルを保全。[修正](016/stage_audit/RENDER_RESULTS.md)後、11:19:48に失敗した工程から再開。11:20の保存と11:21の再集計で150行・4,791件の記録が一致。両モデルとも部分採用、同時提示、並べ替え、再分割の記録が再計算と一致。35テスト合格。対象モデルの再実行はなし。

Qwenは関係976要求中883正常、61形式不正、32打ち切り。再確認36正常。最終記録は正常18/36（グラフ9件、文字9件）。Gemmaは7/36。全6画像の直接親子66組でQwen単体の局所判定は再確認前2、後1、DINO併用は最終0。Qwenの併用の関係に10,175.5秒を要した。候補5,215枠の固定対応で両端があった65組は全て同じ要求で選べず、重複枠の別対応を許すと36組は同時に見えた。

PID 15856、11:21:49から `015/field_order/send_order.py dino`。Qwen 195/3,757件、Gemma 0/3,544件の時点。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次はdinoの出力順の結果を保存・再計算した後に元の候補順と照合。自動で続く収納24枚のsubject_orderとscope_gridは手動で重ねて起動しない。

### 2026年12月17日 11:33 JST　候補の重複をまとめる追加のCPU検証

[合成144枚・延べ306入力の比較](016/stage_audit/SUPPRESSION.md)を再計算し、全ファイルのハッシュが一致。41テスト合格。開発用の多段収納6枚では、IoU 0.75でQwen照会の5,215枠が387枠、Gemma照会の837枠が184枠になり、位置一致は維持。Gemma照会・容器語の規則は164辺中41辺一致、両端の種類も一致は9辺。別の23配置では同じ処理で親となる容器などの対応が失われる。

PID 15856、274/1,854工程終了。dinoのQwenは955/3,757、うち63再利用、正常以外0。Gemmaは次。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。出力順のdinoの保存と再集計が済んだら `.local/sgg-env/Scripts/python.exe -B experiments/015/order_check/score.py dino --save` と保存なしの再照合。

### 2026年12月17日 12:51 JST　DINO候補で関係の生成順を変更、収納24枚で追試中

278/1,854工程終了。[DINOの4方式](015/order_check/DINO.md)は7,301要求中7,202件が新規、99件再利用。前段も含めた9,091参照、8,869実試行、160グラフの保存と照合が完了。Gemmaが列挙した物体にDINOを足した場合、主語を先に生成すると指定正例の一致が2→19/40。両方1辺だけ返したペアで意味が逆になったのはQwen 249/320、Gemma 476/520。追加公開注釈・値の並び・単体との差の再計算一致。関連8テスト合格。

PID 15856。収納写真の `016/still_storage/subject_order/infer.py Q` が566/4,078正常、Gemmaは次。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次は元の生成、単純反転、主語先の864グラフと質問の根拠を照合。キューの採点終了後に `.local/sgg-env/Scripts/python.exe -B experiments/016/still_storage/search/search_saved.py subject --save` と保存なしの再計算を行う。

### 2026年12月17日 13:00 JST　多段収納の採点を事前確認

[切り分け比較C02](016/scope_grid/README.md)の24実行・72条件・432出力の登録と、再利用する2実行の4,791処理を照合。対象の48出力を再計算し、完了10、未完38。C02の新規実行はまだ始めていない。各段の親が1つで逆向きの同一関係がない2段の入れ子32区間も追えるようにした。登録の4テストと追加6テスト合格。

開発キューは278/1,854工程終了。PID 15856で収納24枚の主語先のQwenが1,464/4,078正常。Gemmaの後に採点と照合を行う。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。C02の個別採点後は `.local/sgg-env/Scripts/python.exe -B experiments/016/scope_grid/checkpoint.py status` で検証待ちの実行を確認。

### 2026年12月17日 13:08 JST　収納先を1件に絞る対照を追加登録

[物品と収納先の規則](016/still_storage/resolve/PROTOCOL.md)は24枚×12方式×16通りの4,608グラフを推論の追加なしで調べる。登録と再読込のハッシュは `fb3f7c25696c70a5e79fb988aa315ea6c04d3d973172b8fd99674bfeccfdf8f9`。直接関係の正解が複数の親に埋もれる場合と、検索候補を正しく選べても経路がつながらない場合を分ける。元の288グラフを再現。規則10テスト、主語先の追試と生出力の照合9テスト合格。

PID 15856、278/1,854工程終了。Qwen 2,396/4,078正常。Gemmaは次。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。両モデルの採点が完了後、保存と照合を `experiments/016/still_storage` の `subject_order/effects.py`、`resolve/evaluate.py`、`search/search_saved.py subject`、`search/inspect/build.py subject` の順で実施する。初回保存時だけ `--save` を付ける。

### 2026年12月17日 13:54 JST　主語先の追試を完了、C02開始

[収納24枚の再生成](016/still_storage/subject_order/RESULTS.md)はQwen 4,078件、Gemma 751件の全4,829件が初回正常。元・全反転・主語先の864グラフで採点のSHA-256は `beead257f921fe426982861fc8e8b327d25b2e625d70cb5395c77f035a92ad72` と一致。各288件中、前段で失敗した100件を維持。Qwen＋DINOの実写で両端の合った19本に対し直接の関係0→19→18本、先頭の物品から指定区間0→2→2問。3モデル全景で0→3→3問。[親候補を絞る4,608件](016/still_storage/resolve/RESULTS.md)も再計算一致。位置規則と併用すると両方式で実写3問一致し残り13問は保留。合成は0/8問。位置規則のみの対照も同じ3問に一致した。

[検索画面](016/still_storage/search/inspect/index.html)を54方式に更新。主語先の1,152件を再計算し、全5,184件をChromeの2画面幅で確認。実写16問のうち、方式のどれかで上位3件に対象があったのは11問、経路は4問。規則、主語先、検索、画面の計29テスト合格。

PID 15856、284/1,854工程終了。C02の `scope-grid-Q-t0-d0-b20-v1` で6枚の提案完了、DINO実行中。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。最初の採点後に `.local/sgg-env/Scripts/python.exe -B experiments/016/scope_grid/checkpoint.py scope-grid-Q-t0-d0-b20-v1 --save`、同じコマンドの保存なしで再照合する。

### 2026年12月17日 13:59 JST　重なる机の扱いを追試

[p10を発端にした重複統合](016/still_storage/resolve/duplicates/RESULTS.md)は864グラフ×17通り、14,688件。入口から再採点しハッシュ `2f218bd5efd1ed1d28e471b87f60b84f03fc0d82809d66b20ca64f59e5d601b2` が一致。5テスト合格。3モデル併用で重なる机をまとめると実写の一致3→4問。増えたのはIDの扱いが変わった1枚のみ。種類と位置が合う参照物の喪失は0、辺を引き継がなければ正解した関係を失う例あり。

開発キューはPID 15856、285/1,854工程終了。C02最初の6枚のDINO照会471件正常、関係判定中。6/24出力のうち4件は分割上限に達したため不完全。採点後に前項のcheckpointで未完了の原因と候補・親の対応を再照合する。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。

### 2026年12月17日 14:53 JST　C02 Qwen・タイルなし・深さ0を照合

[6条件36出力](016/scope_grid/RESULTS.md)で完成8、不完全28、各条件で種類も合う直接関係0/66。再生したのは2実行、計973処理。DINOのしきい値0.20→0.30で判定前の候補959→576枠、位置一致48/72は同じ個体。DINO併用時の関係判定は164→100要求、合計約1,607→1,118秒。形式不正18件は重複ID、打ち切り7件は辺の繰り返しを確認。各実行の再採点、42画像対の再計算が一致。15テスト合格。

PID 15856、290/1,854工程終了。C02の照合は2/24実行、6/72条件、36/432出力。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。深さ1の提案中。個別採点後に `experiments/016/scope_grid/checkpoint.py scope-grid-Q-t0-d1-b20-v1 --save` と保存なしを実施。b30も同様に確認後、`grid_pairs.py Q 0 1 --save` と保存なしで深さ0からの回復と損失を検証する。

### 2026年12月17日 14:59 JST　全ペアの照会を減らす比較

[収納24枚の全ペア対照](016/pruning/storage/RESULTS.md)を実行。各生成順の4,778要求、延べ9,402参照を元の試行と照合。2種類の生成順×8選択規則を含む3,072グラフの結果は再計算で一致。親3＋左右＋近傍3を使った場合は1,669要求、主語先での要求時間の合計は3,022→1,161秒相当。実写のQwen＋DINOは関係18→17本。近傍のみを選ぶとp05の同じ箱に属する正解を9本失った。既存9件と追加5件のテスト合格。

PID 15856、291/1,854工程終了。C02の深さ1で、最初の深さ0で照会語が空だった画像00と02にも44語、11語が出た。6枚で1,386件の初期照会に加え混雑時のみ追加で分割する。まだ候補一覧と関係を採点していない。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。個別採点後の再計算は前項のコマンド。

### 2026年12月17日 17:01 JST　1段再分割と低いしきい値

C02の[Qwen・初期タイルなし・1段・0.20](016/scope_grid/checkpoints/scope-grid-Q-t0-d1-b20-v1/)は2,190件を再照合し、正常2,120、関係応答の形式不適合35・途中終了18、最終記録の未完成17。4条件×6枚で7グラフ完成。Qwen＋DINOは再分割なしから候補枠959→3,094、位置一致48→71/72、種類一致27→41/72。完成は1/12のまま。全4条件で種類まで正しい直接関係は0本。合成配置1つの開発比較。元の[採点](016/scope_grid/reports/scope-grid-Q-t0-d1-b20-v1/)と照合結果を保存し、再集計の一致を確認。

PID 15856、295/1,854工程終了、しきい値0.30の関係を実行中。`.local/sgg-env/Scripts/python.exe -B experiments/live.py` で確認。0.30の採点完了後、`experiments/016/scope_grid/checkpoint.py scope-grid-Q-t0-d1-b30-v1 --save` と `grid_pairs.py Q 0 1 --save`、深さ2の流用元の採点後に `checkpoint.py render-stage-Q-v2 --save`。各コマンドを保存指定なしでも照合する。

### 2026年12月17日 17:22 JST　写真を事前に指定しない検索

[全24枚の検索画面](016/still_storage/search/across/index.html)・[結果と再現コマンド](016/still_storage/search/across/README.md)・[登録と試行の照合](016/still_storage/search/across/reports/receipt.json)。54方式の1,296グラフのうち正常951、失敗345を含めて計画46,656対象、同一質問をまとめた42,768検索を再計算し保存結果と一致。重複するP7ボトルは5対象。実写16問のQwen＋DINO→Gemma主語先の経路一致は写真指定で3、全24枚で2、経路優先で3。全体検索で残る要確認は22→26件。仮参照との照合。合成8件は検索前の個体の対応が0。9テスト・画面用出力の再現・Chromeの2画面幅で24原本と表示切替を確認。

PID 15856 は295/1,854終了。C02の0.30の関係判定は17:21に131件が終端、次の要求が実行中。監視 `.local/sgg-env/Scripts/python.exe -B experiments/live.py`、次の再計算は17:01の項。501行との[照合手順](016/coverage_plan/snapshot06/README.md)のテスト6件が合格。両しきい値の照合が3組揃ったら `audit06.py create --blocks 3` と `replay --blocks 3`。

### 2026年12月17日 17:56 JST　初期タイルなしの1段を両しきい値で照合

静止画C02の[1段の対比較](016/scope_grid/RESULTS.md)を保存・再計算した。DINOのしきい値を0.20→0.30にしても候補の位置71/72件・種類41/72件を維持。併用時の関係判定554→314件、完成1→2/12グラフ、種類まで合う直接関係0/66本。単体の2条件も含む計36グラフで完成9・未完成27。2段0.20は[既存実行の照合](016/scope_grid/checkpoints/render-stage-Q-v2/)で全3,681件から対象4条件を確認。照合済み5/24実行、16/72条件、96/432グラフ。

キューはPID 15856、299/1,854工程が終了し、Qwenの2段0.30の関係判定中。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。採点後は `experiments/016/scope_grid/checkpoint.py scope-grid-Q-t0-d2-b30-v1 --save` と `grid_pairs.py Q 0 2 --save` を実行して保存指定なしでも照合。次は501行の台帳照合（3組）と初期タイルあり。

### 2026年12月17日 17:58 JST　同じ入力で文字・外観・親を比較、移動先を検証

A09の[24配置×32条件](016/render_tracks/context/RESULTS.md)を検算。全3,282件の読取を2回再実行し、戻り値と生出力が揃った。4切り出しで領域外のエラー表示を再現。4件は全て空で、両しきい値での採用文字に混入なし。0.20で時点をまたぐ先頭一致は外観と親で250/834組、文字も制約に加えると241組。[日本語検索30,720件](016/render_tracks/context/query/RESULTS.md)は0.30の個体で11→13/120問、収納経路は0。

[移動の72条件](016/render_tracks/context/reappear/RESULTS.md)は1,728件、延べ20,736画像対を再現。0.20の119組で位置とRGBの同名候補から全候補の色分布に替えると、先頭1→18組、上位3件16→33組。両端に対応できない63組を残した。[119組と75枚の比較画面](016/render_tracks/context/reappear/index.html)を2画面幅で検証。テストは8＋2＋7件と表示の検算。再現手順は各結果末尾。A09の台帳反映は上記C02の3組と一緒に行う。

キューはPID 15856、299/1,854終了。C02の初期タイルなし・2段0.30の関係判定中。次の監視と再計算は17:56の項。実写の独立列・未使用質問・独立した審査は保留を維持。

### 2026年12月17日 18:04 JST　追跡の分離と別個体の混入を点検

A09[方向別96行](016/render_tracks/context/reports/directions/totals.tsv)・[個体別2,304件](016/render_tracks/context/reports/directions/instances.jsonl.gz)を再生成した。外観と親を使い0.20で近接する2枚を追うと、文字なしで391/403組、文字ありで393/403組が分離。物品・容器に別IDが混入した軌跡は2→0本。全32条件で方向による集計の差なし。異時点の候補を確定履歴に加えていないことを検査。

[台帳照合の第6版](016/coverage_plan/snapshot06/README.md)にA09と全写真横断の保存結果を追加。全6テスト合格。正式保存は初期タイルなしの3組が揃ってから。PID 15856で299/1,854終了、2段0.30の関係判定を継続。監視・再計算は17:56の項。

### 2026年12月17日 19:30 JST　Qwenの初期タイルなしを再集計

[C02の再分割2段](016/scope_grid/RESULTS.md)でしきい値0.30の578記録を原出力と照合し、初期タイルなしの6実行18条件を検算。1段から2段で単体は同じ1枚が完成し、全景で種類一致18→25、局所で18→24件。DINO併用の候補の一致は位置71・種類41件のまま。完成28/108グラフ、種類込みの正しい直接関係・2段連続の包含は0。

[第6版・最初の3組](016/coverage_plan/reports/progress-06/03/REPORT.md)は212ファイルと501条件を確認し同じハッシュで再計算。保存済みの出力を確認できた開発行は72→77/270、独立231行は保留。再現は `experiments/016/coverage_plan/snapshot06/audit06.py replay --blocks 3`。静止画の範囲・深さの検証と動画のK2照合を区別。

キューは301/1,854終了。PID 15856、Qwen初期タイルあり・再分割なし0.20を進行中。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次の採点後は `experiments/016/scope_grid/checkpoint.py scope-grid-Q-t1-d0-b20-v1 --save` と再計算。0.30も同様に検証し `grid_pairs.py Q 1 0 --save`。6組終了後に `audit06.py create --blocks 6` と再計算。

### 2026年12月17日 19:36 JST　位置の一致と中身の名前を分けた診断

[Qwen・初期タイルなしの18条件](016/scope_grid/OBJECT_RESULTS.md)で、6枚×条件ごとに72対象を候補・生成・完成の各段階で照合。DINO併用1段以上の候補は物品の位置20/20件、種類を先に限定すると1/20件、位置だけで先に対応してから種類を見ると0/20件。単体の2段の完成分で種類まで合った物品2件は同じボトルの2回の観測。診断4テストが合格し、3組で再計算が一致。

キューは301/1,854終了、初期タイルあり・再分割なしの提案が進行中。次の操作は19:30の項に加え、両しきい値を照合した後に `experiments/016/scope_grid/by_object.py Q 1 0 --save` と保存指定なしの比較。

### 2026年12月18日 01:52 JST　Qwen初期タイルあり、再分割なし0.20の監査

[提案から採点まで7,405記録](016/scope_grid/reports/scope-grid-Q-t1-d0-b20-v1/)と[全4条件×6枚の物体別照合](016/scope_grid/checkpoints/scope-grid-Q-t1-d0-b20-v1/)を再現した。C02は7/24実行、22/72条件、132/432グラフを照合済み。今回24グラフは全て未完成。前段の上限到達は区画1、物品列挙14、照会語22。関係判定の形式不正117、打ち切り61。両種の問題は同じ画像に重なる。

関係判定前はQwen単体470枠で位置69・種類47/72件。四隅を見せない同深さより種類の一致が6件増えたのは全て箱。中身の物品は位置18/20件、種類4/20件。DINO併用は9,113枠で位置71・種類41/72件。物品の位置20/20件で種類が合ったのはボトル1件。途中の生成で物品から直接の正しい収納関係はどちらの方式にもなかった。

PID 15856、306/1,854終了。0.30を同じ保存済みDINO出力から再構成し、関係を判定中。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。採点完了後は `experiments/016/scope_grid/checkpoint.py scope-grid-Q-t1-d0-b30-v1 --save`、`grid_pairs.py Q 1 0 --save`、`by_object.py Q 1 0 --save` と保存指定なしの再計算。

### 2026年12月18日 04:58 JST　四隅を加え再分割しないQwenで両しきい値を検証

[初期タイルの対比較](016/scope_grid/RESULTS.md)で8,373件を再現し、78組の比較と[容器・物品別](016/scope_grid/OBJECT_RESULTS.md)の432件を検算。C02は8/24実行、24/72条件、144/432グラフで完成28。今回の全36グラフが未完成。0.30にするとDINO併用の関係判定が1,524→932件、候補の位置71・種類41件は同じで物品の種類は1/20件のまま。列挙の上限と判定のID重複・繰り返しを別に数えた。

PID 15856 は308/1,854終了、四隅ありで再分割1段のQwenを実行中。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次の採点後に `experiments/016/scope_grid/checkpoint.py scope-grid-Q-t1-d1-b20-v1 --save` と保存指定なしで照合。0.30の後に同じ確認と `grid_pairs.py Q 1 1`、`by_object.py Q 1 1`。両方とも初回のみ保存指定。

### 2026年12月18日 10:27 JST　時間の長い関係判定の内訳を表示

PID 15856、310/1,854終了。Qwen初期タイルあり・再分割1段、0.20の6枚中3枚を終え、4枚目が進行中。初回判定1,347/2,836組、追加の再分割76件を含む応答1,423件のうち形式不正88件、打ち切り38件。DINOは9,762/9,762正常。最終記録12/24件はいずれも未完成。関係判定の終了とグラフの完成を分ける。

`.local/sgg-env/Scripts/python.exe -B experiments/live.py` に保存済みの候補と1回あたりの件数から算出した初回判定の進み具合、再分割による追加判定の完了数を表示する処理を追加。再確認は別。必要な候補が揃わないときは初回総数を表示しない。済んだ8実行すべてで初回＋追加の件数が保存済みの最終結果と一致し、表示用テスト17件合格。次の採点・照合は04:58の項。

### 2026年12月18日 15:36 JST　Qwen初期タイルあり・1段・0.20

[13,311記録](016/scope_grid/reports/scope-grid-Q-t1-d1-b20-v1/)と[24グラフ](016/scope_grid/checkpoints/scope-grid-Q-t1-d1-b20-v1/)を再生成して照合。C02は9/24実行、28/72条件、168/432グラフを照合済み。今回の関係判定は初回2,836＋追加170＝3,006件。うち形式不正196、打ち切り85。単体で画像末尾03と05の全景と局所が完成し、完成分で種類まで合った11件は両方式とも全て箱。0.20併用は候補の位置71/72、種類41/72、うち物品の種類は1/20件、最終12グラフは未完成だった。

PID 15856、313/1,854終了。しきい値0.30で9,762件のDINO出力を再利用し、10,095枠、初回1,688組の関係判定中。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。採点完了後に `experiments/016/scope_grid/checkpoint.py scope-grid-Q-t1-d1-b30-v1 --save`、`grid_pairs.py Q 1 1 --save`、`by_object.py Q 1 1 --save` と保存指定なしでも照合する。

### 2026年12月18日 23:28 JST　Qwen初期タイルあり・1段・0.30と計画の再点検

[1,862記録](016/scope_grid/reports/scope-grid-Q-t1-d1-b30-v1/)を再計算し、[比較114対](016/scope_grid/pairs/Q-t1-d1/)と[延べ432対象](016/scope_grid/objects/Q-t1-d1/)を照合。10/24実行、30/72条件、180/432グラフの採点が一致し、完成は32/180。直近の6条件の4完成はいずれも単体で、物品の種類と位置の一致は0。併用の関係判定は0.20の2,896件から0.30の1,826件に減ったが、どちらも完成0/12。[結果](016/scope_grid/RESULTS.md)。第6版監査の `preview --blocks 5` は248ファイル、開発出力あり78/270、独立231行は全て保留。

PID 15856で316/1,854工程が終了。2段のDINO実行中。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。次に0.20の採点完了後、同じPythonで `experiments/016/scope_grid/checkpoint.py scope-grid-Q-t1-d2-b20-v1 --save` と保存指定なしで突合。0.30終了後も同様に照合し、`grid_pairs.py Q 1 2`、`by_object.py Q 1 2` と `experiments/016/coverage_plan/snapshot06/audit06.py create --blocks 6`、`replay --blocks 6` へ進む。

### 2026年12月18日 23:34 JST　実験計画の照合と2段の関係判定開始

[計画と実績の差](PLAN_REVIEW.md)を保存し、[簡略版](REMAINING.md)にI6全編再探索を明記。015・016の事前登録とキューは変更なし。`.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/plan_check.py` で015固定36条件の初回と採用試行、追加対照込み717行、016の元501行、C02の登録81工程とキューの順序、終了までの時間と両しきい値検証済み5組を照合。照合用6テスト、進捗用17テストが合格。R5の語数確定時に容量を再点検する。

PID 15856、317/1,854終了。初期タイルあり・深さ2・0.20は6枚のDINO 20,085件が全件正常、先行の照会語は330件中1件が形式不正。子PID 21684が関係判定の初回5,618組と必要な追加判定を実行。現在の操作と次の採点は23:28の項を参照。

### 2026年12月18日 23:44 JST　入れ子で物品と収納先を一緒に選べたか

[C02の5組の検査](016/scope_grid/OPPORTUNITY_RESULTS.md)。10,378要求で主対象・補助ID、追加分割、統合したグラフを再現。初期タイルあり・1段の単体では物品20件で両端の種類と位置がそろった4組のうち、子の判定時に一対一対応の親も選べたのは0。同じ親に重なる別のIDまで認めると2件。併用は同じ基準で両端1、提示0。完成グラフで別の対応により見つかった延べ22件の包含は全て箱同士。正式な点数は変更していない。C02関連テスト32件合格。

PID 15856、317/1,854終了。23:43に2段0.20の初回32/5,618組の終了を確認。監視は `.local/sgg-env/Scripts/python.exe -B experiments/live.py`。今後の組も23:28の各照合後に同じディレクトリで `opportunity.py Q 1 2` と `alternate_ids.py Q 1 2` を保存と再計算の順で照合する。

### 2026年12月18日 23:53 JST　実写用の空台帳と合成での照合

[D01〜D03の台帳](016/capture_plan/README.md)を作成。開発8配置24時点80問、独立24配置72時点240問の枠のみ。実写の確定・独立の審査は増えていない。13テスト合格。再現は `.local/sgg-env/Scripts/python.exe -B experiments/016/capture_plan/rehearse.py`。[合成台本](016/capture_plan/synthetic_check.json)の144画像、1,962の物品・容器等の時点別記録、240問と別表現の対応を照合。初回→2回目に24配置中21配置で少なくとも一つの基準座標が変わり、12配置で直接の親が変わった。在庫のID集合は全て不変。元の合成による移動試験を、配置を変えない対照と持出しの試験には流用しない。

C02はPID 15856のまま初期タイルあり2段の0.20を実行中。23:51に初回81/5,618組。監視・再開は23:28、23:44の項を参照。

### 2026年12月19日 00:04 JST　配置を固定した再訪と、持出し・同種品追加の対照

[追加対照の登録](016/revisit/PLAN.md)と[採点規則](016/revisit/MEASURES.md)。T0の48枚を再利用、112枚を新規描画する。12月18日23:58、23:59のBlenderの2回の終了コードは3221225477で、原因未確定。画像4枚の検査結果を保持し、通常の起動環境で同じCPU描画を再開した。00:03に新規16枚の検査済み、合計64/160。記録は `016/.local/revisit-v1/render.log`、`.local/revisit-v1-resume-01.log`。実行中の描画を二重起動しない。未完了ならルートから `.local/sgg-env/Scripts/python.exe -B experiments/016/revisit/resume.py`。終了後同じフォルダーの `render.py verify`、`detect.py plan`、`detect.py run` の順。CPUで5要求×160枚を予定。正式な独立評価の件数に含めない。

GPUキューは既存のPID 15856で317/1,854工程終了。C02はQwen、初期タイルあり・2段・0.20で00:03に初回判定145/5,618組。監視と次の照合は12月18日23:28、23:44の項を参照。

### 2026年12月19日 00:11 JST　CPU試験の再現手順

[追加試験の手順](016/revisit/README.md)。登録後に20テストが合格。最初の2場面40枚で可視正解を渡して集計を検査し、1,072対象、1,012関係を全て回収。これは採点系の確認。既存の本棚写真1枚の復号予行で読込中に異常終了。CPU版の既知の読込順で5要求と4方式を再現した。予行は `.local/revisit-v1-check-control*.log`。描画は00:10に136/160枚確認済み。残り24枚と原本の照合後、台帳を展開して推論に進む。GPUはPID 15856のまま、00:10に初回179/5,618組まで確認。

### 2026年12月19日 00:21 JST　160枚の照合と追跡の登録、CPU実行を復旧

[合成160枚](016/revisit/README.md)は全て異なる画像。新規112枚、既存48枚。全マスクと生EXRを照合し、再計算とも一致。登録した検出800要求、後処理640件、2検出×3撮影範囲×9追跡方法×24配置の1,296比較を確認した。28テスト合格。

00:21にCPU版 `016/runs/cpu2-revisit-v1` で30/800要求、24/640グラフが正常。読込失敗1回の後に推論が2回停止したが、両方とも中断記録を保持して再試行に成功。PID 11048が続行。停止を確認した場合だけ `.local/sgg-env/Scripts/python.exe -B -X utf8 -u -X faulthandler experiments/016/revisit/start_cpu.py detect`。終了後は同じコマンドの引数を `score --save`、`score` とし、続けて `track_infer.py`、`track_score.py` をそれぞれ初回は `--save`、次は指定なしで実行する。事前登録と実験結果を区別する。

GPUは既存PID 15856、317/1,854工程済み。00:20にQwenの初回219/5,618組、再分割追加6件の終了を確認。

### 2026年12月19日 00:30 JST　開発8枚の人手時間の準備

[旧014の3方式と015のGemma単体・DINO補完](015/review_timing/README.md)の審査票を準備。5方式322件の出所を231項目に整理。014生出力の自己参照77件と、015で既に除外した35件を区別。6テストが合格。実画面はブラウザのローカルファイル制限で未確認。人の判定・秒数は未取得。独立60枚の4,638件とは別に扱う。再検証は `.local/sgg-env/Scripts/python.exe -B experiments/015/review_timing/make_packet.py`。

00:29時点でGPUはQwen初回259/5,618組、再分割追加8件まで終了。CPUはPID 11048、85/800検出と68/640後処理が正常。起動方法を変えた後は9分を越えて継続。再開は00:21の項を参照。

### 2026年12月19日 00:34 JST　棚の前後3枚に対する追加の失敗分析

00:31に棚20枚の検出100要求と後処理80件を完了。近景でK6ボトルと別個体X8がいずれもbattery、空き位置には同じ位置の検出なし。X8の別の候補は「bottle jar」と復号された。これを受けて[追加分析](016/revisit/README.md)を用意。30テスト合格。静止画の照合後に同じディレクトリの `word_audit.py --save` と `word_audit.py` も実行する。CPUはPID 11048のまま密集箱へ進んだ。GPUのQwenは初回272/5,618組、再分割追加10件まで確認。監視と再開は00:21および12月18日23:28を参照。

### 2026年12月19日 01:15 JST　撮り直し試験の前半80枚

棚、密集箱、部屋、机を完了。CPU版は400/800検出と4方式各80件、計320/640件の後処理が正常。別に中断2試行を保存。PID 11048のまま本棚の処理に進んだ。GPUはPID 15856のまま、Qwenの初回477/5,618組、再分割追加18件。計495件中、形式不正52、打切り9。現時点の図表には混ぜていない。完了時は00:21、00:34の手順で原本から復元する。

### 2026年12月19日 02:19 JST　160枚の撮り直しと追跡の照合を完了

[結果と根拠画像](016/revisit/RESULTS.md)。DINOの検出800件・後処理640件は02:14に完了。中断2試行を含む1,442試行を保存。生テンソルからの最大スコア差と座標差は0。0.20で位置1,466/2,436、種類まで257/2,436。全景の種類一致65、近景を合わせると230。物品・容器の移動173対で位置優先は保持0、外観優先23、種類も合う保持は外観優先4。持出しに続く別個体への誤結合を、途中の撮影回を飛ばした場合の保留で防げた一方、同じ個体の再発見も失った。54条件×24配置を保存し全表の再計算が一致。30テスト合格。合成開発用であり、実写の判定は増えていない。

GPUのキューは既存PID 15856、317/1,854工程済み。Qwenの初回815/5,618組、再分割追加36件が終了。完了時に対象の0.20を先に照合し、0.30と組がそろうと6組分を監査する。監視・次の操作は12月18日23:28と23:44の項を参照。

### 2026年12月19日 02:26 JST　候補数をそろえた名称選択

[合成の18条件](016/revisit/labels/RESULTS.md)を2,880件全て保存・再検証、追加5テスト合格。0.20で画像ごとの候補数を元に合わせると、最強の登録語を使う方法は物品257→505/2,436。新規309、喪失61。直接の包含は1→3/1,269。本棚の物品は167→165。全ての代替名を残す設定の983件は9,353候補での上限的な値。次は同じ条件を静止画24枚の既存テンソルで確認し、実写16枚の結果を分ける。

02:24:57 のキューは PID 15856 稼働、317/1,854。Qwen初回845/5,618組、追加38件。0.20の採点・照合はこの関係判定後。再開時は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py` で突合し、稼働中は二重起動しない。

### 2026年12月19日 02:33 JST　実写への適用と同点の検証

[静止画24枚の再検証](016/revisit/labels/photos/RESULTS.md)。36条件864件とIoUを変えた2,592件を保存し全件再計算。既存192件の判定が一致、追加5テスト合格。実写16枚で0.20・最高得点語・同数は位置と種類27→33/121、配布元の分類との対応8→7/56。直接関係1→5/47の差は1枚の机。指定区間0→2/16のうち同点に依存しないのはキーボードの1問。合成8枚の経路は全条件で0/8。元の採点、独立評価、キューの条件は変更していない。

02:32:10 に PID 15856 稼働、317/1,854工程。Qwen初回885/5,618組、追加40件。再開時は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py` と実行ログで突合。次の区切りで0.20の保存表を検証し、0.30と組がそろえば12月18日23:28と23:44の要領で比較する。

### 2026年12月19日 02:41 JST　物品の名前を選び直した後の最終目視

[合成の追跡と最後の観測](016/revisit/labels/continuity/RESULTS.md)3,888件・打切り9,072件を再現し追加5テストに合格。元の位置や名前の処理を変えずに照合した432件は以前の追跡と一致。0.20で各写真の候補を同数にした最高得点語と外観優先では、視野ごとの移動で種類まで合った保持4→14/173。移動後の最終写真と個体まで一致するのは3/100。追加規則でも全経路0/100。机上の静止の正解が全体の改善を占める。

採点初回は同名モジュールの読込先を修正。以前の採点との照合で244件の最初の組の並びが異なり、集合の差が0であることを確認し、対応付けた後に元の物品ID順へ合わせた。失敗した2回は採点結果を出力していない。事前計画の位置規則への相対リンクの誤りは当初の登録をGitに保存した上で修正し、内容の再現性を確認する。02:41:31 に PID 15856 稼働、317/1,854工程。初回931/5,618組、追加42件。再開時の手順は02:33の項を参照。

### 2026年12月19日 02:45 JST　前回の2枚から再発見する場合

[2枚の情報を合わせた追試](016/revisit/labels/continuity/RESULTS.md)は386,208比較を再計算し、追加分を含む7テスト合格。移動100件、0.20・最高得点語・重なり抑制・外観優先の例で最後の写真4、撮影回までなら22。撮影回の2枚から親の関係を併合しても全経路一致は0。元の計画の相対リンクを修正し、cdd7f857との照合で、リンクとそれに依存したハッシュだけが異なり、追跡・辺・採点データは同一であることを確認した。02:43:56 時点のGPUは PID 15856 継続、317/1,854工程、Qwen初回946/5,618組＋追加42件。稼働中のため二重起動しない。次の区切りは0.20の採点終了。手順は12月18日23:28と23:44の項。

### 2026年12月19日 02:47 JST　2段・0.20の1枚目を終了

PID 15856、317/1,854工程。Qwenの初回961/5,618組、追加42件まで確認。DINOの20,085件は正常。1枚目の4個の最終出力は全て incomplete。Qwen単体は候補135件、関係の形式不正などで全景1、局所2件の invalid_graph。DINO併用は候補5,593件、どちらも最大深さでの上限23件、invalid_graph は全景50件・局所27件。全て部分出力を保持。採点の確定は6枚の処理後。

台帳 `016/runs/scope-grid-Q-t1-d2-b20-v1/tasks.jsonl` で1枚目の最終記録と2枚目の開始を確認。稼働中は監視だけを行う。0.20の採点が完了したら `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/scope_grid/checkpoint.py scope-grid-Q-t1-d2-b20-v1 --save` と保存オプションなしの再計算。0.30も終了したら12月18日23:28・23:44の手順で6組を確認する。

### 2026年12月19日 08:32 JST　Qwen初期タイルあり・2段・0.20が3枚を通過

PID 15856、317/1,854工程。関係の初回判定2,911/5,618組、追加96件終了、4枚目へ移行。3枚×4出力のうち単体全景の末尾01と02が完成、残り10件は未完成。DINO併用は最初の3枚で5,593、7,586、3,857候補。3枚目の unavailable 1件は全景と局所が共有した [照会語の応答](016/runs/scope-grid-Q-t1-d2-b20-v1/raw/31/31afcea150ce434e9c508741898263a1/output.json)。HTTP 200、終了理由 stop でも、2番目の名前が閉じ角括弧だけのため形式不正。通信失敗として再起動せず、測定上の失敗として残す。次は0.20の採点後、02:47の照合を実施する。

### 2026年12月19日 14:45 JST　初期タイルあり・2段・0.20の6枚目

工程317/1,854のまま、キュー PID 15856 と既存の子 PID 21684 が稼働中。初回判定4,882/5,618組（86.9%）、追加178件。関係判定の終端5,060件中、形式不正315件・打切り89件。最終出力は22/24件が保存され、Qwen単体全景4/6、局所2/6が完成、併用は保存した10件が部分出力。残る2件を実行中。完成は正解を意味しない。DINOは全20,085件が正常。6枚目の最終出力と採点が終わったら、02:47の手順で再計算する。

### 2026年12月19日 17:24 JST　Qwen初期タイルあり・2段・0.20の照合完了

17:04に判定、17:17に採点、17:24に再計算と保存ハッシュの照合まで終了。[26,702記録](016/scope_grid/reports/scope-grid-Q-t1-d2-b20-v1/)から[4条件](016/scope_grid/checkpoints/scope-grid-Q-t1-d2-b20-v1/)を復元。Qwen単体で全景4、局所2が完成、DINO併用は全12件が部分出力。単体の完成分で種類まで合った物品は[ボトル1件](016/scope_grid/OBJECT_RESULTS.md)。C02累計11/24実行・34/72条件・204/432グラフを照合、完成38/204、直接関係の正解0。しきい値を両方照合した比較は5/12組のまま。

320/1,854工程済み、PID 15856。17:19から0.30の関係判定に進んだ。0.30の候補20,685枠、初回26/3,452組（17:24:13）。終了後は `checkpoint.py scope-grid-Q-t1-d2-b30-v1`、`grid_pairs.py Q 1 2`、`by_object.py Q 1 2`、`opportunity.py Q 1 2`、`alternate_ids.py Q 1 2` の順で保存と再計算。続いて12月18日23:28の第6版監査を6組で実施する。

### 2026年12月19日 17:28 JST　QwenのID重複・再確認の追試

[追加診断](016/scope_grid/response_check/RESULTS.md)を24実行で登録、照合済みのQwen11実行（1,308比較）の保存と再計算、5テストに合格。単体の初回と再確認の72組は全て評価。初回で正しい直接関係が延べ6本あったが、全て同じ場面の同じ箱の組で、再確認で3本が消え3本が逆転。最終段階で重複IDをまとめても正しい直接関係は増えなかった。元の点数は維持。PID 15856、320/1,854。0.30の初回41/3,452組（17:27:10）。17:24の手順のほか、各実行の照合後に `experiments/016/scope_grid/response_check/evaluate_response.py` を該当run名で保存と再計算、Qwen12実行が揃ったら `compare.py Q 12` で照合する。

### 2026年12月19日 20:27 JST　Qwenの判定中にGPU負荷を照合

PID 15856、320/1,854工程。0.30の初回973/3,452組、再分割36件終了。[GPUの記録](016/runs/scope-grid-Q-t1-d2-b30-v1/gpu.jsonl)の17:19:25〜20:26:42は約5秒間隔の2,214回、使用率平均92.47%、中央値97%、0%の2回はどちらも単発。最高80℃。直前の0.20のverifyは12,397回、平均92.52%。[要求記録](016/runs/scope-grid-Q-t1-d2-b30-v1/tasks.jsonl)の最初の関係判定1,002件は1件平均11.18秒、前の終了から次の開始まで合計4.81秒、最長0.33秒。GPUを測っていない採点や切り替えの時間は平均に含まない。

`.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py` で現在の段階と直近5分のGPU測定平均、最新記録の経過秒数も表示。0%を含め、別段階・再開前・書きかけの行を除く。[テスト](test_live.py)19件と実行中データで確認。次の操作は17:24と17:28の0.30保存・再計算。

### 2026年12月19日 20:55 JST　モデルの読み直しを検査

[起動の照合](016/resources_check/README.md)を追加。ここまで新規Qwen16回、DINO5回に同一段階での余分な起動なし。0.30への変更6件でDINOの39,493件を再利用。後半の主要4種の動画処理も区間ごとの起動を確認。資源関連16テスト合格。GPUの実行設定と順序は維持した。

PID 15856、320/1,854、0.30の初回1,121/3,452組、追加42件終了。次は17:24・17:28の再集計と `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/resources_check/startup.py` で完了後の起動を照合する。

### 2026年12月20日 02:44 JST　Qwen初期タイルあり・2段・0.30の最終画像

320/1,854工程。PID 15856、子7260、Qwen 5060。12月19日17:19から起動1回のまま。初回2,952/3,452組、追加126件終了。終了した3,078件中、形式不正175、打切り63。先の5枚10グラフは部分出力、残る6枚目の全景を実行中。GPU約5秒ごとの6,670回の平均92.3%。次は採点後に12月19日17:24・17:28の手順と20:55の起動照合を実施し、Gemmaの初期タイルなし0段を確認する。

### 2026年12月20日 04:32 JST　入れ子のQwen全6組を再計算、Gemma開始

04:16に0.30の判定終了、04:24に採点、04:30に再計算・入力照合まで終了。[3,634記録](016/scope_grid/reports/scope-grid-Q-t1-d2-b30-v1/)のうち関係判定3,598、形式不正195、打ち切り73。採点した12件は全て部分出力。[6組の台帳](016/coverage_plan/reports/progress-06/06/REPORT.md)は266ファイル、61,654記録で再現。C02全体で12/24実行、36/72条件、216/432グラフ。完成は単体30、併用の0.20で3、0.30で5の計38件。直接関係の正解0。[入力に親がなかった例](016/scope_grid/OPPORTUNITY_RESULTS.md)と[重複IDの追試](016/scope_grid/response_check/RESULTS.md)を照合。Qwenの新規16段階で起動計74.35秒、段階の合計211,084.69秒。関連49テストに合格。

322/1,854工程。PID 15856、04:24:57にGemma初期タイルなし、0段の0.20へ移行。起動5.157秒。物品名を繰り返して4,096トークンで[打ち切られた例](016/runs/scope-grid-G-t0-d0-b20-v1/raw/31/31db133a988c450f868fa0091b1abbf6/output.json)あり。04:31:53に2枚目。次は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py` で確認し、採点後に `experiments/016/scope_grid/` の `checkpoint.py scope-grid-G-t0-d0-b20-v1` と `response_check/evaluate_response.py scope-grid-G-t0-d0-b20-v1` を初回 `--save`、続いて引数から保存指定を外して再計算。0.30も同じ手順後、`grid_pairs.py G 0 0`、`by_object.py G 0 0`、`opportunity.py G 0 0`、`alternate_ids.py G 0 0`、`response_check/compare.py G 2` で保存・再現、`experiments/016/coverage_plan/snapshot06/audit06.py preview --blocks 7` で確認。

### 2026年12月20日 04:39 JST　親箱を一緒に渡す候補順を追加比較

[主対象の並べ方5通りと補助2通り](016/scope_grid/grouping/RESULTS.md)。Qwen側1,080件と親子11,880件を再計算して確認。初回の判定回数を維持し、0.30併用で物品と親を同時に入力できる場合が0→5件に増えたが、全て同じ写真・ボトルだった。上限3枠の補助を使うため実行時間や精度は未測定。最初の集計は列名の重複で保存前に停止。旧台帳を残し列名を直して全条件の一致を検査、6テスト合格。

Gemmaは322/1,854、2枚の候補を列挙し3枚目に進んだ。04:32の手順に加えて、各組の別ID照合後に `experiments/016/scope_grid/grouping/evaluate_groups.py G-t0-d0` と `summarize_groups.py G 1` を保存、再計算する。次の組は該当する組名と先頭からの組数を使う。

### 2026年12月20日 04:45 JST　8場面での候補順と実写の箱の中身

[候補順の66,240件と実写の88条件](016/scope_grid/grouping/RESULTS.md)を別工程で保存・再計算。合成160枚の0.20複数語・全件では中身と親を一緒に提示できたのが229→306件、密集箱だけなら67→56件。実写の採点できる inside 20組では固定50語の18種類の復号で中身の種類一致が0。追加語の個別指定で中身6件、親0件。別のQwen列挙・Gemma関係判定の主語先で11件回復したが、全て同一写真の缶。追加の検出と名称の組み合わせを確認する。

主工程はGemma0段の6枚目。初期タイルなし、物品列挙39件中15件打切り。322/1,854工程、PID 15856。採点終了後の操作は04:32・04:39の通り。

### 2026年12月20日 04:53 JST　箱と中身の語を分けて併用

[追加14語と固定50語の組み合わせ](016/revisit/labels/photos/expanded/RESULTS.md)。24枚×144方式の3,456件と、位置の照合条件を変えた10,368件を保存・再計算。初回の参照モジュールの衝突を解消し、修正前とグラフ・候補の記録が一致。4テスト合格。公開実写の収納は両端が最大5/20、正しい辺が最大3/20。先頭が指定区間に当たるのは最大5/16問。同点順によらず正しいのはそのうち3問。追加語は参照から選んだ開発比較。

324/1,854工程、PID 15856。Gemmaの物品列挙は41件中17件が打切り。DINO照会は327/327正常。関係初回11/164組に到達。主工程は起動済み。04:32・04:39の手順で採点後に照合する。

### 2026年12月20日 05:00 JST　長い応答を途中から見分ける検査

[Qwenの21,345応答と追加比較](016/scope_grid/prefix/RESULTS.md)を保存し再生。同じ辺8回の反復で上限終了503件を全て検知、正常にも19件反応。本文3,072文字を待って同じ条件で判定すると正常への反応0、検知後の残り文字の割合は中央値68.9%。実際の短縮時間は未測定。6テスト合格。

324/1,854工程、PID 15856。04:59:19でGemmaの関係初回39/164組。04:32・04:39の手順に加え、各実行の採点後に `experiments/016/scope_grid/prefix/audit.py scope-grid-G-t0-d0-b20-v1` を実行名別に初回 `--save` と保存なしで照合し、同じフォルダーの `summarize.py G --runs 1` で途中集計。

### 2026年12月20日 05:09 JST　両者の支持と反復の転用

A04の[静止画の合意比較](016/still_storage/agreement/RESULTS.md)で原本336件から1,440グラフを構成し、144対照と3,360組の得失を検算。6テスト合格。R3で実写16枚の複数の親は32→4件、正しい直接関係は0のまま。R6では両判定がそろったのは3枚のみ。いずれも独立試験ではない。[反復検知を同じ24枚に転用](016/scope_grid/prefix/RESULTS.md)し、127応答のうち正常95件は誤検知0、上限に到達した15件は6件を検知。上流失敗113件は別記。

主工程324/1,854、PID 15856。Gemma初回80/164組、形式不正38件。最終14/24件のうち13件が未完成。05:00・04:39・04:32の手順で採点後の検証を行う。

### 2026年12月20日 05:13 JST　品名が空の判定の診断を追加

[入力の品名を使い直す4条件](016/scope_grid/response_check/empty/RESULTS.md)について5テスト合格。Qwenの初期タイルなし0段の0.20では、照合した144件のグラフと一致が全て保存済み対照と同じ。Gemmaは05:12:32時点で関係判定93/164組、44件の形式不正のうち41件に空欄。324/1,854工程、PID 15856を継続。

04:32・04:39・05:00の再現手順に加えて、各実行の採点・応答検査後に `experiments/016/scope_grid/response_check/empty/empty_labels.py scope-grid-G-t0-d0-b20-v1` と同じフォルダーの `summarize_empty.py 1` を実行名・実行数に合わせ、初回 `--save` とその後の保存なしで検算する。

### 2026年12月20日 05:28 JST　Gemma最初の0.20を照合

[24グラフ](016/scope_grid/RESULTS.md)と654工程、[空欄の検証](016/scope_grid/response_check/empty/RESULTS.md)、[反復の検出](016/scope_grid/prefix/RESULTS.md)を再計算した。1件完成、23件未完成、正しい直接関係0。空欄を候補名で補うと種類は62→96件、物品0のまま、辺も復元すると複数親159→284件。05:27:20にDINOの327照会を使い直して0.30の関係98組へ。PID 15856、327/1,854工程。

監視は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py`。次は0.30の採点終了後、04:32、04:39、05:00、05:13の再開手順を実行名 `scope-grid-G-t0-d0-b30-v1`、累計実行2・組数1で実施。

### 2026年12月20日 05:49 JST　Gemma初回の対比較

[0段の対比較](016/scope_grid/RESULTS.md)・[空欄](016/scope_grid/response_check/empty/RESULTS.md)・[候補配置](016/scope_grid/grouping/RESULTS.md)を再計算。0.30は0.20と比べ関係判定に要した時間が約34%減。両方とも同じ1枚の局所だけ完成、物品の種類一致0。両しきい値7組の照合は42/72条件、252/432グラフ、完成40件。284ファイル・62,442工程記録を検算。関連58テストに合格。

329/1,854工程、PID 15856。05:47:54からGemma初期タイルなし・1段の提案。監視 `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py`。05:28の手順で `scope-grid-G-t0-d1-b20-v1` と0.30の判定・採点後に照合。実行数3・4、組名G-t0-d1、Gemma累計2組、台帳は `audit06.py preview --blocks 8`。

### 2026年12月20日 07:44 JST　Gemmaの初期タイルなし1段・0.20

[24グラフと774工程](016/scope_grid/RESULTS.md)を再現。単体の中身の位置は0→6/20、種類0のまま。併用の完成は1枚。空欄に入力の品名を補っても中身の特定は増えない。0段と1段で併用144件の送信内容と応答本文が一致したため、同じ要求が占める時間を調べる。

334/1,854工程、PID 15856。07:42:33から0.30の関係98組。次は05:49の手順で組比較と台帳を照合し、既存の `render-stage-G-v2` を0.20の2段として採点し直す。元の推論は再起動しない。

### 2026年12月20日 07:50 JST　同じ入力を繰り返した費用

[実際の要求と応答の照合](016/scope_grid/repeated_inputs/RESULTS.md)でQwen側60,838件とGemma側先頭3実行1,346件を検算。繰り返し21,034件と546件で出力は全て一致。入力の再実行時間は各7.0%、29.8%。VLMとDINOの合計。登録済みの独立再試行は変更せず、追加4テスト合格。

334/1,854工程、PID 15856。07:49に1段0.30の関係判定32/98。次の操作は07:44の通り。Gemma累計6・12実行では `experiments/016/scope_grid/repeated_inputs/repeats.py G 6` または `G 12` を初回 `--save` と保存なしで照合。

### 2026年12月20日 08:06 JST　初期タイルなし1段の対照、2段の0.20

[対比較](016/scope_grid/RESULTS.md)で48/72条件、288/432グラフ、完成42、302ファイル確認。[既存の0.20](016/scope_grid/checkpoints/render-stage-G-v2/summary.tsv)を再生した分も含めると17実行、52条件、312グラフ、完成43、直接関係0。[計画照合](plan_check.py)に個別の検算と合計を追加。8テスト合格。`checkpoint.py status` でも52条件と一致。

338/1,854工程、PID 15856、08:03:21からGemmaの2段・0.30。監視は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py`。終了後は05:28・07:50に記載の手順で `scope-grid-G-t0-d2-b30-v1`、累計6実行、G-t0-d2、Gemmaの3組目、台帳の9組目。次の初期タイルあり0段の処理を重ねて起動しない。

### 2026年12月20日 08:27 JST　Gemmaの初期タイルなし6実行を照合

[結果](016/scope_grid/RESULTS.md)と計画を再照合し、C02で54/72条件、324/432グラフ、完成44、正しい直接・2段とも0。320ファイル確認、関連75テスト合格。[入力の繰り返し](016/scope_grid/repeated_inputs/RESULTS.md)はGemma側6実行で処理時間の46.6%。正常分は全体の15.7%。公式の処理や独立再試行を省略しない。

340/1,854工程、PID 15856。08:23:34からGemmaの初期タイルあり0段0.20。監視は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py`。終了後は05:28の手順で `scope-grid-G-t1-d0-b20-v1` を検算し、応答と空欄の集計はGemma累計7実行。次に0.30を照合し、G-t1-d0の対比較、Gemma4組、台帳10組を確認。

### 2026年12月20日 08:34 JST　C02で物体の遮蔽と位置誤差を確認

[遮蔽と品名](016/scope_grid/visibility/RESULTS.md)で108件の投影を保存し、全景が元マスクと完全一致。物品は可視20件、隠れた22件。初めの9組で候補162件、最終324件、参照延べ5,832件を3水準で照合。元の物体別表とも324行が一致。7テスト合格。0.50→0.30で中身の種類一致が増える候補集合はなかった。

340/1,854、PID 15856。実行中の初期タイルあり0段は08:27の手順で継続。C02全12組の照合完了後に `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/scope_grid/visibility/overlap.py 12 --save` と保存なしで検算する。

### 2026年12月20日 08:36 JST　R5の照会名と枠を確認

[自由語の追跡](016/scope_grid/visibility/RESULTS.md)で先頭9組の延べ108画像条件と360物品を再照合。初期タイルなしのGemmaは3段階とも登録語の照会0/20件、Qwenのタイルあり2段では4/20件。0.20と0.30は元データを共用。追加3テスト合格。全12組で08:34の照合後に同じフォルダーの `query_trace.py 12 --save` と保存なしで再確認する。

340/1,854工程、PID 15856。Gemmaの初期タイルあり0段は継続。次の対照と再開手順は08:27の通り。

### 2026年12月20日 17:23 JST　Gemmaの関係判定を確認

342/1,854工程、PID 15856。初期タイルあり・0段・0.20は9:40に候補生成、10:07にDINO 5,354件を終了。関係の初回判定1,856/2,098組、未完出力19件。17:20時点の形式不正665件中521件は空欄、76件は空欄とID重複、68件はID重複。候補集計は暫定で、併用の中身の位置20/20、種類1/20。[起動・負荷と残り時間](016/resources_check/README.md)を進捗表示に追加。21＋5＋8テスト合格。

監視は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py`。採点後は08:27の手順で `scope-grid-G-t1-d0-b20-v1` の累計7実行、続いて0.30を照合。全12組の追加検算は08:34と08:36の通り。

### 2026年12月20日 18:26 JST　Gemma初期タイルあり0段・0.20を再生

[結果と未完理由](016/scope_grid/RESULTS.md)、[ボトルと親箱の入力](016/scope_grid/OBJECT_RESULTS.md)を確認。検算済みは19/24実行、58/72条件、348/432グラフ、完成44、正しい直接と2段0。初回関係2,098件中735件は形式不正、1件は打ち切り。併用の物品の位置20/20、種類1/20。正しい箱のIDがボトルの判定入力になかった。

345/1,854工程、PID 15856。0.30はDINO照会5,354件を全て再利用し、18:23から関係1,290組。監視は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py`。終了後は05:28の手順で `scope-grid-G-t1-d0-b30-v1`、Gemma累計8実行、G-t1-d0、Gemma4組、台帳10組。次は初期タイルあり1段。全12組の追加は08:34と08:36も参照。

### 2026年12月20日 23:16 JST　初期タイルあり0段、全6条件を確認

[しきい値対比較](016/scope_grid/RESULTS.md)で60/72条件、360/432件、完成44、直接と2段の正解は0。73,713件の処理記録、338ファイルを検算。0.30では初回関係の合計時間が併用で37.9%減少した一方で[缶の位置を1件喪失](016/scope_grid/OBJECT_RESULTS.md)。[同じ要求に入った親子](016/scope_grid/OPPORTUNITY_RESULTS.md)でボトルの親を選択できず。

347/1,854工程、PID 15856。23:13:38から `scope-grid-G-t1-d1-b20-v1` の候補作成。監視は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py`。05:28の再生・検算手順でGemma累計9実行。0.30終了後にG-t1-d1、Gemma5組、台帳11組。全12組の追加検算は08:34・08:36・07:50も参照。

### 2026年12月21日 09:58 JST　初回判定の経過と候補数を減らす比較

349/1,854工程、PID 15856。初期タイルあり1段のGemmaで物品列挙417件、DINO照会13,497件が終了。09:51に関係初回1,349/5,160件。暫定の候補は併用30,171件。位置20件、種類2件は同じボトルの別時点。最終結果は未確定。監視は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py`。次の再生と検算は前日の23:16の通り。

[候補の整理](016/scope_grid/dedup/RESULTS.md)で480/576件を照合し、9テスト合格。種類別に1件で初回判定の組数はQwen側で91.8%、Gemma側で80.6%減る試算。実際の登録済み推論には適用していない。11・12組の両しきい値検算後は同じフォルダーの `make_graphs.py 11` と `evaluate.py 11` を順に初回 `--save` 付きと保存なしで照合し、12組も同様に進める。

### 2026年12月21日 10:05 JST　実写16枚・合成8枚での候補整理と再検索

[写真24枚×144条件×4方式](016/scope_grid/dedup/photos/RESULTS.md)13,824件を保存・再照合し、元の3,456件でグラフ・判定・同点の扱いが一致。3テスト合格。実写の改善20件は全て同じp19の菓子で、IoU 0.988の同じ箱の別名の枠を整理。実写で指定区間の一致は最大5/16、同点の影響がないのは最大3/16のまま。独立評価には含めない。

349/1,854工程、PID 15856。10:03のGemma初回判定は1,403/5,160組。監視と再生は09:58と前日の23:16の手順を継続する。

### 2026年12月21日 10:12 JST　物品と箱を同時に提示する条件

[種類別の整理と並べ方を合わせた診断](016/scope_grid/dedup/layout/RESULTS.md)で4,800/5,760件を再照合、5テスト合格。物品から親への同時提示は種類別に残して登録順に親候補を加えるとQwen 16/240、Gemma 2/160。2段は14、2。元の同じ物品と箱を使う入力の比較で、新しい関係の推論は含めない。

349/1,854工程。監視・再開は09:58と前日23:16の通り。11・12組目は候補の整理と並べ方の照合後に `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/016/scope_grid/dedup/combined.py 11 --save` と保存なしの照合を追加し、12組目で引数を12に置換する。

### 2026年12月21日 15:14 JST　実行中のファイルとGitの保存範囲を確認

[実験記録の案内](../README.md)に経緯・結果・生データの場所を追加。ローカルのGitを `git fsck --full --no-dangling` で検査し、異常なし。未参照の一時ファイル1件はそのまま保持。リモートは未設定。`runs/` と `.local/` は対象外で、Gitの履歴から生データ全体を復元することはできない。

進行中の `experiments/016/runs/scope-grid-G-t1-d1-b20-v1/artifacts.jsonl` で15:10:47 JSTまでの先頭65,619行を照合。入力JSON 16,984件、出力JSON 16,984件、生応答3,421件、切り出し14,733件、検出配列13,497件で、ファイルの欠落・サイズやSHA-256の不一致は0。台帳の先頭37,702,617バイトのSHA-256は `a7b8917b918e68bd1a5754ec5260f0c9eeb7cb00207d56a4ab6f981251966e31`。追記分、未登録のファイル、回答の正誤、バックアップの有無はこの照合に含めない。

349/1,854工程。PID 15856、15:11時点の初回関係判定は2,806/5,160件、3/6枚終了。監視は `.local/sgg-env/Scripts/python.exe -B -X utf8 experiments/live.py`。採点後の照合は10:12、09:58と前日の23:16の通り。

### 2026年12月21日 17:01 JST　公開版からの追試を検証

GitHubの[公開先](https://github.com/TakashiSasaki/SceneGraph)を認証なしで別フォルダーに取得。別のPython環境で[予測からの採点](../reproduce/README.md)を実行し、015開発40枚と独立60枚の36方式、016の入れ子収納360グラフ、合計3,960件が一致した。実験の作業ツリーと別のクローンで、配布元からQwen・Gemmaと各プロジェクター、Grounding DINO Tiny、llama.cpp b13056を取得してハッシュを照合。元画像1枚でCPU推論を実行し、Qwen単独12物体、Gemma単独5物体、DINO単独12物体、2併用を含む4方式で関係0件。GPUで得た結果とは物体名や参照物体に対応した数に差がある。元の設定で新規試行の準備まで行い、実行中のGPUキューは継続。

### 2026年12月21日 17:09 JST　初期実験と収納検索の再計算、CPU再推論の比較

[002〜014](../reproduce/early.py)で001の保存ログ監査と初期の検算・集計を再実行し、保存値と一致。実写16枚と合成8枚の[検索](016/still_storage/search/across/README.md)は別のクローンで再計算。1,296グラフの正常951、前段失敗313、形式不適合17、上限到達15を残し、46,656件の対象別評価、検索42,768件、集計3,888行を確認。

[CPUで推論し直した2枚](../reproduce/examples/)の検出配列20個、構造化出力の応答8件を検算。別の開発例 `86463a5a7dcb1a69` はGPU実行でGemma単独とDINO＋Gemmaの双方が指定した関係を回収したため事後選定。CPUでもGemma単独は person → wearing → hat を回収。DINO＋Gemmaは対象の人と帽子が候補にあっても関係を出さず、GPUの結果と異なる。件数や原因の一般化はしない。

### 2026年12月21日 17:50 JST　生応答・入力・実行ログの追試用データを作成

[配布台帳](../reproduce/assets.json)に60個のZIP、合計12,634,492,869バイト、復元先1,009,493件を登録。全ZIP間で復元先の重複は0件。入力画像、検出配列、HTTPの応答、切り出し、終了したサーバーのログ185本と349工程までの実行記録が対象。[試験別の復元方法](../reproduce/ARCHIVES.md)と[出典・範囲](../reproduce/RELEASE.md)を記録。モデル本体は[配布元から取得して照合](../reproduce/models.py)する。GitHubへの転送は作業中。

検算専用のPython 3.12.16環境で、CPU版PyTorchとtorchvisionを入れた手順を実測。015の1枚36グラフ・1,019件と入れ子収納の2試行36グラフ・973件を生の応答にさかのぼって確認。別クローンで収納24枚の基本336グラフ、転用288グラフ、語彙診断384グラフ、出力順比較4,829応答を照合した。収納の実写5本（59コマ）の再構築と、Perception Test 25本（17,540フレーム）の既存予測と検索順位の再計算にも成功。元の動画を全て公開できるわけではなく、配布対象は素材ごとに異なる。

[014](../reproduce/repeat014.py)では40枚、1,102組の入力とモデル、試行別の設定を照合。[015と016](../reproduce/infer.py)の新しいGPU試行は登録まで確認。進行中のGemmaのGPU推論に割り込む実行は行っていない。

### 2026年12月21日 18:10 JST　追試データの公開と匿名取得を確認

18:02:11 JSTに[GitHub Releases](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-20261221)に60個を公開。タグ `evidence-20261221` は [af3f55f5](https://github.com/TakashiSasaki/SceneGraph/commit/af3f55f5e338bf61e6767d8869b8f9320215a9b4) を指す。認証なしで取得した配布情報の全60個で、名前、サイズ、公開URL、SHA-256が[固定版の台帳](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-20261221/reproduce/assets.json)と一致。公開前に個別に作ったZIPは全て別の作業コピーに復元し、入れ子収納の20実行・73,713件の処理記録を使う検算にも成功。

別の空フォルダーに認証なしで公開タグをクローン。実験機のキャッシュを使わず、[手順](../reproduce/ARCHIVES.md)の `smoke`、`015-scores`、`grid-sample`、`016-perception-video`、`logs` の重複を除く16個（759,103,057バイト）を実際に公開先から取得。展開先39,208件。モデルの重みは未導入。

- 1枚36グラフの1,019件を原応答にさかのぼり照合。オフラインでの再検査でも4,011ファイル全件が一致、書き直し0件。Git収録の2例も検出配列20個・生応答8件と採点が一致。
- 保存予測から015の3,600グラフと016の360グラフを再採点。入れ子収納は初期分割なし・再分割なしのQwen 2試行について、生応答からも24件と12件を復元。完成が7件と1件であることを再確認。
- 25本のMP4でフレームと時刻の照合から対象別の検索集計までを再実行。ログはサーバー185本のほか、349工程までの実行台帳・ログと014のログ。検算後の `git status` に変更なし。全60個の再ダウンロードや全方式の新規推論を実施したという意味ではない。

### 2026年12月21日 18:19 JST　公開先の取得範囲を拡大し、CPUで36方式を実行する手順を追加

認証なしで取得した16件のZIPは全体を再度ハッシュ照合。残り44件も公開URLから `Range` で末尾を読み、206応答、ファイル長と手元のバイト列を確認。別途GitHubが記録したSHA-256と手元の全体照合値は60件とも一致。全量を再取得した16件と区別する。

公開タグのクローンで開発8枚、開発40枚、独立60枚と試運転1枚の4試行に対して、015のレポートを全項目照合。3,924グラフ、420,235イベント。試運転と開発8枚には開発40枚と同じ入力がある。独立60枚では生の応答からの検算でも2,160グラフ、41,081件の処理記録が一致。独立60枚の検算値は `7952db9204761b2d98dfb3f1814244511e195efa8aa8e45bf7dfec90df97c183`。

[CPUの新規実行手順](../reproduce/CPU.md)を追加。元の応答を与えた[検査](../reproduce/check_cpu_replay.py)でDINOの照会10件、2モデルのHTTP要求972件、初回・採用時の全36方式の採点が一致。完了後の再開で追加の呼び出しは0件。これとは別に、画像から36方式を新しく推論し、途中の出力と結果まで比較する。

### 2026年12月21日 20:11 JST　入力を固定する関係判定の比較を追加

配布ZIPから復元した別コピーで `--offline --verify` により全60個、復元先1,009,493件のSHA-256を再検査した。独立60枚に続いて開発40枚の生記録29,187件を照合し1,440グラフを確認。照合値は `4e3daa092828aaa2518910cfbc2f73bac37b54f62b6acff8f71f6b519e8b04e5`。試運転と開発8枚を含む4試行で処理記録76,579件、グラフ3,924件。公開先から別途全量を再取得したものは16個で、残りの44個は末尾と配布側チェックサムを照合した。

公開の `8a01a451` から同じ写真でCPU推論を実施中。[1対1の対応](../reproduce/compare_cpu.py)による中間点検では、物体数はGPUと同じでも、種類を正規化しIoU 0.50以上で対応したのはQwenの列挙9/12、同時生成10/12、Gemmaは5/5と4/5、DINOは12/12。Gemmaのペア判定は476件中、GPUと同じ要求が8件のみ。上流の変動があるため、これとは別に[入力を固定](../reproduce/CPU.md#gpu試行の物体候補切り出し質問文を固定する)して各モデルに483件ずつ元の要求を送る。

元の関係判定966件で、本文の異なる要求は451種類、うち両モデル共通447種類。初回のテスト用応答をHTTP本文だけで索引すると、`model=local` が共通で混同が起きた。テストをモデル別に直し、[検査](../reproduce/check_cpu_fixed.py)で全件の応答文と有向辺集合が一致。不一致は試験用の一時フォルダー内で発生し、実験時の記録は変更していない。

### 2026年12月21日 20:29 JST　初回のGit取得を縮小

公開コミット `67d58aa9` から認証なしで[必要なファイル](../reproduce/sparse.txt)を取得。Gitのパック容量は実測4.07 MiB。通常の浅いクローンでは約455 MiB。ライブラリと生データのダウンロードは別途必要。[導入手順](../reproduce/MINIMAL.md)を追加した。

静止画の開発40枚、独立60枚、入れ子収納20実行の再採点は合計3,960件で一致。2枚の例に加え、公開済みの3個のZIPから1枚分を復元し、36方式、1,019件の処理と検算値が一致。保存した応答をCPUの実行手順に渡す検査では、検算だけの環境で `transformers` のバージョン取得に失敗したため、手順に従い推論用の環境に切り替えた。DINO照会10件、HTTP要求972件、採点36方式、台帳の3,972ファイルと再開時の追加のモデル呼び出し0件を確認。

### 2026年12月21日 20:50 JST　新規環境での追試と固定候補のグラフ再構成

公開版 `82ca9603` を改めて匿名で浅く取得し、[軽量な手順](../reproduce/MINIMAL.md)の通りに新規のPython 3.12環境でライブラリを順に導入。Gitのパック4.07 MiB、再採点3,960件、2枚の例、公開ZIPを3本取得して1,019件を検算。2種類の保存応答による手順検査、`pip check` が通り、Git管理ファイルへの変更なし。

[関係判定だけを差し替える比較](../reproduce/compare_fixed.py)を追加。通常の集計用読み込みは最終グラフと物体候補のみを索引しているため、関係判定の採用応答もメモリ上の索引に追加して照合した。元の応答を両側に使った対照では966要求と全36方式のグラフが一致。関係を別に推論しない2方式を除いた34方式で、両側が空22、空でない一致12。これは組み立ての動作確認であり、新しいモデル推論の一致率とは区別する。

### 2026年12月21日 21:45 JST　写真から36方式をCPUで再推論

実行時刻18:47:41〜21:38:43 JST。公開コミット `8a01a451` から、同じ開発用の写真1枚、CPU 4スレッドで新規に推論し、全1,019件と36方式を完了。言語モデルの起動待ちはQwen、Gemma、Qwenの3回で計30.64秒。[結果とコマンド](../reproduce/results/CPU.md)と[個別の比較値](../reproduce/results/cpu-first36.json)を保存した。GPUで76本、CPUで86本の辺を出力し、対応した辺は延べ30本。両方に辺がない21方式、両方に辺があってすべて対応した1方式。指定の人と犬を両方とも検出した方式はどちらもなし。

[追加配布用の記録](../reproduce/releases/evidence-cpu-20261221.md)は3,997ファイル。別コピーで新規に基本ライブラリだけを入れた環境に復元して、3,972件の成果物、採点、比較の照合値を確認。公開前検査で抽出した4件はDINOのトークナイザー関連ファイル名とそのSHA-256で、ファイルから計算した値と一致した。引き続き物体と指示を固定し、関係判定のみを再推論中。

### 2026年12月21日 23:55 JST　元の関係判定966件を同じ入力でCPU追試

21:46:07 JSTに[写真から再推論した試行](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-cpu-20261221)を公開。タグ `evidence-cpu-20261221`（`d5e3affa`）の新規軽量クローンでGitのパック4.08 MiB。認証なしでCPU試行と元のGPU試行の4個のZIPを取得し、合計8,008ファイルを復元。重み、PyTorchなしで36方式の採点と比較値が一致。初回に検査した100万件超の一時復元先は、ZIPと同一のファイルのみを検証用コピーから取り除いた。元の実験記録と配布用ZIPは別に保持。

21:39:54〜23:52:26 JSTに全966件の判定を実行。Gemma・Qwenそれぞれ1回起動。両側で辺が空の913件を除くと、辺集合は46/53件で一致。GPU側とCPU側で辺の集合が変わったのはGemmaの全景2件、Qwenのペア5件だった。再構成した34方式では両方空21、空でない一致8、差があるもの5。元の76本のうち72本が対応した。[比較結果と再検算手順](../reproduce/results/CPU.md#物体候補画像と質問文を固定した追試)、[追加配布用の記録](../reproduce/releases/evidence-fixed-20261221.md)を保存。別コピーでこの記録3,867件を展開し、元の要求・応答、関係集合、グラフの検算値を照合した。

### 2026年12月22日 00:01 JST　固定入力の追試データの公開と入れ子収納の軽量取得

12月21日23:56:21 JSTに[関係判定を再実行した試行](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-fixed-20261221)を公開。タグ `evidence-fixed-20261221`（`ffcc5bad`） の新規軽量クローンで、認証なしで初回3個と追加1個のZIPを取得。7,878ファイルを復元し、重みやPyTorchを含まない別環境で966件の要求・応答、34方式の関係の差と同時生成のみの2方式を照合した。

同じクローンに[入れ子収納用のファイル](../reproduce/sparse-grid.txt)を追加すると、Gitのパック容量は4.09 MiBから21.85 MiBになった。公開先から取得済みの `grid-sample` を復元し、検算用の環境で2実行36グラフ、973件の処理記録が一致した。

### 2026年12月22日 00:50 JST　初期タイルあり・再分割1段のGemmaの0.20を照合

00:38:42 JSTまでに工程351を完了。初回5,160組、追加4件、再確認128件を含む19,408件を再生し、[4条件24件](016/scope_grid/checkpoints/scope-grid-G-t1-d1-b20-v1/summary.tsv)を照合。正式な完成は0件。単独で確認した範囲は64/72条件、384/432グラフで完成44。しきい値の対比較済みは60条件、360グラフ。後続の0.30は同じ検出から候補を再構成し3,096組の初回判定へ進んだ。追加のモデルサーバーは1回起動、受付まで6.67秒。

[ボトルと直接の親箱の例](../reproduce/cases/box/README.md)で合成画像、5,990候補、全景・局所への要求と生応答をGitのみでも再検算できるようにした。対応する2つのIDのうち、物品はどちらの要求にもあり、正しい親箱はどちらにもなかった。品名の補正だけでは辺を回復できない。公開用に[生応答と終了したログ](../reproduce/releases/evidence-g11-20-20261222.md)を取り分け、工程記録の検査で検出した4個の `key` は、各コマンドとスクリプトから再計算した工程識別用のSHA-256と一致した。

### 2026年12月22日 01:09 JST　公開先から入れ子収納を復元して検査

00:51:45 JSTに[初期分割あり・再分割1段・0.20のGemma](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-g11-20-20261222)を公開。タグの先頭は `bcbe8860`。追加ZIP3個は583,033,814バイト、復元先74,224件。[台帳](../reproduce/assets.json)の4リリース合計は65個、13,295,268,874バイト、1,091,581件。

新規の匿名クローンでGitのパックは基本5.18 MiB、入れ子の計算に必要な追加取得を含めて27.10 MiB。設定と画像も含む6個のZIPを公開先から取得し、75,124ファイルの復元とオフライン照合に成功。21実行の再採点、うち新しい試行の19,408件の生記録から24グラフを再構成し、未完成24件を含めて一致。`storage_case.py --archive` で全景・局所の実例と配布データ内の要求・応答も一致した。

### 2026年12月22日 11:07 JST　P7ボトルの関係だけを試す条件を固定

しきい値0.30のGemmaが6枚目の判定を継続。0.20から候補が30,171→18,545件に減ったが、物品の位置20/20、種類2/20件は変わらず。0.20の[例](../reproduce/cases/box/README.md)の物体候補を固定し、CPUだけで[入力を変える試行](../reproduce/cases/box/PLAN.md)を用意した。

[要求64件](../reproduce/cases/box/design.json)の照合値は `0292be72d939a568e1c172ce38b76521b3e33ee75375c56dc736b048ee75a8be`。既存10方式を使った入力と、正解情報を使う対照6組を分ける。モデルを起動せず元のGemmaの要求2件と応答を照合し、再開と改変の検査を通した。

### 2026年12月22日 11:36 JST　条件を固定して8場面の静止画に広げる

P7用の[比較ページ生成](../reproduce/p7_review.py)のテストと2応答の照合を完了。GemmaのP7判定は28/32件で継続。GPUは `scope-grid-G-t1-d1-b30-v1` の最後の画像の局所判定を継続中。

P7とは別の[8場面の試験](../reproduce/cases/location/PLAN.md)で、既存の[入力24枚](016/still_storage/panel/inputs.jsonl)と公開済みのZIP `016-images`、`render` に同じハッシュがあることを照合した。DINOの位置規則の回答24件と一致。質問時に対象の候補を1件または最大3件とし、品名の再生成の有無を比較する。[入力台帳](../reproduce/cases/location/design.json)は `154169ea752ff60b28a8e8c1005e5d56b6e86845c68543117c80a5262cde53b6`。評価対象192条件。5問の候補不足40条件と12件の共有で、モデルに送る要求は140件になる。試験用の応答で全件の送受信、再開、改変検出を確認した。実モデルの追試はP7で両モデルの処理が済んでから[手順](../reproduce/cases/location/README.md)の `local` を `first` として開始する。

### 2026年12月22日 12:18 JST　P7の64件を検算し、再分割2段と収納写真の判定に進む

GemmaとQwenの[P7追試の結果](../reproduce/cases/box/RESULTS.md)。GitHubの `f5e6651f` から取得したコードで64件をCPUで処理し、55件が有効、Gemmaの9件は品名空欄のため無効。S2を同時に提示してもP7からの正解は両モデル0/8。P7とS2の種類までそろったのはGemma3件、Qwen5件。前者3件とも `S2 inside P7`、後者は4件で `S2 on P7` を確認した。比較と元の記録の照合値は `09f55ad466d6f52c2ea8d17b54a746c6c4af4d78b56a6d6c66e18d2e798d5bfd`。[配布の手順](../reproduce/releases/evidence-p7-20261222.md)と[比較画面](../reproduce/cases/box/review.html)を追加。ブラウザーで64件の選択、342か所の候補切り替えと局所・全景の表示を確認した。

12:14:48 JST、キューは354/1,854工程終了。しきい値0.30の初回判定3,096件は正常2,133件、形式不正963件。検算中。GPUは `scope-grid-G-t1-d2-b20-v1` の区画・物品提案へ移行。CPUは `.local/public-check/locate` で `db80ceab` の写真24枚を準備し、140要求の判定に移行。これが終わったら[項目順96要求](../reproduce/cases/box/order/README.md)を実行する。軽量取得に不足していた `snapshot.py` を追加し、`.local/public-check/order-fresh`（`97c327f2`）で新しく取得し、入力とモデルを確認した。

### 2026年12月22日 12:29 JST　入れ子収納の11組目の再採点と親の候補の確認

[P7の公開版](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-p7-20261222)を認証なしで軽量取得した。Gitのパックは6.65 MiB。追加の241ファイルを取り出し、`p7.py first --verify` と `p7_review.py first --check` で64件の判定と配布用の表・画面を再生成して照合した。

[GemmaとDINO、初期タイルあり・再分割1段・0.30](016/scope_grid/RESULTS.md)の処理記録3,132件を照合。0.20の検出値を再利用した。候補は30,171→18,545件、関係判定は5,036→3,096件に減り、0.30では正常2,133・形式不正963件。追加12グラフは全て未完成。合成の1配置6枚で計22/24実行、66/72条件、396/432グラフを再採点した。完成44件、種類・位置・向きの合う直接関係は0件。[候補の整理と並べ方](016/scope_grid/dedup/layout/RESULTS.md)では、同じボトルの延べ4件で親を提示できた。

0.30の判定は00:39:32〜12:06:02 JST、採点は12:06:04〜12:14:47。判定中のGPU使用率平均88.2%、0%は8,091回中8回、最高79℃、サーバー1回の起動から受付まで6.67秒。12:14:48に354/1,854工程が終了し、続いて再分割2段に入った。稼働中の工程は[今回の追試資料](../reproduce/releases/evidence-g11-30-20261222.md)に含めていない。

### 2026年12月22日 12:52 JST　入れ子収納の公開版を検算し、収納の24枚を少量で配布

12:30:54 JSTに[1段・0.30の追加資料](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-g11-30-20261222)を公開。タグ `0dc554b7` を認証なしで取得し、0.20の検算済みデータと合わせて86,010ファイルをオフラインでも照合。入力と応答から19,408件・3,132件の処理をたどり、24件と12件全てが未完成だった結果を再現した。

[収納の24枚](../reproduce/cases/location/detector/README.md)は、既存7個のZIPから24画像と456照会の入力・出力・検出配列をまとめた。1,392ファイルのSHA-256は元資料と全て一致。既存ファイルの再収録のため、延べパス数と固有のパス数は区別する。画像は11,663,133バイト、検出は22,476,279バイト。従来のGPUの資料から24枚のグラフを組み直し、1,364物体と1,327本の辺を全件照合。試験用の再生でも全456件、再開時の追加処理なしと検出配列の変更の拒否を確認した。

[同じ照会をCPUで実行する計画](../reproduce/cases/location/detector/PLAN.md)を固定。照会の照合値は `20d2e2e6f5e97bf5232179d82e0dd323d8efb71f77988f9705b4dabfb5448972`。収納先の選択140要求とP7の項目順96要求の後で、検出からの追試を実施する。

### 2026年12月22日 12:58 JST　公開した24枚の追試とGemma側で同じ入力を処理した時間

12:53:45 JSTに[収納写真と検出の抜粋](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-panel-20261222)を公開。認証なしでタグ `d6bbd0ec` を軽量取得。Gitのパックは6.73 MiB、収納の追加分込みで11.68 MiB。公開先から2個のZIPを取得し、オフラインで1,392ファイルを照合。保存した456照会から1,364物体、1,327本の辺を再構成。24枚のグラフ照合値は `490a13bfd2ef00453af770f6a708daf5b78366f4d8b17156312103f187b5a3ee`。GemmaとQwenの入力140件が一致し、再開とデータ改変の検出を含む4テストに合格。CPU版DINOの入力と重み8件を確認し、推論待ち。

[Gemma側10実行で入力が一致する処理](016/scope_grid/repeated_inputs/RESULTS.md)は8,057/33,805件。合計時間の14.9%、全て先行の結果と一致した。正常だけを共用できるなら対象は5.8%。モデル起動の時間、既に共用したDINO検出、物体や関係の集計などは含めていない。

### 2026年12月22日 13:05 JST　画像の途中経過を追加

[進捗表示](live.py)に元の領域の初回と追加の件数を分けて表示する処理を追加した。13:04:44、実行工程は354/1,854完了、Gemmaの再分割2段・0.20は1枚目の物品列挙で元の14/30件と追加71件が終端。GPUはこの段階の583標本で平均86.0%、0%は1回、サーバー起動は1回。処理に使っている設定や記録は変更していない。22テストに合格し、[保存したDINOの初回件数](016/resources_check/README.md)も2試行で一致した。

CPUでの所在と隣接の選択はGemmaが70/70件、Qwenが42/70件まで終了。両モデル各1回の起動。`068d2fdc` に24枚の判定を写真上の枠と照合する画面と、P7の項目順の試験で4条件を見比べる画面の作成コードを保存した。

### 2026年12月22日 13:32 JST　収納先の選択140応答と600行の比較

[公開版 `db80ceab`](https://github.com/TakashiSasaki/SceneGraph/commit/db80ceab7965949cb5cdade0229a0c56c1832dd6)の軽量取得で[計画](../reproduce/cases/location/PLAN.md)を実行。12:15:27から13:27:42までにGemma、Qwenを1回ずつ起動し、各70要求を終了。全応答と[判定600行](../reproduce/cases/location/trials.tsv)を照合。実写16問で対象・相手を両方選べる写真は4→6枚。[関係だけを選ぶ場合](../reproduce/cases/location/RESULTS.md)にGemmaは4→3問、Qwenは2→5問が一致。合成8問は各方式で1問のまま。品名も書かせた70要求のうち12件は無効、関係だけの70要求は全て形式を満たした。

[比較画面](../reproduce/cases/location/review.html)を幅1,228、500、375ピクセルで検査し、各幅で600件の切替と145個の候補の重ね描きを確認した。[Python標準ライブラリからの集計](../reproduce/locate_pairs.py)も実写と合成の計50組が一致。[ダウンロード前の容量の確認](../reproduce/ARCHIVES.md#取得前に容量を調べる)を追加。追加検査した最初のリリースの25個のZIPは、認証なしで全量9,613,805,915バイトを取得してSHA-256を照合。

13:27:55に[ボトルP7の項目順を変える追試](../reproduce/cases/box/order/PLAN.md)を開始。GPUでは別途Gemmaによる再分割2段・0.20での物品の列挙が進行中。

### 2026年12月22日 13:40 JST　公開版の140応答の検算とCPUで検出から判定までをつなぐ手順

13:33:09 JST、[収納先の選択](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-location-20261222)を公開。タグ `876c7ac3` を認証なしで取得し、Gitのパックは収納用の追加分込みで11.78 MiB。写真24枚と追加437ファイルは公開先から計12,287,387バイトを取得。オフライン照合後、140要求と600行を再構成、比較画面を再作成し、5テストに合格。確認は実験者が新規の作業コピーで実施した。

[検出のCPU追試を用いた比較](../reproduce/cases/location/linked/PLAN.md)を追加した。実写と合成、モデル、対象範囲、品名の出力を分け、位置規則を加えた216組で判断する。[実行手順](../reproduce/cases/location/linked/README.md)では同じモデルに同一内容の要求を送る場合と全件を再計算する場合を選べる。テストで元の候補を使うと追加呼出し0件、1枚で箱のIDを変えると8件だけを計算、対象が消えると無回答も分母に残ることを確認。テスト6件、配布の検査8件に合格。実測による検出・判定はP7の項目順試験の後。

### 2026年12月22日 14:11 JST　54方式の検索画面を小さなクローンで確認

[手順7](../reproduce/MINIMAL.md#7-写真を指定せずに24枚から探す)では静止画24枚の検索を再検算し、元の写真で枠と収納経路を見ることができる。公開版 `9a99cf14` を認証なしで取得し、[取得対象を追加](../reproduce/sparse-search.txt)。Gitのパックは合計15.61 MiB、別に写真11,663,133バイト。基本ライブラリのみで54方式・1,296グラフ、46,656件の集計と画面用データを照合。検索の13テストに合格。幅1,260と510で1枚ごとの5,184件、幅1,360と480で写真を指定しない検索の順位と画像を確認。24枚の画像と百科事典の31位から2位への変化を再現した。

14:05:37 JST、公開版 `fb6e9b70` にGemma側10実行の13個のZIPを取得した作業コピーで、生応答の検算を終了。計1,146,889,792バイト、130,522ファイル。オフラインの照合、[繰り返し入力の検査](016/scope_grid/repeated_inputs/RESULTS.md)、34,599件の処理の再生が通り、記録の変更なし。Qwen側を検算中。P7の項目順試験はGemmaの48件が終了し、Qwenに交代。

### 2026年12月22日 14:33 JST　時刻を指定した検索を再現する資料

[検索目録と再集計手順](../reproduce/cases/finder/README.md)を追加。Gitに圧縮した3,349行を格納。ZIPは1,764ファイル、281,603,416バイト。根拠画像181枚、問い合わせ・回答や推論結果等1,582ファイル、出典1件。以前のZIPと重なる1,513件は同じ照合値。元の集計コードによる全行、元ページのハッシュ、109コマのRGBと時刻、直接参照1,305件と親の参照33件が一致。幅390と1,280のブラウザーで7例、13秒での打ち切り、仮の履歴の分離、全181枚の読み込みを確認した。元動画29本は任意で配布元から組み立てる。手元の動画と全時刻表を照合。2件のMCAPから4視点を再生成し、各MP4と時刻表が一致した。

P7の項目順はCPUで96件の生成・再検算が完了。形式無効8件を含む。14:33に公開静止画24枚でDINOの再推論へ移行。

### 2026年12月22日 14:38 JST　P7の項目順を変えた96件の比較

[事前に固定した比較](../reproduce/cases/box/order/PLAN.md)を匿名取得した `97c327f2` で実施。13:28:18〜14:33:01 JST。モデルを1回ずつ起動し、各48件を処理。元の順序の24回答は前の試行と全て生成文が一致した。正しい親S2を与えた各8入力で、主語を先にするだけでGemmaが0→4件、Qwenは0→0件。Qwenの逆向きの `on` 4件は正しい向きの `on` へ変化し、収納を表す `inside` にはならなかった。両方の順序を変えるとQwenで1件が成功。全体は有効88件、無効8件。同じ合成シーン1枚なので他の場面への効果は未確認。[集計と解釈](../reproduce/cases/box/order/RESULTS.md)、[元の回答を検算する手順](../reproduce/cases/box/order/README.md)。

14:34:33 JST、[時刻指定の検索資料](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-finder-20261222)を公開。匿名で `000a79f8` を取得し、Gitのパック容量7.69 MiBで目録の照合を確認。ZIPを新規にダウンロードし、オフライン検査、再集計、5テスト、幅390・1,280でのブラウザー検査が通った。13秒までに限ると2方式とも12.267秒の箱を返す。

### 2026年12月22日 14:50 JST　候補源の全組み合わせを固定

[同じ静止画24枚での追加計画](../reproduce/cases/location/inventory/PLAN.md)を登録。実写16問のうち、以前のDINOでは9問で対象と相手がそろわなかったため。GemmaとQwenの物品列挙上限を12件と24件に変え、DINOを含む7通りの候補源で計13条件、312グラフを比較する。画像だけを渡す新規96要求のハッシュは `fa8616e73b6252d082ff9745068c267112096869bf47ea46a10b22279d670f03`。元のGPU試行からQwenの24件は画像、指示、設定、送信内容、復号結果を公開ZIP内の原資料と照合。再開・改変検出を含む6テストと配布側10テストが通った。[実行手順](../reproduce/cases/location/inventory/README.md)。CPUのDINO再検出とその候補での判定の後に続ける。

14:38:51 JST、[P7の項目順の追試](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-order-20261222)を公開。匿名取得の `71862cb1` で前回分を含む690ファイルを復元し、オフライン照合、96件の集計、24件の再現、比較画面、判定表、2テストが通った。14:49時点の公開台帳は10リリース・74 ZIP・13,682,565,542バイト。匿名取得時のサイズとSHA-256が全件一致。個別の復元・再採点の検証範囲は各試行の記録を参照。

GPUの `scope-grid-G-t1-d2-b20-v1` は1枚目の物品列挙242要求のうち125件正常、117件打ち切り。再分割後の候補243件、不完全な領域64。次のDINO用は26語と30領域。14:48時点で2枚目へ進行中。キューは継続中なので新たに起動しない。確認は `.local\sgg-env\Scripts\python.exe -B -X utf8 experiments/live.py`。

### 2026年12月22日 15:07 JST　関係を判定する前の中身と親

[入れ子収納C02の途中集計](016/scope_grid/proposals/README.md)。初期タイルあり、0・1・2段の3実行をそれぞれ照合した。Gemma単体の1枚目で中身4件の位置は0→1→3件、種類まで合うものは0→0→1件、親も合うものは全て0件。Qwenは完了済み6枚を再集計し、DINO併用で中身の位置は18/20→20/20、2段で種類まで合うものは4/20→3/20。1配置の候補段階に限る。Gitに正解と候補を収録し、4テストを追加。

[時刻指定の検索](../reproduce/cases/finder/README.md)は匿名で取得した `000a79f8` と専用のPython 3.12.16環境で動画付きの追試も完了。配布元のTUM 6本とEgoViz 13本（計7,348,699,619バイト）から29映像（2,011,313,460バイト）と23時刻表を復元し、全て保存時のSHA-256と一致。目録と再生画面を生成し直し、109コマと1,338リンク（直接1,305、親33）、プレビュー6件を照合。Node.jsの検索7例と130リンクも合格。

14:49の74 ZIPの全目録は延べ1,106,755ファイル。同じパスに複数の記録がある2,905件はサイズとSHA-256が一致。重複を除くと1,103,850ファイル、展開時のデータ量35,659,392,582バイト。これは配布物の同一性の検査で、全てをモデルで推論し直した件数ではない。

### 2026年12月22日 15:23 JST　公開した審査票と検索中の画像

[入れ子収納の途中集計](016/scope_grid/proposals/README.md)は最初の匿名取得でOCRライブラリの読込に失敗。通常の再集計がOCRを起動しないように分け、`53fa4661` を匿名で新規取得。パック14.85 MiB、Gemma R1の1枚とQwen R1・R5の各6枚、5テストが基本ライブラリだけで一致した。

[静止画の審査票](../reproduce/cases/review/README.md)は匿名で `732d2569` を取得、パック18.22 MiB、追加の独立写真は約18 MiB。8枚・40枚・60枚の画像、ページ、全項目、対応表、集計の13・45・65ファイルを復元。6テストと各画面で幅390、1,280の表示・履歴・全画像読込を検査。手元の元の試行からも各集計を再現した。確認用の履歴は破棄し、人の適合率は未確定のまま。

[開封の5コマ](016/nested_cues/README.md)は n02 の原本を配布元から再取得し、時刻とRGBが全件一致。箱の印刷と取り出した実物の違いをGit上で見比べられる。

### 2026年12月22日 15:50 JST　DINOをCPUで再実行した456件

[実写16枚・合成8枚](../reproduce/cases/location/detector/RESULTS.md)の検出は全件正常。重みの読込1回、1.46秒。旧集計器は使わないしきい値の復号結果まで要求し、推論終了後に停止した。元記録を保ったまま `be445d1f` で修正し、匿名取得の環境で全件の整合性と集計を照合した。物体数は8枚で変わったが、位置規則による回答の一致は実写4問、合成1問のまま。対象なし5枚を除く140要求のうち80件は座標だけが違い、44件はIDにも差があり、残り16件は候補か順序の対応に差があった。判定の再利用は0件。15:45からCPU版Gemmaで[次の試行](../reproduce/cases/location/linked/PLAN.md)を開始した。

[入れ子収納の検算](016/scope_grid/repeated_inputs/RESULTS.md)は公開した範囲のGemma 10実行に続き、Qwen 12実行も匿名で取得した `fb6e9b70` から完了。2つの検証を合わせ、25 ZIP、363,160ファイル、96,253件の処理記録、396グラフ。実験全体は進行中で、未集計の2実行は含まれない。

[開封の証拠画像](016/nested_cues/README.md)は `bbe27392` を匿名取得し、8.33 MiBのパックから5枚の照合を完了。中間報告の191リンクと、主な結果・追試手順の相対リンクがGit管理対象を指すことも確認した。

### 2026年12月22日 16:55 JST　入れ子の中身に対応するDINO照会語

[2枚目までの候補と照会語](016/scope_grid/proposals/README.md)を集計。Gemma単体は2段で中身の位置が7/9、種類も一致1/9、さらに親も一致0/9。DINO併用の照会語が2枚目では281語に増えたが、見える種類に対応するのは6語。缶・電池の候補は現在の辞書では種類が一致しない。先頭2枚で初回照会は9,491件、種類が合い得る中身は1/9。実行中の試行の設定、語彙、しきい値、モデルは変更しない。

[CPUでのDINO比較](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-detector-20261222)を15:51:56 JSTに公開。匿名取得した `1cc12245`、パック12.91 MiBと追加2,767ファイルで、オフライン検査、GPU・CPUの456件ずつの照合、表、入力差、6テストを確認。開発・独立の[審査資料](../reproduce/cases/review/README.md)も元の台帳から再構成し、700、2,695、4,638項目が一致。初回の軽量取得で欠けた独立試験の選択情報と、復元時の親試行の切り出しを取得手順に含めた。

### 2026年12月22日 16:59 JST　検出から所在の回答までを再実行

[同じ写真で216組の比較](../reproduce/cases/location/linked/RESULTS.md)。Gemma・Qwen各70件の新規推論。主比較は実写の一致がQwen 5→3問、Gemma 3→3問（獲得と喪失が各1問）。座標だけ異なる80件のうち、両側で有効73件、物品か相手、述語、保留の選択が変わったのは11件。白い花瓶と銀色のノートPCで机の代わりにパレットという候補を選んだ。CPUでの検出のみを原因と断定できない。16:56から[24枚の写真から候補を列挙する96要求](../reproduce/cases/location/inventory/PLAN.md)に移行。

[入れ子の照会語と候補](016/scope_grid/proposals/README.md)は匿名取得した `46425ef3` のパック15.66 MiBでGemma 2枚、Qwen 6枚を集計し直し、8テストも完了。

### 2026年12月22日 17:09 JST　座標の丸めと同じ入力での再現性

[先行試験](../reproduce/cases/location/linked/RESULTS.md)の応答を[公開](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-linked-20261222)。匿名で取得した `75f6d00f` のパック12.92 MiBと追加2,274ファイルでオフライン照合、216組と140件の両表、9テストを確認した。

[座標の桁数の追加比較](../reproduce/cases/location/linked/rounding/PLAN.md)は推論前に対象を固定。前回と同一の5桁を再推論し、3桁と2桁に変えたときの入力一致、選択、正誤を比較する。288件のうち60件は候補なし。重複38件を除く190件で推論する。入力生成と集計の5テスト、公開対象の12テストが通った。

### 2026年12月22日 17:17 JST　候補を残しながらDINOへの照会を減らす試算

[Qwenの6枚を7通りで再集計](016/scope_grid/proposals/BUDGET.md)。3深さ35,273件のDINO処理を照合。2段で先頭16語に既存50語に入る列挙語を足すと20,085件から2,750件に減り、中身の位置20/20、種類も一致3/20。先頭16語だけでは1/20、共通語だけでは位置18/20。元の全語での選択を変えず、関係判定前の候補で比較した。

座標の桁数の[追加試験](../reproduce/cases/location/linked/rounding/README.md)の準備を `5e707f37` の匿名取得（パック12.92 MiB）と画像・先行試行の復元で確認。登録した190件の入力と照合する5テスト、4つの重みとCPU用30ファイルの検証を完了。モデル再推論は後続。

### 2026年12月22日 17:21 JST　入れ子のGemmaで3枚目までの照会語を確定

17:20:29に[3枚目の候補と照会語](016/scope_grid/proposals/README.md)が確定。Gemma単体では先頭3枚の中身10件で位置3→6→8、種類0→0→1、親まで一致0→0→0。3枚目は2段の照会語に缶を表す `can` と `tin` が入り、種類が対応し得る中身が1件増えた。初回の照会は3枚で12,488件を見込む。4枚目に進んでいる。

[照会語を絞る試算](016/scope_grid/proposals/BUDGET.md)は匿名取得した `e88470dd`（パック15.76 MiB）で4テストに合格し、公開ZIPから復元したQwen 3実行の台帳と処理時間を突合した。

### 2026年12月22日 18:02 JST　入れ子のGemmaで4枚目までの照会語を確定

18:01:47に[4枚目の候補と照会語](016/scope_grid/proposals/README.md)が確定。先頭4枚でGemmaの中身の位置3→6→9/11、種類0→0→1/11、親まで一致は0。2段の4枚目は248語と18領域で、新たに4,464要求を予定。中身に対応する語はなく、最初の4枚で計16,952要求、種類の上限は2/11。5枚目へ進んだ。先頭3枚分は公開版 `2815c625` の匿名取得から照合し8テストに合格。

[物品列挙の追加試験](../reproduce/cases/location/inventory/PLAN.md)では18:01時点でGemmaの29件中9件が上限4,096トークンに達した。停止した9件の末尾には同じ語や句の繰り返しがある。無効な記録も分母に入れ、入力を変更せずに進めている。

### 2026年12月22日 18:08 JST　短い品名を求める追加試験

[先行試験](../reproduce/cases/location/inventory/PLAN.md)は最初の30件中、上限到達が9件、正常終了が21件。9件とも最初の品名が終わらないまま4,096トークンとなった。[既存の反復検査](016/scope_grid/prefix/PLAN.md)はこの9件で371〜468文字目に反応し、正常21件では反応なし。処理中の断面であり、件数や検出率は確定していない。

[物品名を1〜3語にする試験](../reproduce/cases/location/inventory/brief/PLAN.md)を実行前に登録。物品数の上限24件に固定し、実写16枚と合成8枚の全てをGemma・Qwenで新たに列挙する。旧条件の成功例を失う場合も残す。入力と通し実行の模擬試験2件、反復検出3件、公開処理13件が通った。入れ子の[先頭4枚の物品候補](016/scope_grid/proposals/README.md)は匿名取得 `51aff0c3` で再集計と8テストを確認した。

### 2026年12月22日 19:37 JST　全景24枚の列挙と合成を完了

[96要求と312グラフ](../reproduce/cases/location/inventory/RESULTS.md)。19:32までに完走し、保存済み応答の再計算も一致。Gemma 36/48件、Qwen 48/48件が正常。上限到達の12件は全て最初の品名で反復し主規則で検出、正常84件には信号なし。上限24の3モデル併用で実写の物品と相手が両方提示できるのはDINO単独6→7/16問。位置規則での直接関係は4→3問だが、[選んだ枠の直接照合](../reproduce/cases/location/inventory/overlap.tsv)では4→6問になった。合成は1/8問にとどまる。写真ごとの候補・参照・選択が残る[追加ZIP](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-inventory-20261222)は305ファイル分。

19:33に[候補からの関係判定](../reproduce/cases/location/inventory/links/PLAN.md)を開始。位置規則312件、モデル判定624件の計936件。対象候補なし236件。モデルへの固有入力は184件で、前回の38件を除く146件をGemmaとQwenで73件ずつ新たに推論。入れ子本実験のGPUはGemma 5枚目の物品を列挙中。

### 2026年12月22日 19:52 JST　入れ子のGemmaで5枚目までの照会語を確定

19:51:58に[先頭5枚のGemma](016/scope_grid/proposals/README.md)が確定。2段で中身の位置が12/15、種類も一致1/15、親までそろうものは0。5枚目は3/4件で位置が合うが、種類まで合うものはない。DINO照会語95語の中に中身の種類に対応する語はなく、全5枚で最初の照会19,422件を予定。6枚目に移行。GPUモデルの起動はここまで1回。

[24枚の検出候補の公開版](../reproduce/cases/location/inventory/README.md)を19:38に公開、匿名取得した `982e35e9`（パック12.95 MiB）で画像・試行の全329ファイルをオフライン照合し、312グラフ、96反復検査、回答枠の再集計と12テストに合格。短い品名を求める追試の48入力も同じ版から確認した。CPUの候補別の関係判定はGemma 73件が終了、Qwenに切り替わった。

### 2026年12月22日 20:36 JST　物品候補を増やした後の関係判定936件を再照合

[実写16枚・合成8枚の条件別結果](../reproduce/cases/location/inventory/links/RESULTS.md)。新規146要求中130件が有効。関係か相手の片方だけを保留15件、自己参照1件。上限24のDINOから3者への主比較で、実写はQwenの判定が5→4/16、Gemma 3→2/16。直接照合した場合は5→5、3→3。[DINO＋QwenをQwenで判定](../reproduce/cases/location/inventory/links/trials.tsv)では実写6/16、合成1/8。7問に必要な両端を提示できたが、右隣の本1問が合わなかった。匿名でも照合できるよう[選択時の応答](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-pool-20261222)を公開資料に追加。比較表の方式・写真IDを表す `key` 項目を全936件、予定と照合した。20:33から[座標の桁数](../reproduce/cases/location/linked/rounding/PLAN.md)の再推論を実施。入れ子はGemmaの6枚目。

### 2026年12月22日 20:54 JST　公開した推論記録78 ZIPの照合

[13種類の候補から選んだ回答](../reproduce/cases/location/inventory/links/RESULTS.md)を20:37:09に公開。匿名で取得した `e6837757` のパック12.96 MiB、4 ZIPで1,222ファイルを復元し、オフライン検査、判定936件、選んだ枠の照合936件、3テストに合格。

[公開記録](../reproduce/ARCHIVES.md)はこの時点で14リリース、78 ZIP、13,708,548,239バイト。公開URLから匿名でダウンロードした全ZIPのサイズとSHA-256が目録に一致。ローカルの配布原本も全件照合した。展開目録の延べ1,109,329件のうち、重複する2,905件は公開元の違う同一パスに同じサイズとSHA-256を持つ。個別パスは1,106,424件。これは配布記録の検証で、全工程をモデルで再実行したことを意味しない。

追試用の一時コピーに限り、配布原本または元ファイルとの照合後、取得ZIP91件、メディア・モデル等380件、公開済みの切り出しの展開分39,725件を整理し、作業用クローン3つは疎な取得に戻した。実行中の試行、配布原本、元の作業環境の重みと応答は保持。20:54の空きは36.65 GiB。[実写開発の容量試算](016/resources_check/README.md)は予備20 GiBと別に低密度15.45 GiB、中密度32.63 GiB、高密度131.60 GiB。入れ子の残る処理など見積もり外の作業もあり、実写工程前に再確認する。

### 2026年12月22日 21:23 JST　入れ子6枚の物品・照会語確定、DINOへ

21:22:22に[Gemmaの候補生成](016/scope_grid/proposals/README.md)を終え、355/1,854工程が完了。21:22:23に `scope-grid-G-t1-d2-b20-v1` のDINOへ進んだ。Gemma単体は6枚の中身20件で、深さ0→1→2段の位置6→10→15件、種類まで0→0→1件、親もそろうもの0件。区画62要求に打ち切り8、物品964に打ち切り394、照会語142に不正6を含む。2段の初回DINO照会30,382件。照会語による中身の種類一致の上限は5件、実際の検出はまだ集計していない。先頭5枚までの公開資料は `7a51dc42` から匿名取得で照合した。

### 2026年12月22日 21:47 JST　公開動画11本の復元と録画の選び方

本実験は355/1,854工程完了。入れ子の66/72条件を採点済み。Gemmaの語を使うDINOは21:47:14までに4,148件が正常終了し、モデル準備記録は1回。座標の試験はCPUで177/190。どちらも実行中。

[別の録画からの候補を除く比較](../reproduce/cases/probes/RESULTS.md)に関する[計画](../reproduce/cases/probes/PLAN.md)を `327f280f` で固定。11本、毎秒の3,089枚、同じ36問の2表現・6種の検索文で5通りの提示方法を照合。Qwenの特徴記述で、原文の指定時刻前後1秒・上位3枚は元6/36、指定動画だけ9、1位の動画だけ4。一つのAI指定時刻との比較。正しい動画のIDを先に渡した場合を自動選択の成績にしない。

[追試手順](../reproduce/cases/probes/README.md)。匿名取得した `e2b73a9e` のWindows既定の改行変換で、動画11本・36枚の復元後、一覧HTMLの改行71か所が異なった。対象ファイルのLFを `00fb79f6` で指定。新たに取得した同版（Gitパック9.54 MiB、core.autocrlf=true）で、配布元から取得した11本634,857,105バイトとGitHubから取得した2つのZIPを照合し再利用。全86,237コマの時刻順、36枚分の再抽出、19,843ファイル分のオフライン照合、保存ベクトル等での2,448順位列の再集計を確認した。

### 2026年12月22日 21:58 JST　座標の桁数と収納先、過去と同じ入力を再実行

[座標の比較](../reproduce/cases/location/linked/rounding/RESULTS.md)の新規190要求が終了。5桁で過去の要求76件全ての生成本文を再現した。3桁ではCPUのDINO検出でQwenが実写3→5問、Gemmaが3→4問、GPU検出で5→5問、3→4問。2桁では両者がp19を外す。合成は全て1/8。3桁で入力が同じになる16組を除くと2系列の選択一致は同じ22組で16→18。集計表は最初に保存JSONのキー順で書いたため列順に差があり、採点時の列順で再作成。288行の各列の値と元の表ハッシュを照合した。実験の生応答は変更していない。

21:55から、[品名1〜3語の追記](../reproduce/cases/location/inventory/brief/PLAN.md)でCPU 48要求を開始。GPUではGemmaの照会語によるDINOを継続。21:58:12までに6,068件正常終了、起動1回。

公開した動画検索の `6fde075c` から軽量な手順を匿名で検証した。Pythonの標準ライブラリとZIP 40.9 MiBで2,160行と集計60行が一致。追加の素材を使う手順でも2,448順位列、毎秒3,089枚の画素・時刻と縮小画像の照合表、2つのHTMLが元のハッシュと一致した。

### 2026年12月22日 22:08 JST　入れ子の区画の切り出しと物品の再分割を分離

[区画を固定した72通り](016/scope_grid/proposals/regions/README.md)を既存の1,285要求から検算。Qwen単体は5領域から全領域へ広げて親まで候補がそろった中身1→4/20。全領域で物品の再分割0→2段は4→4件。Gemma単体は全領域で7→15/20件の位置、0→1件の種類、親まで0件。物品列挙の打ち切り394件に計28,622秒、列挙時間の90.7%。反復規則は打ち切り338件と正常4件に反応した。稼働中の試行には早期停止を適用していない。6テストと12組の元の候補の完全一致を確認。DINO側は2枚目を処理中。

### 2026-12-22 22時台 JST　反復ペナルティの比較を登録

[新たな96件の計画](../reproduce/cases/location/inventory/penalty/PLAN.md)は、先行する2条件の96件を再使用し、反復ペナルティだけを1.1にした場合と、品名に関する追記との併用を同じ24枚で直接比べる。CPUで各モデル1回の起動にまとめ、本線のGPUで実行中の要求は変えない。入力差分、順序の均衡、誤った組合せの拒否、代替応答からの再開と集計の4テスト、配布処理の14テストに合格。新しいペナルティでの推論前に計画・コード・設計のハッシュを記録した。

### 2026-12-22 22:46 JST　Gemmaの区画と語を使ったDINO検出の先頭3枚

[関係判定の前](016/scope_grid/proposals/README.md)でGemma単体は中身の位置と種類が1/10件、親まで0件。DINO併用は2/10件、親まで2件。2段の12,488件の照会にエラーはなく、[共通語と先頭16語に絞る再集計](016/scope_grid/proposals/BUDGET.md)では2,393件で上記2件を保持した。対象は同じ合成配置の先頭3枚。残りも条件を変えず継続。

### 2026-12-22 23:32 JST　短い品名指示の48要求を完了

[結果](../reproduce/cases/location/inventory/brief/RESULTS.md)と[公開した記録](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-brief-20261222)。品名を1〜3語にする指示を追加したところ、Gemmaの打ち切りは24枚中4→8枚、Qwenの生成量は22,926→15,452トークン。実写で物品と相手の両方を提示できた写真は、Gemmaが2→0枚、Qwenが1→0枚。DINOとQwenを組み合わせると7枚を保った。 指示の追加で回復した合成1枚は直接の相手だけ正解した。DINOを含む7通り、168行で比較。公開版の画像と台帳で正常40件、打ち切り8件を再集計できる。

### 2026-12-22 23:40 JST　検出候補が関係判定に一緒に入るかの確認

[Qwenの照会語と初回入力の比較](016/scope_grid/proposals/selection/README.md)。語を全て残しても、共通語と先頭16語だけにしても、元の構成で位置・種類の合った物品と親を一緒に提示できたのは0/20件。後者で投票による補助を加えると、6枚目の缶とボトルの2件が同じ親箱を選べる。先行3組の全語で180通りの並べ方と中身600行を照合した。新たな関係推論をしていない。

### 2026-12-23 00:49 JST　DINO照会30,382件が終了、Gemma関係判定工程へ

初期タイルあり・2段・0.20の6枚。DINOの照会は全件正常。モデルの読み込みは1回で1.91秒。区画と品名の上流に残った未完は別に記録した。[候補の比較](016/scope_grid/proposals/README.md)で中身の種類と位置の一致はGemma単体1/20件、DINO併用5/20件。併用は5件とも親も候補にあるが、[実行時と同じ初回の組み方](016/scope_grid/proposals/selection/README.md)では物品と固定した親の両方を選べるのは0件。[語を減らすと6枚目の缶の一つが消えた例](016/scope_grid/proposals/BUDGET.md)も検算した。

キューは356/1,854工程終了。続く `verify` は画像から関係を生成する本実験。元の候補から算出した初回は11,412要求と再確認192要求。追加の細分割は別。0.20の関係判定と採点、0.30への再構成・関係判定と採点が済むまで、入れ子収納の成績は66/72条件のまま。

### 2026-12-23 01:10 JST　Gemmaの関係判定、準備と起動を分けて計測

`scope-grid-G-t1-d2-b20-v1` の関係判定コマンドが00:49:02に起動。既存の31,580記録・125,207出力参照の照合などを含む段階開始までが1,236.3秒、Gemmaのサーバー起動から受付までが11.19秒。01:09:50に最初の判定が始まり01:10:03に正常な応答を記録。準備中にGPU 0%を観測したが、その間の連続した計測はない。実行コード、当初のモデル設定と作業キューは変更していない。

[進捗表示](live.py)で起動からの準備と受付、現在の工程と前工程の応答を分けた。[25テスト](test_live.py)に合格。実装と実測の範囲は[資源の記録](016/resources_check/README.md)に記載した。

### 2026-12-23 02:11 JST　反復ペナルティを変えた96件の推論が完了

[4条件の比較](../reproduce/cases/location/inventory/penalty/RESULTS.md)と[応答](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-penalty-20261223)。Gemmaは元の指示で反復ペナルティを1.0から1.1にすると、生成の完了が20/24枚から24/24枚に増えた。実写で位置の合う物体は35→40件、種類も合う物体は21→5件、対象と相手を両方提示できる写真は2→0枚。Qwenで両方を提示できた実写は1→2枚だった。 新規88件正常・8件打ち切り。元の応答を含む192件、物品検出の組合せごとの672行、媒体別の56行を再照合した。稼働中のGPU試験の設定には反映していない。

### 2026-12-23 02時台 JST　ラベルを読み替えた前後と公開記録の総点検

[既存の物体検出から名前だけを読み替えた分析](../reproduce/cases/location/inventory/names/README.md)。元の指示で実写のGemmaの反復ペナルティを1.0から1.1にすると、辞書の完全一致で21→5件、品名の先頭部から種類を抽出すると29→26件。1.1では85件の名称を変え、21件の位置と種類が対応した。直接の回答は1.0の2問に対し1.1は1問。Qwenは缶12個の入る同じ容器の名称を直した効果を分けた。実写は開発用の仮注釈で、正規化は診断用。

[反復ペナルティの追試](../reproduce/cases/location/inventory/penalty/README.md)は公開タグを認証なしで取得し、797ファイルを復元・再照合。4条件192件、672行の結果と56行の集計を再現した。[配布一覧](../reproduce/ARCHIVES.md)は17リリースの81 ZIPで、計13,711,922,104バイト。匿名で取得した各ZIPの照合記録と保存用ファイルをSHA-256で確認し、全索引の1,110,385項目を比較。重複2,905件は名前・サイズ・ハッシュが同一。固有の展開先は1,107,480件、合計35,714,939,790バイト。全展開先を1台の新環境に同時に復元したものではない。

### 2026-12-23 02時台 JST　同じ主対象を全景と局所で判定した結果

[Qwenの初回判定2,753組](016/scope_grid/views/README.md)。全景から局所に変えると、形式検査の通過は2,498→2,596組。節点を一つ以上返したのは2,311→1,860組、辺は2,263→1,817組。形式を通った空回答は187→736組。入れ子配置の同じ6枚で、再分割後の最終評価と分けた。5,506件の応答、6枚のPNGと全組の照合表を追加した。

### 2026-12-23 02:44 JST　Gemmaの2段目・しきい値0.20の関係判定が1枚目を終了

[同一の主対象を渡した全景と局所](016/scope_grid/views/README.md)。R5の1枚目で形式通過は64→118/151組、辺ありは63→115組。局所でも空の品名27組、ID重複4組、両方2組で、どちらのグラフも未完成。R1と合わせて初回344/11,412組、モデル起動1回で2枚目に進んだ。Qwenは公開コミット `c6a79524` を認証なしで別途取得し、テスト6件と全5,506応答の送信用JSON・入力・出力・表を確認した。

### 2026-12-23 15:06 JST　Gemmaの関係判定が入れ子の2枚目を終了

[2枚目の初回判定](016/scope_grid/views/G-r22_00000001-counts.tsv)は1,555組、局所だけ形式通過478、全景だけ56。1〜2枚目でDINO併用1,706組、両方で通過993、局所だけ544、全景だけ68、どちらも通らない組は101。両方の合計3,412件の送信内容と応答を再照合した。2枚目も両方で未完成。1枚目の公開版（`10971e4e`）は別に取得し302件一致。単体も含めた計3,494/11,412組の初回判定を終え、3枚目に入った。GPU使用率は関係判定で平均89.2%、サーバー起動は1回。

### 2026-12-23 15:11 JST　長い画像でも初回判定の残り時間を参照

Gemmaの2枚目でR5の初回が3,110件続き、従来の末尾4 MiBでは15:09頃にR1全景10件・局所0件しか参照できなかった。[進捗表示](live.py)は行を壊さず1 MiBずつ最大16 MiBまでさかのぼる。採用条件と上限の100件は方式ごとに維持。表示用の変更だけで、実行中のキュー、画像、モデル、採点は変更していない。実台帳の110通りの読み取りを照合し、テスト27件を通過。15:10:48の初回3,505/11,412組で、残りの初回のみの見積もりは約30時間14分。[入力の公開記録](016/scope_grid/views/README.md)の `b3dc0c65` を別に取得して2枚までの全3,412件を検算した。

### 2026-12-23 19:01 JST　Gemmaの関係判定が入れ子の3枚目を終了

[3枚目の初回判定](016/scope_grid/views/G-r22_00000002-counts.tsv)は555組、局所だけ形式通過342、全景だけ21。3枚のDINO併用で2,261組、全景・局所とも通過1,077組、局所だけ886組、全景だけ89組、両方とも通らず209組。初回の合計4,522件を照合。単体を合わせた初回判定は4,624/11,412組。先に処理した12グラフは全て未完成。GPU平均89.0%、起動1回。

### 2026-12-24 01:16 JST　Gemmaの関係判定が入れ子の4枚目を終了

[4枚目の初回判定](016/scope_grid/views/G-r22_00000003-counts.tsv)は821組、局所だけ形式通過325、全景だけ24。4枚、計3,082組で両方が形式を通過したもの1,501、局所だけ1,211、全景だけ113、どちらも通らなかった組は257。6,164件の送信内容・応答を検算した。単体を含む初回判定は6,284/11,412組で5枚目に入った。GPU平均89.1%、起動1回。3枚までの公開結果は `735bed12` を別に取得し、4,522件一致。

### 2026-12-24 05:14 JST　Gemmaの関係判定が入れ子の5枚目を終了

[5枚目の初回判定](016/scope_grid/views/G-r22_00000004-counts.tsv)は508組、局所だけ形式通過310、全景だけ19。この5枚のDINO併用3,590組は全景1,724組、局所3,113組が通過。7,180件を照合した。単体を合わせた初回判定は7,332/11,412組、再確認170件。単体の5枚目の局所再確認で要求1件（8,416トークン）が8,192の枠を超過しHTTP 400となった。初回判定とは別集計で試行を残した。GPU平均89.1%、サーバー起動1回。4枚目までの公開記録は別に取得し、6,164件を照合した。

### 2026-12-24 05時台 JST　単体の再確認で入力が上限を超えた事例を固定

[Gemma単体の再確認](016/scope_grid/rejections/README.md)。5枚目で入力8,416トークン、上限8,192、生成を始める前にHTTP 400。画像、要求、応答、後段の未完成理由を保存した。この局所再確認は16要求中正常14、形式不正1、上限超過1。候補と前回の品名をそれぞれ先頭96文字までとするかどうかの2×2条件をCPU用に固定した。元の登録条件と推論は維持。

### 2026-12-24 05:39 JST　入力拒否をCPUで再現し、既存の77件を再検算

公開版 `27b0c05a` を匿名取得し、GemmaをCPUで1回起動して[4条件の応答](016/scope_grid/rejections/README.md)を取得した。元の拒否はHTTP本文まで一致。前回の品名だけ先頭96文字にすると入力7,290・生成902で打ち切り、候補だけで3,455・733、両方で2,329・733。後者2条件は同じ9節点・3辺で、1つの主対象に3親を置く矛盾は残った。元の採点には不採用。

本来の採点はHTTPエラーに対応済み。生成文が必ずあるという前提を追加分析から外し、拒否を正常な空回答として扱わない。対象の局所再確認16件で、結合結果の未完成理由が再現された。以前の22実行に対して反復検査22、グラフの部分利用22、空名の補完11、集約18、同じ入力の検査4、計77件が一致。元の記録を上書きせず変更前のコミットと新旧のコードを対応させた。

### 2026-12-24 05:40 JST　Gemma単体の再確認を終了、12実行の入力と打ち切りを照合

[単体の初回と再確認を比較](016/scope_grid/rejections/REVIEWS.md)。現在の単体は初回192組のうち127組、再確認では同じ192組のうち172組が形式を通過。別に初回の分割26件、再確認の分割22件を終えた。12グラフ全てに前段を含む未完成理由あり。現在は6枚目でR5の2,020組を全景と局所で処理中。

元帳からQwenの402組、Gemmaの514組を照合。Qwenの打ち切り13件は生成4,096トークンに到達、Gemmaの打ち切り22件は入力と出力の合計8,192に到達。拒否1件と合わせて18組。全て96文字を超える候補名がある組だった。CPU試験4件は公開版 `1794ebb1` から再照合し、テスト8件に合格。

### 2026-12-24 21:16 JST　Gemmaの関係判定が入れ子の6枚目を終了

[6枚目の初回判定](016/scope_grid/views/G-r22_00000005-counts.tsv)は2,020組、局所だけ形式通過750、全景だけ31。Gemma単体とDINO併用で、初回11,412組（形式通過8,097、不正3,304、打ち切り11）、追加分割30件、再確認214件を完了。Gemma併用の6枚は全景・局所それぞれ5,610組。形式通過は2,931→5,039組、1本以上の辺ありは2,774→4,741組。24グラフ全てに未完成理由が残った。21:16:48 JSTから採点を開始。GPUは関係判定の段階で平均89.3%、Gemmaの起動1回。

### 2026-12-24 21:37 JST　入れ子収納の70条件を採点し、残る2条件の関係判定を開始

[Gemmaの初期タイルあり・2段](016/scope_grid/RESULTS.md)は21:35に0.20の採点終了。全体で420/432グラフの再採点が一致し、完成は44、位置・種類・向きが一致した直接関係は0本。0.30では0.20の検出結果30,382件を再利用し、21:37からDINO併用の全景・局所で初回6,844組の関係判定を開始。0.20の生応答とログの公開準備は別に進めている。

### 2026-12-24 21:49 JST　入れ子収納の処理43,296件を照合

[しきい値0.20の4条件](016/scope_grid/OBJECT_RESULTS.md)で、DINO併用は物品20件のうち位置と種類の一致が候補で5、途中出力で全景4・局所5。途中でも正しい親への辺は0。[重複IDの整理](016/scope_grid/response_check/RESULTS.md)と[24,919個の空欄の補完](016/scope_grid/response_check/empty/RESULTS.md)で正しい直接関係は増えなかった。記録済みの採点に変更はない。

[公開する3 ZIPと検算手順](../reproduce/releases/evidence-g12-20-20261224.md)には入力・生応答・検出配列、終了済みのログと失敗を含めた。新しい `016-objects` を使い、手元でQwenの最小例36グラフの通常採点と物体照合が一致。Gemma側の[11実行の重複検査](016/scope_grid/repeated_inputs/RESULTS.md)で、設定と入力が同じ22,586件の出力は全て一致した。既に共用した検出値は重複時間に加えていない。

### 2026-12-24 22:45 JST　GitHubから物体ごとの対応を再現

[公開タグ](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-g12-20-20261224)の新規軽量クローンで、初版の画像・設定と今回の追加記録を合わせた6 ZIPを匿名で取得した。166,971ファイルをオフラインで再確認し、`016-objects` で43,296件の処理、24グラフ、4条件の物体照合が公開記録と一致。反復検知、重複ID、空欄の3検査も一致。24グラフは全て未完成のまま、追試の不一致は0件。Gitのパックは基本8.25 MiB、処理記録を含め42.64 MiB、物体照合まで含め53.70 MiB。

全18リリース、84 ZIP、15,002,156,291バイトの匿名取得時のハッシュと配布原本を照合した。別の一時環境に取得したモデル5ファイルは実験用原本とSHA-256が一致したため、追試用の共有コピー53パスを整理して約9.30 GiBを確保。実験本体の原本、配布原本、実行中の処理は維持。

[中身に限った単体とDINO併用の比較](../reproduce/CONTENTS.md)を追加。今回の70条件では延べ1,400件。しきい値0.20は6設定すべての同じ観測を対応付け、全景と局所が共用する候補を1回だけ数えた。0.30はGemmaの最後の2条件がまだ実行中。

### 2026-12-24 22:51 JST　ZIPを取り直さない再集計と生応答を使う検算

[物品ごとの比較](../reproduce/CONTENTS.md)は `4c01b429` の匿名クローンでGitパック8.40 MiB。Python 3.12で外部ライブラリを読み込まずに7検査を通過。1,400件の対応、単体と併用の差を再集計した。通常の採点で420グラフを再確認。

原本を使う検査は別に実行した。`evidence-g12-20-20261224` の新規クローンで今回の生応答と、これまで匿名取得した公開版からハッシュを再確認したファイルを利用。[初回と再確認916組](016/scope_grid/rejections/REVIEWS.md)を `--sources` で照合した。Gemmaの先頭11実行で不正応答と空欄の集計204グラフ、同じ入力と出力の再検算77,011件、再計算22,586件も一致した。

### 2026-12-25 00:27 JST　初期タイルありの6枚でDINOのしきい値を比較

[0.20と0.30の物品別の得失](016/scope_grid/proposals/threshold/README.md)を、関係判定に渡す直前に確定した候補から計算した。各モデルの0〜2段で6枚、12実行分。完了した11実行で画像別の初回の組数を処理記録と照合。最後の1実行は6,844組のうち721組が終了、関係の最終結果は未確定。Gemmaの2段で初回の組数は0.20から39.0%減り、6枚目の缶 `s0` は位置が合う候補だけ残った。Qwenは各段で位置と種類が合う中身は変わらなかった。

公開版を展開した追試用の2クローンに限り、終了した23実行の一時コピー527,942ファイルをZIPの索引とSHA-256で照合して整理した。原本、GitHubの配布物、再集計の控えと実行中の記録を保持。00:20の空き容量は41.1 GiB。実写の計算見積もりは[容量の試算](016/resources_check/README.md)を参照。現在のキューを重複起動せず、`experiments/development-01.txt` の工程に沿って進める。

### 2026-12-25 15:14 JST　静止画の出力順とDINOを公開記録から再採点

[主語と目的語の出力順](../reproduce/order/README.md)の変更を調べた開発40枚の34通り、計1,360件を検算した。GitHubから認証なしで取得した `4ddd731c` で、指定した正例の回収と逆向き、失敗、初回と採用時の比較、関係群ごとの区間も一致。実試行は両段階の重複1,667件を除いて11,574件。DINOを補完した効果は、主語先で単体と比べてQwenが16→18/40、Gemmaが11→19/40。

`78ea850b` の別クローンではGitパック10.03 MiBで追加の公開正例を再検算した。Open Imagesの配布元から取り直したCSV 4件でも正例88行と明示的な不在7組が一致。重複に近い注釈をまとめた72件では主語先でQwenが23→27、Gemmaが19→30。40枚を再利用した探索的な比較。

元の予測のうち公開ZIP `dev40-v1-records` だけで全1,760件・27,309要求の事前登録を再生成した。別途、元の3 ZIPを取得し、手元で作った34通りの仮の配布物から生応答11,574件、復元した送信内容11,574件と切り出し10,776件を照合。1,360件のグラフ、試行索引、追加注釈による画像別の照合、値の並びが一致した。公開済みの予測からの検算と区別し、生応答の完成版は後続10通りと同じ実験台帳が閉じてから作成する。

### 2026-12-25 23:46 JST　入れ子収納の24実行が終了

最後の[Gemma・初期タイルあり・再分割2段・0.30](016/scope_grid/reports/scope-grid-G-t1-d2-b30-v1/receipt.json)は、関係判定6,846件を含む全6,882工程。25時間39分の測定中、GPU使用率の平均は89.1%（18,120回）、モデルの受付までの待ち時間は1回、約6.16秒。全12グラフが未完成。23:29 JSTに実行別の検算が終わり、全実行をまとめて元の記録から再採点する工程に進んだ。

[全72条件の集計](016/scope_grid/RESULTS.md)、[12組の計画台帳](016/coverage_plan/reports/progress-06/12/REPORT.md)、[しきい値別の実測時間](../reproduce/THRESHOLD.md)を用意した。個別採点からGitの予測432件と中身1,440件を照合。最後の比較は必要な物体別の照合表ができる前に起動して読み込みに失敗したため、完了を確認して再実行した。GPU推論のやり直しはない。

### 2026-12-26 00:00 JST　入れ子収納の公開版を別クローンで確認

タグ [evidence-g12-30-20261225](../reproduce/releases/evidence-g12-30-20261225.md)を匿名取得し、関係判定49,354件の時間、処理数と中身の単体・併用比較を再集計した。テスト12件が成功。直接の関係の母数は画像ごとに7〜14件で、6枚合計66件。タグ内で平均11件を各画像の件数のように書いた箇所を `cf981e5e` と配布ページで訂正した。計算結果とZIPは変更していない。

[入力を組み直す検算](../reproduce/PARENT_OPTIONS.md)の `02229818` は追加ZIPなし、軽量クローンのGitパック19.26 MiB。5,760件の組み方と80行の集計、試験7件が一致した。主比較で物品と親を同じ入力で選べる場合は、設定の重複を除くとQwenで3/20件、Gemmaで5/20件。

### 2026-12-26 00:17 JST　出力順の再推論の準備と入力の照合

[物品と親が両方残った9件](../reproduce/DIRECT_EDGES.md)を `1d5fde98` の新しいクローンで照合。Gitパック12.50 MiB、追加ZIPなし。最終グラフの物品を主語にした辺は9件ともなかった。候補と同じ物品・親IDが再確認で使える8件は同一要求を整理すると4種類。合成画像2枚で同じP7ボトルが移動した前後だった。

[静止画の出力順を別試行として再実行する準備](../reproduce/order/REPEAT.md)を `5cf91400` の匿名クローンと公開版の開発40枚の3 ZIPで検査。全1,760件、27,309要求の登録を復元し、16群から各1件、続いて全ての利用可能な27,308要求を組み直した。元の説明が打ち切られた1件は再現対象の台帳に残した。手元に取得済みのモデルと実行環境の46ファイルを一時的に同じ場所から参照し、登録時のハッシュも一致した。GPUの再推論はしていない。

[Gemmaの品名の反復試験](../reproduce/FIRST_RETRY.md)は、元の6応答、実験計画、先頭1枚を別のフォルダーへ復元するための仮ZIPを作成。公開したコード `f0ee7caa` と組み合わせて、元の6応答と比較する18要求の登録を確認した。PyAV 19.1.0とGPU用PyTorch 2.6.0+cu124の両方を使う環境で照合が通った。途中で採点用環境にPyAVがなく、またCPU版PyTorchを先に読み込んだ試行では版の不一致を検出した。実際のキューの設定とモデルには相違がなかった。

### 2026-12-26 13:03 JST　静止画44通りと公開動画の採点を完了

- [実験015の出力順](../reproduce/order/README.md)は44通り、1,760件が揃った。実試行25,176件の他に共用2,132件と前段の欠測1件。後半10通りの応答から採点を再確認し、[9種の候補、QwenとGemmaの比較](../reproduce/order/PAIRED.md)を追加した。公開の `0d1b92bd` を別の軽量クローンに取得し、全1,760件、303比較、154交互作用と22テストを照合。配布用に[実際の応答とサーバーログ](../reproduce/releases/evidence-field-order-20261226.md)も取り分けた。
- [入れ子収納の全72条件](016/scope_grid/reports/REPORT.md)は保存した432グラフに対する1,224対の集計と3表を照合。前回の公開タグ `evidence-g12-30-20261225` から7 ZIPを取得したフォルダーで、Gemmaの最後の12グラフは6,882件の処理、物体対応、途切れた応答、品名が空の場合も再確認した。前回までの全87 ZIPの取得記録とハッシュが一致した。
- [品名の反復試験](016/frame_stage/first_retry/RESULTS.md)は元の6件と追加18件を集計。[動画の出し入れ](016/perception_eval/individual/RESULTS.md)は6方式×204区間、[別の25動画の検出と最終目撃](016/perception_valid/RESULTS.md)は検出7,040件と3,840出力を完了。05:48 JSTに選定方法と物品の組を混同した確認処理で停止。選定記録と注釈のハッシュを確認し、回帰試験8件を追加。12:36に終了済み395工程を飛ばして採点を再開。開発側の既存17表が一致し、検証側の23表も再計算で一致した。
- 12:49に公開実写38枚の単語別検出1,900件と、4条件に変換した152件の計2,052件が完了。13:02に箱の動画8コマの初回処理が終了（104件のうち正常89、上限9、不正出力6。併用64件は後続）。399/1,854工程が終了し、合成収納の併用判定に移った。実行中は `experiments/live.py` と `.local/scenegraph-jobs/development-01/events.jsonl` を照合し、同じキューの二重起動を避ける。停止時は原因とスクリプトの変更範囲を確認後に `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt` で続ける。

### 2026-12-26 13:26 JST　動画の検算と実写36枚の処理

- 13:19に合成収納288枚の検出1,440件と派生1,152件が全て正常終了し、401/1,854工程が終了。続く `scene-v1` は[実写動画11本の36枚](016/independent_media/scene_probe/README.md)。QwenとGemmaで物品、関係、説明を求める。後続には、別の54枚とDINO候補の再判定もある。入力や条件別に処理量が異なるため工程数の割合を経過時間の割合とはみなさない。
- 静止画の[出力順の公開版](../reproduce/order/README.md)までの94 ZIPについて、公開先から取得したハッシュと台帳を照合した。個別の再計算と全ZIPの照合を区別する。
- [動画の再採点](../reproduce/PERCEPTION.md)をGitHubから資格情報なしで取得。最初は開発側の検査が元動画を必要として停止した。時刻表からフレームと注釈の誤差を再計算する処理を追加し、`50101e3e` で再検証した。重みも元動画もないPython 3.12環境で、出し入れ6条件の18比較、開発側17表、検証側23表が一致。選定と破損入力に関する試験は8件と4件が通過した。
- [今回の配布分](../reproduce/releases/evidence-perception-20261226.md)の8 ZIPの全保存内容とハッシュを確認した。公開用検査で候補になった78箇所は実行キー58件と検出器設定ファイルのSHA-256が20件で、実ファイルと実行時点のスクリプトから別途計算して一致した。

### 2026-12-26 13:55 JST　単体の出力と再生試験

- [条件の掛け合わせと処理量の見積もり](../reproduce/inventory/WORKLOAD.md)を `466ef8b5` から検算。入れ子収納432件は全件が採点済みで、完成は44件。完了した工程数の割合は時間の進捗を表さない。
- [実写36枚と箱8枚の単体出力](../reproduce/inventory/recognition/README.md)は、全176件で入力画像から送信内容を組み直し、ハッシュが一致。公開版 `e388b395` で生応答から検査し、テスト7件と3件、空の結果を含む内訳を確認。36枚のうち有効なグラフに物体があるのはQwen 4枚、Gemma 16枚、重なり1枚。これは正答数ではない。
- [動画の公開版](../reproduce/releases/evidence-perception-20261226.md)のタグ `ae9acb5a` から資格情報なしで取得。開発側のJPEG 1,204枚から204枚の一覧画像を復元し、出し入れの生応答1,224件を照合。検証側の検出用JPEG 640枚と7,040配列から3,840出力と2,000順位、23表も一致。固定トークナイザーの取得後にオフラインで再検査した。
- 13:47に `scene-v1` の単体が終了し、402/1,854工程が終了。次は `storage-v1` の頭部44枚・手首10枚。その後 `scene-v1` の併用処理まで完了し `frozen.json` が検証できたら、[同じ計画のCPU検索と採点](016/independent_media/scene_probe/README.md)を実行する。この2本はキューには含まれない。計画のハッシュとテスト11件を再確認した。
- `experiments/live.py` で016の画像処理を方式ごとに表示。処理の終了数と画像ごとの終了数、GPUの測定、モデルの受付までの秒数、処理中のIDを確認できる。現段階の概算はその実行の直近最大20枚分の終端間隔を使う。途中の応答だけの画像、古い起動の応答を混ぜず、後続のモデルや別工程の時間を含めない。表示処理のテスト36件が通過。実験用キューと実行条件に変更なし。

### 2026-12-26 14:00 JST　登録済み実写検索の準備

- 実験001を002で監査し、003〜014は元の検証または集計を再実行した。 `reproduce/early.py` で保存済みの報告と全て一致。 `experiments/plan_check.py` で015の保存記録と、016の入れ子収納の元ファイル374件を照合。人手確認を要する正誤を自動で決める処理は含まない。
- `scene-v1` の併用終了前に[検索の検算コード](../reproduce/scene_search.py)を用意。 `--plan` で36枚・72通りの質問文・231方式を照合し、順位の取り違え、枠、欠けた結果、質問の分母に関する4試験を実行した。出力を保存するのは併用の終了と認識台帳の固定、実際の検索、採点、保存したベクトルからの再現を確認してから。検索の補助試験であり、現在の収納位置を問う独立240問には含めない。

### 2026-12-26 14:15 JST　単体の出力から検出候補の再構築まで

- 実写36枚と家庭用品24枚で、[認識の手順](../reproduce/recognition_chain.py)に従い保存したDINO配列300件から CPU で枠、ラベルと4種の検出出力を作り直した。Qwen と Gemma の説明と直接生成を含む480件の出力に一致。検出スコアの最大差は 5.97×10⁻⁸ 未満。元の応答240件と送信画像・要求を再照合した。実写画像の識別と収納正解の判定は含まない。
- 既存の配布物には単体やDINOの段階で保存した版がある。併用後の台帳を同じパスに展開すると衝突するため、今後の終端記録は `.local/recognition-016/runs` に別に復元する。[作成・検証用コード](../reproduce/recognition_archive.py)を準備。併用の検証と台帳の公開はその完了後に行う。候補なし、前段の失敗、重複抑制、復元先など関連の6ファイル41試験に合格。

### 2026-12-26 14:30 JST　公開済みの実験015と016を検算

- [015の出力順](../reproduce/order/README.md#公開版からの復元結果)を公開版の別クローンで再現。40枚、44通りの登録を再作成し、実行25,176件の保存応答から1,760件を再構築。グラフと採点、試行の対応、統合時の比較まで一致。今回の作業はGPUでの再推論を含まない。
- [016の呼び出し件数](../reproduce/inventory/recognition/README.md)の試算を `68f95b52` で固定。実写36枚は8条件の288件中188件、家庭用品24枚は192件中97件が呼び出し対象となる予測。公開コードと保存した26枚の参照記録から231応答を再照合。TUM・本・棚の20枚では配布済み配列100件から計320件の出力を確認。従来のレンダリング予備6枚は、12月26日の追加分を含む96件をローカルで確認。次の配布物に終端版を加える。

### 2026-12-26 14:56 JST　収納の単体条件が終端、実写36枚の併用に移行

- 14時55分に `storage-v1` の単体条件を終えた。[54枚と家庭用品24枚の直接生成](../reproduce/inventory/recognition/README.md#収納54枚と家庭用品24枚の単体結果)を312応答から照合。収納のDINO配列270件、物品と説明の出力432件を再現。単体の有効な非空グラフは収納でQwen 3/54、Gemma 8/54。43枚はどちらからも物体が得られなかった。家庭用品では各2/24、13/24。併用後の実測は別に記録する。
- 403工程が終了し、次は `scene-v1 verifyQ verifyG`。収納54枚で行う[時刻付きの追加試験](../reproduce/inventory/storage-v1/README.md)は併用を始める前に計画、コマ、条件、評価コードを登録。頭部と手首の画像がそろう範囲を照合した。公開コードを別クローンで確認し、質問時刻の1ナノ秒境界、後からの文字の混入、辺だけを消した対照、欠測・同点等6試験が通った。

### 2026-12-26 15:27 JST　実写36枚のグラフ検索が終端

- 15時21分に実写36枚の併用判定が終了。事前の予測どおり288件中188件で応答、5件が候補なし、95件が前段の欠損だった。応答待ちは予測45.8分に対し実測25.8分。GPUは収納54枚の併用判定に移行した。
- [日本語での検索と対象枠の記録](../reproduce/inventory/scene-v1/README.md)を保存。認識台帳を固定後、CPUで原文とその言い換え各36問を231方式で検索。DINO配列180件と画像ごとの576出力を再構築し、ベクトルから16,632順位列と採点結果を再計算。集計を2回実行して一致。Gemmaの説明だけでコマ上位3枚は23/36、DINO 0.30の履歴とGemmaの説明では19/36、後者で選択した枠も一致したのは6/36。この36問は開発資料と異なる公開映像の補助試験。物体や時刻と収納台帳を突合する独立240問の成績に含めない。

### 2026-12-26 15:33 JST　家庭用品24枚の照合範囲

- 家庭用品の併用判定に入る前に、既存の [可視領域との照合](016/household_eval/README.md) を同じ共通語彙の14方式（直接2・DINO4・併用8）でも一括で比較できるようにした。[同じ採点器を呼ぶ処理](../reproduce/household_masks.py)を追加。予定表にある併用8方式の集計を先に照合し、終端後に14方式の全対応を別フォルダーに残す。既存の元画像、可視・投影マスク240枚、クラス名とライセンスを照合。元画像24枚・可視物品延べ120件・3場面に含まれる物体番号は場面別に計15組。可視外接枠の正解対照で120件、単体Qwenで5件、Gemmaで53件の対応を再現。名前や収納関係の正しさはこの枠の一致数には含めない。
- 実写36枚の[公開版](https://github.com/TakashiSasaki/SceneGraph/tree/042139c9/reproduce/inventory/scene-v1)から16,632順位列の採点と単体・併用の応答を再照合。追加の配布用コピーで検索ベクトルからも順位を再現した。サーバー名・ハッシュ・台帳の取り違えを避けるため、旧配布版と別の復元先を使う。

### 2026-12-26 15:50 JST　収納54枚の認識と15問の検索

- 15時45分に収納の併用432件が終端。応答154件、前段欠損278件の内訳は事前予測どおり、応答時間は予測37.4分に対して実測23.2分。DINO配列270件からの再構築を含め、画像と要求、説明・グラフ864件の対応を確認。DINO候補の確認で物体が入ったコマはQwen 45/54、Gemma 49/54。再現用の別フォルダーからも照合。
- [締切時刻付きの検索](../reproduce/inventory/storage-v1/README.md)で15問×2視点範囲×85方式を完了し、CPUベクトルから全2,550件の順位と170集計、1,431対比を再現。手首を含む場合の最後の直接観測が上位3枚に入る問いは、DINO 0.30の履歴で9/15、DINOからQwenで確認して8/15、Gemmaで9/15。入力が3枚以下の5問を分けた集計を追加。GPUは家庭用品の併用に移行した。

### 2026-12-26 16:12 JST　家庭用品の認識と検索が終了

- 16時05分に家庭用品24枚の確認192件が終端した。応答97、前段欠損95。予想と分岐が一致し、準備10.3秒、応答1,144.07秒だった。物品の可視領域との照合、候補の絞り込み、3録画の横断検索も16時07分までに終了。418番の合成138枚の単体処理へ移った。
- [家庭用品の比較と追試](../reproduce/inventory/household-v1/README.md)。可視物品の位置一致90件のうち、DINOの候補名からQwenとGemmaが変更したのは各1件。両方式とも位置と種類の一致は2件。正解の箱に入っていたかはこの資料からは判定しない。録画を指定しないとき、一般語彙のDINOと単語照合では10品中1品、SigLIPでは8品で上位3件に正しい枠があった。撮影した全コマの最終目撃や注釈のない品は別に扱う。
- [生応答・配列・ベクトルを使う追試](../reproduce/RECOGNITION.md)用に4実行の完了時点を別の復元先に固定。全120枚で画像とリクエストの照合、600配列から1,920件の出力の復元を実施。家庭用品の単体・併用の検索について、保存ベクトルから再計算して各16ファイルと照合した。比較表を再計算し、観測364対比、候補名180行、2,160集計、検索15,120対比の一致を確認した。

### 2026-12-26 16:19 JST　公開版の匿名取得と再計算

- [認識と検索の配布版](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-recognition-20261226)を `aa13cf003496a057d744d91f2fb892bb16236631` に固定。追加した10 ZIP、89,800,919バイトの各ファイルを検算した。公開前の検査で検出した文字列はDINO付属ファイル、前のコマの画像、検索トークン数ファイルのSHA-256と突合した。全22リリース112 ZIPは各版の匿名取得記録・照合値と一致。1,439,900索引の重複2,930件は復元先と内容が同一。
- 新規軽量クローンでGPU、モデル重み、公開動画11本を使わず、追加10 ZIPを匿名取得し6,349件を復元。再度オフラインで検査して、配列600件、説明・グラフの記録1,920件、検索16,632件と2,550件を照合。旧 `016-observations` も取得し、家庭用品の単体・併用で録画内15,120件と3録画横断22,680件、各16ファイル、比較表の一致を確認した。関連7本のテスト計35件が通った。
- 別の公開クローンでも同じタグと10 ZIPを使用。取得済みの実写11本と36枚、従来の収納・合成入力の一致を確認し、4実行の画像込みのリクエストと検索結果を再現。両クローンで追試後のGit管理ファイルに差分なし。この検証には新たなVLM生成を含めない。

### 2026-12-26 16:24 JST　合成8場面の単体比較の対象を固定

- [比較範囲と再計算手順](../reproduce/inventory/render-v1/README.md)。Qwen単体の処理中に既存の画像、240問と各言い換え、時刻と採点器を登録。DINO側の7,680件について、元のコマとグラフを照合し、再構成した順位と質問別採点と全体の集計を保存済みの記録と突合。圧縮したグラフと参照データからも一致した。時刻・対応関係・前段の失敗等のテスト5件が通った。
- 138枚のQwenとGemmaが終わったら予備6枚と合わせ、可視物品、関係、240問の検索を採点する。うち7枚の直接グラフは前に収納24枚の条件で処理済み。追加54視点を検索には混ぜない。

### 2026-12-26 18:42 JST　合成8場面での単体とDINOの比較

- 418番は16時07分37秒から18時38分01秒まで。新規のQwen 269応答に5,254.5秒、Gemma 269応答に3,691.6秒。準備は順に4.14秒、10.28秒。Qwenの出力上限の応答だけで約4,817秒を使った。先行条件で処理済みの直接グラフ各7枚は再利用した。419番の追加54視点を処理中。
- [基本144枚・6方式の結果と検算](../reproduce/inventory/render-v1/README.md)。元のマスク、台本との採点を再実行。物品の位置は可視延べ1,906件のうちQwen単体32件、Gemma単体211件、DINO標準761件、低しきい値1,193件。I4で個別物品の原文120問のうち、対象が1位の件数は同じ順に0、14、11、7。全経路が上位3件にあるのは全6方式で0問。
- 原文240問、同じ質問の言い換え、4段階、6方式の11,520順位を保存グラフから再計算し、質問別採点と合計を照合。観測1,092行と対比5,460行を照合。追加視点と後続の併用を分け、事後に追加した視点を元の検索の証拠に含めない。

### 2026-12-26 19:07 JST　別の撮影位置を含めた確認

- 追加54枚のQwenとGemmaが終端し、倉庫と入れ子の各3配置、初回と最後の計12組を採点した。モデル起動はQwen 5.09秒、Gemma 5.17秒。応答はQwen 998.23秒、Gemma 697.60秒。Qwenは上限終了12件に701.89秒を使った。
- [撮影前後の比較](../reproduce/inventory/render-v1/README.md)。倉庫初回、物品105点のうち位置と種類がそろったものはQwenで4→16、Gemmaで0→0、DINO 0.20で0→1。位置だけなら同じ順に8→45、6→11、32→103。追加54枚でGemma単体の直接グラフは53枚が形式不正で、53枚とも空の品名が含まれていた。
- 合成の基本144枚と追加54枚の配列990件、条件別の記録1,632件を元の依頼と照合。予備6枚は各16件、残り192枚は各8件。138枚と54枚の単体応答計768件について、生応答の復号と時間集計を照合した。基本の11,520件の検索には追加視点を使わない。
- 421番の[反復を減らす設定](../reproduce/inventory/repetition/README.md)を開始。以降の[動画の再検索](../reproduce/inventory/requery/README.md)に使う2本の元動画のうち対象751コマを再復号し、質問別2,942要求の送信内容を固定した。TUMは索引の未取得88コマがある縮小試験で、最終目撃を確定しない。いずれもVLMによる該当試験の新規要求の実行前に登録した。

### 2026-12-26 19:15 JST　合成8場面・追加視点の公開版で再計算

- [タグと配布物](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-render-direct-20261226)は `7f5d71b8545c509cdffe793a3412dae3a40b9dfc`。追加の5 ZIPは129,818,000バイト。公開前の検査で出た8件は、2実行のDINOトークナイザー関連4ファイルのSHA-256に一致した。
- 別の軽量クローンでこのタグを匿名取得し、先行2本を含む7 ZIP、220,613,647バイト、7,931ファイルを復元。オフラインで各ファイルを再検査した。CPUと保存した応答、初回取得したトークナイザーで配列990件、予測1,632件の照合、マスク採点、追加視点24集計、質問別11,520件、1,728集計、10,800対比を再現した。5本のテスト計25件が通り、追試後のGit管理ファイルに差分なし。再生成は行っていない。
- 全23リリース117 ZIPについて、匿名取得時のサイズ・照合値とローカルの公開原本の一致を確認した。展開先の重複2,930件は内容も同じで、重複を除くと1,444,029ファイル。

### 2026-12-26 19:23 JST　反復対策2条件を実写・合成それぞれ6枚で確認

- [比較条件・実測・追試](../reproduce/inventory/repetition/README.md)。TUMと入れ子収納の新規応答は計96件、TUMは正常36、上限6、不正6。入れ子は正常29、上限2、不正17。元の応答と既存の家庭用品3枚を含めた計180件について、画像と依頼の対応、応答の復号、出力と判定、条件ごとの集計を再確認した。
- TUMでQwenの反復ペナルティを変えると説明・直接グラフの上限終了は6件から0件、応答合計は364.6秒から34.0秒に減ったが、物体総数は12件から8件に減った。Gemmaで物体と関係の出た画像は元の4枚から簡潔な指示で5枚、反復ペナルティで1枚だった。
- 入れ子の6枚では、出力上限の件数が減っても6通りとも物体が残らなかった。台帳からの派生条件の再採点と保存応答からのマスク照合を実施。直接生成の比較設定は変えず、423番のEgoVizの8枚に移った。

### 2026-12-26 19:38 JST　EgoVizの単体比較から動画の質問別再検索へ

- [8本から各1コマの直接生成と説明](../reproduce/inventory/recognition/README.md)。32応答と入力が一致。Qwenの直接グラフは6件が正常で空、2件は上限で終了した。Gemmaは4件が正常で計32物体、28関係。形式不正4件では全品名が空だった。併用64条件中、モデルへの要求は34件の見込み。
- [反復対策の公開版](../reproduce/inventory/repetition/README.md)を匿名取得し、180要求の処理・集計と36件のマスク採点を照合。検算後にGit管理ファイルの差分なし。
- 19時32分に424番の箱の再検索を開始。先頭20コマで形式不正が偏ったため、[親の記入と親の枠・関係の食い違いを記録する診断](../reproduce/inventory/requery/README.md)を追加した。過去の試行と現在の実験設定はそのまま保存。

### 2026-12-26 22:11 JST　箱の再検索6方式を完了

- [EgoViz「箱を最後に見た場所」](../reproduce/inventory/requery/README.md)のQwen・Gemma各1,290要求と、両方で使った検出570件、初期2処理を確認。3,152タスクすべてが終了した。形式不正や上限終了があるため、6方式とも回答の状態は `incomplete`。現物を照合した独立の正解はない。
- [候補を返したコマ](../reproduce/inventory/requery/box/windows.tsv)は、全コマの直接質問からDINOの検証を加えた方法でQwen 222→9枚、Gemma 28→3枚。最後の150枚では、同じ内容を送ったI5とI6の[応答本文300組](../reproduce/inventory/requery/box/paired.tsv)が一致した。DINO併用時の不正に含まれる親名の文字列 `unknown` を別途集計し、出力そのものは直さなかった。
- [要求時間](../reproduce/inventory/requery/box/summary.tsv)は採用されたものと棄却されたものを含むVLM全体、共有したDINO、元の回答で採用した試行の和を区別した。22時11分27秒に426番のTUMのI5予備試験へ移った。
- [カタログの抽出例](../catalog/examples.md)を全44問で照合し、[実行記録の版](../catalog/versions.md)で同じ設定に属する複数時点を区別した。[開封実験のZIP](../reproduce/NESTED.md)を匿名で取得し、検出150件と認識480件、検索4,704順位列と同点比較960順位列を照合した。公開24リリース120 ZIPの配布原本が匿名取得の照合値に一致した。

### 2026-12-26 22:36 JST　机の再検索2条件を処理し、段階方式へ移行

- [TUM の机の1問](../reproduce/inventory/requery/desk/RESULTS.md) は準備2件、Qwen と Gemma で各181件、計364件を処理した。両方で候補があった19枚のうち位置の IoU が0.50以上は4枚。親の枠と関係も揃ったのは3枚。両モデルが最後に候補を示した13秒のコマでは物品の枠が重ならない。1件の共通の起点での予備試験で、予定された起点に88枚の欠落があるため双方とも `incomplete`。
- [質問後の再確認](../reproduce/inventory/requery/README.md) の計2,942要求を照合した。2,580要求には同じ内容の再送300組を含み、机の362要求はすべて別の送信内容。映像2本を原寸で復号し、選んだコマの画素、時刻、送信内容を確認した。[反復試験](../reproduce/inventory/repetition/README.md)は15枚に元条件60件と変更条件120件。今回の[配布分](../reproduce/releases/evidence-requery-20261226.md)では生応答と詳細ログ、映像を別に選べる。
- [入れ子と室内の段階試験](../reproduce/STAGES.md) の追試を別の作業ディレクトリで検証。合成の150行・4,791タスクを照合し、室内の対照4条件24行で元の結果を再現した。実験427番の後、22時31分から428番以降の室内6収録で本実行を開始。中間タスクは動的に増減し、モデルごとの36行の出力が揃った後に照合する。

### 2026-12-26 22:50 JST　公開ファイルの検算と動画の比較画面

- 再検索と反復試験の[追加11個](../reproduce/releases/evidence-requery-20261226.md)をログイン情報なしで取得した。動画を復号して再検索2,942件の照合、反復条件の比較と合成マスクによる再採点を実施し、関連するテスト36件が通った。全25リリースの131 ZIPについて、別途取得したファイルと配布原本のサイズおよび SHA-256 が一致した。家庭用品の反復24件は同じ登録・同じ集計の2配布を1件に統合した。
- [動画の比較画面](../reproduce/inventory/requery/README.md#同じコマに2つの候補を重ねる)では同時刻の候補と親の枠、時刻別の空回答や失敗を見られる。標準版で画像を収録したのは代表6枚、全コマを含む版は動画から再作成できる。合計751枚と2,942要求の区別を維持した。全画面の判定を1収録に対する独立な正解としない。

## 2026-12-26　標準の実行フォルダー以外に残っていた診断

- 登録・実行台帳・要約を突き合わせ、実験015の4実行689件と016の6実行849件を[追試可能な診断](../reproduce/EXTRA_RUNS.md)に追加。先行の報告を新たな独立結果として再加算しない。
- 全1,538件の設定・試行・成果物・入力337種類を検算。正常終了1,496件、打ち切り27件、形式不正15件。送信した画像付きの要求とグラフの結合は494件で確認。終了は正答を意味しない。
- 別フォルダーの同じ要約は登録と結果の両ハッシュでまとめる。計画だけのファイルとGPUで実行中の作業は、この[配布版](../reproduce/releases/evidence-diagnostics-20261226.md)には含めていない。

- [診断10実行の公開版](../reproduce/releases/evidence-diagnostics-20261226.md)を認証情報なしのクローンで取得。追加6 ZIPと既存3 ZIPから入力337種類、選択された1,538出力の再検算と13テストを実施。26回分の配布物137 ZIPでSHA-256の一致と同じ復元パスの内容の一致を確認。
- [条件別の索引](../catalog/conditions.md)で実験015の717条件を画像別の21,730行へ接続。13 ZIP内の履歴、リクエスト、異なる16,096試行の出力を照合した。実験016は501の登録条件と検証目的32件を整理。再検索のうち開発1問の追加資料は当時の判定と分けて表示する。

### 2026年12月27日　画像別の比較と実験001〜014の原記録

- [画像別比較](../catalog/images.md)に開発40枚と独立60枚の対象、5,684件の採点、同じ実験・区分内の2,656組を収録。013は物体の検出のみ。ほかは対象の有向関係1本の回収で、全体の適合率は算出しない。
- [初期14実験](../catalog/early-batches.tsv)では保存記録14,281件を142区分に整理。実験014の抽出元4,546件のハッシュを記録時の改行で照合した。未完の記述19件に由来する抽出の欠測38件を別に記録した。
- 同じ40枚・同じ候補を使う014で、全景の直接判定ではQwenだけが回収した画像が10枚、ペア選択ではGemmaだけが回収した画像が4枚。015のA-OQ-PQとA-OQD-PQは開発で6枚と9枚、独立では同じ14枚を回収。ほかの方式や画像への一般化は未確認。

### 2026年12月27日　途中の記録を別に保存

- [実験016の8実行](../reproduce/inventory/checkpoints/README.md)の終了処理2,896件を出力枠5,176件と区別した。出力は1,284件。未出力3,892件を失敗として扱わない。先頭コマだけで止まった段階処理ではQwenで16処理、Gemmaで44処理が終了しているが、予定は各120件で出力は各2件。
- ローカルの別クローンで合成288枚と実写2組の8コマの保存出力を検算。DINOの配列1,520件とモデルの応答64件から1,280出力を照合し、先頭コマの9表も再計算した。台本による検索10条件の再生成でも記録が一致した。

### 2026年12月27日　実験016の画像別の出力と公開版の追試

- [途中記録の配布版](../reproduce/releases/evidence-checkpoints-20261227.md)をGitHubから認証なしで取り直し、台本の検索10条件、実写先頭コマの9表、合成と実写の1,280件を再確認。全27リリースの144 ZIPのサイズ、SHA-256、重複する復元先の照合値が一致。
- [実験016の画像別一覧](../catalog/records.md)を作成。画像ごとの出力記録14,592行を公開時点別に照合し、同じ内容の1,502行をまとめた。公開した最新の95登録・584方式の組に34,392枠、13,090件の書き出し。このうち正常終了11,050件を、物体と関係2,294、物体のみ6,917、記述・文字922、個数268、空649件に分けた。予定だけの枠と、書き出し済みだが不完全な結果を区別。
- 本棚8枚の直接生成では両モデルとも8件が正常終了し、物体と関係が含まれた画像はQwen 0枚、Gemma 8枚。収納54枚の直接生成とDINO候補の再確認を比較すると、物体を返す枚数はQwenで3枚から45枚、Gemmaで8枚から49枚。これだけでは関係の正しさや所在検索の成績を表さない。

### 2026年12月27日　静止画の推論回数と向きを照合

- [実験015の候補と関係を原画上で確認](../catalog/graphs.md)できるようにした。基本36方式の3,924件を、実際に書き出した3,913グラフと前段失敗11件に分けた。候補の枠と関係14,297本を照合し、両方向を出した例を分離した。
- [入力と応答の対応](../catalog/inferences.md)は画像がある687条件の参照延べ670,553件から同じ試行を除いて127,044件。印を付けた対象関係を回収した画像は、独立60枚のペア判定にDINOを加えるとQwenで14枚から14枚、Gemmaで6枚から7枚。逆向きを同時に出した例を除くと14枚から13枚、6枚から6枚だった。
- GitHubから認証なしでカタログを取得し、32件のテストに合格。実験015の公開記録から162,725件の処理の対応を再構築した。[原画100枚をまとめたHTMLの作成方法](../catalog/graphs.md#元画像を重ねる)を加え、元画像の照合値と表示寸法を確認した。

### 2026年12月27日 02:08 JST　TUM 代表6枚の段階処理と順位の再生が完了

- [処理の記録](016/stage_audit/reports/tum/REPORT.md)はQwen側829件、Gemma側1,259件。各36行を書き出した。正常41行には文字の読取と空のグラフを含む。[検索の比較](../reproduce/inventory/tum-stages/README.md)は従来24方式と最終8方式の同じ60問。各収録から1枚を選んだ開発試験で、全コマや実物の所在を採点した試験とは区別する。
- Qwen単体の段階方式で再確認を経て採用物体がなくなる例を、正常な4枚の全景・局所で確認。Gemma＋DINOの全景では別名の予測枠に IoU 0.85 以上の相手がある枠が946/1,092件。[実写に予測枠を重ねて確認](../reproduce/inventory/tum-stages/view.html)できる。
- 実行順の442件目まで終了。次は静止画38枚の分割検出。検索用のGemma側の埋め込みは集計時157/166件で、その後9件も終了。Qwen側は11件で、公開した処理履歴で確認できる。

### 2026年12月27日 03:04 JST　公開静止画38枚での全景・分割・直接生成を完了

- [静止画38枚の15方式](../reproduce/inventory/public-stills/README.md)で570件の出力を整理し、DINO 3,040照会の配列から再構成した。全景に分割を足すと名前と位置が一致した正例は66から79枠に増加。1位で正例枠に重なったのは42問中21から16問に減った。下がった6問は全て同じ候補が先頭の同点内に残っていた。IDを数値順にすると全景と分割の1位一致は23問。事後比較であり、独立データでの採用判定には使わない。
- [Qwen と Gemma の記述・直接生成](../reproduce/inventory/public-stills/direct/README.md)では、物体と関係を返した写真は直接生成で0枚と12枚。両モデルに追加で66回ずつ要求し、起動は各1回。以前の10枚に対する直接生成20件を含むため再加算しない。
- 実行順の444件目まで終了し、合成8枚の候補の再確認を開始。公開静止画の再確認は以前の10枚分までを固定し、残り224枠のうち139件でモデルの呼び出しを見込む。

### 2026年12月27日 03:47 JST　各8枚の3試行を完了、TUM のK2全体で検出中

- [合成図8枚](../reproduce/inventory/diagrams/README.md)は台本194物品を基準に、物体を出す14方式で位置228件、名前も一致88件。延べ63件で物品と親に重なる別々の枠があり、元の物品→親の関係0件、逆向き35件。正しい台本を通すと194物品とも最上位まで一致。
- [実写8収録](../reproduce/inventory/ego-search/README.md)は80問の検索順位を保存した。画像ごとに12方式の既存の検索と4方式を加えた順位表を照合。DINO の先行320件と順序が一致し、重複して数えない。
- [箱の8枚](../reproduce/inventory/box-anchors/README.md)は最短間隔1.8秒で、対応の上限1.5秒を超えた。過去画像の保存と同一物品の追跡を区別。実写に物理的な正解台帳はない。
- [追試](../reproduce/PILOTS.md)に入力・配列・生応答・検索結果と手順を追加。実行順の451件目まで完了。次は TUM 1185枚と EgoViz 915枚での Grounding DINO と、問い合わせ期限の比較。

### 2026年12月27日 04:52 JST　実写14収録のDINO検出と終端の検索

- 終端までの選択画像は TUM 1,185枚、EgoViz 915枚。毎秒・変化周辺・和集合・順序を変えた独立処理を同じ10種の問いで比較。標準しきい値の候補返却は延べ140問で中央1枚31問、毎秒86問、変化周辺98問、和集合99問。撮影地ごとの物品の正解台帳はない。
- [どこが変わったか](../reproduce/inventory/k2-detection/SEARCH.md)と[検出の内訳](../reproduce/inventory/k2-detection/README.md)に質問、根拠、時刻と計算時間の表を残した。既出73枚で同じ2条件の計164出力が一致。重複や反復質問を独立の評価例として足さない。
- 質問時点でコマを選び直すための追加177枚も完了した。計2,277枚の検出配列11,385件と8,754件の条件別出力を固定した。[再集計と再推論手順](../reproduce/K2.md)を参照。言語モデル側の予定25,200件を含む完了前の登録を、当時のまま保存した。
- 実行順の457件目まで終了。その後は13収録の途中時刻と終端で、選択を変えた検索とCPUでの照合を行う。先行した箱1収録と合わせて14収録を比較する。

### 2026年12月27日 05:43 JST　質問時刻まででの検索、先行3収録を集計

- [机2本と箱1本](../reproduce/inventory/deadlines/first/README.md)で、途中3時点 × 各10問 × 16条件を比較した。R2-geo・I4・順位統合では延べ90問中35問で先頭の観測が変化。30問で新しい時刻、5問で古い時刻に移った。正確な最終目撃を判定する台帳はない。
- [追試](../reproduce/DEADLINES.md)で箱の2条件をCPUで別途符号化し、132ベクトルと320列の順位の一致を確認した。全14本の一部を取り出したもので、後続の全体集計とは重なる。実行順の458件目でTUMの3本目を処理中。
- 直前に公開した[動画14本の検出記録](../reproduce/K2.md)は認証なしで別の作業先に取得した。元動画から2,277枚を再生し、保存した11,385件の配列から8,754件のグラフを再構成して全件照合した。検出器をGPUで再び動かす処理は含まない。

### 2026年12月27日 06:27 JST　公開された実行履歴と処理予定の照合

- [共通予定表と完了記録の対応](../catalog/queue.md)を追加した。現在の1,854工程を86分類に整理し、公開した457工程分は終了イベント、引数、実行スクリプトのハッシュを照合した。途中の非ゼロ終了9回のうち、同じ実行キーで完了したのは3回、引数は同じでキーが異なるもの2回、同じ番号が別のコマンドになったもの4回。番号だけで再試行と決めない。
- 先行3収録を収めた公開コミット `b4b88664` から、手元の実験フォルダーやモデルを使わずに14本の処理予定を再構築した。98試行の入力計画とハッシュは開発機での予定とすべて一致。文9,476件、画像用の説明980件、切り出し51,680件、計5,289バッチ。完了した試行の証明とは区別する。
- 実行順の458件目でTUMの3本目を処理中。上記のうち元の箱の86バッチを含め1,442バッチで終了を確認した。[公開版の処理計画と再利用の検査](../reproduce/DEADLINES.md)を参照。再開時は `python -B -X utf8 experiments/live.py` で起動中の処理と履歴を先に照合する。

### 2026年12月27日 08:35 JST　実写TUM 6本の時点別検索を完了

- 残りの4収録28試行を含む全42試行、計3,424バッチが終了。実行器の照合も完了し、同じ10問の4種類の並べ方を2つの検出条件・2つの索引で確認した。終端を含め6,720列。符号化は失敗0件、画像の切り出しは延べ36,193件。E5とSigLIPはそれぞれ42回読み込み、読み込み時間は計127.83秒で、記録した符号化時間12,907.37秒の0.99%だった。
- 途中の3時点では、R2-geo・I4・順位統合の延べ180問中44問で先頭の観測が変わり、34問で新しい時刻、10問で古い時刻になった。追加コマが先頭になった27問、以前の先頭が外れて共通コマに移った7問、共通コマの間で交代した10問。正しい所在を判定した件数には数えない。
- [時点別の記録](016/k2_deadline/reports/)を保存した。[検算手順](../reproduce/DEADLINES.md)の `--branch master` を使う場合、例えば `python -B -X utf8 -S reproduce/cut_metrics.py --only freiburg2_desk` で机の3本目を集計できる。ここでの6本は、後の14本の集計にも含まれる。
- 実行順の459件目まで終了し、460件目でEgoVizの残り7本を処理中。次は結果照合、次いで同じ箱の60枚にQwenとGemmaを適用する。中断後は `python -B -X utf8 experiments/live.py` で現在の処理を確認する。

### 2026年12月27日 09:06 JST　箱の映像で、同じ検出結果から索引に残すコマを比較

- [同じ10問での1枚・8枚・60枚の比較](../reproduce/inventory/box-history/control/README.md)を追加。約19秒の同じ収録で、検出結果を固定したまま過去の記録を増やすと、候補が返ったのは1問、6問、7問。8枚から60枚でキーボードが新しく現れ、本・椅子・モニターは観測時刻が新しくなった。規則上の確認は8枚・60枚とも机と椅子の2問。物品と実際の所在の正解は未確認。
- 8枚と中央1枚での以前の検出と18件照合。別の作業コピーでGitだけから応答120件、各条件の差120件と順位160列を照合後、公開用の3 ZIPを復元して61,003ファイルを検査し、録画からPNG 60枚を再生成。元記録から8索引と語句検索320件も照合した。DINOの新規推論は行っていない。
- 460件目のEgoViz 追加7収録を処理中。追加のうち1本目の7試行で1,210ファイルを確認して保存、2本目の処理へ進んだ。箱の60枚へのQwen・Gemmaの処理はこのあと。再開時は `python -B -X utf8 experiments/live.py` で起動中の処理と履歴を先に照合する。

### 2026年12月27日 09:43 JST　分析する実験を選ぶための目次と記録

- [実用の目標から選ぶ](../catalog/targets.md)に、発見、所在、収納、誤案内と回答に関する10指標を追加。暫定の目安と評価仕様を参照し、各指標の分母、分析に使える結果、現段階で不足する情報を明記した。[問いごとの手順](../catalog/questions.md)は72件。独立24か所の実写と未使用240問での判定は未了。
- [中身の一覧](../catalog/inventory.md)は10問×26方式で、一覧まで進めたのが83件。うち空の回答は49件。実写 p05-list の R3-Q では缶12個と親の枠がすべてあっても、10件は逆向き、2件は別の相手に接続した。閉じた容器2問での主張の有無は別に集計。
- [モデル起動の記録](../catalog/servers.md)はGPU設定268起動で記録上の準備時間が合計1,414.578秒。合計稼働時間に対し約0.16%。起動回数の多さや推論以外の作業での空きは別々に調べる。
- 質問時点までのコマ選択の検証では既存の箱とTUM 6本、EgoViz追加7本中4本で各7試行が完了。EgoViz 4本目まで実ファイルと終了記録を照合・保存。全14本の横断集計は追試が終了してから行う。

### 2026年12月27日 10:25 JST　動画14本を質問時点までで選び直したときの差

- 458〜461件目はすべて終了。先行3本を含む[14本の途中3時点と終端](../reproduce/inventory/deadlines/README.md)で全98試行、5,289バッチ、順位15,680列を保存した。TUM 6本、EgoViz 8本。同じ10問を各3時点で比べており、独立した420か所の評価ではない。
- R2-geo・I4の順位統合で420問中112問の先頭が変化し、83問は新しい観測、29問は古い観測へ移った。どちらにも残っているコマの間で替わったのが21問。現物の所在や真の最終目撃の正解は未確認。
- 記録上のCPU符号化時間のうち、E5とSigLIPの読み込みは合計355.2秒で約1.87%。同一収録で繰り返した入力は45,777/62,136件。[初出のベクトルで再集計](../reproduce/DEADLINE_ALL.md)すると26列で順位が変わったが、文・画像・統合の全11,760列で上位3件は同じ。バッチの再編成による時間短縮は未計測。
- 462件目は10:19 JSTに開始。箱の映像で検出した60枚にQwenとGemma単体および候補の再判定を追加中。先行の検出だけの記録は引き続き別に保管する。

### 2026年12月27日 10:55 JST　合成図288枚の検出、関係、検索

- [公開済みの検出段階](../reproduce/inventory/checkpoints/README.md)を固定し、[8場面の位置一致](../reproduce/inventory/diagram-series/README.md)と比較画面を追加した。見える388区間のうち1枚以上で位置が合うのはしきい値0.30で29、0.20で113。通常物品の表示名まで一致した区間はどちらも0。
- [親の位置がそろった全例](../reproduce/inventory/diagram-series/LINKS.md)は0.20で3区間8コマ。親の種類を正解に基づいて容器扱いにする診断では6コマで関係まで一致した。残り2コマは「上にある」だった。
- [検索の対照](../reproduce/inventory/diagram-series/SEARCH.md)では検出4条件でそれぞれ80問すべて不明。0.20の対応枠に台本のID・表示名・種別を与えると所在48問のうち19問で先頭の物品が合い、時点は12問、経路のID列は0問で合った。診断時の正解情報は通常の検索成績から除いた。
- 462件目の箱の本実験は継続中。合成図の検出に続く12条件はこの保存版に含めず、未実施を誤答に含めない。

### 2026年12月27日 11:26 JST　実験016の同一画像で単体と併用を比較

- [424枚と併用まである211枚](../reproduce/inventory/response-time/GRAPHS.md)の4,232出力を照合。211枚で関係が1本以上残ったのはQwen単体7枚、DINO候補を再判定すると171枚。Gemmaでは75枚と176枚。関係の正しさは別の採点資料に分けた。比較画面で前段失敗、候補なし、形式不正、打ち切り、空を区別できる。
- [公開済み17実行の時間](../reproduce/inventory/response-time/README.md)は、応答2,705件の合計38,051.82秒中、上限まで生成した323件に19,559.90秒。66起動の受付開始待ちは計384.69秒。公開ZIP16本の試行と既存2,217件・追加488件の応答を照合し、同一試行を二重に足していない。
- [反復を検知する規則](../reproduce/inventory/response-time/PREFIX.md)を保存済みの単体生成に適用。Qwenのグラフで打ち切り121件中103件、Gemmaでは49件中10件を検知し、形式合格への警報はどちらも0件だった。実際の中断や短縮時間の測定はしていない。
- 箱の本実験はQwenで50枚を通過。この固定版に今回の60枚の応答は含めていない。

### 2026年12月27日 12:16 JST　箱の60コマで認識16方式と検索順位を照合

- [箱の本実験](../reproduce/inventory/box-history/README.md) の60枚 × 16条件を完了。論理処理1,260件には検出器の配列300件を含みます。応答を返した視覚言語モデルの要求は416件、前段失敗が304件。Qwenの直接生成とDINOからの再判定で辺を出した画像は0→40枚、Gemmaは15→56枚。検索で該当語があったのはDINO単体と両方の再判定で同じ7問。個体・親・最終目撃時刻の正解は未確認です。
- 12:06にK4で同じ画像の親競合を追跡として扱う検査が停止。[別版の検査](016/index_compare/compare_k4.py)で136件の競合は不明のまま保存し、コマをまたぐ結合は引き続き禁止。箱、TUM全量、EgoViz全量の索引作成と照合の6行だけを新しい入口に変更しました。旧版・認識条件・既存出力は保持。12:09に未完の463番目から再開し、旧DINOの8索引・320回答と全16条件の認識原本を照合しました。
- [語句検索と順位](../reproduce/inventory/box-history/SEARCH.md) は56索引・2,000回答、CPUの順位付け1,280列で照合完了。[追試の手順](../reproduce/BOX_HISTORY.md)に映像と生の応答の取得、照合、別試行を記載。前の1枚・8枚の9枚と重なる144件は処理状態と保存した内容が一致しました。
- 466/1,854工程が終了。12:12から静止画38枚の既存の10枚に続いて残り28枚で8条件の再判定中です。

### 2026年12月27日 12:41 JST　静止画38枚の再判定を完了

- 467/1,854工程。前回の384行を固定したまま28枚 × 8条件を追加し、同じ資料の結果を608行まで収録。前の応答を含む処理232件と新しい処理224件を照合。追加のうち応答139件、前段の失敗85件。
- [全23方式の採点](../reproduce/inventory/public-stills/refine/PAIRS.md)。正例42問の1位一致はDINOで21問、DINOからQwenで17問、DINOからGemmaで17問。正解枠626件で位置と名前の一致は順に66、56、53件。写真を1枚ずつ外した比較と[親が複数ある机を検索できなかった原因](../reproduce/inventory/public-stills/refine/README.md)を別に集計。事後の再採点は元の結果に算入しない。
- [追試手順](../reproduce/REFINED_STILLS.md)に原画の取得、検出配列と推論の照合、別試行での再生成を記載。引き続き合成データ288枚で直接生成と再判定を実行中。

### 2026年12月27日 15:12 JST　合成図288枚でQwenの説明文と直接生成が終了

- 468番目の工程のうち、最初の2方式576処理が完了。[出力・回答・所要時間](../reproduce/inventory/diagram-trials/Q/README.md)と[追試の手順](../reproduce/DIAGRAM_TRIALS.md)を保存。前の8枚を新たな標本には加算しない。
- 正常な直接生成224枚のうち191枚にノードがあり、関係は0本。通常物品で位置が合ったのは140/388区間、名前も合ったのは116区間。80問のうち採点可は67問、厳密一致0問。13問は必要なコマで処理失敗。
- 同じ工程でGemmaの単体生成に進んだ。工程全体は未完了。完了を確認した467工程とは区別する。

### 2026年12月27日 17:50 JST　同じ合成図でGemmaの単体生成まで完了

- 468番目の工程で次の2方式576件を完了。合成図で[物品と親の枠の対応](../reproduce/inventory/diagram-trials/G/README.md)を再確認。Gemmaは位置246/388区間、名前174区間。Qwenとの位置一致の共通分は107区間。
- 生成した3,308本の関係と台本で必要な4,656件の親子の組を別に集計。Gemmaが物品の位置を当てた延べ800件中、798件は正しい親の枠と対応せず、2件は枠がそろっても辺を誤った。採点できた74問は厳密一致0問。Qwenと共通で採点できたのは61問。
- 引き続き同じ工程でQwenによる4通りの候補再判定が進行中。

### 2026年12月27日 21:25 JST　Qwenによる合成図の候補再判定が完了

- 468番目の工程で[4通りの候補再判定](../reproduce/inventory/diagram-trials/verifyQ/README.md)の1,152件を確定。モデル応答862件、空の候補56件、前段失敗234件。打ち切り21件のうち、出力上限は12件、入力と出力の合計の上限は9件。
- 388区間のうち、QwenとGemmaの候補にDINOを加えると、位置一致は244から245、名前まで合うのは178から147へ。両方で処理できたコマに絞ると名前一致は149と147。外れた29区間のうち26区間は倉庫ラックで同じコマに集中。
- 正しい親と関係が合ったR4-Qの1件で物品名は誤り。検索で厳密一致した質問は4方式とも0件。Gemmaによる同じ4方式の再判定を開始。

### 2026年12月27日 21:44 JST　3D画像の残りの比較条件を記録

- [基本144枚と追加54枚の分析計画](../reproduce/inventory/render-v1/refine/PROTOCOL.md)で、既存6方式と再判定8方式の比較対象を固定。全コマと両方式で処理できたコマ、撮影時の死角と検出の失敗を分ける。既存6方式、予備6枚と基本の一部7枚はすでに判明している。
- 追加54枚は倉庫と多段収納の物品と時点の組252件について検出を別集計する。基本の日本語240問の回答に後から加えない。合成図288枚のGemma再判定は進行中。

### 2026年12月28日 02:17 JST　合成図288枚の全16方式が完了

- 468番目の工程が正常終了。画像の説明2方式とグラフ14方式を合わせて4,608件。DINOの1,440配列と、Qwen・Gemmaの実応答2,913件、候補なし112件、前段失敗431件を含む記録を照合。
- [全14方式と80問の比較](../reproduce/inventory/diagram-trials/verifyG/README.md)で位置一致はR4-Gの250/388区間、名前の一致はR6-noD-Qの178区間が最多。採点可能な質問での厳密一致は全方式0問。白いアダプターを同時に22個の収納先へ結び付けた例を記録。
- 3種類の[同一入力での採否](../reproduce/inventory/diagram-trials/verifyG/same-candidates.tsv)を比較。DINO単体から2モデルに送った244コマのうち235コマが共に有効で、783枠中359枠は両方が採用、3枠はQwenのみ、417枠はGemmaのみ、4枠は両方とも不採用。
- 次の3D画像での再判定に移行。基本144枚に対する検索と、後から追加した54枚での検出を分けて評価する。

### 2026年12月28日 04:53 JST　立体画像での再判定と追撮の集計が完了

- [基本144枚の14方式](../reproduce/inventory/render-v1/refine/README.md)で検索26,880件と同じ設問の方式間比較65,520行を照合した。I4と元の質問文では物品120問中、1位一致はGemma単体14問、DINO標準11問、低しきい値7問。経路に必要な情報がどこで欠けたかも記録した。
- [追加54枚](../reproduce/inventory/render-v1/refine/views/README.md)は別集計。物品と時点252件のうち、元の画像で画素がなかった130件が新たに写った。再判定432件中、前段で止まった276件を除き、156件が実際の呼び出し。失敗や有効な返答が空の場合も記録した。
- [原記録との照合と独立した再実行の手順](../reproduce/RENDER_REFINEMENT.md)を用意した。開発用の次の処理は TUM の全保存コマの認識。

### 2026年12月28日 05:24 JST　直接生成の本文と同じ画像の重複を整理

- [応答の比較](../reproduce/inventory/direct-replies/README.md)から、16実行の説明文とグラフ3,088件を本文と照合できる。画像ファイルを重複なく数えると755枚。グラフに物体を残せたのはQwenが228枚、Gemmaが366枚で、両方に残ったのは173枚。識別の正解率はこの集計では判断しない。
- 既存の反復検知に、最初の8件で物体が自分自身に結び付く場合を加えると、Qwenで上限到達を検知した数は139件から144件になる。後に10個ずつ物体を返す2件にも警報が出たため、実行中の判定は変更していない。
- 3Dの資料を別フォルダーに公開URLから取得し、9つのZIPと検索の順位・根拠、追撮の物品別集計まで再照合した。[TUMの6収録の比較方法](../reproduce/inventory/direct-replies/PROTOCOL.md)は先に固定した。

### 2026年12月28日 07:12 JST　机の1本目でQwenの直接生成が確定

- [TUMの最初の89枚](../reproduce/inventory/direct-replies/tum/Q/README.md)で説明とグラフの178件を収録。物体が残ったのは予備実験と同じ10秒の1枚だけ。追加88枚のうち84枚は上限到達、4枚は空のグラフ。
- 異なる画像82枚でグラフ本文が一致した。入力PNG・復号した画素・送信内容が違うことも照合した。DINO標準とQwenの対応は1枚の6組で、名称も同じだったのは2組。どちらも正解と仮定せずに重なりを調べた。
- 472番目の工程は続行中。ここでの区切りは1本目のコマの完了までで、TUM全体・Gemma・候補再判定の終了を示さない。

### 2026年12月28日 09:17 JST　机の2本目、Qwenの直接生成を確定

- [2収録183枚](../reproduce/inventory/direct-replies/tum/Q/README.md)までの説明文とグラフ366件を保存した。予備画像2枚を除いた181枚でQwenの物体が残った4枚はすべて机2だった。2収録の物体あり5枚でDINO標準と位置が合ったのは14組、名前も合ったのは3組。
- 2収録の167枚でグラフの生成本文が完全に一致した。呼び出し時間は計9,541.48秒で、グラフ生成時間の95.3%。先頭8件の自己関係で止めた場合、机2で実際に物体を返した4件中3件を失う。判定方式は変えず、机3に進んだ。

### 2026年12月28日 13:45 JSTまでの329枚で生成の停止理由を調査

- [停止理由と本文](../reproduce/inventory/generation-stops/README.md)を公開。TUMのQwenでグラフ318件と説明233件が出力上限4,096に達し、文脈枠を使い切った応答は0件。グラフ318件はすべて末尾の完成した37件が同じ自己関係だった。
- 合成図でQwenの候補再判定が止まった21件では文脈枠が9件、出力上限が12件。Gemmaの30件はすべて出力上限で、関係に重複がなくても短い文字列を千回以上繰り返した例があった。標本を収録別の本集計と重ねて数えず、実験条件は変更していない。

### 2026年12月28日 19:44 JST　机3本の直接生成と反復の比較が完了

- [3本531枚の結果](../reproduce/inventory/direct-replies/tum/Q/README.md)では、Qwenのグラフ511件が出力上限、8件は空、12件は物体あり。採用できた関係は0件。DINO標準とQwenで重なる枠は30組、そのうち名前も同じものは14組。
- [先に区切った後半181枚](../reproduce/inventory/generation-stops/through-3/alerts.tsv)で打ち切り174件すべてに反復があった。自己関係8件で止めると物体のある7枚をすべて失い、16件だと7枚を残して174件を検知できた。7枚は56.933〜62.000秒に集中しており、独立した7場面ではない。4本目のオフィスに進んだ。

### 2026年12月29日 05:08 JST　オフィスのQwen直接生成を確定

- [オフィスの記録](../reproduce/inventory/direct-replies/tum/Q/README.md)でQwenのグラフ368件中、出力上限270件、文脈枠の上限0件、物体あり2件、空96件。採用できる関係のあるコマは0枚でした。Qwenが返した28枠に対し、DINO標準の検出は5,676枠。位置が重なったのは10組で、うち名前が一致したのは7組です。
- [停止理由と警報](../reproduce/inventory/generation-stops/through-4/alerts.tsv)を照合しました。4収録の899枚で、グラフの打ち切り781件中、最後の37件が同じ自己関係だったのは780件です。物体が残ったのは14枚、採用できる関係があったのは0枚です。34.000秒と71.500秒の2枚で物体が残りました。34.000秒の10行は同じ2種類を交互に5回書いたものでした。
- [同一コマの重複を比較](../reproduce/inventory/generation-stops/through-4/node-summary.tsv)したところ、オフィスでは同じ位置の poster をIDだけ変えて65回続けた応答があった。机とオフィスで形式を通過した物体145行は、座標・種類・名前・色・文字の完全一致だけをまとめると98行だった。性能の集計に部分出力を追加していない。

### 2026年12月29日 05:31 JST　戸棚1のQwen直接生成を確定

- [戸棚1の記録](../reproduce/inventory/direct-replies/tum/Q/README.md)でQwenのグラフ156件中、出力上限7件、文脈枠の上限0件、物体あり97件、空52件。採用できる関係のあるコマは0枚でした。Qwenが返した99枠に対し、DINO標準の検出は1,208枠。位置が重なったのは99組で、うち名前が一致したのは0組です。
- [停止理由と警報](../reproduce/inventory/generation-stops/through-5/alerts.tsv)を照合しました。5収録の1,055枚で、グラフの打ち切り788件中、最後の37件が同じ自己関係だったのは787件です。物体が残ったのは111枚、採用できる関係があったのは0枚です。物体を返した97枚のうち95枚は1個、2枚は2個でした。元の出力にある95件の関係はすべて自己関係でした。
- Windowsの時計が3秒ほど戻った3件でイベントログと単調時計の計測値を突き合わせた。開始・終了のUTCと所要時間は元の記録を保持し、説明文とグラフを全件検算した。

### 2026年12月29日 05:52 JST　戸棚2のQwen直接生成を確定

- [戸棚2の記録](../reproduce/inventory/direct-replies/tum/Q/README.md)でQwenのグラフ130件中、出力上限4件、文脈枠の上限0件、物体あり96件、空30件。採用できる関係のあるコマは0枚でした。Qwenが返した118枠に対し、DINO標準の検出は947枠。位置が重なったのは102組で、うち名前が一致したのは1組です。
- [停止理由と警報](../reproduce/inventory/generation-stops/through-6/alerts.tsv)を照合しました。6収録の1,185枚で、グラフの打ち切り792件中、最後の37件が同じ自己関係だったのは791件です。物体が残ったのは207枚、採用できる関係があったのは0枚です。物体を返した96枚中90枚は1個、4枚は2個、2枚は10個でした。通常終了したグラフの関係108件はすべて自己関係でした。
- [全件で比較](../reproduce/inventory/generation-stops/through-6/overall.tsv)すると792件すべてが出力上限で、文脈枠に3,658トークン残った。791件で自己関係の反復、残る1件で同一物体の連続記載を確認。既存の規則では791件を検知し、冒頭16件の規則は763件、いずれも物体を返したコマへの警報は0件だった。
- 05:52のGemma開始時に空き容量の検査で停止。05:54に同一キューを再開した。生成条件と安全基準を維持し、既存の応答を検証して再利用した。

### 2026年12月29日 06:10 JST　過去に上限を変えた2実験を再集計

- [実験014と016の同一入力を照合](../reproduce/inventory/generation-stops/extensions/README.md)。014の160組のうち158組では本文が一致した。Qwenの全景説明2組は長い設定で同一文の出現回数が29→93、36→107となった。文脈枠も同時に変更されている。
- Gemmaの日用品再判定は、当初512で打ち切った47件を上限1,536に変えると全件完了。中央値666。対応がある10件中、正解3件、誤答4件、保留3件。102要求とサーバーの設定を確認した。実験016のTUMの生成条件は維持。

### 2026年12月29日 06:45 JST　机1までのTUM同一コマ比較

- [Qwen・Gemma・DINOの照合](../reproduce/inventory/direct-replies/tum/RESULTS.md)。同じ89枚で物体を残したのはQwenが1枚、Gemmaが64枚でした。関係まで残ったのはQwenが0枚、Gemmaが63枚でした。上限によるグラフの打ち切りはQwenで84件、Gemmaで5件。通常終了後の不合格はそれぞれ0件と20件でした。
- [試行別の結果](../reproduce/inventory/direct-replies/tum/paired/through-1/frames.tsv)と[グラフの採否](../reproduce/inventory/direct-replies/tum/paired/through-1/validity.tsv)を保存した。予備画像と追加コマは分離。位置や品名の正誤は未評価。
- 同時に打ち切られたのは5枚。Gemmaのグラフで従来の複数規則から追加の末尾検査により検出できた打ち切りは1件、受理されたグラフへの追加警報は0件。

### 2026年12月29日 07:03 JST　直接生成の上限と反復を755枚で再確認

- [同じ755枚・3,020応答の比較](../reproduce/inventory/generation-stops/direct/README.md)。説明とグラフの打ち切り421件はすべて出力上限。グラフはQwenが196件中153件、Gemmaが60件中17件で反復の兆候がありました。繰り返し推論した68応答は別に集計しました。
- [連番や範囲外の枠を含む6例](../reproduce/inventory/generation-stops/direct/cases.html)。グラフの打ち切り256件中、完成済みの物体だけで不合格になるのは25件。保存済みの出力を元の判定処理で検算しました。新しい推論や、動作中の設定の変更は行っていません。

### 2026年12月29日 07:10 JST　上限に達した後の再判定への影響

- [候補の作り方と再判定に進める条件](../reproduce/inventory/direct-replies/tum/PAIRS.md#上限に達したコマはどの再判定に使えるか)。合成図の288枚×8方式で、事前に求めた区分と実際の処理が2,304件すべて一致しました。
- TUMの89枚から再判定に送れるのは、DINOの枠を使うR3で89枚、R4のQwenで5枚、Gemmaで64枚、両方のグラフとDINOを使うR6-withDで3枚です。机1の実行予定712件中、259件で候補を送れる見込みです。まだ再判定の結果ではありません。

### 2026年12月29日 07:24 JST　机2までのTUM同一コマ比較

- [Qwen・Gemma・DINOの照合](../reproduce/inventory/direct-replies/tum/RESULTS.md)。同じ183枚で物体を残したのはQwenが5枚、Gemmaが118枚でした。関係まで残ったのはQwenが0枚、Gemmaが114枚でした。上限によるグラフの打ち切りはQwenで174件、Gemmaで9件。通常終了後の不合格はそれぞれ0件と56件でした。
- [試行別の結果](../reproduce/inventory/direct-replies/tum/paired/through-2/frames.tsv)と[グラフの採否](../reproduce/inventory/direct-replies/tum/paired/through-2/validity.tsv)を保存した。予備画像と追加コマは分離。位置や品名の正誤は未評価。
- 同時に打ち切られたのは9枚。Gemmaのグラフで従来の複数規則から追加の末尾検査により検出できた打ち切りは1件、受理されたグラフへの追加警報は0件。
- TUMの183枚から再判定に送れるのは、DINOの枠を使うR3で183枚、R4のQwenで9枚、Gemmaで118枚、両方のグラフとDINOを使うR6-withDで4枚です。入力の件数で、判定の成功数ではありません。

### 2026年12月29日 07:37 JST　直接生成が打ち切られた画像をDINOから再判定した場合

- [同じ実行・画像に対するR1とR3の比較](../reproduce/inventory/generation-stops/after-dino/README.md)。直接生成が打ち切られた画像で比較できたQwenの133枚とGemmaの31枚のうち、DINO 0.30から同じモデルで再判定して物体が残ったのは90枚と23枚でした。比較対象はモデルごとに異なります。
- [合成図288枚で物品を照合](../reproduce/inventory/generation-stops/after-dino/diagram.tsv)。直接生成の打ち切りに限ると、R3で位置が合った物品は延べ4/1,042と0/202、名前の一致は両方0。DINO単独の0.20では位置が156/1,042と16/202。0.20の候補をモデルに渡した場合は未測定です。

### 2026年12月29日 07:45 JST　出力上限を固定した反復抑制の照合

- [既存15枚・210応答の比較](../reproduce/inventory/generation-stops/penalty/README.md)。実写TUM6枚でQwenのグラフが4,096トークンで止まった3件は、簡潔さを指示しても同一本文で再び停止。反復ペナルティ1.10、直近128トークンでは79、79、225トークンで完了しましたが、2件は空で1件は物体のみでした。
- [回答を並べて読む](../reproduce/inventory/generation-stops/penalty/view.html)。Gemmaでは同じ変更で不合格が6件中2件から5件に増えました。TUM本実験のQwen標準条件は同じ6枚の説明とグラフで予備実験と生成本文が一致しました。

### 2026年12月29日 07:54 JST　TUMの予備実験と再判定に送ったコマの確認

- [予備6枚の再判定](../reproduce/inventory/direct-replies/tum/PAIRS.md#予備実験6枚で実際に再判定した結果)。8方式48件で前段の状態と実績が一致し、再判定27件、前段の失敗で未送信21件でした。直接生成が打ち切られた3枚で、DINOの候補を使うR3-Qは物体33件・関係30件を残し、R4-Qは3枚とも未送信でした。
- 前段の記録から各候補と要求を組み直し、画像を含む送信内容と応答の解釈を検算しました。TUM本実験はGemmaで机3の直接生成中で、再判定はまだ未開始です。

### 2026年12月29日 10:10 JST　机3までのTUM同一コマ比較

- [Qwen・Gemma・DINOの照合](../reproduce/inventory/direct-replies/tum/RESULTS.md)。同じ531枚で物体を残したのはQwenが12枚、Gemmaが325枚でした。関係まで残ったのはQwenが0枚、Gemmaが317枚でした。上限によるグラフの打ち切りはQwenで511件、Gemmaで44件。通常終了後の不合格はそれぞれ0件と162件でした。
- [試行別の結果](../reproduce/inventory/direct-replies/tum/paired/through-3/frames.tsv)と[グラフの採否](../reproduce/inventory/direct-replies/tum/paired/through-3/validity.tsv)を保存した。予備画像と追加コマは分離。位置や品名の正誤は未評価。
- 同時に打ち切られたのは42枚。Gemmaのグラフで従来の複数規則から追加の末尾検査により検出できた打ち切りは5件、受理されたグラフへの追加警報は0件。
- TUMの531枚から再判定に送れるのは、DINOの枠を使うR3で531枚、R4のQwenで20枚、Gemmaで325枚、両方のグラフとDINOを使うR6-withDで10枚です。入力の件数で、判定の成功数ではありません。
- Gemmaで末尾の完全反復がない打ち切り3件のうち長い連番は1件。受理したグラフでも3件に長い連番が見られました。

### 2026年12月29日 13:18 JST　オフィスまでのTUM同一コマ比較

- [Qwen・Gemma・DINOの照合](../reproduce/inventory/direct-replies/tum/RESULTS.md)。同じ899枚で物体を残したのはQwenが14枚、Gemmaが570枚でした。関係まで残ったのはQwenが0枚、Gemmaが561枚でした。上限によるグラフの打ち切りはQwenで781件、Gemmaで84件。通常終了後の不合格はそれぞれ0件と245件でした。
- [試行別の結果](../reproduce/inventory/direct-replies/tum/paired/through-4/frames.tsv)と[グラフの採否](../reproduce/inventory/direct-replies/tum/paired/through-4/validity.tsv)を保存した。予備画像と追加コマは分離。位置や品名の正誤は未評価。
- 同時に打ち切られたのは59枚。Gemmaのグラフで従来の複数規則から追加の末尾検査により検出できた打ち切りは9件、受理されたグラフへの追加警報は0件。
- TUMの899枚から再判定に送れるのは、DINOの枠を使うR3で899枚、R4のQwenで118枚、Gemmaで570枚、両方のグラフとDINOを使うR6-withDで80枚です。入力の件数で、判定の成功数ではありません。
- Gemmaで末尾の完全反復がない打ち切り9件のうち長い連番は1件。受理したグラフでも3件に長い連番が見られました。
- Gemmaの打ち切り84件のうち4件は、書き終えた物体が既に形式検査に通りません。上限を延ばして同じ文章に続きを足しても、既存の不備は残ります。ほかの80件も、延長だけで直るかは未検証です。

### 2026年12月29日 13:37 JST　戸棚1までのTUM同一コマ比較

- [Qwen・Gemma・DINOの照合](../reproduce/inventory/direct-replies/tum/RESULTS.md)。同じ1,055枚で物体を残したのはQwenが111枚、Gemmaが616枚でした。関係まで残ったのはQwenが0枚、Gemmaが602枚でした。上限によるグラフの打ち切りはQwenで788件、Gemmaで87件。通常終了後の不合格はそれぞれ0件と352件でした。
- [試行別の結果](../reproduce/inventory/direct-replies/tum/paired/through-5/frames.tsv)と[グラフの採否](../reproduce/inventory/direct-replies/tum/paired/through-5/validity.tsv)を保存した。予備画像と追加コマは分離。位置や品名の正誤は未評価。
- 同時に打ち切られたのは61枚。Gemmaのグラフで従来の複数規則から追加の末尾検査により検出できた打ち切りは10件、受理されたグラフへの追加警報は0件。
- TUMの1,055枚から再判定に送れるのは、DINOの枠を使うR3で1,055枚、R4のQwenで267枚、Gemmaで616枚、両方のグラフとDINOを使うR6-withDで121枚です。入力の件数で、判定の成功数ではありません。
- Gemmaで末尾の完全反復がない打ち切り9件のうち長い連番は1件。受理したグラフでも3件に長い連番が見られました。
- Gemmaの打ち切り87件のうち4件は、書き終えた物体が既に形式検査に通りません。上限を延ばして同じ文章に続きを足しても、既存の不備は残ります。ほかの83件も、延長だけで直るかは未検証です。
- 机の3収録とオフィスの899枚では、Qwenが物体を残せたのは14枚、Gemmaは570枚でした。戸棚の156枚ではQwenが97枚、Gemmaが46枚で、物体が出たコマ数の多いモデルが入れ替わりました。戸棚でグラフが打ち切られたのはQwenが7枚、Gemmaが3枚。Gemmaで最後まで生成しながら形式不合格となったのは107枚でした。関係が残ったのはQwenが0枚、Gemmaが41枚です。

### 2026年12月29日 13:53 JST　戸棚2までのTUM同一コマ比較

- [Qwen・Gemma・DINOの照合](../reproduce/inventory/direct-replies/tum/RESULTS.md)。同じ1,185枚で物体を残したのはQwenが207枚、Gemmaが640枚でした。関係まで残ったのはQwenが0枚、Gemmaが625枚でした。上限によるグラフの打ち切りはQwenで792件、Gemmaで89件。通常終了後の不合格はそれぞれ0件と456件でした。
- [試行別の結果](../reproduce/inventory/direct-replies/tum/paired/through-6/frames.tsv)と[グラフの採否](../reproduce/inventory/direct-replies/tum/paired/through-6/validity.tsv)を保存した。予備画像と追加コマは分離。位置や品名の正誤は未評価。
- 同時に打ち切られたのは61枚。Gemmaのグラフで従来の複数規則から追加の末尾検査により検出できた打ち切りは11件、受理されたグラフへの追加警報は0件。
- TUMの1,185枚から再判定に送れるのは、DINOの枠を使うR3で1,185枚、R4のQwenで393枚、Gemmaで640枚、両方のグラフとDINOを使うR6-withDで145枚です。入力の件数で、判定の成功数ではありません。
- Gemmaで末尾の完全反復がない打ち切り9件のうち長い連番は1件。受理したグラフでも3件に長い連番が見られました。
- Gemmaの打ち切り89件のうち4件は、書き終えた物体が既に形式検査に通りません。上限を延ばして同じ文章に続きを足しても、既存の不備は残ります。ほかの85件も、延長だけで直るかは未検証です。
- 机の3収録とオフィスの899枚では、Qwenが物体を残せたのは14枚、Gemmaは570枚でした。戸棚の286枚ではQwenが193枚、Gemmaが70枚で、物体が出たコマ数の多いモデルが入れ替わりました。戸棚でグラフが打ち切られたのはQwenが11枚、Gemmaが5枚。Gemmaで最後まで生成しながら形式不合格となったのは211枚でした。関係が残ったのはQwenが0枚、Gemmaが64枚です。

### 2026年12月29日 14:12 JST　TUM Qwen再判定　机1まで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Qwenで直接生成が打ち切られたのは84枚。DINOの枠だけを候補として使うR3は、このうち84枚を再判定し、物体を残せたのは83枚、関係を残せたのは74枚。Qwenの再判定4方式、計356件のうち実送信は100件。打ち切りは1件で、出力上限のみ1件、文脈枠のみ0件、両方0件。
- QwenでR3とR4の双方に送信した5枚のうち、関係を残したのはR3で3枚、R4で3枚。送信内容が同じ4件で、本文も一致したのは4件。物体名・関係の正誤は未評価。

### 2026年12月29日 14:30 JST　TUM Qwen再判定　机2まで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Qwenで直接生成が打ち切られたのは174枚。DINOの枠だけを候補として使うR3は、このうち174枚を再判定し、物体を残せたのは172枚、関係を残せたのは148枚。Qwenの再判定4方式、計732件のうち実送信は200件。打ち切りは1件で、出力上限のみ1件、文脈枠のみ0件、両方0件。
- QwenでR3とR4の双方に送信した9枚のうち、関係を残したのはR3で7枚、R4で7枚。送信内容が同じ4件で、本文も一致したのは4件。物体名・関係の正誤は未評価。

### 2026年12月29日 15:52 JST　TUM Qwen再判定　机3まで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Qwenで直接生成が打ち切られたのは511枚。DINOの枠だけを候補として使うR3は、このうち511枚を再判定し、物体を残せたのは502枚、関係を残せたのは455枚。Qwenの再判定4方式、計2,124件のうち実送信は571件。打ち切りは4件で、出力上限のみ4件、文脈枠のみ0件、両方0件。
- QwenでR3とR4の双方に送信した20枚のうち、関係を残したのはR3で13枚、R4で14枚。送信内容が同じ8件で、本文も一致したのは8件。物体名・関係の正誤は未評価。

### 2026年12月29日 17:12 JST　今回の実験を終える区切りと分析の準備

- 利用者の意向により、すでに実行中の第472工程（TUMの全1,185枚のQwen・Gemmaによる説明、直接生成、候補再判定）を完了して実験をいったん区切る。実行中の子プロセスを維持したまま、次工程の開始前に停止するよう既存の制御を設定した。この時点ではQwen再判定が進行中。第473工程以降の順位比較、EgoVizや追加の条件は保留。
- [分析の入口](analysis/README.md)、[実験別の目的](analysis/EXPERIMENTS.md)、[仮説と担当別の計画](analysis/PLAN.md)、[追試用の台帳](analysis/RECORDS.md)を作成。採点と再推論、計時の単位、記録のない例と別設定での成功を区別する。

### 2026年12月29日 17:55 JST　研究用の設定と再集計の検算

- [設定と欠測の監査](analysis/RECORDS.md)で、001〜014の本試験13,547行の主要な設定を確認。基準版を一時ディレクトリに復元し、[選定した38ファイル](analysis/replayed.tsv)の正規化後の内容が再集計と一致した。015は開発・独立の計3,600件、016ではC02の432件と写真24枚・54方式の検索評価46,656件を保存済み出力から再計算した。新規推論は行っていない。
- 015・016の登録315設定から参照したプログラム209版は、206版がGit、3版が配布ZIPで一致。独立60枚とTUMで共通の登録46ファイル、007の追加2ファイルを含む[重み・投影器・実行環境の照合値](analysis/model-files.tsv)を保存。原本の所在と、マシンや実行条件の一致を別々に扱う。

### 2026年12月29日 18:23 JST　TUM Qwen再判定　オフィスまで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Qwenで直接生成が打ち切られたのは781枚。DINOの枠だけを候補として使うR3は、このうち781枚を再判定し、物体を残せたのは769枚、関係を残せたのは705枚。Qwenの再判定4方式、計3,596件のうち実送信は1,177件。打ち切りは4件で、出力上限のみ4件、文脈枠のみ0件、両方0件。
- QwenでR3とR4の双方に送信した118枚のうち、関係を残したのはR3で109枚、R4で110枚。送信内容が同じ104件で、本文も一致したのは104件。物体名・関係の正誤は未評価。

### 2026年12月29日 19:11 JST　TUM Qwen再判定　戸棚1まで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Qwenで直接生成が打ち切られたのは788枚。DINOの枠だけを候補として使うR3は、このうち788枚を再判定し、物体を残せたのは776枚、関係を残せたのは712枚。Qwenの再判定4方式、計4,220件のうち実送信は1,564件。打ち切りは4件で、出力上限のみ4件、文脈枠のみ0件、両方0件。
- QwenでR3とR4の双方に送信した267枚のうち、関係を残したのはR3で180枚、R4で168枚。送信内容が同じ156件で、本文も一致したのは156件。物体名・関係の正誤は未評価。

### 2026年12月29日 19:46 JST　TUM Qwen再判定　戸棚2まで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Qwenで直接生成が打ち切られたのは792枚。DINOの枠だけを候補として使うR3は、このうち792枚を再判定し、物体を残せたのは780枚、関係を残せたのは716枚。Qwenの再判定4方式、計4,740件のうち実送信は1,868件。打ち切りは4件で、出力上限のみ4件、文脈枠のみ0件、両方0件。
- QwenでR3とR4の双方に送信した393枚のうち、関係を残したのはR3で261枚、R4で226枚。送信内容が同じ186件で、本文も一致したのは186件。物体名・関係の正誤は未評価。

### 2026年12月29日 20:31 JST　TUM Gemma再判定　机1まで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Gemmaで直接生成が打ち切られたのは5枚。DINOの枠だけを候補として使うR3は、このうち5枚を再判定し、物体を残せたのは5枚、関係を残せたのは5枚。Gemmaの再判定4方式、計356件のうち実送信は159件。打ち切りは1件で、出力上限のみ1件、文脈枠のみ0件、両方0件。
- GemmaでR3とR4の双方に送信した64枚のうち、関係を残したのはR3で62枚、R4で60枚。送信内容が同じ0件で、本文も一致したのは0件。物体名・関係の正誤は未評価。

### 2026年12月29日 21:09 JST　TUM Gemma再判定　机2まで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Gemmaで直接生成が打ち切られたのは9枚。DINOの枠だけを候補として使うR3は、このうち9枚を再判定し、物体を残せたのは9枚、関係を残せたのは9枚。Gemmaの再判定4方式、計732件のうち実送信は309件。打ち切りは1件で、出力上限のみ1件、文脈枠のみ0件、両方0件。
- GemmaでR3とR4の双方に送信した118枚のうち、関係を残したのはR3で113枚、R4で114枚。送信内容が同じ0件で、本文も一致したのは0件。物体名・関係の正誤は未評価。

### 2026年12月29日 23:54 JST　TUM Gemma再判定　机3まで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Gemmaで直接生成が打ち切られたのは44枚。DINOの枠だけを候補として使うR3は、このうち44枚を再判定し、物体を残せたのは44枚、関係を残せたのは44枚。Gemmaの再判定4方式、計2,124件のうち実送信は876件。打ち切りは1件で、出力上限のみ1件、文脈枠のみ0件、両方0件。
- GemmaでR3とR4の双方に送信した325枚のうち、関係を残したのはR3で320枚、R4で313枚。送信内容が同じ0件で、本文も一致したのは0件。物体名・関係の正誤は未評価。

### 2026年12月30日 04:13 JST　TUM Gemma再判定　オフィスまで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Gemmaで直接生成が打ち切られたのは84枚。DINOの枠だけを候補として使うR3は、このうち84枚を再判定し、物体を残せたのは83枚、関係を残せたのは82枚。Gemmaの再判定4方式、計3,596件のうち実送信は1,629件。打ち切りは1件で、出力上限のみ1件、文脈枠のみ0件、両方0件。
- GemmaでR3とR4の双方に送信した570枚のうち、関係を残したのはR3で558枚、R4で554枚。送信内容が同じ0件で、本文も一致したのは0件。物体名・関係の正誤は未評価。

### 2026年12月30日 04:45 JST　TUM Gemma再判定　戸棚1まで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Gemmaで直接生成が打ち切られたのは87枚。DINOの枠だけを候補として使うR3は、このうち87枚を再判定し、物体を残せたのは86枚、関係を残せたのは85枚。Gemmaの再判定4方式、計4,220件のうち実送信は1,913件。打ち切りは1件で、出力上限のみ1件、文脈枠のみ0件、両方0件。
- GemmaでR3とR4の双方に送信した616枚のうち、関係を残したのはR3で588枚、R4で597枚。送信内容が同じ0件で、本文も一致したのは0件。物体名・関係の正誤は未評価。

### 2026年12月30日 05:07 JST　TUM Gemma再判定　戸棚2まで

- [実写の再判定](../reproduce/inventory/direct-replies/tum/rechecks/README.md)。Gemmaで直接生成が打ち切られたのは89枚。DINOの枠だけを候補として使うR3は、このうち89枚を再判定し、物体を残せたのは88枚、関係を残せたのは87枚。Gemmaの再判定4方式、計4,740件のうち実送信は2,115件。打ち切りは1件で、出力上限のみ1件、文脈枠のみ0件、両方0件。
- GemmaでR3とR4の双方に送信した640枚のうち、関係を残したのはR3で606枚、R4で619枚。送信内容が同じ0件で、本文も一致したのは0件。物体名・関係の正誤は未評価。

### 2026-12-30 05:07:07 JST　工程472で実験を区切り、分析へ移行

- 共通リストは472件完了。実行器の終了と次の第473工程の開始前の保留を確認。残り1,382件は保留。分析者は[分析の入口](analysis/README.md)へ進み、初期計画を根拠に実験を再開しない。
- [TUMの最終記録](../reproduce/inventory/direct-replies/tum/closed/README.md)は6収録1,185枚。説明・直接生成4,740件と再判定3,983件を追加。再判定の未送信は5,497件。検出・後処理の10,665件を含めて計19,388件に開始、終了、処理秒数がある。条件を独立標本や手動の正解判定として扱わない。
- 最初の起動から停止前の成功まで約48.22時間。最初の起動はQwenの処理後に空き容量の検査で中断。再開後のQwenの追加送信は0件。サーバー起動待ち4回で約34.938秒。所要時間の範囲、時計の補正、入出力を照合する手順を[研究用の記録](analysis/RECORDS.md)に追記。
