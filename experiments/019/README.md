# 実験019　KaggleのTPUでGemma 4の静止画を扱えるか

[結果](RESULTS.md) ｜ [申請・計算記録](records/) ｜ [対話型の待ち時間](interactive/)

実験018の登録済み1,854工程には含めない。TPU割り当て、実機の行列積、重みと画像の検証、画像からの生成、回答の正否を別々に記録する。待ち時間はKaggleがリクエストを受けた時点から、計算時間はワーカーがスクリプトを開始した時点から測る。

## データ

[入力と質問](cases.json) と [採点用の答え](gold.json) を分離した。[実験001](../001/)の左右反転に相当する図形対と、[実験016の生成器](../016/synthetic.py)による棚と多段収納の移動前・移動後・遮蔽の静止画を使う。遮蔽時は単一画像から見えないため UNKNOWN とする。実倉庫の2画像は[LOCO、CC0](../001/ATTRIBUTION.md)。自由出力用で正解率の分母には加えない。10枚の診断用入力から一般的な認識性能は推定しない。

`python -B -X utf8 experiments/019/cases.py` で全入力のハッシュを再検証できる。元のPNGを含めたので、確認には日本語フォントや非公開の動画を必要としない。

## 推論と照合

[Google公式のGemma 4 E4B IT](https://www.kaggle.com/models/google/gemma-4/transformers/gemma-4-e4b-it/1) の版1を使う。PCのllama.cppのQ4_K_M、KaggleのGPU条件と区別する。重みは同梱しない。[JAXの処理](jax_gemma.py)で画像処理後の投影、言語モデル、次トークンの選択を行う。各層入力の埋め込み表はホストに置き、必要な行だけを転送する。TPUは1デバイスを使う設計で、割り当て数と使用数を別に報告する。KV共有層で使われないK/V射影と音声部分は読み込み時にハッシュ検証だけを行う。

[CPUでの照合](test_reference.py) は機器の割り当て前にも実行できる。Python 3.12、torch 2.6.0+cpu、Transformers 5.7.0、JAX・jaxlib 0.8.1で `python -B -X utf8 experiments/019/test_reference.py` を実行する。ランダムな縮小構成について視覚特徴とテキストのみ・画像混在のロジット、KVキャッシュ更新後の値と貪欲選択を、[Transformersの実装](https://github.com/huggingface/transformers/blob/v5.7.0/src/transformers/models/gemma4/modeling_gemma4.py)と比較する。このテストは実物の重みやTPUでの推論を含まない。

## GitHubから検証する

Python 3.12の標準ライブラリだけで、次をリポジトリ直下から実行できる。

```powershell
python -B -X utf8 experiments/019/cases.py
python -B -X utf8 experiments/019/verify.py
python -B -X utf8 experiments/019/test_checks.py
python -B -X utf8 experiments/019/compare.py
```

各試行の `submission.json` に送信時の設定とソースのSHA-256、`source.py` に実際に送信したコードを収めた。保存済みの `result.json` は実行環境、ハッシュ、時間、トークン列、生回答と終了理由を含む。`outcome.json` と照合して再採点する。`no terminal report` は推論結果未収録を示す。ステータス表示だけで成功と判定しない。`status.json` は間隔を空けた観測であり、状態変更の瞬間は分からない。

## Kaggleで再実行する

任意の1件の `records/<試行名>/source.py` を新規の非公開Pythonスクリプトにする。Googleの `google/gemma-4/transformers/gemma-4-e4b-it/1` だけをデータソースに指定し、インターネットを許可する。コードは上記の公開画像だけを固定コミットから取得する。GPUは無効。CPUの場合はアクセラレータなし、TPUの場合は対応するTPUを選ぶ。実機と出力デバイスを検査して不一致で停止する。期限付きの保存済みコードは冒頭の `start_before` を更新する。以下は新しい試行IDを使った生成例。

```powershell
python -B -X utf8 experiments/019/build.py sg019-replay-cpu .local/replay019 --shape None --kind control
python -B -X utf8 experiments/019/build.py sg019-replay-tpu .local/replay019 --shape TpuV5E8 --kind full
```

`control` は左右2枚、画像トークン上限70、入力長128。`full` は10枚、画像トークン上限280、入力長384。いずれも貪欲選択で総長512以内、回答上限は各48トークン、倉庫写真のみ96トークン。画像ごとにKVを初期化し、同じ試行で重みを再利用する。実行環境で使えるJAXとjaxlib、ml_dtypes、tokenizers、NumPy、Pillowを用意する。TPUには対応するlibtpuも必要。インタラクティブ接続情報、署名URL、利用者のアカウント情報は保存しない。

採点では回答をUnicode NFKC正規化し、空白と英字の大小だけを無視した完全一致を使う。収納経路の一部だけの一致、説明の追加、出力上限到達は正解としない。閉じた収納には「不明」を求める。この8問は文字を含む図の読み取りや左右の判別に限って解釈する。
