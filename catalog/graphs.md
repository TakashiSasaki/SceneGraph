# どこで関係の向きを取り違えたか

[問いから選ぶ](questions.md) ｜ [画像別の採点](images.md) ｜ [推論の重複と件数](inferences.md) ｜ [元の評価方法](../experiments/015/evaluate_core.py)

**[検索画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html)** して「画像別比較」から実験015の独立60枚を選びます。左右の方式と判定を指定すると、両方・片方だけ・どちらにも該当しない画像に分けて確認できます。矢印の色は緑が採点対象の向き、赤紫が逆向きです。破線は注釈、実線はモデルが提案した物体の枠を示します。

## 最初に見る1枚

左を `A-OG-PG`、右を `A-OGD-PG` にし、「選んだ関係の回収」で「右だけ」を選びます。対象は `e1963f5e5265fab6` の「人が帽子をかぶっている」です。Gemmaのペア判定にDINOの候補を加えたときの違いが分かります。

|見るところ|Gemmaの候補|GemmaとDINOの候補|
|---|---|---|
|候補物体と記録された関係|3物体、3関係|10物体、12関係|
|帽子から人へ向いた関係|あり。処理115041|同じ処理115041を共有|
|人から帽子へ向いた関係|なし|あり。処理132505。人の枠はDINO、帽子はGemma|
|元の回収判定|未回収|回収。逆方向も残っている|

この1枚の増加だけで方向の判定が改善したとはいえません。「正しい向きのみ」に切り替えると両方式とも同じ6枚です。Qwenの同様の比較では回収は同じ14枚、正向きのみは14枚から13枚に変わります。

## 独立60枚での比較

各方式の分母は60枚です。最初に両端の物体がそろったか、次に指定された関係がどちら向きに出たかを確認します。「回収」は正向きのみと両方向の和です。「該当なし」は対象の関係が両方向ともない場合で、両端不足を含みます。未生成は前段で止まりグラフがない場合です。未注釈の関係の正否や、全物体に対する適合率は判定できません。

|方式|両端あり|回収|正向きのみ|両方向|逆向きのみ|該当なし|未生成|
|---|---:|---:|---:|---:|---:|---:|---:|
|`A-D-FG`|57|8|8|0|15|37|0|
|`A-D-FQ`|57|0|0|0|1|59|0|
|`A-D-PG`|57|7|7|0|25|28|0|
|`A-D-PQ`|57|12|12|0|22|26|0|
|`A-OG-FG`|48|3|3|0|22|35|0|
|`A-OG-FQ`|48|3|3|0|20|37|0|
|`A-OG-PG`|48|6|6|0|22|32|0|
|`A-OG-PQ`|48|9|9|0|21|30|0|
|`A-OGD-FG`|58|6|5|1|18|36|0|
|`A-OGD-FQ`|58|2|2|0|1|57|0|
|`A-OGD-PG`|58|7|6|1|26|27|0|
|`A-OGD-PQ`|58|12|10|2|20|28|0|
|`A-OQ-FG`|52|6|6|0|23|31|0|
|`A-OQ-FQ`|52|1|1|0|26|33|0|
|`A-OQ-PG`|52|11|11|0|17|32|0|
|`A-OQ-PQ`|52|14|14|0|18|28|0|
|`A-OQD-FG`|57|8|7|1|15|37|0|
|`A-OQD-FQ`|57|0|0|0|0|60|0|
|`A-OQD-PG`|57|11|11|0|19|30|0|
|`A-OQD-PQ`|57|14|13|1|19|27|0|
|`B-JG-PG`|41|6|6|0|16|37|1|
|`B-JG-PQ`|41|8|8|0|17|34|1|
|`B-JGD-PG`|57|12|10|2|24|23|1|
|`B-JGD-PQ`|57|17|13|4|16|26|1|
|`B-JQ-PG`|53|10|10|0|20|30|0|
|`B-JQ-PQ`|53|12|12|0|21|27|0|
|`B-JQD-PG`|57|11|10|1|21|28|0|
|`B-JQD-PQ`|57|13|12|1|22|25|0|
|`C-FG`|41|5|5|0|16|38|1|
|`C-FQ`|53|1|1|0|19|40|0|
|`C-JG`|41|1|1|0|6|52|1|
|`C-JQ`|53|0|0|0|0|60|0|
|`C-TG`|48|6|6|0|8|46|0|
|`C-TQ`|52|0|0|0|4|52|4|
|`C-VG`|48|1|1|0|18|41|0|
|`C-VQ`|52|1|1|0|13|46|0|

## 元画像を重ねる

- 独立60枚は[公開画像ZIP](https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-20261221/test-images.zip)を保存し、展開せずに「ZIPまたはJPEGを開く」で指定します。開発40枚はGitに含まれる対象のJPEGを選びます。ファイルは端末内で照合します。途中の出力を切り替えても選択済みの原画はページを閉じるまで使えます。
- 100枚をまとめて持ち歩く場合は通常のGitチェックアウトで次のコマンドを実行します。保存先の `.local/reports/catalog-photos.html` を開くと、上の比較が最初に表示されます。100枚の写真は[開発40枚](../experiments/003/ATTRIBUTION.md)と[独立60枚](../experiments/015/dataset/ATTRIBUTION.md)の原画です。写真の出典と利用条件は画面でも確認できます。

```text
python -S reproduce/restore.py --download-only test-images
python -B -S -X utf8 catalog/local_photos.py
python -B -S -X utf8 catalog/local_photos.py --check
```

## グラフと判定を表で見る

- [画像別グラフ](graph-results.tsv.gz) は 3,924行。開発40枚、独立60枚、開発画像の部分集合8枚と動作確認1枚にそれぞれ基本36方式を対応させています。実体のあるグラフは3,913件、前段失敗は11件です。候補の枠だけが別の方式で確認できた場合は `pool_attempt` から参照できます。
- [候補物体](graph-nodes.tsv.gz) は 9,762行。候補集合を共有する方式は `pool_id` で参照します。座標は左上原点の0〜1です。[対象枠](graph-targets.tsv) と正規化した種類が一致し、枠の重なり（IoU）が0.5以上の候補を照合します。
- [関係](graph-edges.tsv.gz) は 14,297行。`key` と `image_id` で絞り、`subject_id` と `object_id` を候補集合内の `uid` につなぎます。`source_step` と追加確認があれば `verification_step` を[処理履歴](inferences.md)で引けます。
- `forward` と `reverse` は指定された述語が一致した辺です。`other_predicate` と `other_reverse` は対象の2物体に対して別の述語を使った辺、`other_pair` はそれ以外の物体を含む辺です。これらを誤検出とは数えません。グラフ自体の `direction=both` は、指定関係が両方向で見つかったことを示します。

```text
python -X utf8 catalog/query.py --compare 015 test A-OG-PG A-OGD-PG --metric both_directions --where result=right_only
python -X utf8 catalog/query.py graph-edges --where key=test/A-OGD-PG --where image_id=e1963f5e5265fab6
python -X utf8 catalog/query.py graph-nodes --where pool_id=test/OG+D/e1963f5e5265fab6
python -X utf8 catalog/trace.py test/A-OGD-PG e1963f5e5265fab6 --step 132505
```

抽出・再検算の手順は[作成方法](METHOD.md)にあります。モデルの再ロードは不要です。
