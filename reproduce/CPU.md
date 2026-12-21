# CPUで静止画の36方式を推論し直す

[実際にCPUでやり直した結果と検算手順](results/CPU.md)を掲載しています。記録を復元して比較するだけなら基本のPythonライブラリで実行できます。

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

## 画像からの再推論と、関係判定の入力を固定した比較

開発画像1枚で検出枠が変わると、物品のペアや切り出しも変わります。次の二つの比較で、どの段階から差が出たかを確認できます。準備は[CPUでの推論](CPU.md)と同じWindows用のPython環境です。

### 画像だけを固定する

[36方式のCPU試行](CPU.md#実行途中経過再開)が完了している場合、次の手順で元のGPU試行と比較します。

~~~powershell
& $p -B -X utf8 reproduce/restore.py smoke
& $p -B -X utf8 reproduce/compare_cpu.py local-example --output .local/my-comparison.json
~~~

[比較コード](compare_cpu.py)は、各試行の元画像、モデルに渡した本文、応答、採点をそれぞれの保存記録と照合してから、両試行のグラフを比較します。物体名を実験015の別名表で正規化し、同じ種類で矩形のIoUが0.50以上の物体を1対1で対応付けます。対応数を最大にし、次にIoUの合計が最大になる割り当てを使います。関係は両端の対応、述語と向きが一致した本数を数えます。結果が存在しない場合の比較欄は空にします。

同一要求の数はモデル別・処理別にHTTP本文のSHA-256を照合し、両側の件数の小さい方を加算します。同じ応答文まで必要な場合は本文の照合値と出力テキストを組にします。いずれも採用した正常な物理呼び出しに限ります。DINOの生配列の差は検出器内の出力位置ごとの比較です。出力順が変わる場合があるので、最終的な物体の対応とは区別します。

### GPU試行の物体候補・切り出し・質問文を固定する

[関係判定だけの実行コード](cpu_fixed.py)は、元の試行で作られた画像と指示をそのまま使います。CPUで物体検出をやり直したときの結果は不要です。Qwen、Gemma、画像用プロジェクター、CPU版llama.cppを使います。

~~~powershell
& $p -B -X utf8 reproduce/restore.py smoke
& $p -B -X utf8 reproduce/check_cpu_fixed.py
& $p -B -X utf8 reproduce/models.py Q G cpu
& $p -B -X utf8 reproduce/cpu_fixed.py fixed-example --threads 4 --prepare-only
& $p -B -X utf8 -u reproduce/cpu_fixed.py fixed-example --threads 4
& $p -B -X utf8 reproduce/cpu_fixed.py fixed-example --verify
~~~

- [入力の検査](check_cpu_fixed.py)では保存した応答をモデル名とHTTP本文の照合値で特定します。モデルは起動しません。実験機ではQwenとGemmaがどちらもHTTPのモデル欄に `local` を使うため、本文の照合値だけでは両者を区別できません。
- 試行は1枚でGemma、Qwenの順に各483件。全景を使った判定6件、ペアの切り出し476件、説明文からの抽出1件です。原試行で由来の異なる候補に同じ内容の要求を出した場合も両方を保存します。全966件で本文は451種類、モデルと本文の組は898種類です。447種類の本文は両モデルに共通です。
- 出力先は `.local/cpu-still/cpu-fixed-example/` です。途中で停止したら同じコマンドで再開し、別の試行は別ラベルを指定してください。進捗の確認には `reproduce/cpu_still.py fixed-example --status` を使えます。
- `comparison.json` は要求ごとに採用した出力を[元の規則](../experiments/015/graphs.py)で解釈し、同じ物体ID間の有向辺集合を比較します。正常・失敗、本文一致、辺集合一致、双方空、双方空でない一致、片方だけ出力、双方出力したが異なる場合、解釈できない項目の数を区別します。双方空の場合を除いた一致も確認してください。
- 元のGPU試行と今回のCPU試行では、実行機器以外に実行順やサーバーの設定などにも違いがあります。これらの比較はこの1枚での再現性の診断であり、モデルの優劣や実際の収納物の検索精度を測るものではありません。

### 関係判定の違いが最終グラフに残るか調べる

`fixed-example` で[関係の入力を固定した試行](#gpu試行の物体候補切り出し質問文を固定する)を終えたら、次のコマンドを使えます。

~~~powershell
& $p -B -X utf8 reproduce/compare_fixed.py fixed-example --output .local/my-fixed-graphs.json
~~~

[比較処理](compare_fixed.py)は元の試行の回答で36方式のグラフを組み直し、保存したグラフと得点が一致することを検査します。次に元の物体候補、説明文、切り出しを固定し、関係判定の回答をCPU試行のものに置き換えてもう一度組み立てます。全景の回答をペアで再確認する方式では、CPU側の全景の回答から再確認の対象を決め直します。

物体と関係を同時生成した結果をそのまま使う `C-JQ` と `C-JG` は両方とも元のままです。この2方式を除く34方式について、物体ID、方向、述語の組を比較します。両方とも空、空でない集合が一致、片方だけ出力、両方に出力があって異なる、失敗を含む、の別に数えます。各方式の `removed` と `added` はGPU側から見た辺の変化です。1件のペア判定を複数の方式で使う場合があるため、34方式を独立した34枚の試験のようには扱えません。

モデルを起動しない `check_cpu_fixed.py` でも同じ組み立て処理に元の回答を渡し、36方式ともグラフが同じになるかを確認できます。
