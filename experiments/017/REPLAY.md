# 実験017を公開記録から確かめる

[結果と解釈](README.md) ｜ [計画](PLAN.md) ｜ [静止画288件の対応表](records/sg017-gpu-20261230-a1/graphs.tsv)

## 最小構成

Git、Python 3.12、PowerShellを使用する。GPUやKaggleアカウントは不要。次の例は新しいフォルダーに、実験017の確認用ファイルだけを取得する。既にこの版を取得済みなら、リポジトリのルートからPythonの行だけを実行する。

~~~powershell
git clone --branch experiment-017-kaggle --depth 1 --filter=blob:none --no-checkout https://github.com/TakashiSasaki/SceneGraph.git sg017
Set-Location -LiteralPath sg017
git show HEAD:experiments/017/replay-files.txt | git sparse-checkout set --no-cone --stdin
git checkout --detach HEAD
python -B -X utf8 -S experiments/017/verify.py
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

## 分析するファイルを選ぶ

- **どの画像・どの条件で関係判定が変わるか**　[graphs.tsv](records/sg017-gpu-20261230-a1/graphs.tsv) の `hit_change` 列を0以外に絞る。`image` が画像ID、`condition` が[条件ID](../015/conditions.tsv)。`both` は両端の検出、`direction` は指定した述語の向き、`e` は辺の総数。同じグラフかどうかはノードID・ラベル・座標と、向きと述語を含む辺を比較した `same_graph` を使う。全項目の定義は[採点仕様](../015/EVALUATION.md)にもある。
- **どの要求で時間差が生じたか**　[GPU a1](records/sg017-gpu-20261230-a1/)の `calls.json.gz` の `pairs` が、送信内容を一意に対応できた283件。`pc` と `kaggle` の呼び出し記録とは `attempt` で結ぶ。異なる画像間や重複した送信内容は対応付けない。各モデルへの最初の要求は `first_on_server` で識別できる。
- **2枚のGPUを同時に使う効果**　[直接読み込み](records/sg017-speed-20261230-a2/)と[一時コピー](records/sg017-cache-20261230-a1/)の `trace.json.gz` に要求の時刻、`responses.b64.gz` に行順で対応する生の応答がある。[サーバー計測値](records/server-timings.json)は、同時実行中に重なった時間を含む。実時間と比較するときは各 `timing.json` の `seconds` を使う。

実験001〜016の全資料や推論環境の復元は別の手順になる。[実験全体の入口](../../reproduce/MINIMAL.md)と[新しいKaggleバッチを準備する手順](README.md#新しい環境で追試する)を参照。
