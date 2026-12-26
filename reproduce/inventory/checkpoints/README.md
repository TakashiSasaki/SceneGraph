# 016の途中で保存した結果と未出力を区別する

[実行別](runs.tsv) ｜ [画像と方式ごとの予定・結果](images.tsv.gz) ｜ [終了した処理と入力・応答](tasks.tsv.gz) ｜ [公開版の内訳](../../releases/evidence-checkpoints-20261227.md) ｜ [実行の版](../../../catalog/versions.md)

**2026年12月27日に固定した8実行で、登録された出力枠は5,176件、書き出された記録は1,284件です。未出力の3,892件は採点対象から区別します。** 1,284件の状態は正常1,257件、生成の打ち切り15件、形式不正10件、不完全2件です。記述文だけの方式や空の結果も含むので、これは見つかった物の数や正解数を表しません。

|何を調べるか|実行|処理終了 / 登録|出力 / 予定|使い方|
|---|---|---:|---:|---|
|検出結果を固定して検索の違いを知る|fixture01|36 / 36|対象外|[台本を使う検索試験](../../../experiments/016/PIPELINE.md)。288枚と用意した観測から10条件を再計算。認識精度の根拠にはしない|
|DINOのしきい値、件数制限、位置規則を変える|synthetic-all-v1|2,592 / 6,048|1,152 / 4,608|同じ合成288枚に5種類の問い合わせ。R2の4条件が完了。後続の12条件はこの版にまだない|
|動画から選んだ8コマで両モデルの初回記録を比べる|ego-pilot-v1|104 / 168|64 / 128|正常54、打ち切り6、形式不正4。以前の72処理終了時点を含むので加算しない|
|箱の代表8コマで認識の抜けを探す|box-anchor-v1|104 / 168|64 / 128|正常49、打ち切り9、形式不正6。[後続の再検索](../requery/README.md)は別条件|
|Gemmaの段階処理がどこで止まったか|fs-v1-ego-ego_7115c084e3af-k2-G|44 / 44|2 / 120|[先頭コマの診断](../../../experiments/016/frame_stage/first_audit/README.md)。2件とも不完全。残り118件は未出力|
|同じ画像でQwenは完了したか|同じ収録のk2-Q|16 / 16|2 / 120|先頭コマの全景・局所の2件が正常。連続60コマの精度推定はできない|
|旧設定を実測に含めてよいか|render-stage-G-v1、Q-v1|各0 / 0|各0 / 36|各6枚分を登録しただけ。[処理したv2](../../STAGES.md)と区別する|

「処理」には検出、物品の列挙、記述、確認、最終記録の作成などを含みます。画像あたりの処理数が動的に変わる実験では、登録済みの処理がすべて終わっても、撮影した全画像を処理したとは限りません。たとえば先頭コマは1枚から2件の記録を作るのにQwenで16処理、Gemmaで44処理を使いました。

## 表だけで調べる

公開された表から計2,896件の終了処理を追えます。同じ実験を途中から再開した場合は [実行別](runs.tsv) の `manifest_sha256` と `summary_sha256` の組で版を照合してください。

- `images.tsv.gz` の単位は `run × condition × image` です。`pending` はまだ出力がありません。打ち切りや不正で最終記録が空のときは、`output_path` から出力前の情報を調べられます。
- `tasks.tsv.gz` には実際に終了した処理の `task`、親のID、入力と応答の場所、元のファイルの照合値があります。画像別表と `run`、`task` を合わせます。`request` は登録内容も含めて計算した値です。
- 復元先は `.local/checkpoints-016/20261227/runs/<run>/` です。各パスはこの下の相対パスです。`source` は記録当時の保存先です。元のフォルダーにコピーし直す必要はありません。

## 公開データから照合する

作業用に別のクローンを使います。[軽量取得の手順](../../MINIMAL.md)を使う場合は、`Get-Content -Encoding ascii reproduce/sparse-checkpoints.txt | git sparse-checkout add --stdin` で追加します。例はPython 3.12とPowerShellです。以下の検算は標準ライブラリで動きます。

~~~powershell
$p = '.venv/Scripts/python.exe'
& $p -B -X utf8 -S reproduce/estimate.py checkpoints
& $p -B -X utf8 -S reproduce/restore.py --link checkpoints
& $p -B -X utf8 -S reproduce/checkpoints.py
& $p -B -X utf8 -S reproduce/test_checkpoints.py
~~~

合成のDINOだけなら、`checkpoints` の代わりに `016-synth-dino 016-demo-inputs` を取得し、`reproduce/checkpoints.py synthetic-all-v1 --pixels` とします。実写の画素照合には既存の `finder-evidence`、旧設定の合成3Dには `render` を使います。サービスのログは任意の `016-checkpoint-logs` に分けています。

## 元動画と生出力でさらに確かめる

下の手順では上記を含む10 ZIP、計572,850,314バイトを使います。検算はCPUで行います。初回のDINOの再構成では指定の版のトークナイザーを取得し、大きさとSHA-256を確認します。取得済みなら `--offline` を付けられます。重みや推論サーバーは不要です。

~~~powershell
& $p -m pip install -r reproduce/replay.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -B -X utf8 -S reproduce/restore.py --link checkpoints 016-checkpoint-logs finder-evidence render 016-requery-media
& $p -B -X utf8 -S reproduce/restore.py --verify --offline checkpoints 016-checkpoint-logs finder-evidence render 016-requery-media
& $p -B -X utf8 -S reproduce/checkpoints.py --pixels
& $p -B -X utf8 reproduce/checkpoints.py fixture01 --pixels --fixture
& $p -B -X utf8 reproduce/checkpoints.py fs-v1-ego-ego_7115c084e3af-k2-Q fs-v1-ego-ego_7115c084e3af-k2-G --pixels --first-frame
& $p -B -X utf8 reproduce/checkpoints.py ego-pilot-v1 box-anchor-v1 synthetic-all-v1 --pixels --rebuild
~~~

- `--fixture` は新しい一時ディレクトリに台本の検索結果を再生成し、記録と4ファイルを照合します。
- `--first-frame` は[元の動画と出典](../../releases/evidence-requery-20261226.md)を使い、先頭コマを復号して60処理の保存応答から元の9表を検算します。
- `--rebuild` はDINOの配列1,520件、実写の保存応答64件を使い、1,280件の出力を照合します。画像は別の試行と重複する場合があります。同じ物品を別の角度から撮った画像もあるため、独立した件数には換算できません。
