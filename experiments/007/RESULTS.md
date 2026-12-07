# 実験007：Qwen4 Q2 と Qwen3-VL 4B のシーングラフ比較

2026-12-08 JST。Qwen4-35B-A3B Q2_KをWindowsのCPUとRTX 4070 Laptop GPUで実際に動かし、画像からノードと関係を生成した。003の40画像と各1件の対象正例を使い、Qwen3-VL 4B Q4_K_Mの004保存結果と画像単位で比較。画像・固定語彙・prompt・schema・上限1536・温度0・seed・評価IoU 0.5と方向規則は共通。正解BBox、対象関係、選定群は推論時に渡さない。

| 条件 | 対象関係の回収 | 対象両端の物体 | 正常グラフ | holding / person_on / wearing / object_on |
|---|---:|---:|---:|---|
| Qwen4-35B-A3B Q2_K | 16/40 | 29/40 | 38/40 | 4 / 0 / 10 / 2 |
| Qwen3-VL 4B Q4_K_M（004） | 21/40 | 34/40 | 40/40 | 6 / 2 / 10 / 3 |

同一画像の対応では、両方回収14、Qwen4のみ2、Qwen3-VLのみ7、両方未回収17。Qwen4の未回収24件は、不正グラフ2、対象ノード不足9、両端が揃っても関係または向きが不一致13。2件はいずれもJSONそのものは完成して `finish_reason=stop` だが、エッジが未定義IDを参照した。修復せず失敗に数えた（`1d8e4b82ae2b7cf6`、`47829fde84c64db7`）。Qwen3-VLは対象ノード不足6、関係または向き不一致13。全40回答で出力上限には達していない。

person_on群の正解は `on` であり、`riding` は別述語として不一致にする固定規則。関係理解できたがより具体的な述語を選んだ例も不一致となり得る。40枚は4群各10枚、画像ごとの1正例だけで、未注釈を負例とせずprecisionを評価しない。この探索済み診断セットではQwen3-VLの回収数が多かったが、一般的な優劣は導けない。またモデル、量子化、推論runtime、画像投影器、実行日・配置が異なるので、モデルサイズだけによる差ともいえない。Qwen4のQ2量子化に起因する品質低下は個別には未測定。

## 実際のCPU/GPU動作と所要時間

Windows 11、Ryzen 9 7940HS、RAM 31.2 GiB、RTX 4070 Laptop GPU 8188 MiB。llama-server b13056、context 4096、1 slot、`-ngl 4 --cpu-moe --reasoning off`、reasoning_effort off、画像投影Q8_0。詳細ログでGPUにoutput層＋繰り返し層3つ、計4/42層をoffload、MoEはCPU、CUDA0 model buffer 439.58 MiBを確認。CPU modelはメモリマップされ、サイズは即時に全量が物理RAMに常駐したことを意味しない。MTPは使っていない。モデル起動準備は5.60秒（重みのSHA照合を除外、mmapのため読み込み完了時間ではない）。既知画像のsmoke2回も保存し、実際に画像→JSONが成功。テキスト専用の独立smokeは実施していない。

本番40件のHTTP要求時間中央値はQwen4 19.90秒、Qwen3-VL 7.24秒。画像読み込み・base64化・サーバー起動は除く。生成トークン中央値292.5対526.5、生成速度中央値18.60対76.51 tokens/s。トークナイザー、出力量、runtimeとGPU配置が違うため単純な演算能力や同一条件の性能比較ではない。各応答で報告されたcached tokensは両者0。

Qwen4の約1秒間隔・全システムサンプル953点では、GPU使用量の最大1771 MiB、空き物理RAMの最小約95 MiB、中央値約1.95 GiB。512 MiB未満は185サンプル、1 GiB未満は335サンプル。合計GPU使用でありQwen4単独の厳密な専有量ではなく、瞬間ピークも見逃しうる。**実際に起動・推論できたがRAM余裕は極めて小さく、同時作業中の常用に適した構成とは言えない。** 終了後GPU使用量0 MiB、空きRAM約20.5 GiBを確認。他の実行設定や空きメモリでの動作は保証しない。GPUレイヤーを増やしてCPUのメモリ負担を減らせるか、品質・時間にどう影響するかは未試験。

Qwen4のserver logはgroundingに1024以上のimage tokensを推奨する警告を出したが、003/004と同じく `--image-min-tokens` は明示せず、実際の下限や影響は未確定。モデル配布物にはMTP関連とみられる未使用tensorの警告があり、MTP未使用であることと合わせてログに残した。

## 再現と保存物

[実験計画](PLAN.md) は `27f1010`、取得とsmoke・本試験の実行コード固定は `8c69ff4`。先に [003の環境・画像](../003/REPRODUCE.md) と004の結果を用意する。重みはGit外の `.local/weights/qwen4-q2/`。コミュニティ量子化版 `ngquocvinh/Qwen4-35B-A3B-GGUF` の固定revision `c0ed44a4ed75bb02d04979975250f6de0ee31df0`、本体Q2_K 24,989,776,448 bytes SHA-256 `708f0e8261de47d435e65bb41ddc794d5488bc9cc360e7e1ce81a7fa88ff9898`、画像投影Q8_0 614,194,304 bytes SHA-256 `34d25eb106f789079a538099ed447e9ff11e033d0aee90b9bb384e214ce61d87`。固定URLは [model.json](model.json)。モデル本体と投影器とも取得元のハッシュに一致。元のQwen4モデルと量子化配布元のライセンスを参照。

b13056 CUDA 12.4の配布zip URL・SHA-256は [runtime.json](runtime.json)。zipは最初の取得が約25 MiBでtimeoutし、curlの `-C -` で再開して完成後に公開SHA-256 `784b39ee721631fdb149415d634531bf5f4cfe79b454bfbfadb64027d4efeecc` と照合して展開した。CUDA DLL 3つは既存b12751 CUDA 12.4からコピーし、そのファイルhashもruntime.jsonに記録。`llama-server --list-devices` でCUDA0を検出。`acquire_runtime.py` は初回取得用で、途中失敗時は上記の再開手順と検証が必要。モデル取得は `acquire.py`、hash不一致のファイルは使わない。モデルダウンロード断片・キャッシュはGit外に保持した。

```powershell
.local/sgg-env/Scripts/python.exe experiments/007/acquire.py
.local/sgg-env/Scripts/python.exe experiments/007/run.py --smoke
.local/sgg-env/Scripts/python.exe experiments/007/run.py
.local/sgg-env/Scripts/python.exe experiments/007/evaluate.py
.local/sgg-env/Scripts/python.exe experiments/007/verify.py
```

再実行は保存済み結果を上書きするので別コピーを用いる。`run.py` の実行時SHA-256（LF bytes） `aa514331e8b3fac92236634b2d7138c26e39c1bba45587a43c9e9f20e0212be3`。GPU/RAMの余裕と他の実行プロセスを確かめ、メモリ逼迫に注意する。サーバーはループバックの一時ポートに起動し、自分のプロセスだけを終了する。

`runs/qwen4/` は全画像の要求（プロンプト・schema・画像hash）、生応答、グラフと失敗、server設定・ログ・startup・メモリサンプル、`analysis.json` は群別・画像別・対応表、`verification.json` は全画像hashとQwen3-VLとの入力・schema・パラメータの照合。`evaluate.py` は003のスコア関数をimportするため003の集計も再生成する。テスト `python -m unittest discover -s experiments/003 -p test_evaluate.py` は既存の方向・IoU・同一ノード制約を確認する。
