# 実験018　PCとKaggleの並列実行

[実験017の区切り](../017/) ｜ [追加工程の一覧](completed.tsv) ｜ [各試行の入力・出力・時間](records/) ｜ [所要時間とDGX Sparkの試算](forecast/) ｜ [開発動画と出典](../016/MATERIALS.md) ｜ [全1,854工程の原表](../../catalog/queue.tsv)

2026年12月30日、依頼により実験を再開。工程472までのPC記録、[473〜476のKaggle実行](../017/records/sg017-rank-20261230-a2/result.json)を保持し、依存するデータが確定した工程を空いている計算機に割り当てる。元の一括実行器の保留は維持する。同じ工程を両方で実行すると二重計上になる。

## 集計の読み方

原表で完了記録のある472件に `completed.tsv` の行数を足す。各行には工程番号・コマンド・経過秒・証拠ファイルとSHA-256を記録する。連続した通し番号ではない。開始のみ、部分出力、失敗、資材準備などの登録外の仕事は未加算。推論の正常終了と正解率は別に評価する。各処理の経過秒を足すと、並行区間が重なるため実時間を上回る。

最初のPC追加分は48工程。017までを合わせ524件、残り1,330件で並列実行を開始した。この時点では477のEgoViz全915枚のVLM処理は進行中。後続分は追補台帳を優先する。

Kaggle CPUで元動画から[TUM](records/sg018-tum-inputs-20261230-a1/result.json)と[EgoViz](records/sg018-ego-inputs-20261230-a1/result.json)の16,862枚を再生成し、登録済みの時刻とPNGハッシュが全件一致した。実行時間はそれぞれ約4分11秒、23分04秒。元動画の取得と展開、復号、照合を含む。起動待ち、PCへの結果転送、モデル推論は含まない。

|何を確認するか|処理と読み方|
|---|---|
|同じ画像・順序を使えているか|483・484で[DINO](../016/frame_dino/plan/)と[検索](../016/frame_mix/plan/)の計画を照合。Kaggleでは元動画を展開し、TUM 8,903枚・EgoViz 7,959枚を個々の画像ハッシュと時刻で検査する。|
|既存のDINO出力を信頼して使えるか|485〜498・539・578で2,610枚、13,050照会の保存配列を深く検査。K2の2,100枚と箱の補足510枚。再推論は含まない。|
|撮影順、等間隔、全コマで検出と検索がどう変わるか|[DINOの登録表](../016/frame_dino/plan/runs.tsv)の新規40区分、延べ16,352枚。K4の2,100枚はK2と同一画像を並べ替えて再推論する。重複画像を独立標本扱いしない。各画像に5照会、通常と幾何条件の2グラフ。|
|QwenとGemmaの直接生成で検索候補が残るか|622〜649。[箱1本とTUM 6本の各R1-Q、R1-G](../016/frame_one/reports/) の base フォルダーにK0・K1・K2別の集計、時刻、回答、出典を保存して再照合。検索候補は人手確認済みの正解を意味しない。|
|R3とR4の局所再判定の規模はどう違うか|609・612。[準備時の候補と依頼](records/pc-base-a1/)を番号別に保存。呼び出し数は分割前の見込み。後続のGPU実行時間や成績には算入しない。|

## 工程477の途中経過

[EgoVizの応答](records/pc-477/)は入力順で区切って保存する。ファイル名の範囲はクリップ内のフレーム番号とは異なり、K2全915枚のうち何枚目かを1から数えたもの。R0は自由記述、R1はグラフの直接生成。同じ画像について2つの最終記録が確定するまで保存しない。区間ファイルには試行の開始・終了時刻、設定、要求、モデルの生応答、デコード結果と各ファイルのハッシュがある。各 `artifacts[].text` をUTF-8に戻すと `metadata.path` のファイルになる。入力画像は `manifest.json.gz` の `config.sources` と[動画の復元手順](../016/frame_inputs/)から特定できる。

最初の25枚（箱1本の一部）のQwenは4096トークンに達したのがR0で10件、R1で23件。出力末尾で、長さ1〜256文字の同じ並びが4回以上、かつ512文字以上にわたって完全に繰り返されたものはそれぞれ3件と23件。末尾だけを検出した結果であり、すべての反復や原因を説明する指標ではない。関係の正解率とも異なる。

```powershell
python -B -X utf8 experiments/018/direct.py --model Q
```

公開された範囲のハッシュと試行の紐付けを再検査し、状態・生成時間・上限・反復件数を再集計する。工程477全体にはGemmaと両モデルの再判定も含む。途中の保存件数だけでは工程全体を完了と扱わない。

## PCで記録を点検する

リポジトリのルートでPython 3.12を使う。次の検査は標準ライブラリだけで動く。推論やダウンロードは行わない。

```powershell
python -B -X utf8 experiments/018/verify.py
```

原表とのコマンドとハッシュの一致、ログの終了状態、保存した回答のハッシュ、登録した分割と割当、Kaggleに送ったソースと返却JSONのダイジェストを検査する。公開リストを再生成するときだけ `--write` を付ける。Kaggleの状態照会、重みのダウンロード、全配列の再計算は別作業。

- PCの生の標準出力は番号別の `*.stdout`、時刻・終了コード・ハッシュは `events.jsonl` にある。UTCで記録。492〜498の初回は一時コピーに015の条件表がなく、インポート時に失敗。失敗記録には時刻、原因、元ログのハッシュを残し、ローカル固有のパスを含むスタックトレースは収録しない。修正した第2試行が全件成功。
- [復元の入口](../../reproduce/MINIMAL.md)に従って元のモデル、動画、K2の推論記録、016のPython環境を用意する。実行時のファイルは[配布資材](../../reproduce/assets.json)のハッシュで識別する。原データが揃った独立作業ツリーで `cpu.py .local/018/replay-checks checks` と `cpu.py .local/018/replay-base base` を実行できる。後者は準備用の新規出力先を使う。再実行時に既存の推論台帳を上書きしないこと。
- 477との競合を避けるため、492〜498は `frozen_ego.py .local/018/replay-frozen` で[既存の検出記録](../../reproduce/assets.json)の `k2-detector-ego` を使用した。配布ZIPを `.local/evidence/k2-detector-ego.zip`、展開物を索引指定先に置く。ZIPのハッシュと索引の21,057ファイルのサイズとハッシュを照合する。作業用の同一ボリュームに一時ハードリンクを作成する。

## Kaggleで再実行する

1. [017の手順](../017/README.md#新しい環境で追試する)で `assets` を作成。モデルは配布元からダウンロードし内容を検査する。ノートブックは非公開。第三者は自分のアカウントの資材を用意できる。
2. [各バッチ](records/)の `source.py.gz` が当時送信したスクリプト。展開したバイト列を同じフォルダーの `submission.json` の `code_sha256` で照合し、スクリプト形式で実行する。これは後から改訂した生成器でも当時の版を特定するための記録。チェックアウト先は[固定のコミット](https://github.com/TakashiSasaki/SceneGraph/tree/89ca9dfaa62dc8f3375539816b03364e0fa189ae)。ネットワークが必要。
3. 先にデータセットごとの `inputs` をCPUで実行する。DINOには017の資材と対応する `inputs` の成功版を添付する。GPU版には実際に認識されたT4またはL4が必要。選択画面と `enable_gpu` の記録だけでは判定しない。最初のL4限定試行ではT4が2基割り当てられ、計測前に意図どおり失敗した。L4の実測値は得ていない。
4. 新しいIDで作成する場合は `prepare.py` を使用する。下の例では `USER`、2つの入力のスラッグ、版番号、`HASH` を自分のものに置き換える。HASHはCPU実行結果の `outputs.index_sha256`。この生成器は送信せず `.local/018/<ID>/` にコードとリクエストを作る。EgoVizは `media-ego`、`ego-dino-sample`、`ego-dino-rest` を使う。

```powershell
python -B -X utf8 experiments/018/prepare.py media sg018-tum-inputs-replay --owner USER --shape None
python -B -X utf8 experiments/018/prepare.py dino-sample sg018-tum-sample-replay --owner USER --shape NvidiaL4X1 --parent USER/ASSETS/1 --parent USER/INPUTS/1 --media-run sg018-tum-inputs-replay --media-sha256 HASH
```

GPUごとに独立した作業領域を用意し、同じモデルを保持して収録ごとに実行する。検査プロセスにGPUは見せない。処理時間には最初のモデル読込が含まれ、別の区分と検査が並行する。1台あたりの速度、2台合計、バッチ全体の経過秒を区別する。異なるGPU・OS間の出力が常にビット一致するという前提は置かない。

## DINOの推論記録と検索の照合

保存した区分ごとの情報は `records/<実行ID>/job-XXXX.json`。生成済みのZIPは `archives.py` で一覧と検査ができる。引数には推論側の工程番号を選ぶ。オフラインの検査は `--offline --cache ディレクトリ`、新しい作業ツリーで原台帳を戻すには `--install` を付ける。インストール先に既存ファイルがあれば停止する。モデルの重みは同梱しない。

```powershell
python -B -X utf8 experiments/018/archives.py
```

DINOの検索は各コマの入力・出力を検査してから、同一収録のK2・equal・rest・shuffleをまとめて `frame_mix/lookup.py` の保存と再読込を行う。K4は順序を変えた新規推論。使用した台帳を合流後のVLM記録と取り違えないこと。

**箱の対照実験を再現するには**　[元の20条件](../016/frame_mix/reports/control/D/)に使ったファイルは `016-inventory.zip` 内の `box-k2-v1` と `box-gap-v1`。016の環境で次の2行を実行する。Gitの索引に登録済みのコードと公開ZIPから一時ディレクトリを作り、GPUを使わず照合する。

```powershell
python -B -X utf8 reproduce/restore.py --download-only --cache .local/evidence 016-inventory
python -B -X utf8 experiments/018/control.py
```

2026年12月30日の追試で、現行の `box-k2-v1` では各集計・回答・由来が一致した後、`proof.json` だけが不一致。後日追記した4つのログ（artifacts、attempts、predictions、tasks）が原因。公開時点の2台帳、計13,135ファイルに戻した結果、集計と証拠がすべて一致した。確認したダイジェストは `7d472481f57d66e8aabb820554aaf1835f0c61a7b724aa07235959e2c6ca159e`。この確認は追加の完了工程には数えない。
