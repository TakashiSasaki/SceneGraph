# 016 登録語ごとの再復号と検索上の取り違え

[結果と解釈](RESULTS.md) ｜ [入力の再現記録](reports/input_proof.json) ｜ [検索指標](reports/dev-v1/totals.csv) ｜ [処理時間](reports/locate-v1/latency.csv)

[既存の試験](../render_tracks/LEXICAL.md)に、登録語の再復号を使った日本語検索が既に含まれていた。元の lexical-v1 を唯一の検索対象として利用する。ここで新たに作ったのは、正解を読まない入力再現の検査、1位の候補の詳しい判定、条件ごとの変化、検索処理だけの所要時間。既存のグラフ、質問文、得点、順位、採点方法、実行台帳は変更していない。

## 比較範囲

- 合成した開発画像のみ。8場面 × 3配置 × 3時点 × 2視点で144枚。質問は各配置10問で240問。言い換えの240件を独立標本に加えない。
- R2-D、R2-low、box30-phrase25、box20-phrase25、box30-text35 の各方式で、検出のみと幾何的な包含関係を追加した場合を比較。通常は枠しきい値0.30、低しきい値は0.20。phrase25 は登録語内の最小トークン得点が最も高い1語を選び、0.25超で採用する。text35 は0.35で復号した文字列が登録語に一致した場合に採る。[再復号の定義](../render3d_eval/DINO_LOSS.md) を参照。
- [既存の検索器](../find_history.py) で I1 は種類、I2 から印字や色、I3 から親子関係、I4 から時系列を扱う。未対応の質問や候補がない質問も分母に入れる。追跡IDは検索器に渡さない。質問文と期限は同じまま。順位表は10条件 × 原文と言い換え × 240問 × 4索引で19,200行。

## 入力と採点の分離

1. verify_inputs.py が独立プロセスで [lexical_rank.build](../render_tracks/lexical_rank.py) を再実行する。実験016配下のPython open イベントを監視し、コード以外で読めるものを原画PNG、2実行の台帳・推論原本、正解を含まない追跡対照2ファイル、原文と別表現の設問に限定する。台本、画素マスク、正解物体ID、採点表、既存の検索順位はここでは開けない。これは指定コードでのファイルアクセス検査で、OS全体の隔離環境ではない。
2. 144枚と保存済み生得点720件を使い、入力記録、計画、グラフ、追跡、19,200件の順位、これらの照合ファイルが既存記録と全バイト一致することを要求する。各質問で、全コマに期限を指定した検索と、期限後を除いた検索の両方を実行し結果の完全一致を確認。結果に期限後のコマがないことも確認する。この検査に必要な情報は reports/input_proof.json に記録する。
3. outcomes.py は保存した検査記録と入力のハッシュを確認し、順位を再現してから台本とマスク対応を読む。従来の [採点](../render_tracks/lexical_score.py) の全件と集計を再計算し、元の search.json.gz と summary.json に照合する。集合は [訂正済みの1位フレーム](../render_set_order.py) で照合し、旧方式と順番が異なる問数を measurements/set-order-v1.json に合わせる。
4. latency.py は順位の一致検査後に、入力済みのグラフと設問を使い locate の呼出だけを3回ずつ測る。順序は各回で固定乱数により並べ替える。各応答は採点せず元順位の同じ項目へ照合する。計時に画像読込、検出、再復号、グラフ作成、採点、ネットワーク通信は含まない。再照合時は環境負荷で変わる時間値自体の再現を要求せず、19,200件の入力順位と保存した57,600回の測定値から集計を再現する。

## 出力列

- [totals.csv](reports/dev-v1/totals.csv) の各行は条件、表現、索引の組。物品の120問は品名・別名・印字・経路・最終確認の各24問。item_1 は許容個体かつ種類が一致、physical_target は許容個体との位置対応、kind_right は1位の対応物体に対する種類一致。種類だけ合う別個体を item_1 には含めない。item_3 は上位3件以内の該当問数。
- head_correct、head_target_misnamed、head_other_same_kind、head_other_kind、head_lost_assignment、head_no_overlap、head_unknown、head_unsupported は相互排他的。順に対象一致、対象に異なる種類、別個体で同種、別個体で異種、競合で対応が取れない、IoU 0.5以上の対応候補なし、不明、索引の機能外。misdirected は種類の誤りまたは別個体が確認できた場合のみ。unassigned は競合と対応候補なし。これらを実際の利用者への断定や誤案内の人手判定と区別する。
- when_1 は累計の対象＋時刻一致。最終確認以外では時刻を追加制約にしない。last_correct は最終確認24問の1位で、対象の同定と、その物体を期限内に最後に直接見られた画素時刻の両方を満たす。late_miss は1位の同定が合っていても時刻が古い場合。親の採点は対象と時刻が合うものに限る。parent_1 は直接の親と関係が合う件数、wrong_parent は直接の親を別個体に接続したか関係が誤った件数。親枠なし、親を対応付けられない場合は分ける。exact_1 は部屋から対象までの全物体・全関係・時刻が一致。
- sets_* は一覧・集計48問、move_* は移動24問。move_endpoint_items は移動の両端に対象＋種類がそろった件数で、両端の完全経路を要する move_endpoint_paths と分ける。uncertain_* は確証のない48問。gap・closed・absence_check も内訳を記録。ここでの unknown は保留であり正答率を算出しない。
- [transitions.csv](reports/dev-v1/transitions.csv) は同じ設問での1位判定の移り変わり。[changes.jsonl.gz](reports/dev-v1/changes.jsonl.gz) は15比較 × 2表現 × 4索引で、指標ごとの増減と設問IDを記録。[questions.jsonl.gz](reports/dev-v1/questions.jsonl.gz) は全件に対する判定の根拠。元の [検索順位](../render_tracks/reports/lexical-v1/ranks.json.gz) と condition、form、level、id で接続できる。
- [latency.csv](reports/locate-v1/latency.csv) は各問3回の中央値を240問分集計した中央値と95パーセンタイル。samples.json.gz の添字は上記検索順位に対応し単位はナノ秒。

## 再現

プロジェクト直下で、既存の開発データと保存済み得点のみを用いる。新規ファイルを作成する場合だけ verify_inputs.py、outcomes.py、latency.py に --save を付ける。既存ファイルは上書きしない。CPUで逐次実行できる。

~~~powershell
$env:PYTHONUTF8='1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$p='.local/sgg-env/Scripts/python.exe'
$d='experiments/016/render_phrase'
& $p -B "$d/test_outcomes.py" -v
& $p -B "$d/verify_inputs.py"
& $p -B "$d/outcomes.py"
& $p -B "$d/latency.py"
~~~

既存の7テスト、再復号と順位、採点、上位入れ替わり、競合を除いた先頭単独の検査は [元の再現手順](../render_tracks/LEXICAL.md) でも実行して一致を確認した。
