# 8場面の静止画から物品と直接の収納先を選ぶ追試

[比較条件と判定方法](PLAN.md) ｜ [固定した入力台帳](design.json) ｜ [元の写真と注釈](../../../experiments/016/still_storage/README.md) ｜ [DINO候補の出所](../../../experiments/016/scope_grid/dedup/photos/RESULTS.md)

画像ごとに1問、対象を先頭1件か最大3件から選びます。たとえば[手前中央の赤い菓子](../../../experiments/016/still_storage/evaluation/queries.jsonl)の写真 p19 では物品候補22個の先頭3個に、位置規則が選んだ周辺の箱などを加えます。GemmaとQwenに同じ全景画像と質問を渡し、品名も答える条件と、1本の関係だけを答える条件を比較します。対象が分からないときや相手を断定できないときは保留できます。

[物品と収納先が候補にそろうかを試す追加実験](inventory/README.md)では、DINO、Qwen、Gemmaの全7通りの組み合わせを、列挙の上限を変えて比較します。

## 公開した判定を再現する

[結果と限界](RESULTS.md) ｜ [比較画面](review.html) ｜ [600行の判定表](trials.tsv) ｜ [追加データ](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-location-20261222)

Gitで取得した `trials.tsv` から、モデルごとの一致、不一致、保留、無効、候補なし、増減した写真の番号を再集計できます。Pythonの標準ライブラリだけを使います。全600行で重複や不足、回答と参照の一致、合意した判定の組み合わせを確認します。列 `vs_D` は位置規則、`vs_labels` は品名あり、`vs_1` は先頭1件を基準とした変化です。

~~~powershell
py -3.12 -B -X utf8 reproduce/locate_pairs.py
~~~

画像と生応答から検算するときは、[軽量な導入手順](../../MINIMAL.md)の手順1と2に続けて次を実行します。固定版は `--branch evidence-location-20261222` です。重み、GPU、PyTorchは使いません。初回は2個のZIPで12,287,387バイト、画像をすでに復元した場合は `cpu-locate-first` だけで624,254バイトです。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-locate-first
& $p -B -X utf8 reproduce/locate.py first --verify --compare
& $p -B -X utf8 reproduce/locate_review.py first --check
~~~

実行後に取得したフォルダーの `reproduce/cases/location/review.html` をブラウザーで開きます。写真、候補数、出力書式を選んで方式を押すと、選ばれた物品とその相手、参照の位置を確認できます。候補のボタンで任意の枠を重ねられます。画像や応答へのリンクは復元先の相対パスなので、HTMLは元の場所で開いてください。画面にある「復元した応答」のリンク先と同じフォルダーに `response.bin` があります。

表のSHA-256は `dc7d95e40c90e88fb637b0e881f376c1d5b7fbed340226676f40f9aafc9c12e9`、画面のSHA-256は `0a43f363d562fa9f93dcde60c9e66c7e458e30972a4027dbf681d5af5bf18164` です。

## 入力を照合する

[軽量な導入手順](../../MINIMAL.md)の手順1と2で `master` を準備します。追加のGitファイルは約5 MiBで、通常のクローンなら最初の行を省略できます。[24枚だけのZIP](../../ARCHIVES.md)は約11.1 MiB。展開後は11,656,440バイトです。モデル、GPU、PyTorchは必要ありません。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images
& $p -B -X utf8 reproduce/locate.py
& $p -B -X utf8 -m unittest discover -s reproduce -p test_locate.py -v
~~~

画像・質問・DINOの検出候補・位置規則・送信本文を照合します。検出候補は[既存の保存グラフ](../../../experiments/016/revisit/labels/photos/expanded/graphs.jsonl.gz)のままです。[入力を作るコード](../../locate_inputs.py)は設問から物品名などの手掛かりだけを取り出します。対象の正解IDと親のIDは[採点処理](../../locate_score.py)で初めて照合します。

- 192条件を登録。5問の40条件は、DINOの候補一覧に対象の種類がないため回答なし。
- 3問は対象の候補が1個だけなので、先頭1件と最大3件の要求が同じです。各モデル・各書式で一致する12件を共有し、送信するのは140件。
- 入力台帳の照合値は `154169ea752ff60b28a8e8c1005e5d56b6e86845c68543117c80a5262cde53b6` です。テストの応答は動作確認用です。

物体の候補がどのようにできたかも、[DINOの検出456件](detector/README.md)を追加して調べられます。[CPUで検出から収納先までを実行する手順](linked/README.md)では、検出結果が変わったときに必要な判定だけを再推論できます。以前の `016-images render` を復元済みの場合、`panel-images` の24枚は同じ場所にあるので再取得は不要です。

## 手元で再推論する

Windows x64、Python 3.12を使用します。[重みを配布元から取得](../../models.py)し、元の試行と別のラベルで実行します。DINOは保存済みの検出を使用します。各モデルは連続して使い、再開時には終了した応答を確認して未処理の要求だけを送ります。

~~~powershell
& $p -B -X utf8 reproduce/models.py Q G cpu
& $p -B -X utf8 reproduce/locate.py local --threads 4 --prepare-only
& $p -B -X utf8 -u reproduce/locate.py local --threads 4
& $p -B -X utf8 reproduce/locate.py local --verify
~~~

結果は `.local/cpu-still/cpu-locate-local/comparison.json` に保存します。`calls` に推論、`baseline` に位置規則だけの回答、`rows` に各判定と合意による案内、`totals` に実写と合成に分けた集計が入ります。`raw` の試行IDで質問、HTTP応答、形式検査を確認できます。CPUの種類や実行環境で応答は変わり得ます。

実写の参照は仮注釈を含みます。写真ごとの[出典](../../../experiments/016/still_storage/panel/catalog.jsonl)と[利用条件](../../RELEASE.md)を参照してください。
