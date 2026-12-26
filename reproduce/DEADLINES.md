# 質問時刻までに撮れた映像での検索を追試する

[机2本と箱1本の結果](inventory/deadlines/first/README.md) ｜ [連続画像の検出](K2.md) ｜ [公開した記録](releases/evidence-deadline-first-20261227.md)

まずGitだけで、登録した時刻、各コマの採否、先頭の観測、検索候補の全順序を照合できます。任意で、公開した画像と元の符号化台帳まで照合する方法、CPUでE5とSigLIPを起動し直す方法を選べます。計算時間だけを再集計する場合は画像が不要です。

## 1　最小取得と保存済み順位の検算

以下は新しい短いパスでGitとPython 3.12を使うWindows PowerShellの例です。リポジトリ直下で実行します。既に全体を取得していればクローンと部分取得は不要です。この節のタグは先行3本の公開時点です。

~~~powershell
git clone --depth 1 --filter=blob:none --no-checkout --branch evidence-deadline-first-20261227 https://github.com/TakashiSasaki/SceneGraph.git cut-check
Set-Location cut-check
git sparse-checkout set --no-cone '/reproduce/'
git checkout --detach HEAD
Get-Content -Encoding ascii reproduce/sparse.txt | git sparse-checkout set --no-cone --stdin
Get-Content -Encoding ascii reproduce/sparse-k2.txt | git sparse-checkout add --stdin
Get-Content -Encoding ascii reproduce/sparse-deadlines.txt | git sparse-checkout add --stdin
py -3.12 -m venv .venv
$p = '.venv\Scripts\python.exe'
& $p -B -X utf8 -S reproduce/test_cut_metrics.py -q
& $p -B -X utf8 -S reproduce/test_deadline_publication.py -q
& $p -B -X utf8 -S reproduce/cut_metrics.py --first
& $p -B -X utf8 -S reproduce/cut_view.py --first
~~~

- ここまでの検算に追加ライブラリは不要です。判定単位の重複、未来の画像の混入、共通コマと片側だけの区別、親だけの変化を検査します。
- [画面](inventory/deadlines/first/view.html)はHTMLを保存してブラウザーで開きます。例の机の原画5枚を含み、他のコマでは予測枠と時刻を確認できます。リストを絞ってTSVに保存できます。
- 次の操作は保存したベクトルから、先頭だけでなく候補の全順序と得点を再計算します。机2本と箱の計21試行、3,360列の順位が対象です。1試行は40件の検索記録 × 4種類の順位付けです。

~~~powershell
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -B -X utf8 reproduce/cut_replay.py box
& $p -B -X utf8 reproduce/cut_replay.py tum --clip freiburg1_desk
& $p -B -X utf8 reproduce/cut_replay.py tum --clip freiburg1_desk2
~~~

## 2　小さな独立再計算の記録と原画

箱の4.741秒時点の2通りだけなら、公開した再計算のZIPと既出の元動画パッケージを使います。下記の再照合にはモデルの重みが不要です。

~~~powershell
& $p -B -X utf8 reproduce/estimate.py deadline-recheck 016-requery-media
& $p -B -X utf8 reproduce/restore.py --link deadline-recheck 016-requery-media
& $p -B -X utf8 reproduce/restore.py --offline --verify deadline-recheck 016-requery-media
& $p -B -X utf8 -S reproduce/cut_confirmation.py
& $p -B -X utf8 reproduce/k2_media.py ego --clip ego_7115c084e3af --store
& $p -B -X utf8 reproduce/cut_replay.py box --store-box
$two = 'cut-ego-7115c084e3af-1-causal','cut-ego-7115c084e3af-1-control'
& $p -B -X utf8 -S reproduce/repeat_cut.py inputs @two
& $p -B -X utf8 reproduce/repeat_cut.py check trial261227 @two
~~~

`k2_media.py` は通常の60枚、`--store-box` はこの収録の別の締切でも使う追加12枚を照合・保存します。[比較結果](inventory/deadlines/repeat.tsv)の2行は、異なる実行IDの要求、元の保存ファイルと新しいベクトル・順位の照合記録です。コマ、候補、文字列、バッチを固定しました。

- 画像54件、E5の文58件、SigLIPの検索文20件、計132ベクトルは全要素が一致しました。各条件で160列ずつ、計320列の全順序が一致しました。登録、候補、入力、観測、ベクトル、順位の6ファイルも条件ごとに同じSHA-256でした。
- この再計算は既存の検出結果と候補集合から始めます。DINO自体の推論は[K2での独立再実行](K2.md)を参照してください。ほかの機種やライブラリ構成でのビット単位の一致は保証しません。

## 3　重みを取得し、新たに計算する

2節で原画と入力を照合した後、別の試行IDを付けます。CPU用PyTorchは1節で用意したものを使います。モデルを初回だけ[固定したリビジョン](../experiments/016/encoder_assets.json)から取得します。重みと関連ファイルは15点、1,309,168,227バイトです。既にあるファイルを上書きせず、サイズとSHA-256を確認します。

~~~powershell
& $p -m pip install -r reproduce/inference.txt sentencepiece==0.2.3 protobuf==7.37.0
& $p -B -X utf8 -S reproduce/repeat_cut.py assets
& $p -B -X utf8 -S reproduce/repeat_cut.py assets --verify
& $p -B -X utf8 reproduce/repeat_cut.py run trial01 @two
& $p -B -X utf8 reproduce/repeat_cut.py check trial01 @two
~~~

- 新規計算先は `.local/deadline-repeats/trial01/`。完了した試行は再照合します。中断したものに追記せず、新しい番号で再実行してください。公開分の `trial261227` と本実験の出力は保存しておきます。
- `reports/<試行名>/comparison.json` にベクトルごとの最大絶対差と差のある行数、同点数、先頭と全順序の変化を保存します。入力が違えばエラー、入力をそろえたうえでの数値差は結果です。
- `run` は同じプロセスでモデルごとに1回だけ初期化します。2回目からはモデルの参照を再利用します。初期化の回数は最後に表示します。各試行の `load.jsonl` にはモデルを取り出す時間も記録するため、行数を読み込み回数とみなしません。
- 使用環境ではSigLIPの設定のBOS・EOSが語彙外と警告されました。元のプログラムで使用するトークナイザーのEOSとパディングはともに1で、入力IDの上限を検査します。OpenMPがスレッド数を1に制限する警告もありました。どちらも上記の照合で結果の差は生じませんでした。

## 4　先行3本を検出と生の符号化記録から検算する

全件の計時には最初の3行、画像・枠・選定・順位の確認には残りの手順も使います。以前の公開分に保管した箱の台帳を再利用します。別の検証に使ったフォルダーと混在させず、新しい作業先を推奨します。動画・元の台帳の一部は、他の収録のファイルと同じZIPに入っています。

~~~powershell
& $p -B -X utf8 reproduce/restore.py --link deadline-cpu-first 016-bin-video
& $p -B -X utf8 reproduce/restore.py --verify --offline deadline-cpu-first 016-bin-video
& $p -B -X utf8 -S reproduce/cut_timing.py --first
$inputSets = '016-inventory','016-requery-media','k2-videos-tum','k2-detector-tum','k2-detector-tum-gap'
& $p -B -X utf8 reproduce/estimate.py @inputSets
& $p -B -X utf8 reproduce/restore.py --link @inputSets
& $p -B -X utf8 reproduce/restore.py --offline --verify @inputSets
& $p -B -X utf8 reproduce/k2_media.py tum --store
& $p -B -X utf8 reproduce/k2_media.py ego --clip ego_7115c084e3af --store
& $p -B -X utf8 reproduce/cut_replay.py box --raw --store-box
& $p -B -X utf8 reproduce/cut_replay.py tum --clip freiburg1_desk --raw
& $p -B -X utf8 reproduce/cut_replay.py tum --clip freiburg1_desk2 --raw
& $p -B -X utf8 -S reproduce/cut_view.py --first --local
~~~

- TUMの追加画像の登録を検査するため、TUMの6本から1,248枚を復元します。上記の比較画面で使うのは机2本の202枚と箱の72枚、計274枚です。`.local/reports/deadlines-first.html` を同じ作業フォルダーで開きます。
- `--raw` は保存した検出から候補を再構成し、符号化の各依頼・生配列・保存ベクトル・全順位を付き合わせます。推論処理には入りません。TUMでは公開時のDINOの台帳を読みます。箱の本実験が更新された開発機だけは、別途退避した検出時点の記録を `--saved-box` で指定できます。
- 一部の `summary.json` は途中で保存した進捗です。完了は結果の `receipt.json`、全バッチの終了記録と選択した出力から確認します。
- 写真・動画のライセンスと帰属は[実験016の素材一覧](../experiments/016/MATERIALS.md)を参照してください。

## 入力の重複と順位の変化を分けて調べる

先行3収録を対象に、保存した画像候補と観測記録から各条件で必要な入力を組み直し、登録した処理計画とハッシュを照合します。モデルの重みや写真の復元は不要です。この節には先行3本を公開した後に追加したスクリプトを使います。新しい場所で第1節の取得手順の `--branch evidence-deadline-first-20261227` を `--branch master` に変え、同じ範囲を部分取得して第1節のライブラリを導入してください。公開時のコードは [b4b88664](https://github.com/TakashiSasaki/SceneGraph/tree/b4b886642a6cba564109bacf8d1659409ff080ce) で確認できます。

~~~powershell
& $p -B -X utf8 reproduce/cut_workload.py --first
& $p -B -X utf8 reproduce/cut_reuse.py --first
& $p -B -X utf8 reproduce/test_cut_plan.py
~~~

- `--plan-only` を `cut_workload.py` に付けると、検索完了を待たずに検出記録から計算量を見積もれます。範囲指定を外すと14本すべてです。事後の試行台帳との突き合わせは行いません。
- `cut_reuse.py` は元の検索得点と順位を再現してから、同じ入力に対して最初に得たベクトルを代入して順位を計算し直します。収録内の第1〜第4時点、同じ時点では途中で選び直す条件から撮影後の対照へ、という仮の順です。収録をまたがず、入力の種類、文の全文または画像ID・ハッシュ・座標が一致したものだけを扱います。実際のジョブの順序とは異なります。
- `same_batch` は元の並びを含む最大12件が先の計算とすべて一致した回数を、対象の入力単位で数えます。`changed_scores` は候補のいずれかの得点が変化した順位列数、`changed_order` は候補の並びが変わった列数です。ベクトルを再利用した実測時間や所在の正解率は算出しません。

先行3本では画像7,170件のうち5,098件が反復、うち19件で初出と数値が異なりました。文検索の80列と画像検索の480列で得点が変化し、4方式の計3,360列で順位変更は0列でした。仮に重複を省いてからバッチを組み直すと、初出側でも浮動小数点の差が生じ得ます。ここでは初出側のベクトルを固定しました。

2026年12月27日、公開コミット `16dc47cf` から別の作業場所に取り出し、公開元から固定版のモデルを取得し直して、箱の第1時点の2条件を再実行しました。同じPCで132本のベクトルと320列の順位が一致し、E5・SigLIPを各1回ロードしました。元の `trial261227` とこの再確認を別の評価標本として数えません。
