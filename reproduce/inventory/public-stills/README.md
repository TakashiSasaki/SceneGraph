# 静止画で拾った物は日本語の検索で何位に出るか

**[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/public-stills/view.html)** ｜ [検出と語彙の内訳](DETECTION.md) ｜ [Qwen と Gemma の出力](direct/README.md) ｜ [配布資料](../../releases/evidence-stills-20261227.md) ｜ [カタログ](../../../catalog/README.md)

開発用の実写38枚を1枚ずつ指定して、棚、本、箱などの同じ10問を尋ねました。物品が写っている写真を探すときは、別の[写真をまたぐ検索](../../../experiments/016/still_storage/search/across/README.md)を参照してください。収納の親や階層は[収納場所の比較](../../../catalog/cases.md)で確認できます。

<a id="viewer"></a>

## 原画と検出枠を見る

1. 比較画面の HTML を保存し、ブラウザーで開きます。表と枠は単体で閲覧できます。原画は [016-images.zip](https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-20261221/016-images.zip) を「原画の読み込み」で選びます。ブラウザーで ZIP と38枚の照合値を検査します。外部に画像を送信しません。
2. 初期表示は「本はどこ」です。左を全景、右を全景＋分割にしています。右の「最初の一致」を押すと、左1位と同じ座標の本を確認できます。「候補順を確認する」で別の候補も見られます。
3. 「同点を並べる順」を変更して、同じ認識結果で順位が変わる箇所を調べます。元のID文字順で「左だけ一致」を選ぶと該当する6問が残ります。「絞り込み結果をTSV保存」で左右12行が手に入ります。未判定と不在の場合は得点を付けません。

## 知りたいことから表を選ぶ

|知りたいこと|最初に見る資料|分析の単位|
|---|---|---|
|小物の見落としは減ったか|[語彙・大きさ別](strata.tsv) と [定義](DETECTION.md)|元の正例枠を固定し、同様の名前を出せる語彙内に絞る|
|検出を増やすと「どこ」の1位も増えたか|[11条件](detectors/methods.tsv) と [55組の増減](detectors/pairs.tsv)|位置と名前は626枠。検索は枠のある42問、不在は別の12問|
|どの質問で首位が変わったか|[全景に対する増減](detectors/changes.tsv) と [正例の一致順位](detectors/ranks.tsv)|方式と質問IDを揃える。元の1位と同じ名前・座標の候補が何位に残るかは `left_top_in_right`|
|同点のまま順序だけを変えるとどうなるか|[同点の範囲](detectors/ties.tsv)・[別の順序の集計](detectors/order.tsv)・[実際の候補順](detectors/orders.tsv.gz)|元の1位と上位3件を別々に採点。数値順と検出スコア順は事後分析|
|棚を見つけたのに名前が合わない理由は何か|[1問ずつの対応](paths.tsv)・[分類別](by-class.tsv)・[質問対象別](by-target.tsv)|同じ位置でも検出の採点名と検索用の別名が違う。質問ごとの一致と枠数を区別|
|写真の説明を作る場合と直接グラフを作る場合の違いは何か|[記述と直接生成](direct/methods.tsv)・[出力の種類](direct/snapshot.tsv)・[直接生成とDINO](direct/against-dino.tsv)|一方だけ失敗した写真も残す。説明文から位置を採点しない|
|候補なしと位置違いのどちらが多いか|[検索段階](stages.tsv) と [全質問のDINO](detectors/queries.tsv.gz)・[記述と直接生成](direct/queries.tsv.gz)|正例42問で認識失敗、空、文字検索の候補なし、位置不一致、最初の一致順位に分ける|
|推論の追加回数と使い回しはどれだけか|[照会一覧](detectors/calls.tsv.gz)・[繰り返し](detectors/repeated.tsv)・[旧版と今回](direct/versions.tsv)|同じ数値配列を再利用した結果と、同じ照会を実際にやり直した結果を区別|

### 位置と検索順位が別の方向に動いた例

同じ写真に全景と4分割を使うと、正例626枠で位置が一致した数は123から177に、名前も一致した数は66から79に増えました。正例42問で検索1位が正例枠と重なった数は21から16に減りました。1問が改善し6問が悪化しました。上位3件はどちらも23問ですが、内訳は3問改善、3問悪化です。

|方式|位置と名前 / 626|1位 / 42|上位3件 / 42|全順位 / 42|不在で候補を提示 / 12|
|---|---:|---:|---:|---:|---:|
|全景 R2-D|66|21|23|23|6|
|分割のみ R2-tile|72|14|20|23|7|
|全景と分割 R2-full-tile|79|16|23|26|7|
|単語別 R2-single|102|22|27|31|12|
|単語別・名前固定・低閾値 R2-single-fixed-low|125|17|26|35|12|

1位から外れた6問はいずれも、元の1位と同じ名前・同じ座標の枠が、右側の先頭と同点で残っています。例の写真 `caa59ce4f210e906` では、`book` の枠 `n5` が1位から26位になりました。全景＋分割では27件の候補が同点で、IDの文字順では n11 が n5 より先にきます。検出スコア順では9位、ID数値順では1位です。

### 同点の順序を変えた事後分析

[元の順位付け](../../../experiments/016/history.py)は文字の一致、属性などの得点が同じときにIDの文字順を使います。全景＋分割の42問のうち、先頭が同点の問いは28問、同点内に正例枠と重なる候補と重ならない候補を両方含むのは20問です。先頭に同点がある場合の検索状態は `ambiguous` です。候補の1位を測っても、場所を確定したという意味にはなりません。

同じ候補と一次得点を保ち、同点内だけを変えると、全景＋分割で1位が一致するのは文字順16問、ID数値順23問、検出スコア順19問です。数値順は全景の候補を先に登録する実装の影響を受けます。どの方式を使うかは、別の写真で確認する必要があります。各質問で可能な最良順位と最悪順位を使った範囲は1位一致で6〜26問です。これは信頼区間でも一つの並べ方で達成できる保証でもありません。

### 正例と不在の区別

- 38枚は Open Images 31枚と Wikimedia Commons 7枚です。正例枠があるのは30枚、10語の正例があるのは27枚・42問です。この42問では対象分類の正例枠のどれかとの IoU が0.5以上の候補を探します。初回の一致を数え、同じ質問内で複数回は数えません。
- 人による不在注釈は9枚・12問です。未判定の326問を不在と見なしません。カップは全38問が未判定で、1位一致率を求められません。画像内の全物品を網羅した正解データはなく、他の枠の正誤は未確定です。
- 物品の検出と検索の区別、評価語彙、配布元とライセンスは [DETECTION.md](DETECTION.md) にあります。38枚のうち10枚を使った [収納パネル](../../../experiments/016/still_storage/BASE_RESULTS.md)と合計すると、同じ写真を重複して数えます。全景の既存4方式は[元の採点結果](../../../experiments/016/measurements/public-v1-D.json)と照合済みです。

## 追試する

モデルと画像を使わずに表を再計算できます。新しい作業フォルダーで、PowerShell と CPython 3.12 を使う例です。リポジトリ全体がある場合は環境の準備からで構いません。

```powershell
git clone --filter=blob:none --no-checkout --depth 1 --branch evidence-stills-20261227 https://github.com/TakashiSasaki/SceneGraph.git still38-check
Set-Location still38-check
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
Get-Content -Encoding ascii reproduce/sparse-stills.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv\Scripts\python.exe'
& $p -m pip install -r reproduce/requirements.txt
& $p -X utf8 reproduce/test_still38.py -q
& $p -X utf8 reproduce/still38.py --direct
& $p -X utf8 reproduce/still_strata.py --direct
& $p -X utf8 reproduce/still_view.py --direct
& $p -X utf8 reproduce/diagnose_recognition.py --table-only --report reproduce/inventory/recognition/public-base
& $p -X utf8 reproduce/replay_recognition.py reproduce/inventory/recognition/public-base
& $p -X utf8 reproduce/verification_load.py public-v1
```

この手順は [DINOの出力](detectors/predictions.jsonl.gz)、[記述と直接生成](direct/predictions.jsonl.gz)、[正解の抜粋](annotations.json)を読みます。各表は圧縮を解いた後に内容を比較し、不一致があれば停止します。保存したモデルの応答も [public-base](../recognition/public-base/) にあります。外部の注釈ファイルからも照合する場合は `& $p -X utf8 reproduce/still38.py --sources download` を追加します。公式の3ファイルを取得し大きさと SHA-256 を確認します。2回目は `--sources local` で確認できます。

### 原画、推論配列、応答、ログから確かめる

元の実験を動かしている作業フォルダーと分けてください。旧記録は `experiments/016/runs/public-v1`、今回の時点で固定した記録は `.local/recognition-016/runs/public-v1` に復元されます。最後の2つのログ用パッケージは採点には不要です。

```powershell
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
$parts = @('016-images','016-observations','public-single-v1','still-photos','016-snapshot-public-v1-logs','dispatch-443-444')
& $p -X utf8 reproduce/estimate.py @parts
& $p -X utf8 reproduce/restore.py --link @parts
& $p -X utf8 reproduce/restore.py --offline --verify @parts
& $p -X utf8 reproduce/still38.py --direct --runs
& $p -X utf8 reproduce/still_snapshot.py
& $p -X utf8 reproduce/still_view.py --direct --archive .local/downloads/016-images.zip --embed .local/reports/public-stills.html
& $p -X utf8 reproduce/verification_load.py public-v1 --source
& $p -X utf8 reproduce/replay_still38.py --decode
& $p -X utf8 reproduce/recognition_chain.py public-v1 --base-only --pixels --offline
```

`--link` は同じ ZIP 内の重複データをハードリンクで復元します。復元したファイルは直接編集せず、ハードリンク非対応の環境では `--link` を外します。DINO のラベルを配列から復号するときに初回だけ固定版のトークナイザーを取得します。再検算では `--decode --offline` を使えます。

この検算では DINO の配列から候補を再構成し、Qwen と Gemma の保存応答から出力を作り直します。GPU で新たに生成した答えとの一致は検証していません。モデルを準備する場合は[推論の手順](../../README.md)、各試行とコードの対応は[認識記録の説明](../../RECOGNITION.md)を参照してください。

### 自分のGPUで同じ写真の推論をやり直す

[専用の実行入口](../../repeat_still38.py) を使います。上のクローンで写真を復元し、[Windows・NVIDIA環境の手順](../../README.md)に沿って GPU 用 Python と固定モデルを準備します。再推論だけなら配布 ZIP は `016-images` で足ります。以下は `$gpu` が GPU 用の Python 実行ファイルを指す例です。

```powershell
& $gpu -B -X utf8 reproduce/models.py D Q G runtime
& $gpu -B -X utf8 reproduce/restore.py 016-images
& $gpu -B -X utf8 reproduce/repeat_still38.py inputs
foreach ($step in 'D','single','tile','direct','score') {
    & $gpu -B -X utf8 reproduce/repeat_still38.py $step photo01
    if ($LASTEXITCODE) { throw "Stopped at $step" }
}
```

- `inputs` は原画38枚のハッシュと条件を確認し、推論は行いません。GPU が空いたときに、全景、単語別、分割、Qwen と Gemma の単体をこの順で実行します。GPU メモリを解放するため DINO の各処理と直接生成は別プロセスです。
- `photo01` は新規ラベルです。同じ引数で各段階を再開できます。別の試行には異なるラベルを使います。出力は `experiments/016/runs/repeat-public-photo01-*`、集計は `.local/public-repeats/photo01` に入ります。元の配布記録は書き換えません。
- `score` は新規出力を同じ注釈に対して採点します。保存済みの全15方式は `& $p -X utf8 reproduce/repeat_still38.py released` で同じ集計処理を検算できます。公開記録を使うときは上記の配布資料も復元してください。
- 対象は15方式で、以前の10枚だけの候補再確認は含みません。どの方式も一つの連続した新規実行で揃えるため、元の試行とはモデルの起動回数や処理順が異なります。この追試用の入口は原画照合・処理の振り分け・保存出力の再採点までを検査しました。別の GPU で全推論を実行した結果は未確認です。
