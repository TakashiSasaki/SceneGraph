# 実施記録

以下は初回の起動確認時点の記録。その後の画像準備・36画像の推論と未達事項は [RESULTS.md](RESULTS.md) を参照。

## 実行環境

2026-12-07 JST、TUFA15、Windows 11 Home build 26300、Ryzen 9 7940HS（8コア16スレッド）、RTX 4070 Laptop GPU 8188 MiB、NVIDIA driver 555.97。CUDA 12.4版PyTorch 2.6.0からGPUを認識した。Python 3.12.16、uv 0.13.6。依存の実インストール一覧は `requirements-lock.txt`（プラットフォーム固有の解決結果でありハッシュ付きlockではない）。開始前の空きディスクは約189.8 GiB、GPU使用量は0 MiBと観測された。

## Grounding DINO Tiny

公式Hugging Face版を取得し、revisionと各ファイルのハッシュを `results/dino-smoke/model.json` に保存した。`run_dino.py` で合成画像1枚を使い、CUDAで画像推論と座標出力に成功。赤い四角と青い円をそれぞれ検出した。前処理後は1200×800、batch 1。モデルロード3.29秒、初回forward 1.52秒、ウォームアップ後の3回は0.257、0.255、0.244秒。GPU同期を含むモデルforwardのみであり、前後処理は含まない。PyTorchピークallocated 2,037,938,688 bytes、reserved 2,434,793,472 bytes。詳細と生出力は `results/dino-smoke/result.json`。

別の探索的診断として、`run_dino_synthetic.py` で12枚に共通プロンプトと閾値0.25を適用し、native出力と前後処理を含む時間を `results/dino-synthetic.jsonl` に保存した。空白画像でも4候補が出力され、複数ラベルが混在する候補もある。これは閾値・語彙に依存する観察で、確定的な精度評価ではない。12枚の出力は未採点で、計画の共通形式、重複処理、overlay、IoU評価も未実装。

## データと取得上の記録

合成12枚と仕様・hashを `images/synthetic/` に保存した。Pillowを用い固定座標で生成するためseedは記録上の値であり乱数は使用しない。重なり画像の注釈は描画順による遮蔽を差し引いた可視領域ではなく、画像境界で切った幾何BBoxである。評価に使う前にBBox種別を整理する。

COCO公式配布ホストへのHTTPS接続は証明書名不一致で失敗した。代替として `https://huggingface.co/datasets/merve/coco/resolve/main/annotations/instances_val2017.json` の注釈ミラーを取得した（SHA-256 `e8c7f7908f1d7278341fae127d0da654f102f11bd7b21d8aeefa635b8c810b6f`）。公式原本とのハッシュ照合は未実施。画像本体・選定・ライセンス確認・目視注釈は未完了。別のshijli/coco2017ミラーは認証が必要で取得できなかった。

別のCOCOミラーから画像を取得し、8枚の候補を `.local/data/coco-candidates/` に保存した。候補情報は `coco_candidates.json`。目視したところ、食卓候補の1枚は単品料理に近く、計画の食卓条件を満たさないため、評価対象として固定していない。画像ごとの権利者・再配布条件の確認も未完了。Open Images、用途別画像、3D合成は未実施。

## Qwen3-VLとRelTR

Qwen3-VL 2Bと4BのQ4_K_M本体・F16 projectorを取得し、それぞれ `results/qwen-2b/model.json`、`results/qwen-4b/model.json` にrevision・ハッシュを記録した。llama.cpp b12751、context 4096、最大256トークン、temperature 0で合成画像1枚を試し、両モデルは赤い四角と青い円に言及した。4Bは左右も出力。verboseログでは言語モデル層のGPUオフロードを確認した。画像処理を含む全体のピークVRAMは未計測で、これは品質や速度の比較ではない。2Bと4Bの実行ログは各 `results/qwen-*/smoke-verbose.log`。

RelTRの公式VG重みとソースアーカイブを取得し、`results/model-sources.json` にハッシュを記録。`run_reltr_smoke.py` でモデルと入力をCUDAへ配置し、合成画像1枚に対して生のtensorを得た。初回forward 0.556秒、2回のウォームアップ後の3回は0.0566、0.0548、0.0538秒、PyTorch peak allocated 552,869,376 bytes、reserved 801,112,064 bytes。前後処理を除き、出力の関係やBBoxの正しさは未評価。最初の安全な重み読み込みはargparse.Namespaceが許可されず失敗し、同クラスのみを明示許可した再試行で成功した。最初のエラーと生出力を保存した。

PGSGの公式重みも取得した。Python 3.12では公式指定Transformersに必要なtokenizersのwheelがなく、Rustコンパイラ不在で依存解決が失敗した。Python 3.10を作業ディレクトリへ別途取得したが、CUDA版PyTorchの取得は長時間進捗が確認できず中断した。PGSGのimportや推論は未達。共通形式、実画像の基礎セット、全モデルの本試験、採点と比較は未完了。
