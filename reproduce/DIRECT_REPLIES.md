# 説明文とグラフの直接生成をGitの記録から再計算する

TUMの全6収録については、[実行の末尾と再判定までの復元手順](inventory/direct-replies/tum/closed/README.md)から設定、入力、応答、秒数を照合できます。

[結果と表の一覧](inventory/direct-replies/README.md) ｜ [条件と制約](inventory/direct-replies/PROTOCOL.md) ｜ [元の424枚の追試](inventory/response-time/README.md) ｜ [全結果](../catalog/README.md)

## 画像を復元する前に本文と時間を検算する

Windows PowerShell、Git、Python 3.12を使った例です。1つの作業用フォルダーにまとめます。画面だけを読む場合は、[応答の比較用HTML](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/view.html)を保存し、ブラウザーで開けます。

~~~powershell
git clone --depth 1 --filter=blob:none --no-checkout --branch master https://github.com/TakashiSasaki/SceneGraph.git direct-check
Set-Location direct-check
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
'sparse-response','sparse-k2' | ForEach-Object { Get-Content -Encoding ascii "reproduce/$_.txt" } | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv/Scripts/python.exe'
& $p -B -X utf8 -S reproduce/test_direct_inventory.py -q
& $p -B -X utf8 -S reproduce/direct_inventory.py
& $p -B -X utf8 -S reproduce/direct_view.py
~~~

この操作で応答ファイルと試行記録の対応、画像ごとの説明文とグラフの組、本文の重複、警報、経過時間を集計し、保存した表と画面を照合します。グラフだけの件数に説明文や候補再判定の応答を加えません。

## 本文を1件取り出す

主に見る表は [matches.tsv](inventory/direct-replies/matches.tsv) の `first` と `other`、[repeat.tsv](inventory/direct-replies/repeat.tsv) の `prior` と `attempt` です。表のIDを下の例の文字列と置き換えます。例はQwenが自己関係の後で10個の物体を生成した机のコマです。

~~~powershell
& $p -B -X utf8 -S reproduce/direct_inventory.py --body 69c6c73e88f54082b4338670cdc95d9a
~~~

同じ画像で他の条件を探すときは、比較画面を開き、検索欄に試行IDを入れます。「比較する応答」で同じコマ、同じ画像の別試行、同じ本文が出た別の画像を選べます。画面から保存できるのは選択した生成本文です。要求や計時情報は `raw_file` のパスで示す圧縮JSONLにあります。

## 要求と応答の解釈まで確認する

保存された応答を元の処理で解釈し直し、物体・関係・エラー理由と、反復の警報が最初に出る位置を検査します。

~~~powershell
& $p -m pip install -r reproduce/perception.txt
& $p -B -X utf8 reproduce/direct_inventory.py --validate
~~~

これは保存済みの記録のCPU検算です。元の画像・応答を復元する場合は [424枚の各実行](inventory/response-time/README.md)、[60枚の箱](BOX_HISTORY.md)、[288枚の合成図](DIAGRAM_TRIALS.md)を参照してください。モデルへの要求のハッシュは同じ方式内で比べます。モデルは別サーバーに読み込み、要求本体のモデル名は共通なので、モデルの判別には `condition` と生の応答に記録されたモデル名を使います。

## 長い実写映像の進行中の記録を扱う

TUMの1,185コマは、先の755枚とは別のグループとして収録単位で扱います。[元のコマと検出器](K2.md)の照合に加え、手元で実験を実行している場合には以下で進行中の記録を読み取れます。モデルへの追加要求は発生しません。

~~~powershell
& $p -B -X utf8 -S reproduce/tum_direct.py Q --status
& $p -B -X utf8 -S reproduce/tum_direct.py G --status
~~~

`matched` は同じコマで2応答がそろった枚数です。末尾まで保存されていない行は読み飛ばします。開発機で記録を固定する際は、終了済みの収録数とモデルを指定し、`--capture --write` で画像と送信データや試行の開始・終了を照合します。別の実験の上書きや稼働中ログの編集は行いません。

## 公開したTUMのコマを後から確かめる

[公開済みの収録と元の記録](inventory/direct-replies/tum/Q/README.md)で対象を確認してください。下の `$n` は終了済みの収録数です。Gitで取得した試行ID、要求、応答、解釈後の枠を照合するには、先の手順で `sparse-response` と `sparse-k2` をチェックアウトし、`perception.txt` をインストールしてから実行します。1本目の89枚を使う例です。

~~~powershell
$n = 1
& $p -B -X utf8 reproduce/test_tum_frame_view.py -q
& $p -B -X utf8 reproduce/tum_direct.py Q --through $n --validate
& $p -B -X utf8 -S reproduce/direct_view.py --tum Q --through $n
& $p -B -X utf8 reproduce/tum_frame_view.py Q --through $n
& $p -B -X utf8 -S reproduce/tum_direct.py Q --through $n --body fffaf185bc874cb2b1b3f85cada25e7a
~~~

`tum_frame_view.py` は応答の本文を再解釈し、DINOの標準検出と一対一の対応を再計算します。上の検算ではHTMLに収録した画像を使います。元の動画から各画像と要求の一致まで確かめる場合は、さらに以下を実行します。2本目以降で使う動画5本は `k2-videos-tum` に入っています。

~~~powershell
$clips = @('freiburg1_desk', 'freiburg1_desk2', 'freiburg2_desk', 'freiburg3_long_office_household', 'freiburg3_cabinet', 'freiburg3_cabinet_validation')
& $p -B -X utf8 -S reproduce/restore.py --link 016-requery-media
if ($n -gt 1) { & $p -B -X utf8 -S reproduce/restore.py --link k2-videos-tum }
$clips | Select-Object -First $n | ForEach-Object { & $p -B -X utf8 reproduce/k2_media.py tum --clip $_ --store }
& $p -B -X utf8 reproduce/tum_direct.py Q --through $n --validate --pixels
& $p -B -X utf8 reproduce/tum_frame_view.py Q --through $n --pixels
~~~

この場合はPNGのバイト列と画素、送信内容のハッシュ、表示用JPEGも照合します。JPEGの生成には指定版のPillowを使います。[動画からの入力復元と検出器の別試行](K2.md)に映像の出典と利用条件が記載されています。

### 独立した推論を行う

先にCPUのみで元の採点を照合できます。新しい応答を得るには、次に[推論環境の準備](README.md)を済ませ、CUDA用Pythonを `$gpu` に設定してください。

~~~powershell
& $p -B -X utf8 reproduce/repeat_tum_direct.py inputs Q --through $n
& $p -B -X utf8 reproduce/repeat_tum_direct.py check Q --through $n
& $gpu -B -X utf8 reproduce/models.py D Q G runtime
& $gpu -B -X utf8 reproduce/repeat_tum_direct.py run Q --through $n --label trial01
& $p -B -X utf8 reproduce/repeat_tum_direct.py score Q --through $n --label trial01
~~~

実行名は試行ごとに `trial01` から変更します。結果は `.local/tum-direct-repeats/tum-q-1-trial01/analysis/` に出ます。1は収録数です。新しい推論はQwenの説明とグラフを同じサーバーで実行します。共通計画で登録した検出など他の処理は未実行のまま残ります。採点時は対象の要求と入力を照合し、応答の一致・不一致を1件ずつ記録します。

検証は公開された応答からの計算、元の要求内容、試行の出力先と実行段階のテストまでです。上の独立したGPU推論をもう一度実行した結果は含めていません。

### DINOなどの候補を固定して再判定だけをやり直す

[再判定の比較方法](inventory/direct-replies/tum/PAIRS.md)にあるTUM予備実験6枚の例です。QwenかGemmaに送った画像、候補の順番と座標、指示、出力形式、生成設定をそろえます。元の48件のうち、前段が失敗して送信しなかった21件は除外します。対象の27件はQwen 13件とGemma 14件です。R3はDINO、R4は対象モデルとDINO、R6-noDは両モデル、R6-withDは両モデルとDINOから候補を作ります。

1. 上の環境でまず `check` を実行すると、公開された前段の検出結果から候補の統合と要求の生成をやり直せます。画像データは不要です。
2. 画像も検査する場合は、上の復元手順で `$n = 6` として6収録のPNGをそろえます。`inputs` では送信時の画像を含む要求全体を照合します。テストのうちHTTP応答を扱うものは、この6枚がそろっているときに実行されます。保存済みの応答を使い、GPUを使いません。

~~~powershell
& $p -B -X utf8 reproduce/repeat_tum_recheck.py check Q --pilot
& $p -B -X utf8 reproduce/repeat_tum_recheck.py check G --pilot
& $p -B -X utf8 reproduce/repeat_tum_recheck.py inputs Q --pilot
& $p -B -X utf8 reproduce/repeat_tum_recheck.py inputs G --pilot
& $p -B -X utf8 reproduce/test_repeat_tum_recheck.py -v
~~~

3. 独立した再推論には上記のGPU環境を使います。最小の例はQwenで机1の300番に対してDINOから再判定する1件です。既に復元した画像と公開された候補があるため、この例で必要なモデルはQwenとその画像用の重みです。

~~~powershell
& $gpu -B -X utf8 reproduce/models.py Q runtime
$take = @('Q','--pilot','--condition','R3-Q','--frame','freiburg1_desk:00000300','--label','trial01')
& $gpu -B -X utf8 reproduce/repeat_tum_recheck.py run @take
& $p -B -X utf8 reproduce/repeat_tum_recheck.py score @take
~~~

- モデルごとにすべての送信済み要求を試すには `--condition` と `--frame` を外してください。Gemmaは `models.py G runtime` で準備し、モデルを `G` にします。候補統合からモデルに送った内容が同一になる別条件も、元の試行どおりに別々に送信します。
- 本実験では、再判定の公開済み収録だけを `--pilot` の代わりに `--sequence 1` や `--sequence 1 2` のように指定します。複数収録でも同一モデルの起動は1回です。異なる試行には違うラベルを付けます。同じラベルと条件で再開すると完了済みを飛ばします。
- 例の出力は `.local/tum-recheck-repeats/verify-q-trial01/` です。`raw/` に入力・応答、`analysis/paired.tsv` に元と新規の応答ID、本文一致、採用数、出力長と停止箇所が残ります。候補の検出からやり直す場合は[検出器の別試行](K2.md)と直接生成の比較も行ってください。ここで再現する範囲は、同じ候補を与えたときの再判定です。
- 公開前の確認では、実際に送った内容を復元し、27件の保存済み応答を元のHTTPクライアントと解釈処理に通して、本文と停止区分、トークン数、物体数、関係数を照合しました。新たにGPUで生成した応答が同じになるかは未確認です。

## 生成が止まった理由を検算する

[7件を選んだ画面](inventory/generation-stops/cases.html)と[停止理由の内訳](inventory/generation-stops/README.md)を、上のGitチェックアウトから再作成できます。最初の3つは標準ライブラリだけで動きます。3つ目の試行IDは、[打ち切りの表](inventory/generation-stops/cuts.tsv)の `attempt` と置き換えられます。

~~~powershell
& $p -B -X utf8 -S reproduce/test_generation_limits.py -q
& $p -B -X utf8 -S reproduce/generation_limits.py
& $p -B -X utf8 -S reproduce/generation_limits.py --body 7f8426e667a04afe8b253fc6e49172e7
& $p -B -X utf8 reproduce/generation_limits.py --validate
~~~

最後の `--validate` は `perception.txt` が必要です。さらに上の復元手順で `$n = 3` としてTUMの最初の3本からPNGを作った場合、`--pixels` を付けると329枚の画像と送信内容も照合できます。合成図の画像は[合成図の追試手順](DIAGRAM_TRIALS.md)で別に確かめます。`--capture` は開発機に元の実行記録がある場合に限り使います。通常の公開資料の検算では新しい推論は行いません。

[連番の自己関係の比較](inventory/generation-stops/FOLLOWUP.md)は、同じデータで以下のように検算できます。入力順の先頭329枚だけを使います。後のコマを含む収録別の結果とは重ねて数えません。

~~~powershell
& $p -B -X utf8 -S reproduce/test_tum_stops.py -q
& $p -B -X utf8 -S reproduce/tum_stops.py --prefix
& $p -B -X utf8 reproduce/tum_stops.py --prefix --validate
~~~

## 物体IDだけが違う行を検算する

[オフィスと机での比較画面](inventory/generation-stops/node-copies.html)と[記録の内訳](inventory/generation-stops/through-4/node-summary.tsv)を確認します。最初の2つは標準ライブラリだけで動きます。3つ目のコマンドは `perception.txt` をインストールし、元の応答を再解釈して公開サムネイルから比較画面も検算します。

~~~powershell
& $p -B -X utf8 -S reproduce/test_node_copies.py -q
& $p -B -X utf8 -S reproduce/node_copies.py --through 4
& $p -B -X utf8 reproduce/node_copies.py --through 4 --validate --view
& $p -B -X utf8 -S reproduce/tum_direct.py Q --through 4 --body d055a780ab9d47f0ba0b05346b715d25
~~~

最後の例は、75種類のIDのうち65種類が1か所の同じ記録になった生成本文です。元の画像と送信内容も確かめる場合は、上のTUM復元手順で `$n = 4` とします。

## TUMの開始と終了の時刻が前後したときの検算

[Qwenで観測したWindowsの時刻補正](inventory/direct-replies/tum/Q/clock-steps.tsv)は、システムイベント `Microsoft-Windows-Kernel-General` のイベントID 1から、該当する試行IDと処理名に、補正前後のUTCと変化量だけを対応づけたものです。先に終了の記録が現れていないことを元の試行記録の行順で確かめ、所要時間の集計には [元の計時処理](../experiments/015/sg_log.py)の `perf_counter` による `duration_s` を使います。UTCを修正して書き戻したり、記録された秒数を短縮したりしていません。

例えば戸棚の `R0-Q/freiburg3_cabinet_00000239` は開始が20時10分34.499423秒、終了が20時10分33.699118秒（2026年12月28日 UTC）です。途中に約3.155秒の時計の戻りがありました。補正前までと補正後からの区間を足すと約2.355秒で、呼び出し本体の2.329秒と前後の処理約0.026秒に分かれます。机3とオフィスでも各1件に同様の差がありました。

時計が後退した場合、またはUTCの差が記録した処理秒数より0.15秒を超えて短い場合は、補正の根拠なしには検算を通しません。時刻補正がある行は試行、処理名、補正前後と各区間の位置、ミリ秒値、補正後の所要時間を検査します。誤った時刻の受け入れを防ぐため、補正後に残る差は計時・保存前後の処理として−0.002秒から1秒に限定します。正確な時刻が分からない場合に生成時間を推測する処理は行いません。

## TUMのQwen全6収録で上限と物体名を検算する

[TUMの1,185枚](inventory/direct-replies/tum/Q/README.md) ／ [どの制限で止まったか](inventory/generation-stops/README.md#実写1185枚の集計) ／ [IoU別の照会語と物体名](inventory/direct-replies/tum/Q/through-6/names.tsv)

最初の4コマンドは保存済みの応答を使います。標準ライブラリで検算できます。後半の3コマンドは `perception.txt` の環境で実行します。GPUとモデルの再起動は不要です。`--write` を付けなければ、既存の表との差があったときに失敗します。

~~~powershell
& $p -B -X utf8 -S reproduce/test_tum_stops.py -q
& $p -B -X utf8 -S reproduce/tum_direct.py Q --through 6
& $p -B -X utf8 -S reproduce/tum_stops.py --through 6
& $p -B -X utf8 -S reproduce/node_copies.py --through 6
& $p -B -X utf8 reproduce/test_tum_pairs.py -q
& $p -B -X utf8 reproduce/tum_stops.py --through 6 --validate
& $p -B -X utf8 reproduce/tum_names.py Q --through 6
~~~

`overall.tsv` は同じ入力画像に対する説明文とグラフの両方を数えます。反復の形を確かめるには `frames.tsv.gz` の `graph_id` と `node-runs.tsv.gz` の `attempt` を結び、原文に戻ります。警報の記録は `overall-alerts.tsv`、DINOの複数の候補は `candidates.tsv.gz` にあります。予備6枚を別標本として追加しません。

## 写真・合成画像755枚の打ち切りと連番を検算する

[調べた結果と対象](inventory/generation-stops/direct/README.md)にある最初の3,020応答と再実行68応答を公開データから読み直します。上記の直接生成の検算に使ったチェックアウトで、リポジトリ直下から次を実行してください。標準ライブラリだけでも表・画面と完全一致するかを検査できます。

~~~powershell
python -B -S reproduce/test_direct_stops.py
python -B -S reproduce/direct_stops.py
python -B -S reproduce/direct_patterns.py
python -B -S reproduce/direct_cases.py
~~~

実験016の認識用依存パッケージを入れた環境では `python -B reproduce/direct_patterns.py --validate` も実行できます。グラフ1,510件で、JSONが途切れていても完成した物体だけを取り出し、元の判定処理と比較します。推論は行いません。公開したサーバー表は実行時の設定値と設定ファイルのハッシュです。`--capture` は元の実行ディレクトリを持つ環境でその値を再照合するときだけ使用します。
