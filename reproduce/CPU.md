# CPUで静止画の36方式を推論し直す

[1枚の検算](ARCHIVES.md)は当時の応答を使います。このページでは同じ画像から新しい応答を生成し、[実験015の36方式](../experiments/015/conditions.tsv)を採点します。1枚でも物体候補の総当たりに多くの時間がかかります。まず動作だけを確かめたい場合は[短いCPUの例](README.md#元の写真からcpuで推論し直す)を使えます。

## 準備

Windows x64、Python 3.12を使い、リポジトリ直下から実行します。NVIDIA GPUは不要です。モデルと実行ファイルに合計約9.4 GiB、そのほかにライブラリ、推論出力、一時領域が必要です。[モデルの取得処理](models.py)は、既存ファイルも含めて指定したバイト数とSHA-256を照合します。取得後の推論はオフラインで動作します。

~~~powershell
py -3.12 -m venv .venv
$p = ".\.venv\Scripts\python.exe"
& $p -m pip install -r reproduce/requirements.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -m pip install -r reproduce/inference.txt
& $p -B -X utf8 reproduce/models.py D Q G cpu
& $p -B -X utf8 reproduce/cpu_still.py local-example --threads 4 --prepare-only
~~~

最後の行で、モデル、画像、設定、コードの照合値と出力先を固定します。最初の入力は[開発用画像](../experiments/003/images.jsonl)の先頭 `1d8e4b82ae2b7cf6` です。比較内容は[実験015の設計](../experiments/015/PLAN.md)と[判定基準](../experiments/015/EVALUATION.md)を参照してください。

## 実行、途中経過、再開

~~~powershell
& $p -B -X utf8 -u reproduce/cpu_still.py local-example --threads 4
~~~

別のPowerShellから進捗を確認できます。一部の関係判定は物体の検出後に初めて件数が決まります。表示される分母はその時点で登録された件数です。

~~~powershell
.venv\Scripts\python.exe -B -X utf8 reproduce/cpu_still.py local-example --status
~~~

停止後は同じラベル、条件、環境のまま実行コマンドを再度使います。処理済みの入出力を検査し、未処理の箇所から再開します。別条件や独立の繰り返しには新しいラベルを使ってください。記録は `.local/cpu-still/cpu-local-example/` に残ります。

~~~powershell
& $p -B -X utf8 reproduce/cpu_still.py local-example --verify
~~~

照合では保存した入力画像の識別情報、台帳記載ファイルのサイズとSHA-256、集計全体を確認します。得点の保存先は `repeat-score.json` です。試行ごとの `manifest.json`、`tasks.jsonl`、`attempts.jsonl`、`artifacts.jsonl`、`raw/` と `servers/` に元の設定、再試行、入力指示、生応答、検出配列、切り出し、起動ログを保存します。1枚あたりの正例は指定した関係1件であり、出力の全関係が正しい割合は求められません。

## 元の実験との対応

- [検出のCPU実装](cpu_dino.py)はD00の10個の単独語句を使い、DINOの推論を終えてプロセスを閉じます。候補の選別、QwenとGemmaへの指示、候補の組み合わせ、辺の向き、採点は元の015のコードを使います。
- [CPU用実行コード](cpu_still.py)は候補をQwen、Gemmaの順で作ります。そのままGemmaで関係を判定し、最後にQwenで関係を判定します。1プロセスあたり言語モデルは同時に1つだけです。途中で再開すると起動回数は増えることがあります。
- 同じ重みと指示でもCPUとGPU、ライブラリ、並列処理、実行順などで出力が変わります。物体候補が変われば後続の関係判定の数や入力も変わります。CPUの時間と件数はこの試行の実測として扱います。
- 既定は `--phase smoke` です。入力登録と実行の両方に `--phase dev8`、`--phase dev40`、`--phase test` のいずれかを指定することもできます。独立60枚には[画像の取得](ARCHIVES.md)の `restore.py test-images` が必要です。開発用でもこの入口は36方式の比較のみを扱い、D01〜D08など追加の検出比較は実行しません。

## 昔の応答で同じ要求を送れるか確認する

上記のPython環境に[検算用の依存ライブラリ](replay.txt)を追加して、1枚分のアーカイブを復元します。この検査ではモデルの重みを使いません。

~~~powershell
& $p -m pip install -r reproduce/replay.txt
& $p -B -X utf8 reproduce/restore.py smoke
& $p -B -X utf8 reproduce/check_cpu_replay.py
~~~

[照合テスト](check_cpu_replay.py)はDINOの10件の照会と保存した検出配列、Qwen・Gemmaへの972件のHTTP要求のSHA-256を照合します。保存された生応答を返す条件で、1,019件の処理、初回と採用時の36方式の採点、モデルの読み込み順、再開時の追加呼び出し0件を確認します。再計算用のフォルダーは一時的に作成して閉じます。
