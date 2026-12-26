# 実験015で、どの推論を共有したか調べる

[問いから探す](questions.md) ｜ [同一画像での採点](images.md) ｜ [条件と対象の選び方](conditions.md) ｜ [取得方法](../reproduce/ARCHIVES.md)

**[検索画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html)** して「条件・画像別」で条件を選びます。画像の下で比較相手を選ぶと、両方が参照した推論、各条件だけの推論、途中で正常に終わらなかった件数を確認できます。

## 分析したい問いと比較する条件

数値は同じ対象画像で各条件が参照した**実際のモデル呼び出し**です。関係の回収は画像ごとに照合しました。一方の条件が別の条件の入力も参照する場合があります。

|調べたいこと|左 / 右|画像|推論 左 / 右|共通|右のみ Qwen / Gemma / DINO|指定関係の回収 両方 / 左だけ / 右だけ|
|---|---|---:|---:|---:|---:|---:|
|QwenにDINOの候補を追加し、画像全体で判定|`test/A-OQ-FQ` / `test/A-OQD-FQ`|60|120 / 720|60|60 / 0 / 600|0 / 1 / 0|
|QwenにDINOの候補を追加し、ペアで判定|`test/A-OQ-PQ` / `test/A-OQD-PQ`|60|1,301 / 5,945|1,301|4,044 / 0 / 600|14 / 0 / 0|
|GemmaにDINOの候補を追加し、ペアで判定|`test/A-OG-PG` / `test/A-OGD-PG`|60|800 / 5,574|800|0 / 4,174 / 600|6 / 0 / 1|
|同じ結果を別の条件として採点|`test/A-OQD-PQ` / `test/H02-Q-P@Q`|60|5,945 / 5,945|5,945|0 / 0 / 0|—|
|追加試験で元の応答をどこまで再利用したか|`test/A-OQ-PQ` / `test/H05-Q-D-static`|60|1,301 / 1,901|1,301|0 / 0 / 600|—|
|同じDINO検出を別の範囲で集計|`dev8/D07-D-full-tiles` / `dev8/D07-D-tiles`|8|400 / 400|400|0 / 0 / 0|—|

- **ペア判定を増やす価値**　独立60枚で、Qwenの指定関係の回収は同じ14枚、Gemmaは6枚から7枚になりました。追加分 `e1963f5e5265fab6` の `person → wearing → hat` には逆向きも含まれます。正しい向きだけを出した画像はQwenが14枚から13枚、Gemmaは両方6枚です。「—」はこの採点表で両方式の値がそろわない比較です。[原画と関係の矢印](graphs.md)、[画像別の採点理由](images.md)で物体段階と関係段階を分けます。
- **共有と独立性**　追加でモデルを呼ばずに同じグラフを別の観点で集計した例もあります。共有が0件でも、同じ画像や類似の設定は独立したデータの追加にはなりません。
- **母数**　表の画像数は両条件で選択された画像です。正常終了に限定していません。対象ごとに指定された関係の回収だけを数えています。すべての関係の精度、収納先の正答率、推論時間の実測差には使えません。

## 原表までたどる

1. [条件別の集計](inferences.tsv) に画像のある 687 条件を載せました。手動確認・審査など画像行を持たない項目を含む一覧は[条件表](conditions.tsv)です。
2. [画像別の表](condition-images.tsv.gz) の `roots` は最終処理、`call_steps` は参照した推論の番号です。`shared_calls` はほかの条件でも使った推論の件数です。`packages` は選択結果、`dependencies` は前段と生応答込み、`crop_packages` は切り出し画像を含むZIPです。
3. [依存関係の表](src/dependencies.tsv.gz) の `step` で検索します。162,725行あります。`parents` が入力、`alias` が同じ試行の再利用（reuse）または別実行の保存済み応答（external）です。番号はこの版の表内で有効です。別の版との照合には `run`、`task_id`、`attempt` を使います。
4. `record_zip` には依頼と処理結果、`raw_zip` には応答、`crop_zip` には切り出しが入ります。番号からファイルを読む例を下に示します。ダウンロード前の推論数の比較にはカタログだけで足ります。基本36方式では `target_hit` が指定関係、`endpoints` が両端の物体の回収です。空欄はこの採点の対象外です。

## 再集計の例

```text
python -X utf8 catalog/trace.py test/A-OQ-PQ --vs test/A-OQD-PQ
python -X utf8 catalog/trace.py test/A-OQD-PQ 02faf16985aa399a
python -X utf8 catalog/trace.py test/A-OQD-PQ 02faf16985aa399a --steps --model Q
python -X utf8 catalog/query.py dependencies --where step=109820
```

この画像での77回はQwenが67、DINOが10です。最初の物体検出の依頼と応答は次のコマンドで読めます。リポジトリ直下で必要な2つのZIPを取得します。実行済みのモデルやGPUは不要です。

```text
python -S reproduce/restore.py --download-only test-v1-records test-v1-raw
python -X utf8 catalog/trace.py test/A-OQD-PQ 02faf16985aa399a --step 109820 --read input
python -X utf8 catalog/trace.py test/A-OQD-PQ 02faf16985aa399a --step 109820 --read raw
```

`--read output` で処理済みの結果も読めます。DINO配列と切り出し画像の場合は、照合値とファイル情報を返します。全ファイルの復元には [restore.py](../reproduce/restore.py) を使います。

## 数え方

- 対象は[実験015の照合表](../experiments/015/replication/reports/checked-v3/image_tasks.tsv)で選ばれた処理から、記録された入力と参照をたどれる範囲です。未採用の試行、別の診断や本体に含まれない再実行は対象外です。空白対照の集計は10個のDINO問い合わせまでたどります。
- 各条件内で重複を除いた合計は延べ **670,553件**。条件間でも重複を除いた **127,044件** のうち、83,495件は複数の条件で参照されています。Qwen 59,864件、Gemma 56,432件、Grounding DINO 10,748件。途中終了と不正形式も計135件含めました。
- `reused` 16,473件、`external` 3,907件は参照元の実行だけを数えます。検出後のしきい値変更、組み立て、投票は `compute` です。前段で失敗した処理は `upstream` として保持します。
- `call_us` は採用したモデル試行ごとの記録時間をマイクロ秒へ丸めてから足した値です。モデルのロード、待ち時間や別処理を含む経過時間とは異なります。`generated` はQwenとGemmaで記録された生成トークン数です。
