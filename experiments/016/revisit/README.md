# 静止画で同じ配置を撮り直した場合の追加試験

[撮影条件と仮説](PLAN.md)　[採点規則](MEASURES.md)　[事前登録](registration.json)

画像単独でGrounding DINO Tinyの出力を調べる。棚、密集箱、部屋、机、本棚、倉庫、複数箱、多段の入れ子で各20枚。固定したカメラでの物体の移動と、物を動かさない視点変更を区別する。初回48枚は従来の合成と共通。独立試験の追加標本として数えない。

## 手元での再集計

リポジトリ直下でPowerShellを使う。画像と推論の原本はローカルにあり、Gitの小さな台帳だけでは照合できない。登録した配置とBlender実行ファイルのハッシュ、モデルの重みも確認する。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$x = 'experiments/016/revisit'
& $p -B -X utf8 -m unittest discover -s $x -p 'test*.py'
& $p -B -X utf8 -u "$x/render.py" verify
& $p -B -X utf8 -u -X faulthandler "$x/start_cpu.py" score
& $p -B -X utf8 "$x/track_infer.py"
& $p -B -X utf8 "$x/track_score.py"
~~~

集計前に `experiments/016/.local/revisit-v1` の画像・マスク・EXR・台帳を照合する。次に `experiments/016/runs/cpu2-revisit-v1` の要求をたどり、保存された生テンソルから毎回ラベル、枠、統合、関係を再計算する。記録された応答が欠けていれば停止する。再集計ではモデルの推論をやり直さない。

## 初回実行と中断後の再開

1. 既存の `render3d-v2` にT0の原本が必要。同一の処理が動いていないことを確認する。`& $p -B -X utf8 -u "$x/resume.py"` は登録済みの112枚のうち未描画だけを通常の起動環境のBlenderで作成。CyclesはCPU、4スレッド、6サンプル、GPUノイズ除去なし。完了済みは照合のみ。中断時の画像とEXRが片方だけなら上書きせず保存場所とログを確認する。
2. `render.py verify` の成功後に `& $p -B -X utf8 -u "$x/detect.py" plan`、続けて `& $p -B -X utf8 -u "$x/retake_evidence.py"` で、最初の推論前に1,440行と未着手を照合。後者は開始後には意図的に失敗する。
3. 初回・再開とも `& $p -B -X utf8 -u -X faulthandler "$x/start_cpu.py" detect`。CPU版の共通ロックを使い、重みはローカルの既存版を使う。背景で進むGPUキューに登録しない。
4. 終了後、初回に限って `& $p -B -X utf8 -u -X faulthandler "$x/start_cpu.py" score --save`。続いて `track_infer.py --save`、`track_score.py --save` の順で保存する。再計算で全表をバイト単位で照合する。元の記録は変更しない。

12月19日の復旧ではBlenderの起動時のアクセス違反が2回あった。環境変数と優先度の追加指定を外し、1回の描画を4枚から12枚にして再開。どの変更が効いたかは未特定。既存の本棚写真を使った復号の予行では、ライブラリ読み込み中にもアクセス違反を観測。以前のCPU実験と同じくPyTorch、Transformersの順で先に読み込むと、写真1枚の5要求から元の4方式を再現できた。描画、予行、対象160枚の本実行の失敗を区別する。

## 検出の中断と追跡の再生

今回の本実行では開始記録より前の読込失敗が1回。その後の推論で2回、別の箇所でWindowsのアクセス違反が発生。初めの2回の推論プロセスはどちらも起動約94秒で停止した。D/vst01_00000001/4、D/vst01_00000003/4 は最初の試行を interrupted として保存し、同一画像、同一語、同一モデルで再試行に成功した。ログは `.local/revisit-v1-detect-01.log` から `-04.log`。CPUの前回実験に合わせ、ライブラリの読込後、推論開始前に対象プロセスだけでCPU使用を指定する。登録済みのスクリプト・環境・要求内容は変えず、2スレッドとCUDA未初期化を検査する。ドライバーやOSの設定変更は行っていない。

[追跡の比較計画](ASSOCIATION.md)と[全割当](track_plan.json)も検出前に固定。検出の照合後、正解や物理IDを参照しない `track_infer.py` を実行する。追跡結果から、各時点の写真での物体との対応を `track_score.py` で評価する。T1での検出がない場合にT0からT2まで同じ物をつなぎ直せたかは、T1で使用した全景・近景の組合せごとに分母を作り直す。
