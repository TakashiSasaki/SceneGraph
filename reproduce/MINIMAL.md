# 少ないダウンロードで追試を始める

初回は以下の順に試せます。公開版を読むだけならGitHubのアカウントは不要です。検証環境はWindows x64、PowerShell、Git、Python 3.12です。

|目的|試せる範囲|Gitのほかに必要なもの|
|---|---|---|
|TUMの最終記録の入力・応答・結果と時間を調べる|[工程472の検証専用の取得手順](inventory/direct-replies/tum/closed/README.md#tumの検証に必要なファイルだけ取得する)|標準ライブラリ。追加分26,169ファイルはGitだけで照合可能。全53,424ファイルの検証には約542 MiBのZIPを追加|
|物品の位置や品名が合い、検索に役立つか|[QwenとGemmaの単体・併用、DINOの検出と検索](RECOGNITION.md)|可視物品の比較は標準ライブラリ。検出配列の検算はCPU版PyTorchなどを使用|
|複数の録画から指定時刻を探す|[11本の動画を扱う検索](cases/probes/README.md)|範囲の比較は標準ライブラリと40.9 MiBのZIP。配布元からの再抽出と2,448順位列の再集計も可能|
|時刻を指定して物や容器を探す|[検索記録3,349行](#8-時刻を指定して検索する)|Python標準ライブラリとNode.js。根拠画像181枚も見る場合は基本ライブラリと約269 MiBのZIP|
|検出のしきい値を上げると何を見落とすか|[6枚での候補数と、右端の缶が消えた条件](../experiments/016/scope_grid/proposals/threshold/README.md)|基本ライブラリとGitの追加ファイル。配布ZIPは不要|
|DINOを加えて見つけた中身と見落とし|[中身の位置・種類・親箱の対応を単体と比較](CONTENTS.md)|手順1とPython標準ライブラリのみ。ZIPは不要|
|出し入れや最終目撃を検索できるか|[開発・検証各25本の得失と再採点](PERCEPTION.md)|得失は標準ライブラリとGitの明細。再採点は専用の依存ライブラリ|
|静止画で主語と目的語を取り違えるか|[出力順44通りの検算とDINOの比較](order/README.md)|基本ライブラリとGitの追加ファイル。配布ZIPは不要|
|採点処理を確かめる|静止画100枚×36方式と入れ子収納の採点済みの全試行|[基本ライブラリ](requirements.txt)|
|写真を指定せずに物品を探す|[54方式の再集計と2つの検索画面](#7-写真を指定せずに24枚から探す)|基本ライブラリ。画面にはさらに約11.1 MiBの画像を使用|
|収納の24枚でDINOの検出結果を確かめる|[456件の生データから物体と辺を復元](cases/location/detector/README.md)|基本ライブラリと約32.6 MiBの資料|
|元の検出と生成結果を確かめる|写真2枚の例、または1枚で36方式を再構成|CPU版PyTorchとtorchvision。36方式の生データは約35 MiB|
|写真からモデルを動かし直す|同じ1枚で物体・関係を生成。元の物体候補を使って関係だけを生成する試験も可能|[推論用ライブラリ](inference.txt)、指定の重みと実行ファイル。3モデルを使う場合は約9.4 GiB|

## 1　対象を絞って取得する

新しいフォルダーに次のコマンドで取得します。以降はそのフォルダーを使います。

~~~powershell
git clone --depth 1 --filter=blob:none --sparse --branch master https://github.com/TakashiSasaki/SceneGraph.git SceneGraph-mini
cd SceneGraph-mini
git sparse-checkout set --no-cone "/reproduce/"
Get-Content -Encoding ascii -LiteralPath reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
git rev-parse HEAD
~~~

CPUの追試を収録した版（`evidence-fixed-20261221`）のGitのパック容量は約4 MiBです。その後に合成画像と判定記録を約1 MiB追加しました。通常の浅いクローンでは約455 MiBでした。これは `git count-objects -vH` の値で、通信量や展開後の容量とは異なります。実験の追加で変わります。最後の行で表示されたコミットを追試の記録に残してください。

初回のCPU比較2試行までを固定するには、最初の行の `--branch master` を `--branch evidence-fixed-20261221` に替えてください。[写真からの検出と関係だけをやり直した場合の比較](results/CPU.md)は手順2の環境だけでも再計算できます。

## 2　保存した予測グラフを再採点する

~~~powershell
py -3.12 -m venv .venv
$p = ".\.venv\Scripts\python.exe"
& $p -m pip install -r reproduce/requirements.txt
& $p -B -X utf8 reproduce/check.py
~~~

`py` がない場合は、Python 3.12の実行ファイルで `-m venv .venv` を実行してください。

`1440 matched records` と `2160 matched records` が静止画の開発40枚と独立60枚です。出力の最後に入れ子収納 `C02` の検算数、処理が最後まで通った件数、正しい向きで指定の関係を取り出せた数が出ます。未完成も分母に残します。数値の意味は[採点の説明](README.md)を参照してください。

### 収納先を記録できなかった一例

`master` または `evidence-g11-20-20261222` 以降では、[P7ボトルと箱S2](cases/box/README.md)の例もこの環境で確認できます。画像、全候補、関係判定の入力と生応答はGitに含めています。

~~~powershell
& $p -B -X utf8 reproduce/storage_case.py
~~~

全候補の中にボトルと親箱があっても、関係判定で両方を提示しなければ収納先を記録できない事例です。

## 3　写真、検出配列、指示、生応答まで確かめる

~~~powershell
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -B -X utf8 reproduce/examples.py
& $p -B -X utf8 reproduce/restore.py smoke
& $p -B -X utf8 reproduce/audit_replay.py 015-raw smoke-v1
~~~

最初の `examples.py` はGitに収録した2枚の例です。続く2行では実験015の1枚分をGitHub Releasesから取得し、入力、推論記録、グラフを照合します。成功時は末尾に次の行が表示されます。

~~~text
smoke-v1 matched 36 graphs, 1019 checked tasks, evidence 2a917877383339895df15182ec8aaf1e3c35a508b87f9502f2340688b67789c5
~~~

ダウンロードを途中で止めた場合は同じ `restore.py` の行を再実行します。既存ファイルの照合に失敗した場合は、元のファイルを残して別のクローンで試してください。

## 4　推論手順を確認してから新規実行する

同じ環境で次の検査ができます。モデルの代わりに保存した応答を返し、切り出しや指示、採点、再開時の動作を確認します。`check_cpu_replay.py` は環境のバージョンも記録するため `inference.txt` が必要です。

~~~powershell
& $p -m pip install -r reproduce/inference.txt
& $p -B -X utf8 reproduce/check_cpu_replay.py
& $p -B -X utf8 reproduce/check_cpu_fixed.py
~~~

次に[CPUで1枚を再推論する手順](CPU.md)を利用できます。同じ環境なら仮想環境を作り直す必要はありません。`models.py` で配布元から取得して照合し、元の試行と異なるラベルで実行します。画像から検出し直す場合と、元の966回の関係判定で使った入力を固定する場合を区別します。環境により出力は変わるため、同じ入力から同じ応答が出る保証はありません。

## 5 入れ子収納の応答と失敗も検算する

手順1で `--branch master` または入れ子収納のリリースタグを指定して手順3まで進めます。CPU用の過去のタグには追加の取得リストが入っていません。コードと照合用の記録を追加で取得します。通常のクローンでは最初の行を省略します。軽量クローンなら最初の行は一度で済みます。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-grid.txt | git sparse-checkout add --stdin
& $p -m pip install -r reproduce/replay.txt
& $p -B -X utf8 reproduce/restore.py grid-sample
& $p -B -X utf8 reproduce/audit_replay.py 016 grid-sample
~~~

試しやすい2実行はQwenで、初期分割なし、再分割なしです。登録全体の24実行・72条件・432グラフの設定を確認し、そのうちしきい値0.20で24グラフ（正常7、未完成17）、0.30で12グラフ（正常1、未完成11）を生応答にさかのぼって確認します。検算した処理の件数はそれぞれ837件と136件です。出力の `incomplete` は、当時の試行で完成しなかったグラフの数です。検算処理で不一致があれば、処理がエラーで止まります。

Gitのパックは追加後の合計が `evidence-g11-20-20261222` で27.10 MiB、別途取得する `grid-sample` は約192 MiBでした。生データの検算ではPyTorch、torchvisionと[検算用のライブラリ](replay.txt)を使い、モデルの重みは使いません。手順3の2枚の例や `smoke`、手順4の推論用ライブラリの導入は省けます。Gemmaなどの追加分は[リリース別の一覧](ARCHIVES.md#後から追加した追試)にある取得名とコマンドを使えます。

### 物体ごとの見落としを調べる

上記の `grid-sample` の取得後、`evidence-g12-20-20261224` 以降なら下記も実行できます。最初の行は軽量クローンだけに必要です。`016-objects` の中で通常の採点を照合してから、物体の種類・位置や直接の親まで一致したかを検算します。同じデータで通常の `016` を先に実行する必要はありません。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-grid-diagnostics.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/audit_replay.py 016-objects grid-sample
~~~

[追加の2条件と24実行の関係判定時間](releases/evidence-g12-30-20261225.md)の照合手順もあります。判定時間だけなら[追加ZIPなしで再集計](THRESHOLD.md)できます。

[Gemma単体とDINO併用の4条件](releases/evidence-g12-20-20261224.md)は、打ち切り、不正なID、品名が空の候補についても保存した出力から検算できます。

## 6　収納の実写16枚と合成8枚を試す

手順1と2に続けて実行できます。24枚だけを使う場合の追加ファイルは、Gitの[取得リスト](sparse-locate.txt)と[配布資料](cases/location/detector/README.md)です。手順3〜5は省略できます。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-source
& $p -B -X utf8 reproduce/location_detector.py --original
& $p -B -X utf8 reproduce/locate.py
~~~

保存した456件の検出から物体1,364個と辺1,327本を組み直し、[物品と親を選ぶ試験](cases/location/README.md)の入力を検査します。写真から再び検出する場合は[CPU版の手順](cases/location/detector/README.md)を使用してください。

## 7 写真を指定せずに24枚から探す

[写真をまたぐ検索の比較](../experiments/016/still_storage/search/across/README.md)を再現できます。手順1と2で `master` を使い、以下を続けます。手順3〜6やモデルの重み、PyTorch、GPUは必要ありません。通常のクローンなら最初の行は省略します。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-search.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/storage.py
& $p -B -X utf8 reproduce/restore.py panel-images
~~~

- **集計だけなら2行目まで**です。実写16枚・合成8枚の54方式、1,296グラフから、検索対象の範囲、手がかり、並べ方の違いを含む46,656件の評価を再現します。最後の表示は `matched 24 photos, 54 methods, 1,296 graphs and 46,656 target evaluations` です。
- **写真を見ながら探す場合は3行目**で24画像、11,663,133バイトを取得します。手元の `experiments/016/still_storage/search/across/index.html` をブラウザーで開きます。質問文20種類に対象24個が対応し、同じP7ボトルの質問には5個の対象があります。任意の語を理解して探す機能はこの試験に含みません。
- 最初に表示される百科事典の例で「参照と照合」をオンにし、「経路を優先」と「通常の順」を切り替えます。第5巻に対応する物品は2位と31位です。位置と種類を照合しており、巻号の読み取りに成功したとは限りません。「1枚ずつ見る」で `search/inspect/index.html` に移り、物品や収納経路の枠を確認できます。
- [1枚を指定して質問時に物品を選び直す試験](cases/location/README.md)は別の集計です。54方式の検索は保存したシーングラフだけを使います。実写の一部には仮注釈があり、合成との合算で性能を判断しません。

表示用データも検算する場合は次を実行します。最初の2行は写真を指定した5,184件、最後の行は全24枚を対象にした9,720通りの画面データを検査します。

~~~powershell
$d = 'experiments/016/still_storage/search'
& $p -B -X utf8 "$d/inspect/build.py" current
& $p -B -X utf8 "$d/inspect/build.py" subject
& $p -B -X utf8 "$d/across/export_view.py"
~~~

[確認時の版](https://github.com/TakashiSasaki/SceneGraph/commit/9a99cf14712f251ae20691e6b7e330d6ea8a24aa)に[検索用の取得リスト](sparse-search.txt)を追加指定したところ、Gitのパックは合計15.61 MiBでした。実際の通信と展開に使う容量は異なります。

## 8 時刻を指定して検索する

手順1で取得したフォルダーで実行します。Node.jsを入れていない場合は、手順2のPython環境で[画像からの検算](cases/finder/README.md)に直接進めます。検索画面だけならNode.jsは不要です。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-finder.txt | git sparse-checkout add --stdin
py -3.12 -B -X utf8 reproduce/finder_replay.py --catalog-only --save
node experiments/016/finder/query.js '箱を最後に見た場所' '室内・手元' ego_7115c084e3af 13
~~~

13秒までの観察では12.267秒の候補、末尾の `13` を外すと18.967秒の候補が先頭に出ます。[手順と出典](cases/finder/README.md)に、画像181枚と記録を取得して再集計する方法、元動画29本を配布元から再構成する方法をまとめています。手順5〜7のZIPは不要です。

## その他の実験を追試する場合

[基本の取得リスト](sparse.txt)は手順1〜4の範囲と1枚のCPU試行、[入れ子収納](sparse-grid.txt)は手順5、[所在の判定](sparse-locate.txt)は手順6、[写真をまたぐ検索](sparse-search.txt)は手順7、[時刻指定](sparse-finder.txt)は手順8が対象です。ほかの画像や動画、実験別の記録、レポートをまとめて手元で読むには、同じクローンの先頭で `git sparse-checkout disable` を実行して残りのGit管理ファイルを取得します。追加の生データは[目的別の一覧](ARCHIVES.md)から選んでください。

出典は[使用写真のクレジット](../experiments/003/ATTRIBUTION.md)、[素材と変更内容](RELEASE.md)にまとめています。
