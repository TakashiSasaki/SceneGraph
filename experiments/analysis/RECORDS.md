# 追試で設定・所要時間・結果を探す

[分析の入口](README.md) ｜ [実験別の読み方](EXPERIMENTS.md) ｜ [担当別の計画](PLAN.md) ｜ [検査コード](audit.py)

2026年12月29日、[基準版 bb30d1f1](https://github.com/TakashiSasaki/SceneGraph/tree/bb30d1f13ea0a7029bcaf17612e840525d950def)から作成。会話やファイルの更新時刻に頼らず、残っている設定・出力・計時を調べた。**実験001〜016に結果文書がある。全条件が実行済みという意味はない。** とくに進行中のTUMは、検出時点の配布ZIPと、その後Gitに追加された[直接生成](../../reproduce/inventory/direct-replies/tum/RESULTS.md)・[再判定](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)を分けて読む。

|資料|何を1件とするか|設定と結果の残り方|計時を確認した範囲|
|---|---|---|---|
|[001〜014](early.tsv)|出力・診断・対照・動作確認の記録行|142組の条件、14,281行。原画ハッシュとGitのファイルIDあり|14,269行に時間値。本試験13,547行には全てあり|
|[015・016の公開共通集計](../../catalog/journals.md)|採用した配布版の試行|267設定。うち256設定で開始記録あり。開始ゼロの11設定は計時対象外|開始429,126、終了429,125、時間あり429,122|
|[共通集計がない43設定](additional-times.tsv)|開始と終了の対応する試行|全て設定と履歴あり。正常727、失敗1|728件すべてに秒数あり|
|[別形式の5設定](additional-times.tsv)|工程、実行全体、動画の処理単位|4件の完了ファイルと1件の確定ファイル。別途動画の分割処理票あり|工程16、全体1、動画262組。重複する範囲を含むため合計しない|

下3行の[設定別台帳](runs.tsv)は315件。登録ファイルと対応する集計・タスク履歴・確定記録を、対象の98 ZIPで個別に照合した。登録用は `manifest.json` が312件、`config.json` が3件。試行単位で照合した299設定では、終了429,853件のうち計時429,850件。未計時のまま完了した成功試行はこの範囲では見つかっていない。**この数は正解数・画像数・独立標本数のいずれでもない**。失敗や同一対象の再試行を含む。別版・後続の推論はこの件数に足さない。

## 保存結果から実際に再現した範囲

|対象|再検算で行ったこと|確認できたこと|
|---|---|---|
|001〜014|基準版の26,135ファイルを一時ディレクトリに復元し、各実験の検証・採点・分析処理31件を実行。再生成するファイルは一時コピーから先に除外|[集計と検算の38ファイル](replayed.tsv)すべてが一致。JSONはキー順・空白・改行、文書は改行形式を正規化。配列と行の順は保持|
|015|[保存済みグラフを再採点](../../reproduce/check.py)。開発40枚と独立60枚で各36条件を照合|開発1,440件と独立2,160件、合計3,600件の評価が一致。対象は各画像の指定した正例|
|016の入れ子|同じ検査でC02の24実行を再採点し、[P7の追跡](../../reproduce/storage_case.py)を照合|432件を再採点。完了44件、指定方向が合うもの0件。この0件も元の結果どおり。P7の例では親候補が確認用の12枠に入っていない|
|016の収納写真|[写真側からの検索と写真をまたぐ検索](../../reproduce/storage.py)の採点を再実行|実写16枚・合成8枚、54方式、1,296グラフ、46,656件の評価を再現。写真や問いを繰り返し使った件数で、写真は24枚|

初期の[再集計スクリプト](replay_saved.py)は履歴のあるGitコピーで実行する。`reference_sha256` はGitの基準版から自動改行変換を無効にして取り出したバイト列、`normalized_sha256` は再集計との比較用の値。Windowsで作業中のファイルは改行形式だけで前者が変わる場合がある。Windowsでは一時ディレクトリに約600 MB分のファイルと作業用領域を要する。標準ライブラリのみを使用。Gitの部分クローンなら `--fetch-sources` を加えて不足分をまとめて取得できる。`early_settings.py` にも同じオプションがある。後半は[軽量の追試手順](../../reproduce/MINIMAL.md)にある依存ライブラリを準備する。

```powershell
python -B -X utf8 -S experiments/analysis/replay_saved.py
python -B -X utf8 reproduce/check.py
python -B -X utf8 reproduce/storage_case.py
python -B -X utf8 reproduce/storage.py
```

### モデルと実行環境の原本

[ファイルの対応表](model-files.tsv)にリポジトリ・版・ファイル名・SHA-256を記録。独立静止画 `test-v1` と動画 `tum-k2-v1` が登録した46ファイルは一致した。Qwen3-VL 4B本体と投影器、Gemma 4 E4B本体と投影器、Grounding DINO Tinyの8ファイル、Windows用llama.cpp b13056の34ファイル。007のQwen4 35Bと投影器も含めた48ファイル（37,036,032,041バイト）は元のPCで読み直して一致した。さらに `experiments/001/verify_materials.py` で原画、3Dシーン、Qwen 2B、RelTR、PGSGなどを含む56ファイルを照合済み。両者には重複がある。これはローカルに保存された原本の確認。第三者の環境で入手できるかは[取得手順](../../reproduce/models.py)と各配布元で確認する。

```powershell
python -B -X utf8 -S experiments/analysis/model_files.py
python -B -X utf8 -S experiments/analysis/model_files.py --archives .local/evidence
python -B -X utf8 -S experiments/analysis/model_files.py --local
```

1行目はGitにある配布情報の照合、2行目は `test-v1-records.zip` と `k2-detector-tum.zip` の登録内容も照合。最後は手元に全48点がある場合だけ。Gemma本体の位置が違う場合は `--gemma` にパスを指定する。どの手順も重みを推論エンジンに載せない。元のGPU・ドライバ・CPU負荷・入出力速度が違う場合、同じ経過時間は期待できない。

## どこに欠測があるか

- **002**　[DINOの空白画像](../002/dino-blank-probe/result.json)は、[コード](../002/dino_blank_probe.py)で3種類のプロンプトごとに1回推論し、それぞれ4閾値で後処理した。12行に語句・閾値・出力はあり、個別の経過秒は未記録。12回の推論として数えない。
- **015・016の共通履歴**　[時間の欠測と開始だけの試行](exceptions.tsv)に、ZIP、元ファイル、行番号、タスクID、試行ID、後の成功IDと秒数を載せた。`cpu2-rack-common-v1` で1件、`cpu2-revisit-v1` で2件は中断扱い。3件とも後の同一タスクは成功し、順に約18.06秒、10.14秒、10.10秒。後続の秒数を中断分に代入しない。`bin-wisdom-transfer-v1` の `D/b34190b1beb2d9e31/1` は配布版末尾で開始のみ。失敗・成功・0秒のどれにも補完しない。
- **開始記録なしの11設定**　配布時点で `cpu-book-` 3件と `cpu-rack-` 2件は登録済みだが未開始。`ego-k2-r5-` と `tum-k2-r5-` 各2件、`render-stage-` 2件は登録タスク0件。類似名の別実行や後日の結果は[版別台帳](../../catalog/versions.md)で確認する。
- **開始だけの1件の扱い**　[WISDOMの初回起動](../016/bin_counts/holdout/README.md)はGPUが無効になり、終了31件が全て失敗、1件が中断。採点結果には含めていない。[修正版v2](../016/bin_counts/holdout/RESULTS.md)は旧出力を流用せず320件全て成功した。40枚の入力と設定のうち実行名・コード以外の一致を公開ZIPで検査した。同じ対象は0.322秒で完了。要求のハッシュは変わっているため、これをv1の欠測値として使わない。
- **未送信と人手評価**　[014の前段打ち切りに伴う省略](../../catalog/omitted.tsv)38件には後段の生成時間は生じない。011・012や015の審査欄が空なら採点を推定しない。自動集計の再現と人間による正誤の確定を分ける。

## 1条件から元の記録へ戻る

### 001〜014

1. [番号別一覧](early.tsv)で `setup` と `report` を読む。`code` は代表的な実装の入口。実行コマンドと準備は各計画、[001の環境・取得元](../001/REPRODUCE.md)、[003の原画と評価](../003/REPRODUCE.md)、[014の手順](../014/WORKPLAN.md)へ戻る。
2. [条件表](../../catalog/early-batches.tsv)で `series, batch, model, mode, candidate, max_tokens` を選び、[出力記録](../../catalog/src/early_records.tsv.gz)で `purpose, unit, group, image_id, image_sha256` を併用。取得済みの出力の再利用を新規推論に含めない。
3. `path, part, item, git_blob` が保存先。要求と応答に参照先が記録されているのはそれぞれ13,938行と14,022行。`-` の場合は同じファイル内の値、コード、モデル設定を確認する。014のテキスト抽出4,546行は `parent_record, parent_hash, line_endings` から元の記述を復元する。
4. `seconds` に複数の測定値が入る場合は `|` で分ける。`time_kind` を必ず添える。推論だけ、起動込み、複数回平均など、計時区間をそろえて比較する。

### 015・016および追試

1. [設定別台帳](runs.tsv)で `run` と `registration_sha256` を選ぶ。同名の実行や重複する配布版がある。`config_zip, config` が設定、`result_zip, result, result_sha256` が集計・確認用記録。ZIP名から[配布タグとサイズ](../../catalog/packages.tsv)を引き、[公開版の復元手順](../../reproduce/ARCHIVES.md)で必要分だけ取得する。`.local/` はZIP内の元の相対パスにも現れる。
2. `summary` の場合は[実行末尾](../../catalog/journals.tsv)と[工程別時間](../../catalog/timings.tsv)を `registration_sha256` と `selected=1` で絞り、`source, path` を照合する。より新しいローカル集計がある場合でもここでは公開ZIPを使う。集計後に終了した試行があるため `summary_*` と末尾の件数が異なることがある。
3. `events` や `seal` は[追加の計時](additional-times.tsv)で `registration_sha256` を引く。`field` はJSONLの行番号と項目またはJSON内のキー。`subject` はタスクIDまたは動画の組内のコマ数。`video_batch` は3,089コマを262組に分けた記録。`run_total` と内訳の `component` は重複する。経過時間が公開されていない区間は推計で足さない。
4. 個別の原因には[保存仕様](../015/RECORDS.md)を参照し、実在する `tasks.jsonl` の選択試行を `attempts.jsonl` に結合する。`artifacts.jsonl` から要求・応答・結果のハッシュを追う。[条件別](../../catalog/conditions.md)、[推論の共有](../../catalog/inferences.md)、[016の画像別](../../catalog/records.md)も使う。配布時の版や実行の種類によりファイル構成は異なる。
5. `attempt_us` と `total_us` はマイクロ秒。各試行を丸めてから合計。`seconds` は秒。工程が待った時間やモデル切替込みの時間は[共通実行リスト](../../catalog/queue.md)、起動と使用率は[サーバー記録](../../catalog/servers.md)を見る。これらと試行時間は重なる。合算して実験期間としない。

## どこまで実行条件を特定できるか

### 初期の70組

[本試験の設定確認](early-settings.tsv)は `purpose=main` の13,547行に限定。条件IDは [early-batches.tsv](../../catalog/early-batches.tsv) と共有する。プロンプトと乱数種が存在するかなど、確認した項目を `checked_fields` に明記した。実験002の診断、動作確認、追加対照、014の旧版はこの70組に含まない。

|設定の持ち方|行数|確認した項目と限界|
|---|---:|---|
|要求ごと `request`|13,247|プロンプト本文、モデル欄、温度、乱数種、生成上限。モデル欄が `local` なら実際の重みは起動したサーバーの記録と照合する|
|実行群単位 `batch`|144|001のQwen・DINO・RelTR。指示やしきい値とモデルの参照先。Qwenの72行は温度0、個別の乱数種の明示なし|
|各出力 `per_output`|36|001のPGSG。長さ・ビーム数・サンプリング・乱数種とトークン対応の仮説を保存。ID対応の妥当性は未確定|
|実験単位 `experiment`|120|003・004のDINOと003のRelTR。しきい値・候補上限などを設定から取得。実行環境は各方式の `environment.json` を参照|

### 015・016で当時のプログラムを見つける

[登録からの参照](code-links.tsv)を `registration_sha256` で絞り、[ファイルの所在](code-versions.tsv)へ `sha256` で結合。登録書にプログラムの参照がある271設定、親キャンペーンの設定ハッシュを介した41設定、登録時の計画書を介した3設定。合計3,403参照、異なる209版をバイト単位で照合した。探索した項目は `.py` のファイル名、`code`、`program`、`code_sha256`、`helper` に格納されたSHA-256。明示的な参照の照合であり、登録されていない依存コードや実行環境の完全性を証明するものではない。

206版はGit履歴の `revision, path, blob` から取り出せる。`revision` はそのバイト列が存在するコミットで、実行当日の全作業ツリーを表すわけではない。残りは配布ZIPの `recipe` に原本がある。

|配布ZIP|一致した当時のファイル|
|---|---|
|`016-inventory`|`experiments/016/runs/box-requery-v1/recipe/requery.py`|
|`016-observations`|`experiments/016/runs/cpu-book-common-v1/recipe/cpu_detection.py`。棚・倉庫の6設定で同一|
|`016-observations`|`experiments/016/runs/public-rank-v1/recipe/rerank.py`|

```powershell
python -B -X utf8 -S experiments/analysis/source_index.py --run test-v1
python -B -X utf8 -S experiments/analysis/source_index.py --run test-v1 --copy-to .local/reference-test-v1
python -B -X utf8 -S experiments/analysis/source_index.py --run box-requery-v1 --archives .local/evidence --copy-to .local/reference-box-v1
```

最初のコマンドで所在を表示する。コピー先はまだないフォルダーを選ぶ。ハッシュ別のフォルダーに読み出した参照用の原本であり、そのままモデルを実行するディレクトリではない。同名の実行は登録ハッシュを `--run` に渡す。過去のコミットから取り出すにはGit履歴、`zip` の場合は該当ZIPが必要。既存の作業ディレクトリと元の結果を変更しない。

### 研究で使う範囲を決める

- **結果の再集計**　対象・入力・条件・採否・評価規則がそろう表で行う。未審査の辺に対する適合率、記録のない時間、撮影されていない物の所在は対象外。再計算した分母が原報告と一致するかを確認する。
- **速度の比較**　同じ機器、入力、計時区間、試行の扱いを確認したものに限る。途中終了、再試行、未送信を開示する。001のQwenの `wall_seconds` は画像ごとに起動・終了を含み、常駐サーバーの呼び出し秒とは比較できない。
- **モデルからの再実行**　コードの照合に加えて原画、重み、投影器、ライブラリ、起動条件の一致を確認した範囲を列挙する。外部配布元の消失、ライセンス上の制約、未記録の環境差はケースごとに残り得る。入力や版が異なる場合は同じ実験の再現と区別して報告する。

## 再検算

リポジトリのルートでPython 3.12の標準ライブラリを使う。次の操作で推論は始まらない。

```powershell
python -B -X utf8 -S experiments/analysis/audit.py
python -B -X utf8 -S experiments/analysis/guide.py --workload
python -B -X utf8 catalog/query.py early --where series=002 --where batch=dino-blank-probe --limit 2
python -B -X utf8 catalog/query.py timings --where selected=1 --where name=cpu2-revisit-v1
```

最初のコマンドはGit収録の表から件数と台帳の整合を検査。以下は原本まで検査したい場合。`.local/evidence` は配布名のZIPを置いたディレクトリの例で、未取得のZIPは自動取得しない。`--write` は原表を更新する担当者だけが使う。

```powershell
python -B -X utf8 -S catalog/early_capture.py
python -B -X utf8 -S catalog/journal_check.py --archives .local/evidence --hash-zips
python -B -X utf8 -S experiments/analysis/audit.py --archives .local/evidence
python -B -X utf8 -S experiments/analysis/audit.py --archives .local/evidence --all-runs
```

3番目は追加の時間と欠測を9 ZIPから再計算する。対象は `016-bin-video`、`016-inventory`、`016-observations`、`016-replications`、`016-retrieval`、`016-tum-encoders`、`deadline-cpu-ego`、`deadline-cpu-first`、`deadline-cpu-tum`。4番目は全315設定と対応記録も検査。どちらもZIPを展開せず照合する。


当時のコードや初期の実行条件まで検証する場合は、Git履歴のある作業コピーで次を実行する。後者には登録ファイルを収めた配布ZIPも必要。

```powershell
python -B -X utf8 -S experiments/analysis/early_settings.py
python -B -X utf8 -S experiments/analysis/source_index.py --rebuild --archives .local/evidence
```

この検査は全モデルを再度動かした結果ではない。再採点は[軽量な追試](../../reproduce/MINIMAL.md)、生の応答の照合は[直接生成の復元](../../reproduce/DIRECT_REPLIES.md)、再推論は[元の実行条件](../../reproduce/README.md)から選ぶ。原画の再取得、公開元の利用条件、重みと投影器の版、量子化、起動引数、プロンプト、モデルの実効上限、ハードウェアを確認し、異なる構成での実行には別のIDを付ける。重みを含め全てがGitに同梱されるわけではなく、元データの取得可否や同一の出力・所要時間は保証できない。
