# 実験017　Kaggleでの追試とTUM検索

[作業計画](PLAN.md) ｜ [実行記録](records/) ｜ [元の設定と欠測](../analysis/RECORDS.md) ｜ [分析基準版](https://github.com/TakashiSasaki/SceneGraph/tree/11aa2981e1d88035c622c7130c95bafbed791b61)

ローカルの工程472までを保存し、後続の実験を別の環境で実行する。Kaggleの非公開バッチを使い、実験001〜016のディレクトリは上書きしない。時刻は記録ファイル内でUTC、説明ではJSTを使用。実行ごとに試行IDを分け、後の成功で失敗を上書きしない。

## ここまでの結果

|試行|処理|結果|
|---|---|---|
|[CPU a2](records/sg017-cpu-20261230-a2/)|保存したグラフの再採点|4,032件の照合が完了。スクリプト全体で7.60秒|
|[準備 a1](records/sg017-assets-20261230-a1/)|重み・投影器・検出器12ファイルとLinux用アーカイブ2点|10,816,179,518バイトを検証。Linux版のバージョン表示でビルド13056を確認。60.82秒|
|[GPU a1](records/sg017-gpu-20261230-a1/)|開発8枚の再推論|T4を2枚確認。DINOの80要求と後処理8件、QwenとGemmaの各24件が正常終了。関係判定を実行中|
|[TUM a1](records/sg017-rank-20261230-a1/)|工程473の入力復元|6収録の1,185枚で画素と時刻が一致。最初のPNGのファイルハッシュが異なり、工程473に入る前に終了。174.98秒|
|[TUM a2](records/sg017-rank-20261230-a2/)|PNGの圧縮ライブラリを元の環境と同じzlib-ng 2.3.3に設定|1,185枚のハッシュが一致。索引336件と12,000行の再検査まで完了。順位付けを実行中|
|[速度 a2](records/sg017-speed-20261230-a2/)|同一128要求でT4×2の直列・同時実行を比較|実行中。PCでの元のHTTP処理は計77.647秒|

CPUのa1は提出前のローカル検査で依存ファイル `local_compare/records.py` の取得漏れを検出した。速度のa1も同じ検査で `reproduce/assets.json` の取得漏れを検出した。それぞれa2で修正して提出した。表の秒数はワーカー側のスクリプト開始から結果の書き出し直前まで。Kaggle側の順番待ち・成果物の保存待ちは含まない。

### 保存結果を再採点する

実験015の開発40枚と独立60枚で各36条件、計3,600件を比較した。元のグラフから採点した両端の検出・関係・逆方向・辺数が、元の記録と全件一致した。開発・独立別の再集計ファイルは、同じソースをWindows上で動かした場合のものとバイト単位で一致した。016の入れ子収納は24実行432件が一致し、そのうち完了44件、指定した向きで正しい関係は0件だった。再現できた件数を正解数に数えない。

リポジトリのルートで次を実行する。1行目は標準ライブラリだけで、提出したコードと記録の検証、静止画の全行と元の採点表の比較を行う。2行目は[軽量の環境](../../reproduce/MINIMAL.md)を準備し、元のグラフから採点し直す。

~~~powershell
python -B -X utf8 -S experiments/017/verify.py
python -B -X utf8 reproduce/check.py
~~~

## 提出内容を調べる

各試行の `submission.json` に試行ID、コードのハッシュ、基準版、申請した機器、制限時間、通信設定、提出時刻と応答時刻を記録。`environment.json` はKaggleが返したイメージの識別子等。`worker.py.gz` は提出したPython全体の圧縮コピー。稼働環境と実際の機器は `result.json` を確認する。失敗時に回収できた場合は `failure.json` を参照。`terminal.json` の確認時刻はワーカーの終了時刻と異なる。

Kaggleの入力ノートブックが版番号なしで返った場合は、予約した版番号との照合を未確認と記録する。GPUジョブは登録した全ファイルのサイズ・SHA-256をマウント直後に照合する。モデルは元の配布先を使用。Windows版の実行ファイルとDLLは使用せず、[llama.cpp b13056](https://github.com/ggml-org/llama.cpp/releases/tag/b13056) のLinux版とCUDA 12.8用のライブラリを検証する。GPUの割り当てや環境が違うため、所要時間は機器条件と併記する。

### 新しい環境で追試する

1. `python -B -X utf8 experiments/017/prepare.py cpu sg017-cpu-replay01 --owner USERNAME` で未使用のIDを指定する。出力は `.local/017/<ID>/` 。この操作はKaggleに送信しない。
2. 生成された `source.py` をKaggleの非公開Pythonスクリプトとして、インターネット有効、CPUで実行する。固定コミットから必要なファイルを取得する。Kaggle MCPの場合は `local_batch_submit` にソース本文と `request.json` の owner、run_id、machine_shape、timeout_seconds、enable_internet、kernel_sources だけを渡す。切断時は同じIDで `local_batch_lookup` を使う。
3. モデルを動かす場合は `assets` をCPUで先に実行する。成功を確認した非公開の出力を `gpu` の `--parent OWNER/NOTEBOOK/VERSION` で指定し、Kaggleでも同じ版を入力に添付する。T4が2枚ならモデルごとに1枚を割り当て、同じ実行中はロードしたモデルを保持する。台帳の書き込みと推論要求は直列で処理する。
4. TUMはCPUで `rank` を指定する。元のAVIと第472工程の証跡を復元して使う。素材の作者、変更箇所と利用条件は[元台帳](../016/tum_sources.json)・[取得手順](../016/PIPELINE.md)に記録されている。
5. 完了した版で `RESULT` 行のSHA-256とバイト数、試行ID、`result.json`、個々の出力を検証する。新しいIDでの追試では時刻等が変わる。既存試行の完全なコードを確認するには `worker.py.gz` を展開し、`submission.json` の `code_sha256` と照合する。非公開のアカウント情報や一時URLは記録に含めない。
6. 速度試験には `speed` と同じ `--parent OWNER/NOTEBOOK/VERSION` を指定する。T4が2枚必要。画像内の候補数が変わっても比較できるよう、元の開発8枚から128要求を固定して使う。[選び方と処理順](PLAN.md)と元の応答を照合する。
