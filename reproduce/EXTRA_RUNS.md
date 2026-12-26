# 標準の runs ディレクトリ外にある診断を追試する

[分析の入口](../catalog/questions.md) ｜ [条件別の件数](inventory/auxiliary/conditions.tsv) ｜ [試行別の索引](inventory/auxiliary/attempts.tsv.gz) ｜ [入力画像と取得元](inventory/auxiliary/images.tsv) ｜ [配布版](releases/evidence-diagnostics-20261226.md)

以前から報告済みの10実行を、保存した原記録から確認した。1,538試行のうち正常終了は1,496件、出力の打ち切りは27件、形式不正は15件。正常終了には、物体や関係を1件も返さない応答も入る。正答率は各報告の正解と分母を確認して分析する。
入力は同一バイトをまとめて337種類。画像全体に加え、切り出し、複数時点を並べた画像、無情報画像も含む。同じ写真から作った別の入力があるため、337例の独立標本として扱わない。

## 何を調べるかで選ぶ

|知りたいこと|指定する ZIP 名|試行数|比較するときに揃える条件|
|---|---|---:|---|
|[正解の枠を与えたときの関係](../experiments/015/CONTROLS.md)と[候補の表示順・方向](../experiments/015/gold_cross/README.md)|`015-diagnostics`|689|無情報45、正解枠160、方向480、旧画像4。後の追加試験と同じ開発40枚を再利用。検出から始めた方法とは分ける。|
|[Gemmaの回答上限と推論予算](../experiments/016/limit_extension/README.md)|`016-limit`|315|打ち切りを延長した39件と予算ゼロの276件。先行24件は別に管理。全景と切り出しを同じ対象に対応付ける。|
|[収納用品の候補名や出力順](../experiments/016/objects_transfer/inventory/README.md)|`016-objects-inventory`|336|公開56枚に追加した6条件。報告の25条件には既存の推論を利用した条件もある。打ち切り23件。|
|[本棚・倉庫](../experiments/016/photo_order/README.md)と[日用品](../experiments/016/schema_order/README.md)の項目順|`016-order`|158|写真56件、日用品の先行18件と追加84件。打ち切り4件、形式不正15件。比較する方式が同じ画像に適用されたかを確認する。|
|[複数時点の根拠を引用させる効果](../experiments/016/storage_replay/prompt_trial/README.md)|`016-ordered`|40|5収録10問をモデル2種・視点2通りで比較。先行する直接回答が対照。|
|サーバーの読み込み、終了や推論中の状態|`diagnostics-logs`|18ログ|上の追試には不要。GPUの測定時刻、起動・終了の記録は各ZIP側。|

## 最小の追試

Python 3.11以降の標準ライブラリで、クローンのルートから実行する。下記の名前を置き換えれば1種類ずつ検算できる。ZIP名は拡張子を省いて指定する。

```powershell
python -S reproduce/estimate.py 016-limit
python -S reproduce/restore.py --link 016-limit
python -S reproduce/extra_runs.py 016-limit
```

全件を確認するときは次を使う。`diagnostics` は上の5種類をまとめた名前。既定の検算では画像本体の入手は任意。送信内容を保存した494件では、画像のバイト列、送信された順序のハッシュ、標準化した内容のハッシュも検証する。

```powershell
python -S reproduce/restore.py --link diagnostics diagnostics-logs
python -S reproduce/restore.py --offline --verify diagnostics diagnostics-logs
python -S reproduce/extra_runs.py
python -S reproduce/test_extra_runs.py
```

画像も全件照合するときは次を追加する。通常のクローンでは先頭のコマンドは不要。部分取得の手順は[公開版の導入](README.md)を参照。

```powershell
Get-Content reproduce/sparse-auxiliary.txt | git sparse-checkout add --stdin
python -S reproduce/restore.py --link finder-evidence 016-images 016-household-masks
python -S reproduce/extra_runs.py --pixels
```

## 索引から応答を読む

- [条件別63行](inventory/auxiliary/conditions.tsv)は実行、モデル、処理段階、条件の組。画像数は各行で重複を除いた値。時間は試行の処理秒の合計で、モデルの起動や処理の間の待機を含まない。
- [試行別TSV](inventory/auxiliary/attempts.tsv.gz)はUTF-8、タブ区切り、gzip圧縮。`run` と `task_id` で選び、`output_path` から `output.json` を開く。同じディレクトリに `input.json` と元の応答がある。DINOの37件は `raw.npz`、残る1,501件は `response.bin`。ハッシュはそれぞれ `response_sha256` に入る。
- `event` は同じ実行の `tasks.jsonl` の終了イベント番号。`attempt_id` で開始と終了、関連する全ファイルを結び、`image_sha256` で[画像の取得先](inventory/auxiliary/images.tsv)に結ぶ。`package=git` はリポジトリの画像を指す。
- [検算処理](extra_runs.py)は設定のハッシュ、計画・実行・完了の遷移、要求内容、成果物のサイズとハッシュ、サーバー応答と保存されたテキスト、グラフ出力がある場合の全ノード・辺、件数、索引の一致を確認する。再生成時に同じ文章が返る保証や人手による正誤判定は含まない。モデルの準備は[新規推論の説明](README.md)を参照。

## 出典と加工

[最初の配布版の利用条件](RELEASE.md)と次の作者表示を維持する。対象物の周囲を切り出し、一部は再圧縮または複数コマを配置した。送信データを保存した条件には元の画像バイト列が入る。

- Open Imagesの[初期画像](../experiments/001/ATTRIBUTION.md)、[開発40枚](../experiments/003/ATTRIBUTION.md)、[収納用品](../experiments/016/objects_media/credits.jsonl)、[本棚](../experiments/016/books_media/credits.jsonl)は[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)。[倉庫の出典](../experiments/016/rack_media/credits.jsonl)も参照。
- [YCB-Video](../experiments/016/household_media/README.md)のRGBを使用。[2件の著作権表示とMIT License](../experiments/016/household_media/YCB_LICENSE.txt)は `016-order` にも収録した。
- [収納の映像](../experiments/016/storage_media/attribution.jsonl)はHumaid Tech Inc.（2026）、EgoViz-120、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。質問時点以前の静止画を選び、番号を付けて並べた。
