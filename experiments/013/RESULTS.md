# 実験013：Gemma 4 E4BのBBoxとQwen・DINO比較

2026-12-08 JST。003のOpen Images V6 validation 40画像に対し、各画像で事前選定した関係の主語・目的語の計80物体を評価した。ラベル対応後のBBox IoU≥0.5を対象物体の回収とし、画像ごとに異なる2候補が両端を回収した数も測定。評価対象は選定した両端だけであり、画像中の全物体を注釈していない。未注釈予測は負例にせずprecision・mAPを算出しない。

| 方式 | 対象80物体の回収 | 両端が揃った画像 | 実行・形式正常 | 出力ノード中央値 |
|---|---:|---:|---:|---:|
| Gemma 4 E4B Q4_K_M | 59/80 (73.8%) | 20/40 | 40/40 | 3 |
| Qwen3-VL 4B Q4_K_M（004） | 73/80 (91.3%) | 34/40 | 40/40 | 6 |
| Grounding DINO tiny（003） | 66/80 (82.5%) | 28/40 | 40/40 | 11 |

同じ画像の両端検出について、GemmaとQwenは両方19・Gemmaのみ1・Qwenのみ15・どちらも5。GemmaとDINOは両方17・Gemmaのみ3・DINOのみ11・どちらも9。Gemmaは指定関係の両端に限る今回の条件では他2方式より少なかった。画像内で検出すべき物体が全て注釈されているわけではなく、ノード数の多寡は正確性を示さない。グラス・椅子等の種類ごとに結果が違うが、各3〜10件で一般化できない。

| 対象クラス | 件数 | Gemma | Qwen | DINO |
|---|---:|---:|---:|---:|
| person | 30 | 28 | 29 | 27 |
| dog | 4 | 3 | 3 | 2 |
| bicycle | 10 | 8 | 10 | 8 |
| chair | 3 | 0 | 3 | 1 |
| horse | 3 | 3 | 3 | 3 |
| hat | 10 | 7 | 10 | 10 |
| wine glass | 5 | 0 | 3 | 2 |
| table | 10 | 8 | 8 | 9 |
| bottle | 2 | 0 | 1 | 1 |
| cup | 3 | 2 | 3 | 3 |

`b053b1f12641af60` の対象グラスはGemmaの同一クラスの最良IoUが約0.485で、閾値0.5未満のため未回収。`9d7b2b69e8859bc9` はwine glass候補を3個出したが、対象BBoxとの重なりは0だった。これは候補自体が無い場合と、別のグラスを捉えた場合と、位置が閾値にわずかに届かない場合を区別する例である。画像ごとの最良IoU・候補IDは `analysis.json`、GT主語緑・目的語赤・Gemmaの同一クラス最良候補水色の確認シートは `review/`。正解注釈自体にも不完全性があり、IoU閾値依存。

## 比較条件・注意点

Gemmaは画像のみと固定10クラス一覧から物体のみを1回で生成、最大12ノード。schema付きJSONの `box_2d=[ymin,xmin,ymax,xmax]`（0–1000）を要求し、コードで正規化xyxyへ変換した。GT物体名・座標・関係は入力しない。座標規則はGemma 4の[公式Keras実装例](https://github.com/keras-team/keras-io/blob/master/guides/keras_hub/gemma4_multimodal_and_agentic_workflows.py)を参照。known smoke画像で人と犬の位置を確認、40画像すべての生応答と変換後ノードを自動照合した。各応答のcached tokensは0。

Qwenは004の単一問い合わせで物体と関係を同時生成したQ4_K_M、max_tokens1536、40/40正常。DINOは003の10クラスそれぞれの独立問い合わせ、しきい値・NMS・最大12候補。Gemmaも10クラスに制限したが、モデル、問い、解像度処理、出力制約、NMSとクラスごとの質問数は異なり、純粋なモデル単体の差ではない。全条件の4群各10画像は繰り返し利用した探索的診断セットで、独立した一般性能の評価ではない。`glass`→`wine glass`という広い事前定義の別名対応は種類の特定を過大評価し得る。

GemmaのHTTP要求中央値2.25秒、QwenのHTTP中央値7.24秒、DINOの画像処理・10回の問い合わせ中央値2.43秒。Gemma/Qwenは画像読込・base64化・モデル起動を除き、DINOは読込・前後処理・GPU同期を含む。生成対象や計測範囲が異なり単純な速度比較ではない。Gemmaサーバー起動5.11秒（事前hash照合を除く）、GPU全体の1秒サンプル最大4413 MiB、短いピークは見逃し得る。起動ログは43/43層offloadとCPUメモリマップの存在を記録、終了後GPU 0 MiB。

## 追試

事前計画 `9d3c318`、smoke・runner固定 `94a229d`。[003の環境](../003/REPRODUCE.md)と004の保存済み結果が必要。モデル本体は `C:/LocalLLM/models/gemma-4-E4B-it-Q4_K_M.gguf`、同配布物のQ4 SHA-256 `85a896a047553e842f25297ee5b031d64ff30147d9c4af17b1e4b394cd1fab87`。画像投影器F16は `.local/weights/gemma4-e4b/mmproj-F16.gguf`、SHA-256 `ddf46c21d7078e95338cfc22306b19b276a29a5ad089023449dd54d4b6170a51`。どちらも `unsloth/gemma-4-E4B-it-GGUF` revision `bfc15c382204943c3a8fff0c750b94ae2364d7a3` のファイルとhash一致。固定URLは [model.json](model.json)、投影器の取得・照合は `acquire.py`。モデル本体はGit外、画像は003のGit管理ファイル。元画像・作者・ライセンスは[ATTRIBUTION.md](../003/ATTRIBUTION.md)。

実行はWindows、RTX 4070 Laptop 8GiB、llama-server b13056 CUDA12.4、`-ngl 99 --reasoning off -c 4096 -np 1`、temperature0、seed20261208、max_tokens1536。b13056とCUDA DLLのhash・復元は[007/runtime.json](../007/runtime.json)。モデルと実行エンジン・依存・同時負荷の違いは結果を変える。保存結果は上書きされるので別コピーで実行する。

```powershell
.local/sgg-env/Scripts/python.exe experiments/013/acquire.py
.local/sgg-env/Scripts/python.exe experiments/013/run.py --smoke
.local/sgg-env/Scripts/python.exe experiments/013/run.py
.local/sgg-env/Scripts/python.exe experiments/013/evaluate.py
.local/sgg-env/Scripts/python.exe experiments/013/verify.py
.local/sgg-env/Scripts/python.exe experiments/013/review.py
```

`runs/gemma/` に各要求・画像hash・生応答・変換後BBox・実行状態と時間、server構成・ログ・サンプルを保存。`analysis.json` に画像別・クラス別の照合・対応画像比較、`verification.json` に全40画像のhash・座標変換・出力の照合。`evaluate.py`・`review.py` は003の関数import時に003の集計も再生成する。レビュー画像には原画像が含まれ、003の作者表示を参照。GemmaがBBoxを出せることと、それが今回の対象を網羅したことは区別する。
