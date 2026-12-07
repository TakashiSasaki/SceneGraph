# 実験003の再現方法と記録

## 追試に必要なもの

Gitに画像40枚、各画像1件の注釈、固定設定、実行・評価スクリプト、結果を保存した。大きなモデル重みと依存環境はGit外の `.local/`。元画像は [images.jsonl](images.jsonl)、作者・出典・CC BYは [ATTRIBUTION.md](ATTRIBUTION.md)、GTは [annotations.jsonl](annotations.jsonl)。分布や選定規則は [PROTOCOL.md](PROTOCOL.md) と `prepare_data.py`、結果と制約は [RESULTS.md](RESULTS.md)。

作業ルート `C:\SceneGraph`、Windows 11 Home build 26300、Ryzen 9 7940HS、RAM約31.2 GiB、RTX 4070 Laptop GPU 8188 MiB、driver 555.97、Python 3.12.16、torch 2.6.0+cu124、torchvision 0.21.0+cu124。依存の実測一覧は `experiments/001/requirements-lock.txt`（freezeであり配布物hashはない）。GPUを1モデルずつ使用し、推論前に使用量0 MiBを確認。ハードウェア・ドライバ・依存・並列負荷の違いは結果を変えうる。

1. DINO `IDEA-Research/grounding-dino-tiny` revision `a2bb814dd30d776dcf7e30523b00659f4f141c71` を `.local/weights/grounding-dino-tiny/` に配置する。取得元・全ファイルhashは [model.json](../001/results/dino-smoke/model.json)。主重み `model.safetensors` SHA-256 `1a2412ef99bd74bcd3c2a246fa1e48581f8889a1300c9051974741314fc042f3`。
2. Qwen `Qwen/Qwen3-VL-4B-Instruct-GGUF` revision `1cd86afb9a95c410a6038ab3b40d8b578c892266` のQ4_K_MとF16 mmprojを `.local/weights/qwen-4b/` に配置する。固定URLと各SHA-256は [model.json](../001/results/qwen-4b/model.json)。旧取得スクリプトは実行時の最新revisionを選ぶため、固定revisionを明示するか取得後に必ずhashを照合する。
3. RelTR archiveを `.local/RelTR-main.zip`、その内容を `.local/sources/RelTR-main/`、公式VG重みを `.local/weights/reltr-vg.pth` に配置する。取得元とhashは [model-sources.json](../001/results/model-sources.json)。archive SHA-256 `cc3832c6435254512d36e1e4c257a6246153f84e491e4eb74ef651e54b758ad0`、checkpoint `2b3601e5cc5d835d9538d78b698dd7b3f4f1646bdb0e5c459d2cbe959d5906b1`。アーカイブのmain commitはダウンロード後の観測値で、厳密なrevisionの証明ではない。実行後に展開済みPython 24ファイルをarchiveと照合し、全て一致した。スクリプト自体はarchiveと重みのhashを照合するが、展開後ファイルの完全性までは自動検証しない。
4. Qwenは `C:\LocalLLM\bin\b12751-cuda12.4\llama-server.exe` を使用、exe SHA-256 `8ab294c499629ac2fad233158608203ac08b05c953e109658760b9569c2182bd`。同梱DLLの完全一致は保証しない。別のパスを使う場合 `run_qwen.py` のexeを変更し、その差分を記録する。モデルを取得・使用する際はそれぞれのライセンスを確認する。

## 実行

以下は保存済みの結果を上書きする。再実行は別のGit作業コピーで行い、固定重みへのパスを用意し、環境差を記録する。実行中の3モデルの同時GPU常駐は避ける。Qwenはローカルの127.0.0.1の一時ポートにサーバーを立て、完了時に終了する。

```powershell
.local/sgg-env/Scripts/python.exe experiments/003/run_dino.py
.local/sgg-env/Scripts/python.exe experiments/003/run_reltr.py
.local/sgg-env/Scripts/python.exe experiments/003/run_qwen.py
.local/sgg-env/Scripts/python.exe experiments/003/evaluate.py
.local/sgg-env/Scripts/python.exe experiments/003/verify_materials.py
.local/sgg-env/Scripts/python.exe experiments/003/review_ground_truth.py
.local/sgg-env/Scripts/python.exe -m unittest discover -s experiments/003 -p test_evaluate.py
```

`run_qwen.py --smoke` は本試験前に実行した既知画像の動作確認で、40枚の集計には入らない。`runs/qwen-smoke/` にはその前のsynthetic smokeの要求・応答も残るが、共通の設定・ログは後のsmokeで上書きされており、先のsmokeの完全な再現記録ではない。各runnerは画像SHA-256を照合し、正解注釈を読み込まない。DINOとRelTRは別プロセスで全画像を処理し、Qwenは1つのサーバーを立てて画像ごとに単体・組み合わせの順に実行した。DINO出力の微小な範囲外座標1件はQwen入力時のみclipし、元値と変更を保存した。`verify_materials.py` は40画像のhash、各方式の成果物と、組み合わせの要求が保存されたDINO予測から作られていることを照合する。保存物の確認であり、記録外の実行動作まで証明するものではない。

画像の選び直しは不要。選定から再現する場合は [実験001のデータ取得手順](../001/DATA_SOURCES.md) のOpen Images V6の3 CSV（`vrd.csv`, `images.csv`, `classes.csv`）を `.local/data/openimages/` に配置し、別コピーで `prepare_data.py` を実行する。取得時に利用できた画像とライセンス情報に依存するため同じ結果が保証されず、固定済み画像・注釈のhashと照合する。

## 出力と追跡可能性

* `runs/dino/{id}.json`：クラスごとのnative予測、NMS後・最大12件のノード、時間とPyTorchメモリ。`runs/reltr/{id}.json`：native tensors、query由来のノード・エッジ、時間とメモリ。各 `environment.json` にロード時間と版。
* `runs/qwen/{id}-{direct,cascade}-request.json`：画像hash、全文プロンプト、JSON schema、設定、組み合わせに渡した予測ノード。画像バイナリを重複保存せずhashで結ぶ。`-response.txt` はHTTP生応答、`.json` は検証後グラフまたは例外。`configuration.json`、`server-props.json`、`server.log`、`startup.json`、`gpu-samples.json` も保存。
* `analysis/per-image.jsonl` は各方式の画像別の照合・失敗理由、`summary.json` は群別および対応のある件数、`verification.json` は成果物検査の結果。`analysis/gt-review/` は注釈の対象領域を元画像上に描画したもの。元画像の著作権情報は `ATTRIBUTION.md` に記載。

実行したソースと固定入力のSHA-256：

以下は実行時の作業ファイルのバイト列のhash。Gitのcheckoutで改行がCRLFに変換されると、内容が同じでもhashは変わるため、照合時はLFのバイト列を使用する。

| ファイル | SHA-256 |
|---|---|
| `run_dino.py` | `2031356ae12c0a6c379aec4c36afe29542dd477c512651459c08fce27bbbd2a8` |
| `run_reltr.py` | `c97171dccb4251ecdb5ce40f99362f75d96b9188aa9c845a2d304dd6727ae0db` |
| `run_qwen.py` | `97967459d4edf0c3f746d92e354528dfa5836a6be98998ade02f5d1f254a3219` |
| `config.json` | `32379edb0ce7562a28d62d16e6e8ea4e4e70e790f2991ab430b8215e5e66962d` |
| `images.jsonl` | `e4c6facf40a16167744cf1ad4eefe466cf5e5d662297c6cb90059582e82fdb85` |
| `annotations.jsonl` | `7c8e9ee6409704d5e793e3e6ce0e0ba3ca7509e12e042d15c706d3b8c0939a89` |

事前固定 `e5040af` は入力、設定、基本計画を含む。Qwenの境界補正はDINO推論後・Qwen推論前の追加であり、上のQwen実行スクリプトと最終プロトコルに記録した。結果を見て閾値やサンプルを変更していない。
