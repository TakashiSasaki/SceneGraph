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
& $p -B -X utf8 -u -X faulthandler "$x/retake_score.py"
~~~

集計前に `experiments/016/.local/revisit-v1` の画像・マスク・EXR・台帳を照合する。次に `experiments/016/runs/cpu2-revisit-v1` の要求をたどり、保存された生テンソルから毎回ラベル、枠、統合、関係を再計算する。記録された応答が欠けていれば停止する。再集計ではモデルの推論をやり直さない。

## 初回実行と中断後の再開

1. 既存の `render3d-v2` にT0の原本が必要。同一の処理が動いていないことを確認する。`& $p -B -X utf8 -u "$x/resume.py"` は登録済みの112枚のうち未描画だけを通常の起動環境のBlenderで作成。CyclesはCPU、4スレッド、6サンプル、GPUノイズ除去なし。完了済みは照合のみ。中断時の画像とEXRが片方だけなら上書きせず保存場所とログを確認する。
2. `render.py verify` の成功後に `& $p -B -X utf8 -u "$x/detect.py" plan`、続けて `& $p -B -X utf8 -u "$x/retake_evidence.py"` で、最初の推論前に1,440行と未着手を照合。後者は開始後には意図的に失敗する。
3. 初回・再開とも `& $p -B -X utf8 -u -X faulthandler "$x/detect.py" run`。CPU版の共通ロックを使い、重みはローカルの既存版を使う。背景で進むGPUキューに登録しない。
4. 終了後、初回に限って `& $p -B -X utf8 -u -X faulthandler "$x/retake_score.py" --save`。再計算で全表をバイト単位で照合する。元の記録は変更しない。

12月19日の復旧ではBlenderの起動時のアクセス違反が2回あった。環境変数と優先度の追加指定を外し、1回の描画を4枚から12枚にして再開。どの変更が効いたかは未特定。既存の本棚写真を使った復号の予行では、ライブラリ読み込み中にもアクセス違反を観測。以前のCPU実験と同じくPyTorch、Transformersの順で先に読み込むと、写真1枚の5要求から元の4方式を再現できた。描画、予行、対象160枚の本実行の失敗を区別する。
