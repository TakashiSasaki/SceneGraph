# 追試・追加分析 の分析資料

[総目次](../README.md) ｜ [問いから探す](../questions.md) ｜ [収録した版 2cf95e78](https://github.com/TakashiSasaki/SceneGraph/tree/2cf95e781d44b4c0de031636c167725b51ffcb10)

[取得する ZIP と最小構成を選ぶ](reproduce.md#archive) ｜ [CPU 1枚で固定36方式を動かす](reproduce.md#cpu) ｜ [入れ子収納で中身から直接の親箱まで残ったか](reproduce.md#direct) ｜ [Gemma の反復抑制を同じ入力で再検証](reproduce.md#penalty) ｜ [公開動画50本の検出・収納動作・所在を検算](reproduce.md#perception) ｜ [保存した認識要求から検索まで復元する](reproduce.md#recognition) ｜ [P7 ボトルと親箱を同時に見せたらどうなるか](reproduce.md#p7) ｜ [P7 の入れ物を主語・目的語の順で取り違えるか](reproduce.md#p7-order) ｜ [最後に見た原画を公開データで照合する](reproduce.md#lookup) ｜ [物品の候補を1件から3件に増やす](reproduce.md#location) ｜ [24枚の DINO 検出を CPU と GPU で照合](reproduce.md#cpu-dino) ｜ [Qwen・Gemma・DINO の単独と全7組で検出](reproduce.md#seven) ｜ [品名を短く指定すると見落としは減るか](reproduce.md#brief) ｜ [物品を列挙した候補が正しい所在案内につながるか](reproduce.md#links) ｜ [位置の説明を含む品名と枠の失敗を分離](reproduce.md#name-check) ｜ [反復ペナルティで収納先の検出は良くなるか](reproduce.md#penalty-panel) ｜ [検出をやり直したときの収納先の再現性](reproduce.md#linked) ｜ [座標の小数点以下5・3・2桁で選択が変わるか](reproduce.md#round) ｜ [11動画を横断した時刻検索と収録内検索](reproduce.md#probes) ｜ [方式名を隠して候補と辺を目視する](reproduce.md#blind) ｜ [最初のファイル・条件・配布一覧の固定版](reproduce.md#snapshot) ｜ [グリッドサーチの組み合わせ数と実処理数](reproduce.md#workload) ｜ [家庭用品の枠・名称・検索を通した再集計](reproduce.md#house) ｜ [形式は正しいのに空のグラフが返る頻度](reproduce.md#health) ｜ [3D全8場面の物品・時刻・経路と追加視点](reproduce.md#render) ｜ [家庭用品・机・合成収納で生成設定を変える](reproduce.md#repetition) ｜ [実写の箱と机で質問後に画像を再確認する](reproduce.md#requery) ｜ [実写36枚で質問の対象を写真と枠まで照合](reproduce.md#scene) ｜ [5収録で直接目撃と後続の根拠を同時検索](reproduce.md#storage) ｜ [静止画40枚で項目順と関係判定器の効果を照合](reproduce.md#paired) ｜ [公開時点ごとの収録内容・出典・制約](reproduce.md#releases)

<a id="archive"></a>

## 取得する ZIP と最小構成を選ぶ

**追試**　[保存した推論を生の応答から追試する](../../reproduce/ARCHIVES.md)

**追試**　認証情報とモデル重みのないクローンで保存記録を取得し検算。再現したい時点のタグと対応コードをそろえる。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/ARCHIVES.md?plain=1#L1-L5)

Gitの集計、公開応答の再採点、素材からの推論を区別。配布単位、必要な依存、ファイルサイズ、照合値を確認する。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[assets.json](../../reproduce/assets.json)|-|`-`|
|[restore.py](../../reproduce/restore.py)|-|`-`|

**関連文書**

- [少ないダウンロードで追試を始める](../../reproduce/MINIMAL.md)　`MINIMAL.md`
- [公開版の追試](../../reproduce/README.md)　`README.md`
- [シーングラフ実験の追試用データ 2026年12月21日版](../../reproduce/RELEASE.md)　`RELEASE.md`

**分析の問い**　[GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="cpu"></a>

## CPU 1枚で固定36方式を動かす

**追試**　[静止画1枚で推論をやり直したときの差](../../reproduce/results/CPU.md)

**追試**　開発写真1枚の36方式中、GPUとCPUの両方で辺がないのは21方式。片方以上に辺のある15方式で対応する辺の全一致は1方式。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/results/CPU.md?plain=1#L1-L5)

入力を固定した再生と最初からの生成を区別。動作確認の1枚は一般性能の根拠にできない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[results/cpu-first36.json](../../reproduce/results/cpu-first36.json)|-|`-`|
|[results/cpu-fixed36.json](../../reproduce/results/cpu-fixed36.json)|-|`-`|

**関連文書**

- [CPUで静止画の36方式を推論し直す](../../reproduce/CPU.md)　`CPU.md`

**分析の問い**　[GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="direct"></a>

## 入れ子収納で中身から直接の親箱まで残ったか

**再集計**　[完成したグラフに物品と箱が残ったのに、なぜ探せなかったか](../../reproduce/DIRECT_EDGES.md)

**収納**　入れ子432グラフのうち正式な採点に使えたのは44件。中身と箱がそろった延べ9件は全て同じP7で、これを主語にした辺はなかった。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/DIRECT_EDGES.md?plain=1#L1-L5)

72条件で直接辺と2段経路を分け、位置、種類、同時提示、判定、時間を追う。全条件は同じ合成6枚を再利用。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[results/direct-edges.tsv](../../reproduce/results/direct-edges.tsv)|8|`model group n complete positions position_hits child_typed both_typed hits reverse`|
|[results/item-edges.tsv](../../reproduce/results/item-edges.tsv)|9|`run mode image item parent item_id parent_id initial_item initial_parent same_pair usable_same_pair task first_run first_task outgoing incoming`|
|[results/parent-options.tsv](../../reproduce/results/parent-options.tsv)|80|`model policy order extra images calls helpers main edges items both item_both shown item_shown chain item_chain …`|
|[results/threshold-calls.tsv](../../reproduce/results/threshold-calls.tsv)|24|`model tiles depth threshold empty_pools groups first_calls split_calls initial_s total_s global_ok local_ok both_ok only_global_ok only_local_ok neither_ok …`|

**関連文書**

- [DINOを加えると箱の中身を見つけやすくなるか](../../reproduce/CONTENTS.md)　`CONTENTS.md`
- [モデルが中身と親箱を同じ要求で指定できたか](../../reproduce/PARENT_OPTIONS.md)　`PARENT_OPTIONS.md`
- [Grounding DINOのしきい値と関係判定にかかった時間](../../reproduce/THRESHOLD.md)　`THRESHOLD.md`

**分析の問い**　[多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [物品と親箱は同じ質問に提示されていたか](../questions.md#pool) ｜ [何を総当たりしていて、独立の試行はいくつか](../questions.md#grid) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost)

<a id="penalty"></a>

## Gemma の反復抑制を同じ入力で再検証

**追試**　[Gemmaの品名が途中で繰り返された1枚を検算する](../../reproduce/FIRST_RETRY.md)

**追試**　1枚の打ち切り3領域と正常3領域に対し18要求を追加。正解台帳がないため生成の完了と検出の正否を分ける。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/FIRST_RETRY.md?plain=1#L1-L5)

応答の終了と正しい物品名・位置を分ける。障害の出た限定入力の比較。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[experiments/016/frame_stage/first_retry/reports/rows.tsv](../../experiments/016/frame_stage/first_retry/reports/rows.tsv)|24|`unit group variant attempt state finish seconds tokens valid_nodes empty needs_split longest over64 most_common_four_words response output`|

**分析の問い**　[反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition)

<a id="perception"></a>

## 公開動画50本の検出・収納動作・所在を検算

**追試**　[公開動画50本の判定を追試する](../../reproduce/PERCEPTION.md)

**追試**　収納動作の開発25本と検証25本は別の動画。検証側で評価したのは検出と検索で、出し入れ6条件の反復は含まない。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/PERCEPTION.md?plain=1#L1-L5)

開発25本と別25本で再生できる部分を確認。両群で実施した項目が異なる。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[experiments/016/perception_valid/search/tables/clips.tsv](../../experiments/016/perception_valid/search/tables/clips.tsv)|150|`condition clip family public_frames decoded_frames clips frames ok failed empty_ok nodes target_nodes inside_all annotations boxes ok_boxes …`|
|[experiments/016/perception_eval/assessment/all/paired.jsonl](../../experiments/016/perception_eval/assessment/all/paired.jsonl)|444|`a b change left metric right unit`|

**分析の問い**　[収納、取り出し、入れたふりを区別できるか](../questions.md#action) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="recognition"></a>

## 保存した認識要求から検索まで復元する

**追試**　[物体検出、グラフの生成、日本語での検索を別々に検算する](../../reproduce/RECOGNITION.md)

**追試**　4実行の120枚についてDINOの検出配列600件と条件別記録1,920件を照合。前段の失敗を含む。　[原文 1〜10行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/RECOGNITION.md?plain=1#L1-L10)

保存済みモデル応答の検算、動画の復号、同じモデルでの新規生成の範囲を確認する。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[assets.json](../../reproduce/assets.json)|-|`-`|
|[inventory/recognition/reference/tasks.tsv](../../reproduce/inventory/recognition/reference/tasks.tsv)|312|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|

**分析の問い**　[GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="p7"></a>

## P7 ボトルと親箱を同時に見せたらどうなるか

**追試**　[親箱を候補に入れてもP7の収納関係は逆になった](../../reproduce/cases/box/RESULTS.md)

**方向**　赤いボトルP7と正しい直接の親S2を候補に含む各8入力で、両モデルとも正しい収納関係の回収は0件。　[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/box/RESULTS.md?plain=1#L1-L7)

1場面で、親箱の提示有無と入れ子関係の正否を比較。代表例の診断に限定。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/box/trials.tsv](../../reproduce/cases/box/trials.tsv)|64|`task arm main extra parent_shown compatible_shown outcome child_retained child_typed parent_retained parent_typed exact typed unique compatible outer …`|
|[cases/box/review.html](../../reproduce/cases/box/review.html)|-|`-`|

**関連文書**

- [収納先の候補を変えて関係判定を試し直す](../../reproduce/cases/box/PLAN.md)　`PLAN.md`
- [P7ボトルはどの箱に入っていたか](../../reproduce/cases/box/README.md)　`README.md`

**分析の問い**　[多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [物品と親箱は同じ質問に提示されていたか](../questions.md#pool)

<a id="p7-order"></a>

## P7 の入れ物を主語・目的語の順で取り違えるか

**追試**　[P7の親箱を正しく記録できた回数は、Gemmaで0件から4件に増えた](../../reproduce/cases/box/order/RESULTS.md)

**方向**　同じ画像と候補で主語を先に書かせると、親S2を含む8入力でGemmaは0→4件、Qwenは0件のまま。　[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/box/order/RESULTS.md?plain=1#L1-L7)

同一対象の出力順を変える。1本のボトルへの繰り返しであり、全物体の成功率ではない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/box/order/trials.tsv](../../reproduce/cases/box/order/trials.tsv)|96|`task model group view arm sequence shown outcome expected_first first edges subjects objects root_match fields_match child_retained …`|
|[cases/box/order/repeat.json](../../reproduce/cases/box/order/repeat.json)|-|`-`|

**関連文書**

- [P7の関係の向きと、出力欄の順序](../../reproduce/cases/box/order/PLAN.md)　`PLAN.md`
- [物品と箱の向きが逆になる原因を調べる](../../reproduce/cases/box/order/README.md)　`README.md`

**分析の問い**　[多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [親子や主語・目的語が逆になる原因は何か](../questions.md#direction)

<a id="lookup"></a>

## 最後に見た原画を公開データで照合する

**追試**　[写真と動画の記録から、最後に見た物を探す](../../reproduce/cases/finder/README.md)

**時刻**　同じ箱の検索で時刻上限なしの先頭候補は18.967秒、13秒までなら12.267秒。根拠枠と原画を開いて確かめられる。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/finder/README.md?plain=1#L1-L5)

写真・動画の所在、照合用画像、再生できる範囲を確認。画面表示と予測精度を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/finder/catalog.json.gz](../../reproduce/cases/finder/catalog.json.gz)|-|`-`|
|[cases/finder/files.json.gz](../../reproduce/cases/finder/files.json.gz)|-|`-`|

**分析の問い**　[連続動画を日本語で探すと、元の場面に戻れるか](../questions.md#frame-search) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="location"></a>

## 物品の候補を1件から3件に増やす

**追試**　[物品の候補を3件まで広げると、Qwenは実写で2問から5問に増えた](../../reproduce/cases/location/RESULTS.md)

**収納**　物品候補を最大3件とし、実写16問の直接の相手等を照合。品名先行と関係のみでQwenは各5問、Gemmaは2問と3問。　[原文 7〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/location/RESULTS.md?plain=1#L7-L16)

実写16枚と合成8枚で物品・関係・直接の相手を照合。600行の繰り返しは写真単位で対応させる。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/trials.tsv](../../reproduce/cases/location/trials.tsv)|600|`key medium scene outcome offered_child offered_both chosen answered hit other subject link target`|
|[cases/location/review.html](../../reproduce/cases/location/review.html)|-|`-`|

**関連文書**

- [問い合わせた物品の収納先を1段だけ選ぶ](../../reproduce/cases/location/PLAN.md)　`PLAN.md`
- [8場面の静止画から物品と直接の収納先を選ぶ追試](../../reproduce/cases/location/README.md)　`README.md`

**分析の問い**　[部屋のどこに何があり、移動したか](../questions.md#room) ｜ [どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models) ｜ [候補を複数提示すると正解が増えるか、誤案内が増えるか](../questions.md#guide)

<a id="cpu-dino"></a>

## 24枚の DINO 検出を CPU と GPU で照合

**追試**　[検出をCPUでやり直したとき、同じ写真から同じ場所を案内できるか](../../reproduce/cases/location/detector/RESULTS.md)

**追試**　DINOのCPU再検出後も位置規則の正誤は24枚で同じ。判定モデルに渡す140要求のうち、入力が同一だった例はない。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/location/detector/RESULTS.md?plain=1#L1-L5)

同じ入力456件の位置、値、候補採否を比較。数値再現と探索の正解を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/detector/trials.tsv](../../reproduce/cases/location/detector/trials.tsv)|24|`photo medium scene shared comparable common_edges gpu_nodes gpu_box gpu_typed gpu_all_edges gpu_hits gpu_offered1 gpu_offered3 gpu_guide gpu_found gpu_first …`|
|[cases/location/detector/inputs.tsv](../../reproduce/cases/location/detector/inputs.tsv)|24|`photo medium kind old new requests 5 4 3 2 no_xy`|

**関連文書**

- [収納の静止画24枚でDINOの検出から再現できるか](../../reproduce/cases/location/detector/PLAN.md)　`PLAN.md`
- [収納の24枚で、物体の検出から調べる](../../reproduce/cases/location/detector/README.md)　`README.md`

**分析の問い**　[GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="seven"></a>

## Qwen・Gemma・DINO の単独と全7組で検出

**追試**　[物品と置き場所を一緒に検出できるか](../../reproduce/cases/location/inventory/RESULTS.md)

**候補**　実写16問でDINOとQwenを組み合わせると両端を検出できたのは7→9枚、両方が選択肢に入ったのは6→7枚。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/location/inventory/RESULTS.md?plain=1#L1-L5)

同じ24枚で物品と相手の両方が候補に入るかを確認。両端の存在と正しい関係の選択は別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/inventory/totals.tsv](../../reproduce/cases/location/inventory/totals.tsv)|26|`medium source n ok empty partial absent_sources removed ref named nodes box typed official official_hit duplicate_boxes …`|
|[cases/location/inventory/overlap.tsv](../../reproduce/cases/location/inventory/overlap.tsv)|312|`medium photo arm method strict offered child relation partner correct_predicate child_type child_iou child_ambiguous partner_type partner_iou partner_ambiguous …`|
|[cases/location/inventory/repetition.tsv](../../reproduce/cases/location/inventory/repetition.tsv)|96|`task outcome attempt tokens length field label_number early main strict remaining`|

**関連文書**

- [物品と相手の両方を候補に入れるための比較](../../reproduce/cases/location/inventory/PLAN.md)　`PLAN.md`
- [DINO、Qwen、Gemmaが見つけた物品を比較する](../../reproduce/cases/location/inventory/README.md)　`README.md`

**分析の問い**　[DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models)

<a id="brief"></a>

## 品名を短く指定すると見落としは減るか

**追試**　[短い品名を求めると物品と収納先を見つけやすいか](../../reproduce/cases/location/inventory/brief/RESULTS.md)

**形式**　品名を1〜3語にする指示を足すとGemmaの打ち切りは24枚中4→8枚。Qwenの生成量は22,926→15,452トークン。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/location/inventory/brief/RESULTS.md?plain=1#L1-L5)

同じ24枚で1〜3語指定と対照を比較。反復の抑制と正しい両端が見つかる効果を別に評価。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/inventory/brief/trials.tsv](../../reproduce/cases/location/inventory/brief/trials.tsv)|168|`medium photo arm old_stage stage old_ok ok old_nodes nodes old_typed typed old_both both old_hits hits old_detected_requested …`|
|[cases/location/inventory/brief/calls.tsv](../../reproduce/cases/location/inventory/brief/calls.tsv)|48|`task old_outcome old_field old_label_number old_main old_length old_remaining old_tokens old_attempt outcome field label_number main length remaining tokens …`|

**関連文書**

- [品名を1〜3語にすると反復と見落としは減るか](../../reproduce/cases/location/inventory/brief/PLAN.md)　`PLAN.md`
- [反復と物品の見落としを同じ24枚で調べる](../../reproduce/cases/location/inventory/brief/README.md)　`README.md`

**分析の問い**　[Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition)

<a id="links"></a>

## 物品を列挙した候補が正しい所在案内につながるか

**追試**　[候補が増えると所在を正しく答えられるか](../../reproduce/cases/location/inventory/links/RESULTS.md)

**収納**　実写16問でDINOだけの候補から3モデルの統合候補に替えると、所在一致はQwen判定で5→4問、Gemma判定で3→2問。　[原文 5〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/location/inventory/links/RESULTS.md?plain=1#L5-L7)

936判定で両端の提示、選択、回答、直接の相手の正解を追う。条件ごとに同じ写真を対応付ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/inventory/links/trials.tsv](../../reproduce/cases/location/inventory/links/trials.tsv)|936|`medium scene photo arm method stage offered_both decision chosen answered hit target subject link origin task …`|
|[cases/location/inventory/links/overlap.tsv](../../reproduce/cases/location/inventory/links/overlap.tsv)|936|`medium photo arm method strict offered child relation partner correct_predicate child_type child_iou child_ambiguous partner_type partner_iou partner_ambiguous …`|

**関連文書**

- [候補の追加が収納先の一致につながるか](../../reproduce/cases/location/inventory/links/PLAN.md)　`PLAN.md`
- [物品列挙から直接の収納先まで比較する](../../reproduce/cases/location/inventory/links/README.md)　`README.md`

**分析の問い**　[どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models) ｜ [候補を複数提示すると正解が増えるか、誤案内が増えるか](../questions.md#guide)

<a id="name-check"></a>

## 位置の説明を含む品名と枠の失敗を分離

**再集計**　[品名の位置説明と検出の失敗を切り分ける](../../reproduce/cases/location/inventory/names/README.md)

**品名**　Gemmaの反復ペナルティ変更で位置と種類の一致は21→5件。品名から位置説明を分ける照合に替えると29→26件。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/location/inventory/names/README.md?plain=1#L1-L5)

反復抑制の実行を再利用。表記の読み替え、位置のみ、名前付きの一致を比較。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/inventory/names/totals.tsv](../../reproduce/cases/location/inventory/names/totals.tsv)|224|`medium source variant policy n ok nodes box typed both hits reverse other_parent detected_requested both_requested offered …`|
|[cases/location/inventory/names/changes.tsv](../../reproduce/cases/location/inventory/names/changes.tsv)|1359|`variant policy photo model attempt node before label medium assigned`|

**関連文書**

- [検出枠と品名のどちらで種類の一致を失ったか](../../reproduce/cases/location/inventory/names/PLAN.md)　`PLAN.md`

**分析の問い**　[物の位置は合うのに名前で見つからないのはなぜか](../questions.md#detect-name)

<a id="penalty-panel"></a>

## 反復ペナルティで収納先の検出は良くなるか

**追試**　[反復を防ぐと、物品と収納先まで見つけやすくなるか](../../reproduce/cases/location/inventory/penalty/RESULTS.md)

**形式**　Gemmaの反復ペナルティを1.0から1.1にすると生成完了は20→24/24枚。実写で物品と相手を両方提示した写真は2→0枚。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/location/inventory/penalty/RESULTS.md?plain=1#L1-L5)

192要求・672行。写真ごとに生成失敗、検出した物品と相手、採用件数を比較。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/inventory/penalty/totals.tsv](../../reproduce/cases/location/inventory/penalty/totals.tsv)|56|`medium source variant n ok nodes box typed both hits reverse other_parent detected_requested both_requested offered first …`|
|[cases/location/inventory/penalty/trials.tsv](../../reproduce/cases/location/inventory/penalty/trials.tsv)|672|`medium photo source variant stage ok nodes box typed both hits reverse other_parent detected_requested both_requested offered …`|
|[cases/location/inventory/penalty/calls.tsv](../../reproduce/cases/location/inventory/penalty/calls.tsv)|192|`medium model photo variant outcome field label_number main length remaining tokens seconds nodes attempt`|

**関連文書**

- [反復ペナルティと短い品名指示を分けて検証する](../../reproduce/cases/location/inventory/penalty/PLAN.md)　`PLAN.md`
- [反復ペナルティ、指示の変更、その併用](../../reproduce/cases/location/inventory/penalty/README.md)　`README.md`

**分析の問い**　[Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition)

<a id="linked"></a>

## 検出をやり直したときの収納先の再現性

**追試**　[検出をやり直すと、同じ収納先を選べるか](../../reproduce/cases/location/linked/RESULTS.md)

**追試**　検出をやり直すと実写16問の一致はQwenで5→3問、Gemmaで3→3問。Gemmaは一致した写真が入れ替わった。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/location/linked/RESULTS.md?plain=1#L1-L5)

同じ質問216組、重複を除いた判定変化140組。検出の差とモデルの選択の変化を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/linked/trials.tsv](../../reproduce/cases/location/linked/trials.tsv)|216|`key medium scene source status before_offered_both before_outcome before_target before_link before_hit before_task after_offered_both after_outcome after_target after_link after_hit …`|
|[cases/location/linked/choices.tsv](../../reproduce/cases/location/linked/choices.tsv)|140|`task photo medium model form inputs decision score coordinates changed max_delta`|

**関連文書**

- [検出をCPUでやり直した写真で、最終的な所在も再現できるか](../../reproduce/cases/location/linked/PLAN.md)　`PLAN.md`
- [写真から検出、物品の選択、収納先の判定までをCPUでつなぐ](../../reproduce/cases/location/linked/README.md)　`README.md`

**分析の問い**　[全景、切り出し、描画枠、数値座標のどれを渡すか](../questions.md#input)

<a id="round"></a>

## 座標の小数点以下5・3・2桁で選択が変わるか

**追試**　[座標を小数点以下3桁で伝えると、実写の取り違えが一部減った](../../reproduce/cases/location/linked/rounding/RESULTS.md)

**収納**　DINOのCPU検出を使い座標を小数点以下3桁で渡すと、実写16問でQwenは3→5問、Gemmaは3→4問一致。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/location/linked/rounding/RESULTS.md?plain=1#L1-L5)

同じ物品と候補を指定した288判定。桁変更後の一致、正解、一意の要求をそれぞれ比較。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/linked/rounding/trials.tsv](../../reproduce/cases/location/linked/rounding/trials.tsv)|288|`cell medium photo side model digits task collapsed outcome subject link target hit change score same_input …`|

**関連文書**

- [枠の座標の桁数を変えると、収納先の判定は安定するか](../../reproduce/cases/location/linked/rounding/PLAN.md)　`PLAN.md`
- [収納先を尋ねるときの枠の座標](../../reproduce/cases/location/linked/rounding/README.md)　`README.md`

**分析の問い**　[全景、切り出し、描画枠、数値座標のどれを渡すか](../questions.md#input)

<a id="probes"></a>

## 11動画を横断した時刻検索と収録内検索

**追試**　[録画が分かれば、その中で時刻まで絞れるか](../../reproduce/cases/probes/RESULTS.md)

**時刻**　日本語を短い英語の特徴記述に変換。上位3枚が指定時刻の前後1秒に届いたのは36問中6問、正しい録画を指定すると9問。　[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/probes/RESULTS.md?plain=1#L1-L7)

毎秒1枚を対象に同じ質問で検索範囲を変更。2,160行は繰り返し。36枚の補助検索と範囲を区別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/probes/summary.tsv](../../reproduce/cases/probes/summary.tsv)|60|`form method mode n missing s1_at_1 s1_at_3 s1_at_10 s1_gain s1_loss s3_at_1 s3_at_3 s3_at_10 s3_gain s3_loss`|
|[cases/probes/trials.tsv](../../reproduce/cases/probes/trials.tsv)|2160|`query_id form method mode clip ms missing rank_1s same_before other_before s1_at_1 s1_at_3 s1_at_10 s3_at_1 s3_at_3 s3_at_10 …`|

**関連文書**

- [11本の動画をまとめて探すとき、別の動画の候補に押し出されるのか](../../reproduce/cases/probes/PLAN.md)　`PLAN.md`
- [11本の動画から指定時刻を探す追試](../../reproduce/cases/probes/README.md)　`README.md`

**分析の問い**　[連続動画を日本語で探すと、元の場面に戻れるか](../questions.md#frame-search)

<a id="blind"></a>

## 方式名を隠して候補と辺を目視する

**未審査**　[実験015の写真と関係を、方式名を伏せて確認する](../../reproduce/cases/review/README.md)

**未審査**　方式名を伏せた独立60枚の確認対象は4,638項目。審査票の復元は可能で、人手による適合率は未確定。　[原文 1〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/cases/review/README.md?plain=1#L1-L9)

開発・独立別の審査資料。入力を準備済みでも人手による適合率の測定が終わったことにはならない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/review/test.json.gz](../../reproduce/cases/review/test.json.gz)|-|`-`|
|[cases/review/dev40.json.gz](../../reproduce/cases/review/dev40.json.gz)|-|`-`|

**分析の問い**　[自由記述で物体数の指定や形式制約は必要か](../questions.md#open-caption) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="snapshot"></a>

## 最初のファイル・条件・配布一覧の固定版

**監査**　[実験001から016までの結果を分析する前の確認](../../reproduce/inventory/README.md)

**記録**　実験001から016までの報告がそろった時点の索引。後続の実写、家庭用品、時刻指定の記録は追加資料を参照。　[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/inventory/README.md?plain=1#L1-L7)

固定時点の1,218行に載る状態。最新の追試、ログ、進捗は後続資料と突合。過去版と現行版を合算しない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/evidence-field-order-20261226/conditions.tsv](../../reproduce/inventory/evidence-field-order-20261226/conditions.tsv)|1218|`experiment id population family option status evidence`|
|[inventory/evidence-field-order-20261226/receipt.json](../../reproduce/inventory/evidence-field-order-20261226/receipt.json)|-|`-`|

**分析の問い**　[まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps)

<a id="workload"></a>

## グリッドサーチの組み合わせ数と実処理数

**計時**　[どこを総当たりし、何を数えているか](../../reproduce/inventory/WORKLOAD.md)

**記録**　入れ子の比較は単体24条件とDINO併用48条件。計72条件の432件で完成44件、未完成388件。　[原文 7〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/inventory/WORKLOAD.md?plain=1#L7-L17)

固定要因と入力再利用の関係を確認。予定、処理された要求、形式合格、採点成功を区別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/budget-20261226-1302.json](../../reproduce/inventory/budget-20261226-1302.json)|-|`-`|
|[experiments/development-01.txt](../../experiments/development-01.txt)|-|`-`|

**分析の問い**　[どのコマを保存し、どの順に検索するか](../questions.md#sampling) ｜ [何を総当たりしていて、独立の試行はいくつか](../questions.md#grid) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost)

<a id="house"></a>

## 家庭用品の枠・名称・検索を通した再集計

**再集計**　[家庭用品を探すときに、枠と名前はどこまで合うか](../../reproduce/inventory/household-v1/README.md)

**品名**　一般名を使ったDINOで家庭用品の位置は90/120件が一致。位置に加えて種類まで合ったのは2件。　[原文 5〜13行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/inventory/household-v1/README.md?plain=1#L5-L13)

同じ観測での位置と名称を確認してから質問別順位へ。対応する24コマを原表と二重に計上しない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/household-v1/observation-pairs.tsv](../../reproduce/inventory/household-v1/observation-pairs.tsv)|364|`metric a b n both only_a only_b neither b_minus_a`|
|[inventory/household-v1/search.tsv](../../reproduce/inventory/household-v1/search.tsv)|2160|`scope level method alternate metric condition hits n`|
|[inventory/household-v1/search-pairs.tsv.gz](../../reproduce/inventory/household-v1/search-pairs.tsv.gz)|15120|`scope level method alternate metric a b n both only_a only_b neither b_minus_a`|

**分析の問い**　[Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [物の位置は合うのに名前で見つからないのはなぜか](../questions.md#detect-name)

<a id="health"></a>

## 形式は正しいのに空のグラフが返る頻度

**監査**　[形式を通過したグラフと、物が記録されたグラフ](../../reproduce/inventory/recognition/README.md)

**形式**　公開動画11本から36枚を直接グラフ化。有効で物体を含むのはQwenで4枚、Gemmaで16枚。有効で空は各32枚と1枚。　[原文 7〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/inventory/recognition/README.md?plain=1#L7-L14)

各実行で処理済み、形式合格、物品あり、関係ありを別集計。サーバー起動と推論所要時間を分離。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/recognition/reference/summary.tsv](../../reproduce/inventory/recognition/reference/summary.tsv)|48|`run condition planned pending upstream reused no_candidates transport replies ok truncated invalid graph_replies empty nodes edges …`|
|[inventory/recognition/render-extra/tasks.tsv](../../reproduce/inventory/recognition/render-extra/tasks.tsv)|768|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/recognition/storage-verify/servers.tsv](../../reproduce/inventory/recognition/storage-verify/servers.tsv)|2|`run server ready_s`|

**分析の問い**　[実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost)

<a id="render"></a>

## 3D全8場面の物品・時刻・経路と追加視点

**再集計**　[合成した8場面で物品と経路の検索を比べる](../../reproduce/inventory/render-v1/README.md)

**順位**　合成144枚でDINOの閾値を0.30→0.20にすると物品の位置一致は432件増加。I4で対象が1位の質問は11→7/120問。　[原文 54〜66行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/inventory/render-v1/README.md?plain=1#L54-L66)

基本144枚と追加54枚を分け、位置、名称、個体、時刻、経路を順に確認。追加視点は同じ配置を再撮影。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/render-v1/summary.tsv](../../reproduce/inventory/render-v1/summary.tsv)|1728|`scene form level group condition n item_1 item_3 when_1 when_3 exact_1 exact_3 offered upstream unavailable unknown …`|
|[inventory/render-v1/questions.tsv.gz](../../reproduce/inventory/render-v1/questions.tsv.gz)|11520|`condition form level id task scene state failed_frames proposed item_1 item_3 when_1 when_3 exact_1 exact_3 offered …`|
|[inventory/render-v1/observations.tsv](../../reproduce/inventory/render-v1/observations.tsv)|1092|`scene role metric condition visible eligible hits instances ever_hit`|
|[inventory/render-v1/supplementary.tsv](../../reproduce/inventory/render-v1/supplementary.tsv)|24|`scene time condition items failed pixels_before pixels_extra pixels_union pixels_new position_before position_extra position_union position_new category_before category_extra category_union …`|

**分析の問い**　[部屋のどこに何があり、移動したか](../questions.md#room) ｜ [倉庫のコンテナと中身をどこまで記録できるか](../questions.md#warehouse)

<a id="repetition"></a>

## 家庭用品・机・合成収納で生成設定を変える

**開発**　[反復を抑えたときに何が残るか](../../reproduce/inventory/repetition/README.md)

**形式**　TUMの6枚でQwenに反復ペナルティを加えるとグラフ正常は3→6枚、処理時間は364.6→34.0秒。採用された関係は0本のまま。　[原文 33〜44行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/inventory/repetition/README.md?plain=1#L33-L44)

同じ入力に対する再推論。形式、出力数、正しい位置や名称を順に比較。違う資料の要求をまとめて率にしない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/repetition/household/pairs.tsv](../../reproduce/inventory/repetition/household/pairs.tsv)|48|`method a b metric n both only_a only_b neither`|
|[inventory/repetition/tum/pairs.tsv](../../reproduce/inventory/repetition/tum/pairs.tsv)|48|`method a b metric n both only_a only_b neither`|
|[inventory/repetition/render/pairs.tsv](../../reproduce/inventory/repetition/render/pairs.tsv)|48|`method a b metric n both only_a only_b neither`|

**分析の問い**　[雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition)

<a id="requery"></a>

## 実写の箱と机で質問後に画像を再確認する

**進行中**　[「箱を最後に見た場所」を質問した後に見る範囲](../../reproduce/inventory/requery/README.md)

**設計**　箱は各モデルでI5の150枚とI6・I6-Dの各570枚、机はI5の181枚を登録。再検索の入力枚数と回答の正否を区別する。　[原文 9〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/inventory/requery/README.md?plain=1#L9-L16)

I5・I6への入力、候補、質問時刻を確認。対象に進めなかった例を区別し、入力数から成功率を求めない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/requery/box/inputs.tsv.gz](../../reproduce/inventory/requery/box/inputs.tsv.gz)|3150|`task milliseconds rgb png request wire proposals`|
|[inventory/requery/desk/inputs.tsv.gz](../../reproduce/inventory/requery/desk/inputs.tsv.gz)|362|`task milliseconds rgb png request wire proposals`|

**分析の問い**　[雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [質問が来た時に再度画像を見る価値があるか](../questions.md#requery) ｜ [同じ写真や切り出しを別の実験で何度使っているか](../questions.md#reuse)

<a id="scene"></a>

## 実写36枚で質問の対象を写真と枠まで照合

**再集計**　[実写36枚で質問の対象をコマと枠まで探せたか](../../reproduce/inventory/scene-v1/README.md)

**順位**　36枚の日本語原文でDINO 0.30とDINOをGemmaで確認した場合を比較。コマ上位3枚の一致は5→12問、枠も要求すると2→3問。　[原文 9〜23行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/inventory/scene-v1/README.md?plain=1#L9-L23)

固定36コマからの検索。候補画像の順位と同じ枠の一致を別に評価。AIによる参照を使用。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/scene-v1/scores.tsv](../../reproduce/inventory/scene-v1/scores.tsv)|462|`form method n abstain frame_1 frame_3 box_pool box_selected joint_1 joint_3`|
|[inventory/scene-v1/questions.tsv.gz](../../reproduce/inventory/scene-v1/questions.tsv.gz)|16632|`query kind form method expected rank returned first_three candidates best_iou chosen_iou chosen_id hit_1 hit_3 box_1 box_3`|
|[inventory/scene-v1/by_kind.tsv](../../reproduce/inventory/scene-v1/by_kind.tsv)|1848|`form method kind n frame_1 frame_3 box_pool box_selected joint_1 joint_3`|

**分析の問い**　[実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [写真を指定せずに日本語で過去の写真を探せるか](../questions.md#image-search) ｜ [連続動画を日本語で探すと、元の場面に戻れるか](../questions.md#frame-search)

<a id="storage"></a>

## 5収録で直接目撃と後続の根拠を同時検索

**再集計**　[収納物を過去の画像から探す追加試験](../../reproduce/inventory/storage-v1/README.md)

**時刻**　頭部と手首を合わせた15問で、最後の直接観測が上位3枚に入ったのはDINO履歴9問、新しい順8問、ハッシュ順10問。　[原文 21〜31行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/inventory/storage-v1/README.md?plain=1#L21-L31)

15問。時刻制限、根拠が候補にあるか、順位、必要なコマを揃えたかを比較。仮の参照に基づく。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/storage-v1/scores.tsv](../../reproduce/inventory/storage-v1/scores.tsv)|170|`scope method n eligible candidates abstain direct_eligible direct_candidate all_eligible all_candidates top1 top3 all5 mrr`|
|[inventory/storage-v1/detail.tsv.gz](../../reproduce/inventory/storage-v1/detail.tsv.gz)|2550|`query scope method direct checkpoints eligible candidates direct_eligible direct_candidate all_eligible all_candidates abstain rank top1 top3 rr …`|
|[inventory/storage-v1/window_sizes.tsv](../../reproduce/inventory/storage-v1/window_sizes.tsv)|510|`scope subset method n direct_candidate top1 top3 all5 abstain uniform_1 uniform_3`|

**関連文書**

- [収納5収録・15問で過去の根拠を検索する計画](../../reproduce/inventory/storage-v1/PLAN.md)　`PLAN.md`

**分析の問い**　[箱を閉じて運んだ後、物品の履歴を復元できるか](../questions.md#close)

<a id="paired"></a>

## 静止画40枚で項目順と関係判定器の効果を照合

**再集計**　[同じ候補で関係を判定すると、どこで結果が変わったか](../../reproduce/order/PAIRED.md)

**関係**　開発40枚でDINOを足した8組すべてに1〜9枚の回収増があった。重複を除くと増加があったのは11枚。　[原文 5〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/order/PAIRED.md?plain=1#L5-L9)

44方式・1,760グラフ。同じ候補を使う比較を選び、項目順と判定モデルを分ける。独立60枚の検証結果とは区別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[order/paired/contrasts.tsv](../../reproduce/order/paired/contrasts.tsv)|303|`pair axis pool_a rule_a view_a pool_b rule_b view_b n hit_delta hit_pp hit_lo hit_hi hit_a hit_b hit_kept …`|
|[order/paired/images.tsv.gz](../../reproduce/order/paired/images.tsv.gz)|4320|`pool rule view image group first8 n edges both hit only_forward reverse bidirectional failed_image missing parser_issue_image …`|
|[order/paired/interactions.tsv](../../reproduce/order/paired/interactions.tsv)|154|`pair axis pool_a rule_a view_a pool_b rule_b view_b n hit_delta hit_pp hit_lo hit_hi hit_base_delta hit_changed_delta reverse_delta …`|

**関連文書**

- [同じ物体候補にQwenとGemmaが付ける関係を比較する](../../reproduce/order/PAIR_PLAN.md)　`PAIR_PLAN.md`
- [静止画40枚で関係の向きを検算する](../../reproduce/order/README.md)　`README.md`
- [静止画40枚で項目順を変えて再推論する](../../reproduce/order/REPEAT.md)　`REPEAT.md`

**分析の問い**　[Qwen と Gemma のどちらが説明を書き、どちらが辺を選ぶべきか](../questions.md#relay) ｜ [親子や主語・目的語が逆になる原因は何か](../questions.md#direction)

<a id="releases"></a>

## 公開時点ごとの収録内容・出典・制約

**配布**　[evidence-render-direct-20261226](../../reproduce/releases/evidence-render-direct-20261226.md)

**配布**　合成3Dの配布版では基本144枚の検索と、倉庫・多段収納に加えた54視点での見え方を別々に検算できる。　[原文 1〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/2cf95e781d44b4c0de031636c167725b51ffcb10/reproduce/releases/evidence-render-direct-20261226.md?plain=1#L1-L9)

各リリースの説明を確認。ZIPの分割・再収録による重複があるため、配布ファイル数を実験数としない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[assets.json](../../reproduce/assets.json)|-|`-`|

**関連文書**

- [evidence-brief-20261222](../../reproduce/releases/evidence-brief-20261222.md)　`evidence-brief-20261222.md`
- [evidence-cpu-20261221](../../reproduce/releases/evidence-cpu-20261221.md)　`evidence-cpu-20261221.md`
- [evidence-detector-20261222](../../reproduce/releases/evidence-detector-20261222.md)　`evidence-detector-20261222.md`
- [evidence-field-order-20261226](../../reproduce/releases/evidence-field-order-20261226.md)　`evidence-field-order-20261226.md`
- [evidence-finder-20261222](../../reproduce/releases/evidence-finder-20261222.md)　`evidence-finder-20261222.md`
- [evidence-fixed-20261221](../../reproduce/releases/evidence-fixed-20261221.md)　`evidence-fixed-20261221.md`
- [evidence-g11-20-20261222](../../reproduce/releases/evidence-g11-20-20261222.md)　`evidence-g11-20-20261222.md`
- [evidence-g11-30-20261222](../../reproduce/releases/evidence-g11-30-20261222.md)　`evidence-g11-30-20261222.md`
- [evidence-g12-20-20261224](../../reproduce/releases/evidence-g12-20-20261224.md)　`evidence-g12-20-20261224.md`
- [evidence-g12-30-20261225](../../reproduce/releases/evidence-g12-30-20261225.md)　`evidence-g12-30-20261225.md`
- [evidence-inventory-20261222](../../reproduce/releases/evidence-inventory-20261222.md)　`evidence-inventory-20261222.md`
- [evidence-linked-20261222](../../reproduce/releases/evidence-linked-20261222.md)　`evidence-linked-20261222.md`
- [evidence-location-20261222](../../reproduce/releases/evidence-location-20261222.md)　`evidence-location-20261222.md`
- [evidence-order-20261222](../../reproduce/releases/evidence-order-20261222.md)　`evidence-order-20261222.md`
- [evidence-p7-20261222](../../reproduce/releases/evidence-p7-20261222.md)　`evidence-p7-20261222.md`
- [evidence-panel-20261222](../../reproduce/releases/evidence-panel-20261222.md)　`evidence-panel-20261222.md`
- [evidence-penalty-20261223](../../reproduce/releases/evidence-penalty-20261223.md)　`evidence-penalty-20261223.md`
- [evidence-perception-20261226](../../reproduce/releases/evidence-perception-20261226.md)　`evidence-perception-20261226.md`
- [evidence-pool-20261222](../../reproduce/releases/evidence-pool-20261222.md)　`evidence-pool-20261222.md`
- [evidence-recognition-20261226](../../reproduce/releases/evidence-recognition-20261226.md)　`evidence-recognition-20261226.md`
- [evidence-round-20261222](../../reproduce/releases/evidence-round-20261222.md)　`evidence-round-20261222.md`

**分析の問い**　[GitHubからどの範囲を追試できるか](../questions.md#replay)
