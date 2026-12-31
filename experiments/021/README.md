# 実験021　Kaggleの段階認識をGoogle Colabで続ける

[実験018の引き継ぎ](../018/HANDOFF.md) ｜ [元の工程表](../../catalog/queue.tsv) ｜ [区間ごとの実測](../018/stage-times.tsv) ｜ [累積の完了台帳](../018/completed.tsv) ｜ [公開記録](../018/records/)

目的は、GPUの利用枠や機種が変わっても処理済みの映像を使い回し、モデルごとの物品・関係認識を最後まで追跡できるか確かめること。Kaggleで一部を確定した工程を、Colabの専用GPUに引き継ぐ。T4を優先し、L4・A100も許容する。PCの工程482とは入力も出力先も異なる。別枠のGemma BF16の動作確認は[実験020](../020/)を参照。

|工程|データと方式|Kaggleでの確定枚数|元の記録|
|---:|---|---:|---|
|1363|TUM freiburg1_desk、shuffle、Qwen|12 / 89|[直前の受領記録](../018/records/sg018-stage-tum-20261231-a3/stage-1363.json)|
|944|同動画、K2、Gemma|23 / 89|[直前の受領記録](../018/records/sg018-stage-tum-20261231-a3/stage-0944.json)|
|1076|EgoViz、K2、Gemma|26 / 82|[直前の受領記録](../018/records/sg018-stage-ego-20261230-a2/stage-1076.json)|

1枚ごとに候補を抽出し、全景と局所の2方式で関係を判定する。完了した推論呼び出し数、2方式の処理が済んだ枚数、記録に成功した数、正答数を区別する。途中の区間を工程完了には数えない。全件の推論と再検証が済んだ時点で、[元の台帳](../018/completed.tsv)に実行と検証を1回ずつ計上する。

## 記録から検証する

リポジトリ直下でPython 3.12の標準ライブラリを使う。次の3コマンドはクラウドに接続しない。

```sh
python -B -S -X utf8 experiments/021/test_continuation.py
python -B -S -X utf8 experiments/021/collect_colab.py
python -B -S -X utf8 experiments/018/verify.py
```

- Colabの実行IDは `sg021-` で始まる。018と同じ `experiments/018/records/<実行ID>/` に保存する。実行設定と回収情報は `submission.json`、生成元は `source.py.gz`、ログは `worker.log.gz`、ハードウェアと環境は `result.json`、処理単位ごとの再検証結果は `stage-NNNN.json` にある。
- `graphs-NNNN.jsonl.gz` と `calls-NNNN.tsv.gz` はその時点までの**累積**。最新の検証済み区間を使う。[区間ごとの実測](../018/stage-times.tsv)の `new_*` は直前の呼び出し記録と各グラフが不変であることを確認してから増分を数える。異なるフレーム、処理内容、初期化負担が混ざるため、この表をそのまま同一条件の機種間速度比に使わない。
- 重みとサーバーのSHA-256、圧縮ライブラリのソース、PyAVホイール、全動画のハッシュと入力順を確認する。圧縮ライブラリのビルド結果は環境差があり得る。実際のハッシュと差異を記録し、各入力PNGと切り出しのハッシュも登録済み処理で照合する。
- 公開済みの原本は `python -B -X utf8 experiments/018/stage_archive.py --run 実行ID 工程番号` で取得・検証する。再確認時は `--offline` が使える。GitHub Releaseのタグは実行IDの先頭の `sg` を `evidence-` に置き換えたもの。公開前の区間や処理中のバックアップにはこのタグを仮定しない。

## 引き継いで実行する

1. 最新の確定区間、実行中のVM・バッチ・PC、対象の入力を照合する。実行中のIDは照会のみに使う。既に完了した区間は再投入しない。次の例は最初の受け渡し時の**ソース再生成専用**であり、現在の残作業を指定するコマンドではない。

   ```sh
   python -B -S -X utf8 experiments/021/make.py sg021-tum-q-20261231-b1 1363 T4 --work 2460 --reserve 240
   ```

2. 実際の投入時には別のIDにし、Colabの区間を引き継ぐ場合は `--prior 直前の実行ID` を付ける。第1区間はKaggleの固定済みソースと累積ZIPを使う。ソースとハッシュは `.local/021/<実行ID>/` に作る。GitHub公開資料と配布元から重みを取得するので、利用条件、空き容量、ネットワーク、利用枠を確認する。生成したコードに資格情報を含めない。
3. 占有するVMへ `/content/<実行ID>.py` として転送し、SHA-256照合後に `/content` で起動する。初回は `submission.json` の `command` と同じ形式を使う。外側の実行上限は準備込みの作業秒数、予備秒数、検証等の300秒の合計。端数のフレームを次の区間に残せる。実機は `nvidia-smi`、全層のGPU転送はサーバーログ、生成条件は元の実験016の記録と照合する。
4. 同じ専用VMを続けて使うときは、TUM初回の入力確認後、実行中に一度だけ [cache_inputs.py](cache_inputs.py) をそのVMで実行すると、重み、ビルド済みライブラリ、ホイール、動画を再利用できる。次の生成に `--reuse キャッシュを作った実行ID` を付ける。実際の計算前にもう一度照合する。キャッシュが消えたときは再利用指定を外し新しい実行IDを使う。
5. `/content/<実行ID>/` から `result.json`、`pins.json`、`stage-NNNN.json`、記載されたZIPを、専用ログとともに回収する。実行環境・設定・時刻・取得情報を秘密を含まない形で保存し、ログ末尾の `RESULT`、サイズ、各ダイジェストを突き合わせる。作業中の `checkpoint-*` は緊急用で、検証済みの完了記録に混ぜない。
6. 実行元では `.local/018/<実行ID>/remote/` に原本、`.local/021/<実行ID>/receipt.json` に回収記録を置く。`collect_colab.py --capture 実行ID`、`experiments/018/verify.py --write` と読み取り専用の検証を順に行う。次の割り当てがなければ専用VMを解放し、一覧と利用率を確認する。
