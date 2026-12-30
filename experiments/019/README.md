# 実験019　KaggleのTPUでGemma 4の静止画を扱えるか

実験018の登録済み1,854工程には含めない。TPU割り当て、実機の行列積、重みと画像の検証、画像からの生成、回答の正否を別々に記録する。待ち時間はKaggleがリクエストを受けた時点から、計算時間はワーカーがスクリプトを開始した時点から測る。

## データ

[入力と質問](cases.json) と [採点用の答え](gold.json) を分離した。[実験001](../001/)の左右反転に相当する図形対と、[実験016の生成器](../016/synthetic.py)による棚と多段収納の移動前・移動後・遮蔽の静止画を使う。遮蔽時は単一画像から見えないため UNKNOWN とする。実倉庫の2画像は[LOCO、CC0](../001/ATTRIBUTION.md)。自由出力用で正解率の分母には加えない。10枚の診断用入力から一般的な認識性能は推定しない。

`python -B -X utf8 experiments/019/cases.py` で全入力のハッシュを再検証できる。元のPNGを含めたので、確認には日本語フォントや非公開の動画を必要としない。

## 推論と照合

[Google公式のGemma 4 E4B IT](https://www.kaggle.com/models/google/gemma-4/transformers/gemma-4-e4b-it/1) の版1を使う。PCのllama.cppのQ4_K_M、KaggleのGPU条件と区別する。重みは同梱しない。[JAXの処理](jax_gemma.py)で画像処理後の投影、言語モデル、次トークンの選択を行う。各層入力の埋め込み表はホストに置き、必要な行だけを転送する。TPUは1デバイスを使う設計で、割り当て数と使用数を別に報告する。KV共有層で使われないK/V射影と音声部分は読み込み時にハッシュ検証だけを行う。

[CPUでの照合](test_reference.py) は機器の割り当て前にも実行できる。Python 3.12、torch 2.6.0+cpu、Transformers 5.7.0、JAX・jaxlib 0.8.1で `python -B -X utf8 experiments/019/test_reference.py` を実行する。ランダムな縮小構成について視覚特徴とテキストのみ・画像混在のロジット、KVキャッシュ更新後の値と貪欲選択を、[Transformersの実装](https://github.com/huggingface/transformers/blob/v5.7.0/src/transformers/models/gemma4/modeling_gemma4.py)と比較する。このテストは実物の重みやTPUでの推論を含まない。
