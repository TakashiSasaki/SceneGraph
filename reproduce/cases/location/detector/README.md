# 収納の24枚で、物体の検出から調べる

[計画と採点](PLAN.md) ｜ [456件の照会](design.json) ｜ [実行と照合](../../../location_detector.py) ｜ [過去の検出の配布](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-panel-20261222)

物品・箱の候補を作るところから、[収納先を選ぶ試験](../README.md)までを分けて追試できます。実写16枚と合成8枚。棚、密集した箱、部屋、机、本棚、倉庫、複数の箱、入れ子の各3枚です。

## 公開したCPUとGPUの比較を検算する

[測定結果](RESULTS.md) ｜ [追加の1,375ファイル](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-detector-20261222)

[軽量な導入手順](../../../MINIMAL.md)の手順1、2を実行します。比較時点に固定するには `--branch evidence-detector-20261222` を指定します。通常のクローンなら1行目を省略します。画像、GPU検出、CPU検出を合わせて約54.6 MiBです。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-source cpu-detector-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-source cpu-detector-first
& $p -B -X utf8 reproduce/location_detector.py --original
& $p -B -X utf8 reproduce/location_detector.py first --verify --compare
& $p -B -X utf8 reproduce/detector_inputs.py
~~~

[写真ごとの結果](trials.tsv)と[要求が変化した要因](inputs.tsv)が一致することを検査します。いずれもモデルの重みは不要です。CPU版の追試だけなら画像と `cpu-detector-first` を使います。

## 保存した検出からグラフを組み直す

[軽量な導入手順](../../../MINIMAL.md)の1と2までを実行します。タグを固定する場合は `master` を `evidence-panel-20261222` に置き換えます。通常のクローンなら最初の行を省略します。以下はCPUで動き、モデルの重みとPyTorchは不要です。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-source
& $p -B -X utf8 reproduce/location_detector.py --original
& $p -B -X utf8 reproduce/locate.py
~~~

- `panel-images` は24枚の画像、約11.1 MiB。`panel-dino` は456件分の入力と出力、検出配列、約21.4 MiBです。`panel-source` はこの2つを取得します。以前の `storage` 全体を復元済みの場合は先頭2行を省略できます。別のフォルダーにある実行中のデータを流用する必要はありません。
- 画像、照会文、選択した試行、検出枠・得点を検査します。保存した出力にはトークンを復号した名前が含まれます。名前の選別、重なりの整理、位置規則をやり直し、物体と関係を元のグラフと1枚ずつ照合します。元の24グラフは物体1,364個、辺1,327本。グラフの照合値は `490a13bfd2ef00453af770f6a708daf5b78366f4d8b17156312103f187b5a3ee` です。物体数や辺数は正解数ではありません。
- 続く `locate.py` は同じ画像と候補を使ってGemmaとQwenへ送る140件の要求を検算します。ここではモデルを起動しません。
- `& $p -B -X utf8 -m unittest discover -s reproduce -p test_location_detector.py -v` で保存応答を返す動作試験を実行できます。456件を処理後、再開時に再度モデルを読み込まないことと、書き換わったデータを拒否することも検査します。ファイルを書き換えるのはテスト用に作る一時コピーだけです。

## CPUの検出をすべて終えた後で集計だけを再開する

旧版 `d6bbd0ec` ではCPUの検出456件が全て終わっても、集計時に `missing decoded strings` が出た。GPUの5種類の一括照会には文字列のしきい値が0.15・0.25・0.35の3種類あり、CPU版と個別照会の記録は計画で使う0.25だけだった。現在の集計は記録ごとに必要な文字列を確認する。欠けた文字列の生成、検出の再実行、得点や採点基準の変更は行わない。

~~~powershell
& $p -B -X utf8 reproduce/location_detector.py first --rebuild
& $p -B -X utf8 reproduce/location_detector.py first --verify
~~~

`--rebuild` は完了した全要求の元ファイルと台帳を検査して、欠けている `comparison.json` だけを生成する。旧版との互換性は最初の試行のマニフェストのSHA-256が一致する場合に限定した。他のコードや設定は照合を続ける。公開済みの比較表を検証するだけなら `--verify` を使う。

## 同じ重みで新しくCPU推論する

Windows x64、Python 3.12、4スレッドです。上の導入の後、CPU用の依存ライブラリとGrounding DINO Tinyのみを追加します。検出だけを新たに実行する場合に必要な入力画像は `panel-images` だけです。

~~~powershell
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
& $p -m pip install -r reproduce/inference.txt
& $p -B -X utf8 reproduce/models.py D
& $p -B -X utf8 reproduce/location_detector.py local --threads 4 --prepare-only
& $p -B -X utf8 -u reproduce/location_detector.py local --threads 4
& $p -B -X utf8 reproduce/location_detector.py local --verify
~~~

別の試行では `local` を新しいラベルに変えます。停止後は同じラベルで再開し、終了済みの応答を検査して未処理の分だけを続けます。出力先は `.local/cpu-still/cpu-detector-local/` です。`comparison.json` の `graphs` に物体と関係、`pairs` に同じ写真の対応と設問の結果、`totals` に実写・合成別の件数、`payloads` に再生成した関係判定の要求と元の要求が同一になる件数が入ります。`calls` の試行IDから `raw` の検出配列へ戻れます。

この検出からGemma・Qwenの回答も作るには、[物品と収納先の比較手順](../linked/README.md)を使います。

14個の追加語はこのパネルの参照を見て選んだ語です。実写には仮注釈があります。画像別の[出典](../../../../experiments/016/still_storage/panel/catalog.jsonl)と[利用条件](../../../RELEASE.md)も確認してください。
