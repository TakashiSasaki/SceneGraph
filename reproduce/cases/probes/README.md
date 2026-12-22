# 11本の動画から指定時刻を探す追試

[検索範囲の比較](RESULTS.md) ｜ [保存した順位から計算](../../probe_scope.py) ｜ [画像と保存ベクトルから計算](../../probe_replay.py) ｜ [動画の出典と利用条件](../../../experiments/016/independent_media/README.md)

Windows x64、PowerShell、Python 3.12。以下はリポジトリ直下で実行します。GPU、モデルの重み、GitHubのログインは不要です。通常のクローンでは `git sparse-checkout add` を省略できます。

## 1　動画を取らずに検索範囲の効果を確かめる

[軽量な追試手順](../../MINIMAL.md)の手順1で最新版を取得します。Pythonは標準ライブラリだけで実行できます。[公開ZIP](../../ARCHIVES.md)の追加は40.9 MiB、840ファイル分です。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-probes.txt | git sparse-checkout add --stdin
py -3.12 -B -X utf8 reproduce/restore.py 016-retrieval
py -3.12 -B -X utf8 reproduce/restore.py --offline --verify 016-retrieval
py -3.12 -B -X utf8 reproduce/probe_scope.py
py -3.12 -B -X utf8 reproduce/test_probe_scope.py -v
~~~

指定した動画に限るなど5通りの提示方法を、512トークン条件の432順位列から計算します。元の上位と3秒間隔の処理を以前の記録と照合し、[2,160行](trials.tsv)と[60行](summary.tsv)の表を比較します。テストは6件。時刻が同じ別の動画、1秒・3秒の境界、動画IDの混入、順位の欠落や重複などを検査します。

## 2　配布元の動画からコマを取り直し、保存したベクトルで検索を再計算する

手順1に続けて[軽量な追試の手順2](../../MINIMAL.md)で `$p` と基本ライブラリを準備します。追加のダウンロードは動画11本634,857,105バイトとZIP約94.8 MiB、別途PyAV。動画は[Archive.orgの配布元](../../../experiments/016/independent_media/attribution.jsonl)から取得します。2つのZIPは計19,843ファイル分。別の実験で共用する記録を含みます。

~~~powershell
& $p -m pip install av==19.1.0
& $p -B -X utf8 reproduce/restore.py 016-observations
& $p -B -X utf8 reproduce/restore.py --offline --verify 016-retrieval 016-observations
& $p -B -X utf8 -u experiments/016/independent_media/acquire.py
& $p -B -X utf8 -u reproduce/probe_replay.py --views
~~~

- 取得が途切れた場合は同じ取得コマンドを再実行します。取得済みの動画はハッシュを照合して使います。動画が変更された場合は旧結果に混ぜず停止します。
- `acquire.py` は映像86,237コマの時刻順、配布ファイル、36枚のPNG、各画素と既存の開発素材との完全一致の有無を確認します。サンプルの画像と動画は `.local/data/independent016/` 内です。
- `probe_replay.py` は取得済みの素材で照合し、36枚を対象に元の648列、分割した文360列、128・512トークンの各288列、動画全体の毎秒画像に対する各432列の計2,448順位列を再計算します。質問変換の保存応答、OCR結果、検出済みの特徴ベクトルを使用します。SigLIP、E5、Qwen、Gemmaなどによる再推論は含みません。処理ごとの出力は `--verbose` で表示できます。
- `--views` では、改めて全3,089枚の元コマ番号・時刻・RGBを照合し、縮小画像を作成します。下のページと縮小画像の照合表もSHA-256で検査します。このオプションを外すと表示用ファイルの作成と毎秒の画素照合を省けます。

|開くファイル|内容|
|---|---|
|`experiments/016/independent_media/gallery.html`|11本の出典、再取得した36枚と動画|
|`experiments/016/.local/probe-view-long-v1/index.html`|固定36枚の質問・別表現と候補|
|`experiments/016/.local/video-view-v1/index.html`|3,089枚から選んだ候補の位置と時刻|

動画の再生可否は形式とブラウザーによります。再生できない動画は元のファイルを対応プレーヤーで開き、表示された秒数へ移動します。時刻はファイルごとの先頭基準です。撮影場所・個体の独立性や現物の在庫は未確認です。
