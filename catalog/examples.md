# 問いごとの最初の比較

[総目次](README.md) ｜ [比較手順と制約](questions.md) ｜ [選択規則](src/examples.tsv) ｜ [列と抽出条件](examples.tsv) ｜ [検算方法](METHOD.md)

問いごとに最初に比較する表を一つ選びました。全行を開くと出典と同じ並びの値、または指定した列の抜粋が読めます。同じ原表を別の問いに使うことがあります。表の行数は標本数と一致するとは限りません。

リポジトリ直下で各コマンドを実行すると、その問いの表をTSVで出力します。検索版HTMLの「問い」からも保存できます。

<a id="shelf"></a>

## 棚の何段目にどの瓶や容器があるか

**所在3問と26条件**　同じ設問の中で物品の先頭一致、直接の相手、指定した経路の一致を順に比べる。1写真を26回数えず、実写と合成を分ける。

[unique-answers.tsv](../catalog/unique-answers.tsv) ／ 所在の設問のみ、重複した検出4条件を除外。found は物品が1位、found3 は上位3件、guide は案内あり、first は直接の相手と関係が一致、full は指定経路の一致。実写は指定区間を照合し、要確認の案内は needs_review に残す。 ／ [注意点と関連資料](questions.md#shelf)

`python -X utf8 catalog/query.py --example shelf`

<details><summary>78行 × 15列を開く</summary>

|question|medium|family|condition|graph|status|found|found3|guide|first|full|wrong_chain|misdirected|source|line|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|p01-where|real|all|R2-D|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|1|
|p01-where|real|all|R2-geo|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|2|
|p01-where|real|all|R2-low|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|3|
|p01-where|real|all|R2-geo-low|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|4|
|p01-where|real|all|R1-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|5|
|p01-where|real|all|R1-G|truncated|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|6|
|p01-where|real|all|R3-Q|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|7|
|p01-where|real|all|R3-G|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|8|
|p01-where|real|all|R4-Q|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|9|
|p01-where|real|all|R4-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|10|
|p01-where|real|all|R6-noD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|11|
|p01-where|real|all|R6-noD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|12|
|p01-where|real|all|R6-withD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|13|
|p01-where|real|all|R6-withD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|14|
|p02-where|real|all|R2-D|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|15|
|p02-where|real|all|R2-geo|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|16|
|p02-where|real|all|R2-low|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|17|
|p02-where|real|all|R2-geo-low|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|18|
|p02-where|real|all|R1-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|19|
|p02-where|real|all|R1-G|truncated|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|20|
|p02-where|real|all|R3-Q|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|21|
|p02-where|real|all|R3-G|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|22|
|p02-where|real|all|R4-Q|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|23|
|p02-where|real|all|R4-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|24|
|p02-where|real|all|R6-noD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|25|
|p02-where|real|all|R6-noD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|26|
|p02-where|real|all|R6-withD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|27|
|p02-where|real|all|R6-withD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|28|
|p03-where|synthetic|all|R2-D|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|29|
|p03-where|synthetic|all|R2-geo|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|30|
|p03-where|synthetic|all|R2-low|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|31|
|p03-where|synthetic|all|R2-geo-low|ok|answered|false|false|true|false|false|true|true|experiments/016/still_storage/reports/all/details.jsonl.gz|32|
|p03-where|synthetic|all|R1-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|33|
|p03-where|synthetic|all|R1-G|truncated|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|34|
|p03-where|synthetic|all|R3-Q|ok|answered|false|false|true|false|false|true|true|experiments/016/still_storage/reports/all/details.jsonl.gz|35|
|p03-where|synthetic|all|R3-G|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|36|
|p03-where|synthetic|all|R4-Q|ok|answered|false|false|true|false|false|true|true|experiments/016/still_storage/reports/all/details.jsonl.gz|37|
|p03-where|synthetic|all|R4-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|38|
|p03-where|synthetic|all|R6-noD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|39|
|p03-where|synthetic|all|R6-noD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|40|
|p03-where|synthetic|all|R6-withD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|41|
|p03-where|synthetic|all|R6-withD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|42|
|p01-where|real|transfer|Q/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|1|
|p01-where|real|transfer|Q/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|2|
|p01-where|real|transfer|G/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|3|
|p01-where|real|transfer|G/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|4|
|p01-where|real|transfer|Q+G/plain|ok|ambiguous|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|5|
|p01-where|real|transfer|Q+G/recover|ok|ambiguous|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|6|
|p01-where|real|transfer|Q+D/plain|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|7|
|p01-where|real|transfer|Q+D/recover|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|8|
|p01-where|real|transfer|G+D/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|9|
|p01-where|real|transfer|G+D/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|10|
|p01-where|real|transfer|Q+G+D/plain|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|11|
|p01-where|real|transfer|Q+G+D/recover|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|12|
|p02-where|real|transfer|Q/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|13|
|p02-where|real|transfer|Q/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|14|
|p02-where|real|transfer|G/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|15|
|p02-where|real|transfer|G/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|16|
|p02-where|real|transfer|Q+G/plain|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|17|
|p02-where|real|transfer|Q+G/recover|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|18|
|p02-where|real|transfer|Q+D/plain|ok|needs_review|true|true|true|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|19|
|p02-where|real|transfer|Q+D/recover|ok|ambiguous|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|20|
|p02-where|real|transfer|G+D/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|21|
|p02-where|real|transfer|G+D/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|22|
|p02-where|real|transfer|Q+G+D/plain|ok|needs_review|true|true|true|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|23|
|p02-where|real|transfer|Q+G+D/recover|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|24|
|p03-where|synthetic|transfer|Q/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|25|
|p03-where|synthetic|transfer|Q/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|26|
|p03-where|synthetic|transfer|G/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|27|
|p03-where|synthetic|transfer|G/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|28|
|p03-where|synthetic|transfer|Q+G/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|29|
|p03-where|synthetic|transfer|Q+G/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|30|
|p03-where|synthetic|transfer|Q+D/plain|ok|answered|false|false|true|false|false|true|true|experiments/016/still_storage/reports/transfer/details.jsonl.gz|31|
|p03-where|synthetic|transfer|Q+D/recover|ok|answered|false|false|true|false|false|true|true|experiments/016/still_storage/reports/transfer/details.jsonl.gz|32|
|p03-where|synthetic|transfer|G+D/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|33|
|p03-where|synthetic|transfer|G+D/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|34|
|p03-where|synthetic|transfer|Q+G+D/plain|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|35|
|p03-where|synthetic|transfer|Q+G+D/recover|ok|unknown|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|36|

</details>

<a id="crowded"></a>

## 箱に多数の物が重なっていても、何個どこにあるか

**画像群と検出条件**　同じ対象で条件を替え、個体の位置一致、追加候補、写真ごとの個数一致を並べる。個体単位の回収と写真単位の成功を分ける。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/bin_media/RESULTS.md?plain=1#L15-L25) ／ bin-L15 15〜25行 ／ [注意点と関連資料](questions.md#crowded)

`python -X utf8 catalog/query.py --example crowded`

<details><summary>9行 × 8列を開く</summary>

|対象|条件|候補|位置一致 / 公開個体|未対応候補|個数一致 / 画像|全件一致 / 画像|MAE|
|---|---|---|---|---|---|---|---|
|日用品・高解像度|R2-D|108|41 / 79|67|2 / 12|0 / 12|3.08|
|同上|R2-low|164|52 / 79|112|0 / 12|0 / 12|7.08|
|同上|R2-cap12|105|40 / 79|65|2 / 12|0 / 12|2.83|
|日用品・低解像度|R2-D|101|35 / 80|66|1 / 12|0 / 12|3.75|
|同上|R2-low|207|49 / 80|158|0 / 12|0 / 12|10.58|
|同上|R2-cap12|101|35 / 80|66|1 / 12|0 / 12|3.75|
|同型品|R2-D|109|46 / 46|63|0 / 6|0 / 6|10.50|
|同上|R2-low|144|46 / 46|98|0 / 6|0 / 6|16.33|
|同上|R2-cap12|69|43 / 46|26|1 / 6|1 / 6|3.83|

</details>

<a id="room"></a>

## 部屋のどこに何があり、移動したか

**所在3問と26条件**　同じ写真の家具と小物について先頭候補と経路を確認する。移動は一枚で判定できないため時系列の追加資料で調べる。

[unique-answers.tsv](../catalog/unique-answers.tsv) ／ 所在の設問のみ、重複した検出4条件を除外。found は物品が1位、found3 は上位3件、guide は案内あり、first は直接の相手と関係が一致、full は指定経路の一致。実写は指定区間を照合し、要確認の案内は needs_review に残す。 ／ [注意点と関連資料](questions.md#room)

`python -X utf8 catalog/query.py --example room`

<details><summary>78行 × 15列を開く</summary>

|question|medium|family|condition|graph|status|found|found3|guide|first|full|wrong_chain|misdirected|source|line|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|p07-where|real|all|R2-D|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|85|
|p07-where|real|all|R2-geo|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|86|
|p07-where|real|all|R2-low|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|87|
|p07-where|real|all|R2-geo-low|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|88|
|p07-where|real|all|R1-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|89|
|p07-where|real|all|R1-G|truncated|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|90|
|p07-where|real|all|R3-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|91|
|p07-where|real|all|R3-G|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|92|
|p07-where|real|all|R4-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|93|
|p07-where|real|all|R4-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|94|
|p07-where|real|all|R6-noD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|95|
|p07-where|real|all|R6-noD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|96|
|p07-where|real|all|R6-withD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|97|
|p07-where|real|all|R6-withD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|98|
|p08-where|real|all|R2-D|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|99|
|p08-where|real|all|R2-geo|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|100|
|p08-where|real|all|R2-low|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|101|
|p08-where|real|all|R2-geo-low|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|102|
|p08-where|real|all|R1-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|103|
|p08-where|real|all|R1-G|truncated|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|104|
|p08-where|real|all|R3-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|105|
|p08-where|real|all|R3-G|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|106|
|p08-where|real|all|R4-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|107|
|p08-where|real|all|R4-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|108|
|p08-where|real|all|R6-noD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|109|
|p08-where|real|all|R6-noD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|110|
|p08-where|real|all|R6-withD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|111|
|p08-where|real|all|R6-withD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|112|
|p09-where|synthetic|all|R2-D|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|113|
|p09-where|synthetic|all|R2-geo|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|114|
|p09-where|synthetic|all|R2-low|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|115|
|p09-where|synthetic|all|R2-geo-low|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|116|
|p09-where|synthetic|all|R1-Q|invalid|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|117|
|p09-where|synthetic|all|R1-G|invalid|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|118|
|p09-where|synthetic|all|R3-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|119|
|p09-where|synthetic|all|R3-G|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|120|
|p09-where|synthetic|all|R4-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|121|
|p09-where|synthetic|all|R4-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|122|
|p09-where|synthetic|all|R6-noD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|123|
|p09-where|synthetic|all|R6-noD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|124|
|p09-where|synthetic|all|R6-withD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|125|
|p09-where|synthetic|all|R6-withD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|126|
|p07-where|real|transfer|Q/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|73|
|p07-where|real|transfer|Q/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|74|
|p07-where|real|transfer|G/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|75|
|p07-where|real|transfer|G/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|76|
|p07-where|real|transfer|Q+G/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|77|
|p07-where|real|transfer|Q+G/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|78|
|p07-where|real|transfer|Q+D/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|79|
|p07-where|real|transfer|Q+D/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|80|
|p07-where|real|transfer|G+D/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|81|
|p07-where|real|transfer|G+D/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|82|
|p07-where|real|transfer|Q+G+D/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|83|
|p07-where|real|transfer|Q+G+D/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|84|
|p08-where|real|transfer|Q/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|85|
|p08-where|real|transfer|Q/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|86|
|p08-where|real|transfer|G/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|87|
|p08-where|real|transfer|G/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|88|
|p08-where|real|transfer|Q+G/plain|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|89|
|p08-where|real|transfer|Q+G/recover|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|90|
|p08-where|real|transfer|Q+D/plain|ok|ambiguous|false|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|91|
|p08-where|real|transfer|Q+D/recover|ok|ambiguous|false|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|92|
|p08-where|real|transfer|G+D/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|93|
|p08-where|real|transfer|G+D/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|94|
|p08-where|real|transfer|Q+G+D/plain|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|95|
|p08-where|real|transfer|Q+G+D/recover|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|96|
|p09-where|synthetic|transfer|Q/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|97|
|p09-where|synthetic|transfer|Q/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|98|
|p09-where|synthetic|transfer|G/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|99|
|p09-where|synthetic|transfer|G/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|100|
|p09-where|synthetic|transfer|Q+G/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|101|
|p09-where|synthetic|transfer|Q+G/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|102|
|p09-where|synthetic|transfer|Q+D/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|103|
|p09-where|synthetic|transfer|Q+D/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|104|
|p09-where|synthetic|transfer|G+D/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|105|
|p09-where|synthetic|transfer|G+D/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|106|
|p09-where|synthetic|transfer|Q+G+D/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|107|
|p09-where|synthetic|transfer|Q+G+D/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|108|

</details>

<a id="desk"></a>

## 雑多な机の上の小物を個別に見つけられるか

**所在3問と26条件**　机上の物品が候補に入った後、どの段で案内に失敗したかを設問別に調べる。重複した机の扱いは個別のグラフで確認する。

[unique-answers.tsv](../catalog/unique-answers.tsv) ／ 所在の設問のみ、重複した検出4条件を除外。found は物品が1位、found3 は上位3件、guide は案内あり、first は直接の相手と関係が一致、full は指定経路の一致。実写は指定区間を照合し、要確認の案内は needs_review に残す。 ／ [注意点と関連資料](questions.md#desk)

`python -X utf8 catalog/query.py --example desk`

<details><summary>78行 × 15列を開く</summary>

|question|medium|family|condition|graph|status|found|found3|guide|first|full|wrong_chain|misdirected|source|line|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|p10-where|real|all|R2-D|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|127|
|p10-where|real|all|R2-geo|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|128|
|p10-where|real|all|R2-low|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|129|
|p10-where|real|all|R2-geo-low|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|130|
|p10-where|real|all|R1-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|131|
|p10-where|real|all|R1-G|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|132|
|p10-where|real|all|R3-Q|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|133|
|p10-where|real|all|R3-G|ok|ambiguous|false|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|134|
|p10-where|real|all|R4-Q|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|135|
|p10-where|real|all|R4-G|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|136|
|p10-where|real|all|R6-noD-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|137|
|p10-where|real|all|R6-noD-G|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|138|
|p10-where|real|all|R6-withD-Q|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|139|
|p10-where|real|all|R6-withD-G|ok|unknown|false|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|140|
|p11-where|real|all|R2-D|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|141|
|p11-where|real|all|R2-geo|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|142|
|p11-where|real|all|R2-low|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|143|
|p11-where|real|all|R2-geo-low|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|144|
|p11-where|real|all|R1-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|145|
|p11-where|real|all|R1-G|truncated|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|146|
|p11-where|real|all|R3-Q|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|147|
|p11-where|real|all|R3-G|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|148|
|p11-where|real|all|R4-Q|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|149|
|p11-where|real|all|R4-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|150|
|p11-where|real|all|R6-noD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|151|
|p11-where|real|all|R6-noD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|152|
|p11-where|real|all|R6-withD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|153|
|p11-where|real|all|R6-withD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|154|
|p12-where|synthetic|all|R2-D|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|155|
|p12-where|synthetic|all|R2-geo|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|156|
|p12-where|synthetic|all|R2-low|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|157|
|p12-where|synthetic|all|R2-geo-low|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|158|
|p12-where|synthetic|all|R1-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|159|
|p12-where|synthetic|all|R1-G|invalid|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|160|
|p12-where|synthetic|all|R3-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|161|
|p12-where|synthetic|all|R3-G|invalid|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|162|
|p12-where|synthetic|all|R4-Q|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|163|
|p12-where|synthetic|all|R4-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|164|
|p12-where|synthetic|all|R6-noD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|165|
|p12-where|synthetic|all|R6-noD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|166|
|p12-where|synthetic|all|R6-withD-Q|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|167|
|p12-where|synthetic|all|R6-withD-G|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/all/details.jsonl.gz|168|
|p10-where|real|transfer|Q/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|109|
|p10-where|real|transfer|Q/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|110|
|p10-where|real|transfer|G/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|111|
|p10-where|real|transfer|G/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|112|
|p10-where|real|transfer|Q+G/plain|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|113|
|p10-where|real|transfer|Q+G/recover|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|114|
|p10-where|real|transfer|Q+D/plain|ok|ambiguous|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|115|
|p10-where|real|transfer|Q+D/recover|ok|ambiguous|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|116|
|p10-where|real|transfer|G+D/plain|ok|ambiguous|false|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|117|
|p10-where|real|transfer|G+D/recover|ok|ambiguous|false|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|118|
|p10-where|real|transfer|Q+G+D/plain|ok|ambiguous|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|119|
|p10-where|real|transfer|Q+G+D/recover|ok|needs_review|true|true|true|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|120|
|p11-where|real|transfer|Q/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|121|
|p11-where|real|transfer|Q/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|122|
|p11-where|real|transfer|G/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|123|
|p11-where|real|transfer|G/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|124|
|p11-where|real|transfer|Q+G/plain|ok|ambiguous|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|125|
|p11-where|real|transfer|Q+G/recover|ok|ambiguous|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|126|
|p11-where|real|transfer|Q+D/plain|ok|ambiguous|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|127|
|p11-where|real|transfer|Q+D/recover|ok|ambiguous|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|128|
|p11-where|real|transfer|G+D/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|129|
|p11-where|real|transfer|G+D/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|130|
|p11-where|real|transfer|Q+G+D/plain|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|131|
|p11-where|real|transfer|Q+G+D/recover|ok|unknown|true|true|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|132|
|p12-where|synthetic|transfer|Q/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|133|
|p12-where|synthetic|transfer|Q/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|134|
|p12-where|synthetic|transfer|G/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|135|
|p12-where|synthetic|transfer|G/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|136|
|p12-where|synthetic|transfer|Q+G/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|137|
|p12-where|synthetic|transfer|Q+G/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|138|
|p12-where|synthetic|transfer|Q+D/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|139|
|p12-where|synthetic|transfer|Q+D/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|140|
|p12-where|synthetic|transfer|G+D/plain|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|141|
|p12-where|synthetic|transfer|G+D/recover|upstream_failed|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|142|
|p12-where|synthetic|transfer|Q+G+D/plain|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|143|
|p12-where|synthetic|transfer|Q+G+D/recover|ok|not_found|false|false|false|false|false|false|false|experiments/016/still_storage/reports/transfer/details.jsonl.gz|144|

</details>

<a id="books"></a>

## 本棚で書名、巻号、右隣の本まで探せるか

**書籍とケースの24問**　写真、位置、小さな枠での位置の順に1位一致を比べる。OCR追加時は同じモデルと質問を対応付け、隣の本の関係は別の表で調べる。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/book_graphs/README.md?plain=1#L77-L91) ／ book-graph-L77 77〜91行 ／ [注意点と関連資料](questions.md#books)

`python -X utf8 catalog/query.py --example books`

<details><summary>13行 × 6列を開く</summary>

|方法|候補あり|写真1位|位置1位|小さめの枠で位置1位|位置上位3|
|---|---|---|---|---|---|
|Qwen 単体 R1|0|0|0|0|0|
|DINO → Qwen R3|11|10|4|2|5|
|Qwen と DINO → Qwen R4|11|10|4|2|5|
|Gemma 単体 R1|13|12|11|8|12|
|DINO → Gemma R3|5|5|0|0|1|
|Gemma と DINO → Gemma R4|9|8|4|3|5|
|両モデル → Qwen R6|3|2|1|0|1|
|両モデルと DINO → Qwen R6|6|5|4|3|4|
|両モデル → Gemma R6|12|11|9|7|9|
|両モデルと DINO → Gemma R6|9|8|4|3|5|
|OCR 単体|10|5|2|2|2|
|Gemma R1 ＋ OCR|16|12|10|9|11|
|DINO → Qwen R3 ＋ OCR|17|12|6|5|8|

</details>

<a id="warehouse"></a>

## 倉庫のコンテナと中身をどこまで記録できるか

**倉庫の同じ6枚**　語彙ごとに位置だけ、標準語で種類も一致、拡張語で一致を順に確認する。容器が見つかっても内部を確認できたことにはならない。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/rack_eval/reports/gpu/REPORT.md?plain=1#L5-L18) ／ rack-L5 5〜18行 ／ [注意点と関連資料](questions.md#warehouse)

`python -X utf8 catalog/query.py --example warehouse`

<details><summary>12行 × 10列を開く</summary>

|条件|正常 / 6|候補|位置のみ|標準語|拡張語|パレット|小型|スチレージ|拡張語の未対応候補|
|---|---|---|---|---|---|---|---|---|---|
|common/R2-D|6|40|5|0|5|0|5|0|35|
|common/R2-geo|6|40|5|0|5|0|5|0|35|
|common/R2-low|6|88|16|0|14|0|14|0|74|
|common/R2-cap12|6|31|5|0|5|0|5|0|26|
|logistics/R2-D|6|38|11|3|9|3|6|0|29|
|logistics/R2-geo|6|38|11|3|9|3|6|0|29|
|logistics/R2-low|6|64|17|3|15|3|11|1|49|
|logistics/R2-cap12|6|32|11|3|9|3|6|0|23|
|single/R2-D|6|161|30|11|29|9|19|1|132|
|single/R2-geo|6|161|30|11|29|9|19|1|132|
|single/R2-low|6|261|42|13|42|10|31|1|219|
|single/R2-cap12|6|72|12|4|11|4|6|1|61|

</details>

<a id="boxes"></a>

## どの箱に何が入っているか、似た箱を区別できるか

**物品候補の作り方と提示数**　同じ列挙方式と上限の行で、位置規則と両モデルによる直接の相手の選択を比べる。実写16問と合成8問を分ける。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/reproduce/cases/location/inventory/links/RESULTS.md?plain=1#L13-L27) ／ links-L13 13〜27行 ／ [注意点と関連資料](questions.md#boxes)

`python -X utf8 catalog/query.py --example boxes`

<details><summary>13行 × 8列を開く</summary>

|列挙|上限|実写で位置規則 / 16|Gemma / 16|Qwen / 16|合成で位置規則 / 8|Gemma / 8|Qwen / 8|
|---|---|---|---|---|---|---|---|
|D|共通|4|3|5|1|1|1|
|Q|12|1|0|1|0|0|0|
|Q|24|1|0|1|0|0|0|
|G|12|0|1|1|0|0|0|
|G|24|2|2|2|0|0|0|
|Q＋G|12|1|0|2|0|0|0|
|Q＋G|24|4|3|4|0|0|0|
|D＋Q|12|5|3|**6**|0|0|0|
|D＋Q|24|5|3|**6**|1|1|1|
|D＋G|12|4|3|4|1|1|1|
|D＋G|24|2|2|3|1|1|1|
|D＋Q＋G|12|5|3|5|0|0|0|
|D＋Q＋G|24|3|2|4|1|1|1|

</details>

<a id="nested"></a>

## 多段の入れ子で物品から内箱・外箱までたどれるか

**関係の種類と判定モデル**　物品から箱はitem_inside、箱から外箱はbox_insideを選ぶ。全件nから完成、位置、両端の種類、正方向の一致へとどこで減るかを追う。

[direct-edges.tsv](../reproduce/results/direct-edges.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#nested)

`python -X utf8 catalog/query.py --example nested`

<details><summary>8行 × 9列を開く</summary>

|group|model|n|complete|positions|child_typed|both_typed|hits|reverse|
|---|---|---|---|---|---|---|---|---|
|box_inside|G|864|24|24|24|24|0|0|
|item_inside|G|720|30|24|0|0|0|0|
|located_in|G|216|6|6|0|0|0|0|
|on|G|576|12|12|12|0|0|0|
|box_inside|Q|864|142|142|128|115|0|13|
|item_inside|Q|720|140|112|9|9|0|0|
|located_in|Q|216|38|28|6|0|0|0|
|on|Q|576|93|93|79|18|0|3|

</details>

<a id="still"></a>

## 静止画1枚から作ったシーングラフを何で比較するか

**一般画像の指定関係と候補の変更**　開発と独立で同じ候補変更を照合する。増加と減少を相殺する前の数と辺数を併記する。画像全体の全辺の正解率は求められない。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/015/replication/INDEPENDENT.md?plain=1#L13-L18) ／ test-L13 13〜18行 ／ [注意点と関連資料](questions.md#still)

`python -X utf8 catalog/query.py --example still`

<details><summary>4行 × 6列を開く</summary>

|比較|開発40枚|独立60枚|独立の増加・減少|差の95%区間|出力した辺の総数|
|---|---|---|---|---|---|
|Qの候補をDに置換|6→5|14→12|+5、−7|−15.0〜+8.3|226→235|
|QにDを追加|6→9|14→14|+0、−0|0〜0|226→382|
|Gの候補をDに置換|1→6|6→7|+4、−3|−6.7〜+10.0|169→398|
|GにDを追加|1→2|6→7|+1、−0|0〜+5.0|169→656|

</details>

<a id="qwen"></a>

## Qwen 単体のどの作り方を比べるか

**独立60枚のQwen単体**　同じ60枚でS1からS7の指定関係の一致、逆向きだけ、空出力、失敗を見比べる。両端が出た画像だけに分母を狭めない。

[conditions.tsv](../experiments/015/replication/reports/test/conditions.tsv) ／ phase=test、view=first、scope=all、models=Q ／ [注意点と関連資料](questions.md#qwen)

`python -X utf8 catalog/query.py --example qwen`

<details><summary>7行 × 12列を開く</summary>

|method|condition|models|count|both|hit|forward_only|reverse_only|bidirectional|edges|failed|empty|
|---|---|---|---|---|---|---|---|---|---|---|---|
|S1|C-JQ|Q|60|53|0|0|0|0|0|0|60|
|S2|A-OQ-FQ|Q|60|52|1|1|26|0|110|0|20|
|S3|A-OQ-PQ|Q|60|52|14|14|18|0|226|0|3|
|S4|C-FQ|Q|60|53|1|1|19|0|70|0|30|
|S5|B-JQ-PQ|Q|60|53|12|12|21|0|279|0|1|
|S6|C-TQ|Q|60|52|0|0|4|0|27|4|36|
|S7|C-VQ|Q|60|52|1|1|13|0|33|0|31|

</details>

<a id="gemma"></a>

## Gemma 単体で枠と関係のどちらに改善の余地があるか

**独立60枚のGemma単体**　方式ごとに両端の検出、一致、向き、辺数と失敗を見る。複数方式へ同じ前段の失敗が波及するため、方式の行を独立標本として合算しない。

[conditions.tsv](../experiments/015/replication/reports/test/conditions.tsv) ／ phase=test、view=first、scope=all、models=G ／ [注意点と関連資料](questions.md#gemma)

`python -X utf8 catalog/query.py --example gemma`

<details><summary>7行 × 12列を開く</summary>

|method|condition|models|count|both|hit|forward_only|reverse_only|bidirectional|edges|failed|empty|
|---|---|---|---|---|---|---|---|---|---|---|---|
|S1|C-JG|G|60|41|1|1|6|0|72|1|28|
|S2|A-OG-FG|G|60|48|3|3|22|0|112|0|6|
|S3|A-OG-PG|G|60|48|6|6|22|0|169|0|5|
|S4|C-FG|G|60|41|5|5|16|0|102|1|8|
|S5|B-JG-PG|G|60|41|6|6|16|0|118|1|9|
|S6|C-TG|G|60|48|6|6|8|0|51|0|22|
|S7|C-VG|G|60|48|1|1|18|0|53|0|13|

</details>

<a id="dino"></a>

## Grounding DINO 単独で何が分かるか

**開発40枚の検出条件**　指定物体80件の位置・種類と、両端が同時に出た画像40枚の判定を分ける。誤検出は不在を比較できた範囲だけを読む。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/015/DEV40_DETECTOR.md?plain=1#L11-L24) ／ dino-L11 11〜24行 ／ [注意点と関連資料](questions.md#dino)

`python -X utf8 catalog/query.py --example dino`

<details><summary>12行 × 6列を開く</summary>

|条件|物体 / 80|両端 / 40|D00から増・減|全ペア|不在注釈に反した組 / 比較できた組|
|---|---|---|---|---|---|
|D00 標準|66|28|基準|2,022|3/7|
|D01 一括入力、正順|57|22|+1 −7|648|2/7|
|D02 一括入力の文字閾値0.35|52|18|+0 −10|363|0/7|
|D02 冠詞なし|64|28|+4 −4|1,114|3/7|
|D03 検出閾値0.20|68|29|+1 −0|2,640|6/7|
|D03 検出閾値0.40|57|24|+0 −4|808|3/7|
|D04 クラス内の抑制なし|66|28|+0 −0|2,137|3/7|
|D05 異なる名前の競合で下位を抑制|63|26|+0 −2|742|1/7|
|D06 上限6|57|22|+0 −6|600|3/7|
|D06 上限なし|66|28|+0 −0|2,291|3/7|
|D07 タイルのみ|20|2|+0 −26|1,980|4/6|
|D07 全景からタイルの順|60|25|+0 −3|2,376|4/6|

</details>

<a id="add"></a>

## DINO を足すと Qwen や Gemma の何が改善するか

**独立60枚の事前指定4対**　primary_addは候補追加、primary_replaceは置換。判定器を固定し、gainとloss、両端が元からあった場合と増えた場合、辺数の差を並べる。

[contrasts.tsv](../experiments/015/replication/reports/test/contrasts.tsv) ／ phase=test、view=first、scope=all、primary=1 ／ [注意点と関連資料](questions.md#add)

`python -X utf8 catalog/query.py --example add`

<details><summary>4行 × 11列を開く</summary>

|base|other|labels|count|before|after|gain|loss|new_pair_gain|existing_pair_gain|edge_delta|
|---|---|---|---|---|---|---|---|---|---|---|
|A-OQ-PQ|A-D-PQ|primary_replace|60|14|12|5|7|1|4|9|
|A-OQ-PQ|A-OQD-PQ|primary_add&#124;add_D|60|14|14|0|0|0|0|156|
|A-OG-PG|A-D-PG|primary_replace|60|6|7|4|3|0|4|229|
|A-OG-PG|A-OGD-PG|primary_add&#124;add_D|60|6|7|1|0|0|1|487|

</details>

<a id="direct-photo"></a>

## 同じ写真で説明文と直接生成のどちらから探せるか

**同じ38枚の基本8条件と先行10枚に限る8条件**　exported を existing と additional に分ける。ok と objects、relations、descriptions、empty を比較し、truncated と invalid を確認する。

[snapshot.tsv](../reproduce/inventory/public-stills/direct/snapshot.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#direct-photo)

`python -X utf8 catalog/query.py --example direct-photo`

<details><summary>16行 × 12列を開く</summary>

|condition|exported|existing|additional|ok|objects|relations|descriptions|empty|truncated|invalid|upstream|
|---|---|---|---|---|---|---|---|---|---|---|---|
|R0-G|38|0|38|38|0|0|38|0|0|0|0|
|R0-Q|38|0|38|13|0|0|13|0|25|0|0|
|R1-G|38|10|28|12|12|12|0|0|19|7|0|
|R1-Q|38|10|28|38|0|0|0|38|0|0|0|
|R2-D|38|38|0|38|38|0|0|0|0|0|0|
|R2-cap12|38|38|0|38|38|0|0|0|0|0|0|
|R2-geo|38|38|0|38|38|12|0|0|0|0|0|
|R2-low|38|38|0|38|38|0|0|0|0|0|0|
|R3-G|10|10|0|10|10|9|0|0|0|0|0|
|R3-Q|10|10|0|10|9|7|0|1|0|0|0|
|R4-G|10|10|0|1|1|1|0|0|0|0|9|
|R4-Q|10|10|0|10|9|7|0|1|0|0|0|
|R6-noD-G|10|10|0|1|1|1|0|0|0|0|9|
|R6-noD-Q|10|10|0|1|1|1|0|0|0|0|9|
|R6-withD-G|10|10|0|1|1|1|0|0|0|0|9|
|R6-withD-Q|10|10|0|1|1|1|0|0|0|0|9|

</details>

<a id="all-models"></a>

## 3モデル全7通りで物品と収納先を両方見つけられるか

**実写16枚と7通りの列挙**　同じ行で物品、物品と相手の両方、選択肢への同時提示、直接関係の順に見る。仮注釈132件と所在16問では分母が違う。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/reproduce/cases/location/inventory/RESULTS.md?plain=1#L11-L19) ／ seven-L11 11〜19行 ／ [注意点と関連資料](questions.md#all-models)

`python -X utf8 catalog/query.py --example all-models`

<details><summary>7行 × 6列を開く</summary>

|実写16枚|種類と位置が一致 / 仮注釈132件|質問の物品 / 16|物品と相手 / 16|両方を提示 / 16|位置規則で直接関係が一致 / 16|
|---|---|---|---|---|---|
|D|46|12|7|6|4|
|Q|27|4|1|1|1|
|G|21|4|3|2|2|
|Q＋G|37|6|5|4|4|
|D＋Q|62|13|9|7|5|
|D＋G|48|12|7|6|2|
|D＋Q＋G|63|13|9|7|3|

</details>

<a id="relay"></a>

## Qwen と Gemma のどちらが説明を書き、どちらが辺を選ぶべきか

**40枚で説明側と抽出側を変更**　全景と物体の組ごとに、説明役を固定して抽出役を替えた差を読む。1,102組は同じ画像から作られた候補で、画像数とは別に扱う。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/014/RESULTS_v2.md?plain=1#L5-L18) ／ pipelines-L5 5〜18行 ／ [注意点と関連資料](questions.md#relay)

`python -X utf8 catalog/query.py --example relay`

<details><summary>12行 × 4列を開く</summary>

|方法|両端あり|対象関係回収|出力状態|
|---|---|---|---|
|direct_qwen|34/40|19/40|{"ok": 40}|
|choice_qwen|34/40|19/40|{"ok": 1102}|
|full_qwen_to_qwen|34/40|14/40|{"ok": 38, "missing": 2}|
|pair_qwen_to_qwen|34/40|4/40|{"ok": 1085, "missing": 17}|
|full_qwen_to_gemma|34/40|13/40|{"ok": 38, "missing": 2}|
|pair_qwen_to_gemma|34/40|18/40|{"ok": 1085, "missing": 17}|
|direct_gemma|34/40|9/40|{"ok": 40}|
|choice_gemma|34/40|23/40|{"ok": 1102}|
|full_gemma_to_qwen|34/40|7/40|{"ok": 40}|
|pair_gemma_to_qwen|34/40|11/40|{"ok": 1102}|
|full_gemma_to_gemma|34/40|12/40|{"ok": 40}|
|pair_gemma_to_gemma|34/40|16/40|{"ok": 1102}|

</details>

<a id="open-caption"></a>

## 自由記述で物体数の指定や形式制約は必要か

**同じ切り出しへの二つの指示**　正解枠とQwenの候補を分け、完了数と要求時間を見る。文章の正否は別に審査する。同じ切り出しの使い回しは011と012の画像重複表で確認できる。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/012/RESULTS.md?plain=1#L9-L15) ／ no-count-L9 9〜15行 ／ [注意点と関連資料](questions.md#open-caption)

`python -X utf8 catalog/query.py --example open-caption`

<details><summary>5行 × 3列を開く</summary>

|対応する同一crop|物体数あり（011）|物体数なし（012）|
|---|---|---|
|正解2物体crop：完了|40/40|38/40|
|Qwen候補crop：完了|301/302|290/302|
|全342件：途中終了|1|14|
|正解2物体crop：HTTP要求時間中央値|1.87秒|3.95秒|
|Qwen候補crop：HTTP要求時間中央値|2.05秒|4.25秒|

</details>

<a id="direction"></a>

## 親子や主語・目的語が逆になる原因は何か

**開発40枚での出力順変更**　同じ候補と判定器で主語から書く場合の獲得・喪失と逆方向の変化を併記する。対象が検出されなかった場合を向きの誤りに含めない。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/015/field_order/OBSERVATIONS.md?plain=1#L11-L16) ／ field-L11 11〜16行 ／ [注意点と関連資料](questions.md#direction)

`python -X utf8 catalog/query.py --example direction`

<details><summary>4行 × 6列を開く</summary>

|候補と判定|両端のある画像|正解 /40|獲得・喪失|逆向き /40|出力辺数|
|---|---|---|---|---|---|
|Qwenが列挙し、Qwenが全ペア判定|30|6→16|+10、−0|7→1|203→207|
|Gemmaが列挙し、Gemmaが全ペア判定|22|1→11|+11、−1|10→1|116→114|
|Qwenの同時生成の物体からQwenが全ペア判定|31|7→17|+13、−3|10→4|212→221|
|Gemmaの同時生成の物体からGemmaが全ペア判定|17|5→10|+5、−0|5→0|103→102|

</details>

<a id="diagram-items"></a>

## 8場面の合成図で物品の位置・名前・収納先のどこまで合うか

**8場面を通した16方式の枠と関係**　position は位置、named は位置と名前、raw_pair は物品・親の両枠候補、typed_link は向きと種類まで合う直接の接続。R0 の枠は対象外。

[methods.tsv](../reproduce/inventory/diagrams/methods.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#diagram-items)

`python -X utf8 catalog/query.py --example diagram-items`

<details><summary>16行 × 9列を開く</summary>

|condition|ok|nodes|edges|position|named|raw_pair|raw_reverse|typed_link|
|---|---|---|---|---|---|---|---|---|
|R0-Q|8|0|0|-|-|-|-|-|
|R0-G|8|0|0|-|-|-|-|-|
|R1-Q|5|108|0|6|1|6|0|0|
|R1-G|7|148|113|29|16|3|0|0|
|R2-D|8|17|0|7|0|0|0|0|
|R2-geo|8|17|2|7|0|0|0|0|
|R2-low|8|60|0|33|0|1|0|0|
|R2-cap12|8|17|0|7|0|0|0|0|
|R3-Q|8|14|5|7|0|0|0|0|
|R3-G|7|15|7|7|1|0|0|0|
|R4-Q|5|109|59|13|1|6|4|0|
|R4-G|7|164|151|31|15|4|3|0|
|R6-noD-Q|4|158|103|19|14|11|3|0|
|R6-noD-G|4|159|123|19|13|11|9|0|
|R6-withD-Q|4|137|92|20|14|9|8|0|
|R6-withD-G|4|171|149|23|13|12|8|0|

</details>

<a id="diagram-arrow"></a>

## 箱と中身が両方見つかっても矢印が逆になるか

**両モデルの候補をQwenで確認したときに逆向きの関係がある3物品**　predicate は正解の関係。event は位置に割り当てた候補。possible_parents は正解の親に重なる候補で、raw_reverse は競合を除く前の向き。

[items.tsv.gz](../reproduce/inventory/diagrams/items.tsv.gz) ／ condition=R6-noD-Q、raw_reverse=1 ／ [注意点と関連資料](questions.md#diagram-arrow)

`python -X utf8 catalog/query.py --example diagram-arrow`

<details><summary>3行 × 9列を開く</summary>

|scene|unit|name|parent_name|predicate|event|possible_parents|raw_reverse|stage|
|---|---|---|---|---|---|---|---|---|
|s02|s02_t0.piece0|白いアダプター|収納箱|inside|s02_t0:00000006.n34|［"s02_t0:00000006.n1","s02_t0:00000006.n2"］|1|no_usable_edge|
|s02|s02_t0.piece1|定規|収納箱|inside|s02_t0:00000006.n35|［"s02_t0:00000006.n1","s02_t0:00000006.n2"］|1|no_usable_edge|
|s02|s02_t0.piece6|メモ帳|収納箱|inside|s02_t0:00000006.n40|［"s02_t0:00000006.n1","s02_t0:00000006.n2"］|1|no_usable_edge|

</details>

<a id="graph-base"></a>

## Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか

**単体と検出条件**　invalid と truncated は不成立。empty は有効な出力だが物体がない。R2-Dは関係を作らない。

[structural.tsv](../reproduce/inventory/response-time/structural.tsv) ／ run=all、panel=base ／ [注意点と関連資料](questions.md#graph-base)

`python -X utf8 catalog/query.py --example graph-base`

<details><summary>6行 × 9列を開く</summary>

|condition|images|calls|truncated|invalid|empty|valid|has_nodes|has_edges|
|---|---|---|---|---|---|---|---|---|
|R1-Q|424|424|121|11|252|292|40|7|
|R1-G|424|424|49|253|1|122|121|117|
|R2-D|424|0|0|0|2|424|422|0|
|R2-geo|424|0|0|0|2|424|422|286|
|R2-low|424|0|0|0|0|424|424|0|
|R2-cap12|424|0|0|0|2|424|422|0|

</details>

<a id="graph-full"></a>

## どの段階でDINOの枠を渡すと関係のある画像が増えるか

**併用を含む方式**　前段失敗も分母に入れ、呼び出せた枚数と関係のある枚数を併記。

[structural.tsv](../reproduce/inventory/response-time/structural.tsv) ／ run=all、panel=full ／ [注意点と関連資料](questions.md#graph-full)

`python -X utf8 catalog/query.py --example graph-full`

<details><summary>14行 × 10列を開く</summary>

|condition|images|calls|blocked|no_candidates|truncated|invalid|empty|has_nodes|has_edges|
|---|---|---|---|---|---|---|---|---|---|
|R1-Q|211|211|0|0|58|3|131|19|7|
|R1-G|211|211|0|0|20|111|1|79|75|
|R2-D|211|0|0|0|0|0|2|209|0|
|R2-geo|211|0|0|0|0|0|2|209|125|
|R2-low|211|0|0|0|0|0|0|211|0|
|R2-cap12|211|0|0|0|0|0|2|209|0|
|R3-Q|211|209|0|2|0|0|22|187|171|
|R3-G|211|209|0|2|0|19|2|188|176|
|R4-Q|211|149|61|1|0|0|9|140|128|
|R4-G|211|80|131|0|0|4|0|76|72|
|R6-noD-Q|211|60|150|1|2|0|2|56|52|
|R6-noD-G|211|60|150|1|0|1|0|59|53|
|R6-withD-Q|211|61|150|0|1|0|4|56|53|
|R6-withD-G|211|61|150|0|0|4|0|57|54|

</details>

<a id="graph-shared"></a>

## 同じ検出枠をQwenとGemmaに渡すと、片方だけが関係を出すのは何枚か

**判定する項目**　left_only はQwenのみ、right_only はGemmaのみ、neither はどちらもなし。

[contrasts.tsv](../reproduce/inventory/response-time/contrasts.tsv) ／ run=all、panel=full、left=R3-Q、right=R3-G ／ [注意点と関連資料](questions.md#graph-shared)

`python -X utf8 catalog/query.py --example graph-shared`

<details><summary>3行 × 8列を開く</summary>

|metric|images|both|left_only|right_only|neither|left_total|right_total|
|---|---|---|---|---|---|---|---|
|valid|211|190|19|0|2|209|190|
|has_nodes|211|166|21|22|2|187|188|
|has_edges|211|146|25|30|10|171|176|

</details>

<a id="graph-recheck"></a>

## QwenとGemma両方の候補に検出枠も加えると、どんな変化が起きるか

**判定する項目**　Gemmaで最終判定。right_only は検出枠を加えて初めて出力した枚数、left_only は逆。

[contrasts.tsv](../reproduce/inventory/response-time/contrasts.tsv) ／ run=all、panel=full、left=R6-noD-G、right=R6-withD-G ／ [注意点と関連資料](questions.md#graph-recheck)

`python -X utf8 catalog/query.py --example graph-recheck`

<details><summary>3行 × 8列を開く</summary>

|metric|images|both|left_only|right_only|neither|left_total|right_total|
|---|---|---|---|---|---|---|---|
|valid|211|56|3|1|151|59|57|
|has_nodes|211|56|3|1|151|59|57|
|has_edges|211|48|5|6|152|53|54|

</details>

<a id="input"></a>

## 全景、切り出し、描画枠、数値座標のどれを渡すか

**2候補を渡す際の提示方法**　正解の両端を渡す場合とDINOの上位2件を分け、枠を数値にするか描画するかを比較する。全景と切り出しの差は008で別に調べる。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/006/RESULTS.md?plain=1#L5-L10) ／ overlap-L5 5〜10行 ／ [注意点と関連資料](questions.md#input)

`python -X utf8 catalog/query.py --example input`

<details><summary>4行 × 6列を開く</summary>

|入力候補|BBoxの提示|回収|対象両ノードあり|関係が空|holding / person_on / wearing / object_on|
|---|---|---|---|---|---|
|正解の両端|数値|20/40|40/40|8/40|4 / 2 / 10 / 4|
|正解の両端|枠とIDを描画|21/40|40/40|2/40|5 / 3 / 9 / 4|
|DINO上位2件|数値|9/40|10/40|18/40|0 / 0 / 9 / 0|
|同じDINO上位2件|枠とIDを描画|9/40|10/40|18/40|0 / 0 / 9 / 0|

</details>

<a id="negatives"></a>

## 余計な物体や誤った関係をどこまで測れるか

**指定された不在7組の判定**　不在の組に出力したか、余分な枠が何個かを分け、既知の正例の両端と併記する。未注釈の全枠を誤検出として数えない。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/015/negative_audit/RESULTS.md?plain=1#L27-L38) ／ neg-L27 27〜38行 ／ [注意点と関連資料](questions.md#negatives)

`python -X utf8 catalog/query.py --example negatives`

<details><summary>10行 × 8列を開く</summary>

|条件|選定物体 / 80|両端 / 40|不在へ出力 / 7|不在の枠数|不明の枠数|全枠|空画像数|
|---|---|---|---|---|---|---|---|
|Qwen|73|34|4|5|71|267|0|
|Gemma|59|20|2|2|26|174|0|
|DINO 基準|66|28|3|3|278|417|0|
|DINO 上位6|57|22|3|3|141|240|0|
|DINO 0.40超|57|24|3|3|161|261|0|
|DINO 0.50超|50|18|2|2|79|151|0|
|DINO 0.60超|43|15|0|0|42|96|5|
|DINO 0.70超|36|12|0|0|28|71|9|
|Qwen＋DINO 基準|75|35|6|7|330|550|0|
|Gemma＋DINO 基準|71|32|4|5|298|502|0|

</details>

<a id="dino-words"></a>

## DINO に何語ずつ、どの名前で聞くか

**収納用品56枚での語彙提示**　冠詞を固定して1要求の語数と要求回数を変え、種類と位置、不在への出力、出力枠の集中を並べる。各列の分母を維持する。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/objects_transfer/batches/RESULTS.md?plain=1#L11-L24) ／ batches-d-L11 11〜24行 ／ [注意点と関連資料](questions.md#dino-words)

`python -X utf8 catalog/query.py --example dino-words`

<details><summary>12行 × 9列を開く</summary>

|冠詞|1要求の語数|1枚の要求数|出力枠|種類と位置 /127|全枠 /42枚|不在 /42組|不在の枠数|5種類以上の枠が集中 /56枚|
|---|---|---|---|---|---|---|---|---|
|なし|1、指定語|10|700|68|24|37|54|30|
|なし|1、復号|10|700|68|24|37|54|30|
|なし|2|5|538|63|22|32|44|10|
|なし|5|2|342|42|12|15|19|0|
|なし|10|1|292|38|10|13|16|0|
|なし|10 逆順|1|292|38|10|13|16|0|
|あり|1、指定語|10|659|56|18|40|50|40|
|あり|1、復号|10|659|56|18|40|50|40|
|あり|2|5|470|51|17|34|40|10|
|あり|5|2|208|29|8|12|14|0|
|あり|10|1|131|22|6|9|11|0|
|あり|10 逆順|1|131|22|6|9|11|0|

</details>

<a id="tiles"></a>

## 小物や隠れた物に拡大やタイル分割は効くか

**独立60枚の保存済み検出**　先に全景とタイルで規則と上限をそろえ、両端の一致、組数、不在への出力を見る。失敗後に調整した規則は事後診断として分ける。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/015/replication/TILE_REPLAY.md?plain=1#L7-L15) ／ tile-L7 7〜15行 ／ [注意点と関連資料](questions.md#tiles)

`python -X utf8 catalog/query.py --example tiles`

<details><summary>7行 × 8列を開く</summary>

|検出|規則|上限|有効な写真|両端 IoU 0.5|両端 IoU 0.7|全ペア数|不在への出力|
|---|---|---|---|---|---|---|---|
|全景|元の規則|12|60|57|55|3,062|3/7|
|全景|元の規則|24|60|57|55|3,922|3/7|
|全景＋タイル|元の規則|12|55|52|50|3,630|2/6|
|全景＋タイル|除外・補正とも|12|60|57|55|3,960|3/7|
|全景＋タイル|除外|24|60|58|56|16,366|3/7|
|全景＋タイル|補正|24|60|58|56|16,560|4/7|
|全景＋タイル|除外|なし|60|58|56|54,771|5/7|

</details>

<a id="detect-name"></a>

## 物の位置は合うのに名前で見つからないのはなぜか

**日用品24枚の可視物体120件**　同一条件で位置だけ、一般の種類、商品語までの一致を順に比較する。未対応の予測枠と処理に失敗した写真も残す。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/reproduce/inventory/household-v1/README.md?plain=1#L13-L28) ／ house-L13 13〜28行 ／ [注意点と関連資料](questions.md#detect-name)

`python -X utf8 catalog/query.py --example detect-name`

<details><summary>14行 × 7列を開く</summary>

|条件|失敗した画像 / 24|予測枠|位置一致 / 120|未対応の予測枠|位置と種類 / 120|位置と商品語 / 120|
|---|---|---|---|---|---|---|
|R1-Q|12|17|5|12|2|1|
|R1-G|11|63|53|10|25|6|
|R2-D|0|241|90|151|2|0|
|R2-low|0|354|100|254|1|0|
|R2-cap12|0|238|90|148|2|0|
|R2-geo|0|241|90|151|2|0|
|R3-Q|0|241|90|151|2|0|
|R3-G|0|240|90|150|2|0|
|R4-Q|12|130|53|77|2|1|
|R4-G|11|188|64|124|14|5|
|R6-noD-Q|19|32|25|7|12|2|
|R6-noD-G|18|33|26|7|12|2|
|R6-withD-Q|18|91|33|58|6|1|
|R6-withD-G|18|91|33|58|6|1|

</details>

<a id="fixed-words"></a>

## 名前を出せない物と、位置を見落とした物を分けられるか

**語彙内の268枠を直接生成2条件とDINO 11条件で比較**　R2-Dに比べ位置と名前の両方が一致した枠の増減を named_gain と named_loss で比較。named_per_photo は正例のある写真を等重みで平均。

[strata.tsv](../reproduce/inventory/public-stills/strata.tsv) ／ group=in_vocab ／ [注意点と関連資料](questions.md#fixed-words)

`python -X utf8 catalog/query.py --example fixed-words`

<details><summary>13行 × 9列を開く</summary>

|condition|photos|classes|positive_boxes|position|named|named_gain|named_loss|named_per_photo|
|---|---|---|---|---|---|---|---|---|
|R2-D|27|12|268|85|66|0|0|0.268632|
|R2-geo|27|12|268|85|66|0|0|0.268632|
|R2-low|27|12|268|93|73|7|0|0.302341|
|R2-cap12|27|12|268|62|42|0|24|0.203818|
|R2-single|27|12|268|114|102|43|7|0.549507|
|R2-single-low|27|12|268|132|109|46|3|0.580093|
|R2-single-fixed|27|12|268|114|102|43|7|0.549507|
|R2-single-fixed-low|27|12|268|162|125|60|1|0.613872|
|R2-tile|27|12|268|93|72|13|7|0.277693|
|R2-full-tile|27|12|268|105|79|13|0|0.304175|
|R2-full-tile-low|27|12|268|131|96|30|0|0.338941|
|R1-Q|27|12|268|0|0|0|66|0.000000|
|R1-G|27|12|268|9|4|2|64|0.032407|

</details>

<a id="alias-box"></a>

## 検出枠が増えたとき、別名の枠はどの程度重なるか

**R5-G-D-G-global の机・戸棚・室内の代表6枚**　status を確認し、nodes と different85 を比較。multiple_parents は異なる親のIDが2つ以上付いた子。未完の途中枠は excluded に分ける。

[frames.tsv](../reproduce/inventory/tum-stages/frames.tsv) ／ condition=R5-G-D-G-global ／ [注意点と関連資料](questions.md#alias-box)

`python -X utf8 catalog/query.py --example alias-box`

<details><summary>6行 × 9列を開く</summary>

|image|status|nodes|labels|overlap50|overlap85|different85|multiple_parents|excluded|
|---|---|---|---|---|---|---|---|---|
|freiburg1_desk_00000300|ok|32|6|30|27|27|4|0|
|freiburg1_desk2_00000300|ok|333|29|314|288|288|44|0|
|freiburg2_desk_00001308|ok|539|25|520|491|491|50|0|
|freiburg3_long_office_household_00001240|ok|158|21|141|120|120|14|0|
|freiburg3_cabinet_00000487|ok|30|11|24|20|20|4|0|
|freiburg3_cabinet_validation_00000486|incomplete|0|0|0|0|0|0|14|

</details>

<a id="pool"></a>

## 物品と親箱は同じ質問に提示されていたか

**物品と親を同時に提示できた組**　補助候補数をそろえて並べ方を替える。単体と併用の母数は異なり、同じ写真の物品が複数回含まれる。実際に正しい親を選んだかは別に調べる。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/scope_grid/grouping/RESULTS.md?plain=1#L9-L20) ／ grouping-L9 9〜20行 ／ [注意点と関連資料](questions.md#pool)

`python -X utf8 catalog/query.py --example pool`

<details><summary>10行 × 5列を開く</summary>

|並べ方|補助候補|単体 /21|併用0.20 /8|併用0.30 /8|
|---|---|---|---|---|
|元の上下順|元の数以内|9|0|0|
|固定したランダム順|元の数以内|6|0|0|
|モートン順|元の数以内|10|0|0|
|近くの親と続けて配置|元の数以内|12|2|2|
|検出スコアも反映した親と配置|元の数以内|12|0|1|
|元の上下順|投票で最大3件|10|3|4|
|固定したランダム順|投票で最大3件|11|2|3|
|モートン順|投票で最大3件|10|3|5|
|近くの親と続けて配置|投票で最大3件|12|2|3|
|検出スコアも反映した親と配置|投票で最大3件|12|2|3|

</details>

<a id="budget"></a>

## 関係を全ペアに聞かずに計算を減らせるか

**関係判定に残す組の選択規則**　判定する組の数を減らすと、両端が残る数、正方向の一致、要確認の案内がどう変わるかを見る。同じ記録を使った再集計として読む。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/pruning/storage/RESULTS.md?plain=1#L28-L34) ／ prune-L28 28〜34行 ／ [注意点と関連資料](questions.md#budget)

`python -X utf8 catalog/query.py --example budget`

<details><summary>5行 × 7列を開く</summary>

|選ぶ組|組数|両端を残した関係 /19|正方向の一致 /47|複数の親が出た物体|指定区間一致 /16|案内の要確認|
|---|---|---|---|---|---|---|
|全組|2,968|19|18|121|2|2|
|近傍3|616|7|6|30|1|1|
|親3|424|15|15|18|2|1|
|親3＋左右|629|17|16|36|3|1|
|親3＋左右＋近傍3|950|18|17|66|2|1|

</details>

<a id="limit-transfer"></a>

## 自己関係16件を待つ判定は、後続のコマでも物体を残せるか

**区分**　initial は比較条件を決めたコマ、gap は比較から分離、later は後半。self16 の検知と誤警報を読む。

[alerts.tsv](../reproduce/inventory/generation-stops/through-3/alerts.tsv) ／ sample=all、rule=self16 ／ [注意点と関連資料](questions.md#limit-transfer)

`python -X utf8 catalog/query.py --example limit-transfer`

<details><summary>3行 × 10列を開く</summary>

|group|n|cut|detected|missed|ok|ok_flagged|nodes_lost|edges_lost|median_chars_after_pct|
|---|---|---|---|---|---|---|---|---|---|
|initial|329|318|316|2|11|0|0|0|87.947|
|gap|21|19|19|0|2|0|0|0|87.947|
|later|181|174|174|0|7|0|0|0|87.947|

</details>

<a id="limit-objects"></a>

## 物体IDがすべて異なっていても、同じ物体を書き続けていないか

**終了状態**　duplicate はIDを除く全項目が完全一致した物体のある応答数。complete、boxes、distinct は完成行数、座標の異なる数、5項目の異なる行数。

[node-summary.tsv](../reproduce/inventory/generation-stops/through-4/node-summary.tsv) ／ group=tum-all ／ [注意点と関連資料](questions.md#limit-objects)

`python -X utf8 catalog/query.py --example limit-objects`

<details><summary>3行 × 10列を開く</summary>

|outcome|calls|with_nodes|duplicate|different_ids|complete|boxes|distinct|repeated|max_run|
|---|---|---|---|---|---|---|---|---|---|
|ok|118|14|11|11|145|82|98|47|9|
|truncated|781|1|1|1|75|11|11|64|65|
|invalid|0|0|0|0|0|0|0|0|-|

</details>

<a id="tum-q-new"></a>

## 机や戸棚の代表画像では出た物体が、同じ映像の別の時点でも記録されるか

**先行の代表画像を除いたTUM実写1179枚**　R0-Q は説明文で descriptions が完了数。R1-Q はグラフで with_nodes が物体のある件数。empty は有効だが空、truncated は上限到達。

[summary.tsv](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv) ／ sample=new ／ [注意点と関連資料](questions.md#tum-q-new)

`python -X utf8 catalog/query.py --example tum-q-new`

<details><summary>2行 × 10列を開く</summary>

|condition|calls|files|descriptions|truncated|invalid|empty|with_nodes|edges|seconds|
|---|---|---|---|---|---|---|---|---|---|
|R0-Q|1179|1179|432|747|0|0|0|0|43031.465896|
|R1-Q|1179|1179|0|789|0|186|204|0|45937.661424|

</details>

<a id="tum-q-body"></a>

## 入力画像の画素が違うのに同じグラフ本文を返すことがあるか

**TUMの各収録で最多の同じグラフ本文を返した組**　frames は該当する枚数、sources は異なるPNG数、rgb は異なる復号画素数。texts は生成本文の種類。node_frames はQwenが物体を残したコマ数。

[alignment.tsv](../reproduce/inventory/direct-replies/tum/Q/through-6/alignment.tsv) ／ sample=most_repeated ／ [注意点と関連資料](questions.md#tum-q-body)

`python -X utf8 catalog/query.py --example tum-q-body`

<details><summary>6行 × 8列を開く</summary>

|clip|frames|sources|rgb|texts|dino_frames|node_frames|dino|
|---|---|---|---|---|---|---|---|
|freiburg1_desk|82|82|82|1|82|0|872|
|freiburg1_desk2|85|85|85|1|85|0|864|
|freiburg2_desk|336|336|336|1|336|0|4313|
|freiburg3_long_office_household|232|232|232|1|232|0|3697|
|freiburg3_cabinet|52|52|52|1|52|0|420|
|freiburg3_cabinet_validation|30|30|30|1|30|0|239|

</details>

<a id="tum-q-align"></a>

## 同じコマのDINOとQwenで、同じ位置の枠に同じ名前を付けるか

**DINO標準とQwen単体で対応した枠の組**　dino_frames、node_frames は各方式の非空コマ数。common_frames は対応した枠を含むコマ数。dino、nodes、matched、named は枠と対応の延べ件数。

[alignment.tsv](../reproduce/inventory/direct-replies/tum/Q/through-6/alignment.tsv) ／ sample=all ／ [注意点と関連資料](questions.md#tum-q-align)

`python -X utf8 catalog/query.py --example tum-q-align`

<details><summary>6行 × 9列を開く</summary>

|clip|frames|dino_frames|node_frames|common_frames|dino|nodes|matched|named|
|---|---|---|---|---|---|---|---|---|
|freiburg1_desk|89|89|1|1|947|10|6|2|
|freiburg1_desk2|94|94|4|4|963|37|8|1|
|freiburg2_desk|348|348|7|6|4415|70|16|11|
|freiburg3_long_office_household|368|368|2|2|5676|28|10|7|
|freiburg3_cabinet|156|156|97|97|1208|99|99|0|
|freiburg3_cabinet_validation|130|130|96|96|947|118|102|1|

</details>

<a id="tum-q-alert"></a>

## 実写の連続画像で反復警報を使うと、どの出力を早く止め過ぎるか

**TUMの直接生成に対する警報の内訳**　standard は既存の反復検知、eight は先頭の自己関係8件、either は早い方。detected が検知、graph_flagged が物体を残すグラフに対する誤警報。

[prefix.tsv](../reproduce/inventory/direct-replies/tum/Q/through-6/prefix.tsv) ／ sample=closed ／ [注意点と関連資料](questions.md#tum-q-alert)

`python -X utf8 catalog/query.py --example tum-q-alert`

<details><summary>4行 × 11列を開く</summary>

|condition|rule|calls|truncated|detected|missed|valid|valid_flagged|graph_flagged|invalid|invalid_flagged|
|---|---|---|---|---|---|---|---|---|---|---|
|R0-Q|standard|1185|750|750|0|435|1|0|0|0|
|R1-Q|standard|1185|792|791|1|393|0|0|0|0|
|R1-Q|eight|1185|792|763|29|393|14|14|0|0|
|R1-Q|either|1185|792|791|1|393|14|14|0|0|

</details>

<a id="tum-q-names"></a>

## DINOとQwenの名称が合わないのは、候補の選び方や照会語の影響か

**DINOの候補を調べる枠のIoU下限**　in_vocab は照会語に含まれる数、multiple は位置の条件を満たす候補に複数の名称がある数、any_name は少なくとも1つ名称が一致した数。assigned はIoU下限0.50固定。

[names.tsv](../reproduce/inventory/direct-replies/tum/Q/through-6/names.tsv) ／ clip=all、sample=all ／ [注意点と関連資料](questions.md#tum-q-names)

`python -X utf8 catalog/query.py --example tum-q-names`

<details><summary>2行 × 9列を開く</summary>

|threshold|nodes|in_vocab|out_of_vocab|assigned_at_50|assigned_name_at_50|positions|multiple|any_name|
|---|---|---|---|---|---|---|---|---|
|0.5|362|156|206|241|22|275|215|32|
|0.9|362|156|206|241|22|215|199|12|

</details>

<a id="tum-q-end"></a>

## Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か

**全体・追加・予備の3区分**　graph_cut は打ち切り、at_output は出力上限、at_context は文脈枠、at_both は両方の制限に到達した数。n96 は最後の37関係が同じ自己関係。spare は打ち切り時の残り枠。

[overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#tum-q-end)

`python -X utf8 catalog/query.py --example tum-q-end`

<details><summary>3行 × 14列を開く</summary>

|sample|frames|graph_cut|at_output|at_context|at_both|n96|empty|nodes|edges|generated_min|generated_max|spare_min|spare_max|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|all|1185|792|792|0|0|791|186|207|0|4096|4096|3658|3658|
|new|1179|789|789|0|0|788|186|204|0|4096|4096|3658|3658|
|pilot|6|3|3|0|0|3|0|3|0|4096|4096|3658|3658|

</details>

<a id="tum-q-rules"></a>

## 冒頭で同じ形の自己関係が何件続いたら、物体を失わずに反復を検知できたか

**同一のグラフ生成本文で調べた5通りの反復検知**　standard は既存の規則、self は冒頭の連番の自己関係数。detected が検知、missed が見逃し、nodes_lost が失う物体ありコマ数。

[overall-alerts.tsv](../reproduce/inventory/generation-stops/through-6/overall-alerts.tsv) ／ sample=all ／ [注意点と関連資料](questions.md#tum-q-rules)

`python -X utf8 catalog/query.py --example tum-q-rules`

<details><summary>5行 × 10列を開く</summary>

|rule|n|cut|detected|missed|ok|ok_flagged|nodes_lost|edges_lost|median_chars_after_pct|
|---|---|---|---|---|---|---|---|---|---|
|standard|1185|792|791|1|393|0|0|0|22.182|
|self8|1185|792|763|29|393|14|14|0|93.978|
|self16|1185|792|763|29|393|0|0|0|87.947|
|self32|1185|792|763|29|393|0|0|0|75.853|
|self64|1185|792|763|29|393|0|0|0|51.663|

</details>

<a id="direct-shared"></a>

## 違う画像を見せても同じグラフが返るのは、どのような応答か

**755枚で同じ本文が別画像でも出た回数**　files は画像ファイル数、bodies は生成本文の種類数。shared は同じ本文の別画像がある枚数。shared_graph はそのうち物体あり、largest は同じ本文が出た最大枚数。

[summary.tsv](../reproduce/inventory/direct-replies/summary.tsv) ／ sample=first ／ [注意点と関連資料](questions.md#direct-shared)

`python -X utf8 catalog/query.py --example direct-shared`

<details><summary>4行 × 8列を開く</summary>

|condition|files|bodies|largest|shared|shared_truncated|shared_empty|shared_graph|
|---|---|---|---|---|---|---|---|
|R0-Q|755|707|6|82|10|0|0|
|R0-G|755|732|5|42|0|0|0|
|R1-Q|755|285|147|514|145|296|71|
|R1-G|755|717|22|56|16|22|4|

</details>

<a id="direct-pair"></a>

## 説明文は返ってもグラフに物体を残せない画像は、同じ755枚で何枚あるか

**同じ入力で物体あり・説明文完了の組を数える**　a、b は比較する条件。both は両方あり、only_a と only_b は片方、neither は両方なし。both_truncated は両方が上限に達した枚数。

[pairs.tsv](../reproduce/inventory/direct-replies/pairs.tsv) ／ sample=first ／ [注意点と関連資料](questions.md#direct-pair)

`python -X utf8 catalog/query.py --example direct-pair`

<details><summary>4行 × 8列を開く</summary>

|a|b|n|both|only_a|only_b|neither|both_truncated|
|---|---|---|---|---|---|---|---|
|R0-Q|R0-G|755|590|1|164|0|0|
|R1-Q|R1-G|755|173|55|193|334|10|
|R0-Q|R1-Q|755|214|377|14|150|44|
|R0-G|R1-G|755|365|389|1|0|0|

</details>

<a id="direct-repeat"></a>

## まったく同じ画像と要求を再送したら、応答も再現されるか

**Gemmaのグラフを再生成した同じ画像17枚**　prior_run と prior_unit は先行資料の画像。same_payload は送信内容、same_body は生成本文の一致。before と after は解釈後の出力状態。

[repeat.tsv](../reproduce/inventory/direct-replies/repeat.tsv) ／ condition=R1-G ／ [注意点と関連資料](questions.md#direct-repeat)

`python -X utf8 catalog/query.py --example direct-repeat`

<details><summary>17行 × 9列を開く</summary>

|group|prior_run|prior_unit|run|unit|same_payload|same_body|before|after|
|---|---|---|---|---|---|---|---|---|
|box|box-anchor-v1|ego_7115c084e3af_00000000|box-k2-v1|ego_7115c084e3af_00000000|1|1|invalid|invalid|
|box|box-anchor-v1|ego_7115c084e3af_00000120|box-k2-v1|ego_7115c084e3af_00000120|1|1|invalid|invalid|
|box|box-anchor-v1|ego_7115c084e3af_00000254|box-k2-v1|ego_7115c084e3af_00000254|1|1|invalid|invalid|
|box|box-anchor-v1|ego_7115c084e3af_00000336|box-k2-v1|ego_7115c084e3af_00000336|1|1|edges|edges|
|box|ego-pilot-v1|ego_7115c084e3af_00000362|box-k2-v1|ego_7115c084e3af_00000362|1|1|edges|edges|
|box|box-anchor-v1|ego_7115c084e3af_00000390|box-k2-v1|ego_7115c084e3af_00000390|1|1|invalid|invalid|
|box|box-anchor-v1|ego_7115c084e3af_00000449|box-k2-v1|ego_7115c084e3af_00000449|1|1|edges|edges|
|box|box-anchor-v1|ego_7115c084e3af_00000504|box-k2-v1|ego_7115c084e3af_00000504|1|1|invalid|invalid|
|box|box-anchor-v1|ego_7115c084e3af_00000569|box-k2-v1|ego_7115c084e3af_00000569|1|1|invalid|invalid|
|diagram|synthetic-pilot-v1|s01_t0_00000006|synthetic-all-v1|s01_t0_00000006|1|1|edges|edges|
|diagram|synthetic-pilot-v1|s02_t0_00000006|synthetic-all-v1|s02_t0_00000006|1|1|edges|edges|
|diagram|synthetic-pilot-v1|s03_t0_00000006|synthetic-all-v1|s03_t0_00000006|1|1|edges|edges|
|diagram|synthetic-pilot-v1|s04_t0_00000006|synthetic-all-v1|s04_t0_00000006|1|1|edges|edges|
|diagram|synthetic-pilot-v1|s05_t0_00000006|synthetic-all-v1|s05_t0_00000006|1|1|edges|edges|
|diagram|synthetic-pilot-v1|s06_t0_00000006|synthetic-all-v1|s06_t0_00000006|1|1|edges|edges|
|diagram|synthetic-pilot-v1|s07_t0_00000006|synthetic-all-v1|s07_t0_00000006|1|1|invalid|invalid|
|diagram|synthetic-pilot-v1|s08_t0_00000006|synthetic-all-v1|s08_t0_00000006|1|1|edges|edges|

</details>

<a id="direct-signal"></a>

## 自分自身への関係を8回出した時点で止めると、有効な物体も失うか

**直接生成755枚での上限到達の検知と誤警報**　standard は既存の反復検知、eight は先頭8件の自己関係、either はどちらかが先に出た時。valid_flagged は有効な応答への警報、graph_flagged はそのうち物体を含む件数。

[prefix.tsv](../reproduce/inventory/direct-replies/prefix.tsv) ／ sample=first ／ [注意点と関連資料](questions.md#direct-signal)

`python -X utf8 catalog/query.py --example direct-signal`

<details><summary>8行 × 11列を開く</summary>

|condition|rule|calls|truncated|detected|missed|valid|valid_flagged|graph_flagged|invalid|invalid_flagged|
|---|---|---|---|---|---|---|---|---|---|---|
|R0-Q|standard|755|164|163|1|591|15|0|0|0|
|R0-G|standard|755|1|1|0|754|16|0|0|0|
|R1-Q|standard|755|196|139|57|526|0|0|33|0|
|R1-Q|eight|755|196|19|177|526|2|2|33|0|
|R1-Q|either|755|196|144|52|526|2|2|33|0|
|R1-G|standard|755|60|16|44|389|0|0|306|0|
|R1-G|eight|755|60|0|60|389|0|0|306|0|
|R1-G|either|755|60|16|44|389|0|0|306|0|

</details>

<a id="cap-gemma"></a>

## 512で切れたGemmaの日用品判定は、何トークンで回答を終えられたか

**Gemmaの打ち切り47件とその内訳**　n は対象数、repeat_cut は同じ上限のまま再送して再び切れた件数。le768 などは上限1,536で得た回答が所定の長さ以下だった件数。matched は正解位置のあるもの。

[summary016.tsv](../reproduce/inventory/generation-stops/extensions/summary016.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#cap-gemma)

`python -X utf8 catalog/query.py --example cap-gemma`

<details><summary>3行 × 13列を開く</summary>

|sample|n|repeat_cut|empty|min|median|max|le768|le1024|matched|correct|wrong|held_matched|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|all|47|8|45|513|666|1355|38|46|10|3|4|3|
|pilot24|8|8|8|582|633.5|799|7|8|3|2|1|0|
|remaining276|39|0|37|513|676|1355|31|38|7|1|3|3|

</details>

<a id="cap-qwen"></a>

## 上限を延ばしても、Qwenが同じ文を繰り返した実例はあるか

**上限を変えたQwenの全景説明2組**　tokens1 と tokens2 は出力長、spare1 と spare2 は文脈の残り、prefix は短い回答の全文が長い回答の先頭に一致、sentence は同一文の出現回数。

[pairs014.tsv](../reproduce/inventory/generation-stops/extensions/pairs014.tsv) ／ model=qwen、mode=description、first=output ／ [注意点と関連資料](questions.md#cap-qwen)

`python -X utf8 catalog/query.py --example cap-qwen`

<details><summary>2行 × 9列を開く</summary>

|image|prompt|tokens1|tokens2|spare1|spare2|prefix|sentence1|sentence2|
|---|---|---|---|---|---|---|---|---|
|90933aea042430bd|680|1536|4096|1880|3416|1|29|93|
|f592b26ed34432ed|1064|1536|4096|1496|3032|1|36|107|

</details>

<a id="prior-stop-limits"></a>

## QwenとGemmaの出力上限に達したら、全部がループなのか

**異なる755枚に対する各4条件の初回**　output_cap と context_cap は停止理由。marked と unmarked は打ち切りを反復の有無で分けた内訳で、ok_marked は通常終了で検査に合格した応答のうち反復のある数。

[summary.tsv](../reproduce/inventory/generation-stops/direct/summary.tsv) ／ scope=first ／ [注意点と関連資料](questions.md#prior-stop-limits)

`python -X utf8 catalog/query.py --example prior-stop-limits`

<details><summary>4行 × 12列を開く</summary>

|condition|n|cut|output_cap|context_cap|both_cap|marked|unmarked|ok|ok_marked|invalid|invalid_marked|
|---|---|---|---|---|---|---|---|---|---|---|---|
|R0-Q|755|164|164|0|0|163|1|591|19|0|0|
|R0-G|755|1|1|0|0|1|0|754|108|0|0|
|R1-Q|755|196|196|0|0|153|43|526|0|33|0|
|R1-G|755|60|60|0|0|17|43|389|1|306|0|

</details>

<a id="prior-stop-numeric"></a>

## 同じ語句を繰り返さず、数字だけを増やし続けた出力はあるか

**初回に打ち切られ、同じ語句や関係の反復が見つからない3群**　counter は32個以上の連番、translated8 は同じ変位で8枠以上、translated8_outside はさらに範囲外の枠がある応答の数。

[patterns.tsv](../reproduce/inventory/generation-stops/direct/patterns.tsv) ／ outcome=truncated、marked=0 ／ [注意点と関連資料](questions.md#prior-stop-numeric)

`python -X utf8 catalog/query.py --example prior-stop-numeric`

<details><summary>3行 × 8列を開く</summary>

|condition|n|translated8|translated8_outside|counter|prefix_blocked|outside|blank|
|---|---|---|---|---|---|---|---|
|R0-Q|1|0|0|1|0|0|0|
|R1-G|43|1|0|1|12|0|12|
|R1-Q|43|7|7|0|10|10|0|

</details>

<a id="prior-stop-prefix"></a>

## 打ち切られたグラフに続きを書き足しても不合格になるものは何件か

**初回の打ち切り421応答をモデル・説明かグラフか・反復の兆候で分けた7群**　R1の行を使う。prefix_blocked は物体の完成分だけで不合格の件数。outside と blank などは同時に起こり得るので足さない。

[patterns.tsv](../reproduce/inventory/generation-stops/direct/patterns.tsv) ／ outcome=truncated ／ [注意点と関連資料](questions.md#prior-stop-prefix)

`python -X utf8 catalog/query.py --example prior-stop-prefix`

<details><summary>7行 × 10列を開く</summary>

|condition|marked|n|prefix_blocked|outside|degenerate|blank|duplicate_or_bad|self_edges|repeated_nodes|
|---|---|---|---|---|---|---|---|---|---|
|R0-G|1|1|0|0|0|0|0|0|0|
|R0-Q|0|1|0|0|0|0|0|0|0|
|R0-Q|1|163|0|0|0|0|0|0|0|
|R1-G|0|43|12|0|0|12|0|1|3|
|R1-G|1|17|0|0|0|0|0|0|0|
|R1-Q|0|43|10|10|0|0|0|5|31|
|R1-Q|1|153|3|0|2|1|1|140|14|

</details>

<a id="after-cut-r3"></a>

## 直接生成が打ち切られた画像をDINOの候補で再判定すると、物体を記録できるか

**初回755枚のうち直接生成で上限に達した画像**　frames は直接生成での打ち切り総数。compared はR3との比較に使える枚数、calls は実際に候補を送った枚数、with_nodes は1つ以上の物体が残った枚数。

[summary.tsv](../reproduce/inventory/generation-stops/after-dino/summary.tsv) ／ scope=first、direct=truncated ／ [注意点と関連資料](questions.md#after-cut-r3)

`python -X utf8 catalog/query.py --example after-cut-r3`

<details><summary>2行 × 11列を開く</summary>

|model|frames|absent|compared|no_candidates|calls|r3_cut|r3_invalid|empty|with_nodes|with_edges|
|---|---|---|---|---|---|---|---|---|---|---|
|G|60|29|31|5|26|0|3|0|23|18|
|Q|196|63|133|19|114|0|0|24|90|81|

</details>

<a id="after-cut-item"></a>

## DINOで候補を出して回答を得ても、探す品物の位置や名前は合うか

**合成図288枚中、モデルごとに直接生成が打ち切られたコマ**　with_nodes はR3で物体が残ったコマ数、frames_hit は正解の物品と位置が合ったコマ数。item_frames は見える物品の延べ数で、r3_hit と r3_named をその内数として読む。

[diagram.tsv](../reproduce/inventory/generation-stops/after-dino/diagram.tsv) ／ direct=truncated ／ [注意点と関連資料](questions.md#after-cut-item)

`python -X utf8 catalog/query.py --example after-cut-item`

<details><summary>2行 × 11列を開く</summary>

|model|frames|with_nodes|visible_frames|visible_with_nodes|frames_hit|item_frames|dino_hit|r3_hit|r3_named|correct_parent_relation|
|---|---|---|---|---|---|---|---|---|---|---|
|G|11|6|9|4|0|202|0|0|0|0|
|Q|41|18|41|18|2|1042|11|4|0|0|

</details>

<a id="after-cut-low"></a>

## 直接生成が途中で止まった合成図では、DINOの検出しきい値を下げると何が変わるか

**直接生成が途中で止まった合成図の同一物品**　dino_hit と low_hit は0.30と0.20で位置が合った延べ数、low_gain と low_loss は増減。boxes と low_boxes は収納先も含む全候補数。

[diagram.tsv](../reproduce/inventory/generation-stops/after-dino/diagram.tsv) ／ direct=truncated ／ [注意点と関連資料](questions.md#after-cut-low)

`python -X utf8 catalog/query.py --example after-cut-low`

<details><summary>2行 × 9列を開く</summary>

|model|frames|item_frames|dino_hit|low_hit|low_gain|low_loss|boxes|low_boxes|
|---|---|---|---|---|---|---|---|---|
|G|11|202|0|16|16|0|18|56|
|Q|41|1042|11|156|145|0|48|267|

</details>

<a id="fixed-cap-qwen"></a>

## Qwenの生成上限を延ばさず反復を抑えると、同じ写真で最後まで書けるか

**実写6枚のQwen直接グラフを基準とした4条件**　originally_cut の内訳を still_cut、now_invalid、now_empty、now_nodes_only、now_edges で比較する。dino は別方式のR3。

[summary.tsv](../reproduce/inventory/generation-stops/penalty/summary.tsv) ／ sample=tum、condition=R1-Q ／ [注意点と関連資料](questions.md#fixed-cap-qwen)

`python -X utf8 catalog/query.py --example fixed-cap-qwen`

<details><summary>4行 × 9列を開く</summary>

|variant|n|cut|originally_cut|still_cut|now_invalid|now_empty|now_nodes_only|now_edges|
|---|---|---|---|---|---|---|---|---|
|base|6|3|3|3|0|0|0|0|
|brief|6|3|3|3|0|0|0|0|
|dino|6|0|3|0|0|0|0|3|
|penalty|6|0|3|0|0|2|1|0|

</details>

<a id="fixed-cap-gemma"></a>

## 同じ反復抑制をGemmaにも適用すると、使えるグラフは増えたか

**実写6枚のGemma直接グラフを基準とした4条件**　cut は長さによる打ち切り、invalid は形式不合格。has_nodes と has_edges が枚数、nodes と edges が採用した要素の合計。

[summary.tsv](../reproduce/inventory/generation-stops/penalty/summary.tsv) ／ sample=tum、condition=R1-G ／ [注意点と関連資料](questions.md#fixed-cap-gemma)

`python -X utf8 catalog/query.py --example fixed-cap-gemma`

<details><summary>4行 × 9列を開く</summary>

|variant|n|cut|invalid|empty|has_nodes|has_edges|nodes|edges|
|---|---|---|---|---|---|---|---|---|
|base|6|0|2|0|4|4|18|15|
|brief|6|0|1|0|5|5|21|16|
|dino|6|0|0|0|6|5|57|41|
|penalty|6|0|5|0|1|1|2|1|

</details>

<a id="fixed-cap-transfer"></a>

## 同じ画像で反復抑制を変えた15枚をまとめると、上限に達したグラフに関係を残せたか

**15枚のQwen直接グラフと同じ写真の応答**　still_cut は再び上限に達した件数。反復抑制は penalty、簡潔さの指示は brief、別方式の候補再判定は dino。

[summary.tsv](../reproduce/inventory/generation-stops/penalty/summary.tsv) ／ sample=all、condition=R1-Q ／ [注意点と関連資料](questions.md#fixed-cap-transfer)

`python -X utf8 catalog/query.py --example fixed-cap-transfer`

<details><summary>4行 × 9列を開く</summary>

|variant|n|originally_cut|still_cut|now_invalid|now_empty|now_nodes_only|now_edges|total_tokens|
|---|---|---|---|---|---|---|---|---|
|base|15|8|8|0|0|0|0|34092|
|brief|15|8|4|2|2|0|0|20158|
|dino|15|8|0|0|0|0|8|10209|
|penalty|15|8|0|3|2|3|0|3700|

</details>

<a id="tum-recheck-pilot"></a>

## 予備実験でDINOを使った再判定に実際に送れたコマはいくつか

**実写TUMの予備実験6枚で比較した4組**　frames は全コマ、joint は両方で実際に送れた枚数。left_edges と right_edges は関係の残ったコマ数、joint_ から始まる列は両方式で送信したコマの集計。

[paired.tsv](../reproduce/inventory/direct-replies/tum/rechecks/pilot/paired.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#tum-recheck-pilot)

`python -X utf8 catalog/query.py --example tum-recheck-pilot`

<details><summary>4行 × 11列を開く</summary>

|left|right|frames|joint|same_payload|left_nodes|right_nodes|left_edges|right_edges|joint_left_edges|joint_right_edges|
|---|---|---|---|---|---|---|---|---|---|---|
|R3-G|R4-G|6|4|0|6|4|5|4|4|4|
|R3-Q|R4-Q|6|3|0|6|3|6|2|3|2|
|R6-noD-G|R6-withD-G|6|2|0|2|2|2|2|2|2|
|R6-noD-Q|R6-withD-Q|6|2|0|2|2|2|2|2|2|

</details>

<a id="tum-verified-qwen-cut"></a>

## Qwenの直接生成が止まったコマで、DINO併用後に関係は残るか

**Qwenの直接生成が打ち切られた792枚、4方式**　frames は直接生成で打ち切られた枚数。upstream_failed は前段失敗で未送信、calls は送信枚数。with_nodes と with_edges は受理された物体と関係があるコマ数。

[changes.tsv](../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/changes.tsv) ／ first=truncated ／ [注意点と関連資料](questions.md#tum-verified-qwen-cut)

`python -X utf8 catalog/query.py --example tum-verified-qwen-cut`

<details><summary>4行 × 10列を開く</summary>

|condition|frames|upstream_failed|no_candidates|calls|cut|invalid|empty|with_nodes|with_edges|
|---|---|---|---|---|---|---|---|---|---|
|R3-Q|792|0|0|792|4|0|8|780|716|
|R4-Q|792|792|0|0|0|0|0|0|0|
|R6-noD-Q|792|792|0|0|0|0|0|0|0|
|R6-withD-Q|792|792|0|0|0|0|0|0|0|

</details>

<a id="tum-verified-qwen-limits"></a>

## Qwenの再判定でも出力上限と文脈枠のどちらかに達するか

**Qwenの再判定1,185枚、4方式**　cut は打ち切り、output は出力上限のみ、context は文脈枠のみ、both は両方。repeated_edge_end は同じ関係が末尾に8件以上続いた打ち切り、periodic_end は文字の反復。

[changes.tsv](../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/changes.tsv) ／ first=all ／ [注意点と関連資料](questions.md#tum-verified-qwen-limits)

`python -X utf8 catalog/query.py --example tum-verified-qwen-limits`

<details><summary>4行 × 12列を開く</summary>

|condition|frames|calls|cut|output|context|both|repeated_edge_end|periodic_end|no_signal|seconds|cut_seconds|
|---|---|---|---|---|---|---|---|---|---|---|---|
|R3-Q|1185|1185|4|4|0|0|2|4|0|13839.889908|241.583407|
|R4-Q|1185|393|0|0|0|0|0|0|0|3511.970928|0.0|
|R6-noD-Q|1185|145|0|0|0|0|0|0|0|897.842018|0.0|
|R6-withD-Q|1185|145|0|0|0|0|0|0|0|2382.889513|0.0|

</details>

<a id="tum-verified-qwen-delta"></a>

## 直接生成からQwenで再判定したとき、関係が出るようになった枚数と出なくなった枚数は

**Qwenの直接グラフとの比較1,185枚、4方式**　edges_new は再判定だけで関係を採用した枚数。edges_lost は直接生成だけで採用した枚数。そのうち未送信の件数は edges_lost_unsent。

[changes.tsv](../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/changes.tsv) ／ first=all ／ [注意点と関連資料](questions.md#tum-verified-qwen-delta)

`python -X utf8 catalog/query.py --example tum-verified-qwen-delta`

<details><summary>4行 × 10列を開く</summary>

|condition|frames|edges_both|edges_new|edges_lost|edges_lost_unsent|edges_neither|nodes_both|nodes_new|nodes_lost|
|---|---|---|---|---|---|---|---|---|---|
|R3-Q|1185|0|977|0|0|208|152|931|55|
|R4-Q|1185|0|226|0|0|959|147|151|60|
|R6-noD-Q|1185|0|131|0|0|1054|68|77|139|
|R6-withD-Q|1185|0|120|0|0|1065|63|76|144|

</details>

<a id="tum-verified-qwen-joint"></a>

## Qwenで両方式とも実行できたコマだけを比較するとどうなるか

**Qwenの再判定2組**　joint は両方で実送信したコマ。same_payload は両者の要求が同じ枚数、same_payload_same_body はそのうち応答本文も同じ枚数。joint_left_edges と joint_right_edges は共通コマで関係が残った枚数。

[paired.tsv](../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/paired.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#tum-verified-qwen-joint)

`python -X utf8 catalog/query.py --example tum-verified-qwen-joint`

<details><summary>2行 × 10列を開く</summary>

|left|right|frames|joint|same_payload|same_payload_same_body|left_edges|right_edges|joint_left_edges|joint_right_edges|
|---|---|---|---|---|---|---|---|---|---|
|R3-Q|R4-Q|1185|393|186|186|977|226|261|226|
|R6-noD-Q|R6-withD-Q|1185|145|0|0|131|120|131|120|

</details>

<a id="tum-verified-qwen-cycles"></a>

## Qwenの再判定で複数の関係を順に繰り返す例はどれだけあるか

**Qwenの再判定4方式と終了状態3種**　single8 は1関係の8連続、any8 は組での8周も含む件数。extra8 は後者で増えた件数。ok は形式検査を通ったもの。

[edge-cycles.tsv](../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/edge-cycles.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#tum-verified-qwen-cycles)

`python -X utf8 catalog/query.py --example tum-verified-qwen-cycles`

<details><summary>12行 × 10列を開く</summary>

|condition|outcome|calls|last_single8|single8|any3|any8|extra8|earlier8|longest_width8|
|---|---|---|---|---|---|---|---|---|---|
|R3-Q|ok|1181|0|0|1|0|0|0|0|
|R3-Q|invalid|0|0|0|0|0|0|0|0|
|R3-Q|truncated|4|2|2|4|4|2|4|9|
|R4-Q|ok|393|0|0|0|0|0|0|0|
|R4-Q|invalid|0|0|0|0|0|0|0|0|
|R4-Q|truncated|0|0|0|0|0|0|0|0|
|R6-noD-Q|ok|145|0|0|0|0|0|0|0|
|R6-noD-Q|invalid|0|0|0|0|0|0|0|0|
|R6-noD-Q|truncated|0|0|0|0|0|0|0|0|
|R6-withD-Q|ok|145|0|0|0|0|0|0|0|
|R6-withD-Q|invalid|0|0|0|0|0|0|0|0|
|R6-withD-Q|truncated|0|0|0|0|0|0|0|0|

</details>

<a id="tum-verified-gemma-cut"></a>

## Gemmaの直接生成が止まったコマで、DINO併用後に関係は残るか

**Gemmaの直接生成が打ち切られた89枚、4方式**　frames は直接生成で打ち切られた枚数。upstream_failed は前段失敗で未送信、calls は送信枚数。with_nodes と with_edges は受理された物体と関係があるコマ数。

[changes.tsv](../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/changes.tsv) ／ first=truncated ／ [注意点と関連資料](questions.md#tum-verified-gemma-cut)

`python -X utf8 catalog/query.py --example tum-verified-gemma-cut`

<details><summary>4行 × 10列を開く</summary>

|condition|frames|upstream_failed|no_candidates|calls|cut|invalid|empty|with_nodes|with_edges|
|---|---|---|---|---|---|---|---|---|---|
|R3-G|89|0|0|89|0|1|0|88|87|
|R4-G|89|89|0|0|0|0|0|0|0|
|R6-noD-G|89|89|0|0|0|0|0|0|0|
|R6-withD-G|89|89|0|0|0|0|0|0|0|

</details>

<a id="tum-verified-gemma-limits"></a>

## Gemmaの再判定でも出力上限と文脈枠のどちらかに達するか

**Gemmaの再判定1,185枚、4方式**　cut は打ち切り、output は出力上限のみ、context は文脈枠のみ、both は両方。repeated_edge_end は同じ関係が末尾に8件以上続いた打ち切り、periodic_end は文字の反復。

[changes.tsv](../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/changes.tsv) ／ first=all ／ [注意点と関連資料](questions.md#tum-verified-gemma-limits)

`python -X utf8 catalog/query.py --example tum-verified-gemma-limits`

<details><summary>4行 × 12列を開く</summary>

|condition|frames|calls|cut|output|context|both|repeated_edge_end|periodic_end|no_signal|seconds|cut_seconds|
|---|---|---|---|---|---|---|---|---|---|---|---|
|R3-G|1185|1185|0|0|0|0|0|0|0|14734.125624|0.0|
|R4-G|1185|640|1|1|0|0|0|0|1|14669.653714|69.924051|
|R6-noD-G|1185|145|0|0|0|0|0|0|0|1196.158108|0.0|
|R6-withD-G|1185|145|0|0|0|0|0|0|0|2742.280355|0.0|

</details>

<a id="tum-verified-gemma-delta"></a>

## 直接生成からGemmaで再判定したとき、関係が出るようになった枚数と出なくなった枚数は

**Gemmaの直接グラフとの比較1,185枚、4方式**　edges_new は再判定だけで関係を採用した枚数。edges_lost は直接生成だけで採用した枚数。そのうち未送信の件数は edges_lost_unsent。

[changes.tsv](../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/changes.tsv) ／ first=all ／ [注意点と関連資料](questions.md#tum-verified-gemma-delta)

`python -X utf8 catalog/query.py --example tum-verified-gemma-delta`

<details><summary>4行 × 10列を開く</summary>

|condition|frames|edges_both|edges_new|edges_lost|edges_lost_unsent|edges_neither|nodes_both|nodes_new|nodes_lost|
|---|---|---|---|---|---|---|---|---|---|
|R3-G|1185|593|464|32|0|96|621|512|19|
|R4-G|1185|606|13|19|0|547|626|0|14|
|R6-noD-G|1185|134|2|491|484|558|145|0|495|
|R6-withD-G|1185|137|3|488|484|557|145|0|495|

</details>

<a id="tum-verified-gemma-joint"></a>

## Gemmaで両方式とも実行できたコマだけを比較するとどうなるか

**Gemmaの再判定2組**　joint は両方で実送信したコマ。same_payload は両者の要求が同じ枚数、same_payload_same_body はそのうち応答本文も同じ枚数。joint_left_edges と joint_right_edges は共通コマで関係が残った枚数。

[paired.tsv](../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/paired.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#tum-verified-gemma-joint)

`python -X utf8 catalog/query.py --example tum-verified-gemma-joint`

<details><summary>2行 × 10列を開く</summary>

|left|right|frames|joint|same_payload|same_payload_same_body|left_edges|right_edges|joint_left_edges|joint_right_edges|
|---|---|---|---|---|---|---|---|---|---|
|R3-G|R4-G|1185|640|0|0|1057|619|606|619|
|R6-noD-G|R6-withD-G|1185|145|0|0|136|140|136|140|

</details>

<a id="tum-verified-gemma-cycles"></a>

## Gemmaの再判定で複数の関係を順に繰り返す例はどれだけあるか

**Gemmaの再判定4方式と終了状態3種**　single8 は1関係の8連続、any8 は組での8周も含む件数。extra8 は後者で増えた件数。ok は形式検査を通ったもの。

[edge-cycles.tsv](../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/edge-cycles.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#tum-verified-gemma-cycles)

`python -X utf8 catalog/query.py --example tum-verified-gemma-cycles`

<details><summary>12行 × 10列を開く</summary>

|condition|outcome|calls|last_single8|single8|any3|any8|extra8|earlier8|longest_width8|
|---|---|---|---|---|---|---|---|---|---|
|R3-G|ok|1137|0|0|1|0|0|0|0|
|R3-G|invalid|48|0|0|0|0|0|0|0|
|R3-G|truncated|0|0|0|0|0|0|0|0|
|R4-G|ok|627|0|0|0|0|0|0|0|
|R4-G|invalid|12|0|0|0|0|0|0|0|
|R4-G|truncated|1|0|0|0|0|0|0|0|
|R6-noD-G|ok|145|0|0|0|0|0|0|0|
|R6-noD-G|invalid|0|0|0|0|0|0|0|0|
|R6-noD-G|truncated|0|0|0|0|0|0|0|0|
|R6-withD-G|ok|145|0|0|0|0|0|0|0|
|R6-withD-G|invalid|0|0|0|0|0|0|0|0|
|R6-withD-G|truncated|0|0|0|0|0|0|0|0|

</details>

<a id="tum-verified-gemma-models"></a>

## 同じ方式と同じ実写で再判定したときのQwenとGemmaの違いは

**両モデルの4方式**　sent_Q と sent_G は各モデルへの送信枚数、joint は双方で送った枚数。そのうち関係が残るのが両者か片方かを比較。

[models.tsv](../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/models.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#tum-verified-gemma-models)

`python -X utf8 catalog/query.py --example tum-verified-gemma-models`

<details><summary>4行 × 9列を開く</summary>

|method|frames|joint|sent_Q|sent_G|joint_edges_both|joint_edges_Q|joint_edges_G|joint_edges_neither|
|---|---|---|---|---|---|---|---|---|
|R3|1185|1185|1185|1185|905|72|152|56|
|R4|1185|145|393|640|104|2|36|3|
|R6-noD|1185|145|145|145|128|3|8|6|
|R6-withD|1185|145|145|145|118|2|22|3|

</details>

<a id="limit-current"></a>

## Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか

**種類**　spare_min と spare_max は残った文脈枠。n96_run37 は最後の37件が同じ自己関係だった応答数。

[limits.tsv](../reproduce/inventory/generation-stops/limits.tsv) ／ sample=tum329 ／ [注意点と関連資料](questions.md#limit-current)

`python -X utf8 catalog/query.py --example limit-current`

<details><summary>2行 × 11列を開く</summary>

|output|boundary|cut|prompt_min|generated_min|spare_min|spare_max|self_only|n96_run37|top4_min|largest_body_group|
|---|---|---|---|---|---|---|---|---|---|---|
|caption|output|233|342|4096|3754|3754|-|-|34|4|
|graph|output|318|438|4096|3658|3658|316|318|-|310|

</details>

<a id="limit-context"></a>

## 出力の枠が短いとき、文脈を使い切ったとき、文字列を繰り返したときをどう区別するか

**区分**　boundary が context なら合計上限、output なら出力上限。periodic は短い文字列が末尾で連続した件数。

[limits.tsv](../reproduce/inventory/generation-stops/limits.tsv) ／ sample=diagram ／ [注意点と関連資料](questions.md#limit-context)

`python -X utf8 catalog/query.py --example limit-context`

<details><summary>3行 × 12列を開く</summary>

|model|boundary|cut|generated_min|generated_max|spare_min|spare_max|duplicate_edge|periodic|no_dup_with_nodes|ids_min|ids_max|
|---|---|---|---|---|---|---|---|---|---|---|---|
|G|output|30|4096|4096|565|3518|1|2|26|18|62|
|Q|context|9|3804|4087|0|0|0|0|9|38|66|
|Q|output|12|4096|4096|155|1757|3|0|9|41|54|

</details>

<a id="limit-warning"></a>

## 自己関係が何件続いても、その後に物体をきちんと書き終える可能性があるか

**規則**　detected は打ち切りを見抜けた数。nodes_lost は止めていれば物体を記録できなかったコマ数。

[alerts.tsv](../reproduce/inventory/generation-stops/first329/alerts.tsv) ／ group=initial、sample=all ／ [注意点と関連資料](questions.md#limit-warning)

`python -X utf8 catalog/query.py --example limit-warning`

<details><summary>5行 × 11列を開く</summary>

|rule|n|cut|detected|missed|ok|ok_flagged|nodes_lost|edges_lost|invalid_flagged|median_chars_after_pct|
|---|---|---|---|---|---|---|---|---|---|---|
|standard|329|318|318|0|11|0|0|0|0|22.182|
|self8|329|318|316|2|11|4|4|0|0|93.978|
|self16|329|318|316|2|11|0|0|0|0|87.947|
|self32|329|318|316|2|11|0|0|0|0|75.853|
|self64|329|318|316|2|11|0|0|0|0|51.663|

</details>

<a id="tum-both-graphs"></a>

## 同じコマで、QwenとGemmaの片方だけが物体や関係を残したのは何枚か

**同一の実写1,185枚とその内訳**　nodes と edges は物体ありと関係あり、both は両者、Q と G は片方だけ、neither は両方なし。new と pilot は all の内訳。

[counts.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/counts.tsv) ／ clip=all ／ [注意点と関連資料](questions.md#tum-both-graphs)

`python -X utf8 catalog/query.py --example tum-both-graphs`

<details><summary>3行 × 10列を開く</summary>

|sample|frames|nodes_both|nodes_Q|nodes_G|nodes_neither|edges_both|edges_Q|edges_G|edges_neither|
|---|---|---|---|---|---|---|---|---|---|
|all|1185|68|139|572|406|0|0|625|560|
|new|1179|66|138|570|405|0|0|621|558|
|pilot|6|2|1|2|1|0|0|4|2|

</details>

<a id="tum-both-end"></a>

## 同じ写真で説明とグラフの出力上限・文脈枠・反復はどちらのモデルに多いか

**同一の実写1,185枚に対する説明とグラフの4条件**　R0 は説明、R1 はグラフ。at_output は出力上限、at_context は文脈枠、both は両方。signal は打ち切りのうち反復の兆候があった数。invalid は受理されなかった通常終了。

[summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv) ／ clip=all、sample=all ／ [注意点と関連資料](questions.md#tum-both-end)

`python -X utf8 catalog/query.py --example tum-both-end`

<details><summary>4行 × 12列を開く</summary>

|condition|calls|cut|at_output|at_context|both|signal|unmarked|ok|invalid|spent_s|cut_s|
|---|---|---|---|---|---|---|---|---|---|---|---|
|R0-Q|1185|750|750|0|0|750|0|435|0|43203.493582|42419.17066|
|R1-Q|1185|792|792|0|0|792|0|393|0|46127.181756|45334.263776|
|R0-G|1185|3|3|0|0|3|0|1182|0|7430.396215|199.5646|
|R1-G|1185|89|89|0|0|69|20|640|456|20586.58234|6123.564487|

</details>

<a id="tum-both-invalid"></a>

## 長さでは止まっていないのに、物体名の空欄や不採用の関係でグラフが使えなかったか

**同一の実写1,185枚でモデルごとの検査結果**　invalid_all_blank は全て空、invalid_some_blank は一部が空。受理した関係を調べるときは relations の内訳で自己関係 self_edges と採用 adopted を見る。

[validity.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/validity.tsv) ／ clip=all、sample=all ／ [注意点と関連資料](questions.md#tum-both-invalid)

`python -X utf8 catalog/query.py --example tum-both-invalid`

<details><summary>2行 × 13列を開く</summary>

|condition|calls|cut|invalid|invalid_all_blank|invalid_some_blank|invalid_rest|empty|nodes_only|with_edges|relations|self_edges|adopted|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|R1-Q|1185|792|0|0|0|0|186|207|0|324|324|0|
|R1-G|1185|89|456|400|52|4|0|15|625|5667|2|5449|

</details>

<a id="tum-both-overlap"></a>

## Qwen・Gemma・DINOのうち、同じ写真で検出位置と物体名が一致しやすい組はどれか

**同一の実写1,185枚で照合した位置と名称**　QG はQwenとGemma、DQ はDINOとQwen、DG はDINOとGemma。matches は位置が対応した組、names はそのうち名称も一致した組。

[counts.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/counts.tsv) ／ clip=all ／ [注意点と関連資料](questions.md#tum-both-overlap)

`python -X utf8 catalog/query.py --example tum-both-overlap`

<details><summary>3行 × 9列を開く</summary>

|sample|frames|QG_matches|QG_names|DQ_matches|DQ_names|DG_matches|DG_names|QG_edges|
|---|---|---|---|---|---|---|---|---|
|all|1185|87|22|241|22|2394|829|0|
|new|1179|82|21|233|20|2385|828|0|
|pilot|6|5|1|8|2|9|1|0|

</details>

<a id="tum-both-period"></a>

## 反復していても文字の周期が長いために見逃した例は何件か

**同じ実写1,185枚で打ち切られた4条件**　fixed は短い周期、wider は長い周期も含む件数。extra は末尾検査だけの増分、missed は複数の検査を併用しても見逃したうち新たに検出した件数。

[periods.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/periods.tsv) ／ clip=all、outcome=truncated ／ [注意点と関連資料](questions.md#tum-both-period)

`python -X utf8 catalog/query.py --example tum-both-period`

<details><summary>4行 × 10列を開く</summary>

|model|output|calls|fixed|wider|extra|missed|in_label|other_field|max_width|
|---|---|---|---|---|---|---|---|---|---|
|G|caption|3|1|3|2|0|0|0|132|
|G|graph|89|69|80|11|11|78|2|475|
|Q|caption|750|266|743|477|0|0|0|1736|
|Q|graph|792|0|791|791|0|0|0|116|

</details>

<a id="tum-both-same"></a>

## 同じ写真でQwenもGemmaもグラフが打ち切られたのは何枚か

**同じ実写1,185枚の2モデルのグラフ**　both は双方が、q_only と g_only は片方だけが打ち切り、neither は両方とも長さで停止していないコマの数。

[cut-pairs.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/cut-pairs.tsv) ／ clip=all ／ [注意点と関連資料](questions.md#tum-both-same)

`python -X utf8 catalog/query.py --example tum-both-same`

<details><summary>3行 × 9列を開く</summary>

|sample|frames|both|q_only|g_only|neither|two_signals|q_edges_g_text|q_edges_g_text_no_edge_repeat|
|---|---|---|---|---|---|---|---|---|
|all|1185|61|731|28|365|45|45|45|
|new|1179|61|728|28|362|45|45|45|
|pilot|6|0|3|0|3|0|0|0|

</details>

<a id="tum-both-ready"></a>

## グラフの打ち切りで、DINOを併用しても次の再判定に進めないのは何枚か

**同じ実写に対する8方式の入力条件**　eligible は入力を送れる枚数。no_candidates と upstream_failed は推論が省かれる理由。cut_only と invalid_only、mixed は前段の失敗の内訳で、dino_only はDINOだけが候補を持つ枚数。

[eligibility.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/eligibility.tsv) ／ clip=all ／ [注意点と関連資料](questions.md#tum-both-ready)

`python -X utf8 catalog/query.py --example tum-both-ready`

<details><summary>8行 × 10列を開く</summary>

|condition|frames|eligible|no_candidates|upstream_failed|cut_only|invalid_only|mixed|dino_only|checked|
|---|---|---|---|---|---|---|---|---|---|
|R3-G|1185|1185|0|0|0|0|0|1185|0|
|R3-Q|1185|1185|0|0|0|0|0|1185|0|
|R4-G|1185|640|0|545|89|456|0|0|0|
|R4-Q|1185|393|0|792|792|0|0|186|0|
|R6-noD-G|1185|145|0|1040|584|220|236|0|0|
|R6-noD-Q|1185|145|0|1040|584|220|236|0|0|
|R6-withD-G|1185|145|0|1040|584|220|236|0|0|
|R6-withD-Q|1185|145|0|1040|584|220|236|0|0|

</details>

<a id="tum-both-numbered"></a>

## 完全な繰り返しのほかに連番や同一単語の多用も起きているか

**Gemmaのグラフの終了状態別の反復**　periodic は末尾の完全反復、numbered は一つの値に32個以上の連番がある件数。max_word は単一の値での最多出現回数。longest_subject_run は関係の主語だけが順に変わる最長件数。

[pattern-summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/pattern-summary.tsv) ／ clip=all ／ [注意点と関連資料](questions.md#tum-both-numbered)

`python -X utf8 catalog/query.py --example tum-both-numbered`

<details><summary>3行 × 12列を開く</summary>

|outcome|frames|periodic|in_label|in_text|without_period|numbered|numbered_no_period|longest_counter|max_word|longest_subject_run|blocked|
|---|---|---|---|---|---|---|---|---|---|---|---|
|invalid|456|0|0|0|456|0|0|0|3|50|456|
|ok|640|0|0|0|640|3|3|100|90|50|0|
|truncated|89|80|78|2|9|1|1|684|1980|95|4|

</details>

<a id="tum-both-blank"></a>

## 上限を延ばしても物体名の空欄が残る出力はあるか

**Gemmaの末尾の完全反復がないグラフの打ち切り**　nodes は完結した物体、blank はそのうち名前が空欄の数、unique_boxes は異なる座標の組。blocked が1なら同じ続きを足しても不合格。

[nonperiodic.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/nonperiodic.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#tum-both-blank)

`python -X utf8 catalog/query.py --example tum-both-blank`

<details><summary>9行 × 13列を開く</summary>

|frame|boundary|generated|spare|nodes|blank|unique_boxes|edges|consecutive_subjects|not_written|counter|occurrences|blocked|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|freiburg2_desk:00000308|output|4096|3828|16|0|16|96|95|80|0|1|0|
|freiburg2_desk:00001259|output|4096|3828|2|0|2|15|15|14|0|495|0|
|freiburg2_desk:00001521|output|4096|3828|1|0|1|6|3|9|684|685|0|
|freiburg3_long_office_household:00000000|output|4096|3828|19|0|19|96|95|77|0|1|0|
|freiburg3_long_office_household:00000005|output|4096|3828|16|0|16|96|95|80|0|1|0|
|freiburg3_long_office_household:00001644|output|4096|3828|47|44|23|50|50|4|0|1|1|
|freiburg3_long_office_household:00001680|output|4096|3828|47|45|21|49|49|3|0|1|1|
|freiburg3_long_office_household:00001711|output|4096|3828|46|41|18|50|50|5|0|1|1|
|freiburg3_long_office_household:00001783|output|4096|3828|47|46|21|50|50|4|0|1|1|

</details>

<a id="tum-both-scene"></a>

## 机やオフィスで動いた方式でも、戸棚に変わると出力が減るか

**収録別と合計、各2モデル**　R1-Q はQwen、R1-G はGemma。cut は打ち切り、invalid は不合格、empty は受理しても空、nodes_only と with_edges を合計すると物体あり。

[validity.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/validity.tsv) ／ sample=all ／ [注意点と関連資料](questions.md#tum-both-scene)

`python -X utf8 catalog/query.py --example tum-both-scene`

<details><summary>14行 × 11列を開く</summary>

|clip|condition|calls|cut|invalid|invalid_all_blank|invalid_some_blank|invalid_rest|empty|nodes_only|with_edges|
|---|---|---|---|---|---|---|---|---|---|---|
|all|R1-Q|1185|792|0|0|0|0|186|207|0|
|all|R1-G|1185|89|456|400|52|4|0|15|625|
|freiburg1_desk|R1-Q|89|84|0|0|0|0|4|1|0|
|freiburg1_desk|R1-G|89|5|20|15|5|0|0|1|63|
|freiburg1_desk2|R1-Q|94|90|0|0|0|0|0|4|0|
|freiburg1_desk2|R1-G|94|4|36|27|9|0|0|3|51|
|freiburg2_desk|R1-Q|348|337|0|0|0|0|4|7|0|
|freiburg2_desk|R1-G|348|35|106|96|10|0|0|4|203|
|freiburg3_long_office_household|R1-Q|368|270|0|0|0|0|96|2|0|
|freiburg3_long_office_household|R1-G|368|40|83|53|26|4|0|1|244|
|freiburg3_cabinet|R1-Q|156|7|0|0|0|0|52|97|0|
|freiburg3_cabinet|R1-G|156|3|107|105|2|0|0|5|41|
|freiburg3_cabinet_validation|R1-Q|130|4|0|0|0|0|30|96|0|
|freiburg3_cabinet_validation|R1-G|130|2|104|104|0|0|0|1|23|

</details>

<a id="tum-pilot-pair"></a>

## 机・オフィス・戸棚の代表画像6枚を1枚ずつ比べると、どちらのモデルで物体と関係が残るか

**代表画像**　Q と G の status、nodes、edges は各モデルの結果。QG_matches は枠が対応した組数、QG_names は名前も同じ組数。

[frames.tsv](../reproduce/inventory/direct-replies/tum/paired/pilot/frames.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#tum-pilot-pair)

`python -X utf8 catalog/query.py --example tum-pilot-pair`

<details><summary>6行 × 10列を開く</summary>

|frame|Q_status|Q_nodes|Q_edges|G_status|G_nodes|G_edges|QG_matches|QG_names|QG_edges|
|---|---|---|---|---|---|---|---|---|---|
|freiburg1_desk:00000300|nodes|10|0|edges|4|4|4|0|0|
|freiburg1_desk2:00000300|truncated|0|0|edges|10|9|0|0|0|
|freiburg2_desk:00001308|truncated|0|0|invalid|0|0|0|0|0|
|freiburg3_long_office_household:00001240|truncated|0|0|edges|2|1|0|0|0|
|freiburg3_cabinet:00000487|nodes|1|0|edges|2|1|1|1|0|
|freiburg3_cabinet_validation:00000486|nodes|1|0|invalid|0|0|0|0|0|

</details>

<a id="prefix-transfer"></a>

## 生成を早く打ち切ると正常なグラフをいくつ失うか

**モデルと検知条件**　グラフを直接作った2モデル。下限3,072文字で見逃しと形式合格への警報を両方数える。

[prefix.tsv](../reproduce/inventory/response-time/prefix.tsv) ／ mode=direct、output=graph、floor=3072 ／ [注意点と関連資料](questions.md#prefix-transfer)

`python -X utf8 catalog/query.py --example prefix-transfer`

<details><summary>10行 × 10列を開く</summary>

|model|rule|truncated|flagged|missed|valid|valid_flagged|nonempty_flagged|invalid|invalid_flagged|
|---|---|---|---|---|---|---|---|---|---|
|G|length_only|49|49|0|122|13|13|253|22|
|G|early|49|11|38|122|0|0|253|0|
|G|main|49|10|39|122|0|0|253|0|
|G|strict|49|10|39|122|0|0|253|0|
|G|words_or_edge|49|12|37|122|0|0|253|0|
|Q|length_only|121|121|0|292|5|5|11|1|
|Q|early|121|103|18|292|0|0|11|0|
|Q|main|121|103|18|292|0|0|11|0|
|Q|strict|121|103|18|292|0|0|11|0|
|Q|words_or_edge|121|103|18|292|0|0|11|0|

</details>

<a id="repetition"></a>

## 反復や出力上限への対策で有用な情報が増えたか

**収納24枚のモデルと指示**　同じモデルで指示と反復ペナルティの片方を固定し、正常終了、反復、残った物体数、応答秒数を比べる。物品名の正否は別の表で照合する。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/reproduce/cases/location/inventory/penalty/RESULTS.md?plain=1#L11-L20) ／ penalty-panel-L11 11〜20行 ／ [注意点と関連資料](questions.md#repetition)

`python -X utf8 catalog/query.py --example repetition`

<details><summary>8行 × 7列を開く</summary>

|モデル|条件|正常終了 / 24|反復信号|生成トークン数|保持した物体数|応答時間の和（秒）|
|---|---|---|---|---|---|---|
|G|original|20|4|33,731|320|2,470.9|
|G|brief|16|7|47,413|258|3,757.1|
|G|penalty|24|0|18,166|301|1,457.6|
|G|both|17|4|44,716|252|3,516.6|
|Q|original|24|0|22,926|383|2,220.4|
|Q|brief|24|0|15,452|291|2,036.0|
|Q|penalty|23|0|18,150|236|2,531.0|
|Q|both|24|0|11,078|206|1,689.1|

</details>

<a id="format"></a>

## 実行成功のうち何件が検索に使えるグラフか

**入力群ごとの直接グラフ生成**　全件を有効で物体あり、有効で空、不正、長さ上限に分ける。正常に終了した割合と検索対象の物品が残った割合を区別する。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/reproduce/inventory/recognition/README.md?plain=1#L11-L16) ／ health-L11 11〜16行 ／ [注意点と関連資料](questions.md#format)

`python -X utf8 catalog/query.py --example format`

<details><summary>4行 × 9列を開く</summary>

|入力|判定器|全件|有効で物体あり|有効で空|不正|上限で終了|物体の延べ数|採用した辺の延べ数|
|---|---|---|---|---|---|---|---|---|
|公開動画11本から36枚|Qwen|36|4|32|0|0|12|7|
|同上|Gemma|36|16|1|15|4|69|54|
|箱の動画1本から8枚|Qwen|8|1|4|0|3|2|0|
|同上|Gemma|8|2|0|6|0|14|11|

</details>

<a id="contents"></a>

## 箱や棚の中身が一覧に出ないのは、どの段階で失敗したからか

**指定した収納先の直下を尋ねる10問。各26方式**　answered には収納先を検出して0個を報告した empty も含む。both と linked は物品の延べ数。方式数を独立した場面数と混同しない。

[inventory-questions.tsv](../catalog/inventory-questions.tsv) ／ 指定した10問を各26方式で照合 ／ [注意点と関連資料](questions.md#contents)

`python -X utf8 catalog/query.py --example contents`

<details><summary>10行 × 11列を開く</summary>

|question|medium|cases|graph_fail|anchor_miss|answered|empty|expected|both|linked|reverse_only|
|---|---|---|---|---|---|---|---|---|---|---|
|p03-list|synthetic|26|10|16|0|0|208|0|0|0|
|p04-list|real|26|14|0|12|11|312|78|0|21|
|p05-list|real|26|10|3|13|11|312|154|0|88|
|p06-list|synthetic|26|14|0|12|4|780|4|2|0|
|p09-list|synthetic|26|14|0|12|8|52|20|0|9|
|p12-list|synthetic|26|11|5|10|8|338|74|0|14|
|p15-list|synthetic|26|15|11|0|0|390|0|0|0|
|p18-list|synthetic|26|14|0|12|3|104|22|6|2|
|p21-list|synthetic|26|14|0|12|4|156|2|0|0|
|p24-list|synthetic|26|15|11|0|0|52|0|0|0|

</details>

<a id="inventory-edge"></a>

## 物品と箱の枠が全部そろっても一覧が間違うのはなぜか

**実写 p05-list の12品でR3-Qの関係を確認**　pred_member が物品、pred_anchor が箱。forward は物品から箱、reverse は箱から物品、other は別の相手。

[inventory-items.tsv.gz](../catalog/inventory-items.tsv.gz) ／ p05-list、R3-Q、参照枠に対する一致を確認 ／ [注意点と関連資料](questions.md#inventory-edge)

`python -X utf8 catalog/query.py --example inventory-edge`

<details><summary>12行 × 7列を開く</summary>

|member|pred_member|pred_anchor|reason|forward|reverse|other|
|---|---|---|---|---|---|---|
|a1565|n17|n13|other_parent|-|-|n16|
|a1566|n7|n13|reverse_only|-|on|-|
|a1567|n11|n13|reverse_only|-|on|-|
|a1568|n12|n13|reverse_only|-|on|-|
|a1569|n10|n13|reverse_only|-|on|-|
|a1570|n6|n13|reverse_only|-|on|-|
|a1571|n23|n13|other_parent|-|-|n22|
|a1572|n5|n13|reverse_only|-|on|-|
|a1573|n2|n13|reverse_only|-|on|-|
|a1574|n9|n13|reverse_only|-|on|-|
|a1575|n3|n13|reverse_only|-|on|-|
|a1576|n1|n13|reverse_only|-|on|-|

</details>

<a id="opaque"></a>

## 閉じたコンテナを見て中身を断定しなかったのか、容器自体を見逃したのか

**倉庫で中身が見えない2問。各26方式**　no_graph は生成失敗、anchor_missing はグラフ生成後に容器の枠なし。容器を見つけて中身を示さなかった件数が no_claim。

[opaque-summary.tsv](../catalog/opaque-summary.tsv) ／ 中身が見えない倉庫の容器2問 ／ [注意点と関連資料](questions.md#opaque)

`python -X utf8 catalog/query.py --example opaque`

<details><summary>2行 × 6列を開く</summary>

|question|cases|no_graph|anchor_missing|no_claim|claim|
|---|---|---|---|---|---|
|p16-opaque|26|10|14|2|0|
|p17-opaque|26|14|12|0|0|

</details>

<a id="guide"></a>

## 候補を複数提示すると正解が増えるか、誤案内が増えるか

**実写の所在16問での候補数**　同じ方式で先頭のみから複数候補に増やし、対象を含む問、指定区間の一致、確認すべき経路数を見る。経路数は設問数を超えうる。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/still_storage/search/README.md?plain=1#L11-L20) ／ where-L11 11〜20行 ／ [注意点と関連資料](questions.md#guide)

`python -X utf8 catalog/query.py --example guide`

<details><summary>8行 × 7列を開く</summary>

|方式|表示|候補数|対象を含む問|経路を示した問|指定区間が一致した問|要確認の経路数|
|---|---|---|---|---|---|---|
|Qwen＋DINO|先頭|10|5|1|0|1|
|同上|上位3件まで|29|7|1|0|1|
|DINO追加語・0.30|先頭|15|7|15|3|12|
|同上|上位3件まで|34|9|15|3|29|
|同上|上位3件で経路を示せる候補が1件だけ|5|4|5|3|2|
|同上|先頭で指定の色・コードも要求|6|3|6|2|4|
|DINO追加語・0.20|先頭|15|5|15|0|15|
|同上|上位3件まで|41|10|15|1|39|

</details>

<a id="refine-photo"></a>

## DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか

**38枚に対する記述とグラフの生成方式**　top1とtop3は正例の先頭・上位3件の一致数。absent_return は不在で誤って返した件数。説明文は位置を採点できない。

[all-methods.tsv](../reproduce/inventory/public-stills/refine/all-methods.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#refine-photo)

`python -X utf8 catalog/query.py --example refine-photo`

<details><summary>23行 × 11列を開く</summary>

|condition|ok|events|edges|conflicting|position|named|top1|top3|any_hit|absent_return|
|---|---|---|---|---|---|---|---|---|---|---|
|R0-Q|13|13|-|-|-|-|-|-|-|2|
|R0-G|38|38|-|-|-|-|-|-|-|7|
|R2-D|38|457|0|0|123|66|21|23|23|6|
|R2-geo|38|457|50|0|123|66|21|23|23|6|
|R2-low|38|834|0|0|154|73|20|24|24|8|
|R2-cap12|38|317|0|0|93|42|20|22|22|6|
|R2-single|38|2379|0|0|256|102|22|27|31|12|
|R2-single-low|38|3671|0|0|297|109|20|28|33|12|
|R2-single-fixed|38|2396|0|0|256|102|22|27|31|12|
|R2-single-fixed-low|38|5933|0|0|348|125|17|26|35|12|
|R2-tile|38|1032|0|0|152|72|14|20|23|7|
|R2-full-tile|38|1221|0|0|177|79|16|23|26|7|
|R2-full-tile-low|38|2136|0|0|224|96|16|26|26|8|
|R1-Q|38|0|0|0|0|0|0|0|0|0|
|R1-G|12|102|86|3|31|12|2|2|2|1|
|R3-Q|38|404|207|21|105|56|17|19|19|5|
|R3-G|36|437|351|47|97|53|17|19|19|4|
|R4-Q|38|404|207|21|105|56|17|19|19|5|
|R4-G|12|226|227|38|39|19|9|9|9|4|
|R6-noD-Q|12|92|69|11|28|11|1|1|1|1|
|R6-noD-G|12|102|95|17|26|10|1|1|1|1|
|R6-withD-Q|12|225|121|9|45|22|7|8|8|4|
|R6-withD-G|12|226|227|38|39|19|9|9|9|4|

</details>

<a id="refine-split"></a>

## QwenとGemmaの1位一致数が同じなら、同じ物品を見つけたのか

**同じ写真と語句に対する正例質問**　both は両方で1位一致、lost はQwenのみ、gained はGemmaのみ、neither は両方とも不一致。

[probe-changes.tsv](../reproduce/inventory/public-stills/refine/probe-changes.tsv) ／ left=R3-Q、right=R3-G、case=positive ／ [注意点と関連資料](questions.md#refine-split)

`python -X utf8 catalog/query.py --example refine-split`

<details><summary>42行 × 9列を開く</summary>

|photo|query|change|status_a|status_b|hit1_a|hit1_b|any_a|any_b|
|---|---|---|---|---|---|---|---|---|
|05042cfa44abe4f6|棚はどこ|neither|ok|ok|0|0|0|0|
|05042cfa44abe4f6|引き出しはどこ|neither|ok|ok|0|0|0|0|
|18853abb4c860a27|棚はどこ|neither|ok|ok|0|0|0|0|
|1f5cf6e96f0e0690|キーボードはどこ|neither|ok|ok|0|0|0|0|
|1f5cf6e96f0e0690|モニターはどこ|both|ok|ok|1|1|1|1|
|25d2f50cc91acc29|棚はどこ|lost|ok|ok|1|0|1|0|
|2ebea253f54ba55f|机はどこ|neither|ok|ok|0|0|0|0|
|2ebea253f54ba55f|椅子はどこ|both|ok|ok|1|1|1|1|
|2ebea253f54ba55f|引き出しはどこ|both|ok|ok|1|1|1|1|
|316f70c3032cd5ef|棚はどこ|neither|ok|ok|0|0|0|0|
|3ba1c115542c0e4d|棚はどこ|neither|ok|ok|0|0|0|0|
|403251bc562cd579|箱はどこ|neither|ok|ok|0|0|0|0|
|407f17aef1998eae|本はどこ|neither|ok|ok|0|0|1|1|
|46b3ee69cede9f7c|キーボードはどこ|both|ok|ok|1|1|1|1|
|46b3ee69cede9f7c|モニターはどこ|both|ok|ok|1|1|1|1|
|4d50416ae9b368c1|棚はどこ|neither|ok|ok|0|0|0|0|
|4d50416ae9b368c1|引き出しはどこ|neither|ok|ok|0|0|1|1|
|560df95288a192ac|棚はどこ|neither|ok|ok|0|0|0|0|
|560df95288a192ac|ボトルはどこ|neither|ok|ok|0|0|0|0|
|56e803d5e8c580e0|机はどこ|gained|ok|ok|0|1|0|1|
|56e803d5e8c580e0|椅子はどこ|both|ok|ok|1|1|1|1|
|6261fb5e6bc208be|机はどこ|neither|ok|ok|0|0|0|0|
|6261fb5e6bc208be|キーボードはどこ|both|ok|ok|1|1|1|1|
|6261fb5e6bc208be|モニターはどこ|both|ok|ok|1|1|1|1|
|8da3d7c3edb36065|棚はどこ|neither|ok|invalid|0|0|0|0|
|8ff164d554186670|棚はどこ|neither|ok|ok|0|0|0|0|
|8ff164d554186670|ボトルはどこ|neither|ok|ok|0|0|0|0|
|9c54662ca0b0074f|箱はどこ|neither|ok|ok|0|0|0|0|
|9c54662ca0b0074f|椅子はどこ|both|ok|ok|1|1|1|1|
|a09ff3a4b88d6f97|棚はどこ|neither|ok|ok|0|0|0|0|
|b7640a870db80373|キーボードはどこ|both|ok|ok|1|1|1|1|
|be3cd81ec4038c22|棚はどこ|neither|ok|ok|0|0|0|0|
|be3cd81ec4038c22|引き出しはどこ|both|ok|ok|1|1|1|1|
|caa59ce4f210e906|本はどこ|both|ok|ok|1|1|1|1|
|e4de4f4143491a9d|キーボードはどこ|both|ok|ok|1|1|1|1|
|e78393874387b718|机はどこ|neither|ok|ok|0|0|0|0|
|e78393874387b718|椅子はどこ|both|ok|ok|1|1|1|1|
|eb816b440550f451|箱はどこ|both|ok|ok|1|1|1|1|
|f7e5307116d5c3a7|机はどこ|neither|ok|ok|0|0|0|0|
|f96dde85da8199f3|棚はどこ|neither|ok|ok|0|0|0|0|
|fcfbd8e754fea64f|机はどこ|neither|ok|ok|0|0|0|0|
|fcfbd8e754fea64f|引き出しはどこ|both|ok|ok|1|1|1|1|

</details>

<a id="still-robust"></a>

## 写真を1枚外すだけで、方式間の差の向きは変わるか

**DINOからQwenの再判定に替えたときの指標**　delta_pp は全体の差、min_pp と max_pp は写真を1枚ずつ外した差の範囲。absent_return は増加が悪化。

[comparisons.tsv](../reproduce/inventory/public-stills/refine/comparisons.tsv) ／ left=R2-D、right=R3-Q ／ [注意点と関連資料](questions.md#still-robust)

`python -X utf8 catalog/query.py --example still-robust`

<details><summary>6行 × 10列を開く</summary>

|metric|n|photos|both|left_only|right_only|delta_pp|equal_photo_pp|min_pp|max_pp|
|---|---|---|---|---|---|---|---|---|---|
|position|626|30|105|18|0|-2.875399|-3.94266|-3.231598|-1.311475|
|named|626|30|56|10|0|-1.597444|-1.187464|-1.795332|-0.508475|
|top1|42|27|17|4|0|-9.52381|-6.790123|-10.25641|-7.5|
|top3|42|27|19|4|0|-9.52381|-6.790123|-10.25641|-7.5|
|any_hit|42|27|19|4|0|-9.52381|-6.790123|-10.25641|-7.5|
|absent_return|12|9|5|1|0|-8.333333|-5.555556|-10.0|0.0|

</details>

<a id="refine-drop"></a>

## 探す物品は、候補の提案、採否、改名、親の競合のどこで消えたか

**再判定方式ごとに分類した正解枠の内訳**　upstream_failed があると後段は未実行。parent_conflict は残った重複候補がすべて検索から外れた枠。

[reasons.tsv](../reproduce/inventory/public-stills/refine/reasons.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#refine-drop)

`python -X utf8 catalog/query.py --example refine-drop`

<details><summary>8行 × 9列を開く</summary>

|condition|boxes|upstream_failed|no_matching_box|generation_failed|not_retained|parent_conflict|name_or_assignment|named|
|---|---|---|---|---|---|---|---|---|
|R3-Q|626|0|473|0|10|16|71|56|
|R3-G|626|0|473|0|0|40|60|53|
|R4-Q|626|0|473|0|10|16|71|56|
|R4-G|626|452|107|0|0|15|33|19|
|R6-noD-Q|626|452|124|0|1|5|33|11|
|R6-noD-G|626|452|124|0|0|11|29|10|
|R6-withD-Q|626|452|107|0|0|2|43|22|
|R6-withD-G|626|452|107|0|0|15|33|19|

</details>

<a id="refine-parents"></a>

## 机の名前と枠が残っているのに検索できないのはなぜか

**R3-Qで競合した関係のみを除く事後の再集計**　before と after が元の件数と試算後の件数。subjects は親が競合した物品数。

[parent-diffs.tsv](../reproduce/inventory/public-stills/refine/parent-diffs.tsv) ／ left=R3-Q ／ [注意点と関連資料](questions.md#refine-parents)

`python -X utf8 catalog/query.py --example refine-parents`

<details><summary>6行 × 9列を開く</summary>

|metric|subjects|photos|n|before|after|left_only|right_only|delta|
|---|---|---|---|---|---|---|---|---|
|position|21|17|626|105|113|0|8|8|
|named|21|17|626|56|59|0|3|3|
|top1|21|17|42|17|20|0|3|3|
|top3|21|17|42|19|22|0|3|3|
|any_hit|21|17|42|19|22|0|3|3|
|absent_return|21|17|12|5|6|0|1|1|

</details>

<a id="refine-same"></a>

## DINOに単体モデルの候補を加えても入力が変わらない例はあるか

**R3-QとR4-Qで再判定した写真**　same_prompt は再構成した要求、same_output は成否とノード・辺、same_ref は元の保存先の一致。

[paired-inputs.tsv](../reproduce/inventory/public-stills/refine/paired-inputs.tsv) ／ left=R3-Q、right=R4-Q ／ [注意点と関連資料](questions.md#refine-same)

`python -X utf8 catalog/query.py --example refine-same`

<details><summary>38行 × 9列を開く</summary>

|photo|outcome_a|outcome_b|offered_a|offered_b|both_requests|same_prompt|same_output|same_ref|
|---|---|---|---|---|---|---|---|---|
|05042cfa44abe4f6|ok|ok|4|4|1|1|1|0|
|18853abb4c860a27|ok|ok|17|17|1|1|1|0|
|1f5cf6e96f0e0690|ok|ok|8|8|1|1|1|0|
|25d2f50cc91acc29|ok|ok|4|4|1|1|1|0|
|2ebea253f54ba55f|ok|ok|26|26|1|1|1|0|
|316f70c3032cd5ef|ok|ok|28|28|1|1|1|0|
|3ba1c115542c0e4d|ok|ok|12|12|1|1|1|0|
|403251bc562cd579|ok|ok|6|6|1|1|1|0|
|407f17aef1998eae|ok|ok|14|14|1|1|1|0|
|46b3ee69cede9f7c|ok|ok|11|11|1|1|1|0|
|4d50416ae9b368c1|ok|ok|17|17|1|1|1|0|
|560df95288a192ac|ok|ok|3|3|1|1|1|0|
|56e803d5e8c580e0|ok|ok|42|42|1|1|1|0|
|6261fb5e6bc208be|ok|ok|10|10|1|1|1|0|
|6be461921a2b69f1|ok|ok|25|25|1|1|1|0|
|8da3d7c3edb36065|ok|ok|9|9|1|1|1|0|
|8ff164d554186670|ok|ok|5|5|1|1|1|0|
|9afab31afacbba12|ok|ok|3|3|1|1|1|0|
|9c54662ca0b0074f|ok|ok|4|4|1|1|1|0|
|a09ff3a4b88d6f97|ok|ok|3|3|1|1|1|0|
|b7640a870db80373|ok|ok|17|17|1|1|1|0|
|be3cd81ec4038c22|ok|ok|36|36|1|1|1|0|
|caa59ce4f210e906|ok|ok|6|6|1|1|1|0|
|cc88f9ee18c943d7|ok|ok|1|1|1|1|1|0|
|cd3101fc619e97c1|ok|ok|10|10|1|1|1|0|
|e4de4f4143491a9d|ok|ok|11|11|1|1|1|0|
|e78393874387b718|ok|ok|9|9|1|1|1|0|
|eb816b440550f451|ok|ok|7|7|1|1|1|0|
|f7e5307116d5c3a7|ok|ok|6|6|1|1|1|0|
|f96dde85da8199f3|ok|ok|4|4|1|1|1|0|
|fcfbd8e754fea64f|ok|ok|11|11|1|1|1|0|
|wm106783997|ok|ok|8|8|1|1|1|0|
|wm12172994|ok|ok|2|2|1|1|1|0|
|wm169630575|ok|ok|12|12|1|1|1|0|
|wm195963620|ok|ok|29|29|1|1|1|0|
|wm72563072|ok|ok|17|17|1|1|1|0|
|wm79893511|ok|ok|4|4|1|1|1|0|
|wm9436500|ok|ok|16|16|1|1|1|0|

</details>

<a id="rank-photo"></a>

## 1枚の写真で検出を増やすと「どこ」の1位は増えるか

**同じ写真と日本語の質問を使ったDINO 11条件**　named は626枠、top1・top3・any_hit は42問、absent_return は12問。不在で候補を返す件数は少ない方がよい。

[methods.tsv](../reproduce/inventory/public-stills/detectors/methods.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#rank-photo)

`python -X utf8 catalog/query.py --example rank-photo`

<details><summary>11行 × 10列を開く</summary>

|condition|boxes|named|positive|top1|top3|any_hit|absent|absent_return|unchecked_return|
|---|---|---|---|---|---|---|---|---|---|
|R2-D|626|66|42|21|23|23|12|6|33|
|R2-geo|626|66|42|21|23|23|12|6|33|
|R2-low|626|73|42|20|24|24|12|8|61|
|R2-cap12|626|42|42|20|22|22|12|6|30|
|R2-single|626|102|42|22|27|31|12|12|187|
|R2-single-low|626|109|42|20|28|33|12|12|218|
|R2-single-fixed|626|102|42|22|27|31|12|12|187|
|R2-single-fixed-low|626|125|42|17|26|35|12|12|244|
|R2-tile|626|72|42|14|20|23|12|7|60|
|R2-full-tile|626|79|42|16|23|26|12|7|67|
|R2-full-tile-low|626|96|42|16|26|26|12|8|111|

</details>

<a id="tie-order"></a>

## 正例の枠が残っているのに「本」が26位になった理由は何か

**全景＋4分割で検索1位が正例枠から外れた6問**　left_top_in_right は左1位と名前・座標が同じ右側の順位。right_first_tie は右の先頭同点数。right_hit は右の最初の一致。

[changes.tsv](../reproduce/inventory/public-stills/detectors/changes.tsv) ／ right=R2-full-tile、top1_delta=-1 ／ [注意点と関連資料](questions.md#tie-order)

`python -X utf8 catalog/query.py --example tie-order`

<details><summary>6行 × 8列を開く</summary>

|photo|query|left_hit|right_hit|left_top_in_right|right_first_tie|right_numeric_hit|right_confidence_hit|
|---|---|---|---|---|---|---|---|
|46b3ee69cede9f7c|モニターはどこ|1|5|6|6|1|2|
|6261fb5e6bc208be|机はどこ|1|2|2|3|1|1|
|6261fb5e6bc208be|キーボードはどこ|1|2|2|2|1|1|
|caa59ce4f210e906|本はどこ|1|26|26|27|1|9|
|e78393874387b718|机はどこ|1|3|3|3|1|1|
|e78393874387b718|椅子はどこ|1|4|4|6|1|1|

</details>

<a id="image-search"></a>

## 写真を指定せずに日本語で過去の写真を探せるか

**写真を指定しない実写16問**　全24枚の候補から選んだ写真、物品、経路がそろうかを段階別に比較する。並べ方に依存する一致と順序に依存しない一致を区別する。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/still_storage/search/across/README.md?plain=1#L11-L25) ／ across-L11 11〜25行 ／ [注意点と関連資料](questions.md#image-search)

`python -X utf8 catalog/query.py --example image-search`

<details><summary>13行 × 7列を開く</summary>

|物品の候補と関係判定|並べ方|写真 /16|物品 /16|順序に依存せず /16|経路 /16|要確認|
|---|---|---|---|---|---|---|
|Qwen一括|通常|0|0|0|0|0|
|Gemma一括|通常|1|1|1|0|2|
|DINO＋幾何規則、基本語0.30|通常|5|4|2|0|2|
|Gemma＋DINO、Gemmaが主語先|通常|2|1|1|0|6|
|Qwen＋DINO、Qwenが主語先|通常|6|6|4|1|6|
|Qwen＋DINO、Gemmaが従来順|通常|6|6|4|0|5|
|Qwen＋DINO、Gemmaが主語先|通常|6|6|4|2|22|
|同上|写真を分散|7|5|4|2|20|
|同上|経路を優先|7|7|5|3|26|
|同上|色・文字必須、通常|5|4|4|2|10|
|DINO＋位置規則、追加語をまとめて0.30|通常|9|8|6|2|34|
|同上|写真を分散|11|8|7|3|33|
|同上|色・文字必須、通常|2|2|2|2|4|

</details>

<a id="absent"></a>

## 見えていない物や存在しない物への誤案内を防げるか

**既知の正例42問と不在12問**　しきい値と順位付けごとに正例の上位一致・保留と、不在なのに返した候補の数を見る。不在と容器に隠れて確認できない状態は別扱いにする。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/measurements/RETRIEVAL.md?plain=1#L14-L25) ／ retrieval-L14 14〜25行 ／ [注意点と関連資料](questions.md#absent)

`python -X utf8 catalog/query.py --example absent`

<details><summary>10行 × 6列を開く</summary>

|箱のしきい値|順位付け|1位で一致 / 42|上位3件で一致 / 42|正例があるが回答を控えた件数 / 42|不在でも候補を返した件数 / 12|
|---|---|---|---|---|---|
|0.30|日本語別名に変換し検出順|21|21|16|6|
|0.30|multilingual-e5-small|19|19|0|12|
|0.30|SigLIP|20|23|0|12|
|0.30|3方式の順位を統合|22|24|0|12|
|0.30|別名一致と画像分類1位の両方を要求|21|21|16|4|
|0.20|日本語別名に変換し検出順|22|22|14|8|
|0.20|multilingual-e5-small|17|19|0|12|
|0.20|SigLIP|16|23|0|12|
|0.20|3方式の順位を統合|22|23|0|12|
|0.20|別名一致と画像分類1位の両方を要求|19|22|14|6|

</details>

<a id="frame-search"></a>

## 連続動画を日本語で探すと、元の場面に戻れるか

**同じ36問に対する動画検索**　検索文を固定し、同じ時刻付近の候補の除外、収録をまたぐ選択、対象動画を指定した場合を比較する。正しい動画を先に与えた条件は診断に限る。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/reproduce/cases/probes/RESULTS.md?plain=1#L11-L18) ／ probes-L11 11〜18行 ／ [注意点と関連資料](questions.md#frame-search)

`python -X utf8 catalog/query.py --example frame-search`

<details><summary>6行 × 6列を開く</summary>

|検索文|元の上位|同じ動画で前後3秒を除外|1位の動画から3枚|異なる動画から1枚ずつ|指定動画の中だけ|
|---|---|---|---|---|---|
|日本語原文|3|1|2|0|4|
|固定英訳|7|5|7|3|9|
|Qwenで英訳|3|3|3|2|7|
|Gemmaで英訳|4|3|4|2|8|
|Qwenで特徴記述|6|5|4|5|9|
|Gemmaで特徴記述|7|5|6|3|10|

</details>

<a id="tum"></a>

## 机や戸棚の同じ候補に対して、文字・E5・SigLIP・統合で何が変わるか

**R1-Gで同じ6枚・60問、検索段階2種×順位付け4方式**　level と ranker を切り替え、物品ありの枚数、候補ありの枚数、文字検索が返さなくても順位の付いた問いを確認する。I2 は「探す」への置換。

[methods.tsv](../reproduce/inventory/tum-stages/methods.tsv) ／ condition=R1-G ／ [注意点と関連資料](questions.md#tum)

`python -X utf8 catalog/query.py --example tum`

<details><summary>8行 × 10列を開く</summary>

|condition|level|ranker|ok|with_objects|with_candidates|questions|returned|ranked_without_lexical|with_parent|
|---|---|---|---|---|---|---|---|---|---|
|R1-G|I2|e5|4|4|4|60|40|39|-|
|R1-G|I2|fusion|4|4|4|60|40|39|-|
|R1-G|I2|lexical|4|4|4|60|1|0|-|
|R1-G|I2|siglip|4|4|4|60|40|39|-|
|R1-G|I4|e5|4|4|4|60|40|39|9|
|R1-G|I4|fusion|4|4|4|60|40|39|6|
|R1-G|I4|lexical|4|4|4|60|1|0|1|
|R1-G|I4|siglip|4|4|4|60|40|39|23|

</details>

<a id="ego-rank"></a>

## 実写の候補をE5・SigLIP・文字検索で並べると何が変わるか

**「最後に見た場所」の検索を16方式でE5と文字検索にかけた結果**　lexical_return は文字で候補を返す件数、returned はE5での返却。same_first と lexical_in_first3 の分母は両方に候補のある comparable。

[methods.tsv](../reproduce/inventory/ego-search/methods.tsv) ／ level=I4、ranker=e5 ／ [注意点と関連資料](questions.md#ego-rank)

`python -X utf8 catalog/query.py --example ego-rank`

<details><summary>16行 × 8列を開く</summary>

|condition|ok|with_candidates|returned|lexical_return|comparable|same_first|lexical_in_first3|
|---|---|---|---|---|---|---|---|
|R1-G|4|4|40|3|3|2|3|
|R1-Q|6|0|0|0|0|0|0|
|R2-D|8|8|80|16|16|13|14|
|R2-geo|8|8|80|16|16|10|13|
|R3-G|8|8|80|14|14|11|14|
|R3-Q|8|8|80|14|14|9|14|
|R4-G|4|4|40|11|11|8|9|
|R4-Q|6|6|60|9|9|6|9|
|R6-noD-G|2|2|20|0|0|0|0|
|R6-noD-Q|2|2|20|0|0|0|0|
|R6-noD-both|2|2|20|0|0|0|0|
|R6-noD-union|2|2|20|0|0|0|0|
|R6-withD-G|2|2|20|5|5|3|3|
|R6-withD-Q|2|2|20|5|5|4|4|
|R6-withD-both|2|2|20|5|5|4|4|
|R6-withD-union|2|2|20|5|5|4|4|

</details>

<a id="ego-route"></a>

## 「本」の所在が11段の経路で返るとき何を疑うか

**同じ写真の「本を最後に見た場所」に対する12方式の出力**　depth は親の段数。state は検索規則上の状態。回答できない場合にも候補が残る。

[lexical.tsv.gz](../reproduce/inventory/ego-search/lexical.tsv.gz) ／ level=I4、question=ego_3c98e43f3b38-q01 ／ [注意点と関連資料](questions.md#ego-route)

`python -X utf8 catalog/query.py --example ego-route`

<details><summary>12行 × 8列を開く</summary>

|condition|observation|state|returned|label|depth|path|issues|
|---|---|---|---|---|---|---|---|
|R1-Q|truncated|unknown|0|-|0|［］|-|
|R1-G|ok|confirmed|1|本|11|［"shelving unit (left)","file box","file box","laptop","picture frame","book stack","file box","file box","椅子","椅子","stuffed animal"］|-|
|R2-D|ok|unknown|0|-|0|［］|-|
|R2-geo|ok|unknown|0|-|0|［］|-|
|R3-Q|ok|unknown|0|-|0|［］|-|
|R3-G|ok|unknown|0|-|0|［］|-|
|R4-Q|upstream_failed|unknown|0|-|0|［］|-|
|R4-G|ok|unknown|1|本|0|［］|unlocated|
|R6-noD-Q|upstream_failed|unknown|0|-|0|［］|-|
|R6-noD-G|upstream_failed|unknown|0|-|0|［］|-|
|R6-withD-Q|upstream_failed|unknown|0|-|0|［］|-|
|R6-withD-G|upstream_failed|unknown|0|-|0|［］|-|

</details>

<a id="last-seen"></a>

## 最後に見た時刻と、その時の位置を同時に当てられるか

**別の25動画の注釈がある68問**　先頭と上位3件の一致、候補がない場合と順位が低い場合を区別する。未注釈57問は提示数だけを記録し、正解数の分母に加えない。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/perception_valid/RESULTS.md?plain=1#L33-L37) ／ action-valid-L33 33〜37行 ／ [注意点と関連資料](questions.md#last-seen)

`python -X utf8 catalog/query.py --example last-seen`

<details><summary>3行 × 6列を開く</summary>

|候補|1位 / 68|上位3件 / 68|一致する候補なし|一致候補が2位以下|未注釈57問への提示|
|---|---|---|---|---|---|
|5語一括|18|37|26|24|53|
|単語別|14|35|24|30|56|
|単語別に裏付けあり|19|38|25|24|54|

</details>

<a id="close"></a>

## 箱を閉じて運んだ後、物品の履歴を復元できるか

**5収録の締切付き15問**　最後に物品を直接見たコマが候補に残ったか、何位かを比べる。頭部だけと手首を含む場合、閉じた後の運搬は分けて調べる。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/reproduce/inventory/storage-v1/README.md?plain=1#L29-L48) ／ storage-L29 29〜48行 ／ [注意点と関連資料](questions.md#close)

`python -X utf8 catalog/query.py --example close`

<details><summary>18行 × 7列を開く</summary>

|方式|直接コマが候補にある|1位|上位3枚|全参照が上位5枚|頭部のみで上位3枚|4枚以上の10問で上位3枚|
|---|---|---|---|---|---|---|
|新しい順|15|8|8|5|6|3|
|古い順|15|3|9|5|11|4|
|固定したハッシュ順|15|3|10|7|10|5|
|Qwenの説明|6|1|3|3|3|1|
|Gemmaの説明|15|3|8|6|7|3|
|Qwen単体のグラフ|0|0|0|0|0|0|
|Gemma単体のグラフ|2|1|2|0|0|2|
|DINO 0.30|15|4|9|6|10|4|
|DINO 0.20|15|2|9|7|9|4|
|DINO 上位12枠|15|4|9|6|10|4|
|DINO 幾何による関係|15|3|8|6|9|3|
|DINO → Qwenが確認|14|6|8|6|8|3|
|DINO → Gemmaが確認|13|4|9|6|8|4|
|QwenとDINOの単純併合|9|3|7|4|7|4|
|上記をQwenが確認|9|4|8|4|8|5|
|GemmaとDINOの単純併合|2|0|2|0|0|2|
|上記をGemmaが確認|2|0|2|0|0|2|
|Qwen・Gemmaを併合、DINOの有無、確認役2種の計4方式|0|0|0|0|0|0|

</details>

<a id="action"></a>

## 収納、取り出し、入れたふりを区別できるか

**映像から提案した出し入れ動作**　入れる、取り出す、ふりを分けて確認し、提案した総数と最後の出し入れの一致を併記する。1動作と1問を同じ単位にしない。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/perception_eval/individual/RESULTS.md?plain=1#L9-L16) ／ action-d-L9 9〜16行 ／ [注意点と関連資料](questions.md#action)

`python -X utf8 catalog/query.py --example action`

<details><summary>6行 × 7列を開く</summary>

|方式|提案動作数|入れる / 54|取り出す / 15|ふり / 9|計 / 78|最後の出し入れ / 33|
|---|---|---|---|---|---|---|
|Qwen単体 Q|52|9|1|0|10|0|
|Qwen＋10語ずつ QD|21|7|0|0|7|1|
|Qwen＋単語別 QS|19|7|1|0|8|3|
|Gemma単体 G|865|34|2|0|36|2|
|Gemma＋10語ずつ GD|153|12|0|0|12|3|
|Gemma＋単語別 GS|456|31|1|0|32|2|

</details>

<a id="box-choice"></a>

## 箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか

**同じ60枚と10問での記録方法**　returned は候補を返した質問数、confirmed は検索規則上の確認、with_path は親への経路がある質問数。

[methods.tsv](../reproduce/inventory/box-history/methods.tsv) ／ selection=all ／ [注意点と関連資料](questions.md#box-choice)

`python -X utf8 catalog/query.py --example box-choice`

<details><summary>16行 × 12列を開く</summary>

|condition|frames|ok|upstream|invalid|truncated|events|accepted|returned|confirmed|unknown|with_path|
|---|---|---|---|---|---|---|---|---|---|---|---|
|R0-Q|60|34|0|0|26|34|0|7|0|3|0|
|R0-G|60|60|0|0|0|60|0|9|0|1|0|
|R1-Q|60|20|0|0|40|6|3|0|0|10|0|
|R1-G|60|16|0|44|0|67|9|6|2|7|5|
|R2-D|60|60|0|0|0|346|190|7|2|8|0|
|R2-geo|60|60|0|0|0|346|190|7|2|8|1|
|R2-low|60|60|0|0|0|578|287|9|2|8|0|
|R2-cap12|60|60|0|0|0|342|190|7|2|8|0|
|R3-Q|60|60|0|0|0|251|100|7|0|10|2|
|R3-G|60|58|0|2|0|337|166|7|1|9|2|
|R4-Q|60|20|40|0|0|95|28|6|1|9|1|
|R4-G|60|16|44|0|0|159|34|6|1|6|0|
|R6-noD-Q|60|5|55|0|0|25|2|3|0|9|0|
|R6-noD-G|60|5|55|0|0|25|1|3|0|9|2|
|R6-withD-Q|60|5|55|0|0|46|6|4|0|7|0|
|R6-withD-G|60|5|55|0|0|52|9|3|0|7|0|

</details>

<a id="box-yield"></a>

## 箱の60枚で、DINOの枠を渡すと関係を出力できる画像が増えるか

**60枚の同じ画像に対する14通りのグラフ**　blocked は前段失敗。R2の4条件は視覚言語モデルを呼ばない。has_edges は辺が残った画像数。

[structural.tsv](../reproduce/inventory/box-history/service/structural.tsv) ／ panel=full、run=all ／ [注意点と関連資料](questions.md#box-yield)

`python -X utf8 catalog/query.py --example box-yield`

<details><summary>14行 × 10列を開く</summary>

|condition|images|calls|blocked|no_candidates|truncated|invalid|empty|has_nodes|has_edges|
|---|---|---|---|---|---|---|---|---|---|
|R1-Q|60|60|0|0|40|0|17|3|0|
|R1-G|60|60|0|0|0|44|1|15|15|
|R2-D|60|0|0|0|0|0|0|60|0|
|R2-geo|60|0|0|0|0|0|0|60|41|
|R2-low|60|0|0|0|0|0|0|60|0|
|R2-cap12|60|0|0|0|0|0|0|60|0|
|R3-Q|60|60|0|0|0|0|19|41|40|
|R3-G|60|60|0|0|0|2|0|58|56|
|R4-Q|60|20|40|0|0|0|7|13|13|
|R4-G|60|16|44|0|0|0|0|16|15|
|R6-noD-Q|60|5|55|0|0|0|0|5|5|
|R6-noD-G|60|5|55|0|0|0|0|5|5|
|R6-withD-Q|60|5|55|0|0|0|1|4|4|
|R6-withD-G|60|5|55|0|0|0|0|5|5|

</details>

<a id="box-extra"></a>

## 8枚から60枚に記録を増やすと、QwenやGemmaで何が新たに見つかるか

**同じ10問を8枚と60枚で比較した16条件**　gained は新たに返った質問、lost は失った質問。newer と older は両方で返ったときの時刻の変化。

[selection.tsv](../reproduce/inventory/box-history/selection.tsv) ／ first=eight、second=all ／ [注意点と関連資料](questions.md#box-extra)

`python -X utf8 catalog/query.py --example box-extra`

<details><summary>16行 × 10列を開く</summary>

|condition|before|after|both|gained|lost|neither|newer|older|different_name|
|---|---|---|---|---|---|---|---|---|---|
|R0-G|6|9|6|3|0|1|2|0|0|
|R0-Q|2|7|2|5|0|3|1|0|0|
|R1-G|4|6|4|2|0|4|3|0|0|
|R1-Q|0|0|0|0|0|10|0|0|0|
|R2-D|6|7|6|1|0|3|3|0|0|
|R2-cap12|6|7|6|1|0|3|3|0|0|
|R2-geo|6|7|6|1|0|3|3|0|0|
|R2-low|6|9|6|3|0|1|4|0|0|
|R3-G|6|7|6|1|0|3|3|0|0|
|R3-Q|5|7|5|2|0|3|4|0|0|
|R4-G|3|6|3|3|0|4|3|0|0|
|R4-Q|4|6|4|2|0|4|1|0|0|
|R6-noD-G|3|3|3|0|0|7|0|0|0|
|R6-noD-Q|3|3|3|0|0|7|0|0|0|
|R6-withD-G|3|3|3|0|0|7|0|0|0|
|R6-withD-Q|4|4|4|0|0|6|0|0|0|

</details>

<a id="box-rank"></a>

## 語句と画像・文の順位を合わせると、最後の目撃を優先できるか

**録画終端でのI4と順位統合**　pool は並べる対象数、lexical は語句で候補のある質問数、outside_lexical_top は先頭に語句以外の候補が来た質問数。

[ranking.tsv](../reproduce/inventory/box-history/ranking.tsv) ／ level=I4、ranker=fusion ／ [注意点と関連資料](questions.md#box-rank)

`python -X utf8 catalog/query.py --example box-rank`

<details><summary>16行 × 9列を開く</summary>

|condition|queries|pool|returned|lexical|lexical_top|outside_lexical_top|tied|with_path|
|---|---|---|---|---|---|---|---|---|
|R1-G|10|57|10|6|6|4|0|6|
|R1-Q|10|3|10|0|0|10|2|0|
|R2-D|10|156|10|7|7|3|0|0|
|R2-geo|10|156|10|7|7|3|0|1|
|R3-G|10|164|10|7|7|3|0|2|
|R3-Q|10|138|10|7|7|3|0|5|
|R4-G|10|113|10|6|6|4|0|1|
|R4-Q|10|63|10|6|6|4|0|7|
|R6-noD-G|10|21|10|3|3|7|1|5|
|R6-noD-Q|10|19|10|3|3|7|1|0|
|R6-noD-both|10|22|10|3|3|7|0|0|
|R6-noD-union|10|20|10|3|3|7|1|4|
|R6-withD-G|10|38|10|3|3|7|0|1|
|R6-withD-Q|10|36|10|4|4|6|1|0|
|R6-withD-both|10|39|10|4|4|6|0|0|
|R6-withD-union|10|35|10|3|3|7|0|0|

</details>

<a id="box-parents"></a>

## 1枚の中で2つ以上の親が候補になったとき、どの結果を見るか

**箱60枚の同一コマの競合と追跡**　conflicts は親を選べない物体の件数、accepted は別時刻の対応数。same_target と same_predicate で競合の種類を分ける。

[parent-conflicts.tsv](../reproduce/inventory/box-history/parent-conflicts.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#box-parents)

`python -X utf8 catalog/query.py --example box-parents`

<details><summary>14行 × 9列を開く</summary>

|condition|frames|independent_events|linked_events|accepted|conflicts|same_target|same_predicate|mixed|
|---|---|---|---|---|---|---|---|---|
|R0-Q|60|34|34|0|0|0|0|0|
|R0-G|60|60|60|0|0|0|0|0|
|R1-Q|60|6|3|3|0|0|0|0|
|R1-G|60|67|58|9|1|0|1|0|
|R2-D|60|346|156|190|0|0|0|0|
|R2-geo|60|346|156|190|0|0|0|0|
|R3-Q|60|251|151|100|39|0|36|3|
|R3-G|60|337|171|166|40|0|32|8|
|R4-Q|60|95|67|28|14|0|13|1|
|R4-G|60|159|125|34|21|0|20|1|
|R6-noD-Q|60|25|23|2|5|2|3|0|
|R6-noD-G|60|25|24|1|3|0|3|0|
|R6-withD-Q|60|46|40|6|6|0|6|0|
|R6-withD-G|60|52|43|9|7|0|7|0|

</details>

<a id="box-same"></a>

## 同じ箱の同じ写真でも、認識をやり直すと結果が変わるか

**先の試行で使った9枚のGemma単体の再実行**　before と after は処理状態。same_output は処理状態、物体、辺、文が一致したか。成功の有無とは別。

[overlap.tsv](../reproduce/inventory/box-history/overlap.tsv) ／ condition=R1-G ／ [注意点と関連資料](questions.md#box-same)

`python -X utf8 catalog/query.py --example box-same`

<details><summary>9行 × 9列を開く</summary>

|frame|earlier|before|after|nodes_before|nodes_after|same_nodes|same_edges|same_output|
|---|---|---|---|---|---|---|---|---|
|ego_7115c084e3af:00000000|box-anchor-v1|invalid|invalid|0|0|1|1|1|
|ego_7115c084e3af:00000120|box-anchor-v1|invalid|invalid|0|0|1|1|1|
|ego_7115c084e3af:00000254|box-anchor-v1|invalid|invalid|0|0|1|1|1|
|ego_7115c084e3af:00000336|box-anchor-v1|ok|ok|3|3|1|1|1|
|ego_7115c084e3af:00000362|ego-pilot-v1|ok|ok|3|3|1|1|1|
|ego_7115c084e3af:00000390|box-anchor-v1|invalid|invalid|0|0|1|1|1|
|ego_7115c084e3af:00000449|box-anchor-v1|ok|ok|11|11|1|1|1|
|ego_7115c084e3af:00000504|box-anchor-v1|invalid|invalid|0|0|1|1|1|
|ego_7115c084e3af:00000569|box-anchor-v1|invalid|invalid|0|0|1|1|1|

</details>

<a id="box-60"></a>

## 同じ箱の動画で、末尾1枚、8枚、60枚と記録を増やすと何が見つかるか

**箱1本の同じ10問で8枚と60枚を比較**　R2-geo の I4。gained は60枚で新たな候補、both は両方に候補あり。delta_ms は60枚の観測時刻から8枚の観測時刻を引いた値。

[changes.tsv.gz](../reproduce/inventory/box-history/control/changes.tsv.gz) ／ condition=R2-geo、first=eight、second=all ／ [注意点と関連資料](questions.md#box-60)

`python -X utf8 catalog/query.py --example box-60`

<details><summary>10行 × 9列を開く</summary>

|text|state_a|state_b|response|seen_a|seen_b|delta_ms|name_a|name_b|
|---|---|---|---|---|---|---|---|---|
|本を最後に見た場所|unknown|unknown|both|14967|15300|333|本|本|
|棚を最後に見た場所|unknown|unknown|neither|-|-|-|-|-|
|箱を最後に見た場所|unknown|unknown|both|18967|18967|0|箱|箱|
|机を最後に見た場所|confirmed|confirmed|both|16800|16800|0|机|机|
|椅子を最後に見た場所|confirmed|confirmed|both|16800|18033|1233|椅子|椅子|
|キーボードを最後に見た場所|unknown|unknown|gained|-|14233|-|-|キーボード|
|モニターを最後に見た場所|unknown|unknown|both|13000|16267|3267|モニター|モニター|
|引き出しを最後に見た場所|unknown|unknown|both|8467|8467|0|引き出し|引き出し|
|カップを最後に見た場所|unknown|unknown|neither|-|-|-|-|-|
|ボトルを最後に見た場所|unknown|unknown|neither|-|-|-|-|-|

</details>

<a id="anchor-count"></a>

## 末尾の画像だけを使う場合と過去の8枚を残す場合の差は何か

**同じ10問を使って末尾1枚と8枚を比較した16方式**　left_only は最後の1枚だけで返却、right_only は8枚だけで返却。R0は文章中の言及。時刻と親の正答数は含まない。

[pairs.tsv](../reproduce/inventory/box-anchors/pairs.tsv) ／ left=only8、right=first8 ／ [注意点と関連資料](questions.md#anchor-count)

`python -X utf8 catalog/query.py --example anchor-count`

<details><summary>16行 × 9列を開く</summary>

|condition|left|right|questions|both|left_only|right_only|neither|earlier_on_right|
|---|---|---|---|---|---|---|---|---|
|R0-Q|only8|first8|10|1|0|1|8|0|
|R0-G|only8|first8|10|3|0|3|4|0|
|R1-Q|only8|first8|10|0|0|0|10|0|
|R1-G|only8|first8|10|0|0|4|6|0|
|R2-D|only8|first8|10|1|0|5|4|0|
|R2-geo|only8|first8|10|1|0|5|4|0|
|R2-low|only8|first8|10|2|0|4|4|0|
|R2-cap12|only8|first8|10|1|0|5|4|0|
|R3-Q|only8|first8|10|0|0|5|5|0|
|R3-G|only8|first8|10|1|0|5|4|0|
|R4-Q|only8|first8|10|0|0|4|6|0|
|R4-G|only8|first8|10|0|0|3|7|0|
|R6-noD-Q|only8|first8|10|0|0|3|7|0|
|R6-noD-G|only8|first8|10|0|0|3|7|0|
|R6-withD-Q|only8|first8|10|0|0|4|6|0|
|R6-withD-G|only8|first8|10|0|0|3|7|0|

</details>

<a id="track"></a>

## カメラが動いた後も同じ個体として追跡できるか

**同じ物品を含むコマの対**　全個体の比較数に対する正しい接続と、両端で検出した後の継続率を分ける。誤接続と正誤不明の接続も併記する。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/household_tracks/RESULTS.md?plain=1#L11-L16) ／ home-track-L11 11〜16行 ／ [注意点と関連資料](questions.md#track)

`python -X utf8 catalog/query.py --example track`

<details><summary>4行 × 7列を開く</summary>

|コマ列|個体の比較数|両端検出|正しい接続|両端検出後の継続|別個体に接続|接続の正誤が判定不能|
|---|---|---|---|---|---|---|
|近接、33～34ミリ秒|60|43|38|88.4%|0|68|
|保存順の2コマおき、8.7～28.4秒|90|58|10|17.2%|1|33|
|目標15秒、実際は13.766～15.967秒|22|13|2|15.4%|0|9|
|全8コマの時刻順|105|73|42|57.5%|1|85|

</details>

<a id="unbox"></a>

## 箱を開けている動画を横断し、どの包みだったか探せるか

**3本の動画を横断して探す9問**　入力言語と手掛かりを替え、収録だけの一致、時刻の前後1秒、前後3秒の一致を比較する。30コマを事前に選んだ比較とは別に集計する。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/nested_video/RESULTS.md?plain=1#L11-L19) ／ unbox-L11 11〜19行 ／ [注意点と関連資料](questions.md#unbox)

`python -X utf8 catalog/query.py --example unbox`

<details><summary>7行 × 7列を開く</summary>

|入力|収録|±1秒 1位|±1秒 上位3件|±1秒 上位10件|±3秒 上位3件|±3秒 上位10件|
|---|---|---|---|---|---|---|
|日本語原文|4|0|0|0|1|1|
|日本語の言い換え|3|0|0|0|0|1|
|英訳|6|0|1|3|2|3|
|時刻の早い順|3|0|0|0|0|0|
|時刻の遅い順|3|0|0|0|0|0|
|各収録の中間に近い順|3|0|0|0|0|0|
|画像のハッシュ順|3|0|0|0|0|1|

</details>

<a id="requery"></a>

## 質問が来た時に再度画像を見る価値があるか

**箱を最後に見た場所の照会**　I6とI6-Dは同じ570枚で、形式合格、候補あり、処理時間を見比べる。I5は末尾の150枚だけを見た。すべて一つの動画の同じ質問で、位置の正否は未判定。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/reproduce/inventory/requery/README.md?plain=1#L44-L51) ／ requery-L44 44〜51行 ／ [注意点と関連資料](questions.md#requery)

`python -X utf8 catalog/query.py --example requery`

<details><summary>6行 × 9列を開く</summary>

|方式|調べたコマ|形式合格|不正|上限終了|候補あり|親を返したコマ|最後の候補の映像時刻（秒）|要求時間の合計（秒）|
|---|---|---|---|---|---|---|---|---|
|I5-Q|150|60|90|0|60|60|18.333|532.267|
|I5-G|150|45|105|0|24|24|15.233|480.375|
|I6-Q|570|222|348|0|222|222|18.333|1,993.546|
|I6-G|570|49|521|0|28|24|15.233|1,977.508|
|I6-D-Q|570|9|559|2|9|9|16.100|2,665.333|
|I6-D-G|570|58|512|0|3|0|9.367|2,135.983|

</details>

<a id="single-history"></a>

## 動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か

**TUM 6収録で各1枚から全履歴に増やした2条件**　before と after は候補のある問数。after_only は新たに得た問数。from_new_frame は追加のコマを先頭の根拠に使った問数。

[history-summary.tsv](../reproduce/inventory/k2-detection/tum/history-summary.tsv) ／ level=I4 ／ [注意点と関連資料](questions.md#single-history)

`python -X utf8 catalog/query.py --example single-history`

<details><summary>2行 × 9列を開く</summary>

|prior|condition|questions|before|after|both|before_only|after_only|from_new_frame|
|---|---|---|---|---|---|---|---|---|
|tum|R2-D|60|15|43|15|0|28|43|
|tum|R2-geo|60|15|43|15|0|28|43|

</details>

<a id="add-frames"></a>

## 毎秒の記録に変化の大きい時点を加えると何秒新しくなるか

**机の収録の10問で毎秒抽出とK2を比べた結果**　両側に候補がある場合だけ delta_ms を算出。before と after はコマと枠のID。changed_top には時刻が同じでも別の枠になった場合が入る。

[paired.tsv.gz](../reproduce/inventory/k2-detection/tum/paired.tsv.gz) ／ level=I4、clip=freiburg1_desk、left=R2-D、right=R2-D、left_sample=K0、right_sample=K2 ／ [注意点と関連資料](questions.md#add-frames)

`python -X utf8 catalog/query.py --example add-frames`

<details><summary>10行 × 6列を開く</summary>

|text|before|after|outcome|delta_ms|changed_top|
|---|---|---|---|---|---|
|本を最後に見た場所|freiburg1_desk:00000600.n7|freiburg1_desk:00000612.n8|both|400|1|
|棚を最後に見た場所|-|-|neither|-|0|
|箱を最後に見た場所|freiburg1_desk:00000570.n10|freiburg1_desk:00000612.n9|both|1400|1|
|机を最後に見た場所|freiburg1_desk:00000540.n4|freiburg1_desk:00000540.n4|both|0|0|
|椅子を最後に見た場所|freiburg1_desk:00000480.n3|freiburg1_desk:00000493.n9|both|433|1|
|キーボードを最後に見た場所|freiburg1_desk:00000570.n1|freiburg1_desk:00000595.n1|both|833|1|
|モニターを最後に見た場所|freiburg1_desk:00000600.n3|freiburg1_desk:00000612.n5|both|400|1|
|引き出しを最後に見た場所|-|-|neither|-|0|
|カップを最後に見た場所|-|-|neither|-|0|
|ボトルを最後に見た場所|-|freiburg1_desk:00000493.n10|right_only|-|0|

</details>

<a id="dino-floor"></a>

## DINOのしきい値を下げると探せる候補と確定件数はどう変わるか

**同じ1,185枚で候補数と状態を比べる4条件**　returned は候補がある問数。confirmed は検索規則が確定とした問数。unknown_with_candidate は未確定でも候補が残る問数。

[sampling.tsv](../reproduce/inventory/k2-detection/tum/sampling.tsv) ／ level=I4、sample=K2 ／ [注意点と関連資料](questions.md#dino-floor)

`python -X utf8 catalog/query.py --example dino-floor`

<details><summary>4行 × 9列を開く</summary>

|condition|frames|boxes|questions|returned|confirmed|ambiguous|unknown|unknown_with_candidate|
|---|---|---|---|---|---|---|---|---|
|R2-D|1185|14156|60|43|11|4|45|28|
|R2-cap12|1185|11945|60|43|11|2|47|30|
|R2-geo|1185|14156|60|43|11|4|45|28|
|R2-low|1185|21595|60|51|11|7|42|33|

</details>

<a id="dino-parent"></a>

## 検出枠の位置だけで推定した親は何問の検索に現れるか

**TUMの検出枠と幾何関係を集計した4条件**　with_parent は推定関係を持つ画像数、edges は延べ関係数。質問で採用された親は sampling の with_parent で別に集計。

[methods.tsv](../reproduce/inventory/k2-detection/tum/methods.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#dino-parent)

`python -X utf8 catalog/query.py --example dino-parent`

<details><summary>4行 × 7列を開く</summary>

|condition|frames|with_container|with_parent|objects|small|edges|
|---|---|---|---|---|---|---|
|R2-D|1185|782|0|14156|5351|0|
|R2-cap12|1185|707|0|11945|4142|0|
|R2-geo|1185|782|520|14156|5351|1221|
|R2-low|1185|978|0|21595|8675|0|

</details>

<a id="cut-time"></a>

## 後から撮った映像が、それ以前の物探しに影響するか

**14収録の途中3時点、各30問**　R2-geo・I4・順位統合。同じ10問を各3回尋ねた。以前の先頭が外れた場合と追加が先頭になった場合は重なり得る。

[clip.tsv](../reproduce/inventory/deadlines/clip.tsv) ／ condition=R2-geo、level=I4、ranker=fusion ／ [注意点と関連資料](questions.md#cut-time)

`python -X utf8 catalog/query.py --example cut-time`

<details><summary>14行 × 9列を開く</summary>

|clip|questions|both|changed_top|later|earlier|from_added|removed_shared|both_shared_changed|
|---|---|---|---|---|---|---|---|---|
|ego_3c98e43f3b38|30|30|9|7|2|9|0|0|
|ego_548ffd5a1110|30|30|0|0|0|0|0|0|
|ego_5bfeca930b5b|30|30|9|3|6|1|8|0|
|ego_6f90e1a282fc|30|30|17|11|6|10|0|7|
|ego_7115c084e3af|30|30|15|13|2|14|0|1|
|ego_98db41049fc1|30|30|3|2|1|2|0|1|
|ego_f050810aa8ba|30|30|10|8|2|5|3|2|
|ego_f537360837b8|30|30|5|5|0|5|0|0|
|freiburg1_desk|30|30|14|12|2|6|3|5|
|freiburg1_desk2|30|30|6|5|1|6|0|0|
|freiburg2_desk|30|30|6|2|4|3|0|3|
|freiburg3_cabinet|30|30|4|4|0|3|0|1|
|freiburg3_cabinet_validation|30|30|8|8|0|8|0|0|
|freiburg3_long_office_household|30|30|6|3|3|1|4|1|

</details>

<a id="cut-shared"></a>

## 両方に残るコマ同士でも順位は変わるか

**両方式に残るコマ間で先頭が替わった21問**　選び直した側の時刻から対照の時刻を引いた値が delta_ms。負なら先頭の観測は古くなった。

[questions.tsv.gz](../reproduce/inventory/deadlines/questions.tsv.gz) ／ condition=R2-geo、level=I4、ranker=fusion、transition=shared_shared ／ [注意点と関連資料](questions.md#cut-shared)

`python -X utf8 catalog/query.py --example cut-shared`

<details><summary>21行 × 7列を開く</summary>

|clip|text|at_ms|before|after|delta_ms|tie_either|
|---|---|---|---|---|---|---|
|freiburg1_desk|引き出しを最後に見た場所|5100|freiburg1_desk:00000090.n8|freiburg1_desk:00000069.n4|-700|0|
|freiburg1_desk|カップを最後に見た場所|5100|freiburg1_desk:00000090.n12|freiburg1_desk:00000066.n7|-800|0|
|freiburg1_desk|モニターを最後に見た場所|10200|freiburg1_desk:00000030.n1|freiburg1_desk:00000271.n4|8033|0|
|freiburg1_desk|引き出しを最後に見た場所|10200|freiburg1_desk:00000090.n8|freiburg1_desk:00000144.n9|1800|0|
|freiburg1_desk|引き出しを最後に見た場所|15300|freiburg1_desk:00000090.n8|freiburg1_desk:00000318.n3|7600|0|
|freiburg2_desk|椅子を最後に見た場所|24700|freiburg2_desk:00000728.n3|freiburg2_desk:00000720.n3|-267|0|
|freiburg2_desk|モニターを最後に見た場所|24700|freiburg2_desk:00000653.n1|freiburg2_desk:00000143.n3|-17000|0|
|freiburg2_desk|机を最後に見た場所|49400|freiburg2_desk:00001470.n2|freiburg2_desk:00000851.n9|-20633|0|
|freiburg3_long_office_household|棚を最後に見た場所|64599|freiburg3_long_office_household:00000195.n12|freiburg3_long_office_household:00000321.n17|4200|1|
|freiburg3_cabinet|キーボードを最後に見た場所|19100|freiburg3_cabinet:00000197.n7|freiburg3_cabinet:00000381.n8|6133|0|
|ego_7115c084e3af|引き出しを最後に見た場所|4741|ego_7115c084e3af:00000120.n2|ego_7115c084e3af:00000060.n3|-2000|0|
|ego_98db41049fc1|箱を最後に見た場所|11241|ego_98db41049fc1:00000314.n5|ego_98db41049fc1:00000120.n6|-6467|0|
|ego_f050810aa8ba|引き出しを最後に見た場所|12483|ego_f050810aa8ba:00000360.n5|ego_f050810aa8ba:00000374.n3|467|0|
|ego_f050810aa8ba|箱を最後に見た場所|18724|ego_f050810aa8ba:00000360.n5|ego_f050810aa8ba:00000449.n9|2967|0|
|ego_6f90e1a282fc|キーボードを最後に見た場所|7825|ego_6f90e1a282fc:00000031.n2|ego_6f90e1a282fc:00000150.n3|3967|0|
|ego_6f90e1a282fc|カップを最後に見た場所|7825|ego_6f90e1a282fc:00000023.n1|ego_6f90e1a282fc:00000180.n6|5233|0|
|ego_6f90e1a282fc|ボトルを最後に見た場所|7825|ego_6f90e1a282fc:00000056.n3|ego_6f90e1a282fc:00000180.n6|4133|0|
|ego_6f90e1a282fc|椅子を最後に見た場所|15650|ego_6f90e1a282fc:00000390.n1|ego_6f90e1a282fc:00000361.n3|-967|0|
|ego_6f90e1a282fc|キーボードを最後に見た場所|15650|ego_6f90e1a282fc:00000390.n16|ego_6f90e1a282fc:00000375.n10|-500|0|
|ego_6f90e1a282fc|モニターを最後に見た場所|15650|ego_6f90e1a282fc:00000390.n3|ego_6f90e1a282fc:00000018.n2|-12400|0|
|ego_6f90e1a282fc|キーボードを最後に見た場所|23475|ego_6f90e1a282fc:00000390.n16|ego_6f90e1a282fc:00000375.n10|-500|0|

</details>

<a id="cut-ties"></a>

## 文と画像で先頭が替わるとき、首位の同点はどの程度あるか

**親を推定した同じ延べ420問の順位付け4方式**　tie_either は先頭が変わり、片側以上で首位同点があった件数。候補なし同士は先頭一致に含めない。

[pooled.tsv](../reproduce/inventory/deadlines/pooled.tsv) ／ condition=R2-geo、level=I4 ／ [注意点と関連資料](questions.md#cut-ties)

`python -X utf8 catalog/query.py --example cut-ties`

<details><summary>4行 × 8列を開く</summary>

|ranker|questions|both|control_only|causal_only|neither|changed_top|tie_either|
|---|---|---|---|---|---|---|---|
|e5|420|420|0|0|0|81|52|
|fusion|420|420|0|0|0|112|1|
|lexical|420|253|0|7|160|91|23|
|siglip|420|420|0|0|0|77|3|

</details>

<a id="trial-q"></a>

## 合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか

**Qwenの直接生成。全体と8場面**　visible は物品区間数、position は検出、named は名前も一致、both は同じコマに親も対応、edge は親と関係の一致。

[graphs.tsv](../reproduce/inventory/diagram-trials/Q/graphs.tsv) ／ condition=R1-Q ／ [注意点と関連資料](questions.md#trial-q)

`python -X utf8 catalog/query.py --example trial-q`

<details><summary>9行 × 11列を開く</summary>

|scene|title|visible|valid|nonempty|unavailable|miss|position|named|both|edge|
|---|---|---|---|---|---|---|---|---|---|---|
|all|全体|388|224|191|0|248|140|116|98|0|
|s01|棚|36|26|22|0|19|17|11|13|0|
|s02|多物体の箱|60|30|30|0|15|45|36|45|0|
|s03|部屋|36|34|22|0|14|22|13|0|0|
|s04|机|48|17|5|0|48|0|0|0|0|
|s05|本棚|72|32|28|0|72|0|0|0|0|
|s06|倉庫ラック|72|28|28|0|46|26|26|26|0|
|s07|複数箱|40|30|30|0|26|14|14|8|0|
|s08|多段収納|24|27|26|0|8|16|16|6|0|

</details>

<a id="trial-pair"></a>

## DINOとQwenは合成図で同じ物品を見つけているか

**しきい値0.20のDINOとQwen単体。2範囲と3指標**　両方で正常なコマに絞ると延べ数 exposures が減る。left はDINOのみ、right はQwenのみ。

[pairs.tsv](../reproduce/inventory/diagram-trials/Q/pairs.tsv) ／ first=R2-low、second=R1-Q ／ [注意点と関連資料](questions.md#trial-pair)

`python -X utf8 catalog/query.py --example trial-pair`

<details><summary>6行 × 8列を開く</summary>

|scope|metric|intervals|exposures|both|left|right|neither|
|---|---|---|---|---|---|---|---|
|all|position|388|4656|56|57|84|191|
|all|named|388|4656|0|0|116|272|
|all|edge|388|4656|0|0|0|388|
|joint|position|388|3144|55|55|85|193|
|joint|named|388|3144|0|0|116|272|
|joint|edge|388|3144|0|0|0|388|

</details>

<a id="trial-words"></a>

## 説明文に物品名が含まれることと、特定の場所を指せることはどの程度違うか

**説明文にある物品名の部分一致。全体と8場面**　exposures は物品とコマの組、usable は説明の生成に成功した組、mentions は名称を含む組。

[caption-names.tsv](../reproduce/inventory/diagram-trials/Q/caption-names.tsv) ／ condition=R0-Q ／ [注意点と関連資料](questions.md#trial-words)

`python -X utf8 catalog/query.py --example trial-words`

<details><summary>9行 × 8列を開く</summary>

|scene|title|exposures|usable|failed|mentions|frames_with_name|distinct_names|
|---|---|---|---|---|---|---|---|
|all|全体|4656|4524|132|4181|183|72|
|s01|棚|432|396|36|396|22|11|
|s02|多物体の箱|720|720|0|720|24|11|
|s03|部屋|432|432|0|432|24|11|
|s04|机|576|552|24|552|23|11|
|s05|本棚|864|792|72|521|22|19|
|s06|倉庫ラック|864|864|0|828|23|36|
|s07|複数箱|480|480|0|480|24|12|
|s08|多段収納|288|288|0|252|21|11|

</details>

<a id="trial-gate"></a>

## 検索で一致しなかったのは、必要なコマの処理失敗が原因か

**合成図の全体と質問10種類**　joint は両方式で採点できた質問。neither は双方不正解、neither_ready は両方とも採点不可。

[search-pairs.tsv](../reproduce/inventory/diagram-trials/Q/search-pairs.tsv) ／ first=R1-Q、second=R2-D ／ [注意点と関連資料](questions.md#trial-gate)

`python -X utf8 catalog/query.py --example trial-gate`

<details><summary>11行 × 10列を開く</summary>

|family|questions|joint|both|first_only|second_only|neither|only_first_ready|only_second_ready|neither_ready|
|---|---|---|---|---|---|---|---|---|---|
|all|80|67|0|0|0|67|0|13|0|
|q01|8|7|0|0|0|7|0|1|0|
|q02|8|6|0|0|0|6|0|2|0|
|q03|8|6|0|0|0|6|0|2|0|
|q04|8|7|0|0|0|7|0|1|0|
|q05|8|7|0|0|0|7|0|1|0|
|q06|8|7|0|0|0|7|0|1|0|
|q07|8|7|0|0|0|7|0|1|0|
|q08|8|5|0|0|0|5|0|3|0|
|q09|8|8|0|0|0|8|0|0|0|
|q10|8|7|0|0|0|7|0|1|0|

</details>

<a id="trial-g"></a>

## 同じ288枚でGemmaとQwenのどちらがどの場面の物品を拾えたか

**Gemma単体の全体と8場面**　visible が対象の区間、position が位置、named が名前も合った区間数。valid はコマ数で同じ分母ではない。

[graphs.tsv](../reproduce/inventory/diagram-trials/G/graphs.tsv) ／ condition=R1-G ／ [注意点と関連資料](questions.md#trial-g)

`python -X utf8 catalog/query.py --example trial-g`

<details><summary>9行 × 10列を開く</summary>

|scene|title|visible|valid|nonempty|with_edges|position|named|both|edge|
|---|---|---|---|---|---|---|---|---|---|
|all|全体|388|261|240|239|246|174|2|0|
|s01|棚|36|36|25|25|30|26|0|0|
|s02|多物体の箱|60|34|34|34|46|33|0|0|
|s03|部屋|36|31|31|31|28|27|0|0|
|s04|机|48|33|26|26|40|34|2|0|
|s05|本棚|72|32|31|31|7|1|0|0|
|s06|倉庫ラック|72|36|36|36|72|36|0|0|
|s07|複数箱|40|25|23|22|9|3|0|0|
|s08|多段収納|24|34|34|34|14|14|0|0|

</details>

<a id="trial-overlap"></a>

## Qwenが見つけた物をGemmaもすべて見つけたか

**QwenとGemmaの直接生成。全区間と共通のコマで3指標**　left がQwenだけ、right がGemmaだけの一致。両方が正常なコマは通常物品の延べ2,862件。

[pairs.tsv](../reproduce/inventory/diagram-trials/G/pairs.tsv) ／ first=R1-Q、second=R1-G ／ [注意点と関連資料](questions.md#trial-overlap)

`python -X utf8 catalog/query.py --example trial-overlap`

<details><summary>6行 × 8列を開く</summary>

|scope|metric|intervals|exposures|both|left|right|neither|
|---|---|---|---|---|---|---|---|
|all|position|388|4656|107|33|139|109|
|all|named|388|4656|52|64|122|150|
|all|edge|388|4656|0|0|0|388|
|joint|position|388|2862|96|32|122|138|
|joint|named|388|2862|40|64|97|187|
|joint|edge|388|2862|0|0|0|388|

</details>

<a id="trial-edges"></a>

## 3,308本の関係を出しても、なぜ正しい親子関係が残らなかったのか

**Gemmaの出力した関係を台本の枠に対応させた内訳**　neither は両端とも未対応、source_only と target_only は片方だけ対応。reversed は台本の親子と逆向き。

[edge-sources.tsv](../reproduce/inventory/diagram-trials/G/edge-sources.tsv) ／ condition=R1-G ／ [注意点と関連資料](questions.md#trial-edges)

`python -X utf8 catalog/query.py --example trial-edges`

<details><summary>9行 × 11列を開く</summary>

|scene|title|valid|edges|neither|source_only|target_only|other_pair|reversed|wrong_relation|correct|
|---|---|---|---|---|---|---|---|---|---|---|
|all|全体|261|3308|1989|288|590|439|1|1|0|
|s01|棚|36|375|183|51|67|74|0|0|0|
|s02|多物体の箱|34|495|291|74|65|65|0|0|0|
|s03|部屋|31|477|290|46|96|45|0|0|0|
|s04|机|33|407|162|51|116|76|1|1|0|
|s05|本棚|32|498|471|21|0|6|0|0|0|
|s06|倉庫ラック|36|512|129|26|202|155|0|0|0|
|s07|複数箱|25|329|303|14|10|2|0|0|0|
|s08|多段収納|34|215|160|5|34|16|0|0|0|

</details>

<a id="trial-parent"></a>

## 物品を見つけても、収納先の枠がなくて関係をつなげない例は多いか

**台本の物品と親がなぜ結び付かなかったか**　expected は必要な組の延べ数。both は両方の枠がそろった数で、no_link 以降の列の合計。

[edge-losses.tsv](../reproduce/inventory/diagram-trials/G/edge-losses.tsv) ／ condition=R1-G ／ [注意点と関連資料](questions.md#trial-parent)

`python -X utf8 catalog/query.py --example trial-parent`

<details><summary>9行 × 12列を開く</summary>

|scene|title|expected|unavailable|item_missing|parent_missing|both|no_link|reversed|wrong_relation|conflict|correct|
|---|---|---|---|---|---|---|---|---|---|---|---|
|all|全体|4656|398|3458|798|2|1|0|1|0|0|
|s01|棚|432|0|294|138|0|0|0|0|0|0|
|s02|多物体の箱|720|60|551|109|0|0|0|0|0|0|
|s03|部屋|432|90|247|95|0|0|0|0|0|0|
|s04|机|576|24|433|117|2|1|0|1|0|0|
|s05|本棚|864|0|857|7|0|0|0|0|0|0|
|s06|倉庫ラック|864|0|588|276|0|0|0|0|0|0|
|s07|複数箱|480|200|263|17|0|0|0|0|0|0|
|s08|多段収納|288|24|225|39|0|0|0|0|0|0|

</details>

<a id="trial-dino-q"></a>

## QwenとGemmaの枠にDINOの枠を追加すると、Qwenは物品を多く見つけるか

**名前と位置が一致した区間の増減**　all_diff は全コマでの追加後と追加前の差。joint_diff は両方が有効な同じコマでの差。exclusive_a により差が縮んだ場所を追う。

[dino-scenes.tsv](../reproduce/inventory/diagram-trials/verifyQ/dino-scenes.tsv) ／ metric=named ／ [注意点と関連資料](questions.md#trial-dino-q)

`python -X utf8 catalog/query.py --example trial-dino-q`

<details><summary>9行 × 11列を開く</summary>

|scene|intervals|joint|all_a|all_b|all_diff|joint_a|joint_b|joint_diff|exclusive_a|exclusive_b|
|---|---|---|---|---|---|---|---|---|---|---|
|all|388|388|178|147|-31|149|147|-2|29|0|
|s01|36|36|27|24|-3|27|24|-3|0|0|
|s02|60|60|44|44|0|44|44|0|0|0|
|s03|36|36|32|31|-1|32|31|-1|0|0|
|s04|48|48|25|25|0|25|25|0|0|0|
|s05|72|72|1|1|0|1|1|0|0|0|
|s06|72|72|26|0|-26|0|0|0|26|0|
|s07|40|40|4|1|-3|1|1|0|3|0|
|s08|24|24|19|21|2|19|21|2|0|0|

</details>

<a id="trial-choices-q"></a>

## DINOの枠は何枚で増え、Qwenは物品と親の枠を残せたか

**DINOの追加と再判定で親子の枠が変わった数**　aが追加前、bが追加後。allにほかの行を足さず、failed、pair、both、edgeの順に確認。

[dino-effect.tsv](../reproduce/inventory/diagram-trials/verifyQ/dino-effect.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#trial-choices-q)

`python -X utf8 catalog/query.py --example trial-choices-q`

<details><summary>4行 × 11列を開く</summary>

|category|frames|extra|failed_a|pair_a|both_a|edge_a|failed_b|pair_b|both_b|edge_b|
|---|---|---|---|---|---|---|---|---|---|---|
|all|288|636|4|337|255|0|19|369|196|0|
|blocked|85|0|0|0|0|0|0|0|0|0|
|unchanged|18|0|0|2|2|0|0|2|2|0|
|added|185|636|4|335|253|0|19|367|194|0|

</details>

<a id="trial-loss-q"></a>

## 再判定の前から物品の候補がなかったのか、Qwenが採用しなかったのか

**Qwenによる再判定で物品を記録できなかった段階**　upstream_failed から named までの合計が objects。both_possible 以降の親子関係の列は合算しない。

[candidate-losses.tsv](../reproduce/inventory/diagram-trials/verifyQ/candidate-losses.tsv) ／ scene=all ／ [注意点と関連資料](questions.md#trial-loss-q)

`python -X utf8 catalog/query.py --example trial-loss-q`

<details><summary>4行 × 10列を開く</summary>

|condition|objects|upstream_failed|empty|no_overlap|generation_failed|dropped|unassigned|wrong_name|named|
|---|---|---|---|---|---|---|---|---|---|
|R3-Q|4656|0|946|3597|0|41|2|58|12|
|R4-Q|4656|1512|0|2809|14|10|3|125|183|
|R6-noD-Q|4656|1794|0|2185|40|35|4|229|369|
|R6-withD-Q|4656|1794|0|2154|137|16|3|242|310|

</details>

<a id="trial-r4-q"></a>

## Qwenの再判定で親子関係が正しくても物品名が違う例はあるか

**QwenとDINOの候補をQwenで再判定した8場面**　position、named、both、edge は異なる条件で数えた区間。both は同一コマに両方の枠あり。

[graphs.tsv](../reproduce/inventory/diagram-trials/verifyQ/graphs.tsv) ／ condition=R4-Q ／ [注意点と関連資料](questions.md#trial-r4-q)

`python -X utf8 catalog/query.py --example trial-r4-q`

<details><summary>9行 × 10列を開く</summary>

|scene|title|visible|valid|nonempty|with_edges|position|named|both|edge|
|---|---|---|---|---|---|---|---|---|---|
|all|全体|388|220|168|148|143|113|91|1|
|s01|棚|36|26|22|21|25|14|20|0|
|s02|多物体の箱|60|30|27|27|45|36|45|1|
|s03|部屋|36|34|22|19|23|13|0|0|
|s04|机|48|17|5|5|0|0|0|0|
|s05|本棚|72|31|29|28|0|0|0|0|
|s06|倉庫ラック|72|28|22|22|26|26|26|0|
|s07|複数箱|40|30|25|19|14|14|0|0|
|s08|多段収納|24|24|16|7|10|10|0|0|

</details>

<a id="trial-caps-q"></a>

## Qwenの出力が4,096トークンより短いのに打ち切られたのはなぜか

**モデルの生成上限と入力を含む上限**　truncated は output、context、both の合計。fit_below_max は入力により生成できる長さが4,096を下回った回数。

[limits.tsv](../reproduce/inventory/diagram-trials/verifyQ/limits.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#trial-caps-q)

`python -X utf8 catalog/query.py --example trial-caps-q`

<details><summary>4行 × 10列を開く</summary>

|condition|calls|max_prompt|max_generation|fit_below_max|truncated|output|context|both|context_seconds|
|---|---|---|---|---|---|---|---|---|---|
|R3-Q|244|1981|598|0|0|0|0|0|0|
|R4-Q|224|3088|4096|0|1|1|0|0|0|
|R6-noD-Q|191|4209|4096|4|4|1|3|0|197.979752|
|R6-withD-Q|203|4388|4096|6|16|10|6|0|382.761216|

</details>

<a id="view-top"></a>

## 3Dの棚、箱、部屋、机などで、最初の候補に目当ての物品が来る方式はどれか

**個別物品120問の1位と3位までの一致**　item_1、item_3 は上位1件と3件で物品が合った数。when_1 は最終目撃の質問で時点も要求、exact_1 は正しい全経路も要求する。

[summary.tsv](../reproduce/inventory/render-v1/refine/summary.tsv) ／ scene=all、form=queries、level=4、group=identity ／ [注意点と関連資料](questions.md#view-top)

`python -X utf8 catalog/query.py --example view-top`

<details><summary>14行 × 11列を開く</summary>

|condition|n|item_1|item_3|when_1|when_3|exact_1|exact_3|offered|unknown|upstream|
|---|---|---|---|---|---|---|---|---|---|---|
|R2-D|120|11|18|11|18|0|0|25|95|0|
|R2-geo|120|11|17|11|17|0|0|25|95|0|
|R2-low|120|7|14|7|14|0|0|30|90|0|
|R2-cap12|120|12|14|12|14|0|0|20|100|0|
|R1-Q|120|0|0|0|0|0|0|0|120|94|
|R1-G|120|14|14|13|13|0|0|14|106|118|
|R3-Q|120|8|12|8|12|0|0|16|104|11|
|R3-G|120|8|11|8|11|0|0|15|105|93|
|R4-Q|120|8|12|8|12|0|0|13|107|99|
|R4-G|120|3|3|3|3|0|0|14|106|118|
|R6-noD-Q|120|7|7|7|7|0|0|7|113|120|
|R6-noD-G|120|7|7|7|7|0|0|7|113|120|
|R6-withD-Q|120|3|4|3|4|0|0|9|111|120|
|R6-withD-G|120|3|3|3|3|0|0|8|112|120|

</details>

<a id="view-detect"></a>

## DINOの設定や再判定で見つかる物品が増えると、検索の1位も増えるか

**画素が見える延べ1,906件で物品の位置が合った数**　visible は見えた物品とコマの組。eligible は処理に成功した組、hits は一致数、ever_hit は同じ個体で一度でも一致。

[observations.tsv](../reproduce/inventory/render-v1/refine/observations.tsv) ／ scene=all、role=item、metric=box ／ [注意点と関連資料](questions.md#view-detect)

`python -X utf8 catalog/query.py --example view-detect`

<details><summary>14行 × 6列を開く</summary>

|condition|visible|eligible|hits|instances|ever_hit|
|---|---|---|---|---|---|
|R2-D|1906|1906|761|456|283|
|R2-geo|1906|1906|761|456|283|
|R2-low|1906|1906|1193|456|368|
|R2-cap12|1906|1906|487|456|201|
|R1-Q|1906|1108|32|456|27|
|R1-G|1906|288|211|456|102|
|R3-Q|1906|1789|608|456|251|
|R3-G|1906|1116|346|456|168|
|R4-Q|1906|991|363|456|184|
|R4-G|1906|233|194|456|91|
|R6-noD-Q|1906|251|189|456|100|
|R6-noD-G|1906|251|197|456|99|
|R6-withD-Q|1906|213|188|456|99|
|R6-withD-G|1906|196|172|456|83|

</details>

<a id="view-blocked"></a>

## 3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか

**候補の再判定8方式での処理の内訳**　blocked と empty_input はモデル呼び出しなし。calls に含まれる失敗は truncated、invalid。候補を一つも選ばなかった応答は empty_answer。

[calls.tsv](../reproduce/inventory/render-v1/refine/calls.tsv) ／ scene=all ／ [注意点と関連資料](questions.md#view-blocked)

`python -X utf8 catalog/query.py --example view-blocked`

<details><summary>8行 × 12列を開く</summary>

|condition|frames|blocked|empty_input|calls|empty_answer|with_nodes|truncated|invalid|offered|kept|seconds|
|---|---|---|---|---|---|---|---|---|---|---|---|
|R3-Q|144|0|0|144|3|136|5|0|2068|1690|1867.177|
|R3-G|144|0|0|144|0|82|3|59|2068|905|2090.92|
|R4-Q|144|68|0|76|4|67|5|0|1245|856|1084.163|
|R4-G|144|114|0|30|0|26|2|2|766|574|724.824|
|R6-noD-Q|144|125|0|19|1|18|0|0|249|237|198.749|
|R6-noD-G|144|125|0|19|0|19|0|0|249|244|306.601|
|R6-withD-Q|144|125|0|19|0|17|2|0|604|470|541.084|
|R6-withD-G|144|125|0|19|0|15|2|2|604|408|575.185|

</details>

<a id="view-path"></a>

## 物品が1位で見つかるのに、部屋から収納先までの完全な経路が出ないのはなぜか

**検索の完全一致に必要な条件を満たす質問数**　possible_mask は台本とマスクだけで全階層が見えるかを先に数える。visible 以降は累積条件。all_boxes は全部の枠、valid_path は関係も正しい場合。

[prerequisites.tsv](../reproduce/inventory/render-v1/refine/prerequisites.tsv) ／ scene=all ／ [注意点と関連資料](questions.md#view-path)

`python -X utf8 catalog/query.py --example view-path`

<details><summary>14行 × 12列を開く</summary>

|condition|questions|possible_mask|visible|processed|box|kind|complete_masks|all_boxes|valid_path|ranked|top1|
|---|---|---|---|---|---|---|---|---|---|---|---|
|R2-D|120|117|120|120|93|27|26|0|0|0|0|
|R2-geo|120|117|120|120|93|27|26|0|0|0|0|
|R2-low|120|117|120|120|104|24|23|0|0|0|0|
|R2-cap12|120|117|120|120|84|23|23|0|0|0|0|
|R1-Q|120|117|120|97|10|3|3|0|0|0|0|
|R1-G|120|117|120|41|36|16|16|0|0|0|0|
|R3-Q|120|117|120|118|90|20|20|0|0|0|0|
|R3-G|120|117|120|93|64|16|16|0|0|0|0|
|R4-Q|120|117|120|95|69|15|15|0|0|0|0|
|R4-G|120|117|120|34|32|8|8|0|0|0|0|
|R6-noD-Q|120|117|120|30|29|9|9|0|0|0|0|
|R6-noD-G|120|117|120|30|29|9|9|0|0|0|0|
|R6-withD-Q|120|117|120|27|27|7|7|0|0|0|0|
|R6-withD-G|120|117|120|23|23|5|5|0|0|0|0|

</details>

<a id="view-parent"></a>

## 最上位の部屋を除き、机や箱などの直接の収納先だけなら分かるか

**第1候補で直接の親と上位経路を区別した結果**　has_item は物品と必要な時点が一致。has_parent は親の枠、right_parent は向きと種類も一意に一致。right_all は部屋までを要求する。

[parent-scope.tsv](../reproduce/inventory/render-v1/refine/parent-scope.tsv) ／ scene=all、mode=first ／ [注意点と関連資料](questions.md#view-parent)

`python -X utf8 catalog/query.py --example view-parent`

<details><summary>14行 × 10列を開く</summary>

|condition|questions|has_item|has_parent|has_inner|has_room|has_all|right_parent|right_inner|right_all|
|---|---|---|---|---|---|---|---|---|---|
|R2-D|120|11|6|6|2|0|0|0|0|
|R2-geo|120|11|6|6|2|0|0|0|0|
|R2-low|120|7|2|2|3|0|0|0|0|
|R2-cap12|120|12|8|8|2|0|0|0|0|
|R1-Q|120|0|0|0|0|0|0|0|0|
|R1-G|120|13|7|6|0|0|0|0|0|
|R3-Q|120|8|5|5|2|0|1|1|0|
|R3-G|120|8|5|5|2|0|0|0|0|
|R4-Q|120|8|5|5|2|0|1|1|0|
|R4-G|120|3|3|3|0|0|0|0|0|
|R6-noD-Q|120|7|1|0|0|0|0|0|0|
|R6-noD-G|120|7|1|0|0|0|0|0|0|
|R6-withD-Q|120|3|3|3|0|0|1|1|0|
|R6-withD-G|120|3|3|3|0|0|0|0|0|

</details>

<a id="view-last"></a>

## 最後に直接見えた時点と、それより前の正しい物品の画像を区別できるか

**Gemma単体での全体と8場面の時点の違い**　item_1 と when_1 の差を見て、questions.tsv.gz で task=last かつ同じ質問を調べる。

[summary.tsv](../reproduce/inventory/render-v1/refine/summary.tsv) ／ condition=R1-G、form=queries、level=4、group=identity ／ [注意点と関連資料](questions.md#view-last)

`python -X utf8 catalog/query.py --example view-last`

<details><summary>9行 × 7列を開く</summary>

|scene|n|item_1|when_1|item_3|when_3|exact_1|
|---|---|---|---|---|---|---|
|all|120|14|13|14|13|0|
|bookshelf|15|3|3|3|3|0|
|box|15|0|0|0|0|0|
|boxes|15|0|0|0|0|0|
|desk|15|4|4|4|4|0|
|nested|15|0|0|0|0|0|
|room|15|7|6|7|6|0|
|shelf|15|0|0|0|0|0|
|warehouse|15|0|0|0|0|0|

</details>

<a id="view-contents"></a>

## 3Dの質問で箱の中身を過不足なく返せたか。入れ子と直下を分けて調べたい

**中身の質問48問の回答と完全一致**　offered は提案した質問数。set_top1 は先頭、set_any は候補中に正しい一覧がある質問数。upstream は少なくとも1コマの処理が失敗した質問数。

[summary.tsv](../reproduce/inventory/render-v1/refine/summary.tsv) ／ scene=all、form=queries、level=4、group=sets ／ [注意点と関連資料](questions.md#view-contents)

`python -X utf8 catalog/query.py --example view-contents`

<details><summary>14行 × 8列を開く</summary>

|condition|n|set_top1|set_any|offered|unknown|unavailable|upstream|
|---|---|---|---|---|---|---|---|
|R2-D|48|0|0|6|42|0|0|
|R2-geo|48|0|0|6|42|0|0|
|R2-low|48|0|0|6|42|0|0|
|R2-cap12|48|0|0|6|42|0|0|
|R1-Q|48|0|0|0|48|0|37|
|R1-G|48|0|0|2|46|0|47|
|R3-Q|48|0|0|9|39|0|4|
|R3-G|48|0|0|5|43|0|36|
|R4-Q|48|0|0|6|42|0|39|
|R4-G|48|0|0|4|44|0|47|
|R6-noD-Q|48|0|0|1|47|0|48|
|R6-noD-G|48|0|0|0|48|0|48|
|R6-withD-Q|48|0|0|2|46|0|48|
|R6-withD-G|48|0|0|2|46|0|48|

</details>

<a id="camera-angle"></a>

## 倉庫のコンテナを別方向から撮り足すと、同じ物品を何件見つけられるか

**倉庫のT2で撮影を増やしたときの14方式**　items は物品数。before は元の2視点、union は追撮を含む全視点、new は追撮だけで成功。pixels は画素、position は位置、category は種類も要求した対応。

[supplementary.tsv](../reproduce/inventory/render-v1/refine/views/supplementary.tsv) ／ scene=warehouse、time=T2 ／ [注意点と関連資料](questions.md#camera-angle)

`python -X utf8 catalog/query.py --example camera-angle`

<details><summary>14行 × 11列を開く</summary>

|condition|items|pixels_before|pixels_new|position_before|position_union|position_new|category_before|category_union|category_new|failed|
|---|---|---|---|---|---|---|---|---|---|---|
|R2-D|105|42|63|29|101|72|0|0|0|0|
|R2-cap12|105|42|63|14|96|82|0|0|0|0|
|R2-geo|105|42|63|29|101|72|0|0|0|0|
|R2-low|105|42|63|31|103|72|0|1|1|0|
|R1-G|105|42|63|0|0|0|0|0|0|23|
|R1-Q|105|42|63|8|52|44|4|18|14|9|
|R3-G|105|42|63|11|94|83|0|0|0|3|
|R3-Q|105|42|63|29|101|72|0|0|0|0|
|R4-G|105|42|63|7|7|0|0|0|0|23|
|R4-Q|105|42|63|11|75|64|4|18|14|9|
|R6-noD-G|105|42|63|0|0|0|0|0|0|24|
|R6-noD-Q|105|42|63|0|0|0|0|0|0|24|
|R6-withD-G|105|42|63|0|0|0|0|0|0|24|
|R6-withD-Q|105|42|63|0|0|0|0|0|0|24|

</details>

<a id="camera-nested"></a>

## 多段収納では別の角度から撮ると、物品が見えても種類は分からないままか

**多段収納のT0で追加撮影した14方式**　pixels_new は追撮で初めて見えた数。position_new は初めて位置が合った数。category_union は種類も制約した全視点の一致数。

[supplementary.tsv](../reproduce/inventory/render-v1/refine/views/supplementary.tsv) ／ scene=nested、time=T0 ／ [注意点と関連資料](questions.md#camera-nested)

`python -X utf8 catalog/query.py --example camera-nested`

<details><summary>14行 × 11列を開く</summary>

|condition|items|pixels_before|pixels_new|position_before|position_union|position_new|category_before|category_union|category_new|failed|
|---|---|---|---|---|---|---|---|---|---|---|
|R2-D|21|19|2|15|17|2|0|0|0|0|
|R2-cap12|21|19|2|14|16|2|0|0|0|0|
|R2-geo|21|19|2|15|17|2|0|0|0|0|
|R2-low|21|19|2|16|18|2|0|0|0|0|
|R1-G|21|19|2|0|0|0|0|0|0|15|
|R1-Q|21|19|2|0|0|0|0|0|0|3|
|R3-G|21|19|2|10|14|4|0|0|0|4|
|R3-Q|21|19|2|15|17|2|0|0|0|0|
|R4-G|21|19|2|0|0|0|0|0|0|15|
|R4-Q|21|19|2|15|17|2|0|0|0|3|
|R6-noD-G|21|19|2|0|0|0|0|0|0|15|
|R6-noD-Q|21|19|2|0|0|0|0|0|0|15|
|R6-withD-G|21|19|2|0|0|0|0|0|0|15|
|R6-withD-Q|21|19|2|0|0|0|0|0|0|15|

</details>

<a id="camera-blocked"></a>

## 別の角度から撮影したのに、再判定がほとんど動かなかった条件はあるか

**追加54枚の再判定8方式と前段の状態**　frames は画像数。blocked は前段で失敗、empty_input は候補なし、empty_answer は有効な空回答。calls が実際の呼び出し。

[calls.tsv](../reproduce/inventory/render-v1/refine/views/calls.tsv) ／ scene=all ／ [注意点と関連資料](questions.md#camera-blocked)

`python -X utf8 catalog/query.py --example camera-blocked`

<details><summary>8行 × 12列を開く</summary>

|condition|frames|blocked|empty_input|calls|empty_answer|with_nodes|truncated|invalid|offered|kept|seconds|
|---|---|---|---|---|---|---|---|---|---|---|---|
|R3-Q|54|0|0|54|1|53|0|0|768|751|721.767|
|R3-G|54|0|0|54|0|51|0|3|768|719|726.884|
|R4-Q|54|11|0|43|1|42|0|0|718|700|650.932|
|R4-G|54|53|0|1|0|1|0|0|28|28|31.494|
|R6-noD-Q|54|53|0|1|0|1|0|0|10|10|8.524|
|R6-noD-G|54|53|0|1|0|1|0|0|10|10|9.863|
|R6-withD-Q|54|53|0|1|0|1|0|0|33|33|29.014|
|R6-withD-G|54|53|0|1|0|1|0|0|33|24|24.771|

</details>

<a id="trial-matrix"></a>

## 連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか

**グラフ14方式の全場面での発見**　visible は見える区間、position は位置、named は名前も一致。both は同じコマで両端の枠が一致、edge は親と関係が正しい場合。

[graphs.tsv](../reproduce/inventory/diagram-trials/verifyG/graphs.tsv) ／ scene=all ／ [注意点と関連資料](questions.md#trial-matrix)

`python -X utf8 catalog/query.py --example trial-matrix`

<details><summary>14行 × 9列を開く</summary>

|condition|visible|valid|nonempty|with_edges|position|named|both|edge|
|---|---|---|---|---|---|---|---|---|
|R2-D|388|288|244|0|29|0|0|0|
|R2-geo|388|288|244|120|29|0|0|0|
|R2-low|388|288|288|0|113|0|3|0|
|R2-cap12|388|288|244|0|29|0|0|0|
|R1-Q|388|224|191|0|140|116|98|0|
|R1-G|388|261|240|239|246|174|2|0|
|R3-Q|388|288|142|91|24|9|0|0|
|R4-Q|388|220|168|148|143|113|91|1|
|R6-noD-Q|388|199|187|157|244|178|138|0|
|R6-withD-Q|388|184|154|138|245|147|111|0|
|R3-G|388|279|235|174|29|8|0|0|
|R4-G|388|251|251|235|250|169|48|0|
|R6-noD-G|388|191|179|170|232|136|111|0|
|R6-withD-G|388|184|184|184|222|124|104|0|

</details>

<a id="trial-same"></a>

## 同じ候補、同じ指示文を送ったとき、QwenとGemmaは同じ枠を採用するか

**同じ入力に対して採用した候補の差**　comparable は両方が有効なコマでの候補数。both、q_only、g_only、neither の合計と同じ。same_label は両者が採用し名前の文字列も一致した枠。

[same-candidates.tsv](../reproduce/inventory/diagram-trials/verifyG/same-candidates.tsv) ／ scene=all ／ [注意点と関連資料](questions.md#trial-same)

`python -X utf8 catalog/query.py --example trial-same`

<details><summary>3行 × 12列を開く</summary>

|pool|calls|joint|comparable|both|q_only|g_only|neither|same_label|q_edges|g_edges|same_edge|
|---|---|---|---|---|---|---|---|---|---|---|---|
|R3|244|235|783|359|3|417|4|133|182|438|36|
|R6-noD|191|179|4152|3748|12|392|0|3671|2530|3219|1051|
|R6-withD|203|176|4053|3345|56|650|2|3276|2346|3330|767|

</details>

<a id="trial-dino-g"></a>

## Gemmaで再判定する場合、両モデルの候補にDINOを追加する効果は場面で変わるか

**GemmaでのDINO追加による名前の一致の変化**　all_diff と joint_diff の差、exclusive_a が大きい場面では同じ入力のコマ別の成否を見る。

[dino-scenes.tsv](../reproduce/inventory/diagram-trials/verifyG/dino-scenes.tsv) ／ metric=named ／ [注意点と関連資料](questions.md#trial-dino-g)

`python -X utf8 catalog/query.py --example trial-dino-g`

<details><summary>9行 × 11列を開く</summary>

|scene|intervals|joint|all_a|all_b|all_diff|joint_a|joint_b|joint_diff|exclusive_a|exclusive_b|
|---|---|---|---|---|---|---|---|---|---|---|
|all|388|388|136|124|-12|128|124|-4|8|0|
|s01|36|36|27|25|-2|27|25|-2|0|0|
|s02|60|60|26|17|-9|18|17|-1|8|0|
|s03|36|36|32|31|-1|32|31|-1|0|0|
|s04|48|48|25|25|0|25|25|0|0|0|
|s05|72|72|1|1|0|1|1|0|0|0|
|s06|72|72|0|0|0|0|0|0|0|0|
|s07|40|40|4|4|0|4|4|0|0|0|
|s08|24|24|21|21|0|21|21|0|0|0|

</details>

<a id="trial-conflict"></a>

## 正しい収納先への辺があるのに、どの箱に入っているかを決められないことがあるか

**Gemmaで全候補を使ったときの親子関係の失敗**　both には両方の枠がそろった組を数える。no_link、reversed、wrong_relation、conflict、correct に分ける。

[edge-losses.tsv](../reproduce/inventory/diagram-trials/verifyG/edge-losses.tsv) ／ condition=R6-withD-G ／ [注意点と関連資料](questions.md#trial-conflict)

`python -X utf8 catalog/query.py --example trial-conflict`

<details><summary>9行 × 9列を開く</summary>

|scene|title|expected|both|no_link|reversed|wrong_relation|conflict|correct|
|---|---|---|---|---|---|---|---|---|
|all|全体|4656|167|95|71|0|1|0|
|s01|棚|432|67|31|36|0|0|0|
|s02|多物体の箱|720|49|38|10|0|1|0|
|s03|部屋|432|2|0|2|0|0|0|
|s04|机|576|0|0|0|0|0|0|
|s05|本棚|864|7|0|7|0|0|0|
|s06|倉庫ラック|864|26|13|13|0|0|0|
|s07|複数箱|480|5|3|2|0|0|0|
|s08|多段収納|288|11|10|1|0|0|0|

</details>

<a id="trial-search-g"></a>

## Gemmaで選び直したグラフで、後から所在や中身を検索できたか

**合成図での質問の採点可能数と回答**　questions のうち ready と unavailable が何問かを見る。strict は厳密一致。unknown は不明回答。script はモデル性能の集計から外す。

[search.tsv](../reproduce/inventory/diagram-trials/verifyG/search.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#trial-search-g)

`python -X utf8 catalog/query.py --example trial-search-g`

<details><summary>18行 × 11列を開く</summary>

|method|questions|ready|unavailable|strict|unknown|locations|top1|top3|contents_exact|recursive_exact|
|---|---|---|---|---|---|---|---|---|---|---|
|R0-G/caption|80|0|80|0|0|0|0|0|0|0|
|R0-Q/caption|80|0|80|0|0|0|0|0|0|0|
|R1-G/features|80|74|6|0|69|42|0|0|0|0|
|R1-Q/features|80|67|13|0|60|38|0|0|0|0|
|R2-D/features|80|80|0|0|80|48|0|0|0|0|
|R2-cap12/features|80|80|0|0|80|48|0|0|0|0|
|R2-geo/features|80|80|0|0|80|48|0|0|0|0|
|R2-low/features|80|80|0|0|80|48|0|0|0|0|
|R3-G/features|80|70|10|0|68|41|0|0|0|0|
|R3-Q/features|80|80|0|0|80|48|0|0|0|0|
|R4-G/features|80|63|17|0|60|37|0|0|0|0|
|R4-Q/features|80|61|19|0|59|35|0|0|0|0|
|R6-noD-G/features|80|58|22|0|39|29|0|0|0|0|
|R6-noD-Q/features|80|58|22|0|43|29|0|0|0|0|
|R6-withD-G/features|80|51|29|0|35|25|0|0|0|0|
|R6-withD-Q/features|80|46|34|0|36|23|0|0|0|0|
|script/inventory|80|80|0|80|8|48|48|48|8|8|
|script/visible|80|80|0|32|40|48|32|32|0|0|

</details>

<a id="series-recall"></a>

## 連続撮影で一度でも物品を拾えた割合はどう変わるか

**全体と8場面**　both は両方で一致。only_low は0.20だけ、neither は両方で不一致。

[changes.tsv](../reproduce/inventory/diagram-series/changes.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#series-recall)

`python -X utf8 catalog/query.py --example series-recall`

<details><summary>9行 × 7列を開く</summary>

|scene|title|visible|both|only_base|only_low|neither|
|---|---|---|---|---|---|---|
|all|全体|388|29|0|84|275|
|s01|棚|36|19|0|17|0|
|s02|多物体の箱|60|0|0|2|58|
|s03|部屋|36|10|0|24|2|
|s04|机|48|0|0|16|32|
|s05|本棚|72|0|0|1|71|
|s06|倉庫ラック|72|0|0|0|72|
|s07|複数箱|40|0|0|6|34|
|s08|多段収納|24|0|0|18|6|

</details>

<a id="series-label"></a>

## 位置は合うのに消しゴムやケーブルを名前で探せないのはなぜか

**検出語**　frames は位置が対応した延べ物品コマ。units は当該語が出た区間、exclusive は当該語だけの区間。

[labels.tsv](../reproduce/inventory/diagram-series/labels.tsv) ／ condition=R2-low ／ [注意点と関連資料](questions.md#series-label)

`python -X utf8 catalog/query.py --example series-label`

<details><summary>4行 × 7列を開く</summary>

|raw|normalized|frames|units|exclusive|coarse|exact|
|---|---|---|---|---|---|---|
|book|本|2|1|1|2|0|
|document|document|768|109|108|768|0|
|monitor|モニター|6|1|0|6|0|
|package|package|9|3|3|9|0|

</details>

<a id="series-mask"></a>

## 何枚かだけ保存しても一瞬写る物や通常の物を拾えるか

**選び方**　items_lost は全コマなら拾えた区間との差。1コマだけのタグは24個。

[sampling.tsv](../reproduce/inventory/diagram-series/sampling.tsv) ／ condition=R2-low ／ [注意点と関連資料](questions.md#series-mask)

`python -X utf8 catalog/query.py --example series-mask`

<details><summary>7行 × 7列を開く</summary>

|sample|frames|items_selected|items_detected|items_lost|tags_selected|tags_detected|
|---|---|---|---|---|---|---|
|single900|24|388|61|52|0|0|
|K0|72|388|94|19|0|0|
|K1|266|388|113|0|24|0|
|K1_equal|266|388|112|1|24|0|
|K2|267|388|113|0|24|0|
|K3|288|388|113|0|24|0|
|K4|267|388|113|0|24|0|

</details>

<a id="series-parent"></a>

## 物品と収納先の両方を検出しても関係を誤る原因は何か

**物品と親の組**　parent_kind が container か、diagnostic_parent だけでなく diagnostic_edge も1かを見る。

[parent-boxes.tsv](../reproduce/inventory/diagram-series/parent-boxes.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#series-parent)

`python -X utf8 catalog/query.py --example series-parent`

<details><summary>8行 × 9列を開く</summary>

|frame|name|label|parent_name|parent_label|parent_kind|relation|diagnostic_parent|diagnostic_edge|
|---|---|---|---|---|---|---|---|---|
|s02_t0:00000002|袋|package|収納箱|bookshelf|furniture|inside|1|1|
|s02_t0:00000005|袋|package|収納箱|bookshelf|furniture|inside|1|1|
|s02_t2:00000001|白いアダプター|document|仮置き皿|monitor|item|inside|1|1|
|s02_t2:00000003|白いアダプター|document|仮置き皿|monitor|item|inside|1|1|
|s02_t2:00000007|白いアダプター|document|仮置き皿|monitor|item|inside|1|1|
|s02_t2:00000011|白いアダプター|document|仮置き皿|monitor|item|inside|1|1|
|s05_t0:00000004|記録集 第18巻|book|上段|notebook|item|on|1|0|
|s05_t0:00000007|記録集 第18巻|book|上段|bookshelf|furniture|on|1|0|

</details>

<a id="series-prune"></a>

## 関係を調べる組を減らすと、必要な親子まで消えるか

**検出条件**　available のうち near3、priority で残る数と lost_priority を比較。

[pairs-edges.tsv](../reproduce/inventory/diagram-series/pairs-edges.tsv) ／ sample=model/R2-low、group=all ／ [注意点と関連資料](questions.md#series-prune)

`python -X utf8 catalog/query.py --example series-prune`

<details><summary>1行 × 8列を開く</summary>

|reference|both_missing|child_missing|parent_missing|available|near3|priority|lost_priority|
|---|---|---|---|---|---|---|---|
|5760|3001|1751|874|134|99|124|10|

</details>

<a id="series-query"></a>

## 収納の一覧が空のとき、本当に空か調査が不足かを区別できるか

**方式**　detector と script を別に読む。件数が合っても complete は0になり得る。

[search.tsv](../reproduce/inventory/diagram-series/search.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#series-query)

`python -X utf8 catalog/query.py --example series-query`

<details><summary>6行 × 10列を開く</summary>

|method|strict|unknown|ranked|contents_complete|contents_micro_f1|contents_count_mae|recursive_complete|recursive_micro_f1|recursive_count_mae|
|---|---|---|---|---|---|---|---|---|---|
|R2-D/features|0|80|0|0|0.0|9.75|0|0.0|12.625|
|R2-cap12/features|0|80|0|0|0.0|9.75|0|0.0|12.625|
|R2-geo/features|0|80|0|0|0.0|9.75|0|0.0|12.625|
|R2-low/features|0|80|0|0|0.0|9.75|0|0.0|12.625|
|script/inventory|80|8|48|8|1.0|0.0|8|1.0|0.0|
|script/visible|32|40|40|0|1.0|0.0|0|1.0|0.0|

</details>

<a id="series-route"></a>

## 正しい名前を補うだけで、どこにいつあったかまで探せるか

**正解情報を補う対照**　oracle は台本の補足。各列は先頭候補についての独立な項目で、順次条件を満たす累計ではない。

[controls.tsv](../reproduce/inventory/diagram-series/controls.tsv) ／ basis=oracle ／ [注意点と関連資料](questions.md#series-route)

`python -X utf8 catalog/query.py --example series-route`

<details><summary>12行 × 9列を開く</summary>

|method|matched|ranked|identity|time|path_ids|relations|evidence|strict|
|---|---|---|---|---|---|---|---|---|
|R2-D/oracle_id|1|0|0|0|0|0|0|0|
|R2-D/oracle_name|1|6|6|1|0|0|0|0|
|R2-D/oracle_relation|1|6|6|1|0|0|0|0|
|R2-cap12/oracle_id|1|0|0|0|0|0|0|0|
|R2-cap12/oracle_name|1|6|6|1|0|0|0|0|
|R2-cap12/oracle_relation|1|6|6|1|0|0|0|0|
|R2-geo/oracle_id|1|0|0|0|0|0|0|0|
|R2-geo/oracle_name|1|6|6|1|0|0|0|0|
|R2-geo/oracle_relation|1|6|6|1|0|0|0|0|
|R2-low/oracle_id|14|0|0|0|0|0|0|0|
|R2-low/oracle_name|14|19|19|12|0|0|0|0|
|R2-low/oracle_relation|14|19|19|12|0|0|0|0|

</details>

<a id="sampling"></a>

## どのコマを保存し、どの順に検索するか

**コマの抽出法と検索への影響**　採用枚数、検出候補、追跡ID、親の数、候補が出た質問を比較する。同じ質問で候補があることと実際の所在が合うことを分ける。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/016/frame_mix/README.md?plain=1#L9-L15) ／ frames-L9 9〜15行 ／ [注意点と関連資料](questions.md#sampling)

`python -X utf8 catalog/query.py --example sampling`

<details><summary>5行 × 6列を開く</summary>

|コマ選択|枚数|DINOの候補数|追跡後のID数|位置から付けた親の数|候補が出た質問 / 10|
|---|---|---|---|---|---|
|K0 毎秒|19|104|69|23|6|
|K1 変化点|45|272|142|47|7|
|K1_equal 同じ枚数で等間隔|45|251|126|76|7|
|K2 毎秒と変化点の和集合|60|346|156|69|7|
|K3 全コマ|570|3,214|352|794|8|

</details>

<a id="grid"></a>

## 何を総当たりしていて、独立の試行はいくつか

**同じ6枚を使う条件の組み合わせ**　行をmodel、tiles、max_depth、box、modeで区別する。framesは条件ごとの対象枚数で、各行の合算は固有画像数にならない。reusedで再使用を確認する。

[design.tsv](../experiments/016/scope_grid/registration/design.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#grid)

`python -X utf8 catalog/query.py --example grid`

<details><summary>72行 × 9列を開く</summary>

|model|tiles|max_depth|box|mode|frames|reused|condition|run_id|
|---|---|---|---|---|---|---|---|---|
|Q|0|0|0.20|r1-global|6|0|R1-Q-staged-global|scope-grid-Q-t0-d0-b20-v1|
|Q|0|0|0.20|r1-local|6|0|R1-Q-staged-local|scope-grid-Q-t0-d0-b20-v1|
|Q|0|0|0.20|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t0-d0-b20-v1|
|Q|0|0|0.20|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t0-d0-b20-v1|
|Q|0|0|0.30|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t0-d0-b30-v1|
|Q|0|0|0.30|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t0-d0-b30-v1|
|Q|0|1|0.20|r1-global|6|0|R1-Q-staged-global|scope-grid-Q-t0-d1-b20-v1|
|Q|0|1|0.20|r1-local|6|0|R1-Q-staged-local|scope-grid-Q-t0-d1-b20-v1|
|Q|0|1|0.20|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t0-d1-b20-v1|
|Q|0|1|0.20|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t0-d1-b20-v1|
|Q|0|1|0.30|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t0-d1-b30-v1|
|Q|0|1|0.30|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t0-d1-b30-v1|
|Q|0|2|0.20|r1-global|6|1|R1-Q-staged-global|render-stage-Q-v2|
|Q|0|2|0.20|r1-local|6|1|R1-Q-staged-local|render-stage-Q-v2|
|Q|0|2|0.20|r5-global|6|1|R5-Q-D-Q-global|render-stage-Q-v2|
|Q|0|2|0.20|r5-local|6|1|R5-Q-D-Q-local|render-stage-Q-v2|
|Q|0|2|0.30|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t0-d2-b30-v1|
|Q|0|2|0.30|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t0-d2-b30-v1|
|Q|1|0|0.20|r1-global|6|0|R1-Q-staged-global|scope-grid-Q-t1-d0-b20-v1|
|Q|1|0|0.20|r1-local|6|0|R1-Q-staged-local|scope-grid-Q-t1-d0-b20-v1|
|Q|1|0|0.20|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t1-d0-b20-v1|
|Q|1|0|0.20|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t1-d0-b20-v1|
|Q|1|0|0.30|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t1-d0-b30-v1|
|Q|1|0|0.30|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t1-d0-b30-v1|
|Q|1|1|0.20|r1-global|6|0|R1-Q-staged-global|scope-grid-Q-t1-d1-b20-v1|
|Q|1|1|0.20|r1-local|6|0|R1-Q-staged-local|scope-grid-Q-t1-d1-b20-v1|
|Q|1|1|0.20|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t1-d1-b20-v1|
|Q|1|1|0.20|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t1-d1-b20-v1|
|Q|1|1|0.30|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t1-d1-b30-v1|
|Q|1|1|0.30|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t1-d1-b30-v1|
|Q|1|2|0.20|r1-global|6|0|R1-Q-staged-global|scope-grid-Q-t1-d2-b20-v1|
|Q|1|2|0.20|r1-local|6|0|R1-Q-staged-local|scope-grid-Q-t1-d2-b20-v1|
|Q|1|2|0.20|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t1-d2-b20-v1|
|Q|1|2|0.20|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t1-d2-b20-v1|
|Q|1|2|0.30|r5-global|6|0|R5-Q-D-Q-global|scope-grid-Q-t1-d2-b30-v1|
|Q|1|2|0.30|r5-local|6|0|R5-Q-D-Q-local|scope-grid-Q-t1-d2-b30-v1|
|G|0|0|0.20|r1-global|6|0|R1-G-staged-global|scope-grid-G-t0-d0-b20-v1|
|G|0|0|0.20|r1-local|6|0|R1-G-staged-local|scope-grid-G-t0-d0-b20-v1|
|G|0|0|0.20|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t0-d0-b20-v1|
|G|0|0|0.20|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t0-d0-b20-v1|
|G|0|0|0.30|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t0-d0-b30-v1|
|G|0|0|0.30|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t0-d0-b30-v1|
|G|0|1|0.20|r1-global|6|0|R1-G-staged-global|scope-grid-G-t0-d1-b20-v1|
|G|0|1|0.20|r1-local|6|0|R1-G-staged-local|scope-grid-G-t0-d1-b20-v1|
|G|0|1|0.20|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t0-d1-b20-v1|
|G|0|1|0.20|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t0-d1-b20-v1|
|G|0|1|0.30|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t0-d1-b30-v1|
|G|0|1|0.30|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t0-d1-b30-v1|
|G|0|2|0.20|r1-global|6|1|R1-G-staged-global|render-stage-G-v2|
|G|0|2|0.20|r1-local|6|1|R1-G-staged-local|render-stage-G-v2|
|G|0|2|0.20|r5-global|6|1|R5-G-D-G-global|render-stage-G-v2|
|G|0|2|0.20|r5-local|6|1|R5-G-D-G-local|render-stage-G-v2|
|G|0|2|0.30|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t0-d2-b30-v1|
|G|0|2|0.30|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t0-d2-b30-v1|
|G|1|0|0.20|r1-global|6|0|R1-G-staged-global|scope-grid-G-t1-d0-b20-v1|
|G|1|0|0.20|r1-local|6|0|R1-G-staged-local|scope-grid-G-t1-d0-b20-v1|
|G|1|0|0.20|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t1-d0-b20-v1|
|G|1|0|0.20|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t1-d0-b20-v1|
|G|1|0|0.30|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t1-d0-b30-v1|
|G|1|0|0.30|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t1-d0-b30-v1|
|G|1|1|0.20|r1-global|6|0|R1-G-staged-global|scope-grid-G-t1-d1-b20-v1|
|G|1|1|0.20|r1-local|6|0|R1-G-staged-local|scope-grid-G-t1-d1-b20-v1|
|G|1|1|0.20|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t1-d1-b20-v1|
|G|1|1|0.20|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t1-d1-b20-v1|
|G|1|1|0.30|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t1-d1-b30-v1|
|G|1|1|0.30|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t1-d1-b30-v1|
|G|1|2|0.20|r1-global|6|0|R1-G-staged-global|scope-grid-G-t1-d2-b20-v1|
|G|1|2|0.20|r1-local|6|0|R1-G-staged-local|scope-grid-G-t1-d2-b20-v1|
|G|1|2|0.20|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t1-d2-b20-v1|
|G|1|2|0.20|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t1-d2-b20-v1|
|G|1|2|0.30|r5-global|6|0|R5-G-D-G-global|scope-grid-G-t1-d2-b30-v1|
|G|1|2|0.30|r5-local|6|0|R5-G-D-G-local|scope-grid-G-t1-d2-b30-v1|

</details>

<a id="generalize"></a>

## 別の写真でも再現する効果はどれか

**開発40枚と別の60枚の対応差**　同じ候補変更について増減の向きが別の画像群でも同じかを確認し、独立側の増減内訳と区間も示す。収納用品と動画はそれぞれの独立群で調べる。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/015/replication/INDEPENDENT.md?plain=1#L13-L18) ／ test-L13 13〜18行 ／ [注意点と関連資料](questions.md#generalize)

`python -X utf8 catalog/query.py --example generalize`

<details><summary>4行 × 6列を開く</summary>

|比較|開発40枚|独立60枚|独立の増加・減少|差の95%区間|出力した辺の総数|
|---|---|---|---|---|---|
|Qの候補をDに置換|6→5|14→12|+5、−7|−15.0〜+8.3|226→235|
|QにDを追加|6→9|14→14|+0、−0|0〜0|226→382|
|Gの候補をDに置換|1→6|6→7|+4、−3|−6.7〜+10.0|169→398|
|GにDを追加|1→2|6→7|+1、−0|0〜+5.0|169→656|

</details>

<a id="still-requests"></a>

## 静止画38枚のどこでモデルを呼び、どこは以前の結果を使ったか

**静止画でのVLM処理の条件**　tasks は処理数、calls は呼び出した回数、nodes は物品のみ、edges は関係ありの写真数。call_s は応答待ちの合計秒。

[cohorts.tsv](../reproduce/inventory/public-stills/refine/service/cohorts.tsv) ／ sample=all ／ [注意点と関連資料](questions.md#still-requests)

`python -X utf8 catalog/query.py --example still-requests`

<details><summary>12行 × 11列を開く</summary>

|condition|tasks|calls|upstream_failed|no_candidates|truncated|invalid|empty|nodes|edges|call_s|
|---|---|---|---|---|---|---|---|---|---|---|
|R0-G|38|38|0|0|0|0|0|0|0|277.218922|
|R0-Q|38|38|0|0|25|0|0|0|0|1514.832218|
|R1-G|38|38|0|0|19|7|0|0|12|1573.039025|
|R1-Q|38|38|0|0|0|0|38|0|0|35.019859|
|R3-G|38|38|0|0|0|2|0|3|33|492.312358|
|R3-Q|38|38|0|0|0|0|3|9|26|457.406397|
|R4-G|38|12|26|0|0|0|0|0|12|256.604315|
|R4-Q|38|38|0|0|0|0|3|9|26|452.16908|
|R6-noD-G|38|12|26|0|0|0|0|0|12|120.200122|
|R6-noD-Q|38|12|26|0|0|0|1|0|11|94.26656|
|R6-withD-G|38|12|26|0|0|0|0|0|12|256.203873|
|R6-withD-Q|38|12|26|0|0|0|0|4|8|187.633543|

</details>

<a id="reply-time"></a>

## モデル起動のほかに、上限まで続く生成に何秒かかったか

**対象の合計**　call_s は返信があった要求の合計秒、truncated_s はその内数。ready_s は起動ごとに一度だけ計上。

[total.tsv](../reproduce/inventory/response-time/total.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#reply-time)

`python -X utf8 catalog/query.py --example reply-time`

<details><summary>1行 × 10列を開く</summary>

|tasks|calls|truncated|invalid|call_s|truncated_s|invalid_s|truncated_pct|servers|ready_s|
|---|---|---|---|---|---|---|---|---|---|
|3504|2705|323|319|38051.824291|19559.902308|3692.087936|51.4033|66|384.69|

</details>

<a id="reply-mode"></a>

## 説明文とグラフでどちらの処理に時間がかかるか

**要求条件**　条件別の応答数、上限到達と形式不正の回数・時間。直接生成はQwenとGemmaで各424枚。

[methods.tsv](../reproduce/inventory/response-time/methods.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#reply-mode)

`python -X utf8 catalog/query.py --example reply-mode`

<details><summary>20行 × 10列を開く</summary>

|condition|calls|upstream_failed|no_candidates|truncated|invalid|call_s|truncated_s|invalid_s|truncated_pct|
|---|---|---|---|---|---|---|---|---|---|
|R0-G|424|0|0|1|0|2572.53357|66.426518|0.0|2.5821|
|R0-G-brief|15|0|0|1|0|100.220571|66.725744|0.0|66.5789|
|R0-G-penalty|15|0|0|0|0|88.21641|0.0|0.0|0.0|
|R0-Q|424|0|0|139|0|9014.132861|8157.82839|0.0|90.5004|
|R0-Q-brief|15|0|0|5|0|302.126641|285.957279|0.0|94.6482|
|R0-Q-penalty|15|0|0|0|0|40.605115|0.0|0.0|0.0|
|R1-G|424|0|0|49|253|7871.87669|3350.878601|2952.802953|42.5677|
|R1-G-brief|15|0|0|0|8|143.859872|0.0|80.94834|0.0|
|R1-G-penalty|15|0|0|0|14|106.422984|0.0|102.132621|0.0|
|R1-Q|424|0|0|121|11|7994.827174|7224.697188|82.246753|90.3671|
|R1-Q-brief|15|0|0|4|2|288.010402|232.201082|21.087381|80.6225|
|R1-Q-penalty|15|0|0|0|3|59.19784|0.0|27.333109|0.0|
|R3-G|209|0|2|0|19|1876.174353|0.0|221.402836|0.0|
|R3-Q|209|0|2|0|0|1786.181435|0.0|0.0|0.0|
|R4-G|80|131|0|0|4|1231.317339|0.0|91.800076|0.0|
|R4-Q|149|61|1|0|0|1421.411421|0.0|0.0|0.0|
|R6-noD-G|60|150|1|0|1|580.38602|0.0|20.438777|0.0|
|R6-noD-Q|60|150|1|2|0|561.897627|115.34903|0.0|20.5285|
|R6-withD-G|61|150|0|0|4|1013.003152|0.0|91.89509|0.0|
|R6-withD-Q|61|150|0|1|0|999.422814|59.838476|0.0|5.9873|

</details>

<a id="server-load"></a>

## QwenとGemmaのモデル起動待ちは、長い実験のどれくらいを占めるか

**GPU設定の実行を長さで分けた4区分**　ready_s は受付開始までの累計秒、startup_pct は稼働時間の合計に対する比率。0から1分未満、1〜10分未満、10分〜1時間未満、1時間以上の順。

[duration.tsv](../reproduce/inventory/server-times/duration.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#server-load)

`python -X utf8 catalog/query.py --example server-load`

<details><summary>4行 × 7列を開く</summary>

|duration|sessions|total_s|ready_s|startup_pct|median_ready_s|slowest_s|
|---|---|---|---|---|---|---|
|under_1m|53|1857.507|243.077|13.0862|4.672|6.625|
|1m_to_10m|123|32813.064|636.184|1.9388|5.125|11.266|
|10m_to_1h|57|79771.604|316.769|0.3971|5.125|17.125|
|1h_and_up|35|796982.706|218.548|0.0274|5.656|11.234|

</details>

<a id="gpu-use"></a>

## GPUは推論中にどれくらい使われ、どこに観測の空白があるか

**GPU設定でのQwenとGemmaの2行**　sampled は標本がある起動数、samples は標本数。max_gap_s は測れた起動内で、受付開始と停止の境界も含めた最長間隔。

[model.tsv](../reproduce/inventory/server-times/model.tsv) ／ device=GPU ／ [注意点と関連資料](questions.md#gpu-use)

`python -X utf8 catalog/query.py --example gpu-use`

<details><summary>2行 × 8列を開く</summary>

|model|sessions|sampled|samples|mean_gpu|zero_gpu|high_gpu|max_gap_s|
|---|---|---|---|---|---|---|---|
|Q|131|101|61760|89.181|195|45449|11.474|
|G|137|106|115202|86.098|323|83548|52.629|

</details>

<a id="handover"></a>

## QwenとGemmaを交代するとき、次の起動までどれくらい間が空くか

**隣接するGPU設定の2起動を、登録とモデルの変更で分類**　same_run は同じ登録、new_run は登録が異なる。switch はモデルが変わる。stage_d は工程 D で採取した標本数。

[transitions.tsv](../reproduce/inventory/server-times/transitions.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#handover)

`python -X utf8 catalog/query.py --example handover`

<details><summary>4行 × 8列を開く</summary>

|group|pairs|median_s|under_5s|longest_s|sampled|samples|stage_d|
|---|---|---|---|---|---|---|---|
|same_run_same_model|16|349.203|2|13636.514|14|6037|6035|
|same_run_switch|98|0.061|73|951.310|11|185|43|
|new_run_same_model|52|36.827|16|1227.429|11|173|11|
|new_run_switch|101|39.378|9|28157.949|49|3366|2532|

</details>

<a id="detector-load"></a>

## 長い動画のDINO処理はモデルの読み直しで遅くなっているか

**主要2試行と締切用の追加2試行の計算時間**　秒単位。job_s は起動から終了、stage_s は検出段階、load_s は検出器の読み込み。gpu_zero は使用率0%の標本数。

[timing.tsv](../reproduce/inventory/k2-detection/timing.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#detector-load)

`python -X utf8 catalog/query.py --example detector-load`

<details><summary>4行 × 11列を開く</summary>

|dataset|frames|calls|job_s|stage_s|loads|load_s|first_call_s|samples|gpu_mean_pct|gpu_zero|
|---|---|---|---|---|---|---|---|---|---|---|
|tum|1185|5925|2167.3807|2127.8756|1|1.7193|9.2431|417|60.9400|18|
|ego|915|4575|2008.0979|1956.6947|1|2.0554|26.6455|384|61.5807|14|
|tum-gap|63|315|132.1543|117.2402|1|1.8502|9.9550|23|58.4348|2|
|ego-gap|114|570|272.1248|251.8924|1|2.0031|11.2189|49|60.2245|5|

</details>

<a id="encoder-load"></a>

## 各時刻でのCPUの検索計算は重みの読み込みに時間を使ったか

**TUM 6本とEgoViz 8本の各7試行**　バッチ数、延べ画像入力、モデルごとの起動回数と秒数を比較。割合は全要求時間で重み付けする。

[cost.tsv](../reproduce/inventory/deadlines/cost.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#encoder-load)

`python -X utf8 catalog/query.py --example encoder-load`

<details><summary>98行 × 9列を開く</summary>

|trial|frames|batches|image_inputs|e5_loads|siglip_loads|e5_load_s|siglip_load_s|sum_s|
|---|---|---|---|---|---|---|---|---|
|cut-freiburg1-desk-1-causal|27|29|263|1|1|11.034696|0.717924|117.914818|
|cut-freiburg1-desk-1-control|21|24|194|1|1|2.675477|0.636391|84.881435|
|cut-freiburg1-desk-2-causal|45|40|375|1|1|2.731677|0.60391|159.359984|
|cut-freiburg1-desk-2-control|46|41|395|1|1|2.594468|0.606484|170.449604|
|cut-freiburg1-desk-3-causal|64|55|554|1|1|3.018796|0.630833|207.105585|
|cut-freiburg1-desk-3-control|71|61|627|1|1|2.471081|0.629267|240.288469|
|cut-freiburg1-desk-4-causal|89|74|769|1|1|2.049869|0.549046|276.446519|
|cut-freiburg1-desk2-1-causal|27|28|239|1|1|1.968031|0.499586|96.423321|
|cut-freiburg1-desk2-1-control|27|28|239|1|1|2.445878|0.562708|92.423712|
|cut-freiburg1-desk2-2-causal|52|45|435|1|1|2.200519|0.566073|174.756029|
|cut-freiburg1-desk2-2-control|50|44|427|1|1|2.034541|0.497059|181.649894|
|cut-freiburg1-desk2-3-causal|77|66|676|1|1|2.868512|0.633514|281.95619|
|cut-freiburg1-desk2-3-control|73|62|631|1|1|2.375024|0.61447|265.464003|
|cut-freiburg1-desk2-4-causal|94|78|827|1|1|2.600778|0.626378|336.585187|
|cut-freiburg2-desk-1-causal|99|105|1118|1|1|2.855659|0.597035|446.605351|
|cut-freiburg2-desk-1-control|109|110|1181|1|1|2.632278|0.61245|494.851201|
|cut-freiburg2-desk-2-causal|183|178|1976|1|1|2.488423|0.556974|743.545896|
|cut-freiburg2-desk-2-control|186|177|1976|1|1|2.482712|0.553998|703.310392|
|cut-freiburg2-desk-3-causal|271|233|2635|1|1|2.211499|0.475001|933.251563|
|cut-freiburg2-desk-3-control|268|232|2626|1|1|2.116516|0.497823|866.159494|
|cut-freiburg2-desk-4-causal|348|284|3248|1|1|2.118007|0.472997|1070.549994|
|cut-freiburg3-long-office-household-1-causal|93|85|876|1|1|2.510486|0.604525|297.549936|
|cut-freiburg3-long-office-household-1-control|93|86|884|1|1|2.045029|0.498642|294.694454|
|cut-freiburg3-long-office-household-2-causal|185|134|1456|1|1|2.047856|0.484141|480.399094|
|cut-freiburg3-long-office-household-2-control|193|141|1536|1|1|2.059785|0.489988|506.476158|
|cut-freiburg3-long-office-household-3-causal|257|205|2303|1|1|2.111209|0.495448|757.309919|
|cut-freiburg3-long-office-household-3-control|265|214|2405|1|1|2.092665|0.460336|791.609391|
|cut-freiburg3-long-office-household-4-causal|368|312|3562|1|1|2.132787|0.481623|1169.7774|
|cut-freiburg3-cabinet-1-causal|47|11|58|1|1|2.086988|0.47162|23.355876|
|cut-freiburg3-cabinet-1-control|47|11|58|1|1|2.046895|0.484323|23.286898|
|cut-freiburg3-cabinet-2-causal|93|18|129|1|1|2.025164|0.497651|46.87143|
|cut-freiburg3-cabinet-2-control|91|18|122|1|1|2.012013|0.48661|44.319104|
|cut-freiburg3-cabinet-3-causal|128|22|166|1|1|1.98422|0.47101|58.631084|
|cut-freiburg3-cabinet-3-control|128|22|164|1|1|2.015923|0.48933|58.357865|
|cut-freiburg3-cabinet-4-causal|156|29|246|1|1|1.965508|0.486772|84.827582|
|cut-freiburg3-cabinet-validation-1-causal|37|10|47|1|1|2.003113|0.478255|19.60506|
|cut-freiburg3-cabinet-validation-1-control|34|10|44|1|1|2.016828|0.495732|18.656324|
|cut-freiburg3-cabinet-validation-2-causal|70|15|87|1|1|2.004764|0.483077|32.815694|
|cut-freiburg3-cabinet-validation-2-control|63|14|78|1|1|2.001837|0.482951|30.42856|
|cut-freiburg3-cabinet-validation-3-causal|101|22|161|1|1|2.563038|0.619788|66.902399|
|cut-freiburg3-cabinet-validation-3-control|100|22|160|1|1|2.600128|0.573691|66.870148|
|cut-freiburg3-cabinet-validation-4-causal|130|29|240|1|1|2.774621|0.578885|90.644886|
|cut-ego-7115c084e3af-1-causal|17|7|31|1|1|30.534078|0.743555|50.263255|
|cut-ego-7115c084e3af-1-control|9|6|23|1|1|2.900928|0.67519|18.397198|
|causal-v1|28|9|41|1|1|8.122086|0.583957|23.781116|
|prefix-v1|23|9|37|1|1|8.462008|0.56037|22.657337|
|cut-ego-7115c084e3af-3-causal|40|14|93|1|1|2.902855|0.654845|58.024868|
|cut-ego-7115c084e3af-3-control|39|14|86|1|1|2.908854|0.744752|52.576916|
|box-v1|60|27|208|1|1|8.14349|0.557449|73.621392|
|cut-ego-98db41049fc1-1-causal|35|15|96|1|1|2.307852|0.542417|39.584732|
|cut-ego-98db41049fc1-1-control|30|15|90|1|1|1.933779|0.489164|41.987034|
|cut-ego-98db41049fc1-2-causal|81|25|186|1|1|2.295463|0.521042|81.544633|
|cut-ego-98db41049fc1-2-control|80|25|185|1|1|2.631858|0.614829|73.732507|
|cut-ego-98db41049fc1-3-causal|128|34|281|1|1|1.967575|0.505582|105.766403|
|cut-ego-98db41049fc1-3-control|131|35|284|1|1|1.971843|0.485141|106.356767|
|cut-ego-98db41049fc1-4-causal|168|47|412|1|1|1.945783|0.483869|152.794798|
|cut-ego-f537360837b8-1-causal|38|24|167|1|1|2.013461|0.502627|63.050263|
|cut-ego-f537360837b8-1-control|36|24|159|1|1|1.949998|0.481906|60.501084|
|cut-ego-f537360837b8-2-causal|88|35|266|1|1|1.96852|0.489565|102.627343|
|cut-ego-f537360837b8-2-control|86|33|261|1|1|1.959473|0.493777|96.788165|
|cut-ego-f537360837b8-3-causal|132|52|459|1|1|1.947734|0.490617|167.953439|
|cut-ego-f537360837b8-3-control|128|51|450|1|1|1.945577|0.481101|163.986728|
|cut-ego-f537360837b8-4-causal|174|71|677|1|1|1.973206|0.491116|244.242024|
|cut-ego-3c98e43f3b38-1-causal|43|27|200|1|1|31.357234|0.543463|117.313091|
|cut-ego-3c98e43f3b38-1-control|23|16|103|1|1|2.558501|0.532541|45.015821|
|cut-ego-3c98e43f3b38-2-causal|68|46|390|1|1|2.370554|0.653438|148.881455|
|cut-ego-3c98e43f3b38-2-control|67|45|383|1|1|1.979844|0.489358|143.8171|
|cut-ego-3c98e43f3b38-3-causal|107|83|826|1|1|2.058026|0.508729|303.075105|
|cut-ego-3c98e43f3b38-3-control|102|79|775|1|1|2.026041|0.509793|283.546229|
|cut-ego-3c98e43f3b38-4-causal|131|94|949|1|1|1.959485|0.486273|399.097292|
|cut-ego-548ffd5a1110-1-causal|27|18|110|1|1|2.767309|0.584433|55.292146|
|cut-ego-548ffd5a1110-1-control|27|18|110|1|1|2.805276|0.613723|54.890732|
|cut-ego-548ffd5a1110-2-causal|62|30|237|1|1|2.39694|0.599648|107.39115|
|cut-ego-548ffd5a1110-2-control|63|30|234|1|1|2.384099|0.577876|106.279834|
|cut-ego-548ffd5a1110-3-causal|92|41|342|1|1|2.854337|0.498137|150.667581|
|cut-ego-548ffd5a1110-3-control|88|40|329|1|1|2.553631|0.566219|124.158872|
|cut-ego-548ffd5a1110-4-causal|99|46|398|1|1|1.948935|0.604575|148.316403|
|cut-ego-5bfeca930b5b-1-causal|21|16|97|1|1|1.914845|0.4815|42.613166|
|cut-ego-5bfeca930b5b-1-control|21|16|97|1|1|2.330807|0.511896|39.683706|
|cut-ego-5bfeca930b5b-2-causal|47|23|179|1|1|2.153206|0.57775|80.801425|
|cut-ego-5bfeca930b5b-2-control|49|24|183|1|1|2.132254|0.590944|78.34628|
|cut-ego-5bfeca930b5b-3-causal|68|30|245|1|1|1.922038|0.50386|93.126214|
|cut-ego-5bfeca930b5b-3-control|76|34|279|1|1|1.957401|0.504893|107.328106|
|cut-ego-5bfeca930b5b-4-causal|91|37|324|1|1|1.921276|0.485208|122.350666|
|cut-ego-f050810aa8ba-1-causal|23|11|52|1|1|1.980137|0.480871|21.929662|
|cut-ego-f050810aa8ba-1-control|11|9|39|1|1|1.950809|0.500754|17.768166|
|cut-ego-f050810aa8ba-2-causal|38|26|184|1|1|1.913057|0.473751|69.411243|
|cut-ego-f050810aa8ba-2-control|37|26|182|1|1|1.976689|0.491845|69.0734|
|cut-ego-f050810aa8ba-3-causal|61|36|287|1|1|1.976594|0.499498|105.895602|
|cut-ego-f050810aa8ba-3-control|62|37|296|1|1|2.027194|0.489835|109.89575|
|cut-ego-f050810aa8ba-4-causal|82|46|388|1|1|1.965994|0.482077|143.442145|
|cut-ego-6f90e1a282fc-1-causal|37|20|136|1|1|1.935361|0.496837|52.412286|
|cut-ego-6f90e1a282fc-1-control|20|13|82|1|1|2.092441|0.513615|33.892135|
|cut-ego-6f90e1a282fc-2-causal|67|42|355|1|1|1.941554|0.491375|129.401364|
|cut-ego-6f90e1a282fc-2-control|42|30|238|1|1|1.959555|0.493456|89.939832|
|cut-ego-6f90e1a282fc-3-causal|102|72|699|1|1|2.008554|0.502221|261.799232|
|cut-ego-6f90e1a282fc-3-control|72|57|532|1|1|1.926789|0.486139|194.549285|
|cut-ego-6f90e1a282fc-4-causal|110|75|735|1|1|2.608258|0.546621|275.784856|

</details>

<a id="encoder-cache"></a>

## 同じ画像や文の計算をどれだけ繰り返しているか

**14本の入力を文、説明、画像に分けた3行**　new_keys は収録ごとの初出。repeated は2回目以降で、different は初出と値の差があった反復。same_batch はバッチの入力全体が同じ場合。

[reuse.tsv](../reproduce/inventory/deadlines/reuse.tsv) ／ dataset=all ／ [注意点と関連資料](questions.md#encoder-cache)

`python -X utf8 catalog/query.py --example encoder-cache`

<details><summary>3行 × 8列を開く</summary>

|kind|requests|new_keys|repeated|same_batch|same_batch_change|different|max_abs|
|---|---|---|---|---|---|---|---|
|e5|9476|1761|7715|1276|0|188|1.30385160446167e-07|
|captions|980|140|840|840|6|6|5.960464477539063e-08|
|images|51680|14458|37222|798|0|78|1.4901161193847656e-07|

</details>

<a id="encoder-order"></a>

## 同じ入力のベクトルを最初の値に置き換えると、順位や先頭が変わるか

**14本、7試行、2条件、2段階、10問を順位付け4方式で照合**　rows は空の候補を含む全列。changed_order は一か所以上順位が替わった列、changed_top はそのうち先頭が交代した列。

[reuse-effects.tsv](../reproduce/inventory/deadlines/reuse-effects.tsv) ／ dataset=all ／ [注意点と関連資料](questions.md#encoder-order)

`python -X utf8 catalog/query.py --example encoder-order`

<details><summary>4行 × 6列を開く</summary>

|ranker|rows|changed_scores|changed_order|changed_top|changed_ties|
|---|---|---|---|---|---|
|lexical|3920|0|0|0|0|
|e5|3920|810|0|0|0|
|siglip|3920|1480|14|0|0|
|fusion|3920|14|12|0|0|

</details>

<a id="encoder-top3"></a>

## 計算したベクトルを再利用すると上位3件の並びまで変わるか

**動画14本、各順位付けにつき3,920列**　three_plus は3件以上の候補がある列。first_difference は変化した最上位の順位。changed_top3 には上位のうち1か所でも順序が変わった列を含める。

[reuse-prefix.tsv](../reproduce/inventory/deadlines/reuse-prefix.tsv) ／ dataset=all ／ [注意点と関連資料](questions.md#encoder-top3)

`python -X utf8 catalog/query.py --example encoder-top3`

<details><summary>4行 × 10列を開く</summary>

|ranker|rows|empty|one_two|three_plus|changed_order|first_difference|changed_top3|changed_top5|changed_top10|
|---|---|---|---|---|---|---|---|---|---|
|lexical|3920|1472|516|1932|0|-|0|0|0|
|e5|3920|0|0|3920|0|-|0|0|0|
|siglip|3920|0|0|3920|14|4|0|2|2|
|fusion|3920|0|0|3920|12|13|0|0|0|

</details>

<a id="encoder-repeat"></a>

## 保存済みの検索順位をCPUで最初から符号化し直して再現できるか

**同じ箱の質問時刻を固定した2試行**　バッチ、文、画像の数を確認してからベクトルの一致、全順位と先頭の一致を比べる。実行記録のハッシュは別。

[repeat.tsv](../reproduce/inventory/deadlines/repeat.tsv) ／ 元の全行 ／ [注意点と関連資料](questions.md#encoder-repeat)

`python -X utf8 catalog/query.py --example encoder-repeat`

<details><summary>2行 × 10列を開く</summary>

|variant|batches|texts|captions|crops|vectors|different|rankings|order_equal|top_equal|
|---|---|---|---|---|---|---|---|---|---|
|causal|7|32|10|31|73|0|160|160|160|
|control|6|26|10|23|59|0|160|160|160|

</details>

<a id="cost"></a>

## 同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか

**方式別の計時と同一出力の確認**　通常実行と同じグラフが再現されたかを先に調べる。独立再計時の状態を見た上で指定関係、逆向き、辺数と所要秒を対応させる。

[掲載箇所](https://github.com/TakashiSasaki/SceneGraph/blob/eba7e8605ad6c717c6a7593cf975a94c612e0876/experiments/015/timing/test.md?plain=1#L9-L15) ／ time-L9 9〜15行 ／ [注意点と関連資料](questions.md#cost)

`python -X utf8 catalog/query.py --example cost`

<details><summary>5行 × 10列を開く</summary>

|方式|秒|基準比|独立再計時|通常との一致|正例回収|逆向き|辺数|形式指摘|採取時の最大GPU使用MiB|
|---|---|---|---|---|---|---|---|---|---|
|A-OQ-PQ|927.8|1.000|基準|60/60|14|18|226|31|5059|
|B-JG-PQ|620.7|0.669|対象|59/60|8|17|148|6|5059|
|A-OG-PG|663.0|1.000|基準|60/60|6|22|169|26|4483|
|A-OGD-FG|521.3|0.786|対象|60/60|6|19|151|22|5135|
|A-OQD-FG|529.0|0.798|対象|60/60|8|16|122|29|5135|

</details>

<a id="gaps"></a>

## まだ結論を出せない部分と、残りの試験はどれか

**最優先の要件と不足資料**　優先度P0の当初の要件から、利用できる証拠と残された課題を取り出す。作成後の進展は進捗記録で確認し、全行を現在の未完了数とは扱わない。

[requirements.tsv](../experiments/016/coverage_plan/requirements.tsv) ／ 優先=P0 ／ [注意点と関連資料](questions.md#gaps)

`python -X utf8 catalog/query.py --example gaps`

<details><summary>10行 × 5列を開く</summary>

|ID|判定したいこと|現在確認可能な範囲|未達部分|次の作業|
|---|---|---|---|---|
|G01|保存記録から日本語で所在を調べる|時刻を数値で与える索引・検索と根拠復元|全地点横断、現物台帳での同一個体・経路の検証|D01|
|G02|8種類の3時点を独立した実写で検証|開発外の映像と補助質問、場面別の対応はscenes.tsv|開発8・独立24場面、別場所と現物、同配置の再訪・更新撮影|D01|
|G03|未使用質問と人による独立審査|AIの画面上の正例と確認待ちの問い|独立240問と各場面10問、許容集合、二重確認と合議|D02|
|G04|時刻と原本への復元|相対時刻・PTSと画素照合、TUMと公開静止画の点検画面|全回答と全親子関係の監査、人が確認するまでの秒数・候補数|D03|
|G05|予定・試行・失敗・再開・再現|論理タスク、応答、再試行、出力固定。一部の再集計|501行から全試行と根拠への直接リンク、全条件の再集計|A01|
|G06|場面別の採用判断と失敗分析|開発と補助試験で部分的な回収と失敗例|現物を基準に全比較を終えた場面別推奨・精度・運用上の制限|D01|
|H01|個体・容器・固定位置、異時点の同一性|同一クリップの独立・位置・文字付き前向き追跡|外観と親の組合せ、双方向対応、カット後の複数仮説と誤結合|A09|
|H02|直接の親、祖先、方向と不明|直接の4述語、経路、循環・矛盾の保留。隣接を保持|前後奥行き、基準視点、隣接と方向による実検索|A10|
|H03|収納・取出し・通過、容器と物品の履歴|状態付き履歴の規則、頭部と手首を比べた15問のAI分類照合|自動イベント化と別々の最終目視・所在確認・移動時刻区間の保存|A11|
|H04|回顧検索と期限時点で再構築する検索|期限再選定と時刻上限、対象動画でのI4再構築|後日同定と当時の根拠を分ける回顧処理、全キャッシュの未来混入検査|A12|

</details>

<a id="history"></a>

## 最初から現在まで問いと評価方法はどう変わったか

**実験番号ごとの代表例**　各番号の代表的な観測または制約を一つずつ示す。評価単位が切り出し、物体、関係、所在へと変化するので、数値の大小で通算順位を付けない。

[observations.tsv](../catalog/observations.tsv) ／ 001〜016から各1件 ／ [注意点と関連資料](questions.md#history)

`python -X utf8 catalog/query.py --example history`

<details><summary>16行 × 8列を開く</summary>

|series|study|name|topic|finding|path|first|last|
|---|---|---|---|---|---|---|---|
|001|pilot|Qwen 2B・4B、RelTR、PGSG、DINO の出発点|記録|36件で異なる原画は34種類。DINO・Qwen・RelTRなどの単独出力を保存。PGSGのトークン対応は未検証。|experiments/001/RESULTS.md|5|17|
|002|failure|有効な出力を形式判定で落としていないか|形式|Qwen 2Bの36件中21件はJSON配列。4Bでは23件がJSONとして読めた。指定の構造に合うかは別の判定。|experiments/002/FAILURE_ANALYSIS.md|5|9|
|003|base|実写40枚で物体と有向関係を照合する基準|関係|選定した有向関係の回収は40枚中、Qwen単体19枚、DINOからQwenに渡すと8枚、RelTR単体15枚。|experiments/003/RESULTS.md|5|15|
|004|follow|候補の取りこぼしと関係の失敗を切り分ける|関係|同じ40枚でQwenの上限を768から1536にすると、形式正常は27→40枚、関係回収は19→21枚。|experiments/004/RESULTS.md|3|11|
|005|bbox|枠・ラベル・数値座標の渡し方|関係|同じDINO候補から関係を回収したのは座標を数値で渡すと10/40枚、枠とIDを描画すると4/40枚。|experiments/005/RESULTS.md|5|13|
|006|overlap|候補を2件に揃えた枠の表示と重なり|関係|候補を2件に限定。正解枠では数値20/40枚、描画21/40枚。DINO上位2件では両方式が同じ9枚で回収。|experiments/006/RESULTS.md|3|12|
|007|qsize|Qwen4 35B Q2_K と Qwen3-VL 4B Q4_K_M|関係|Qwen4-35B-A3B Q2_Kで16/40枚、Qwen3-VL 4B Q4_K_Mで21/40枚。世代と量子化も異なる。|experiments/007/RESULTS.md|5|12|
|008|crop|全景と2〜4物体の切り出し|関係|DINO候補を2〜4個ずつ組み合わせると、374要求ずつで原画17/40枚、切り出し18/40枚の関係を回収。|experiments/008/RESULTS.md|9|17|
|009|yesno|関係列挙と述語・方向別の質問|関係|Qwen自身の候補では関係列挙で15/40枚、個別質問で21/40枚。逆方向への肯定も別途調べる。|experiments/009/RESULTS.md|3|10|
|010|wording|ID順、正逆方向、質問表現による偏り|方向|20枚でIDを入れ替えて確認。質問文Aでは正方向と逆方向の両方で40回答中38件が肯定。|experiments/010/RESULTS.md|3|13|
|011|with-count|個数だけ指定して切り出し画像を自由記述|形式|物体数を指定した自由記述では、Qwenの4物体候補25組中24組が完了。残る1組は反復し上限に到達。|experiments/011/RESULTS.md|7|14|
|012|no-count|同じ切り出しを物体数の指定なしで記述|形式|同じ342組の自由記述で物体数ありの途中終了は1件、なしは14件。記述内容の人手評価とは別。|experiments/012/RESULTS.md|9|17|
|013|three|Gemma 4 E4B・Qwen・DINO の枠を比較|検出|選定した2物体がそろったのは40枚中Gemmaで20枚、Qwenで34枚、DINOで28枚。|experiments/013/RESULTS.md|3|11|
|014|pipelines|Qwen と Gemma で記述・抽出・直接判定を分担|関係|両端がそろうのは34/40枚。Gemmaの直接判定は9枚、ペア選択は23枚で正しく回収。各画像1正例を採点。|experiments/014/RESULTS_v2.md|1|14|
|015|test|独立60枚で DINO の候補置換と追加を検証|関係|独立60枚でDINO追加時の回収はQwenで14→14枚、Gemmaで6→7枚。Gemmaの予測辺は169→656本。|experiments/015/replication/INDEPENDENT.md|11|22|
|016|panel|棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較|収納|収納の実写で種類と位置が一致したのは121枠中Qwen一括0件、Gemma一括3件、DINOと包含規則18件。関係は各0/47本。|experiments/016/still_storage/BASE_RESULTS.md|7|16|

</details>

<a id="replay"></a>

## GitHubからどの範囲を追試できるか

**開封実験の匿名取得に必要なファイル**　写真と認識記録の2本で検索順位を再計算できる。サーバーログは任意。ZIP名、圧縮バイト数、SHA-256を確認し、ほかの試験は配布一覧から選ぶ。

[packages.tsv](../catalog/packages.tsv) ／ 016-nested- で始まるZIP ／ [注意点と関連資料](questions.md#replay)

`python -X utf8 catalog/query.py --example replay`

<details><summary>3行 × 5列を開く</summary>

|package|release|bytes|files|sha256|
|---|---|---|---|---|
|016-nested-images|evidence-nested-20261226|3085721|30|ddc81151fe0ca902f2e6165d10e06ec6089de2d637bc7d949ad3df825b06d963|
|016-nested-logs|evidence-nested-20261226|55354|4|79e119fff4e873de84710c5a48131e6b6f3aa2869e572cfd270bfa1689f11ebb|
|016-nested-records|evidence-nested-20261226|15516649|1573|14964afd8b6a0492b88187269a09b533360e3d75e6a169689a1a02ced7a8c14b|

</details>

<a id="reuse"></a>

## 同じ写真や切り出しを別の実験で何度使っているか

**開発群と検証群など代表的な10組**　同じファイル、同じ切り出し、復号後の同じRGBを分ける。横線は比較値なし。重複ゼロの組でも似た別コマや同じ部屋までは除外できない。

[overlap.tsv](../catalog/overlap.tsv) ／ 比較する画像群の組を指定 ／ [注意点と関連資料](questions.md#reuse)

`python -X utf8 catalog/query.py --example reuse`

<details><summary>10行 × 5列を開く</summary>

|left|right|files|crops|rgbs|
|---|---|---|---|---|
|003|dev40|40|-|-|
|003|test60|0|-|-|
|011|012|40|225|-|
|dev40|test60|0|-|-|
|objects56|objects60|0|-|-|
|head|combined|44|-|-|
|wrist10|combined|10|-|-|
|scene|video|-|-|11|
|ego-q03|ego-all|570|-|570|
|tum-q03|tum-all|0|-|181|

</details>
