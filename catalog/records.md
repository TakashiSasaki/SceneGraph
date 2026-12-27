# 実験016で画像ごとの出力を調べる

[問い別の案内](questions.md) ｜ [画像別の採点は003〜015](images.md) ｜ [36問の所在検索](cases.md) ｜ [登録条件の範囲](conditions.md) ｜ [版の違い](versions.md)

**[検索画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html)** して「016の出力」を開きます。たとえば本棚は `book-common-v1`、収納は `storage-v1` です。方法を選び、同じ画像で片方だけが物体を返す例を開けます。

## 知りたいことと分析の入口

最初の2列は比較する実行と方法です。物体を1件以上含む画像を左右で突き合わせ、両方、片方だけ、どちらにもない場合を数えます。最後の列から対象ごとの評価や失敗の中身を読めます。

|問いと実行|左 / 右|比較対象|両方|左のみ|右のみ|どちらもなし|左 / 右の関係あり|次に調べる資料|
|---|---|---:|---:|---:|---:|---:|---:|---|
|TUM動画の全選択コマでしきい値を変更する `tum-k2-v1`|`R2-D` / `R2-low`|1185|1185|0|0|0|0 / 0|[動画14本の検出枠・しきい値・上限・親の効果を見る](../reproduce/inventory/k2-detection/README.md)|
|EgoVizの全選択コマで親の推定を比較する `ego-k2-v1`|`R2-D` / `R2-geo`|915|894|0|0|21|0 / 363|[動画14本の検出枠・しきい値・上限・親の効果を見る](../reproduce/inventory/k2-detection/README.md)|
|合成図でDINOの追加が候補再確認の成否を変えたか `synthetic-pilot-v1`|`R6-noD-Q` / `R6-withD-Q`|8|4|0|0|4|4 / 4|[合成図の物品と親の位置、名前、関係の向きを照合する](../reproduce/inventory/diagrams/README.md)|
|実写8枚で直接生成と再確認の成否を比べる `ego-pilot-v1`|`R1-G` / `R4-G`|8|4|0|0|4|4 / 4|[実写8収録で場所を尋ねたときの候補と順位を照合する](../reproduce/inventory/ego-search/README.md)|
|箱の8枚でどの時刻に物品を出力できたか `box-anchor-v1`|`R3-Q` / `R3-G`|8|5|0|3|0|5 / 8|[箱の約19秒で過去の画像を何枚使うと候補が変わるか](../reproduce/inventory/box-anchors/README.md)|
|公開写真38枚で両モデルの直接生成に物体が入ったか `public-v1`|`R1-Q` / `R1-G`|38|0|0|12|26|0 / 12|[公開静止画の記述・直接生成と過去の10枚の重複](../reproduce/inventory/public-stills/direct/README.md)|
|同じ38枚で位置や名前の差を調べる前に分割の効果を見る `public-tile-v1`|`R2-tile` / `R2-full-tile`|38|38|0|0|0|0 / 0|[DINOが名前を出せる範囲と、小物の検出・質問別の成績](../reproduce/inventory/public-stills/DETECTION.md)|
|本棚で正常終了が空のグラフを含むか `book-common-v1`|`R1-Q` / `R1-G`|8|0|0|8|0|0 / 8|[巻号の位置はグラフに残るか、周囲の語で絞れるか](../experiments/016/book_graphs/README.md)|
|収納でDINOの候補を渡すとどう変わるか `storage-v1`|`R1-Q` / `R3-Q`|54|2|1|43|8|3 / 44|[5収録で直接目撃と後続の根拠を同時検索](../reproduce/inventory/storage-v1/README.md)|
|同じ切り替えをGemmaで試すとどうか `storage-v1`|`R1-G` / `R3-G`|54|8|0|41|5|8 / 48|[5収録で直接目撃と後続の根拠を同時検索](../reproduce/inventory/storage-v1/README.md)|
|実写36枚で候補を返す写真は同じか `scene-v1`|`R1-Q` / `R1-G`|36|1|3|15|17|3 / 15|[実写36枚で質問の対象を写真と枠まで照合](../reproduce/inventory/scene-v1/README.md)|
|合成の同じ画像でしきい値を下げる効果はあるか `synthetic-all-v1`|`R2-D` / `R2-low`|288|244|0|44|0|0 / 0|[台本画像の不足時刻と情報を補う対照](../experiments/016/synthetic_eval/PILOT.md)|

- **本棚**　両モデルとも8件の処理が正常終了しました。Qwenは8件すべてで記録に物体がなく、Gemmaは8件とも物体と関係を返しました。本を区別して見つけられるかは[タイトル・背表紙と検索](../experiments/016/book_graphs/README.md)で確認します。
- **収納**　R1はモデルが直接作成、R3はDINOの候補をモデルが再確認。R4はR1とDINOの候補を合わせます。物体数の増加から収納先が正しいとは判断できません。[移動後の所在の採点](../reproduce/inventory/storage-v1/README.md)を確認します。
- **DINO**　上の合成試験では0.30と0.20を比較します。関係を付けないR2-D、R2-lowと、位置規則を使うR2-geoを分けます。[生成・再確認手順](../experiments/016/recognition.py)と[再構成手順](../reproduce/inventory/checkpoints/README.md)があります。

## 数え方と収録範囲

公開ZIPのうち、画像単位の出力か再検索の記録がある124件の収録元を照合しました。同じ設定と集計をまとめた[時点別の一覧](record-versions.tsv)から、登録内容ごとに最後の公開時点を選びます。公開コピーをまとめた後の各版を足すと33,524行になります。以前の版から継続した5,290行は、画像ごとの内容の一致を確認しました。画像別は102実行、635組の実行と方式です。全対象に記録がある方式は548組、一部のみは7組、未出力は80組です。これらは登録と確認できた出力の範囲です。今後のGPU処理の件数や、実験全体の進捗率には使えません。

各入力ファイルのSHA-256で区別すると、予定3,859種類のうち3,859種類に出力があります。切り出しや違う時刻のコマを含みます。同じ場面や同じ物体を別の画像から見た場合は独立とみなさず、[入力の重複](cohorts.md)を参照してください。

|表|何を取り出せるか|
|---|---|
|[実行別](record-sets.tsv)・[方式別](record-methods.tsv)|出力の予定、書き出し、正常終了、失敗、物体・関係の有無。画像と再検索を別に読む|
|[画像別](record-images.tsv.gz)|68,532枠のうち書き出し28,234件、未出力40,298件。入力SHA-256と行番号、25,493件は選択された試行と応答ファイルも記録|
|[再検索](record-queries.tsv)|設問と方式の組14件。書き出し8件。未出力の設問は旧設定も含む。同じ動画の[全コマの診断](../reproduce/inventory/requery/README.md)で候補を確認|
|[照合対象](record-files.tsv)・[集計時点より後の履歴](record-tails.tsv)|ZIP、ファイル、照合値。bin-wisdom-transfer-v1は集計時点より検出の履歴が3行長く、出力を追加で確認できないため分離|

画像別の結果で正常終了は23,965件です。以下の内訳は重複しません。文字だけ・個数だけを目的とする方法もあります。複数の方式で同じ候補や同じ前段を再利用するので、行数を推論回数には換算できません。

|保存された内容|件数|画像別表の form|
|---|---:|---|
|物体と関係|5,650|`with_edges`|
|物体だけ|15,232|`nodes_only`|
|説明や文字だけ|1,637|`text_only`|
|個数だけ|268|`count_only`|
|いずれもなし|1,178|`empty`|

ほかに前段失敗2,751件、不完全433件、形式不正528件、打ち切り557件があります。前段失敗のうち2,741件は対応する試行がありません。未出力（pending）では個数を欠測のまま保ちます。出力の有無を調べるときと、正誤を採点するときの分母を分けてください。

### 同じ画像で2方式を調べる

`--presence` に nodes（物体）、edges（関係）、text（文字）、count（個数）、ok（処理正常）、empty（正常かつ空）、exported（書き出し済み）を指定できます。exported以外で未出力を含む比較は pending に分けます。

~~~powershell
python -X utf8 catalog/query.py record-methods --where run=storage-v1 --columns method,planned,ok,nonempty_nodes,with_edges
python -X utf8 catalog/query.py --compare-records storage-v1 R1-Q R3-Q --presence edges --where result=right_only --columns image_id,left_form,right_form --limit 4
python -X utf8 catalog/query.py records --where run=book-common-v1 --where method=R1-Q --columns image_id,form,package,line,output_package
python -X utf8 catalog/query.py record-queries --where run=box-requery-v2 --columns method,planned_frames,status,candidates
~~~

### 一つの記録を公開ZIPから読む

必要なファイルは `package`（最終記録）または `output_package`（その前の処理結果）で選びます。次は本棚の例です。ZIPを展開せずインデックス、指定されたファイル、JSONLの該当行を照合します。保存場所を変えた場合は `--archives` を付けます。

~~~powershell
python -B -X utf8 reproduce/restore.py --download-only 016-inventory
python -B -X utf8 catalog/read_record.py prediction book-common-v1 R1-Q photo_b1629e82d64_00000000
python -B -X utf8 catalog/read_record.py output book-common-v1 R1-Q photo_b1629e82d64_00000000
~~~

本棚の1件は処理上は正常で物体数は0です。保存された応答のどこで情報が失われるかを確認する入口になります。再検索では `answer`、実行名、方式、設問IDの順に指定します。全件を照合する方法は[再構築手順](METHOD.md)にあります。

### 実行を選ぶ

|実行|分析資料|対象|方式|出力 / 登録|正常|物体あり|関係あり|
|---|---|---:|---:|---:|---:|---:|---:|
|`storage-v1`|[5収録で直接目撃と後続の根拠を同時検索](../reproduce/inventory/storage-v1/README.md)|画像 54|16|864 / 864|491|367|171|
|`book-common-v1`|[本棚の書名、巻号、ケースの印字で検索](../experiments/016/measurements/BOOKS.md)|画像 8|16|128 / 128|115|96|64|
|`tum-k2-v1`|[動画14本の検出枠・しきい値・上限・親の効果を見る](../reproduce/inventory/k2-detection/README.md)|画像 1185|16|4740 / 18960|4740|4740|520|
|`ego-k2-v1`|[動画14本の検出枠・しきい値・上限・親の効果を見る](../reproduce/inventory/k2-detection/README.md)|画像 915|16|3660 / 14640|3660|3593|363|
|`synthetic-pilot-v1`|[合成図の物品と親の位置、名前、関係の向きを照合する](../reproduce/inventory/diagrams/README.md)|画像 8|16|128 / 128|103|81|39|
|`ego-pilot-v1`|[実写8収録で場所を尋ねたときの候補と順位を照合する](../reproduce/inventory/ego-search/README.md)|画像 8|16|128 / 128|88|70|44|
|`public-v1`|[静止画38枚でDINOの候補をQwenとGemmaで再判定する](../reproduce/inventory/public-stills/refine/README.md)|画像 38|16|608 / 608|425|329|164|
|`public-tile-v1`|[DINOが名前を出せる範囲と、小物の検出・質問別の成績](../reproduce/inventory/public-stills/DETECTION.md)|画像 38|3|114 / 114|114|114|0|
|`scene-v1`|[実写36枚で質問の対象を写真と枠まで照合](../reproduce/inventory/scene-v1/README.md)|画像 36|16|576 / 576|444|331|200|
|`synthetic-all-v1`|[合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md)|画像 288|16|4608 / 4608|4003|2951|1656|
|`box-k2-v1`|[同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](../reproduce/inventory/box-history/README.md)|画像 60|16|960 / 960|544|405|199|
|`box-anchor-v1`|[箱の約19秒で過去の画像を何枚使うと候補が変わるか](../reproduce/inventory/box-anchors/README.md)|画像 8|16|128 / 128|80|61|34|
|`box-requery-v2`|[動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](../reproduce/inventory/requery/README.md)|設問 1|6|6 / 6|0|-|-|
|`i5-tum-q03-v1`|[同じ机で最後の候補時刻が合うと、物品の枠も合うか](../reproduce/inventory/requery/desk/RESULTS.md)|設問 1|2|2 / 2|0|-|-|
|`bin-armbench-v1`|[実写の箱で同型品と重なった日用品の位置・数を数える](../experiments/016/bin_media/RESULTS.md)|画像 6|3|18 / 18|18|18|0|
|`bin-graphs-v1`|[直接回答、位置検出、グラフからの個数](../experiments/016/bin_media/graph_compare/RESULTS.md)|画像 30|13|390 / 390|230|154|116|
|`bin-wisdom-direct-v1`|[WISDOM の別20配置で直接個数と検出を照合](../experiments/016/bin_counts/holdout/direct/RESULTS.md)|画像 40|2|80 / 80|80|0|0|
|`bin-wisdom-transfer-v1`|[WISDOM の別20配置で直接個数と検出を照合](../experiments/016/bin_counts/holdout/direct/RESULTS.md)|画像 40|3|18 / 120|0|0|0|
|`bin-wisdom-transfer-v2`|[WISDOM の別20配置で直接個数と検出を照合](../experiments/016/bin_counts/holdout/direct/RESULTS.md)|画像 40|3|120 / 120|120|120|0|
|`bin-wisdom-v1`|[実写の箱で同型品と重なった日用品の位置・数を数える](../experiments/016/bin_media/RESULTS.md)|画像 24|3|72 / 72|72|72|0|
|`book-shelf-v1`|[本棚の書名、巻号、ケースの印字で検索](../experiments/016/measurements/BOOKS.md)|画像 8|4|32 / 32|32|32|0|
|`book-single-v1`|[本棚の書名、巻号、ケースの印字で検索](../experiments/016/measurements/BOOKS.md)|画像 8|4|32 / 32|32|32|0|
|`box-gap-v1`|[箱の見落としと名称の読み替え、前後の映像](../experiments/016/measurements/BOX.md)|画像 510|16|2040 / 8160|2040|2040|332|
|`cpu2-book-common-v1`|[本棚の書名、巻号、ケースの印字で検索](../experiments/016/measurements/BOOKS.md)|画像 8|4|32 / 32|32|32|6|
|`cpu2-book-shelf-v1`|[本棚の書名、巻号、ケースの印字で検索](../experiments/016/measurements/BOOKS.md)|画像 8|4|32 / 32|32|32|0|
|`cpu2-book-single-v1`|[本棚の書名、巻号、ケースの印字で検索](../experiments/016/measurements/BOOKS.md)|画像 8|4|32 / 32|32|32|0|
|`cpu2-rack-common-v1`|[実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md)|画像 6|4|24 / 24|24|24|3|
|`cpu2-rack-logistics-v1`|[実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md)|画像 6|4|24 / 24|24|24|1|
|`cpu2-rack-single-v1`|[実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md)|画像 6|4|24 / 24|24|24|4|
|`cpu2-revisit-v1`|[撮り直しで変わったのは視点か物の配置か](../experiments/016/revisit/RESULTS.md)|画像 160|4|640 / 640|640|640|115|
|`deadline-gap-ego-v1`|[動画14本の検出枠・しきい値・上限・親の効果を見る](../reproduce/inventory/k2-detection/README.md)|画像 114|2|228 / 228|228|228|43|
|`deadline-gap-tum-v1`|[動画14本の検出枠・しきい値・上限・親の効果を見る](../reproduce/inventory/k2-detection/README.md)|画像 63|2|126 / 126|126|126|30|
|`dense-direct-v1`|[20点以上が重なる箱で個数・位置を比較](../experiments/016/dense_eval/RESULTS.md)|画像 32|4|128 / 128|128|0|0|
|`extra-views-v1`|[倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](../reproduce/inventory/render-v1/refine/views/README.md)|画像 54|16|864 / 864|520|383|185|
|`fs-v1-ego-ego_7115c084e3af-k2-G`|[実写14収録のコマ選択と DINO・Qwen・Gemma](../experiments/016/frame_mix/README.md)|画像 60|2|2 / 120|0|0|0|
|`fs-v1-ego-ego_7115c084e3af-k2-Q`|[実写14収録のコマ選択と DINO・Qwen・Gemma](../experiments/016/frame_mix/README.md)|画像 60|2|2 / 120|2|2|2|
|`household-common-v1`|[家庭用品の枠・名称・検索を通した再集計](../reproduce/inventory/household-v1/README.md)|画像 24|16|384 / 384|247|207|122|
|`household-kinds-v1`|[日用品の可視領域、検出、商品名による動画検索](../experiments/016/household_eval/README.md)|画像 24|4|96 / 96|96|96|14|
|`household-onekind-v1`|[日用品の可視領域、検出、商品名による動画検索](../experiments/016/household_eval/README.md)|画像 24|4|96 / 96|96|96|17|
|`household-oneproduct-v1`|[日用品の可視領域、検出、商品名による動画検索](../experiments/016/household_eval/README.md)|画像 24|4|96 / 96|96|96|0|
|`household-products-v1`|[日用品の可視領域、検出、商品名による動画検索](../experiments/016/household_eval/README.md)|画像 24|4|96 / 96|96|96|0|
|`household-repeat-v1`|[家庭用品・机・合成収納で生成設定を変える](../reproduce/inventory/repetition/README.md)|画像 3|8|24 / 24|18|4|2|
|`household-schema-rest-v1`|[入れ子収納・本棚・倉庫・日用品で出力順を変える](../experiments/016/order_eval/RESULTS.md)|画像 21|4|84 / 84|77|57|56|
|`household-schema-v1`|[入れ子収納・本棚・倉庫・日用品で出力順を変える](../experiments/016/order_eval/RESULTS.md)|画像 3|6|18 / 18|15|12|12|
|`nested-v1`|[開封・包み・下段を日本語で探す](../experiments/016/nested_lookup/ALL.md)|画像 30|16|480 / 480|373|288|180|
|`objects-inventory-v1`|[候補を絞ると何を失うか、名称欠落を救えるか](../experiments/016/objects_transfer/inventory/README.md)|画像 56|6|336 / 336|313|192|129|
|`photo-order-v1`|[入れ子収納・本棚・倉庫・日用品で出力順を変える](../experiments/016/order_eval/RESULTS.md)|画像 14|4|56 / 56|47|25|24|
|`public-ocr-v1`|[日本語質問の変換、順位付け、不在時の案内](../experiments/016/measurements/RETRIEVAL.md)|画像 38|5|190 / 190|190|0|0|
|`public-single-v1`|[DINOが名前を出せる範囲と、小物の検出・質問別の成績](../reproduce/inventory/public-stills/DETECTION.md)|画像 38|4|152 / 152|152|152|0|
|`public-text-v1`|[日本語質問の変換、順位付け、不在時の案内](../experiments/016/measurements/RETRIEVAL.md)|画像 38|6|228 / 228|228|225|0|
|`rack-common-v1`|[実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md)|画像 6|16|96 / 96|58|45|17|
|`rack-logistics-v1`|[実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md)|画像 6|4|24 / 24|24|24|1|
|`rack-single-v1`|[実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md)|画像 6|4|24 / 24|24|24|4|
|`rack-tiles-common-v1`|[倉庫写真の分割と小さい荷物の検出](../experiments/016/measurements/RACK_WINDOWS.md)|画像 120|2|240 / 240|240|236|0|
|`rack-tiles-logistics-v1`|[倉庫写真の分割と小さい荷物の検出](../experiments/016/measurements/RACK_WINDOWS.md)|画像 120|2|240 / 240|240|238|0|
|`rack-tiles-single-v1`|[倉庫写真の分割と小さい荷物の検出](../experiments/016/measurements/RACK_WINDOWS.md)|画像 120|2|240 / 240|240|240|0|
|`render-pilot-v1`|[合成3Dの8場面24配置で物品・収納履歴を評価](../experiments/016/measurements/ALL_3D.md)|画像 6|16|96 / 96|48|35|16|
|`render-repeat-v1`|[家庭用品・机・合成収納で生成設定を変える](../reproduce/inventory/repetition/README.md)|画像 6|8|48 / 48|29|0|0|
|`render-single-v1`|[合成3Dの8場面24配置で物品・収納履歴を評価](../experiments/016/measurements/ALL_3D.md)|画像 6|4|24 / 24|24|24|0|
|`render-stage-G-v2`|[物品列挙・局所検出・関係確認を分けた段階方式](../experiments/016/stage_audit/RENDER_RESULTS.md)|画像 6|6|36 / 36|7|7|1|
|`render-stage-Q-v2`|[物品列挙・局所検出・関係確認を分けた段階方式](../experiments/016/stage_audit/RENDER_RESULTS.md)|画像 6|6|36 / 36|18|15|9|
|`render-tile-v1`|[合成3Dの8場面24配置で物品・収納履歴を評価](../experiments/016/measurements/ALL_3D.md)|画像 6|3|18 / 18|18|18|0|
|`render-v1`|[3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md)|画像 138|16|2208 / 2208|1277|957|487|
|`scope-grid-G-t0-d0-b20-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|4|24 / 24|1|1|1|
|`scope-grid-G-t0-d0-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|1|1|1|
|`scope-grid-G-t0-d1-b20-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|4|24 / 24|1|1|1|
|`scope-grid-G-t0-d1-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|1|1|1|
|`scope-grid-G-t0-d2-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|1|1|1|
|`scope-grid-G-t1-d0-b20-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|4|24 / 24|0|0|0|
|`scope-grid-G-t1-d0-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|0|0|0|
|`scope-grid-G-t1-d1-b20-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|4|24 / 24|0|0|0|
|`scope-grid-G-t1-d1-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|0|0|0|
|`scope-grid-G-t1-d2-b20-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|4|24 / 24|0|0|0|
|`scope-grid-G-t1-d2-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|0|0|0|
|`scope-grid-Q-t0-d0-b20-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|4|24 / 24|7|7|7|
|`scope-grid-Q-t0-d0-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|1|1|1|
|`scope-grid-Q-t0-d1-b20-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|4|24 / 24|7|7|7|
|`scope-grid-Q-t0-d1-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|2|2|2|
|`scope-grid-Q-t0-d2-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|2|2|2|
|`scope-grid-Q-t1-d0-b20-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|4|24 / 24|0|0|0|
|`scope-grid-Q-t1-d0-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|0|0|0|
|`scope-grid-Q-t1-d1-b20-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|4|24 / 24|4|4|4|
|`scope-grid-Q-t1-d1-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|0|0|0|
|`scope-grid-Q-t1-d2-b20-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|4|24 / 24|6|6|6|
|`scope-grid-Q-t1-d2-b30-v1`|[入れ子収納の全72条件をどう比較するか](../experiments/016/scope_grid/RESULTS.md)|画像 6|2|12 / 12|0|0|0|
|`transfer-v1`|[一般画像で選んだ方式が収納写真で通用するか](../experiments/016/still_storage/TRANSFER_RESULTS.md)|画像 24|12|288 / 288|188|156|152|
|`tum-local-v1`|[全景と切り出しで同じ対象の判定を比較](../experiments/016/local_compare/reports/tum-r6-v1/REPORT.md)|画像 6|8|48 / 48|35|34|26|
|`tum-ocr-v1`|[全景と切り出しで同じ対象の判定を比較](../experiments/016/local_compare/reports/tum-r6-v1/REPORT.md)|画像 6|5|30 / 30|30|0|0|
|`tum-pilot-v1`|[連続撮影の予備試験と隣接・支持・項目順](../experiments/016/measurements/PILOT.md)|画像 6|16|96 / 96|67|58|31|
|`tum-repeat-v1`|[家庭用品・机・合成収納で生成設定を変える](../reproduce/inventory/repetition/README.md)|画像 6|8|48 / 48|36|13|6|
|`tum-staged-G-v2`|[机・戸棚・部屋で段階ごとの候補と親を調べる](../experiments/016/stage_audit/reports/tum/REPORT.md)|画像 6|6|36 / 36|18|18|15|
|`tum-staged-Q-v2`|[机・戸棚・部屋で段階ごとの候補と親を調べる](../experiments/016/stage_audit/reports/tum/REPORT.md)|画像 6|6|36 / 36|23|7|4|
|`cpu-book-common-v1`|[本棚の書名、巻号、ケースの印字で検索](../experiments/016/measurements/BOOKS.md)|画像 8|4|0 / 32|0|0|0|
|`cpu-book-shelf-v1`|[本棚の書名、巻号、ケースの印字で検索](../experiments/016/measurements/BOOKS.md)|画像 8|4|0 / 32|0|0|0|
|`cpu-book-single-v1`|[本棚の書名、巻号、ケースの印字で検索](../experiments/016/measurements/BOOKS.md)|画像 8|4|0 / 32|0|0|0|
|`cpu-rack-common-v1`|[実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md)|画像 6|4|0 / 24|0|0|0|
|`cpu-rack-logistics-v1`|[実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md)|画像 6|4|0 / 24|0|0|0|
|`cpu-rack-single-v1`|[実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md)|画像 6|4|0 / 24|0|0|0|
|`ego-k2-r5-G-v2`|[実写14収録のコマ選択と DINO・Qwen・Gemma](../experiments/016/frame_mix/README.md)|画像 915|2|0 / 1830|0|0|0|
|`ego-k2-r5-Q-v2`|[実写14収録のコマ選択と DINO・Qwen・Gemma](../experiments/016/frame_mix/README.md)|画像 915|2|0 / 1830|0|0|0|
|`render-stage-G-v1`|[物品列挙・局所検出・関係確認を分けた段階方式](../experiments/016/stage_audit/RENDER_RESULTS.md)|画像 6|6|0 / 36|0|0|0|
|`render-stage-Q-v1`|[物品列挙・局所検出・関係確認を分けた段階方式](../experiments/016/stage_audit/RENDER_RESULTS.md)|画像 6|6|0 / 36|0|0|0|
|`tum-k2-r5-G-v2`|[実写14収録のコマ選択と DINO・Qwen・Gemma](../experiments/016/frame_mix/README.md)|画像 1185|2|0 / 2370|0|0|0|
|`tum-k2-r5-Q-v2`|[実写14収録のコマ選択と DINO・Qwen・Gemma](../experiments/016/frame_mix/README.md)|画像 1185|2|0 / 2370|0|0|0|
|`box-requery-v1`|[箱の見落としと名称の読み替え、前後の映像](../experiments/016/measurements/BOX.md)|設問 1|6|0 / 6|0|-|-|
