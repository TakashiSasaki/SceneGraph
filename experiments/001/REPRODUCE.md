# 追試手順と測定範囲

作業ディレクトリはリポジトリルート。取得した重みの格納先は `.local/weights/`。画像とモデルの取得元・ライセンス・hashは `DATA_SOURCES.md`、`core_real_manifest.json`、`extra_real_manifest.json`、`results/*/model.json`、`results/model-sources.json` を参照。チェックポイントはGitに含めない。チェックポイントを含む未信頼のPython pickleの読み込みには注意し、取得元とhashを照合する。RelTRでは `weights_only=True` と `argparse.Namespace` の限定許可を使用。

## 環境

測定時はWindows 11 Home build 26300、Ryzen 9 7940HS、RAM約31.2 GiB、RTX 4070 Laptop GPU 8188 MiB、NVIDIA driver 555.97、Python 3.12.16、PyTorch 2.6.0+cu124、torchvision 0.21.0+cu124、uv 0.13.6。`requirements-lock.txt` は実測環境のfreezeであり、配布物hashを含まない。CUDA版torchとそれ以外のパッケージのインデックスを区別してインストールする必要がある。再実行時はOS、driver、実際の依存関係とバージョン、GPUの使用状況を再記録する。

Qwenは `C:\LocalLLM\bin\b12751-cuda12.4\llama-cli.exe`、ビルド `b12751-532d67426`、実行ファイルSHA-256 `0f218ac704e25e8d0dfc484612386796a6711e5c9025dc7672625bb26f4f425c` を使用した。他環境では同じビルドとCUDA対応を用意し、スクリプトの実行ファイルパスを調整する。実行ファイル単体のhashは同梱DLLの一致を保証しない。

## 画像とモデルの復元

1. [DATA_SOURCES.md](DATA_SOURCES.md) のCOCO parquetを同じrevisionで `.local/data/coco-mirror/` に置き、`python experiments/001/restore_coco.py` を実行する。COCOのライセンスと権利者情報は利用・再配布前に確認する。
2. 2D・3Dの保存済み画像および選定済みOpen Images・LOCO画像はGitから復元する。生成し直す場合は各生成器とmanifestを参照する。
3. モデルをmanifest記載のimmutable revision・ファイル名で取得し、指定先に配置する。Qwenは `python experiments/001/acquire_qwen.py 2B` および `4B` が使える。RelTR公式sourceは `results/model-sources.json` のアーカイブを `.local/sources/RelTR-main/` に展開し、重みを `.local/weights/reltr-vg.pth` に配置する。アーカイブのmain commitは取得後に観測したもので、取得時点との厳密一致は未確認。PGSG重みも同manifestに記載。
4. `python experiments/001/verify_materials.py` で画像、Blenderシーン、およびGrounding DINO、Qwen、RelTR、PGSGの重みのhashを検証する。

## 実行と結果

GPUで1モデルずつ、別プロセスで動かす。`run_dino_core.py` と `run_reltr_core.py` の引数は `openimages`、`additional`、`meals`、`synthetic2d`。`run_qwen_core.py` は最初に `2b` または `4b`、次に同じセット名を渡す。保存済み結果を上書きしないよう、再実行前に別作業コピーか別run出力先を使う。

各resultディレクトリの `config.json` に固定プロンプトや閾値、画像ID、計測範囲がある。DINOは描画を除く前処理・推論・後処理の時間、RelTRはforward時間、Qwenは各画像で新規プロセスを起動するためロードを含むwall時間であり、そのまま速度比較できない。Qwenの終了コード0は有効JSONを意味しない。`analyze_qwen_core.py` はOpen Images分について、修復前のテキストを厳密に解析する。

`analyze_openimages.py` は4画像に各1件の正例を対象とする事後診断。関係ラベルの対応付けは実行後に作成したもので、一般性能の評価ではない。食卓注釈は推論前に作成した `annotations/manual_food_v1.json`、SHA-256 `a16a9e03f472ffbfef29f49a7f7fb75300c5956178232c423e45cf7ccc270fd5`。画像由来の観測と作業指示や隠れた情報を混ぜない。

既知BBox条件付きの関係試験は `python experiments/001/run_qwen_conditioned.py 2b` または `4b`。Open Imagesの関係注釈に含まれる物体名・BBoxを入力として渡すが、関係ラベルは渡さない。`analyze_conditioned.py` の事後的な述語写像は `holds` / `holding` と `on` のみ。画像のみの結果と別の条件として扱う。

PGSGは別のPython 3.10.22環境を使い、実際のインストール一覧を `pgsg-requirements-freeze.txt` に保存した。上流が指定するtorch 2.0.1とは異なり、今回のtorchは2.6.0+cu124。`google-bert/bert-base-uncased` revision `86b5e0934494bd15c9632b12f734a8a67f723594` のトークナイザーを `.local/weights/bert-base-uncased/` に配置し、vocab.txtのSHA-256 `07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3` を照合する。公式ソースの `all_categories_dict/vg/vg_motif_anno/categories_dict.json` のhashは `921bf429ec237aecbd95ecb773f825e3c590342f59505cfea15e1bfcb3683975`。

`python experiments/001/run_pgsg_smoke.py` は元のトークン設定で失敗した条件、`python experiments/001/run_pgsg_smoke.py hypothesis-rel-30528 all` は未検証のID対応を適用した36画像条件。再実行時は保存済み結果を別の場所へ退避する。上流の評価経路の画像寸法以外のtargets依存を切り離し、独自adapterで原画像サイズのみ渡し、GT後処理を呼ばない。生成トークンとID、推論結果、例外は画像ごとに保存する。上流の辞書や設定のパスにローカル配置を指定する互換変更は実行スクリプトに残している。速度・品質への影響は未検証。
