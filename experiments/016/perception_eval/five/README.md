# 提示語を5語にそろえた Grounding DINO の対照

[事前計画](PLAN.md) を 46b2964b、[登録](registration/config.json) と [実行器](run_five.py) を ad829c20 で固定した。正解や既存の成績は参照していない。ここでの実施範囲は入力の再照合・登録と CPU の模擬テストまで。新条件の測定と評価は後続工程とする。

|照会方法|画像ごとの語彙数|画像ごとの要求数|620コマの要求数|
|---|---:|---:|---:|
|既存 single|5|5|3,100|
|今回 five|5|1|620|
|既存 grouped|50|5|3,100|

single と five は、同じ5語を個別に与えるか、連結するかを比べる。連結すると語の文脈、トークンの位置、モデルの呼び出し回数も変わる。この比較だけでそれぞれの要因を切り分けることはできない。grouped は提示語の総数も異なる。

## 方法

登録時に [元の入力と実装](../detect.py) をハッシュで照合した。元の620コマについて画像バイト列、ID、時刻、寸法、順序、モデル資産の一致を検査する。元の5語を半角空白で結合し、末尾のピリオドも含めた `book. bag. box. bottle. pen.` を1回だけ送る。画像ごとの [要求台帳](registration/tasks.jsonl) と [出力予定](registration/predictions.jsonl) を別に保管した。登録の job は `f3ab4b97a296e623f1b709ae710db8a8776cdc13fb3d2741afedf5d5116fb3fb`。

1回の保存応答から five-30（得点0.30超）と five-20（得点0.20超）の2条件を導出する。どちらも元の文字閾値0.25と復号された登録名、同名の重複抑制、幾何推定を使う。低得点の枠が画像にあっても、該当する文字列を復号できなければ候補には入らない。幾何推定の辺だけで実際の容器内にあると確定できない。

## 実行方法

リポジトリ直下で実行する。登録済みなので freeze の再実行は不要。check は元の画像と登録・重み・実装を再照合する。テストは人工応答を一時領域で使い、元の登録のみ参照する。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$x = 'experiments/016/perception_eval/five/run_five.py'
& $p -B $x check
& $p -B experiments/016/perception_eval/five/test_five.py -v
~~~

実測時は以下の順に実行する。**D のみ GPU を使う。** 共有ロックと専用の書き込みロック、元の処理系を使用する。D は中断後に同じコマンドで再開できる。キャッシュによるフレーム間の応答共有は無効。

~~~powershell
& $p -B $x D
if ($LASTEXITCODE -ne 0) { throw '検出の実行失敗' }
& $p -B $x derive --save
if ($LASTEXITCODE -ne 0) { throw '保存応答の照合または導出失敗' }
& $p -B $x derive
~~~

## 保存と検証

- このフォルダ内の .local/runs/five-v1/ に要求台帳、試行・成果物の記録、各試行の input.json と output.json、成功時の raw.npz を保管する。各コマの要求IDは `D/five/<id>/0`。
- derive は毎回、全試行の原ファイルと台帳を照合する。選択した成功応答について、[原配列からのCPU再生](../../objects_replica/record/reconstruct.py) でトークン、スコア、座標、文字閾値0.15・0.25・0.35の復号を照合する。浮動小数の差は既存実装の許容範囲で検査し、同点時の並びに元の得点を保持する。生応答と復号結果から得た候補・履歴・辺の完全一致を求める。
- --save は新規ファイルを保存し、既存ファイルに違いがあれば停止する。通常の derive は再照合のみ。未完了の要求があれば出力を生成しない。再試行を終えた失敗は両条件とも upstream_failed。成功時には候補0件も ok として残す。
- predictions/candidates.jsonl.gz は既存の `clip,frame,id,t_us,condition,status,requests,nodes,trace,edges` の各フィールドを持つ。画像ごとに five-30、five-20 の順で計1,240行。predictions/attempts.jsonl.gz と predictions/receipt.json は元と同じ形式。receipt の seconds は全試行で記録された時間の合計で、中断して時間の記録がない試行は加算しない。
- 再照合と同時に候補を取得する場合は、このディレクトリを Python の検索パスに追加して `import run_five as f`、`cfg, jobs = f.config()`、`rows = f.derive(cfg, jobs)` と実行する。元の採点に混ぜる前に画像IDと時刻を照合する。

7件のテストで登録済みの件数と語順、人工の生配列からの復号、1要求から2条件の生成、同じ画像の別時点での独立処理、中断後の再開、0件と失敗の区別、復号名や配列の改変検出、保存済み結果の保護を確認した。
