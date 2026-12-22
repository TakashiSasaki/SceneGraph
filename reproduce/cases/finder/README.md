# 写真と動画の記録から、最後に見た物を探す

「箱を最後に見た場所」を同じ映像で検索すると、時刻の上限なしでは18.967秒、13秒までなら12.267秒の候補が先頭に出ます。候補を選び、画像内の枠と根拠データを開いて確認してください。最後に写った場所から動いていない保証はありません。

[固定版を取得](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-finder-20261222)するには、[軽量な追試手順](../../MINIMAL.md)の手順1でブランチ名を `evidence-finder-20261222` にします。以下はリポジトリ直下でPowerShellを使います。通常のクローンでは最初の1行を省略できます。GPUとモデルは全手順で不要です。

## 1　画像を取得せずに検索する

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-finder.txt | git sparse-checkout add --stdin
py -3.12 -B -X utf8 reproduce/finder_replay.py --catalog-only --save
node experiments/016/finder/query.js '箱を最後に見た場所' '室内・手元' ego_7115c084e3af 13
node experiments/016/finder/query.js '箱を最後に見た場所' '室内・手元' ego_7115c084e3af
~~~

Gitに含まれる[検索記録](catalog.json.gz)は183,776バイトです。展開前と展開後のSHA-256を照合し、当時の [receipt.json](../../../experiments/016/finder/receipt.json) に対応する `catalog.json` を復元します。Pythonは標準ライブラリだけ、検索にはNode.jsを使います。引数は検索語、資料名、収録ID、秒数、方式の順です。時刻を指定する場合は収録を選んでください。異なる収録の時計は直接比較できません。

|資料名|行数|検索例と読み方|
|---|---:|---|
|室内・手元|1,230|「箱の中身」は記録した直近の親が箱である候補です。座標から推定した親とモデルの判定を分けて表示します。|
|日用品|150|「砂糖」で6件。物品の写真と判断の根拠を確認できます。|
|本棚|1,814|「MEMORY」で1件。「第２巻」で31件。OCRの断片や重複を含みます。|
|箱の個数|80|「配置371 高解像度」で視点ごとの個数候補2と9を表示します。両方を足して在庫数とすることはできません。|
|仮の収納履歴|75|資料を明示して「小瓶候補B」、収録 `u05` を選択。物品の直接の観察は16.400秒付近、容器から得た手がかりは22.200秒付近です。17秒までに限ると後者は出ません。|

3,349行は方式別の結果、複数時点の観察、未審査の仮注釈を含みます。仮注釈は通常の検索から除外します。未検出だけで物が無いとは判定できません。この追試で確認するのは記録と検索の再現性です。検出の正しさ、個体の同一性、収納関係の正解率は別途評価が必要です。

## 2　根拠画像を見て、記録から再集計する

[基本の環境](../../MINIMAL.md#2保存した予測グラフを再採点する)を用意します。Node.jsはこの手順に不要です。

~~~powershell
$p = ".\.venv\Scripts\python.exe"
& $p -B -X utf8 reproduce/estimate.py finder
& $p -B -X utf8 reproduce/restore.py finder
& $p -B -X utf8 reproduce/restore.py --offline --verify finder
& $p -B -X utf8 reproduce/finder_replay.py --save
& $p -B -X utf8 reproduce/finder_replay.py
& $p -B -X utf8 reproduce/test_finder_replay.py
~~~

`experiments/016/finder/.local/frames.html` をブラウザーで開きます。通信は不要です。元画像、記録データ、親を見た画像へのリンクを使えます。フォルダー構成は維持してください。必要ならテストの末尾に `--browser "C:/Program Files/Google/Chrome/Application/chrome.exe"` を足すと、2種類の画面幅で7つの検索例、時刻制限、画像181枚を検査します。

[リリースのZIP](https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-finder-20261222/finder-evidence.zip) は281,603,416バイト。[ファイル一覧](files.json.gz)で、直接の根拠画像161枚、親の観察だけに使う20枚、推論結果・切り抜き・問い合わせ等1,582ファイル、出典1ファイルを照合します。以前のリリースと重なる1,513ファイルは同一のSHA-256です。既存の実験ファイルを上書きしません。

[再集計コード](../../finder_replay.py)は4つの動画目録から記録時のファイル名・ハッシュを読み、当時の集計処理を実行します。全行と元の検索ページが保存ハッシュに一致することを要求します。動画の直接参照1,305件、親の参照33件について、23映像の109コマと時刻を[照合表](../../../experiments/016/finder/playback/anchors.jsonl)に結び付け、画像ファイルとRGB値を確認します。静止画版では動画のリンクを省きます。

## 3　元の映像から照合し直す場合だけ

動画は配布元から直接取得します。6本のAVIと13件のMCAPで合計7,348,699,619バイトの追加通信が必要です。原本を1件ずつ一時領域で検査し、既存の処理でH.264を再圧縮せずに23本のMP4に移し、時刻表を作ります。手元に残る映像は計29本、2,011,313,460バイトです。他に一時ファイル、プレビュー、ライブラリの空き容量を確保してください。配布元が停止したり原本が変わったりするとこの部分は再現できません。手順1と2は影響を受けません。

~~~powershell
& $p -m pip install --only-binary :all: -r reproduce/movies.txt
& $p -B -X utf8 reproduce/finder_movies.py --download
& $p -B -X utf8 reproduce/finder_movies.py
& $p -B -X utf8 experiments/016/finder/build.py --save
& $p -B -X utf8 experiments/016/finder/playback/rebuild.py --save
node experiments/016/finder/test_query.js
~~~

`--group tum`、`--group ego`、`--group storage` で個別に取得できます。上の最後の3行は3グループの用意が必要です。動画のハッシュも照合してから、元の手順で動画を復号し、109コマのRGB、表示時刻、6件のプレビューを再検査します。最終行だけNode.jsが必要です。`experiments/016/finder/.local/play.html` を開きます。対応形式はブラウザーに依存します。固定したPyAVと異なる動画ライブラリでは、同じ画素でも出力ファイルのハッシュが変わることがあります。

## 資料と変更点

- [TUM RGB-D](https://cvg.cit.tum.de/data/datasets/rgbd-dataset)の[対象6本](../../../experiments/016/tum_sources.json)からRGB画像をPNG化。[Humaid EgoViz-120](https://huggingface.co/datasets/humaidtech/EgoViz-120)の[室内・手元](../../../experiments/016/ego_attribution.json)と[収納の複数視点](../../../experiments/016/storage_media/attribution.jsonl)からカメラ別に映像・時刻を抽出。いずれも[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
- [WISDOM-Real](https://sites.google.com/view/wisdom-dataset/dataset_links)の20配置・40画像はCC BY 4.0。本棚8枚は[写真ごとの著作者・利用条件](../../../experiments/016/books_media/credits.jsonl)を参照。写真上の枠・文字列・件数は実験の出力です。
- [YCB-Video](https://github.com/yuxng/YCB_Video_toolbox)の3収録から日用品24画像と150枚の切り抜きを使用。[取得記録](../../../experiments/016/household_media/provenance.json)と[MITライセンス全文](../../../experiments/016/household_media/YCB_LICENSE.txt)を収録。復元した `experiments/016/finder/.local/credits.json` でも各出典を確認できます。
