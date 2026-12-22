# DINO、Qwen、Gemmaが見つけた物品を比較する

[比較の計画](PLAN.md) ｜ [96件の固定入力](design.json) ｜ [前回のQwenの照合値](q12.json) ｜ [画像の出典](../detector/README.md) ｜ [反復ペナルティと短い品名の比較](penalty/README.md)

[軽量な取得手順](../../../MINIMAL.md)の手順1と2でGitとPython 3.12を用意します。リポジトリの先頭で次を実行します。通常のクローンなら最初の1行を省略してください。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
$p = ".\.venv\Scripts\python.exe"
& $p -B -X utf8 reproduce/restore.py panel-images
& $p -B -X utf8 reproduce/panel_inventory.py
& $p -B -X utf8 reproduce/test_panel_inventory.py -v
~~~

公開写真のほか合成画像を含む24枚のZIPは11,663,133バイトです。送信前に検出入力を再作成し、SHA-256が `fa8616e73b6252d082ff9745068c267112096869bf47ea46a10b22279d670f03` と一致することを調べます。画像と全ての設定を確認します。テストは模擬応答を使います。

[生成した候補を使い、物品と収納先の関係を判定する手順](links/README.md)もあります。

## 保存した結果を照合する

[結果と失敗例](RESULTS.md) ｜ [検出と関係の集計](totals.tsv) ｜ [反復96件](repetition.tsv) ｜ [枠の重なり312件](overlap.tsv) ｜ [生の応答](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-inventory-20261222)

[軽量な取得手順](../../../MINIMAL.md)の1・2で `--branch evidence-inventory-20261222` または最新版を使う。画像と応答は合わせて約12.6 MiB。上の手順で取得済みの画像は再利用される。

~~~powershell
Get-Content -Encoding ascii -LiteralPath reproduce/sparse-locate.txt | git sparse-checkout add --stdin
& $p -B -X utf8 reproduce/restore.py panel-images cpu-inventory-first
& $p -B -X utf8 reproduce/restore.py --offline --verify panel-images cpu-inventory-first
& $p -B -X utf8 reproduce/panel_inventory.py first --verify --compare
& $p -B -X utf8 reproduce/inventory_signals.py
& $p -B -X utf8 reproduce/location_overlap.py
~~~

[反復の検査](../../../inventory_signals.py)は各応答の時間的な順序を保って、最初に検知できた文字位置を調べる。検出前の切れた文字列から物体を作らない。[枠の検査](../../../location_overlap.py)で `strict` は画像内の一対一割当、`direct50` は実際の回答の両端と参照の種類およびIoU 0.50以上と述語の一致、`unique50` はさらに他の同種の参照とも対応する曖昧な枠を除いたもの。重複枠を許す `possible50` と公式の `offered` は対象と相手が選択肢に入るかを示す。テストは同じ環境で `reproduce/test_inventory_signals.py`、`reproduce/test_location_overlap.py` を実行する。

## 新しく列挙する

Windows x64向けのCPU用実行ファイルと2モデルが必要です。DINOには[保存済みの検出](../detector/README.md)を共用します。元の24枚で検出を動かす操作は以下です。

~~~powershell
& $p -B -X utf8 reproduce/models.py Q G cpu
& $p -B -X utf8 reproduce/panel_inventory.py local --threads 4 --prepare-only
& $p -B -X utf8 -u reproduce/panel_inventory.py local --threads 4
& $p -B -X utf8 reproduce/panel_inventory.py local --verify
~~~

`local` は任意の試行名です。同じ試行名を指定すると、終了した応答を照合してから未完了分だけを続けます。別試行は必ず別の名前を使います。`.local/cpu-still/cpu-inventory-local/` に入力・生応答・サーバーの記録・判定を保存します。`comparison.json` の `calls` が列挙と終了理由、`controls` がQwenの前回との比較、`pools` が候補と重複の記録、`rows` が写真・物品・質問ごとの採点、`totals` が集計、`changes` が主な得失です。組み合わせごとに新たに画像を読ませる処理はありません。

## 元のQwen入力を生データまで照合する場合

前回の[転用試験](../../../../experiments/016/still_storage/TRANSFER.md)の原本も確認できます。これだけは別に917,330,669バイトを取得します。ZIPは展開不要です。保存済みの生成文、検出結果、HTTP本文と、検出時に渡す写真・指示・スキーマ・送信本文を24件とも照合します。

~~~powershell
& $p -B -X utf8 reproduce/restore.py --download-only 016-still-storage
& $p -B -X utf8 reproduce/panel_inventory.py --check-zip .local/downloads/016-still-storage.zip
~~~

開発用写真と合成画像を使います。実写では参照に記載した物の見逃しや指定関係を評価できますが、写っている全ての物の精度を測るための網羅的な正解はありません。

[短い品名を求める追加試験](brief/README.md)では、同じ上限24件で品名についての指示を加え、反復と検出の変化を調べます。
