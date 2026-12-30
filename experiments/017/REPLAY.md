# 実験017を公開記録から確かめる

[結果と解釈](README.md) ｜ [計画](PLAN.md) ｜ [静止画288件の対応表](records/sg017-gpu-20261230-a1/graphs.tsv)

## 最小構成

Git、Python 3.12、PowerShellを使用する。GPUやKaggleアカウントは不要。次の例は新しいフォルダーに、実験017の確認用ファイルだけを取得する。既にこの版を取得済みなら、リポジトリのルートからPythonの行だけを実行する。

~~~powershell
git clone --branch evidence-kaggle-017-20261230 --depth 1 --filter=blob:none --no-checkout https://github.com/TakashiSasaki/SceneGraph.git sg017
Set-Location -LiteralPath sg017
git show HEAD:experiments/017/replay-files.txt | git sparse-checkout set --no-cone --stdin
git checkout --detach HEAD
python -B -X utf8 -S experiments/017/verify.py --complete
python -B -X utf8 -S experiments/017/test_records.py
python -B -X utf8 -S experiments/017/compare_loading.py
~~~

対象は[ファイル一覧](replay-files.txt)で固定した。プログラムは提出内容と結果のハッシュ、環境、処理件数、静止画の元の採点表、関係判定の対応、2つの速度試験の計時と応答を照合する。過去の失敗を表す `failed (record verified)` は、失敗報告の照合に成功したという表示。今回の検査が失敗した場合にはプログラムが非ゼロで終了する。全試行を新たに実行する処理は含まない。

## 速度比較をPCの元の要求から復元する

旧実行の3個のZIPを合わせて約208 MiB取得する。モデルと投影器は不要。送った画像と文、生成パラメーター、回答、処理時間の対応を記録単位で検証する。取得後は1行目に `--offline` を付けて再確認できる。

~~~powershell
python -B -X utf8 -S reproduce/restore.py --download-only --cache .local/evidence dev8-v1-raw dev8-v1-records dev8-v1-crops
python -B -X utf8 -S experiments/017/compare_speed.py --archives .local/evidence --run sg017-speed-20261230-a2
python -B -X utf8 -S experiments/017/compare_speed.py --archives .local/evidence --run sg017-cache-20261230-a1
python -B -X utf8 -S experiments/017/server_timings.py --archives .local/evidence
~~~

## 保存した生データと照合する

[実験017の配布ZIP](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-kaggle-017-20261230)は必要なものだけを選べる。1行目はサイズとSHA-256を一覧表示するだけ。2行目は4個のZIPを `.local/evidence/017` に取得し、サイズとハッシュを検証する。`all` の代わりに `dev8`、`index`、`rank`、`evidence` を指定してもよい。取得済みのファイルを検査するだけなら `--offline` を付ける。

~~~powershell
python -B -X utf8 -S experiments/017/evidence.py
python -B -X utf8 -S experiments/017/evidence.py all
~~~

- **静止画**　`dev8.zip` と上の「速度比較」で使った3個のZIPが必要。PCとKaggleの画像・プロンプト・モデル出力を比較し、同じ送信内容、グラフ、計時、稼働記録の対応表を作り直す。
- **動画**　`index.zip`、`rank.zip`、`evidence.zip` が必要。登録した60問と時刻、索引内の候補、エンコーダの入力、全バッチの出力配列と集約ベクトルのバイト列、各順位の並びと融合式、先頭候補の根拠フレームを照合する。

~~~powershell
python -B -X utf8 -S experiments/017/compare_dev8.py --archives .local/evidence --run sg017-gpu-20261230-a1 --gpu-archive .local/evidence/017/dev8.zip
python -B -X utf8 -S experiments/017/inspect_tum.py --archives .local/evidence/017 --run sg017-rank-20261230-a2
~~~

## 推論せずに、採点と類似度を計算し直す

[基本ライブラリ](../../reproduce/requirements.txt)を入れたPython環境を使う。この2つの処理では `-S` を外す。ZIP内のスクリプトやバイナリは実行しない。既存の実行列や採点結果も変更しない。

~~~powershell
python -m venv .local/verify017
& .local/verify017/Scripts/python.exe -m pip install -r reproduce/requirements.txt
& .local/verify017/Scripts/python.exe -B -X utf8 experiments/017/rescore_dev8.py --gpu-archive .local/evidence/017/dev8.zip --run sg017-gpu-20261230-a1
& .local/verify017/Scripts/python.exe -B -X utf8 experiments/017/rescore_tum.py --archives .local/evidence/017 --run sg017-rank-20261230-a2
~~~

静止画は `dev8.zip` だけを使用し、実験015の採点器と元の正例を使って初回・採用回の採点報告全体を再計算する。期待値はどちらも288グラフ中21件の指定関係が成立。各物体の全関係に対する適合率は算出できない。

検索の再計算には `rank.zip` だけを使用する。保存した候補・文字検索順位とベクトルから、E5とSigLIPの内積と統合順位を再計算する。画像側のI4は、前回の観測があれば現在と前回の特徴量を平均する。内積の許容絶対誤差は `1e-6`。異なるCPUや数値計算環境での丸めの影響を確認できるよう、浮動小数点値が完全一致した数、最大差、全順位が一致した件数も表示する。候補がない順位列は空列として比較する。語の抽出と上流のグラフ生成を含む処理は[実験016の手順](../016/k2_rank/README.md)に記録されている。

Windowsで行った2回の測定では、どちらも `OPENBLAS_NUM_THREADS=1` を設定した。NumPy 2.1.3の再計算は別環境に `numpy==2.1.3` のみを入れて行った。測定結果を手元に残す場合は、`rescore_tum.py` に `--out .local/replay-result.json` のように新しい出力先を指定する。上位3件、上位5件の集合、最初の差の順位、先頭が変わった質問の一覧を含む。異なる環境で下位の順位が変わる場合は[PCでの再計算結果](README.md#同じベクトルをpcで計算し直したときの差)と比べる。

## 分析するファイルを選ぶ

- **どの画像・どの条件で関係判定が変わるか**　[graphs.tsv](records/sg017-gpu-20261230-a1/graphs.tsv) の `hit_change` 列を0以外に絞る。`image` が画像ID、`condition` が[条件ID](../015/conditions.tsv)。`both` は両端の検出、`direction` は指定した述語の向き、`e` は辺の総数。同じグラフかどうかはノードID・ラベル・座標と、向きと述語を含む辺を比較した `same_graph` を使う。全項目の定義は[採点仕様](../015/EVALUATION.md)にもある。
- **どの要求で時間差が生じたか**　[GPU a1](records/sg017-gpu-20261230-a1/)の `calls.json.gz` の `pairs` が、送信内容を一意に対応できた283件。`pc` と `kaggle` の呼び出し記録とは `attempt` で結ぶ。異なる画像間や重複した送信内容は対応付けない。各モデルへの最初の要求は `first_on_server` で識別できる。
- **2枚のGPUを同時に使う効果**　[直接読み込み](records/sg017-speed-20261230-a2/)と[一時コピー](records/sg017-cache-20261230-a1/)の `trace.json.gz` に要求の時刻、`responses.b64.gz` に行順で対応する生の応答がある。[サーバー計測値](records/server-timings.json)は、同時実行中に重なった時間を含む。実時間と比較するときは各 `timing.json` の `seconds` を使う。

- **物品から棚・箱までたどれるか**　[indexes.tsv](records/sg017-rank-20261230-a2/indexes.tsv)で各条件60問の `top`、`parent`、`nested`、`path_confirmed_no_issues` を比較する。個別の記録は同じフォルダーの `index.jsonl.gz` から `sample`、`condition`、`level`、`query_id` で取り出す。`cited` は根拠フレームのID。`native_unsupported` は元の質問に対応しない件数。
- **候補の順位と時刻がどう違うか**　[methods.tsv](records/sg017-rank-20261230-a2/methods.tsv) の `older`、`same_time`、`newer` は、同じ質問で文字検索と各方式の両方が候補を返した `comparable` 件を分母とする。`same_event` は時刻と観測IDの両方が同じもの。I2は親を記録しない。各問の先頭候補と時刻は `ranks.jsonl.gz` の `top` を[質問一覧](../016/queries/tum.jsonl)と照合する。全候補の順位・得点は `rank.zip` 内の `ranks.jsonl.gz` を参照。Git内の同名ファイルは先頭候補の抜粋。

実験001〜016の全資料や推論環境の復元は別の手順になる。[実験全体の入口](../../reproduce/MINIMAL.md)と[新しいKaggleバッチを準備する手順](README.md#新しい環境で追試する)を参照。
