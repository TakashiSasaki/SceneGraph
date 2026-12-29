# 追試・追加分析 の分析資料

[総目次](../README.md) ｜ [問いから探す](../questions.md) ｜ [収録した版 f549e1e5](https://github.com/TakashiSasaki/SceneGraph/tree/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8)

[取得する ZIP と最小構成を選ぶ](reproduce.md#archive) ｜ [CPU 1枚で固定36方式を動かす](reproduce.md#cpu) ｜ [入れ子収納で中身から直接の親箱まで残ったか](reproduce.md#direct) ｜ [Gemma の反復抑制を同じ入力で再検証](reproduce.md#penalty) ｜ [公開動画50本の検出・収納動作・所在を検算](reproduce.md#perception) ｜ [保存した認識要求から検索まで復元する](reproduce.md#recognition) ｜ [P7 ボトルと親箱を同時に見せたらどうなるか](reproduce.md#p7) ｜ [P7 の入れ物を主語・目的語の順で取り違えるか](reproduce.md#p7-order) ｜ [最後に見た原画を公開データで照合する](reproduce.md#lookup) ｜ [物品の候補を1件から3件に増やす](reproduce.md#location) ｜ [24枚の DINO 検出を CPU と GPU で照合](reproduce.md#cpu-dino) ｜ [Qwen・Gemma・DINO の単独と全7組で検出](reproduce.md#seven) ｜ [品名を短く指定すると見落としは減るか](reproduce.md#brief) ｜ [物品を列挙した候補が正しい所在案内につながるか](reproduce.md#links) ｜ [位置の説明を含む品名と枠の失敗を分離](reproduce.md#name-check) ｜ [反復ペナルティで収納先の検出は良くなるか](reproduce.md#penalty-panel) ｜ [検出をやり直したときの収納先の再現性](reproduce.md#linked) ｜ [座標の小数点以下5・3・2桁で選択が変わるか](reproduce.md#round) ｜ [11動画を横断した時刻検索と収録内検索](reproduce.md#probes) ｜ [方式名を隠して候補と辺を目視する](reproduce.md#blind) ｜ [最初のファイル・条件・配布一覧の固定版](reproduce.md#snapshot) ｜ [グリッドサーチの組み合わせ数と実処理数](reproduce.md#workload) ｜ [家庭用品の枠・名称・検索を通した再集計](reproduce.md#house) ｜ [形式は正しいのに空のグラフが返る頻度](reproduce.md#health) ｜ [3D全8場面の物品・時刻・経路と追加視点](reproduce.md#render) ｜ [家庭用品・机・合成収納で生成設定を変える](reproduce.md#repetition) ｜ [動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](reproduce.md#requery) ｜ [同じ机で最後の候補時刻が合うと、物品の枠も合うか](reproduce.md#desk-i5) ｜ [実写36枚で質問の対象を写真と枠まで照合](reproduce.md#scene) ｜ [5収録で直接目撃と後続の根拠を同時検索](reproduce.md#storage) ｜ [静止画40枚で項目順と関係判定器の効果を照合](reproduce.md#paired) ｜ [開封の30コマと保存した16条件で検索を検算](reproduce.md#unbox-archive) ｜ [公開時点ごとの収録内容・出典・制約](reproduce.md#releases) ｜ [入れ子と室内で列挙・確認・関係の処理を再現する](reproduce.md#stage-check) ｜ [正解枠・候補順・回答上限・時刻引用の原記録](reproduce.md#aux-raw) ｜ [終了した処理と画像ごとの未出力を分ける](reproduce.md#checkpoints) ｜ [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](reproduce.md#tum-search) ｜ [静止画38枚で検出枠と日本語の検索順位を照合する](reproduce.md#photo-search) ｜ [DINOが名前を出せる範囲と、小物の検出・質問別の成績](reproduce.md#photo-words) ｜ [公開静止画の記述・直接生成と過去の10枚の重複](reproduce.md#photo-direct) ｜ [合成図の物品と親の位置、名前、関係の向きを照合する](reproduce.md#diagram-links) ｜ [実写8収録で場所を尋ねたときの候補と順位を照合する](reproduce.md#ego-search) ｜ [箱の約19秒で過去の画像を何枚使うと候補が変わるか](reproduce.md#anchor-time) ｜ [合成図・実写・箱の3試行を完了時点から再現する](reproduce.md#pilot-replay) ｜ [動画14本の検出枠・しきい値・上限・親の効果を見る](reproduce.md#k2-detection) ｜ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](reproduce.md#k2-history) ｜ [検出11,385回を再構成し、読み込みと実行時間を切り分ける](reproduce.md#k2-replay) ｜ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](reproduce.md#deadline-first) ｜ [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](reproduce.md#deadline-verify) ｜ [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](reproduce.md#box-control) ｜ [QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](reproduce.md#server-cost) ｜ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](reproduce.md#deadline-all) ｜ [98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](reproduce.md#deadline-audit) ｜ [合成図288枚で物品を見つけるしきい値と保存枚数](reproduce.md#diagram-series) ｜ [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](reproduce.md#diagram-parent) ｜ [台本の所在・中身80問で名前や履歴を補った場合の検索](reproduce.md#diagram-search) ｜ [実験016の17実行で応答の生成と上限到達に使った時間](reproduce.md#reply-cost) ｜ [反復で打ち切りを見抜けるか、正常な生成まで止めるか](reproduce.md#reply-prefix) ｜ [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](reproduce.md#graph-pairs) ｜ [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](reproduce.md#box-history) ｜ [箱1本で索引の作り方と検索候補の順位を切り分ける](reproduce.md#box-orders) ｜ [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](reproduce.md#box-responses) ｜ [静止画38枚でDINOの候補をQwenとGemmaで再判定する](reproduce.md#still-refine) ｜ [静止画23方式の対照と、写真1枚を除いたときの差の範囲](reproduce.md#still-pairs) ｜ [静止画38枚で再利用した判定と追加で実行した要求の区別](reproduce.md#still-cost) ｜ [連写した合成図288枚でQwenが名前と所在を記録できるか](reproduce.md#diagram-trials) ｜ [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](reproduce.md#diagram-gemma) ｜ [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](reproduce.md#diagram-verify-q) ｜ [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](reproduce.md#diagram-verify-g) ｜ [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](reproduce.md#render-refine) ｜ [倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](reproduce.md#render-views) ｜ [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](reproduce.md#direct-replies) ｜ [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](reproduce.md#gen-limits) ｜ [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](reproduce.md#tum-direct-q) ｜ [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](reproduce.md#tum-pair) ｜ [生成上限を延ばした実験014と016の同一入力を照合する](reproduce.md#cap-extension)

<a id="archive"></a>

## 取得する ZIP と最小構成を選ぶ

**追試**　[保存した推論を生の応答から追試する](../../reproduce/ARCHIVES.md)

**追試**　認証情報とモデル重みのないクローンで保存記録を取得し検算。再現したい時点のタグと対応コードをそろえる。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/ARCHIVES.md?plain=1#L1-L5)

Gitの集計、公開応答の再採点、素材からの推論を区別。配布単位、必要な依存、ファイルサイズ、照合値を確認する。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[assets.json](../../reproduce/assets.json)|-|`-`|
|[restore.py](../../reproduce/restore.py)|-|`-`|

<details><summary>報告の表を開く　5表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`archive-L70`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/ARCHIVES.md?plain=1#L70-L104)|後から追加した追試|33|[主資料 ARCHIVES.md](../../reproduce/ARCHIVES.md)|
|[`archive-L129`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/ARCHIVES.md?plain=1#L129-L142)|必要な分だけ選ぶ|12|[主資料 ARCHIVES.md](../../reproduce/ARCHIVES.md)|
|[`archive-3eb68bfc-L5`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/MINIMAL.md?plain=1#L5-L18)|少ないダウンロードで追試を始める|12|[関連 MINIMAL.md](../../reproduce/MINIMAL.md)|
|[`archive-3fc0ab0d-L37`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/README.md?plain=1#L37-L41)|予測した物体と関係をCPUで採点し直す|3|[関連 README.md](../../reproduce/README.md)|
|[`archive-3fc0ab0d-L64`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/README.md?plain=1#L64-L67)|生の応答から2枚の例を再現する|2|[関連 README.md](../../reproduce/README.md)|

</details>

**関連文書**

- [少ないダウンロードで追試を始める](../../reproduce/MINIMAL.md)　`MINIMAL.md`
- [公開版の追試](../../reproduce/README.md)　`README.md`
- [シーングラフ実験の追試用データ 2026年12月21日版](../../reproduce/RELEASE.md)　`RELEASE.md`

**分析の問い**　[保存済みの検索順位をCPUで最初から符号化し直して再現できるか](../questions.md#encoder-repeat) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="cpu"></a>

## CPU 1枚で固定36方式を動かす

**追試**　[静止画1枚で推論をやり直したときの差](../../reproduce/results/CPU.md)

**追試**　開発写真1枚の36方式中、GPUとCPUの両方で辺がないのは21方式。片方以上に辺のある15方式で対応する辺の全一致は1方式。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/results/CPU.md?plain=1#L1-L5)

入力を固定した再生と最初からの生成を区別。動作確認の1枚は一般性能の根拠にできない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[results/cpu-first36.json](../../reproduce/results/cpu-first36.json)|-|`-`|
|[results/cpu-fixed36.json](../../reproduce/results/cpu-fixed36.json)|-|`-`|

<details><summary>報告の表を開く　4表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`cpu-L19`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/results/CPU.md?plain=1#L19-L29)|物体候補|9|[主資料 CPU.md](../../reproduce/results/CPU.md)|
|[`cpu-L37`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/results/CPU.md?plain=1#L37-L43)|モデルに渡した入力と辺の変化|5|[主資料 CPU.md](../../reproduce/results/CPU.md)|
|[`cpu-L71`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/results/CPU.md?plain=1#L71-L79)|要求1件ごとの変化|7|[主資料 CPU.md](../../reproduce/results/CPU.md)|
|[`cpu-L87`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/results/CPU.md?plain=1#L87-L93)|グラフ1件ごとの変化|5|[主資料 CPU.md](../../reproduce/results/CPU.md)|

</details>

**関連文書**

- [CPUで静止画の36方式を推論し直す](../../reproduce/CPU.md)　`CPU.md`

**分析の問い**　[GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="direct"></a>

## 入れ子収納で中身から直接の親箱まで残ったか

**再集計**　[完成したグラフに物品と箱が残ったのに、なぜ探せなかったか](../../reproduce/DIRECT_EDGES.md)

**収納**　入れ子432グラフのうち正式な採点に使えたのは44件。中身と箱がそろった延べ9件は全て同じP7で、これを主語にした辺はなかった。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/DIRECT_EDGES.md?plain=1#L1-L5)

72条件で直接辺と2段経路を分け、位置、種類、同時提示、判定、時間を追う。全条件は同じ合成6枚を再利用。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[results/direct-edges.tsv](../../reproduce/results/direct-edges.tsv)|8|`model group n complete positions position_hits child_typed both_typed hits reverse`|
|[results/item-edges.tsv](../../reproduce/results/item-edges.tsv)|9|`run mode image item parent item_id parent_id initial_item initial_parent same_pair usable_same_pair task first_run first_task outgoing incoming`|
|[results/parent-options.tsv](../../reproduce/results/parent-options.tsv)|80|`model policy order extra images calls helpers main edges items both item_both shown item_shown chain item_chain …`|
|[results/threshold-calls.tsv](../../reproduce/results/threshold-calls.tsv)|24|`model tiles depth threshold empty_pools groups first_calls split_calls initial_s total_s global_ok local_ok both_ok only_global_ok only_local_ok neither_ok …`|

<details><summary>報告の表を開く　6表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`direct-1eb29c5d-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/CONTENTS.md?plain=1#L11-L18)|候補の時点で起きた変化|6|[関連 CONTENTS.md](../../reproduce/CONTENTS.md)|
|[`direct-1eb29c5d-L26`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/CONTENTS.md?plain=1#L26-L31)|関係を判定したあと|4|[関連 CONTENTS.md](../../reproduce/CONTENTS.md)|
|[`direct-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/DIRECT_EDGES.md?plain=1#L11-L14)|分母を確認する|2|[主資料 DIRECT_EDGES.md](../../reproduce/DIRECT_EDGES.md)|
|[`direct-111b93d1-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/PARENT_OPTIONS.md?plain=1#L11-L18)|違う設定で同じ品だけを拾っていないか|6|[関連 PARENT_OPTIONS.md](../../reproduce/PARENT_OPTIONS.md)|
|[`direct-111b93d1-L28`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/PARENT_OPTIONS.md?plain=1#L28-L34)|モートン順と投票を使って親を選べる例|5|[関連 PARENT_OPTIONS.md](../../reproduce/PARENT_OPTIONS.md)|
|[`direct-67883b92-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/THRESHOLD.md?plain=1#L7-L12)|Grounding DINOのしきい値と関係判定にかかった時間|4|[関連 THRESHOLD.md](../../reproduce/THRESHOLD.md)|

</details>

**関連文書**

- [DINOを加えると箱の中身を見つけやすくなるか](../../reproduce/CONTENTS.md)　`CONTENTS.md`
- [モデルが中身と親箱を同じ要求で指定できたか](../../reproduce/PARENT_OPTIONS.md)　`PARENT_OPTIONS.md`
- [Grounding DINOのしきい値と関係判定にかかった時間](../../reproduce/THRESHOLD.md)　`THRESHOLD.md`

**分析の問い**　[多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [物品と親箱は同じ質問に提示されていたか](../questions.md#pool) ｜ [何を総当たりしていて、独立の試行はいくつか](../questions.md#grid) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost)

<a id="penalty"></a>

## Gemma の反復抑制を同じ入力で再検証

**追試**　[Gemmaの品名が途中で繰り返された1枚を検算する](../../reproduce/FIRST_RETRY.md)

**追試**　1枚の打ち切り3領域と正常3領域に対し18要求を追加。正解台帳がないため生成の完了と検出の正否を分ける。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/FIRST_RETRY.md?plain=1#L1-L5)

応答の終了と正しい物品名・位置を分ける。障害の出た限定入力の比較。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[experiments/016/frame_stage/first_retry/reports/rows.tsv](../../experiments/016/frame_stage/first_retry/reports/rows.tsv)|24|`unit group variant attempt state finish seconds tokens valid_nodes empty needs_split longest over64 most_common_four_words response output`|

**分析の問い**　[反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition)

<a id="perception"></a>

## 公開動画50本の検出・収納動作・所在を検算

**追試**　[公開動画50本の判定を追試する](../../reproduce/PERCEPTION.md)

**追試**　収納動作の開発25本と検証25本は別の動画。検証側で評価したのは検出と検索で、出し入れ6条件の反復は含まない。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/PERCEPTION.md?plain=1#L1-L5)

開発25本と別25本で再生できる部分を確認。両群で実施した項目が異なる。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[experiments/016/perception_valid/search/tables/clips.tsv](../../experiments/016/perception_valid/search/tables/clips.tsv)|150|`condition clip family public_frames decoded_frames clips frames ok failed empty_ok nodes target_nodes inside_all annotations boxes ok_boxes …`|
|[experiments/016/perception_eval/assessment/all/paired.jsonl](../../experiments/016/perception_eval/assessment/all/paired.jsonl)|444|`a b change left metric right unit`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`perception-L24`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/PERCEPTION.md?plain=1#L24-L30)|GitとCPUだけで再採点する|5|[主資料 PERCEPTION.md](../../reproduce/PERCEPTION.md)|
|[`perception-L68`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/PERCEPTION.md?plain=1#L68-L71)|公開写真38枚の単語別検出|2|[主資料 PERCEPTION.md](../../reproduce/PERCEPTION.md)|

</details>

**分析の問い**　[収納、取り出し、入れたふりを区別できるか](../questions.md#action) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="recognition"></a>

## 保存した認識要求から検索まで復元する

**追試**　[物体検出、グラフの生成、日本語での検索を別々に検算する](../../reproduce/RECOGNITION.md)

**追試**　4実行の120枚についてDINOの検出配列600件と条件別記録1,920件を照合。前段の失敗を含む。　[原文 1〜10行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/RECOGNITION.md?plain=1#L1-L10)

保存済みモデル応答の検算、動画の復号、同じモデルでの新規生成の範囲を確認する。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[assets.json](../../reproduce/assets.json)|-|`-`|
|[inventory/recognition/reference/tasks.tsv](../../reproduce/inventory/recognition/reference/tasks.tsv)|312|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`recognition-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/RECOGNITION.md?plain=1#L7-L12)|物体検出、グラフの生成、日本語での検索を別々に検算する|4|[主資料 RECOGNITION.md](../../reproduce/RECOGNITION.md)|

</details>

**分析の問い**　[モデル起動のほかに、上限まで続く生成に何秒かかったか](../questions.md#reply-time) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="p7"></a>

## P7 ボトルと親箱を同時に見せたらどうなるか

**追試**　[親箱を候補に入れてもP7の収納関係は逆になった](../../reproduce/cases/box/RESULTS.md)

**方向**　赤いボトルP7と正しい直接の親S2を候補に含む各8入力で、両モデルとも正しい収納関係の回収は0件。　[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/box/RESULTS.md?plain=1#L1-L7)

1場面で、親箱の提示有無と入れ子関係の正否を比較。代表例の診断に限定。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/box/trials.tsv](../../reproduce/cases/box/trials.tsv)|64|`task arm main extra parent_shown compatible_shown outcome child_retained child_typed parent_retained parent_typed exact typed unique compatible outer …`|
|[cases/box/review.html](../../reproduce/cases/box/review.html)|-|`-`|

<details><summary>報告の表を開く　4表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`p7-1494956f-L21`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/box/PLAN.md?plain=1#L21-L28)|正解を使った対照24件|6|[関連 PLAN.md](../../reproduce/cases/box/PLAN.md)|
|[`p7-b18f4411-L17`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/box/README.md?plain=1#L17-L20)|どこで記録が途切れたか|2|[関連 README.md](../../reproduce/cases/box/README.md)|
|[`p7-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/box/RESULTS.md?plain=1#L9-L12)|正しい直接の親を渡した場合|2|[主資料 RESULTS.md](../../reproduce/cases/box/RESULTS.md)|
|[`p7-L16`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/box/RESULTS.md?plain=1#L16-L21)|正しい直接の親を渡した場合|4|[主資料 RESULTS.md](../../reproduce/cases/box/RESULTS.md)|

</details>

**関連文書**

- [収納先の候補を変えて関係判定を試し直す](../../reproduce/cases/box/PLAN.md)　`PLAN.md`
- [P7ボトルはどの箱に入っていたか](../../reproduce/cases/box/README.md)　`README.md`

**分析の問い**　[多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [物品と親箱は同じ質問に提示されていたか](../questions.md#pool)

<a id="p7-order"></a>

## P7 の入れ物を主語・目的語の順で取り違えるか

**追試**　[P7の親箱を正しく記録できた回数は、Gemmaで0件から4件に増えた](../../reproduce/cases/box/order/RESULTS.md)

**方向**　同じ画像と候補で主語を先に書かせると、親S2を含む8入力でGemmaは0→4件、Qwenは0件のまま。　[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/box/order/RESULTS.md?plain=1#L1-L7)

同一対象の出力順を変える。1本のボトルへの繰り返しであり、全物体の成功率ではない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/box/order/trials.tsv](../../reproduce/cases/box/order/trials.tsv)|96|`task model group view arm sequence shown outcome expected_first first edges subjects objects root_match fields_match child_retained …`|
|[cases/box/order/repeat.json](../../reproduce/cases/box/order/repeat.json)|-|`-`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`p7-order-606e745e-L12`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/box/order/PLAN.md?plain=1#L12-L17)|固定する条件|4|[関連 PLAN.md](../../reproduce/cases/box/order/PLAN.md)|
|[`p7-order-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/box/order/RESULTS.md?plain=1#L11-L20)|正しい親箱を提示した場合|8|[主資料 RESULTS.md](../../reproduce/cases/box/order/RESULTS.md)|

</details>

**関連文書**

- [P7の関係の向きと、出力欄の順序](../../reproduce/cases/box/order/PLAN.md)　`PLAN.md`
- [物品と箱の向きが逆になる原因を調べる](../../reproduce/cases/box/order/README.md)　`README.md`

**分析の問い**　[多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [親子や主語・目的語が逆になる原因は何か](../questions.md#direction)

<a id="lookup"></a>

## 最後に見た原画を公開データで照合する

**追試**　[写真と動画の記録から、最後に見た物を探す](../../reproduce/cases/finder/README.md)

**時刻**　同じ箱の検索で時刻上限なしの先頭候補は18.967秒、13秒までなら12.267秒。根拠枠と原画を開いて確かめられる。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/finder/README.md?plain=1#L1-L5)

写真・動画の所在、照合用画像、再生できる範囲を確認。画面表示と予測精度を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/finder/catalog.json.gz](../../reproduce/cases/finder/catalog.json.gz)|-|`-`|
|[cases/finder/files.json.gz](../../reproduce/cases/finder/files.json.gz)|-|`-`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`lookup-L18`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/finder/README.md?plain=1#L18-L24)|1 画像を取得せずに検索する|5|[主資料 README.md](../../reproduce/cases/finder/README.md)|

</details>

**分析の問い**　[連続動画を日本語で探すと、元の場面に戻れるか](../questions.md#frame-search) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="location"></a>

## 物品の候補を1件から3件に増やす

**追試**　[物品の候補を3件まで広げると、Qwenは実写で2問から5問に増えた](../../reproduce/cases/location/RESULTS.md)

**収納**　物品候補を最大3件とし、実写16問の直接の相手等を照合。品名先行と関係のみでQwenは各5問、Gemmaは2問と3問。　[原文 7〜16行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/RESULTS.md?plain=1#L7-L16)

実写16枚と合成8枚で物品・関係・直接の相手を照合。600行の繰り返しは写真単位で対応させる。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/trials.tsv](../../reproduce/cases/location/trials.tsv)|600|`key medium scene outcome offered_child offered_both chosen answered hit other subject link target`|
|[cases/location/review.html](../../reproduce/cases/location/review.html)|-|`-`|

<details><summary>報告の表を開く　4表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`location-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/RESULTS.md?plain=1#L11-L17)|先に品名を出す効果|5|[主資料 RESULTS.md](../../reproduce/cases/location/RESULTS.md)|
|[`location-L23`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/RESULTS.md?plain=1#L23-L29)|どこで候補が足りなくなったか|5|[主資料 RESULTS.md](../../reproduce/cases/location/RESULTS.md)|
|[`location-L35`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/RESULTS.md?plain=1#L35-L43)|同じ写真での増減と合意|7|[主資料 RESULTS.md](../../reproduce/cases/location/RESULTS.md)|
|[`location-L53`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/RESULTS.md?plain=1#L53-L58)|実行と確認|4|[主資料 RESULTS.md](../../reproduce/cases/location/RESULTS.md)|

</details>

**関連文書**

- [問い合わせた物品の収納先を1段だけ選ぶ](../../reproduce/cases/location/PLAN.md)　`PLAN.md`
- [8場面の静止画から物品と直接の収納先を選ぶ追試](../../reproduce/cases/location/README.md)　`README.md`

**分析の問い**　[部屋のどこに何があり、移動したか](../questions.md#room) ｜ [どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models) ｜ [候補を複数提示すると正解が増えるか、誤案内が増えるか](../questions.md#guide) ｜ [「本」の所在が11段の経路で返るとき何を疑うか](../questions.md#ego-route)

<a id="cpu-dino"></a>

## 24枚の DINO 検出を CPU と GPU で照合

**追試**　[検出をCPUでやり直したとき、同じ写真から同じ場所を案内できるか](../../reproduce/cases/location/detector/RESULTS.md)

**追試**　DINOのCPU再検出後も位置規則の正誤は24枚で同じ。判定モデルに渡す140要求のうち、入力が同一だった例はない。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/detector/RESULTS.md?plain=1#L1-L5)

同じ入力456件の位置、値、候補採否を比較。数値再現と探索の正解を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/detector/trials.tsv](../../reproduce/cases/location/detector/trials.tsv)|24|`photo medium scene shared comparable common_edges gpu_nodes gpu_box gpu_typed gpu_all_edges gpu_hits gpu_offered1 gpu_offered3 gpu_guide gpu_found gpu_first …`|
|[cases/location/detector/inputs.tsv](../../reproduce/cases/location/detector/inputs.tsv)|24|`photo medium kind old new requests 5 4 3 2 no_xy`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`cpu-dino-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/detector/RESULTS.md?plain=1#L11-L24)|写真ごとの結果|12|[主資料 RESULTS.md](../../reproduce/cases/location/detector/RESULTS.md)|
|[`cpu-dino-L34`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/detector/RESULTS.md?plain=1#L34-L39)|正誤が同じでも、言語モデルへの要求は変わる|4|[主資料 RESULTS.md](../../reproduce/cases/location/detector/RESULTS.md)|

</details>

**関連文書**

- [収納の静止画24枚でDINOの検出から再現できるか](../../reproduce/cases/location/detector/PLAN.md)　`PLAN.md`
- [収納の24枚で、物体の検出から調べる](../../reproduce/cases/location/detector/README.md)　`README.md`

**分析の問い**　[GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="seven"></a>

## Qwen・Gemma・DINO の単独と全7組で検出

**追試**　[物品と置き場所を一緒に検出できるか](../../reproduce/cases/location/inventory/RESULTS.md)

**候補**　実写16問でDINOとQwenを組み合わせると両端を検出できたのは7→9枚、両方が選択肢に入ったのは6→7枚。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/RESULTS.md?plain=1#L1-L5)

同じ24枚で物品と相手の両方が候補に入るかを確認。両端の存在と正しい関係の選択は別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/inventory/totals.tsv](../../reproduce/cases/location/inventory/totals.tsv)|26|`medium source n ok empty partial absent_sources removed ref named nodes box typed official official_hit duplicate_boxes …`|
|[cases/location/inventory/overlap.tsv](../../reproduce/cases/location/inventory/overlap.tsv)|312|`medium photo arm method strict offered child relation partner correct_predicate child_type child_iou child_ambiguous partner_type partner_iou partner_ambiguous …`|
|[cases/location/inventory/repetition.tsv](../../reproduce/cases/location/inventory/repetition.tsv)|96|`task outcome attempt tokens length field label_number early main strict remaining`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`seven-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/RESULTS.md?plain=1#L11-L19)|写真を指定して所在を尋ねる|7|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/RESULTS.md)|
|[`seven-L31`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/RESULTS.md?plain=1#L31-L36)|同じ机・箱を複数の枠で検出した場合|4|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/RESULTS.md)|
|[`seven-L42`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/RESULTS.md?plain=1#L42-L50)|合成8枚と一覧|7|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/RESULTS.md)|

</details>

**関連文書**

- [物品と相手の両方を候補に入れるための比較](../../reproduce/cases/location/inventory/PLAN.md)　`PLAN.md`
- [DINO、Qwen、Gemmaが見つけた物品を比較する](../../reproduce/cases/location/inventory/README.md)　`README.md`

**分析の問い**　[DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models)

<a id="brief"></a>

## 品名を短く指定すると見落としは減るか

**追試**　[短い品名を求めると物品と収納先を見つけやすいか](../../reproduce/cases/location/inventory/brief/RESULTS.md)

**形式**　品名を1〜3語にする指示を足すとGemmaの打ち切りは24枚中4→8枚。Qwenの生成量は22,926→15,452トークン。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/brief/RESULTS.md?plain=1#L1-L5)

同じ24枚で1〜3語指定と対照を比較。反復の抑制と正しい両端が見つかる効果を別に評価。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/inventory/brief/trials.tsv](../../reproduce/cases/location/inventory/brief/trials.tsv)|168|`medium photo arm old_stage stage old_ok ok old_nodes nodes old_typed typed old_both both old_hits hits old_detected_requested …`|
|[cases/location/inventory/brief/calls.tsv](../../reproduce/cases/location/inventory/brief/calls.tsv)|48|`task old_outcome old_field old_label_number old_main old_length old_remaining old_tokens old_attempt outcome field label_number main length remaining tokens …`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`brief-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/brief/RESULTS.md?plain=1#L11-L14)|生成が完了するか|2|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/brief/RESULTS.md)|
|[`brief-L22`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/brief/RESULTS.md?plain=1#L22-L30)|写真を指定した所在の質問|7|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/brief/RESULTS.md)|
|[`brief-L32`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/brief/RESULTS.md?plain=1#L32-L40)|写真を指定した所在の質問|7|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/brief/RESULTS.md)|

</details>

**関連文書**

- [品名を1〜3語にすると反復と見落としは減るか](../../reproduce/cases/location/inventory/brief/PLAN.md)　`PLAN.md`
- [反復と物品の見落としを同じ24枚で調べる](../../reproduce/cases/location/inventory/brief/README.md)　`README.md`

**分析の問い**　[Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition)

<a id="links"></a>

## 物品を列挙した候補が正しい所在案内につながるか

**追試**　[候補が増えると所在を正しく答えられるか](../../reproduce/cases/location/inventory/links/RESULTS.md)

**収納**　実写16問でDINOだけの候補から3モデルの統合候補に替えると、所在一致はQwen判定で5→4問、Gemma判定で3→2問。　[原文 5〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/links/RESULTS.md?plain=1#L5-L7)

936判定で両端の提示、選択、回答、直接の相手の正解を追う。条件ごとに同じ写真を対応付ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/inventory/links/trials.tsv](../../reproduce/cases/location/inventory/links/trials.tsv)|936|`medium scene photo arm method stage offered_both decision chosen answered hit target subject link origin task …`|
|[cases/location/inventory/links/overlap.tsv](../../reproduce/cases/location/inventory/links/overlap.tsv)|936|`medium photo arm method strict offered child relation partner correct_predicate child_type child_iou child_ambiguous partner_type partner_iou partner_ambiguous …`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`links-L13`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/links/RESULTS.md?plain=1#L13-L27)|どの組み合わせで合ったか|13|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/links/RESULTS.md)|

</details>

**関連文書**

- [候補の追加が収納先の一致につながるか](../../reproduce/cases/location/inventory/links/PLAN.md)　`PLAN.md`
- [物品列挙から直接の収納先まで比較する](../../reproduce/cases/location/inventory/links/README.md)　`README.md`

**分析の問い**　[どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models) ｜ [同じ検出枠をQwenとGemmaに渡すと、片方だけが関係を出すのは何枚か](../questions.md#graph-shared) ｜ [箱や棚の中身が一覧に出ないのは、どの段階で失敗したからか](../questions.md#contents) ｜ [物品と箱の枠が全部そろっても一覧が間違うのはなぜか](../questions.md#inventory-edge) ｜ [候補を複数提示すると正解が増えるか、誤案内が増えるか](../questions.md#guide)

<a id="name-check"></a>

## 位置の説明を含む品名と枠の失敗を分離

**再集計**　[品名の位置説明と検出の失敗を切り分ける](../../reproduce/cases/location/inventory/names/README.md)

**品名**　Gemmaの反復ペナルティ変更で位置と種類の一致は21→5件。品名から位置説明を分ける照合に替えると29→26件。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/names/README.md?plain=1#L1-L5)

反復抑制の実行を再利用。表記の読み替え、位置のみ、名前付きの一致を比較。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/inventory/names/totals.tsv](../../reproduce/cases/location/inventory/names/totals.tsv)|224|`medium source variant policy n ok nodes box typed both hits reverse other_parent detected_requested both_requested offered …`|
|[cases/location/inventory/names/changes.tsv](../../reproduce/cases/location/inventory/names/changes.tsv)|1359|`variant policy photo model attempt node before label medium assigned`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`name-check-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/names/README.md?plain=1#L11-L16)|比較方法|4|[主資料 README.md](../../reproduce/cases/location/inventory/names/README.md)|
|[`name-check-L24`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/names/README.md?plain=1#L24-L33)|実写で、品名を変えると何が変わるか|8|[主資料 README.md](../../reproduce/cases/location/inventory/names/README.md)|

</details>

**関連文書**

- [検出枠と品名のどちらで種類の一致を失ったか](../../reproduce/cases/location/inventory/names/PLAN.md)　`PLAN.md`

**分析の問い**　[物の位置は合うのに名前で見つからないのはなぜか](../questions.md#detect-name)

<a id="penalty-panel"></a>

## 反復ペナルティで収納先の検出は良くなるか

**追試**　[反復を防ぐと、物品と収納先まで見つけやすくなるか](../../reproduce/cases/location/inventory/penalty/RESULTS.md)

**形式**　Gemmaの反復ペナルティを1.0から1.1にすると生成完了は20→24/24枚。実写で物品と相手を両方提示した写真は2→0枚。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/penalty/RESULTS.md?plain=1#L1-L5)

192要求・672行。写真ごとに生成失敗、検出した物品と相手、採用件数を比較。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/inventory/penalty/totals.tsv](../../reproduce/cases/location/inventory/penalty/totals.tsv)|56|`medium source variant n ok nodes box typed both hits reverse other_parent detected_requested both_requested offered first …`|
|[cases/location/inventory/penalty/trials.tsv](../../reproduce/cases/location/inventory/penalty/trials.tsv)|672|`medium photo source variant stage ok nodes box typed both hits reverse other_parent detected_requested both_requested offered …`|
|[cases/location/inventory/penalty/calls.tsv](../../reproduce/cases/location/inventory/penalty/calls.tsv)|192|`medium model photo variant outcome field label_number main length remaining tokens seconds nodes attempt`|

<details><summary>報告の表を開く　5表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`penalty-panel-94539da7-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/penalty/PLAN.md?plain=1#L9-L14)|比較の単位|4|[関連 PLAN.md](../../reproduce/cases/location/inventory/penalty/PLAN.md)|
|[`penalty-panel-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/penalty/RESULTS.md?plain=1#L11-L20)|同じ24枚で元の指示と短い指示を比較|8|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/penalty/RESULTS.md)|
|[`penalty-panel-L29`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/penalty/RESULTS.md?plain=1#L29-L34)|改善と悪化を両方数える|4|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/penalty/RESULTS.md)|
|[`penalty-panel-L44`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/penalty/RESULTS.md?plain=1#L44-L52)|DINOと併用した場合|7|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/penalty/RESULTS.md)|
|[`penalty-panel-L54`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/inventory/penalty/RESULTS.md?plain=1#L54-L62)|DINOと併用した場合|7|[主資料 RESULTS.md](../../reproduce/cases/location/inventory/penalty/RESULTS.md)|

</details>

**関連文書**

- [反復ペナルティと短い品名指示を分けて検証する](../../reproduce/cases/location/inventory/penalty/PLAN.md)　`PLAN.md`
- [反復ペナルティ、指示の変更、その併用](../../reproduce/cases/location/inventory/penalty/README.md)　`README.md`

**分析の問い**　[Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition)

<a id="linked"></a>

## 検出をやり直したときの収納先の再現性

**追試**　[検出をやり直すと、同じ収納先を選べるか](../../reproduce/cases/location/linked/RESULTS.md)

**追試**　検出をやり直すと実写16問の一致はQwenで5→3問、Gemmaで3→3問。Gemmaは一致した写真が入れ替わった。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/linked/RESULTS.md?plain=1#L1-L5)

同じ質問216組、重複を除いた判定変化140組。検出の差とモデルの選択の変化を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/linked/trials.tsv](../../reproduce/cases/location/linked/trials.tsv)|216|`key medium scene source status before_offered_both before_outcome before_target before_link before_hit before_task after_offered_both after_outcome after_target after_link after_hit …`|
|[cases/location/linked/choices.tsv](../../reproduce/cases/location/linked/choices.tsv)|140|`task photo medium model form inputs decision score coordinates changed max_delta`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`linked-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/linked/RESULTS.md?plain=1#L11-L21)|位置規則とモデルの比較|9|[主資料 RESULTS.md](../../reproduce/cases/location/linked/RESULTS.md)|
|[`linked-L27`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/linked/RESULTS.md?plain=1#L27-L32)|関係だけを答える主比較で変化した写真|4|[主資料 RESULTS.md](../../reproduce/cases/location/linked/RESULTS.md)|
|[`linked-L40`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/linked/RESULTS.md?plain=1#L40-L44)|追加分析 座標の僅かな差と選択|3|[主資料 RESULTS.md](../../reproduce/cases/location/linked/RESULTS.md)|

</details>

**関連文書**

- [検出をCPUでやり直した写真で、最終的な所在も再現できるか](../../reproduce/cases/location/linked/PLAN.md)　`PLAN.md`
- [写真から検出、物品の選択、収納先の判定までをCPUでつなぐ](../../reproduce/cases/location/linked/README.md)　`README.md`

**分析の問い**　[全景、切り出し、描画枠、数値座標のどれを渡すか](../questions.md#input)

<a id="round"></a>

## 座標の小数点以下5・3・2桁で選択が変わるか

**追試**　[座標を小数点以下3桁で伝えると、実写の取り違えが一部減った](../../reproduce/cases/location/linked/rounding/RESULTS.md)

**収納**　DINOのCPU検出を使い座標を小数点以下3桁で渡すと、実写16問でQwenは3→5問、Gemmaは3→4問一致。　[原文 1〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/linked/rounding/RESULTS.md?plain=1#L1-L5)

同じ物品と候補を指定した288判定。桁変更後の一致、正解、一意の要求をそれぞれ比較。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/location/linked/rounding/trials.tsv](../../reproduce/cases/location/linked/rounding/trials.tsv)|288|`cell medium photo side model digits task collapsed outcome subject link target hit change score same_input …`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`round-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/linked/rounding/RESULTS.md?plain=1#L11-L16)|物品、直接の相手、関係と向きまで合った数|4|[主資料 RESULTS.md](../../reproduce/cases/location/linked/rounding/RESULTS.md)|
|[`round-L27`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/location/linked/rounding/RESULTS.md?plain=1#L27-L31)|同じ入力を再実行した場合と、同じ回答を共有した場合|3|[主資料 RESULTS.md](../../reproduce/cases/location/linked/rounding/RESULTS.md)|

</details>

**関連文書**

- [枠の座標の桁数を変えると、収納先の判定は安定するか](../../reproduce/cases/location/linked/rounding/PLAN.md)　`PLAN.md`
- [収納先を尋ねるときの枠の座標](../../reproduce/cases/location/linked/rounding/README.md)　`README.md`

**分析の問い**　[全景、切り出し、描画枠、数値座標のどれを渡すか](../questions.md#input)

<a id="probes"></a>

## 11動画を横断した時刻検索と収録内検索

**追試**　[録画が分かれば、その中で時刻まで絞れるか](../../reproduce/cases/probes/RESULTS.md)

**時刻**　日本語を短い英語の特徴記述に変換。上位3枚が指定時刻の前後1秒に届いたのは36問中6問、正しい録画を指定すると9問。　[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/probes/RESULTS.md?plain=1#L1-L7)

毎秒1枚を対象に同じ質問で検索範囲を変更。2,160行は繰り返し。36枚の補助検索と範囲を区別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/probes/summary.tsv](../../reproduce/cases/probes/summary.tsv)|60|`form method mode n missing s1_at_1 s1_at_3 s1_at_10 s1_gain s1_loss s3_at_1 s3_at_3 s3_at_10 s3_gain s3_loss`|
|[cases/probes/trials.tsv](../../reproduce/cases/probes/trials.tsv)|2160|`query_id form method mode clip ms missing rank_1s same_before other_before s1_at_1 s1_at_3 s1_at_10 s3_at_1 s3_at_3 s3_at_10 …`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`probes-670faf18-L13`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/probes/PLAN.md?plain=1#L13-L19)|同じ順位から候補を選ぶ方法|5|[関連 PLAN.md](../../reproduce/cases/probes/PLAN.md)|
|[`probes-da5b108d-L38`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/probes/README.md?plain=1#L38-L42)|2 配布元の動画からコマを取り直し、保存したベクトルで検索を再計算する|3|[関連 README.md](../../reproduce/cases/probes/README.md)|
|[`probes-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/probes/RESULTS.md?plain=1#L11-L18)|上位3枚のどれかが同じ動画の指定時刻±1秒に入った問数|6|[主資料 RESULTS.md](../../reproduce/cases/probes/RESULTS.md)|

</details>

**関連文書**

- [11本の動画をまとめて探すとき、別の動画の候補に押し出されるのか](../../reproduce/cases/probes/PLAN.md)　`PLAN.md`
- [11本の動画から指定時刻を探す追試](../../reproduce/cases/probes/README.md)　`README.md`

**分析の問い**　[連続動画を日本語で探すと、元の場面に戻れるか](../questions.md#frame-search)

<a id="blind"></a>

## 方式名を隠して候補と辺を目視する

**未審査**　[実験015の写真と関係を、方式名を伏せて確認する](../../reproduce/cases/review/README.md)

**未審査**　方式名を伏せた独立60枚の確認対象は4,638項目。審査票の復元は可能で、人手による適合率は未確定。　[原文 1〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/review/README.md?plain=1#L1-L9)

開発・独立別の審査資料。入力を準備済みでも人手による適合率の測定が終わったことにはならない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[cases/review/test.json.gz](../../reproduce/cases/review/test.json.gz)|-|`-`|
|[cases/review/dev40.json.gz](../../reproduce/cases/review/dev40.json.gz)|-|`-`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`blind-L5`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/cases/review/README.md?plain=1#L5-L9)|実験015の写真と関係を、方式名を伏せて確認する|3|[主資料 README.md](../../reproduce/cases/review/README.md)|

</details>

**分析の問い**　[自由記述で物体数の指定や形式制約は必要か](../questions.md#open-caption) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="snapshot"></a>

## 最初のファイル・条件・配布一覧の固定版

**監査**　[実験001から016までの結果を分析する前の確認](../../reproduce/inventory/README.md)

**記録**　実験001から016までの報告がそろった時点の索引。後続の実写、家庭用品、時刻指定の記録は追加資料を参照。　[原文 1〜7行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/README.md?plain=1#L1-L7)

固定時点の1,218行に載る状態。最新の追試、ログ、進捗は後続資料と突合。過去版と現行版を合算しない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/evidence-field-order-20261226/conditions.tsv](../../reproduce/inventory/evidence-field-order-20261226/conditions.tsv)|1218|`experiment id population family option status evidence`|
|[inventory/evidence-field-order-20261226/receipt.json](../../reproduce/inventory/evidence-field-order-20261226/receipt.json)|-|`-`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`snapshot-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/README.md?plain=1#L9-L16)|実験001から016までの結果を分析する前の確認|6|[主資料 README.md](../../reproduce/inventory/README.md)|
|[`snapshot-L24`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/README.md?plain=1#L24-L41)|実験ごとの入口|16|[主資料 README.md](../../reproduce/inventory/README.md)|

</details>

**分析の問い**　[まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps)

<a id="workload"></a>

## グリッドサーチの組み合わせ数と実処理数

**計時**　[どこを総当たりし、何を数えているか](../../reproduce/inventory/WORKLOAD.md)

**記録**　入れ子の比較は単体24条件とDINO併用48条件。計72条件の432件で完成44件、未完成388件。　[原文 7〜17行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/WORKLOAD.md?plain=1#L7-L17)

固定要因と入力再利用の関係を確認。予定、処理された要求、形式合格、採点成功を区別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/budget-20261226-1302.json](../../reproduce/inventory/budget-20261226-1302.json)|-|`-`|
|[experiments/development-01.txt](../../experiments/development-01.txt)|-|`-`|

<details><summary>報告の表を開く　4表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`workload-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/WORKLOAD.md?plain=1#L11-L15)|1 入れ子収納で終えた比較|3|[主資料 WORKLOAD.md](../../reproduce/inventory/WORKLOAD.md)|
|[`workload-L23`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/WORKLOAD.md?plain=1#L23-L30)|2 実写11動画の36枚で比べるもの|6|[主資料 WORKLOAD.md](../../reproduce/inventory/WORKLOAD.md)|
|[`workload-L38`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/WORKLOAD.md?plain=1#L38-L45)|3 開発動画14本の総量|6|[主資料 WORKLOAD.md](../../reproduce/inventory/WORKLOAD.md)|
|[`workload-L53`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/WORKLOAD.md?plain=1#L53-L57)|4 処理時間を左右する要因|3|[主資料 WORKLOAD.md](../../reproduce/inventory/WORKLOAD.md)|

</details>

**分析の問い**　[どのコマを保存し、どの順に検索するか](../questions.md#sampling) ｜ [何を総当たりしていて、独立の試行はいくつか](../questions.md#grid) ｜ [QwenとGemmaを交代するとき、次の起動までどれくらい間が空くか](../questions.md#handover) ｜ [長い動画のDINO処理はモデルの読み直しで遅くなっているか](../questions.md#detector-load) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost)

<a id="house"></a>

## 家庭用品の枠・名称・検索を通した再集計

**再集計**　[家庭用品を探すときに、枠と名前はどこまで合うか](../../reproduce/inventory/household-v1/README.md)

**品名**　一般名を使ったDINOで家庭用品の位置は90/120件が一致。位置に加えて種類まで合ったのは2件。　[原文 5〜13行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/household-v1/README.md?plain=1#L5-L13)

同じ観測での位置と名称を確認してから質問別順位へ。対応する24コマを原表と二重に計上しない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/household-v1/observation-pairs.tsv](../../reproduce/inventory/household-v1/observation-pairs.tsv)|364|`metric a b n both only_a only_b neither b_minus_a`|
|[inventory/household-v1/search.tsv](../../reproduce/inventory/household-v1/search.tsv)|2160|`scope level method alternate metric condition hits n`|
|[inventory/household-v1/search-pairs.tsv.gz](../../reproduce/inventory/household-v1/search-pairs.tsv.gz)|15120|`scope level method alternate metric a b n both only_a only_b neither b_minus_a`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`house-L13`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/household-v1/README.md?plain=1#L13-L28)|1 位置・種類・商品名|14|[主資料 README.md](../../reproduce/inventory/household-v1/README.md)|
|[`house-L44`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/household-v1/README.md?plain=1#L44-L60)|2 録画を指定せずに探す|15|[主資料 README.md](../../reproduce/inventory/household-v1/README.md)|
|[`house-L69`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/household-v1/README.md?plain=1#L69-L73)|3 原表と照合方法|3|[主資料 README.md](../../reproduce/inventory/household-v1/README.md)|

</details>

**分析の問い**　[Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [どの段階でDINOの枠を渡すと関係のある画像が増えるか](../questions.md#graph-full) ｜ [物の位置は合うのに名前で見つからないのはなぜか](../questions.md#detect-name)

<a id="health"></a>

## 形式は正しいのに空のグラフが返る頻度

**監査**　[形式を通過したグラフと、物が記録されたグラフ](../../reproduce/inventory/recognition/README.md)

**形式**　公開動画11本から36枚を直接グラフ化。有効で物体を含むのはQwenで4枚、Gemmaで16枚。有効で空は各32枚と1枚。　[原文 7〜14行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/recognition/README.md?plain=1#L7-L14)

各実行で処理済み、形式合格、物品あり、関係ありを別集計。サーバー起動と推論所要時間を分離。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/recognition/reference/summary.tsv](../../reproduce/inventory/recognition/reference/summary.tsv)|48|`run condition planned pending upstream reused no_candidates transport replies ok truncated invalid graph_replies empty nodes edges …`|
|[inventory/recognition/render-extra/tasks.tsv](../../reproduce/inventory/recognition/render-extra/tasks.tsv)|768|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/recognition/storage-verify/servers.tsv](../../reproduce/inventory/recognition/storage-verify/servers.tsv)|2|`run server ready_s`|

<details><summary>報告の表を開く　6表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`health-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/recognition/README.md?plain=1#L11-L16)|単体の直接生成 R1|4|[主資料 README.md](../../reproduce/inventory/recognition/README.md)|
|[`health-L26`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/recognition/README.md?plain=1#L26-L31)|単体の説明文 R0 と時間|4|[主資料 README.md](../../reproduce/inventory/recognition/README.md)|
|[`health-L68`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/recognition/README.md?plain=1#L68-L71)|併用を始める前の所要時間の見積もり|2|[主資料 README.md](../../reproduce/inventory/recognition/README.md)|
|[`health-L88`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/recognition/README.md?plain=1#L88-L93)|収納54枚と家庭用品24枚の単体結果|4|[主資料 README.md](../../reproduce/inventory/recognition/README.md)|
|[`health-L112`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/recognition/README.md?plain=1#L112-L116)|追加の併用推論は何回になるか|3|[主資料 README.md](../../reproduce/inventory/recognition/README.md)|
|[`health-L133`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/recognition/README.md?plain=1#L133-L136)|EgoVizの代表画像8枚|2|[主資料 README.md](../../reproduce/inventory/recognition/README.md)|

</details>

**分析の問い**　[同じ写真で説明文と直接生成のどちらから探せるか](../questions.md#direct-photo) ｜ [実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [QwenとGemmaのモデル起動待ちは、長い実験のどれくらいを占めるか](../questions.md#server-load) ｜ [GPUは推論中にどれくらい使われ、どこに観測の空白があるか](../questions.md#gpu-use) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost)

<a id="render"></a>

## 3D全8場面の物品・時刻・経路と追加視点

**再集計**　[合成した8場面で物品と経路の検索を比べる](../../reproduce/inventory/render-v1/README.md)

**順位**　合成144枚でDINOの閾値を0.30→0.20にすると物品の位置一致は432件増加。I4で対象が1位の質問は11→7/120問。　[原文 54〜66行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/README.md?plain=1#L54-L66)

基本144枚と追加54枚を分け、位置、名称、個体、時刻、経路を順に確認。追加視点は同じ配置を再撮影。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/render-v1/summary.tsv](../../reproduce/inventory/render-v1/summary.tsv)|1728|`scene form level group condition n item_1 item_3 when_1 when_3 exact_1 exact_3 offered upstream unavailable unknown …`|
|[inventory/render-v1/questions.tsv.gz](../../reproduce/inventory/render-v1/questions.tsv.gz)|11520|`condition form level id task scene state failed_frames proposed item_1 item_3 when_1 when_3 exact_1 exact_3 offered …`|
|[inventory/render-v1/observations.tsv](../../reproduce/inventory/render-v1/observations.tsv)|1092|`scene role metric condition visible eligible hits instances ever_hit`|
|[inventory/render-v1/supplementary.tsv](../../reproduce/inventory/render-v1/supplementary.tsv)|24|`scene time condition items failed pixels_before pixels_extra pixels_union pixels_new position_before position_extra position_union position_new category_before category_extra category_union …`|

<details><summary>報告の表を開く　6表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`render-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/README.md?plain=1#L11-L16)|何を同じ条件にするか|4|[主資料 README.md](../../reproduce/inventory/render-v1/README.md)|
|[`render-L22`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/README.md?plain=1#L22-L27)|どの成功を数えるか|4|[主資料 README.md](../../reproduce/inventory/render-v1/README.md)|
|[`render-L60`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/README.md?plain=1#L60-L67)|基本144枚の結果|6|[主資料 README.md](../../reproduce/inventory/render-v1/README.md)|
|[`render-L79`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/README.md?plain=1#L79-L86)|質問別の検索|6|[主資料 README.md](../../reproduce/inventory/render-v1/README.md)|
|[`render-L107`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/README.md?plain=1#L107-L112)|別の角度から54枚を追加した場合|4|[主資料 README.md](../../reproduce/inventory/render-v1/README.md)|
|[`render-05752f9d-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/refine/PROTOCOL.md?plain=1#L9-L15)|どの結果に何を尋ねるか|5|[関連 PROTOCOL.md](../../reproduce/inventory/render-v1/refine/PROTOCOL.md)|

</details>

**関連文書**

- [同じ3D画像で候補の出し方と再判定を比べる計画](../../reproduce/inventory/render-v1/refine/PROTOCOL.md)　`PROTOCOL.md`

**分析の問い**　[部屋のどこに何があり、移動したか](../questions.md#room) ｜ [倉庫のコンテナと中身をどこまで記録できるか](../questions.md#warehouse) ｜ [3Dの棚、箱、部屋、机などで、最初の候補に目当ての物品が来る方式はどれか](../questions.md#view-top) ｜ [DINOの設定や再判定で見つかる物品が増えると、検索の1位も増えるか](../questions.md#view-detect) ｜ [3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか](../questions.md#view-blocked) ｜ [物品が1位で見つかるのに、部屋から収納先までの完全な経路が出ないのはなぜか](../questions.md#view-path) ｜ [最上位の部屋を除き、机や箱などの直接の収納先だけなら分かるか](../questions.md#view-parent) ｜ [最後に直接見えた時点と、それより前の正しい物品の画像を区別できるか](../questions.md#view-last) ｜ [3Dの質問で箱の中身を過不足なく返せたか。入れ子と直下を分けて調べたい](../questions.md#view-contents) ｜ [倉庫のコンテナを別方向から撮り足すと、同じ物品を何件見つけられるか](../questions.md#camera-angle) ｜ [多段収納では別の角度から撮ると、物品が見えても種類は分からないままか](../questions.md#camera-nested)

<a id="repetition"></a>

## 家庭用品・机・合成収納で生成設定を変える

**開発**　[反復を抑えたときに何が残るか](../../reproduce/inventory/repetition/README.md)

**形式**　TUMの6枚でQwenに反復ペナルティを加えるとグラフ正常は3→6枚、処理時間は364.6→34.0秒。採用された関係は0本のまま。　[原文 33〜44行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/repetition/README.md?plain=1#L33-L44)

同じ入力に対する再推論。形式、出力数、正しい位置や名称を順に比較。違う資料の要求をまとめて率にしない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/repetition/household/pairs.tsv](../../reproduce/inventory/repetition/household/pairs.tsv)|48|`method a b metric n both only_a only_b neither`|
|[inventory/repetition/tum/pairs.tsv](../../reproduce/inventory/repetition/tum/pairs.tsv)|48|`method a b metric n both only_a only_b neither`|
|[inventory/repetition/render/pairs.tsv](../../reproduce/inventory/repetition/render/pairs.tsv)|48|`method a b metric n both only_a only_b neither`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`repetition-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/repetition/README.md?plain=1#L7-L11)|反復を抑えたときに何が残るか|3|[主資料 README.md](../../reproduce/inventory/repetition/README.md)|
|[`repetition-L39`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/repetition/README.md?plain=1#L39-L46)|TUMの実写6枚|6|[主資料 README.md](../../reproduce/inventory/repetition/README.md)|
|[`repetition-L62`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/repetition/README.md?plain=1#L62-L69)|合成の入れ子収納6枚|6|[主資料 README.md](../../reproduce/inventory/repetition/README.md)|

</details>

**分析の問い**　[雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [Qwenの生成上限を延ばさず反復を抑えると、同じ写真で最後まで書けるか](../questions.md#fixed-cap-qwen) ｜ [同じ反復抑制をGemmaにも適用すると、使えるグラフは増えたか](../questions.md#fixed-cap-gemma) ｜ [同じ画像で反復抑制を変えた15枚をまとめると、上限に達したグラフに関係を残せたか](../questions.md#fixed-cap-transfer) ｜ [Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか](../questions.md#limit-current) ｜ [生成を早く打ち切ると正常なグラフをいくつ失うか](../questions.md#prefix-transfer) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition)

<a id="requery"></a>

## 動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる

**開発**　[「箱を最後に見た場所」を質問した後に見る範囲](../../reproduce/inventory/requery/README.md)

**候補**　同じ570枚で直接質問からDINOの検証付きに替えると、候補があるコマはQwen 222→9枚、Gemma 28→3枚。独立した所在の正解はない。　[原文 42〜51行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/requery/README.md?plain=1#L42-L51)

箱はI6とI6-Dの同じ570枚、I5とI6の同じ150枚を対にする。未評価の所在と候補の有無、失敗分を含む時間と採用分だけの時間を区別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/requery/box/summary.tsv](../../reproduce/inventory/requery/box/summary.tsv)|6|`method frames success invalid truncated overflow nonempty items parents tracks latest_ms ties state missing_seed seconds valid_vlm_s …`|
|[inventory/requery/box/method_pairs.tsv](../../reproduce/inventory/requery/box/method_pairs.tsv)|42|`a b metric n both only_a only_b neither`|
|[inventory/requery/box/windows.tsv](../../reproduce/inventory/requery/box/windows.tsv)|10|`method window frames first_ms last_ms valid invalid truncated nonempty with_parent unknown_with_parent seconds`|
|[inventory/requery/box/formats.tsv](../../reproduce/inventory/requery/box/formats.tsv)|18|`method state error n lists parent_zero unknown_with_parent uncoupled_parent missing_label zero_child`|
|[inventory/requery/box/parent_fields.tsv](../../reproduce/inventory/requery/box/parent_fields.tsv)|6|`method invalid literal_zero_unknown literal_with_box literal_with_relation other_text unnamed undecoded`|
|[inventory/requery/box/repeat.tsv](../../reproduce/inventory/requery/box/repeat.tsv)|2|`model total text_equal state_equal both_ok same_list only_i5 only_i6`|
|[inventory/requery/box/paired.tsv](../../reproduce/inventory/requery/box/paired.tsv)|300|`model frame first second both_ok same_text same_stop same_list i5_count i6_count`|
|[inventory/requery/box/overlap.tsv](../../reproduce/inventory/requery/box/overlap.tsv)|7|`a b n both_nonempty shared_box shared_relation`|
|[inventory/requery/box/responses.tsv.gz](../../reproduce/inventory/requery/box/responses.tsv.gz)|2580|`method frame time attempt seconds status text wire finish tokens observations parents overflow error normalized server …`|
|[inventory/requery/box/answers.jsonl.gz](../../reproduce/inventory/requery/box/answers.jsonl.gz)|6|`anchors before_index_id counts failed_or_limited failed_seed_frames limitation method order question ranked run_id scope_frames selected_attempt_seconds state`|
|[inventory/requery/box/inputs.tsv.gz](../../reproduce/inventory/requery/box/inputs.tsv.gz)|3150|`task milliseconds rgb png request wire proposals`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`requery-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/requery/README.md?plain=1#L9-L14)|「箱を最後に見た場所」を質問した後に見る範囲|4|[主資料 README.md](../../reproduce/inventory/requery/README.md)|
|[`requery-L44`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/requery/README.md?plain=1#L44-L51)|EgoViz「箱を最後に見た場所」の結果|6|[主資料 README.md](../../reproduce/inventory/requery/README.md)|

</details>

**分析の問い**　[雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [最後に見た時刻と、その時の位置を同時に当てられるか](../questions.md#last-seen) ｜ [箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか](../questions.md#box-choice) ｜ [質問が来た時に再度画像を見る価値があるか](../questions.md#requery) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost) ｜ [同じ写真や切り出しを別の実験で何度使っているか](../questions.md#reuse)

<a id="desk-i5"></a>

## 同じ机で最後の候補時刻が合うと、物品の枠も合うか

**予備**　[机の動画で「箱を最後に見た場所」を聞くと、同じ箱が出てくるか](../../reproduce/inventory/requery/desk/RESULTS.md)

**合意**　両モデルの候補が残った19枚のうち対象枠のIoUが0.50以上は4枚、親枠と関係も揃ったのは3枚。最後の候補はともに13秒で、そこでは枠が重ならない。　[原文 5〜15行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/requery/desk/RESULTS.md?plain=1#L5-L15)

両モデルが候補を出したコマ、対象の枠まで合ったコマ、親と関係も合ったコマを比較。Qwenの同じ起点を使った1収録の1問。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/requery/desk/summary.tsv](../../reproduce/inventory/requery/desk/summary.tsv)|2|`method frames success invalid truncated overflow nonempty items parents tracks latest_ms ties state missing_seed seconds valid_vlm_s …`|
|[inventory/requery/desk/method_pairs.tsv](../../reproduce/inventory/requery/desk/method_pairs.tsv)|6|`a b metric n both only_a only_b neither`|
|[inventory/requery/desk/overlap.tsv](../../reproduce/inventory/requery/desk/overlap.tsv)|1|`a b n both_nonempty shared_box shared_relation`|
|[inventory/requery/desk/formats.tsv](../../reproduce/inventory/requery/desk/formats.tsv)|5|`method state error n lists parent_zero unknown_with_parent uncoupled_parent missing_label zero_child`|
|[inventory/requery/desk/parent_fields.tsv](../../reproduce/inventory/requery/desk/parent_fields.tsv)|2|`method invalid literal_zero_unknown literal_with_box literal_with_relation other_text unnamed undecoded`|
|[inventory/requery/desk/inputs.tsv.gz](../../reproduce/inventory/requery/desk/inputs.tsv.gz)|362|`task milliseconds rgb png request wire proposals`|
|[inventory/requery/desk/responses.tsv.gz](../../reproduce/inventory/requery/desk/responses.tsv.gz)|362|`method frame time attempt seconds status text wire finish tokens observations parents overflow error normalized server …`|
|[inventory/requery/desk/answers.jsonl.gz](../../reproduce/inventory/requery/desk/answers.jsonl.gz)|2|`anchors before_index_id counts failed_or_limited failed_seed_frames limitation method order question ranked run_id scope_frames selected_attempt_seconds state`|
|[inventory/requery/desk/protocol.json](../../reproduce/inventory/requery/desk/protocol.json)|-|`-`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`desk-i5-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/requery/desk/RESULTS.md?plain=1#L7-L10)|机の動画で「箱を最後に見た場所」を聞くと、同じ箱が出てくるか|2|[主資料 RESULTS.md](../../reproduce/inventory/requery/desk/RESULTS.md)|

</details>

**分析の問い**　[雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [最後に見た時刻と、その時の位置を同時に当てられるか](../questions.md#last-seen) ｜ [質問が来た時に再度画像を見る価値があるか](../questions.md#requery) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost)

<a id="scene"></a>

## 実写36枚で質問の対象を写真と枠まで照合

**再集計**　[実写36枚で質問の対象をコマと枠まで探せたか](../../reproduce/inventory/scene-v1/README.md)

**順位**　36枚の日本語原文でDINO 0.30とDINOをGemmaで確認した場合を比較。コマ上位3枚の一致は5→12問、枠も要求すると2→3問。　[原文 9〜23行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/scene-v1/README.md?plain=1#L9-L23)

固定36コマからの検索。候補画像の順位と同じ枠の一致を別に評価。AIによる参照を使用。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/scene-v1/scores.tsv](../../reproduce/inventory/scene-v1/scores.tsv)|462|`form method n abstain frame_1 frame_3 box_pool box_selected joint_1 joint_3`|
|[inventory/scene-v1/questions.tsv.gz](../../reproduce/inventory/scene-v1/questions.tsv.gz)|16632|`query kind form method expected rank returned first_three candidates best_iou chosen_iou chosen_id hit_1 hit_3 box_1 box_3`|
|[inventory/scene-v1/by_kind.tsv](../../reproduce/inventory/scene-v1/by_kind.tsv)|1848|`form method kind n frame_1 frame_3 box_pool box_selected joint_1 joint_3`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`scene-L13`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/scene-v1/README.md?plain=1#L13-L32)|1 物体候補から検索まで|18|[主資料 README.md](../../reproduce/inventory/scene-v1/README.md)|
|[`scene-L44`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/scene-v1/README.md?plain=1#L44-L49)|2 文字と物体を分けて点検する|4|[主資料 README.md](../../reproduce/inventory/scene-v1/README.md)|

</details>

**分析の問い**　[Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか](../questions.md#graph-base) ｜ [どの段階でDINOの枠を渡すと関係のある画像が増えるか](../questions.md#graph-full) ｜ [QwenとGemma両方の候補に検出枠も加えると、どんな変化が起きるか](../questions.md#graph-recheck) ｜ [実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [写真を指定せずに日本語で過去の写真を探せるか](../questions.md#image-search) ｜ [連続動画を日本語で探すと、元の場面に戻れるか](../questions.md#frame-search)

<a id="storage"></a>

## 5収録で直接目撃と後続の根拠を同時検索

**再集計**　[収納物を過去の画像から探す追加試験](../../reproduce/inventory/storage-v1/README.md)

**時刻**　頭部と手首を合わせた15問で、最後の直接観測が上位3枚に入ったのはDINO履歴9問、新しい順8問、ハッシュ順10問。　[原文 21〜31行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/storage-v1/README.md?plain=1#L21-L31)

15問。時刻制限、根拠が候補にあるか、順位、必要なコマを揃えたかを比較。仮の参照に基づく。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/storage-v1/scores.tsv](../../reproduce/inventory/storage-v1/scores.tsv)|170|`scope method n eligible candidates abstain direct_eligible direct_candidate all_eligible all_candidates top1 top3 all5 mrr`|
|[inventory/storage-v1/detail.tsv.gz](../../reproduce/inventory/storage-v1/detail.tsv.gz)|2550|`query scope method direct checkpoints eligible candidates direct_eligible direct_candidate all_eligible all_candidates abstain rank top1 top3 rr …`|
|[inventory/storage-v1/window_sizes.tsv](../../reproduce/inventory/storage-v1/window_sizes.tsv)|510|`scope subset method n direct_candidate top1 top3 all5 abstain uniform_1 uniform_3`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`storage-L29`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/storage-v1/README.md?plain=1#L29-L48)|15問で何が返ったか|18|[主資料 README.md](../../reproduce/inventory/storage-v1/README.md)|

</details>

**関連文書**

- [収納5収録・15問で過去の根拠を検索する計画](../../reproduce/inventory/storage-v1/PLAN.md)　`PLAN.md`

**分析の問い**　[箱を閉じて運んだ後、物品の履歴を復元できるか](../questions.md#close)

<a id="paired"></a>

## 静止画40枚で項目順と関係判定器の効果を照合

**再集計**　[同じ候補で関係を判定すると、どこで結果が変わったか](../../reproduce/order/PAIRED.md)

**関係**　開発40枚でDINOを足した8組すべてに1〜9枚の回収増があった。重複を除くと増加があったのは11枚。　[原文 5〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/order/PAIRED.md?plain=1#L5-L9)

44方式・1,760グラフ。同じ候補を使う比較を選び、項目順と判定モデルを分ける。独立60枚の検証結果とは区別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[order/paired/contrasts.tsv](../../reproduce/order/paired/contrasts.tsv)|303|`pair axis pool_a rule_a view_a pool_b rule_b view_b n hit_delta hit_pp hit_lo hit_hi hit_a hit_b hit_kept …`|
|[order/paired/images.tsv.gz](../../reproduce/order/paired/images.tsv.gz)|4320|`pool rule view image group first8 n edges both hit only_forward reverse bidirectional failed_image missing parser_issue_image …`|
|[order/paired/interactions.tsv](../../reproduce/order/paired/interactions.tsv)|154|`pair axis pool_a rule_a view_a pool_b rule_b view_b n hit_delta hit_pp hit_lo hit_hi hit_base_delta hit_changed_delta reverse_delta …`|

<details><summary>報告の表を開く　5表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`paired-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/order/PAIRED.md?plain=1#L11-L21)|どの組み合わせで回収できたか|9|[主資料 PAIRED.md](../../reproduce/order/PAIRED.md)|
|[`paired-L29`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/order/PAIRED.md?plain=1#L29-L38)|DINOで新たに拾えた関係|8|[主資料 PAIRED.md](../../reproduce/order/PAIRED.md)|
|[`paired-4e673641-L29`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/order/README.md?plain=1#L29-L36)|読み方|6|[関連 README.md](../../reproduce/order/README.md)|
|[`paired-4e673641-L60`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/order/README.md?plain=1#L60-L64)|追加注釈を含む72件で比べる|3|[関連 README.md](../../reproduce/order/README.md)|
|[`paired-4e673641-L113`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/order/README.md?plain=1#L113-L118)|公開版からの復元結果|4|[関連 README.md](../../reproduce/order/README.md)|

</details>

**関連文書**

- [同じ物体候補にQwenとGemmaが付ける関係を比較する](../../reproduce/order/PAIR_PLAN.md)　`PAIR_PLAN.md`
- [静止画40枚で関係の向きを検算する](../../reproduce/order/README.md)　`README.md`
- [静止画40枚で項目順を変えて再推論する](../../reproduce/order/REPEAT.md)　`REPEAT.md`

**分析の問い**　[Qwen と Gemma のどちらが説明を書き、どちらが辺を選ぶべきか](../questions.md#relay) ｜ [親子や主語・目的語が逆になる原因は何か](../questions.md#direction) ｜ [箱と中身が両方見つかっても矢印が逆になるか](../questions.md#diagram-arrow)

<a id="unbox-archive"></a>

## 開封の30コマと保存した16条件で検索を検算

**追試**　[開封画像から物品や包みを探す実験を検算する](../../reproduce/NESTED.md)

**追試**　開封画像の16条件、480件のうち正常373件、不正15件、打ち切り17件、上流失敗75件。原資料から全件を検算できる。　[原文 9〜11行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/NESTED.md?plain=1#L9-L11)

認識が作れた割合と、見直すコマが見つかる割合を区別する。元の順位を固定し、同点だけを入れ替えた結果も照合。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[nested_archive.py](../../reproduce/nested_archive.py)|-|`-`|
|[sparse-nested.txt](../../reproduce/sparse-nested.txt)|-|`-`|
|[assets.json](../../reproduce/assets.json)|-|`-`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`unbox-archive-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/NESTED.md?plain=1#L7-L11)|何を分析できるか|3|[主資料 NESTED.md](../../reproduce/NESTED.md)|

</details>

**分析の問い**　[箱を開けている動画を横断し、どの包みだったか探せるか](../questions.md#unbox) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="releases"></a>

## 公開時点ごとの収録内容・出典・制約

**配布**　[evidence-render-rechecks-20261228](../../reproduce/releases/evidence-render-rechecks-20261228.md)

**配布**　合成3Dの配布版では基本144枚の検索と、倉庫・多段収納に加えた54視点での見え方を別々に検算できる。　[原文 1〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/releases/evidence-render-direct-20261226.md?plain=1#L1-L9)

各リリースの説明を確認。ZIPの分割・再収録による重複があるため、配布ファイル数を実験数としない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[assets.json](../../reproduce/assets.json)|-|`-`|

<details><summary>報告の表を開く　5表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`releases-645617f3-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/releases/evidence-checkpoints-20261227.md?plain=1#L7-L15)|016の途中の記録と出力の照合|7|[関連 evidence-checkpoints-20261227.md](../../reproduce/releases/evidence-checkpoints-20261227.md)|
|[`releases-6aea08d0-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/releases/evidence-diagnostics-20261226.md?plain=1#L7-L14)|追加の診断10実行を保存した版|6|[関連 evidence-diagnostics-20261226.md](../../reproduce/releases/evidence-diagnostics-20261226.md)|
|[`releases-4fbe69b9-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/releases/evidence-nested-20261226.md?plain=1#L7-L11)|実験016 開封画像30枚と16条件の認識・検索を追試する|3|[関連 evidence-nested-20261226.md](../../reproduce/releases/evidence-nested-20261226.md)|
|[`releases-c08dd6ec-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/releases/evidence-requery-20261226.md?plain=1#L7-L12)|実験016 箱の再検索と生成設定を変更した反復試験|4|[関連 evidence-requery-20261226.md](../../reproduce/releases/evidence-requery-20261226.md)|
|[`releases-9afe3779-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/releases/evidence-tum-stages-20261227.md?plain=1#L7-L13)|016 机、戸棚、オフィスの6枚で物品の記録と検索を追試する|5|[関連 evidence-tum-stages-20261227.md](../../reproduce/releases/evidence-tum-stages-20261227.md)|

</details>

**関連文書**

- [evidence-box-history-20261227](../../reproduce/releases/evidence-box-history-20261227.md)　`evidence-box-history-20261227.md`
- [evidence-brief-20261222](../../reproduce/releases/evidence-brief-20261222.md)　`evidence-brief-20261222.md`
- [evidence-checkpoints-20261227](../../reproduce/releases/evidence-checkpoints-20261227.md)　`evidence-checkpoints-20261227.md`
- [evidence-cpu-20261221](../../reproduce/releases/evidence-cpu-20261221.md)　`evidence-cpu-20261221.md`
- [evidence-deadline-first-20261227](../../reproduce/releases/evidence-deadline-first-20261227.md)　`evidence-deadline-first-20261227.md`
- [evidence-deadlines-20261227](../../reproduce/releases/evidence-deadlines-20261227.md)　`evidence-deadlines-20261227.md`
- [evidence-detector-20261222](../../reproduce/releases/evidence-detector-20261222.md)　`evidence-detector-20261222.md`
- [evidence-diagnostics-20261226](../../reproduce/releases/evidence-diagnostics-20261226.md)　`evidence-diagnostics-20261226.md`
- [evidence-diagram-trials-20261228](../../reproduce/releases/evidence-diagram-trials-20261228.md)　`evidence-diagram-trials-20261228.md`
- [evidence-field-order-20261226](../../reproduce/releases/evidence-field-order-20261226.md)　`evidence-field-order-20261226.md`
- [evidence-finder-20261222](../../reproduce/releases/evidence-finder-20261222.md)　`evidence-finder-20261222.md`
- [evidence-fixed-20261221](../../reproduce/releases/evidence-fixed-20261221.md)　`evidence-fixed-20261221.md`
- [evidence-g11-20-20261222](../../reproduce/releases/evidence-g11-20-20261222.md)　`evidence-g11-20-20261222.md`
- [evidence-g11-30-20261222](../../reproduce/releases/evidence-g11-30-20261222.md)　`evidence-g11-30-20261222.md`
- [evidence-g12-20-20261224](../../reproduce/releases/evidence-g12-20-20261224.md)　`evidence-g12-20-20261224.md`
- [evidence-g12-30-20261225](../../reproduce/releases/evidence-g12-30-20261225.md)　`evidence-g12-30-20261225.md`
- [evidence-inventory-20261222](../../reproduce/releases/evidence-inventory-20261222.md)　`evidence-inventory-20261222.md`
- [evidence-k2-detection-20261227](../../reproduce/releases/evidence-k2-detection-20261227.md)　`evidence-k2-detection-20261227.md`
- [evidence-linked-20261222](../../reproduce/releases/evidence-linked-20261222.md)　`evidence-linked-20261222.md`
- [evidence-location-20261222](../../reproduce/releases/evidence-location-20261222.md)　`evidence-location-20261222.md`
- [evidence-nested-20261226](../../reproduce/releases/evidence-nested-20261226.md)　`evidence-nested-20261226.md`
- [evidence-order-20261222](../../reproduce/releases/evidence-order-20261222.md)　`evidence-order-20261222.md`
- [evidence-p7-20261222](../../reproduce/releases/evidence-p7-20261222.md)　`evidence-p7-20261222.md`
- [evidence-panel-20261222](../../reproduce/releases/evidence-panel-20261222.md)　`evidence-panel-20261222.md`
- [evidence-penalty-20261223](../../reproduce/releases/evidence-penalty-20261223.md)　`evidence-penalty-20261223.md`
- [evidence-perception-20261226](../../reproduce/releases/evidence-perception-20261226.md)　`evidence-perception-20261226.md`
- [evidence-pilots-20261227](../../reproduce/releases/evidence-pilots-20261227.md)　`evidence-pilots-20261227.md`
- [evidence-pool-20261222](../../reproduce/releases/evidence-pool-20261222.md)　`evidence-pool-20261222.md`
- [evidence-recognition-20261226](../../reproduce/releases/evidence-recognition-20261226.md)　`evidence-recognition-20261226.md`
- [evidence-refined-stills-20261227](../../reproduce/releases/evidence-refined-stills-20261227.md)　`evidence-refined-stills-20261227.md`
- [evidence-render-direct-20261226](../../reproduce/releases/evidence-render-direct-20261226.md)　`evidence-render-direct-20261226.md`
- [evidence-requery-20261226](../../reproduce/releases/evidence-requery-20261226.md)　`evidence-requery-20261226.md`
- [evidence-round-20261222](../../reproduce/releases/evidence-round-20261222.md)　`evidence-round-20261222.md`
- [evidence-stills-20261227](../../reproduce/releases/evidence-stills-20261227.md)　`evidence-stills-20261227.md`
- [evidence-tum-stages-20261227](../../reproduce/releases/evidence-tum-stages-20261227.md)　`evidence-tum-stages-20261227.md`

**分析の問い**　[GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="stage-check"></a>

## 入れ子と室内で列挙・確認・関係の処理を再現する

**追試**　[合成の入れ子収納と室内画像で段階別の処理を追試する](../../reproduce/STAGES.md)

**追試**　合成6枚の150行・内部4,791タスクと、室内6枚の対照24行の追試が可能。保存された応答と再計算した結果を照合する。　[原文 3〜10行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/STAGES.md?plain=1#L3-L10)

合成6枚と室内6枚の処理を再集計し、室内の4対照、段階認識、検索結果を照合。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[stage_replay.py](../../reproduce/stage_replay.py)|-|`-`|
|[sparse-stage.txt](../../reproduce/sparse-stage.txt)|-|`-`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`stage-check-L5`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/STAGES.md?plain=1#L5-L8)|合成の入れ子収納と室内画像で段階別の処理を追試する|2|[主資料 STAGES.md](../../reproduce/STAGES.md)|

</details>

**分析の問い**　[多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [全景、切り出し、描画枠、数値座標のどれを渡すか](../questions.md#input) ｜ [机や戸棚の同じ候補に対して、文字・E5・SigLIP・統合で何が変わるか](../questions.md#tum) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="aux-raw"></a>

## 正解枠・候補順・回答上限・時刻引用の原記録

**追試**　[標準の runs ディレクトリ外にある診断を追試する](../../reproduce/EXTRA_RUNS.md)

**追試**　診断10実行の1,538試行は正常終了1,496件、打ち切り27件、形式不正15件。同じ入力をまとめると337種類。　[原文 5〜6行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/EXTRA_RUNS.md?plain=1#L5-L6)

各報告が使った入力と終了理由を確認。同じ開発40枚の条件差と、別画像を使う診断を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/auxiliary/conditions.tsv](../../reproduce/inventory/auxiliary/conditions.tsv)|63|`package run model stage condition tasks images ok invalid truncated duration_s`|
|[inventory/auxiliary/attempts.tsv.gz](../../reproduce/inventory/auxiliary/attempts.tsv.gz)|1538|`package run model stage condition unit task_id outcome duration_s completion_tokens finish_reason event attempt_id request_sha256 image_sha256 response_sha256 …`|
|[inventory/auxiliary/images.tsv](../../reproduce/inventory/auxiliary/images.tsv)|337|`image_sha256 package path`|
|[extra_runs.py](../../reproduce/extra_runs.py)|-|`-`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`aux-raw-L10`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/EXTRA_RUNS.md?plain=1#L10-L17)|何を調べるかで選ぶ|6|[主資料 EXTRA_RUNS.md](../../reproduce/EXTRA_RUNS.md)|

</details>

**分析の問い**　[親子や主語・目的語が逆になる原因は何か](../questions.md#direction) ｜ [実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps) ｜ [最初から現在まで問いと評価方法はどう変わったか](../questions.md#history) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay) ｜ [同じ写真や切り出しを別の実験で何度使っているか](../questions.md#reuse)

<a id="checkpoints"></a>

## 終了した処理と画像ごとの未出力を分ける

**追試**　[016の途中で保存した結果と未出力を区別する](../../reproduce/inventory/checkpoints/README.md)

**追試**　8実行の出力予定5,176件のうち書き出しは1,284件、未出力は3,892件。正常1,257件には記述だけの出力も含む。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/checkpoints/README.md?plain=1#L5-L5)

同じ登録の以前の時点は加算しない。台本の検索とモデルの認識を区別し、未出力の枠を失敗率の分母に入れない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/checkpoints/runs.tsv](../../reproduce/inventory/checkpoints/runs.tsv)|8|`run package source input_images tasks finished planned_records exported pending ok truncated invalid incomplete utc manifest_sha256 summary_sha256`|
|[inventory/checkpoints/images.tsv.gz](../../reproduce/inventory/checkpoints/images.tsv.gz)|5176|`run condition image image_sha256 task status nodes edges text_chars output_path`|
|[inventory/checkpoints/tasks.tsv.gz](../../reproduce/inventory/checkpoints/tasks.tsv.gz)|2896|`run task stage unit condition state attempt parents request input_path output_path output_sha256 extras`|
|[checkpoints.py](../../reproduce/checkpoints.py)|-|`-`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`checkpoints-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/checkpoints/README.md?plain=1#L7-L15)|016の途中で保存した結果と未出力を区別する|7|[主資料 README.md](../../reproduce/inventory/checkpoints/README.md)|

</details>

**分析の問い**　[Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [連続撮影で一度でも物品を拾えた割合はどう変わるか](../questions.md#series-recall) ｜ [どのコマを保存し、どの順に検索するか](../questions.md#sampling) ｜ [まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps) ｜ [最初から現在まで問いと評価方法はどう変わったか](../questions.md#history) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="tum-search"></a>

## 同じ机や戸棚で日本語の質問に対する順位と枠を比較する

**再集計**　[机や戸棚に写った物を60問で探す](../../reproduce/inventory/tum-stages/README.md)

**候補の重なり**　「机3」で採用した539枠中491枠は異なる名前の枠と IoU 0.85 以上で重なった。ほぼ同じ位置の monitor と notebook の例を原画で確認できる。　[原文 25〜32行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/README.md?plain=1#L25-L32)

認識32方式ごとに同じ60問をI2・I4の各4通りで照合。集計単位は6収録の各1枚。文字一致と検索候補の有無、正しい位置の確認を区別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/tum-stages/methods.tsv](../../reproduce/inventory/tum-stages/methods.tsv)|256|`source condition level ranker frames ok with_objects with_candidates objects candidates questions returned lexical_return ranked_without_lexical ties with_parent …`|
|[inventory/tum-stages/pairs.tsv](../../reproduce/inventory/tum-stages/pairs.tsv)|96|`left right level ranker questions both_return left_only right_only neither`|
|[inventory/tum-stages/by-question.tsv.gz](../../reproduce/inventory/tum-stages/by-question.tsv.gz)|15360|`source condition clip question text target frame seen_ms query_ms observation objects edges pool level intent native_state …`|
|[inventory/tum-stages/runtime.tsv](../../reproduce/inventory/tum-stages/runtime.tsv)|6|`model phase started ended elapsed_s gap_before_s init_s first_end_s attempts attempt_s gpu_samples gpu_mean_pct gpu_zero max_mib max_c loader`|
|[inventory/tum-stages/processing.tsv](../../reproduce/inventory/tum-stages/processing.tsv)|28|`model phase stage count ok truncated invalid incomplete upstream_failed total_s first_s median_s max_s`|
|[inventory/tum-stages/detector-overlap.tsv](../../reproduce/inventory/tum-stages/detector-overlap.tsv)|41|`input_sha256 image q_task g_task q_raw g_raw same_raw q_s g_s`|
|[inventory/tum-stages/frames.tsv](../../reproduce/inventory/tum-stages/frames.tsv)|120|`condition image level observation_line status nodes edges excluded labels children multiple_parents overlap50 overlap85 different85 pairs85`|
|[inventory/tum-stages/neighbors.tsv.gz](../../reproduce/inventory/tum-stages/neighbors.tsv.gz)|2891|`condition image level observation_line node name neighbor other iou same_label any85 other_label85 box other_box`|
|[inventory/tum-stages/reviews.tsv](../../reproduce/inventory/tum-stages/reviews.tsv)|24|`condition image level observation_line previous current both_ok groups empty_replies before after edges_before edges_after`|
|[inventory/tum-stages/review-responses.tsv](../../reproduce/inventory/tum-stages/review-responses.tsv)|64|`run condition image group stage_status final_status review raw_nodes raw_edges empty kept_edges excluded_edges stop tokens attempt task_line …`|
|[inventory/tum-stages/view.html](../../reproduce/inventory/tum-stages/view.html)|-|`-`|

<details><summary>報告の表を開く　4表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`tum-search-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/README.md?plain=1#L9-L15)|知りたいことから表を選ぶ|5|[主資料 README.md](../../reproduce/inventory/tum-stages/README.md)|
|[`tum-search-L29`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/README.md?plain=1#L29-L34)|2 同じ場所で別の名前の枠を数える|4|[主資料 README.md](../../reproduce/inventory/tum-stages/README.md)|
|[`tum-search-L50`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/README.md?plain=1#L50-L62)|順位を付けた条件|11|[主資料 README.md](../../reproduce/inventory/tum-stages/README.md)|
|[`tum-search-L72`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/README.md?plain=1#L72-L75)|実行時間と入力の再利用|2|[主資料 README.md](../../reproduce/inventory/tum-stages/README.md)|

</details>

**分析の問い**　[箱に多数の物が重なっていても、何個どこにあるか](../questions.md#crowded) ｜ [部屋のどこに何があり、移動したか](../questions.md#room) ｜ [雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [余計な物体や誤った関係をどこまで測れるか](../questions.md#negatives) ｜ [物の位置は合うのに名前で見つからないのはなぜか](../questions.md#detect-name) ｜ [検出枠が増えたとき、別名の枠はどの程度重なるか](../questions.md#alias-box) ｜ [机や戸棚の代表画像では出た物体が、同じ映像の別の時点でも記録されるか](../questions.md#tum-q-new) ｜ [実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [写真を指定せずに日本語で過去の写真を探せるか](../questions.md#image-search) ｜ [机や戸棚の同じ候補に対して、文字・E5・SigLIP・統合で何が変わるか](../questions.md#tum) ｜ [実写の候補をE5・SigLIP・文字検索で並べると何が変わるか](../questions.md#ego-rank) ｜ [最後に見た時刻と、その時の位置を同時に当てられるか](../questions.md#last-seen) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history) ｜ [両方に残るコマ同士でも順位は変わるか](../questions.md#cut-shared) ｜ [どのコマを保存し、どの順に検索するか](../questions.md#sampling) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="photo-search"></a>

## 静止画38枚で検出枠と日本語の検索順位を照合する

**再集計**　[静止画で拾った物は日本語の検索で何位に出るか](../../reproduce/inventory/public-stills/README.md)

**同点と順位**　全景に分割を加えると位置と名前の一致は66枠から79枠、1位一致は42問中21問から16問。外れた6問でも元の枠は先頭と同点で残った。　[原文 30〜40行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/README.md?plain=1#L30-L40)

写真を1枚ずつ指定。正例42問、不在12問、未判定326問。正例枠に重なった順位と、場所の確定を分け、同点順を変えた事後分析を区別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/public-stills/view.html](../../reproduce/inventory/public-stills/view.html)|-|`-`|
|[inventory/public-stills/photos.json](../../reproduce/inventory/public-stills/photos.json)|-|`-`|
|[inventory/public-stills/stages.tsv](../../reproduce/inventory/public-stills/stages.tsv)|13|`condition positive failed no_nodes no_return no_overlap later top3_only top1 any_hit different_name matched_without_named named_without_match`|
|[inventory/public-stills/paths.tsv](../../reproduce/inventory/public-stills/paths.tsv)|546|`condition photo question label query outcome boxes position named returned first state event unit label_raw detection_name …`|
|[inventory/public-stills/detectors/methods.tsv](../../reproduce/inventory/public-stills/detectors/methods.tsv)|11|`condition photos ok events edges conflicting boxes position named level asked returned parent positive pos_return top1 …`|
|[inventory/public-stills/detectors/pairs.tsv](../../reproduce/inventory/public-stills/detectors/pairs.tsv)|330|`left right metric n both left_only right_only neither delta`|
|[inventory/public-stills/detectors/queries.tsv.gz](../../reproduce/inventory/public-stills/detectors/queries.tsv.gz)|4180|`condition photo status question label query case level state returned count has_parent hit1 hit3 hit_any top_entity …`|
|[inventory/public-stills/detectors/ranks.tsv](../../reproduce/inventory/public-stills/detectors/ranks.tsv)|462|`condition photo status question label query candidates first earliest latest first_tie hits_in_tie`|
|[inventory/public-stills/detectors/ties.tsv](../../reproduce/inventory/public-stills/detectors/ties.tsv)|11|`condition positive tied ambiguous_match at1_first at1_earliest at1_latest at3_first at3_earliest at3_latest`|
|[inventory/public-stills/detectors/order.tsv](../../reproduce/inventory/public-stills/detectors/order.tsv)|11|`condition positive original1 numeric1 numeric1_gain numeric1_loss confidence1 confidence1_gain confidence1_loss original3 numeric3 numeric3_gain numeric3_loss confidence3 confidence3_gain confidence3_loss`|
|[inventory/public-stills/detectors/orders.tsv.gz](../../reproduce/inventory/public-stills/detectors/orders.tsv.gz)|462|`condition photo question query candidates first_tie original original_order numeric numeric_order confidence confidence_order`|
|[inventory/public-stills/detectors/changes.tsv](../../reproduce/inventory/public-stills/detectors/changes.tsv)|420|`left right photo question query left_hit right_hit top1_delta left_candidates right_candidates left_id left_top_in_right matching_id right_first_tie right_numeric_hit right_confidence_hit`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`photo-search-L17`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/README.md?plain=1#L17-L26)|知りたいことから表を選ぶ|8|[主資料 README.md](../../reproduce/inventory/public-stills/README.md)|
|[`photo-search-L32`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/README.md?plain=1#L32-L38)|位置と検索順位が別の方向に動いた例|5|[主資料 README.md](../../reproduce/inventory/public-stills/README.md)|

</details>

**分析の問い**　[棚の何段目にどの瓶や容器があるか](../questions.md#shelf) ｜ [箱に多数の物が重なっていても、何個どこにあるか](../questions.md#crowded) ｜ [雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [本棚で書名、巻号、右隣の本まで探せるか](../questions.md#books) ｜ [静止画1枚から作ったシーングラフを何で比較するか](../questions.md#still) ｜ [Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [同じ写真で説明文と直接生成のどちらから探せるか](../questions.md#direct-photo) ｜ [余計な物体や誤った関係をどこまで測れるか](../questions.md#negatives) ｜ [DINO に何語ずつ、どの名前で聞くか](../questions.md#dino-words) ｜ [小物や隠れた物に拡大やタイル分割は効くか](../questions.md#tiles) ｜ [物の位置は合うのに名前で見つからないのはなぜか](../questions.md#detect-name) ｜ [名前を出せない物と、位置を見落とした物を分けられるか](../questions.md#fixed-words) ｜ [候補を複数提示すると正解が増えるか、誤案内が増えるか](../questions.md#guide) ｜ [DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか](../questions.md#refine-photo) ｜ [1枚の写真で検出を増やすと「どこ」の1位は増えるか](../questions.md#rank-photo) ｜ [正例の枠が残っているのに「本」が26位になった理由は何か](../questions.md#tie-order) ｜ [写真を指定せずに日本語で過去の写真を探せるか](../questions.md#image-search) ｜ [見えていない物や存在しない物への誤案内を防げるか](../questions.md#absent) ｜ [文と画像で先頭が替わるとき、首位の同点はどの程度あるか](../questions.md#cut-ties) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay)

<a id="photo-words"></a>

## DINOが名前を出せる範囲と、小物の検出・質問別の成績

**再集計**　[DINOで位置を拾えない理由と名前が合わない理由](../../reproduce/inventory/public-stills/DETECTION.md)

**語彙の範囲**　50語で名前が合うのは626枠のうち12分類268枠。語彙内で画面の1%未満の114枠では、分割の追加で位置と名前が一致した数は19から28になった。　[原文 7〜25行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/DETECTION.md?plain=1#L7-L25)

全景、分割、単語別で共通の50語。個別626枠を語彙・面積で分け、分類別と写真別でも比較。検出と検索の辞書は異なる。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/public-stills/units.tsv](../../reproduce/inventory/public-stills/units.tsv)|626|`photo unit name available words queried area size`|
|[inventory/public-stills/strata.tsv](../../reproduce/inventory/public-stills/strata.tsv)|130|`condition group photos classes positive_boxes position position_gain position_loss position_per_photo position_per_class named named_gain named_loss named_per_photo named_per_class`|
|[inventory/public-stills/by-class.tsv](../../reproduce/inventory/public-stills/by-class.tsv)|819|`condition group photos classes positive_boxes position position_gain position_loss position_per_photo position_per_class named named_gain named_loss named_per_photo named_per_class`|
|[inventory/public-stills/by-target.tsv](../../reproduce/inventory/public-stills/by-target.tsv)|150|`condition label query photos positive positive_return top1 top3 any_hit absent absent_return unchecked unchecked_return`|
|[inventory/public-stills/annotations.json](../../reproduce/inventory/public-stills/annotations.json)|-|`-`|
|[inventory/public-stills/detectors/photos.tsv](../../reproduce/inventory/public-stills/detectors/photos.tsv)|418|`condition photo status events nodes edges conflicting label_count index boxes position named`|
|[inventory/public-stills/detectors/boxes.tsv.gz](../../reproduce/inventory/public-stills/detectors/boxes.tsv.gz)|6886|`condition unit name photo position named position_event named_event`|
|[inventory/public-stills/detectors/predictions.jsonl.gz](../../reproduce/inventory/public-stills/detectors/predictions.jsonl.gz)|418|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/public-stills/detectors/calls.tsv.gz](../../reproduce/inventory/public-stills/detectors/calls.tsv.gz)|3040|`run image source task region query attempt request image_sha256 array_sha256 seconds`|
|[inventory/public-stills/detectors/repeated.tsv](../../reproduce/inventory/public-stills/detectors/repeated.tsv)|190|`image request initial tile same_arrays initial_s tile_s`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`photo-words-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/DETECTION.md?plain=1#L11-L16)|語彙に入っているか|4|[主資料 DETECTION.md](../../reproduce/inventory/public-stills/DETECTION.md)|
|[`photo-words-L22`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/DETECTION.md?plain=1#L22-L26)|検出と大きさを比べる|3|[主資料 DETECTION.md](../../reproduce/inventory/public-stills/DETECTION.md)|

</details>

**分析の問い**　[棚の何段目にどの瓶や容器があるか](../questions.md#shelf) ｜ [箱に多数の物が重なっていても、何個どこにあるか](../questions.md#crowded) ｜ [雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [本棚で書名、巻号、右隣の本まで探せるか](../questions.md#books) ｜ [静止画1枚から作ったシーングラフを何で比較するか](../questions.md#still) ｜ [Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [余計な物体や誤った関係をどこまで測れるか](../questions.md#negatives) ｜ [DINO に何語ずつ、どの名前で聞くか](../questions.md#dino-words) ｜ [小物や隠れた物に拡大やタイル分割は効くか](../questions.md#tiles) ｜ [物の位置は合うのに名前で見つからないのはなぜか](../questions.md#detect-name) ｜ [名前を出せない物と、位置を見落とした物を分けられるか](../questions.md#fixed-words) ｜ [候補を複数提示すると正解が増えるか、誤案内が増えるか](../questions.md#guide) ｜ [1枚の写真で検出を増やすと「どこ」の1位は増えるか](../questions.md#rank-photo) ｜ [正例の枠が残っているのに「本」が26位になった理由は何か](../questions.md#tie-order) ｜ [写真を指定せずに日本語で過去の写真を探せるか](../questions.md#image-search) ｜ [見えていない物や存在しない物への誤案内を防げるか](../questions.md#absent) ｜ [何を総当たりしていて、独立の試行はいくつか](../questions.md#grid) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost)

<a id="photo-direct"></a>

## 公開静止画の記述・直接生成と過去の10枚の重複

**監査**　[Qwen と Gemma を同じ38枚に使うと何が残るか](../../reproduce/inventory/public-stills/direct/README.md)

**出力の中身**　Qwen の直接生成は38枚で正常終了し、物体が入ったグラフは0枚。説明文では13枚で完了し、25枚は出力上限に達した。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/direct/README.md?plain=1#L5-L5)

38枚×記述と直接生成の4条件を照合。以前の10枚分の直接生成は再掲。生成の成功、非空、検索の成功を区別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/public-stills/direct/methods.tsv](../../reproduce/inventory/public-stills/direct/methods.tsv)|4|`condition photos ok events edges conflicting boxes position named level asked returned parent positive pos_return top1 …`|
|[inventory/public-stills/direct/snapshot.tsv](../../reproduce/inventory/public-stills/direct/snapshot.tsv)|16|`condition exported existing additional ok objects relations descriptions empty truncated invalid upstream`|
|[inventory/public-stills/direct/versions.tsv](../../reproduce/inventory/public-stills/direct/versions.tsv)|384|`condition task photo phase outcome selected nodes edges characters record_sha256`|
|[inventory/public-stills/direct/resources.tsv](../../reproduce/inventory/public-stills/direct/resources.tsv)|2|`stage start end wall_s replies attempt_s truncated_s server ready_s ready_pct samples mean_gpu_pct peak_mib peak_c`|
|[inventory/public-stills/direct/photos.tsv](../../reproduce/inventory/public-stills/direct/photos.tsv)|152|`condition photo status events nodes edges conflicting label_count index boxes position named`|
|[inventory/public-stills/direct/predictions.jsonl.gz](../../reproduce/inventory/public-stills/direct/predictions.jsonl.gz)|152|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/public-stills/direct/queries.tsv.gz](../../reproduce/inventory/public-stills/direct/queries.tsv.gz)|1520|`condition photo status question label query case level state returned count has_parent hit1 hit3 hit_any top_entity …`|
|[inventory/public-stills/direct/boxes.tsv.gz](../../reproduce/inventory/public-stills/direct/boxes.tsv.gz)|1252|`condition unit name photo position named position_event named_event`|
|[inventory/public-stills/direct/pairs.tsv](../../reproduce/inventory/public-stills/direct/pairs.tsv)|6|`left right metric n both left_only right_only neither delta`|
|[inventory/public-stills/direct/against-dino.tsv](../../reproduce/inventory/public-stills/direct/against-dino.tsv)|132|`left right metric n both left_only right_only neither delta`|
|[inventory/public-stills/direct/ranks.tsv](../../reproduce/inventory/public-stills/direct/ranks.tsv)|84|`condition photo status question label query candidates first earliest latest first_tie hits_in_tie`|
|[inventory/public-stills/direct/ties.tsv](../../reproduce/inventory/public-stills/direct/ties.tsv)|2|`condition positive tied ambiguous_match at1_first at1_earliest at1_latest at3_first at3_earliest at3_latest`|
|[inventory/recognition/public-base/summary.tsv](../../reproduce/inventory/recognition/public-base/summary.tsv)|4|`run condition planned pending upstream reused no_candidates transport replies ok truncated invalid graph_replies empty nodes edges …`|
|[inventory/recognition/public-base/servers.tsv](../../reproduce/inventory/recognition/public-base/servers.tsv)|4|`run server ready_s`|
|[inventory/recognition/public-base/tasks.tsv](../../reproduce/inventory/recognition/public-base/tasks.tsv)|152|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/recognition/public-base/responses.jsonl.gz](../../reproduce/inventory/recognition/public-base/responses.jsonl.gz)|152|`attempt payload raw request run task`|
|[inventory/recognition/estimates/public-v1/base.tsv](../../reproduce/inventory/recognition/estimates/public-v1/base.tsv)|114|`id condition outcome nodes sha256`|
|[inventory/recognition/estimates/public-v1/prior.tsv](../../reproduce/inventory/recognition/estimates/public-v1/prior.tsv)|80|`task state`|
|[inventory/recognition/estimates/public-v1/calls.tsv](../../reproduce/inventory/recognition/estimates/public-v1/calls.tsv)|224|`task model branch seconds`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`photo-direct-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/direct/README.md?plain=1#L9-L14)|認識の結果と検索|4|[主資料 README.md](../../reproduce/inventory/public-stills/direct/README.md)|

</details>

**分析の問い**　[静止画1枚から作ったシーングラフを何で比較するか](../questions.md#still) ｜ [Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [同じ写真で説明文と直接生成のどちらから探せるか](../questions.md#direct-photo) ｜ [Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか](../questions.md#graph-base) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition) ｜ [実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか](../questions.md#refine-photo) ｜ [1枚の写真で検出を増やすと「どこ」の1位は増えるか](../questions.md#rank-photo) ｜ [合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか](../questions.md#trial-q) ｜ [説明文に物品名が含まれることと、特定の場所を指せることはどの程度違うか](../questions.md#trial-words) ｜ [QwenとGemmaのモデル起動待ちは、長い実験のどれくらいを占めるか](../questions.md#server-load) ｜ [GPUは推論中にどれくらい使われ、どこに観測の空白があるか](../questions.md#gpu-use) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay) ｜ [同じ写真や切り出しを別の実験で何度使っているか](../questions.md#reuse)

<a id="diagram-links"></a>

## 合成図の物品と親の位置、名前、関係の向きを照合する

**再集計**　[棚・箱・机など8場面で、物品の位置から収納先までを照合する](../../reproduce/inventory/diagrams/README.md)

**物品と収納先**　延べ2716件で位置228件、名前88件。両枠候補63件のうち物品から親への関係は0件、逆向き35件。　[原文 11〜12行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/README.md?plain=1#L11-L12)

日本語の文字付き合成図8枚で194物品の台本正解を照合。候補枠が出ない、候補はあるが逆向き、経路が途切れるケースを分ける。実写とは別。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/diagrams/methods.tsv](../../reproduce/inventory/diagrams/methods.tsv)|16|`condition images ok truncated invalid upstream with_objects with_links nodes edges events conflicts items two_possible position named …`|
|[inventory/diagrams/scenes.tsv](../../reproduce/inventory/diagrams/scenes.tsv)|128|`condition scene setting frame outcome nodes edges characters events conflicts items two_possible position named position_name_or_text child_candidate …`|
|[inventory/diagrams/items.tsv.gz](../../reproduce/inventory/diagrams/items.tsv.gz)|2716|`condition scene frame unit entity name parent parent_name predicate steps position named position_name_or_text child_candidate parent_candidate raw_pair …`|
|[inventory/diagrams/sensitivity.tsv](../../reproduce/inventory/diagrams/sensitivity.tsv)|42|`condition threshold items pair forward reverse`|
|[inventory/diagrams/changes.tsv](../../reproduce/inventory/diagrams/changes.tsv)|1456|`left right metric items both gain loss neither delta scenes scene_gain scene_loss`|
|[inventory/diagrams/view.html](../../reproduce/inventory/diagrams/view.html)|-|`-`|
|[inventory/diagrams/predictions.jsonl.gz](../../reproduce/inventory/diagrams/predictions.jsonl.gz)|128|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/diagrams/targets.json](../../reproduce/inventory/diagrams/targets.json)|-|`-`|
|[inventory/recognition/synthetic-pilot-v1-verify/summary.tsv](../../reproduce/inventory/recognition/synthetic-pilot-v1-verify/summary.tsv)|8|`run condition planned pending upstream reused no_candidates transport replies ok truncated invalid graph_replies empty nodes edges …`|
|[inventory/recognition/synthetic-pilot-v1-verify/servers.tsv](../../reproduce/inventory/recognition/synthetic-pilot-v1-verify/servers.tsv)|2|`run server ready_s`|
|[inventory/recognition/synthetic-pilot-v1-verify/tasks.tsv](../../reproduce/inventory/recognition/synthetic-pilot-v1-verify/tasks.tsv)|64|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/recognition/synthetic-pilot-v1-verify/responses.jsonl.gz](../../reproduce/inventory/recognition/synthetic-pilot-v1-verify/responses.jsonl.gz)|42|`attempt payload raw request run task`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`diagram-links-L14`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/README.md?plain=1#L14-L29)|何を数えたか|14|[主資料 README.md](../../reproduce/inventory/diagrams/README.md)|
|[`diagram-links-L33`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/README.md?plain=1#L33-L42)|何を数えたか|8|[主資料 README.md](../../reproduce/inventory/diagrams/README.md)|
|[`diagram-links-L52`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/README.md?plain=1#L52-L61)|位置・名前・方向を分ける|8|[主資料 README.md](../../reproduce/inventory/diagrams/README.md)|

</details>

**分析の問い**　[棚の何段目にどの瓶や容器があるか](../questions.md#shelf) ｜ [箱に多数の物が重なっていても、何個どこにあるか](../questions.md#crowded) ｜ [部屋のどこに何があり、移動したか](../questions.md#room) ｜ [雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [本棚で書名、巻号、右隣の本まで探せるか](../questions.md#books) ｜ [倉庫のコンテナと中身をどこまで記録できるか](../questions.md#warehouse) ｜ [どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [静止画1枚から作ったシーングラフを何で比較するか](../questions.md#still) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models) ｜ [親子や主語・目的語が逆になる原因は何か](../questions.md#direction) ｜ [8場面の合成図で物品の位置・名前・収納先のどこまで合うか](../questions.md#diagram-items) ｜ [箱と中身が両方見つかっても矢印が逆になるか](../questions.md#diagram-arrow) ｜ [Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか](../questions.md#graph-base) ｜ [どの段階でDINOの枠を渡すと関係のある画像が増えるか](../questions.md#graph-full) ｜ [同じ検出枠をQwenとGemmaに渡すと、片方だけが関係を出すのは何枚か](../questions.md#graph-shared) ｜ [QwenとGemma両方の候補に検出枠も加えると、どんな変化が起きるか](../questions.md#graph-recheck) ｜ [全景、切り出し、描画枠、数値座標のどれを渡すか](../questions.md#input) ｜ [物品と箱の枠が全部そろっても一覧が間違うのはなぜか](../questions.md#inventory-edge) ｜ [検出枠の位置だけで推定した親は何問の検索に現れるか](../questions.md#dino-parent) ｜ [合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか](../questions.md#trial-q) ｜ [DINOとQwenは合成図で同じ物品を見つけているか](../questions.md#trial-pair) ｜ [同じ288枚でGemmaとQwenのどちらがどの場面の物品を拾えたか](../questions.md#trial-g) ｜ [3,308本の関係を出しても、なぜ正しい親子関係が残らなかったのか](../questions.md#trial-edges) ｜ [連続撮影で一度でも物品を拾えた割合はどう変わるか](../questions.md#series-recall) ｜ [位置は合うのに消しゴムやケーブルを名前で探せないのはなぜか](../questions.md#series-label) ｜ [物品と収納先の両方を検出しても関係を誤る原因は何か](../questions.md#series-parent)

<a id="ego-search"></a>

## 実写8収録で場所を尋ねたときの候補と順位を照合する

**再集計**　[室内と手元の実写8枚で、物体名と画像の検索結果を比べる](../../reproduce/inventory/ego-search/README.md)

**候補と規則上の判定**　12方式の延べ960問で候補を返したのは93問、規則上の confirmed は14問。48問は候補があっても unknown。　[原文 9〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/ego-search/README.md?plain=1#L9-L9)

EgoViz 8収録の各1枚、10種の問い。文字と埋め込みで返却候補と先頭の違いを確認。正解台帳はなく、候補の数や経路の長さを正答率に使わない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/ego-search/methods.tsv](../../reproduce/inventory/ego-search/methods.tsv)|128|`source condition level ranker frames ok with_objects with_candidates objects candidates questions returned lexical_return ranked_without_lexical ties with_parent …`|
|[inventory/ego-search/by-question.tsv.gz](../../reproduce/inventory/ego-search/by-question.tsv.gz)|10240|`source condition clip question text target frame seen_ms query_ms observation objects edges pool level intent native_state …`|
|[inventory/ego-search/lexical.tsv.gz](../../reproduce/inventory/ego-search/lexical.tsv.gz)|4000|`condition clip question text level intent observation frame seen_ms query_ms state native_state returned candidates first label …`|
|[inventory/ego-search/pairs.tsv](../../reproduce/inventory/ego-search/pairs.tsv)|960|`left right level ranker questions both left_only right_only neither first_label_changed`|
|[inventory/ego-search/overlap.tsv](../../reproduce/inventory/ego-search/overlap.tsv)|320|`condition question level matching_orders e5_max_diff e5_values siglip_max_diff siglip_values`|
|[inventory/recognition/ego-pilot-v1-verify/summary.tsv](../../reproduce/inventory/recognition/ego-pilot-v1-verify/summary.tsv)|8|`run condition planned pending upstream reused no_candidates transport replies ok truncated invalid graph_replies empty nodes edges …`|
|[inventory/recognition/ego-pilot-v1-verify/servers.tsv](../../reproduce/inventory/recognition/ego-pilot-v1-verify/servers.tsv)|2|`run server ready_s`|
|[inventory/recognition/ego-pilot-v1-verify/tasks.tsv](../../reproduce/inventory/recognition/ego-pilot-v1-verify/tasks.tsv)|64|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/recognition/ego-pilot-v1-verify/responses.jsonl.gz](../../reproduce/inventory/recognition/ego-pilot-v1-verify/responses.jsonl.gz)|34|`attempt payload raw request run task`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`ego-search-L18`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/ego-search/README.md?plain=1#L18-L31)|認識方式を替える|12|[主資料 README.md](../../reproduce/inventory/ego-search/README.md)|
|[`ego-search-L37`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/ego-search/README.md?plain=1#L37-L42)|検索方式を替える|4|[主資料 README.md](../../reproduce/inventory/ego-search/README.md)|

</details>

**分析の問い**　[部屋のどこに何があり、移動したか](../questions.md#room) ｜ [雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [静止画1枚から作ったシーングラフを何で比較するか](../questions.md#still) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models) ｜ [候補を複数提示すると正解が増えるか、誤案内が増えるか](../questions.md#guide) ｜ [写真を指定せずに日本語で過去の写真を探せるか](../questions.md#image-search) ｜ [連続動画を日本語で探すと、元の場面に戻れるか](../questions.md#frame-search) ｜ [机や戸棚の同じ候補に対して、文字・E5・SigLIP・統合で何が変わるか](../questions.md#tum) ｜ [実写の候補をE5・SigLIP・文字検索で並べると何が変わるか](../questions.md#ego-rank) ｜ [「本」の所在が11段の経路で返るとき何を疑うか](../questions.md#ego-route) ｜ [同じ箱の同じ写真でも、認識をやり直すと結果が変わるか](../questions.md#box-same) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history) ｜ [文と画像で先頭が替わるとき、首位の同点はどの程度あるか](../questions.md#cut-ties)

<a id="anchor-time"></a>

## 箱の約19秒で過去の画像を何枚使うと候補が変わるか

**再集計**　[末尾の写真だけを残した場合と、過去の8枚を残した場合](../../reproduce/inventory/box-anchors/README.md)

**過去の観測**　DINOの候補返却は10問中、末尾1枚で1問、8枚で6問。5問が過去の画像。箱の所在は16方式で confirmed が0件。　[原文 7〜8行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-anchors/README.md?plain=1#L7-L8)

8枚の間引きと中央の別の1枚を比較。質問時刻は固定。最短間隔が同一物品を結ぶ上限を超える。全体を知ってから選ぶ標本。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/box-anchors/methods.tsv](../../reproduce/inventory/box-anchors/methods.tsv)|256|`condition selection source frames last_input_ms ok upstream invalid truncated events accepted conflicts questions returned earlier confirmed …`|
|[inventory/box-anchors/by-question.tsv.gz](../../reproduce/inventory/box-anchors/by-question.tsv.gz)|2560|`condition selection question text level at_ms state returned candidates top name seen_ms earlier age_ms depth path …`|
|[inventory/box-anchors/pairs.tsv](../../reproduce/inventory/box-anchors/pairs.tsv)|48|`condition left right questions both left_only right_only neither earlier_on_right later_on_right`|
|[inventory/box-anchors/predictions.jsonl.gz](../../reproduce/inventory/box-anchors/predictions.jsonl.gz)|144|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/box-anchors/inputs.json](../../reproduce/inventory/box-anchors/inputs.json)|-|`-`|
|[inventory/recognition/box-anchor-v1-verify/summary.tsv](../../reproduce/inventory/recognition/box-anchor-v1-verify/summary.tsv)|8|`run condition planned pending upstream reused no_candidates transport replies ok truncated invalid graph_replies empty nodes edges …`|
|[inventory/recognition/box-anchor-v1-verify/servers.tsv](../../reproduce/inventory/recognition/box-anchor-v1-verify/servers.tsv)|2|`run server ready_s`|
|[inventory/recognition/box-anchor-v1-verify/tasks.tsv](../../reproduce/inventory/recognition/box-anchor-v1-verify/tasks.tsv)|64|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/recognition/box-anchor-v1-verify/responses.jsonl.gz](../../reproduce/inventory/recognition/box-anchor-v1-verify/responses.jsonl.gz)|31|`attempt payload raw request run task`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`anchor-time-L10`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-anchors/README.md?plain=1#L10-L17)|末尾の写真だけを残した場合と、過去の8枚を残した場合|6|[主資料 README.md](../../reproduce/inventory/box-anchors/README.md)|

</details>

**分析の問い**　[どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [最後に見た時刻と、その時の位置を同時に当てられるか](../questions.md#last-seen) ｜ [箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか](../questions.md#box-choice) ｜ [8枚から60枚に記録を増やすと、QwenやGemmaで何が新たに見つかるか](../questions.md#box-extra) ｜ [同じ箱の同じ写真でも、認識をやり直すと結果が変わるか](../questions.md#box-same) ｜ [同じ箱の動画で、末尾1枚、8枚、60枚と記録を増やすと何が見つかるか](../questions.md#box-60) ｜ [末尾の画像だけを使う場合と過去の8枚を残す場合の差は何か](../questions.md#anchor-count) ｜ [カメラが動いた後も同じ個体として追跡できるか](../questions.md#track) ｜ [質問が来た時に再度画像を見る価値があるか](../questions.md#requery) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history) ｜ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](../questions.md#add-frames) ｜ [後から撮った映像が、それ以前の物探しに影響するか](../questions.md#cut-time) ｜ [どのコマを保存し、どの順に検索するか](../questions.md#sampling)

<a id="pilot-replay"></a>

## 合成図・実写・箱の3試行を完了時点から再現する

**監査**　[実験016の3試行を手元で再現する](../../reproduce/PILOTS.md)

**再確認の内訳**　合計24枚、16方式の3試行で384件。再確認192件のうちモデルの応答107件、候補なし2件、上流の失敗83件。　[原文 9〜9行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/PILOTS.md?plain=1#L9-L9)

各8枚、16方式。初期段階も含む複製。実行前の見積もりと実測の違い、過去との重複、原画と応答の復元・新しい推論の手順を確認。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/recognition/estimates/synthetic-pilot-v1/base.tsv](../../reproduce/inventory/recognition/estimates/synthetic-pilot-v1/base.tsv)|24|`id condition outcome nodes sha256`|
|[inventory/recognition/estimates/synthetic-pilot-v1/calls.tsv](../../reproduce/inventory/recognition/estimates/synthetic-pilot-v1/calls.tsv)|64|`task model branch seconds`|
|[inventory/recognition/estimates/ego-pilot-v1/base.tsv](../../reproduce/inventory/recognition/estimates/ego-pilot-v1/base.tsv)|24|`id condition outcome nodes sha256`|
|[inventory/recognition/estimates/ego-pilot-v1/calls.tsv](../../reproduce/inventory/recognition/estimates/ego-pilot-v1/calls.tsv)|64|`task model branch seconds`|
|[inventory/recognition/estimates/box-anchor-v1/base.tsv](../../reproduce/inventory/recognition/estimates/box-anchor-v1/base.tsv)|24|`id condition outcome nodes sha256`|
|[inventory/recognition/estimates/box-anchor-v1/calls.tsv](../../reproduce/inventory/recognition/estimates/box-anchor-v1/calls.tsv)|64|`task model branch seconds`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`pilot-replay-L3`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/PILOTS.md?plain=1#L3-L7)|実験016の3試行を手元で再現する|3|[主資料 PILOTS.md](../../reproduce/PILOTS.md)|

</details>

**分析の問い**　[8場面の合成図で物品の位置・名前・収納先のどこまで合うか](../questions.md#diagram-items) ｜ [箱と中身が両方見つかっても矢印が逆になるか](../questions.md#diagram-arrow) ｜ [実写の候補をE5・SigLIP・文字検索で並べると何が変わるか](../questions.md#ego-rank) ｜ [「本」の所在が11段の経路で返るとき何を疑うか](../questions.md#ego-route) ｜ [同じ箱の動画で、末尾1枚、8枚、60枚と記録を増やすと何が見つかるか](../questions.md#box-60) ｜ [末尾の画像だけを使う場合と過去の8枚を残す場合の差は何か](../questions.md#anchor-count) ｜ [QwenとGemmaを交代するとき、次の起動までどれくらい間が空くか](../questions.md#handover) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay) ｜ [同じ写真や切り出しを別の実験で何度使っているか](../questions.md#reuse)

<a id="k2-detection"></a>

## 動画14本の検出枠・しきい値・上限・親の効果を見る

**再集計**　[実験016 動画14本で検出のしきい値・上限と収納先の推定を比べる](../../reproduce/inventory/k2-detection/README.md)

**親の推定**　TUMの標準条件で得た14,156枠に幾何規則を適用すると、1,185枚のうち520枚に1,221件の親関係が付いた。終端での60問のうち検索先頭に親が付くのは4問だった。検出枠の親と、探したい物品の親を区別する。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/README.md?plain=1#L5-L5)

TUM 1,185枚とEgoViz 915枚で4条件を比較。締切を変えるために別に検出した177枚は2条件。小さい枠、収納の候補、枠数と関係を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/k2-detection/tum/methods.tsv](../../reproduce/inventory/k2-detection/tum/methods.tsv)|4|`run condition clip frames empty over12 max_objects with_container with_parent objects items containers furniture small edges`|
|[inventory/k2-detection/tum/by-clip.tsv](../../reproduce/inventory/k2-detection/tum/by-clip.tsv)|24|`run condition clip frames empty over12 max_objects with_container with_parent objects items containers furniture small edges`|
|[inventory/k2-detection/tum/frames.tsv.gz](../../reproduce/inventory/k2-detection/tum/frames.tsv.gz)|4740|`run condition clip frame ms K0 K1 K2 objects labels items containers furniture small edges label_counts …`|
|[inventory/k2-detection/tum/predictions.jsonl.gz](../../reproduce/inventory/k2-detection/tum/predictions.jsonl.gz)|4740|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/k2-detection/ego/methods.tsv](../../reproduce/inventory/k2-detection/ego/methods.tsv)|4|`run condition clip frames empty over12 max_objects with_container with_parent objects items containers furniture small edges`|
|[inventory/k2-detection/ego/by-clip.tsv](../../reproduce/inventory/k2-detection/ego/by-clip.tsv)|32|`run condition clip frames empty over12 max_objects with_container with_parent objects items containers furniture small edges`|
|[inventory/k2-detection/ego/frames.tsv.gz](../../reproduce/inventory/k2-detection/ego/frames.tsv.gz)|3660|`run condition clip frame ms K0 K1 K2 objects labels items containers furniture small edges label_counts …`|
|[inventory/k2-detection/ego/predictions.jsonl.gz](../../reproduce/inventory/k2-detection/ego/predictions.jsonl.gz)|3660|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/k2-detection/tum-gap/methods.tsv](../../reproduce/inventory/k2-detection/tum-gap/methods.tsv)|2|`run condition clip frames empty over12 max_objects with_container with_parent objects items containers furniture small edges`|
|[inventory/k2-detection/tum-gap/by-clip.tsv](../../reproduce/inventory/k2-detection/tum-gap/by-clip.tsv)|12|`run condition clip frames empty over12 max_objects with_container with_parent objects items containers furniture small edges`|
|[inventory/k2-detection/tum-gap/frames.tsv.gz](../../reproduce/inventory/k2-detection/tum-gap/frames.tsv.gz)|126|`run condition clip frame ms K0 K1 K2 objects labels items containers furniture small edges label_counts …`|
|[inventory/k2-detection/tum-gap/predictions.jsonl.gz](../../reproduce/inventory/k2-detection/tum-gap/predictions.jsonl.gz)|126|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/k2-detection/ego-gap/methods.tsv](../../reproduce/inventory/k2-detection/ego-gap/methods.tsv)|2|`run condition clip frames empty over12 max_objects with_container with_parent objects items containers furniture small edges`|
|[inventory/k2-detection/ego-gap/by-clip.tsv](../../reproduce/inventory/k2-detection/ego-gap/by-clip.tsv)|14|`run condition clip frames empty over12 max_objects with_container with_parent objects items containers furniture small edges`|
|[inventory/k2-detection/ego-gap/frames.tsv.gz](../../reproduce/inventory/k2-detection/ego-gap/frames.tsv.gz)|228|`run condition clip frame ms K0 K1 K2 objects labels items containers furniture small edges label_counts …`|
|[inventory/k2-detection/ego-gap/predictions.jsonl.gz](../../reproduce/inventory/k2-detection/ego-gap/predictions.jsonl.gz)|228|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|

<details><summary>報告の表を開く　4表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`k2-detection-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/README.md?plain=1#L9-L16)|何を調べるか|6|[主資料 README.md](../../reproduce/inventory/k2-detection/README.md)|
|[`k2-detection-L22`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/README.md?plain=1#L22-L31)|終端で利用できるコマをそろえた比較|8|[主資料 README.md](../../reproduce/inventory/k2-detection/README.md)|
|[`k2-detection-L42`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/README.md?plain=1#L42-L47)|途中で質問する場合に追加した検出|4|[主資料 README.md](../../reproduce/inventory/k2-detection/README.md)|
|[`k2-detection-L53`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/README.md?plain=1#L53-L58)|読み込みと処理時間|4|[主資料 README.md](../../reproduce/inventory/k2-detection/README.md)|

</details>

**分析の問い**　[Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [全景、切り出し、描画枠、数値座標のどれを渡すか](../questions.md#input) ｜ [物品と親箱は同じ質問に提示されていたか](../questions.md#pool) ｜ [関係を全ペアに聞かずに計算を減らせるか](../questions.md#budget) ｜ [入力画像の画素が違うのに同じグラフ本文を返すことがあるか](../questions.md#tum-q-body) ｜ [同じコマのDINOとQwenで、同じ位置の枠に同じ名前を付けるか](../questions.md#tum-q-align) ｜ [DINOとQwenの名称が合わないのは、候補の選び方や照会語の影響か](../questions.md#tum-q-names) ｜ [予備実験でDINOを使った再判定に実際に送れたコマはいくつか](../questions.md#tum-recheck-pilot) ｜ [Qwenの直接生成が止まったコマで、DINO併用後に関係は残るか](../questions.md#tum-verified-qwen-cut) ｜ [Qwenの再判定でも出力上限と文脈枠のどちらかに達するか](../questions.md#tum-verified-qwen-limits) ｜ [直接生成からQwenで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](../questions.md#tum-verified-qwen-delta) ｜ [Qwenで両方式とも実行できたコマだけを比較するとどうなるか](../questions.md#tum-verified-qwen-joint) ｜ [Qwenの再判定で複数の関係を順に繰り返す例はどれだけあるか](../questions.md#tum-verified-qwen-cycles) ｜ [Gemmaの直接生成が止まったコマで、DINO併用後に関係は残るか](../questions.md#tum-verified-gemma-cut) ｜ [Gemmaの再判定でも出力上限と文脈枠のどちらかに達するか](../questions.md#tum-verified-gemma-limits) ｜ [直接生成からGemmaで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](../questions.md#tum-verified-gemma-delta) ｜ [Gemmaで両方式とも実行できたコマだけを比較するとどうなるか](../questions.md#tum-verified-gemma-joint) ｜ [Gemmaの再判定で複数の関係を順に繰り返す例はどれだけあるか](../questions.md#tum-verified-gemma-cycles) ｜ [同じ方式と同じ実写で再判定したときのQwenとGemmaの違いは](../questions.md#tum-verified-gemma-models) ｜ [Qwen・Gemma・DINOのうち、同じ写真で検出位置と物体名が一致しやすい組はどれか](../questions.md#tum-both-overlap) ｜ [グラフの打ち切りで、DINOを併用しても次の再判定に進めないのは何枚か](../questions.md#tum-both-ready) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history) ｜ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](../questions.md#add-frames) ｜ [DINOのしきい値を下げると探せる候補と確定件数はどう変わるか](../questions.md#dino-floor) ｜ [検出枠の位置だけで推定した親は何問の検索に現れるか](../questions.md#dino-parent) ｜ [後から撮った映像が、それ以前の物探しに影響するか](../questions.md#cut-time) ｜ [別の写真でも再現する効果はどれか](../questions.md#generalize) ｜ [長い動画のDINO処理はモデルの読み直しで遅くなっているか](../questions.md#detector-load)

<a id="k2-history"></a>

## 中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する

**再集計**　[実験016 中央1枚、毎秒の記録、変化の周辺と撮影履歴を比較する](../../reproduce/inventory/k2-detection/SEARCH.md)

**同一の質問と履歴**　中央の1枚から履歴に広げると、TUMでは60問のうち候補がある問いが15問から43問になった。毎秒の記録から同じ履歴に広げる場合は42問から43問で、両側に候補のある42問中36問で観測時刻が新しくなった。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/SEARCH.md?plain=1#L5-L5)

14収録の同じ延べ140問、検出4条件・コマ4条件・検索4段階。中央の1枚と以前の箱の試行を同じ画像に戻して照合。未判定の所在と時刻を正答率に使わない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/k2-detection/tum/sampling.tsv](../../reproduce/inventory/k2-detection/tum/sampling.tsv)|64|`condition sample level intent clips frames boxes tracks accepted edge_count questions returned confirmed ambiguous unknown unknown_with_candidate …`|
|[inventory/k2-detection/tum/sampling-pairs.tsv](../../reproduce/inventory/k2-detection/tum/sampling-pairs.tsv)|96|`factor left left_sample right right_sample level questions both left_only right_only neither changed_top earlier later changed_path changed_status`|
|[inventory/k2-detection/tum/answers.tsv.gz](../../reproduce/inventory/k2-detection/tum/answers.tsv.gz)|3840|`clip condition sample level intent question text query_ms state returned candidates frame seen_ms age_ms event name …`|
|[inventory/k2-detection/tum/paired.tsv.gz](../../reproduce/inventory/k2-detection/tum/paired.tsv.gz)|5760|`dataset factor left left_sample right right_sample level clip question text query_ms outcome changed_top delta_ms earlier later …`|
|[inventory/k2-detection/tum/pairs-by-clip.tsv](../../reproduce/inventory/k2-detection/tum/pairs-by-clip.tsv)|576|`dataset clip factor left left_sample right right_sample level questions both left_only right_only neither changed_top earlier later …`|
|[inventory/k2-detection/tum/history.tsv](../../reproduce/inventory/k2-detection/tum/history.tsv)|96|`clip condition sample frames oldest_ms last_ms boxes accepted tracks edge_count questions returned confirmed ambiguous unknown with_parent`|
|[inventory/k2-detection/tum/repeated.tsv](../../reproduce/inventory/k2-detection/tum/repeated.tsv)|12|`prior run repeat frame condition time_ms frame_sha256 boxes repeat_boxes nodes_equal edges_equal before after`|
|[inventory/k2-detection/tum/history-change.tsv.gz](../../reproduce/inventory/k2-detection/tum/history-change.tsv.gz)|480|`prior condition level clip old_frames all_frames question text at before after outcome changed_top delta_ms earlier later …`|
|[inventory/k2-detection/tum/history-summary.tsv](../../reproduce/inventory/k2-detection/tum/history-summary.tsv)|8|`prior condition level questions before after both before_only after_only neither changed_top earlier later changed_status from_new_frame`|
|[inventory/k2-detection/tum/pilot-answers.tsv.gz](../../reproduce/inventory/k2-detection/tum/pilot-answers.tsv.gz)|480|`clip condition sample level intent question text query_ms state returned candidates frame seen_ms age_ms event name …`|
|[inventory/k2-detection/tum/pilot-history.tsv](../../reproduce/inventory/k2-detection/tum/pilot-history.tsv)|12|`clip condition sample frames boxes accepted tracks edge_count last_ms frame`|
|[inventory/k2-detection/ego/sampling.tsv](../../reproduce/inventory/k2-detection/ego/sampling.tsv)|64|`condition sample level intent clips frames boxes tracks accepted edge_count questions returned confirmed ambiguous unknown unknown_with_candidate …`|
|[inventory/k2-detection/ego/sampling-pairs.tsv](../../reproduce/inventory/k2-detection/ego/sampling-pairs.tsv)|96|`factor left left_sample right right_sample level questions both left_only right_only neither changed_top earlier later changed_path changed_status`|
|[inventory/k2-detection/ego/answers.tsv.gz](../../reproduce/inventory/k2-detection/ego/answers.tsv.gz)|5120|`clip condition sample level intent question text query_ms state returned candidates frame seen_ms age_ms event name …`|
|[inventory/k2-detection/ego/paired.tsv.gz](../../reproduce/inventory/k2-detection/ego/paired.tsv.gz)|7680|`dataset factor left left_sample right right_sample level clip question text query_ms outcome changed_top delta_ms earlier later …`|
|[inventory/k2-detection/ego/pairs-by-clip.tsv](../../reproduce/inventory/k2-detection/ego/pairs-by-clip.tsv)|768|`dataset clip factor left left_sample right right_sample level questions both left_only right_only neither changed_top earlier later …`|
|[inventory/k2-detection/ego/history.tsv](../../reproduce/inventory/k2-detection/ego/history.tsv)|128|`clip condition sample frames oldest_ms last_ms boxes accepted tracks edge_count questions returned confirmed ambiguous unknown with_parent`|
|[inventory/k2-detection/ego/repeated.tsv](../../reproduce/inventory/k2-detection/ego/repeated.tsv)|152|`prior run repeat frame condition time_ms frame_sha256 boxes repeat_boxes nodes_equal edges_equal before after`|
|[inventory/k2-detection/ego/history-change.tsv.gz](../../reproduce/inventory/k2-detection/ego/history-change.tsv.gz)|660|`prior condition level clip old_frames all_frames question text at before after outcome changed_top delta_ms earlier later …`|
|[inventory/k2-detection/ego/history-summary.tsv](../../reproduce/inventory/k2-detection/ego/history-summary.tsv)|10|`prior condition level questions before after both before_only after_only neither changed_top earlier later changed_status from_new_frame`|
|[inventory/k2-detection/ego/pilot-answers.tsv.gz](../../reproduce/inventory/k2-detection/ego/pilot-answers.tsv.gz)|640|`clip condition sample level intent question text query_ms state returned candidates frame seen_ms age_ms event name …`|
|[inventory/k2-detection/ego/pilot-history.tsv](../../reproduce/inventory/k2-detection/ego/pilot-history.tsv)|16|`clip condition sample frames boxes accepted tracks edge_count last_ms frame`|
|[inventory/k2-detection/view.html](../../reproduce/inventory/k2-detection/view.html)|-|`-`|

<details><summary>報告の表を開く　5表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`k2-history-L13`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/SEARCH.md?plain=1#L13-L20)|使う表の選び方|6|[主資料 SEARCH.md](../../reproduce/inventory/k2-detection/SEARCH.md)|
|[`k2-history-L26`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/SEARCH.md?plain=1#L26-L30)|中央の1枚と撮影履歴|3|[主資料 SEARCH.md](../../reproduce/inventory/k2-detection/SEARCH.md)|
|[`k2-history-L40`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/SEARCH.md?plain=1#L40-L49)|毎秒、変化の周辺、両者の和と順序の対照|8|[主資料 SEARCH.md](../../reproduce/inventory/k2-detection/SEARCH.md)|
|[`k2-history-L57`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/SEARCH.md?plain=1#L57-L66)|しきい値、上限、枠からの親の推定|8|[主資料 SEARCH.md](../../reproduce/inventory/k2-detection/SEARCH.md)|
|[`k2-history-L74`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/SEARCH.md?plain=1#L74-L87)|左右の比較と限界|12|[主資料 SEARCH.md](../../reproduce/inventory/k2-detection/SEARCH.md)|

</details>

**分析の問い**　[どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [静止画1枚から作ったシーングラフを何で比較するか](../questions.md#still) ｜ [机や戸棚の代表画像では出た物体が、同じ映像の別の時点でも記録されるか](../questions.md#tum-q-new) ｜ [連続動画を日本語で探すと、元の場面に戻れるか](../questions.md#frame-search) ｜ [机や戸棚の同じ候補に対して、文字・E5・SigLIP・統合で何が変わるか](../questions.md#tum) ｜ [最後に見た時刻と、その時の位置を同時に当てられるか](../questions.md#last-seen) ｜ [8枚から60枚に記録を増やすと、QwenやGemmaで何が新たに見つかるか](../questions.md#box-extra) ｜ [同じ箱の動画で、末尾1枚、8枚、60枚と記録を増やすと何が見つかるか](../questions.md#box-60) ｜ [カメラが動いた後も同じ個体として追跡できるか](../questions.md#track) ｜ [質問が来た時に再度画像を見る価値があるか](../questions.md#requery) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history) ｜ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](../questions.md#add-frames) ｜ [DINOのしきい値を下げると探せる候補と確定件数はどう変わるか](../questions.md#dino-floor) ｜ [検出枠の位置だけで推定した親は何問の検索に現れるか](../questions.md#dino-parent) ｜ [後から撮った映像が、それ以前の物探しに影響するか](../questions.md#cut-time) ｜ [両方に残るコマ同士でも順位は変わるか](../questions.md#cut-shared) ｜ [文と画像で先頭が替わるとき、首位の同点はどの程度あるか](../questions.md#cut-ties) ｜ [どのコマを保存し、どの順に検索するか](../questions.md#sampling) ｜ [長い動画のDINO処理はモデルの読み直しで遅くなっているか](../questions.md#detector-load)

<a id="k2-replay"></a>

## 検出11,385回を再構成し、読み込みと実行時間を切り分ける

**監査**　[実験016 動画14本からDINOの検出と検索を追試する](../../reproduce/K2.md)

**再構成の範囲**　対象はTUM RGB-Dの6本とEgoViz-120の8本です。終端で質問する検索は計2,100枚。途中時点でコマを選び直すための追加177枚は別に集計します。検出は計2,277枚 × 5組の語彙で11,385回、条件別の記録は8,754件です。Qwen・Gemmaの出力はこの版の対象外です。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/K2.md?plain=1#L5-L5)

生配列、実行記録、動画14本からの復元と、新しいIDでのDINOの再推論手順。公開した段階では主試行に後続の言語モデルの処理が残る。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/k2-detection/timing.tsv](../../reproduce/inventory/k2-detection/timing.tsv)|4|`dataset run job frames calls job_s stage_s before_s after_s loads load_s load_pct first_call_s call_median_s call_sum_s post_s …`|
|[inventory/k2-detection/tum/detections.tsv.gz](../../reproduce/inventory/k2-detection/tum/detections.tsv.gz)|5925|`run frame query task attempt request start stop seconds output`|
|[inventory/k2-detection/tum/telemetry.json](../../reproduce/inventory/k2-detection/tum/telemetry.json)|-|`-`|
|[inventory/k2-detection/tum/boundary.json](../../reproduce/inventory/k2-detection/tum/boundary.json)|-|`-`|
|[inventory/k2-detection/ego/detections.tsv.gz](../../reproduce/inventory/k2-detection/ego/detections.tsv.gz)|4575|`run frame query task attempt request start stop seconds output`|
|[inventory/k2-detection/ego/telemetry.json](../../reproduce/inventory/k2-detection/ego/telemetry.json)|-|`-`|
|[inventory/k2-detection/ego/boundary.json](../../reproduce/inventory/k2-detection/ego/boundary.json)|-|`-`|
|[inventory/k2-detection/tum-gap/detections.tsv.gz](../../reproduce/inventory/k2-detection/tum-gap/detections.tsv.gz)|315|`run frame query task attempt request start stop seconds output`|
|[inventory/k2-detection/tum-gap/telemetry.json](../../reproduce/inventory/k2-detection/tum-gap/telemetry.json)|-|`-`|
|[inventory/k2-detection/tum-gap/boundary.json](../../reproduce/inventory/k2-detection/tum-gap/boundary.json)|-|`-`|
|[inventory/k2-detection/ego-gap/detections.tsv.gz](../../reproduce/inventory/k2-detection/ego-gap/detections.tsv.gz)|570|`run frame query task attempt request start stop seconds output`|
|[inventory/k2-detection/ego-gap/telemetry.json](../../reproduce/inventory/k2-detection/ego-gap/telemetry.json)|-|`-`|
|[inventory/k2-detection/ego-gap/boundary.json](../../reproduce/inventory/k2-detection/ego-gap/boundary.json)|-|`-`|

**分析の問い**　[動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history) ｜ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](../questions.md#add-frames) ｜ [DINOのしきい値を下げると探せる候補と確定件数はどう変わるか](../questions.md#dino-floor) ｜ [検出枠の位置だけで推定した親は何問の検索に現れるか](../questions.md#dino-parent) ｜ [QwenとGemmaのモデル起動待ちは、長い実験のどれくらいを占めるか](../questions.md#server-load) ｜ [GPUは推論中にどれくらい使われ、どこに観測の空白があるか](../questions.md#gpu-use) ｜ [QwenとGemmaを交代するとき、次の起動までどれくらい間が空くか](../questions.md#handover) ｜ [長い動画のDINO処理はモデルの読み直しで遅くなっているか](../questions.md#detector-load) ｜ [各時刻でのCPUの検索計算は重みの読み込みに時間を使ったか](../questions.md#encoder-load) ｜ [保存済みの検索順位をCPUで最初から符号化し直して再現できるか](../questions.md#encoder-repeat) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost) ｜ [まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps) ｜ [最初から現在まで問いと評価方法はどう変わったか](../questions.md#history) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay) ｜ [同じ写真や切り出しを別の実験で何度使っているか](../questions.md#reuse)

<a id="deadline-first"></a>

## 途中の3時点で選び直すと先頭は変わるか。机2本と箱1本

**再集計**　[撮影の途中に質問したら、先頭の候補は変わるか](../../reproduce/inventory/deadlines/first/README.md)

**質問時刻の影響**　机と箱で順位統合の先頭が延べ90問中35問で変わった。30問ではより新しく、5問ではより古い観測が先頭になった。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/README.md?plain=1#L5-L5)

同じ収録の延べ90問。採用コマの差、追跡、候補の有無、順位の変化を分ける。終端は一度だけ数え、14本と重ねて足さない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/deadlines/first/pooled.tsv](../../reproduce/inventory/deadlines/first/pooled.tsv)|16|`condition level ranker questions cuts different_selections both control_only causal_only neither changed_top frame_changed same_frame_other_box later earlier old_removed …`|
|[inventory/deadlines/first/clip.tsv](../../reproduce/inventory/deadlines/first/clip.tsv)|48|`clip dataset condition level ranker questions cuts different_selections both control_only causal_only neither changed_top frame_changed same_frame_other_box later …`|
|[inventory/deadlines/first/dataset.tsv](../../reproduce/inventory/deadlines/first/dataset.tsv)|32|`dataset condition level ranker questions cuts different_selections both control_only causal_only neither changed_top frame_changed same_frame_other_box later earlier …`|
|[inventory/deadlines/first/quarter.tsv](../../reproduce/inventory/deadlines/first/quarter.tsv)|48|`quarter condition level ranker questions cuts different_selections both control_only causal_only neither changed_top frame_changed same_frame_other_box later earlier …`|
|[inventory/deadlines/first/questions.tsv.gz](../../reproduce/inventory/deadlines/first/questions.tsv.gz)|1440|`dataset clip quarter at_ms text intent condition level ranker question control causal sets_differ shared omitted added …`|
|[inventory/deadlines/first/ranks.tsv.gz](../../reproduce/inventory/deadlines/first/ranks.tsv.gz)|3360|`dataset clip quarter at_ms variant trial condition level intent ranker question text frames pool candidates returned …`|
|[inventory/deadlines/first/view.html](../../reproduce/inventory/deadlines/first/view.html)|-|`-`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`deadline-first-L19`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/README.md?plain=1#L19-L24)|どの質問で変わったか|4|[主資料 README.md](../../reproduce/inventory/deadlines/first/README.md)|
|[`deadline-first-L34`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/README.md?plain=1#L34-L39)|順位の付け方を変える|4|[主資料 README.md](../../reproduce/inventory/deadlines/first/README.md)|
|[`deadline-first-L45`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/README.md?plain=1#L45-L51)|どの記録を使うか|5|[主資料 README.md](../../reproduce/inventory/deadlines/first/README.md)|

</details>

**分析の問い**　[最後に見た時刻と、その時の位置を同時に当てられるか](../questions.md#last-seen) ｜ [箱を閉じて運んだ後、物品の履歴を復元できるか](../questions.md#close) ｜ [同じ箱の動画で、末尾1枚、8枚、60枚と記録を増やすと何が見つかるか](../questions.md#box-60) ｜ [末尾の画像だけを使う場合と過去の8枚を残す場合の差は何か](../questions.md#anchor-count) ｜ [カメラが動いた後も同じ個体として追跡できるか](../questions.md#track) ｜ [質問が来た時に再度画像を見る価値があるか](../questions.md#requery) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history) ｜ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](../questions.md#add-frames) ｜ [後から撮った映像が、それ以前の物探しに影響するか](../questions.md#cut-time) ｜ [両方に残るコマ同士でも順位は変わるか](../questions.md#cut-shared) ｜ [文と画像で先頭が替わるとき、首位の同点はどの程度あるか](../questions.md#cut-ties) ｜ [どのコマを保存し、どの順に検索するか](../questions.md#sampling) ｜ [各時刻でのCPUの検索計算は重みの読み込みに時間を使ったか](../questions.md#encoder-load) ｜ [保存済みの検索順位をCPUで最初から符号化し直して再現できるか](../questions.md#encoder-repeat)

<a id="deadline-verify"></a>

## 動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する

**監査**　[質問時刻までに撮れた映像での検索を追試する](../../reproduce/DEADLINES.md)

**再計算**　箱の質問で132ベクトルと計320列の全順序が一致した。　[原文 57〜57行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/DEADLINES.md?plain=1#L57-L57)

先行21試行の照合と、箱の2条件でCPUのE5とSigLIPを使った独立再計算。全コマで検出器を再実行した結果とは異なる。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/deadlines/repeat.tsv](../../reproduce/inventory/deadlines/repeat.tsv)|2|`trial source variant batches texts captions crops vectors different rankings order_equal top_equal same_files original_attempts fresh_attempts vectors_sha256 …`|
|[inventory/deadlines/first/cost.tsv](../../reproduce/inventory/deadlines/first/cost.tsv)|21|`dataset clip quarter variant trial reused_trial at_ms frames batch batches attempts failed texts captions image_inputs e5_loads …`|

**分析の問い**　[後から撮った映像が、それ以前の物探しに影響するか](../questions.md#cut-time) ｜ [両方に残るコマ同士でも順位は変わるか](../questions.md#cut-shared) ｜ [文と画像で先頭が替わるとき、首位の同点はどの程度あるか](../questions.md#cut-ties) ｜ [QwenとGemmaのモデル起動待ちは、長い実験のどれくらいを占めるか](../questions.md#server-load) ｜ [各時刻でのCPUの検索計算は重みの読み込みに時間を使ったか](../questions.md#encoder-load) ｜ [同じ画像や文の計算をどれだけ繰り返しているか](../questions.md#encoder-cache) ｜ [同じ入力のベクトルを最初の値に置き換えると、順位や先頭が変わるか](../questions.md#encoder-order) ｜ [計算したベクトルを再利用すると上位3件の並びまで変わるか](../questions.md#encoder-top3) ｜ [保存済みの検索順位をCPUで最初から符号化し直して再現できるか](../questions.md#encoder-repeat) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost) ｜ [まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps) ｜ [最初から現在まで問いと評価方法はどう変わったか](../questions.md#history) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay) ｜ [同じ写真や切り出しを別の実験で何度使っているか](../questions.md#reuse)

<a id="box-control"></a>

## 箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる

**再集計**　[箱の動画で、使うコマを1枚、8枚、60枚に増やすと何が変わるか](../../reproduce/inventory/box-history/control/README.md)

**撮影枚数**　末尾1枚、8枚、60枚の順で10問中1問、6問、7問に候補。キーボードの候補は規則上も不明だった。　[原文 5〜21行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/control/README.md?plain=1#L5-L21)

同じ1収録、同じ質問時刻で候補の増加と観測時刻の交代を分ける。位置と物品の正解は未確認。8枚と60枚では追跡が成立する件数も異なる。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/box-history/control/selection.tsv](../../reproduce/inventory/box-history/control/selection.tsv)|12|`condition first second before after both gained lost neither newer older different_name different_citations`|
|[inventory/box-history/control/changes.tsv.gz](../../reproduce/inventory/box-history/control/changes.tsv.gz)|120|`condition question text level first second state_a state_b returned_a returned_b response name_a name_b cites_a cites_b seen_a …`|
|[inventory/box-history/control/methods.tsv](../../reproduce/inventory/box-history/control/methods.tsv)|12|`condition selection source frames last_input_ms ok upstream invalid truncated events accepted conflicts questions returned earlier confirmed …`|
|[inventory/box-history/control/answers.tsv.gz](../../reproduce/inventory/box-history/control/answers.tsv.gz)|120|`condition selection question text level at_ms state returned candidates top name seen_ms earlier age_ms depth path …`|
|[inventory/box-history/control/overlap.tsv](../../reproduce/inventory/box-history/control/overlap.tsv)|18|`frame condition sha256 earlier current seen_ms before after nodes_before nodes_after same_nodes same_edges same_text same_output before_sha256 after_sha256`|
|[inventory/box-history/control/indexes.tsv](../../reproduce/inventory/box-history/control/indexes.tsv)|8|`sample condition frames tracking usable events tracks accepted index_sha256`|
|[inventory/box-history/control/lexical.tsv.gz](../../reproduce/inventory/box-history/control/lexical.tsv.gz)|320|`condition sample level question text intent state native_state returned count entity name seen_ms depth cited ordered_entities_sha256 …`|
|[inventory/box-history/control/orders.tsv.gz](../../reproduce/inventory/box-history/control/orders.tsv.gz)|160|`dataset clip quarter at_ms variant trial condition level intent ranker question text frames pool candidates returned …`|
|[inventory/box-history/control/ranking.tsv](../../reproduce/inventory/box-history/control/ranking.tsv)|16|`condition level ranker queries pool returned lexical lexical_top outside_lexical_top tied with_previous with_path`|
|[inventory/box-history/control/view.html](../../reproduce/inventory/box-history/control/view.html)|-|`-`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`box-control-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/control/README.md?plain=1#L9-L21)|箱の動画で、使うコマを1枚、8枚、60枚に増やすと何が変わるか|11|[主資料 README.md](../../reproduce/inventory/box-history/control/README.md)|

</details>

**分析の問い**　[どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [連続動画を日本語で探すと、元の場面に戻れるか](../questions.md#frame-search) ｜ [最後に見た時刻と、その時の位置を同時に当てられるか](../questions.md#last-seen) ｜ [箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか](../questions.md#box-choice) ｜ [8枚から60枚に記録を増やすと、QwenやGemmaで何が新たに見つかるか](../questions.md#box-extra) ｜ [同じ箱の動画で、末尾1枚、8枚、60枚と記録を増やすと何が見つかるか](../questions.md#box-60) ｜ [末尾の画像だけを使う場合と過去の8枚を残す場合の差は何か](../questions.md#anchor-count) ｜ [カメラが動いた後も同じ個体として追跡できるか](../questions.md#track) ｜ [質問が来た時に再度画像を見る価値があるか](../questions.md#requery) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history) ｜ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](../questions.md#add-frames) ｜ [どのコマを保存し、どの順に検索するか](../questions.md#sampling) ｜ [同じ写真や切り出しを別の実験で何度使っているか](../questions.md#reuse)

<a id="server-cost"></a>

## QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔

**計時**　[モデルの起動待ちとGPU使用率を分けて調べる](../../reproduce/inventory/server-times/README.md)

**立ち上げの影響**　GPU設定の268起動で起動待ちは稼働時間の0.1552%。1分未満の53起動では13.0862%。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/server-times/README.md?plain=1#L5-L5)

箱の8枚の処理までを時刻で固定した比較。CPU設定とGPU設定、起動待ちと応答中、記録がない区間と使用率0%を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/server-times/duration.tsv](../../reproduce/inventory/server-times/duration.tsv)|4|`device model duration sessions total_s ready_s startup_pct median_ready_s slowest_s sampled max_gap_s samples mean_gpu zero_gpu high_gpu`|
|[inventory/server-times/total.tsv](../../reproduce/inventory/server-times/total.tsv)|1|`device model duration sessions total_s ready_s startup_pct median_ready_s slowest_s sampled max_gap_s samples mean_gpu zero_gpu high_gpu`|
|[inventory/server-times/model.tsv](../../reproduce/inventory/server-times/model.tsv)|4|`device model duration sessions total_s ready_s startup_pct median_ready_s slowest_s sampled max_gap_s samples mean_gpu zero_gpu high_gpu`|
|[inventory/server-times/transitions.tsv](../../reproduce/inventory/server-times/transitions.tsv)|4|`group pairs median_s under_5s total_s longest_s sampled samples stage_d`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`server-cost-L13`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/server-times/README.md?plain=1#L13-L18)|起動の負担が大きい条件|4|[主資料 README.md](../../reproduce/inventory/server-times/README.md)|
|[`server-cost-L28`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/server-times/README.md?plain=1#L28-L31)|使用率を測れた範囲|2|[主資料 README.md](../../reproduce/inventory/server-times/README.md)|

</details>

**分析の問い**　[モデル起動のほかに、上限まで続く生成に何秒かかったか](../questions.md#reply-time) ｜ [説明文とグラフでどちらの処理に時間がかかるか](../questions.md#reply-mode) ｜ [QwenとGemmaのモデル起動待ちは、長い実験のどれくらいを占めるか](../questions.md#server-load) ｜ [GPUは推論中にどれくらい使われ、どこに観測の空白があるか](../questions.md#gpu-use) ｜ [QwenとGemmaを交代するとき、次の起動までどれくらい間が空くか](../questions.md#handover) ｜ [長い動画のDINO処理はモデルの読み直しで遅くなっているか](../questions.md#detector-load) ｜ [各時刻でのCPUの検索計算は重みの読み込みに時間を使ったか](../questions.md#encoder-load) ｜ [同じ画像や文の計算をどれだけ繰り返しているか](../questions.md#encoder-cache) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay) ｜ [同じ写真や切り出しを別の実験で何度使っているか](../questions.md#reuse)

<a id="deadline-all"></a>

## 動画14本で質問時点までの記録と全期間で選んだ記録を比較

**再集計**　[動画14本で、質問時刻までの画像を選び直すと何が変わるか](../../reproduce/inventory/deadlines/README.md)

**質問時刻の影響**　順位を統合したとき、延べ420問中112問で先頭が交代。新しい観測になったのは83問、古くなったのは29問。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/README.md?plain=1#L5-L5)

1本10問を3時点で調べ、どの候補、時刻、親経路に移ったかを見る。終端は別集計。先行3本を重ねて足さない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/deadlines/pooled.tsv](../../reproduce/inventory/deadlines/pooled.tsv)|16|`condition level ranker questions cuts different_selections both control_only causal_only neither changed_top frame_changed same_frame_other_box later earlier old_removed …`|
|[inventory/deadlines/clip.tsv](../../reproduce/inventory/deadlines/clip.tsv)|224|`clip dataset condition level ranker questions cuts different_selections both control_only causal_only neither changed_top frame_changed same_frame_other_box later …`|
|[inventory/deadlines/dataset.tsv](../../reproduce/inventory/deadlines/dataset.tsv)|32|`dataset condition level ranker questions cuts different_selections both control_only causal_only neither changed_top frame_changed same_frame_other_box later earlier …`|
|[inventory/deadlines/quarter.tsv](../../reproduce/inventory/deadlines/quarter.tsv)|48|`quarter condition level ranker questions cuts different_selections both control_only causal_only neither changed_top frame_changed same_frame_other_box later earlier …`|
|[inventory/deadlines/questions.tsv.gz](../../reproduce/inventory/deadlines/questions.tsv.gz)|6720|`dataset clip quarter at_ms text intent condition level ranker question control causal sets_differ shared omitted added …`|
|[inventory/deadlines/ranks.tsv.gz](../../reproduce/inventory/deadlines/ranks.tsv.gz)|15680|`dataset clip quarter at_ms variant trial condition level intent ranker question text frames pool candidates returned …`|
|[inventory/deadlines/view.html](../../reproduce/inventory/deadlines/view.html)|-|`-`|

<details><summary>報告の表を開く　4表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`deadline-all-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/README.md?plain=1#L9-L17)|どの比較を見ればよいか|7|[主資料 README.md](../../reproduce/inventory/deadlines/README.md)|
|[`deadline-all-L32`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/README.md?plain=1#L32-L50)|先頭が替わった理由を切り分ける|17|[主資料 README.md](../../reproduce/inventory/deadlines/README.md)|
|[`deadline-all-L58`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/README.md?plain=1#L58-L63)|順位付けと同点|4|[主資料 README.md](../../reproduce/inventory/deadlines/README.md)|
|[`deadline-all-L69`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/README.md?plain=1#L69-L73)|CPUの時間と同じ入力の反復|3|[主資料 README.md](../../reproduce/inventory/deadlines/README.md)|

</details>

**分析の問い**　[最後に見た時刻と、その時の位置を同時に当てられるか](../questions.md#last-seen) ｜ [箱を閉じて運んだ後、物品の履歴を復元できるか](../questions.md#close) ｜ [語句と画像・文の順位を合わせると、最後の目撃を優先できるか](../questions.md#box-rank) ｜ [末尾の画像だけを使う場合と過去の8枚を残す場合の差は何か](../questions.md#anchor-count) ｜ [カメラが動いた後も同じ個体として追跡できるか](../questions.md#track) ｜ [質問が来た時に再度画像を見る価値があるか](../questions.md#requery) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history) ｜ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](../questions.md#add-frames) ｜ [後から撮った映像が、それ以前の物探しに影響するか](../questions.md#cut-time) ｜ [両方に残るコマ同士でも順位は変わるか](../questions.md#cut-shared) ｜ [文と画像で先頭が替わるとき、首位の同点はどの程度あるか](../questions.md#cut-ties) ｜ [どのコマを保存し、どの順に検索するか](../questions.md#sampling) ｜ [各時刻でのCPUの検索計算は重みの読み込みに時間を使ったか](../questions.md#encoder-load) ｜ [同じ画像や文の計算をどれだけ繰り返しているか](../questions.md#encoder-cache) ｜ [同じ入力のベクトルを最初の値に置き換えると、順位や先頭が変わるか](../questions.md#encoder-order) ｜ [計算したベクトルを再利用すると上位3件の並びまで変わるか](../questions.md#encoder-top3)

<a id="deadline-audit"></a>

## 98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位

**監査**　[途中の3時点と終端で、動画14本の検索を追試する](../../reproduce/DEADLINE_ALL.md)

**再計算**　初出のベクトルを使うと、延べ15,680列中26列で順序が変わった。先頭はすべて一致した。　[原文 47〜47行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/DEADLINE_ALL.md?plain=1#L47-L47)

まず全順位を元のベクトルで照合。同一収録内で反復した入力だけを初出の値に差し替える。推論の時間短縮を実測した試験とは分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/deadlines/cost.tsv](../../reproduce/inventory/deadlines/cost.tsv)|98|`dataset clip quarter variant trial reused_trial at_ms frames batch batches attempts failed texts captions image_inputs e5_loads …`|
|[inventory/deadlines/schedule.tsv](../../reproduce/inventory/deadlines/schedule.tsv)|98|`dataset clip quarter variant trial at_ms frames detections tracks_d tracks_geo texts captions crops batches plan_sha256`|
|[inventory/deadlines/reuse.tsv](../../reproduce/inventory/deadlines/reuse.tsv)|9|`dataset kind clips jobs requests new_keys repeated same_batch same_batch_change bitwise equal different max_abs`|
|[inventory/deadlines/reuse-by-trial.tsv](../../reproduce/inventory/deadlines/reuse-by-trial.tsv)|294|`dataset clip trial quarter variant kind requests new_keys repeated same_batch same_batch_change bitwise equal different max_abs`|
|[inventory/deadlines/matches.tsv.gz](../../reproduce/inventory/deadlines/matches.tsv.gz)|45777|`clip kind request_sha256 first_trial first_index trial index batch_equal equal max_abs`|
|[inventory/deadlines/reuse-prefix.tsv](../../reproduce/inventory/deadlines/reuse-prefix.tsv)|12|`dataset ranker clips rows empty one_two three_plus changed_order first_difference changed_top1 changed_top3 changed_top5 changed_top10`|
|[inventory/deadlines/reuse-effects.tsv](../../reproduce/inventory/deadlines/reuse-effects.tsv)|12|`dataset ranker clips rows changed_scores changed_order changed_top changed_ties`|
|[inventory/deadlines/reuse-orders.tsv.gz](../../reproduce/inventory/deadlines/reuse-orders.tsv.gz)|15680|`dataset clip quarter variant at_ms trial condition level question ranker candidates changed_scores changed_order first_difference changed_top changed_ties …`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`deadline-audit-L49`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/DEADLINE_ALL.md?plain=1#L49-L53)|同じ入力のベクトルを初出の値に置き換えた場合|3|[主資料 DEADLINE_ALL.md](../../reproduce/DEADLINE_ALL.md)|
|[`deadline-audit-L55`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/DEADLINE_ALL.md?plain=1#L55-L60)|同じ入力のベクトルを初出の値に置き換えた場合|4|[主資料 DEADLINE_ALL.md](../../reproduce/DEADLINE_ALL.md)|
|[`deadline-audit-L68`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/DEADLINE_ALL.md?plain=1#L68-L73)|上位3件まで見る場合の検査|4|[主資料 DEADLINE_ALL.md](../../reproduce/DEADLINE_ALL.md)|

</details>

**分析の問い**　[各時刻でのCPUの検索計算は重みの読み込みに時間を使ったか](../questions.md#encoder-load) ｜ [同じ画像や文の計算をどれだけ繰り返しているか](../questions.md#encoder-cache) ｜ [同じ入力のベクトルを最初の値に置き換えると、順位や先頭が変わるか](../questions.md#encoder-order) ｜ [計算したベクトルを再利用すると上位3件の並びまで変わるか](../questions.md#encoder-top3) ｜ [保存済みの検索順位をCPUで最初から符号化し直して再現できるか](../questions.md#encoder-repeat) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost) ｜ [まだ結論を出せない部分と、残りの試験はどれか](../questions.md#gaps) ｜ [最初から現在まで問いと評価方法はどう変わったか](../questions.md#history) ｜ [GitHubからどの範囲を追試できるか](../questions.md#replay) ｜ [同じ写真や切り出しを別の実験で何度使っているか](../questions.md#reuse)

<a id="diagram-series"></a>

## 合成図288枚で物品を見つけるしきい値と保存枚数

**再集計**　[連続した合成図で物品を少なくとも一度拾えるか](../../reproduce/inventory/diagram-series/README.md)

**物品の検出**　しきい値0.30で29/388区間、0.20で113/388区間の物品の位置が合った。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/README.md?plain=1#L5-L5)

同じ物品と区間で一度でも位置が合うかを測り、表示名や短時間のタグと分ける。8場面の繰り返しで、実写の達成率には使わない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/diagram-series/methods.tsv](../../reproduce/inventory/diagram-series/methods.tsv)|4|`condition scene title frames nodes edges hidden visible tags observable position tag_position position_with_tags visible_frames matched_frames one_frame …`|
|[inventory/diagram-series/changes.tsv](../../reproduce/inventory/diagram-series/changes.tsv)|9|`scene title visible both only_base only_low neither`|
|[inventory/diagram-series/scenes.tsv](../../reproduce/inventory/diagram-series/scenes.tsv)|32|`condition scene title frames nodes edges hidden visible tags observable position tag_position position_with_tags visible_frames matched_frames one_frame …`|
|[inventory/diagram-series/labels.tsv](../../reproduce/inventory/diagram-series/labels.tsv)|10|`condition raw normalized frames units exclusive coarse exact`|
|[inventory/diagram-series/label-pairs.tsv](../../reproduce/inventory/diagram-series/label-pairs.tsv)|57|`condition raw normalized reference frames units exact`|
|[inventory/diagram-series/sampling.tsv](../../reproduce/inventory/diagram-series/sampling.tsv)|28|`condition sample frames mask_sha256 items items_selected items_detected items_lost items_names items_both tags tags_selected tags_detected tags_lost tags_names tags_both`|
|[inventory/diagram-series/intervals.tsv.gz](../../reproduce/inventory/diagram-series/intervals.tsv.gz)|2424|`condition scene title stage clip unit object name group visible_frames matched_frames found first_ms last_ms named both …`|
|[inventory/diagram-series/view.html](../../reproduce/inventory/diagram-series/view.html)|-|`-`|
|[inventory/diagram-series/inputs.json](../../reproduce/inventory/diagram-series/inputs.json)|-|`-`|
|[inventory/diagram-series/units.jsonl.gz](../../reproduce/inventory/diagram-series/units.jsonl.gz)|606|`boxes name observable unit_id`|
|[inventory/diagram-series/references.jsonl.gz](../../reproduce/inventory/diagram-series/references.jsonl.gz)|6048|`bbox condition coverage entity_id event_id features frame_id kind parent_id relation valid_until_ms`|
|[inventory/diagram-series/predictions.jsonl.gz](../../reproduce/inventory/diagram-series/predictions.jsonl.gz)|1152|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/diagram-series/matches.jsonl.gz](../../reproduce/inventory/diagram-series/matches.jsonl.gz)|24288|`condition event_id frame_id iou kind kind_match named predicted_name reference text track`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`diagram-series-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/README.md?plain=1#L9-L19)|どこで差がついたか|9|[主資料 README.md](../../reproduce/inventory/diagram-series/README.md)|
|[`diagram-series-L39`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/README.md?plain=1#L39-L47)|何枚残すとよいか|7|[主資料 README.md](../../reproduce/inventory/diagram-series/README.md)|

</details>

**分析の問い**　[棚の何段目にどの瓶や容器があるか](../questions.md#shelf) ｜ [箱に多数の物が重なっていても、何個どこにあるか](../questions.md#crowded) ｜ [部屋のどこに何があり、移動したか](../questions.md#room) ｜ [雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [本棚で書名、巻号、右隣の本まで探せるか](../questions.md#books) ｜ [倉庫のコンテナと中身をどこまで記録できるか](../questions.md#warehouse) ｜ [どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [8場面の合成図で物品の位置・名前・収納先のどこまで合うか](../questions.md#diagram-items) ｜ [物の位置は合うのに名前で見つからないのはなぜか](../questions.md#detect-name) ｜ [直接生成が打ち切られた画像をDINOの候補で再判定すると、物体を記録できるか](../questions.md#after-cut-r3) ｜ [DINOで候補を出して回答を得ても、探す品物の位置や名前は合うか](../questions.md#after-cut-item) ｜ [直接生成が途中で止まった合成図では、DINOの検出しきい値を下げると何が変わるか](../questions.md#after-cut-low) ｜ [DINOのしきい値を下げると探せる候補と確定件数はどう変わるか](../questions.md#dino-floor) ｜ [合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか](../questions.md#trial-q) ｜ [DINOとQwenは合成図で同じ物品を見つけているか](../questions.md#trial-pair) ｜ [説明文に物品名が含まれることと、特定の場所を指せることはどの程度違うか](../questions.md#trial-words) ｜ [検索で一致しなかったのは、必要なコマの処理失敗が原因か](../questions.md#trial-gate) ｜ [同じ288枚でGemmaとQwenのどちらがどの場面の物品を拾えたか](../questions.md#trial-g) ｜ [Qwenが見つけた物をGemmaもすべて見つけたか](../questions.md#trial-overlap) ｜ [DINOの枠は何枚で増え、Qwenは物品と親の枠を残せたか](../questions.md#trial-choices-q) ｜ [DINOの設定や再判定で見つかる物品が増えると、検索の1位も増えるか](../questions.md#view-detect) ｜ [連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか](../questions.md#trial-matrix) ｜ [連続撮影で一度でも物品を拾えた割合はどう変わるか](../questions.md#series-recall) ｜ [位置は合うのに消しゴムやケーブルを名前で探せないのはなぜか](../questions.md#series-label) ｜ [何枚かだけ保存しても一瞬写る物や通常の物を拾えるか](../questions.md#series-mask) ｜ [物品と収納先の両方を検出しても関係を誤る原因は何か](../questions.md#series-parent) ｜ [関係を調べる組を減らすと、必要な親子まで消えるか](../questions.md#series-prune) ｜ [収納の一覧が空のとき、本当に空か調査が不足かを区別できるか](../questions.md#series-query) ｜ [正しい名前を補うだけで、どこにいつあったかまで探せるか](../questions.md#series-route) ｜ [どのコマを保存し、どの順に検索するか](../questions.md#sampling)

<a id="diagram-parent"></a>

## 物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗

**再集計**　[親の枠を検出すると「どの箱か」まで分かるか](../../reproduce/inventory/diagram-series/LINKS.md)

**収納先**　しきい値0.20で物品と親の位置が合ったのは3区間8コマ。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/LINKS.md?plain=1#L5-L5)

0.30で記録した関係と、0.20の枠に同じ規則を後から当てた結果を分ける。正解を使った親の種類の変更は診断だけ。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/diagram-series/geometry.tsv](../../reproduce/inventory/diagram-series/geometry.tsv)|2|`condition source frames edges two_assigned parent predicate available item_available eligible_type item_parent`|
|[inventory/diagram-series/parent-boxes.tsv](../../reproduce/inventory/diagram-series/parent-boxes.tsv)|8|`condition frame time_ms item name label parent parent_name parent_label parent_kind relation item_box parent_box chosen diagnostic_chosen diagnostic_parent …`|
|[inventory/diagram-series/pairs-counts.tsv](../../reproduce/inventory/diagram-series/pairs-counts.tsv)|160|`sample group frames nodes items geometry_checks all near3 lr lr_near3 parent1 parent3 parent3_lr priority priority_directed saved …`|
|[inventory/diagram-series/pairs-edges.tsv](../../reproduce/inventory/diagram-series/pairs-edges.tsv)|330|`sample group reference both_missing child_missing parent_missing available all near3 lr lr_near3 parent1 parent3 parent3_lr priority lost_near3 …`|
|[inventory/diagram-series/pairs-records.tsv](../../reproduce/inventory/diagram-series/pairs-records.tsv)|16|`condition selected pending ok failed errors supported assessed valid_empty`|
|[inventory/diagram-series/pairs-zones.tsv](../../reproduce/inventory/diagram-series/pairs-zones.tsv)|305|`source frame time_ms parent items group depth assigned_nodes all_pairs selected_pairs available retained lost`|
|[inventory/diagram-series/pairs-examples.tsv](../../reproduce/inventory/diagram-series/pairs-examples.tsv)|230|`source frame time_ms reason child parent kind relation depth child_event parent_event parent_filter forward reverse task`|
|[inventory/diagram-series/proposals.jsonl.gz](../../reproduce/inventory/diagram-series/proposals.jsonl.gz)|1440|`assignment band clip condition cost edges events frame_id items phase scene source_task t_ms trace work zones`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`diagram-parent-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/LINKS.md?plain=1#L7-L11)|親の枠を検出すると「どの箱か」まで分かるか|3|[主資料 LINKS.md](../../reproduce/inventory/diagram-series/LINKS.md)|
|[`diagram-parent-L27`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/LINKS.md?plain=1#L27-L31)|関係判定に何組を渡すか|3|[主資料 LINKS.md](../../reproduce/inventory/diagram-series/LINKS.md)|

</details>

**分析の問い**　[箱に多数の物が重なっていても、何個どこにあるか](../questions.md#crowded) ｜ [本棚で書名、巻号、右隣の本まで探せるか](../questions.md#books) ｜ [どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [箱と中身が両方見つかっても矢印が逆になるか](../questions.md#diagram-arrow) ｜ [物品と箱の枠が全部そろっても一覧が間違うのはなぜか](../questions.md#inventory-edge) ｜ [検出枠の位置だけで推定した親は何問の検索に現れるか](../questions.md#dino-parent) ｜ [3,308本の関係を出しても、なぜ正しい親子関係が残らなかったのか](../questions.md#trial-edges) ｜ [物品を見つけても、収納先の枠がなくて関係をつなげない例は多いか](../questions.md#trial-parent) ｜ [QwenとGemmaの枠にDINOの枠を追加すると、Qwenは物品を多く見つけるか](../questions.md#trial-dino-q) ｜ [再判定の前から物品の候補がなかったのか、Qwenが採用しなかったのか](../questions.md#trial-loss-q) ｜ [Qwenの再判定で親子関係が正しくても物品名が違う例はあるか](../questions.md#trial-r4-q) ｜ [最上位の部屋を除き、机や箱などの直接の収納先だけなら分かるか](../questions.md#view-parent) ｜ [物品と収納先の両方を検出しても関係を誤る原因は何か](../questions.md#series-parent) ｜ [関係を調べる組を減らすと、必要な親子まで消えるか](../questions.md#series-prune) ｜ [正しい名前を補うだけで、どこにいつあったかまで探せるか](../questions.md#series-route)

<a id="diagram-search"></a>

## 台本の所在・中身80問で名前や履歴を補った場合の検索

**再集計**　[物品の位置が拾えても、なぜ後から検索できないか](../../reproduce/inventory/diagram-series/SEARCH.md)

**所在と中身**　検出4条件とも80問すべて不明。根拠まで合うのは0/80問。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/SEARCH.md?plain=1#L5-L5)

検出結果を検索した4条件と、台本の情報を与える上限診断を分ける。先頭の物品、時点、経路、根拠がそれぞれ一致したか読む。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/diagram-series/search.tsv](../../reproduce/inventory/diagram-series/search.tsv)|6|`method basis questions strict unknown locations target ranked top1 top3 contents_complete contents_tp contents_fp contents_fn contents_exact contents_micro_f1 …`|
|[inventory/diagram-series/questions.tsv](../../reproduce/inventory/diagram-series/questions.tsv)|480|`method query scene family ms text expected state ok diagnosis limitation candidates target top3 scope expected_count …`|
|[inventory/diagram-series/controls.tsv](../../reproduce/inventory/diagram-series/controls.tsv)|26|`method basis questions passed locations matched ranked identity unmixed time attributes path_ids path_names relations evidence no_issue …`|
|[inventory/diagram-series/locations.tsv](../../reproduce/inventory/diagram-series/locations.tsv)|1248|`method basis query family at_ms matched ranked last_ms identity unmixed time attributes path_ids path_names relations evidence …`|
|[inventory/diagram-series/repair-status.tsv](../../reproduce/inventory/diagram-series/repair-status.tsv)|16|`condition supported selected received outcomes ready failed pending not_sampled predicted visible matched missing matched_iou70 box_iou70 visible_items …`|
|[inventory/diagram-series/repair-comparisons.tsv](../../reproduce/inventory/diagram-series/repair-comparisons.tsv)|364|`panel condition comparison planned ready left_strict right_strict gain loss both neither changed_state changed_decision changed_diagnosis changed_slots_planned prefixes …`|
|[inventory/diagram-series/repair-cases.tsv](../../reproduce/inventory/diagram-series/repair-cases.tsv)|168|`panel condition comparison query_id at_ms before after from_state to_state`|
|[inventory/diagram-series/repair-families.tsv](../../reproduce/inventory/diagram-series/repair-families.tsv)|2100|`panel condition arm family planned ready strict ranked slots_agree_planned gates diagnosis_when_ready`|
|[inventory/diagram-series/diagnosis.json.gz](../../reproduce/inventory/diagram-series/diagnosis.json.gz)|-|`-`|
|[inventory/diagram-series/answers.jsonl.gz](../../reproduce/inventory/diagram-series/answers.jsonl.gz)|80|`acceptable at_ms query_id state`|
|[inventory/diagram-series/queries.jsonl.gz](../../reproduce/inventory/diagram-series/queries.jsonl.gz)|7040|`at_ms candidates diagnosis expected family gate limitation method ok prefix query_id required scene state state_match`|
|[inventory/diagram-series/repairs.jsonl.gz](../../reproduce/inventory/diagram-series/repairs.jsonl.gz)|16800|`arm at_ms candidates condition decision diagnosis expected family gate limitation ok panel prefix query_id required scene …`|
|[inventory/diagram-series/edits.jsonl.gz](../../reproduce/inventory/diagram-series/edits.jsonl.gz)|1280|`arm at_ms changes condition events fields index_id matched observations panel scene`|
|[inventory/diagram-series/frames.jsonl.gz](../../reproduce/inventory/diagram-series/frames.jsonl.gz)|4032|`condition frame_id gate scene t_ms`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`diagram-search-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/SEARCH.md?plain=1#L11-L19)|どの情報が効いているか|7|[主資料 SEARCH.md](../../reproduce/inventory/diagram-series/SEARCH.md)|
|[`diagram-search-L29`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/SEARCH.md?plain=1#L29-L34)|箱の直下、全階層、見えない物品の扱い|4|[主資料 SEARCH.md](../../reproduce/inventory/diagram-series/SEARCH.md)|

</details>

**分析の問い**　[箱や棚の中身が一覧に出ないのは、どの段階で失敗したからか](../questions.md#contents) ｜ [閉じたコンテナを見て中身を断定しなかったのか、容器自体を見逃したのか](../questions.md#opaque) ｜ [候補を複数提示すると正解が増えるか、誤案内が増えるか](../questions.md#guide) ｜ [見えていない物や存在しない物への誤案内を防げるか](../questions.md#absent) ｜ [最後に見た時刻と、その時の位置を同時に当てられるか](../questions.md#last-seen) ｜ [カメラが動いた後も同じ個体として追跡できるか](../questions.md#track) ｜ [DINOとQwenは合成図で同じ物品を見つけているか](../questions.md#trial-pair) ｜ [検索で一致しなかったのは、必要なコマの処理失敗が原因か](../questions.md#trial-gate) ｜ [物品を見つけても、収納先の枠がなくて関係をつなげない例は多いか](../questions.md#trial-parent) ｜ [Qwenの再判定で親子関係が正しくても物品名が違う例はあるか](../questions.md#trial-r4-q) ｜ [最後に直接見えた時点と、それより前の正しい物品の画像を区別できるか](../questions.md#view-last) ｜ [3Dの質問で箱の中身を過不足なく返せたか。入れ子と直下を分けて調べたい](../questions.md#view-contents) ｜ [正しい収納先への辺があるのに、どの箱に入っているかを決められないことがあるか](../questions.md#trial-conflict) ｜ [Gemmaで選び直したグラフで、後から所在や中身を検索できたか](../questions.md#trial-search-g) ｜ [位置は合うのに消しゴムやケーブルを名前で探せないのはなぜか](../questions.md#series-label) ｜ [収納の一覧が空のとき、本当に空か調査が不足かを区別できるか](../questions.md#series-query) ｜ [正しい名前を補うだけで、どこにいつあったかまで探せるか](../questions.md#series-route) ｜ [どのコマを保存し、どの順に検索するか](../questions.md#sampling)

<a id="reply-cost"></a>

## 実験016の17実行で応答の生成と上限到達に使った時間

**再集計**　[生成上限に達した応答は、処理時間のどれだけを占めたか](../../reproduce/inventory/response-time/README.md)

**処理時間**　2,705応答のうち上限に達した323件に19,559.90秒。全応答の51.4%。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/README.md?plain=1#L5-L5)

同じ画像に対する単体4方式、再判定、生成条件の変更を分ける。前段失敗・候補なしは生成時間に含めない。同じ起動を方式間で重複して足さない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/response-time/total.tsv](../../reproduce/inventory/response-time/total.tsv)|1|`tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s truncated_s …`|
|[inventory/response-time/methods.tsv](../../reproduce/inventory/response-time/methods.tsv)|20|`condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s …`|
|[inventory/response-time/runs.tsv](../../reproduce/inventory/response-time/runs.tsv)|17|`run tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s …`|
|[inventory/response-time/conditions.tsv](../../reproduce/inventory/response-time/conditions.tsv)|184|`run condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s …`|
|[inventory/response-time/calls.tsv.gz](../../reproduce/inventory/response-time/calls.tsv.gz)|2705|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/response-time/paired.tsv](../../reproduce/inventory/response-time/paired.tsv)|424|`run unit source R0_G_status R0_G_tokens R0_G_call_us R0_G_nodes R0_G_edges R0_Q_status R0_Q_tokens R0_Q_call_us R0_Q_nodes R0_Q_edges R1_G_status R1_G_tokens R1_G_call_us …`|
|[inventory/response-time/sources.tsv](../../reproduce/inventory/response-time/sources.tsv)|17|`run package registered remaining selected prior supplement replies`|
|[inventory/response-time/tasks.tsv](../../reproduce/inventory/response-time/tasks.tsv)|648|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/response-time/responses.jsonl.gz](../../reproduce/inventory/response-time/responses.jsonl.gz)|488|`attempt payload raw request run task`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`reply-cost-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/README.md?plain=1#L11-L16)|どの方式で長くかかったか|4|[主資料 README.md](../../reproduce/inventory/response-time/README.md)|

</details>

**分析の問い**　[Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか](../questions.md#graph-base) ｜ [どの段階でDINOの枠を渡すと関係のある画像が増えるか](../questions.md#graph-full) ｜ [同じ検出枠をQwenとGemmaに渡すと、片方だけが関係を出すのは何枚か](../questions.md#graph-shared) ｜ [QwenとGemma両方の候補に検出枠も加えると、どんな変化が起きるか](../questions.md#graph-recheck) ｜ [違う画像を見せても同じグラフが返るのは、どのような応答か](../questions.md#direct-shared) ｜ [まったく同じ画像と要求を再送したら、応答も再現されるか](../questions.md#direct-repeat) ｜ [自分自身への関係を8回出した時点で止めると、有効な物体も失うか](../questions.md#direct-signal) ｜ [Qwenの生成上限を延ばさず反復を抑えると、同じ写真で最後まで書けるか](../questions.md#fixed-cap-qwen) ｜ [同じ反復抑制をGemmaにも適用すると、使えるグラフは増えたか](../questions.md#fixed-cap-gemma) ｜ [同じ画像で反復抑制を変えた15枚をまとめると、上限に達したグラフに関係を残せたか](../questions.md#fixed-cap-transfer) ｜ [予備実験でDINOを使った再判定に実際に送れたコマはいくつか](../questions.md#tum-recheck-pilot) ｜ [Qwenの直接生成が止まったコマで、DINO併用後に関係は残るか](../questions.md#tum-verified-qwen-cut) ｜ [Qwenの再判定でも出力上限と文脈枠のどちらかに達するか](../questions.md#tum-verified-qwen-limits) ｜ [直接生成からQwenで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](../questions.md#tum-verified-qwen-delta) ｜ [Qwenで両方式とも実行できたコマだけを比較するとどうなるか](../questions.md#tum-verified-qwen-joint) ｜ [Qwenの再判定で複数の関係を順に繰り返す例はどれだけあるか](../questions.md#tum-verified-qwen-cycles) ｜ [Gemmaの直接生成が止まったコマで、DINO併用後に関係は残るか](../questions.md#tum-verified-gemma-cut) ｜ [Gemmaの再判定でも出力上限と文脈枠のどちらかに達するか](../questions.md#tum-verified-gemma-limits) ｜ [直接生成からGemmaで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](../questions.md#tum-verified-gemma-delta) ｜ [Gemmaで両方式とも実行できたコマだけを比較するとどうなるか](../questions.md#tum-verified-gemma-joint) ｜ [Gemmaの再判定で複数の関係を順に繰り返す例はどれだけあるか](../questions.md#tum-verified-gemma-cycles) ｜ [同じ方式と同じ実写で再判定したときのQwenとGemmaの違いは](../questions.md#tum-verified-gemma-models) ｜ [生成を早く打ち切ると正常なグラフをいくつ失うか](../questions.md#prefix-transfer) ｜ [箱の60枚で、DINOの枠を渡すと関係を出力できる画像が増えるか](../questions.md#box-yield) ｜ [静止画38枚のどこでモデルを呼び、どこは以前の結果を使ったか](../questions.md#still-requests) ｜ [モデル起動のほかに、上限まで続く生成に何秒かかったか](../questions.md#reply-time) ｜ [説明文とグラフでどちらの処理に時間がかかるか](../questions.md#reply-mode) ｜ [QwenとGemmaのモデル起動待ちは、長い実験のどれくらいを占めるか](../questions.md#server-load) ｜ [GPUは推論中にどれくらい使われ、どこに観測の空白があるか](../questions.md#gpu-use) ｜ [QwenとGemmaを交代するとき、次の起動までどれくらい間が空くか](../questions.md#handover) ｜ [長い動画のDINO処理はモデルの読み直しで遅くなっているか](../questions.md#detector-load) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost)

<a id="reply-prefix"></a>

## 反復で打ち切りを見抜けるか、正常な生成まで止めるか

**再集計**　[上限まで続く生成を、応答の途中で見分けられるか](../../reproduce/inventory/response-time/PREFIX.md)

**反復の検知**　打ち切りの検知はQwenで121件中103件、Gemmaで49件中10件。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/PREFIX.md?plain=1#L5-L5)

保存済みの2,705件から初めて条件に達した文字位置を計算し、上限到達と正常終了の両方に照合。15枚の生成設定の再試行を別に見る。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/response-time/prefix.tsv](../../reproduce/inventory/response-time/prefix.tsv)|294|`mode output model rule floor calls truncated flagged missed valid valid_flagged nonempty_flagged invalid invalid_flagged median_remaining_pct`|
|[inventory/response-time/flags.tsv.gz](../../reproduce/inventory/response-time/flags.tsv.gz)|2705|`run task mode condition model output status rule floor chars first remaining result group attempt`|
|[inventory/response-time/repeats.tsv](../../reproduce/inventory/response-time/repeats.tsv)|60|`condition source run task repeat base_status base_nodes base_edges base_tokens base_call_us brief_status brief_nodes brief_edges brief_tokens brief_call_us penalty_status …`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`reply-prefix-L15`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/PREFIX.md?plain=1#L15-L20)|比べ方|4|[主資料 PREFIX.md](../../reproduce/inventory/response-time/PREFIX.md)|

</details>

**分析の問い**　[自己関係16件を待つ判定は、後続のコマでも物体を残せるか](../questions.md#limit-transfer) ｜ [入力画像の画素が違うのに同じグラフ本文を返すことがあるか](../questions.md#tum-q-body) ｜ [実写の連続画像で反復警報を使うと、どの出力を早く止め過ぎるか](../questions.md#tum-q-alert) ｜ [Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か](../questions.md#tum-q-end) ｜ [冒頭で同じ形の自己関係が何件続いたら、物体を失わずに反復を検知できたか](../questions.md#tum-q-rules) ｜ [違う画像を見せても同じグラフが返るのは、どのような応答か](../questions.md#direct-shared) ｜ [自分自身への関係を8回出した時点で止めると、有効な物体も失うか](../questions.md#direct-signal) ｜ [出力の枠が短いとき、文脈を使い切ったとき、文字列を繰り返したときをどう区別するか](../questions.md#limit-context) ｜ [自己関係が何件続いても、その後に物体をきちんと書き終える可能性があるか](../questions.md#limit-warning) ｜ [生成を早く打ち切ると正常なグラフをいくつ失うか](../questions.md#prefix-transfer) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition) ｜ [実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [モデル起動のほかに、上限まで続く生成に何秒かかったか](../questions.md#reply-time) ｜ [説明文とグラフでどちらの処理に時間がかかるか](../questions.md#reply-mode) ｜ [同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](../questions.md#cost)

<a id="graph-pairs"></a>

## 同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか

**再集計**　[同じ画像で方式を変えると、物体や関係が残るか](../../reproduce/inventory/response-time/GRAPHS.md)

**関係を生成できた画像**　211枚中Qwen単体で7枚、DINOの枠を渡して171枚。Gemmaでは75枚と176枚。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/GRAPHS.md?plain=1#L5-L5)

形式合格、物体あり、関係ありの3段階で同じ画像をそろえ、片方だけに出たものを元の枠で調べる。生成した関係の正確さは別資料を使う。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/response-time/structural.tsv](../../reproduce/inventory/response-time/structural.tsv)|286|`panel run condition images calls blocked no_candidates truncated invalid empty valid has_nodes has_edges nodes edges inside …`|
|[inventory/response-time/contrasts.tsv](../../reproduce/inventory/response-time/contrasts.tsv)|1020|`panel run left right metric images both left_only right_only neither left_total right_total`|
|[inventory/response-time/outputs.tsv.gz](../../reproduce/inventory/response-time/outputs.tsv.gz)|4232|`run unit source complete_panel condition frame ms kind status valid nodes edges has_nodes has_edges other inside …`|
|[inventory/response-time/graphs.jsonl.gz](../../reproduce/inventory/response-time/graphs.jsonl.gz)|4232|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/response-time/photos.tsv](../../reproduce/inventory/response-time/photos.tsv)|424|`run unit frame ms source package path`|
|[inventory/response-time/view.html](../../reproduce/inventory/response-time/view.html)|-|`-`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`graph-pairs-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/GRAPHS.md?plain=1#L11-L17)|どの比較で何を数えるか|5|[主資料 GRAPHS.md](../../reproduce/inventory/response-time/GRAPHS.md)|
|[`graph-pairs-L23`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/GRAPHS.md?plain=1#L23-L30)|単体と検出器を比べる424枚|6|[主資料 GRAPHS.md](../../reproduce/inventory/response-time/GRAPHS.md)|
|[`graph-pairs-L38`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/GRAPHS.md?plain=1#L38-L50)|併用まで試した211枚|11|[主資料 GRAPHS.md](../../reproduce/inventory/response-time/GRAPHS.md)|

</details>

**分析の問い**　[棚の何段目にどの瓶や容器があるか](../questions.md#shelf) ｜ [箱に多数の物が重なっていても、何個どこにあるか](../questions.md#crowded) ｜ [部屋のどこに何があり、移動したか](../questions.md#room) ｜ [雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [本棚で書名、巻号、右隣の本まで探せるか](../questions.md#books) ｜ [倉庫のコンテナと中身をどこまで記録できるか](../questions.md#warehouse) ｜ [どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [静止画1枚から作ったシーングラフを何で比較するか](../questions.md#still) ｜ [Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [同じ写真で説明文と直接生成のどちらから探せるか](../questions.md#direct-photo) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models) ｜ [8場面の合成図で物品の位置・名前・収納先のどこまで合うか](../questions.md#diagram-items) ｜ [Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか](../questions.md#graph-base) ｜ [どの段階でDINOの枠を渡すと関係のある画像が増えるか](../questions.md#graph-full) ｜ [同じ検出枠をQwenとGemmaに渡すと、片方だけが関係を出すのは何枚か](../questions.md#graph-shared) ｜ [QwenとGemma両方の候補に検出枠も加えると、どんな変化が起きるか](../questions.md#graph-recheck) ｜ [同じコマのDINOとQwenで、同じ位置の枠に同じ名前を付けるか](../questions.md#tum-q-align) ｜ [DINOとQwenの名称が合わないのは、候補の選び方や照会語の影響か](../questions.md#tum-q-names) ｜ [違う画像を見せても同じグラフが返るのは、どのような応答か](../questions.md#direct-shared) ｜ [説明文は返ってもグラフに物体を残せない画像は、同じ755枚で何枚あるか](../questions.md#direct-pair) ｜ [Qwen・Gemma・DINOのうち、同じ写真で検出位置と物体名が一致しやすい組はどれか](../questions.md#tum-both-overlap) ｜ [実行成功のうち何件が検索に使えるグラフか](../questions.md#format) ｜ [箱の60枚で、DINOの枠を渡すと関係を出力できる画像が増えるか](../questions.md#box-yield) ｜ [物品と収納先の両方を検出しても関係を誤る原因は何か](../questions.md#series-parent) ｜ [説明文とグラフでどちらの処理に時間がかかるか](../questions.md#reply-mode)

<a id="box-history"></a>

## 同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する

**再集計**　[箱を撮影した60枚で、何がどこにあったかを探す](../../reproduce/inventory/box-history/README.md)

**物品名と時刻**　10問中7問で候補が出た。DINOと同じ枠・時刻はQwenで3問、Gemmaで7問。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/README.md?plain=1#L5-L5)

同じ実行から残す枚数を変えた比較と、同じ9枚を別実行した差を分ける。この1本に物品の正解注釈はない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/box-history/selection.tsv](../../reproduce/inventory/box-history/selection.tsv)|96|`condition first second before after both gained lost neither newer older different_name different_citations`|
|[inventory/box-history/methods.tsv](../../reproduce/inventory/box-history/methods.tsv)|96|`condition selection source frames last_input_ms ok upstream invalid truncated events accepted conflicts questions returned earlier confirmed …`|
|[inventory/box-history/answers.tsv.gz](../../reproduce/inventory/box-history/answers.tsv.gz)|960|`condition selection question text level at_ms state returned candidates top name seen_ms earlier age_ms depth path …`|
|[inventory/box-history/changes.tsv.gz](../../reproduce/inventory/box-history/changes.tsv.gz)|960|`condition question text level first second state_a state_b returned_a returned_b response name_a name_b cites_a cites_b seen_a …`|
|[inventory/box-history/overlap.tsv](../../reproduce/inventory/box-history/overlap.tsv)|144|`frame condition sha256 earlier current seen_ms before after nodes_before nodes_after same_nodes same_edges same_text same_output before_sha256 after_sha256`|
|[inventory/box-history/predictions.jsonl.gz](../../reproduce/inventory/box-history/predictions.jsonl.gz)|960|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/box-history/view.html](../../reproduce/inventory/box-history/view.html)|-|`-`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`box-history-L13`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/README.md?plain=1#L13-L30)|記録する枚数を変えるとどうなるか|16|[主資料 README.md](../../reproduce/inventory/box-history/README.md)|

</details>

**分析の問い**　[どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [箱を閉じて運んだ後、物品の履歴を復元できるか](../questions.md#close) ｜ [箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか](../questions.md#box-choice) ｜ [箱の60枚で、DINOの枠を渡すと関係を出力できる画像が増えるか](../questions.md#box-yield) ｜ [8枚から60枚に記録を増やすと、QwenやGemmaで何が新たに見つかるか](../questions.md#box-extra) ｜ [語句と画像・文の順位を合わせると、最後の目撃を優先できるか](../questions.md#box-rank) ｜ [1枚の中で2つ以上の親が候補になったとき、どの結果を見るか](../questions.md#box-parents) ｜ [同じ箱の同じ写真でも、認識をやり直すと結果が変わるか](../questions.md#box-same) ｜ [同じ箱の動画で、末尾1枚、8枚、60枚と記録を増やすと何が見つかるか](../questions.md#box-60) ｜ [末尾の画像だけを使う場合と過去の8枚を残す場合の差は何か](../questions.md#anchor-count) ｜ [カメラが動いた後も同じ個体として追跡できるか](../questions.md#track) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history)

<a id="box-orders"></a>

## 箱1本で索引の作り方と検索候補の順位を切り分ける

**再集計**　[箱の映像で、索引と順位のどちらが変わったか](../../reproduce/inventory/box-history/SEARCH.md)

**親を選べない出力**　136件の競合のうち同じ関係で相手が違うものが121件。　[原文 31〜31行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/SEARCH.md?plain=1#L31-L31)

コマの選択・時刻間の対応と、同じ候補に対する並べ替えを別々に検算する。候補が出ても正しい物品かは未確認。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/box-history/indexes.tsv](../../reproduce/inventory/box-history/indexes.tsv)|56|`sample condition frames tracking usable events tracks accepted index_sha256`|
|[inventory/box-history/lexical.tsv.gz](../../reproduce/inventory/box-history/lexical.tsv.gz)|2000|`condition sample level question text intent state native_state returned count entity name seen_ms depth cited ordered_entities_sha256 …`|
|[inventory/box-history/ranking.tsv](../../reproduce/inventory/box-history/ranking.tsv)|128|`condition level ranker queries pool returned lexical lexical_top outside_lexical_top tied with_previous with_path`|
|[inventory/box-history/orders.tsv.gz](../../reproduce/inventory/box-history/orders.tsv.gz)|1280|`dataset clip quarter at_ms variant trial condition level intent ranker question text frames pool candidates returned …`|
|[inventory/box-history/pairs.tsv](../../reproduce/inventory/box-history/pairs.tsv)|960|`left right level ranker both left_only right_only neither later earlier same_frame same_name same_bbox_frame`|
|[inventory/box-history/repeated-orders.tsv](../../reproduce/inventory/box-history/repeated-orders.tsv)|160|`condition level question ranker same_order same_top same_scores`|
|[inventory/box-history/parent-conflicts.tsv](../../reproduce/inventory/box-history/parent-conflicts.tsv)|14|`condition frames independent_events linked_events accepted conflicts same_target same_predicate mixed`|
|[inventory/box-history/conflict-cases.tsv.gz](../../reproduce/inventory/box-history/conflict-cases.tsv.gz)|136|`condition frame ms local_id name alternatives targets reason state task edges`|
|[experiments/016/index_compare/reports/box-v1/indexes.jsonl.gz](../../experiments/016/index_compare/reports/box-v1/indexes.jsonl.gz)|56|`associations clip condition index outcomes problems sample tasks tracking`|
|[experiments/016/index_compare/reports/box-v1/questions.jsonl.gz](../../experiments/016/index_compare/reports/box-v1/questions.jsonl.gz)|2000|`clip condition find level native question sample selected top`|
|[experiments/016/index_compare/reports/box-v1/summary.json](../../experiments/016/index_compare/reports/box-v1/summary.json)|-|`-`|
|[experiments/016/k2_rank/reports/box-vlm-v1/groups.jsonl.gz](../../experiments/016/k2_rank/reports/box-vlm-v1/groups.jsonl.gz)|16|`events info queries regions tracking`|
|[experiments/016/k2_rank/reports/box-vlm-v1/observations.jsonl.gz](../../experiments/016/k2_rank/reports/box-vlm-v1/observations.jsonl.gz)|960|`condition edges frame_id id metadata nodes outcome source_ref source_run task_id`|
|[experiments/016/k2_rank/reports/box-vlm-v1/plan.json.gz](../../experiments/016/k2_rank/reports/box-vlm-v1/plan.json.gz)|-|`-`|
|[experiments/016/k2_rank/reports/box-vlm-v1/ranks.jsonl.gz](../../experiments/016/k2_rank/reports/box-vlm-v1/ranks.jsonl.gz)|320|`at_ms clip condition e5 fusion id level lexical lexical_scores lexical_state method native_state orders pool query siglip …`|
|[experiments/016/k2_rank/reports/box-vlm-v1/receipt.json](../../experiments/016/k2_rank/reports/box-vlm-v1/receipt.json)|-|`-`|
|[experiments/016/k2_rank/reports/box-vlm-v1/registry.json](../../experiments/016/k2_rank/reports/box-vlm-v1/registry.json)|-|`-`|
|[experiments/016/k2_rank/reports/box-vlm-v1/vectors.npz](../../experiments/016/k2_rank/reports/box-vlm-v1/vectors.npz)|-|`-`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`box-orders-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/SEARCH.md?plain=1#L9-L15)|見たい差によって表を選ぶ|5|[主資料 SEARCH.md](../../reproduce/inventory/box-history/SEARCH.md)|

</details>

**関連文書**

- [箱を連続撮影した60枚から、最後に見た物を探す](../../reproduce/BOX_HISTORY.md)　`BOX_HISTORY.md`

**分析の問い**　[机の名前と枠が残っているのに検索できないのはなぜか](../questions.md#refine-parents) ｜ [連続動画を日本語で探すと、元の場面に戻れるか](../questions.md#frame-search) ｜ [実写の候補をE5・SigLIP・文字検索で並べると何が変わるか](../questions.md#ego-rank) ｜ [箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか](../questions.md#box-choice) ｜ [語句と画像・文の順位を合わせると、最後の目撃を優先できるか](../questions.md#box-rank) ｜ [1枚の中で2つ以上の親が候補になったとき、どの結果を見るか](../questions.md#box-parents) ｜ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](../questions.md#add-frames) ｜ [後から撮った映像が、それ以前の物探しに影響するか](../questions.md#cut-time)

<a id="box-responses"></a>

## 箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所

**再集計**　[箱の同じ60枚で、グラフを生成するまでにどこで止まったか](../../reproduce/inventory/box-history/service/README.md)

**箱の60枚での関係生成**　Qwen単体で0枚、DINOの枠を渡すと40枚で関係が残った。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/service/README.md?plain=1#L5-L5)

各方式の60枚で辺が残るまでの減少を数える。前段で止まった件数と推論を呼んで失敗した件数、関係の有無と正誤は別にする。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/box-history/service/calls.tsv.gz](../../reproduce/inventory/box-history/service/calls.tsv.gz)|416|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/box-history/service/check-prefix.tsv](../../reproduce/inventory/box-history/service/check-prefix.tsv)|36|`sample condition rule floor calls truncated flagged missed valid valid_flagged nonempty_flagged invalid invalid_flagged median_remaining_pct`|
|[inventory/box-history/service/cohorts.tsv](../../reproduce/inventory/box-history/service/cohorts.tsv)|36|`sample condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s …`|
|[inventory/box-history/service/conditions.tsv](../../reproduce/inventory/box-history/service/conditions.tsv)|12|`run condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s …`|
|[inventory/box-history/service/contrasts.tsv](../../reproduce/inventory/box-history/service/contrasts.tsv)|144|`panel run left right metric images both left_only right_only neither left_total right_total`|
|[inventory/box-history/service/errors.tsv](../../reproduce/inventory/box-history/service/errors.tsv)|12|`run condition planned pending upstream reused no_candidates transport replies ok truncated invalid graph_replies empty nodes edges …`|
|[inventory/box-history/service/flags.tsv.gz](../../reproduce/inventory/box-history/service/flags.tsv.gz)|416|`run task mode condition model output status rule floor chars first remaining result group attempt`|
|[inventory/box-history/service/methods.tsv](../../reproduce/inventory/box-history/service/methods.tsv)|12|`condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s …`|
|[inventory/box-history/service/outputs.tsv.gz](../../reproduce/inventory/box-history/service/outputs.tsv.gz)|840|`run unit source complete_panel condition frame ms kind status valid nodes edges has_nodes has_edges other inside …`|
|[inventory/box-history/service/overlap.tsv.gz](../../reproduce/inventory/box-history/service/overlap.tsv.gz)|720|`run unit source condition status relation before_run before_unit before old_attempt attempt same_reply`|
|[inventory/box-history/service/paired.tsv](../../reproduce/inventory/box-history/service/paired.tsv)|60|`run unit source R0_G_status R0_G_tokens R0_G_call_us R0_G_nodes R0_G_edges R0_Q_status R0_Q_tokens R0_Q_call_us R0_Q_nodes R0_Q_edges R1_G_status R1_G_tokens R1_G_call_us …`|
|[inventory/box-history/service/prefix.tsv](../../reproduce/inventory/box-history/service/prefix.tsv)|182|`mode output model rule floor calls truncated flagged missed valid valid_flagged nonempty_flagged invalid invalid_flagged median_remaining_pct`|
|[inventory/box-history/service/responses.jsonl.gz](../../reproduce/inventory/box-history/service/responses.jsonl.gz)|416|`attempt payload raw request run task`|
|[inventory/box-history/service/runs.tsv](../../reproduce/inventory/box-history/service/runs.tsv)|1|`run tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s …`|
|[inventory/box-history/service/structural.tsv](../../reproduce/inventory/box-history/service/structural.tsv)|40|`panel run condition images calls blocked no_candidates truncated invalid empty valid has_nodes has_edges nodes edges inside …`|
|[inventory/box-history/service/tasks.tsv](../../reproduce/inventory/box-history/service/tasks.tsv)|720|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/box-history/service/total.tsv](../../reproduce/inventory/box-history/service/total.tsv)|1|`tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s truncated_s …`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`box-responses-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/service/README.md?plain=1#L11-L26)|関係が残るまで|14|[主資料 README.md](../../reproduce/inventory/box-history/service/README.md)|

</details>

**分析の問い**　[Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか](../questions.md#graph-base) ｜ [どの段階でDINOの枠を渡すと関係のある画像が増えるか](../questions.md#graph-full) ｜ [説明文は返ってもグラフに物体を残せない画像は、同じ755枚で何枚あるか](../questions.md#direct-pair) ｜ [まったく同じ画像と要求を再送したら、応答も再現されるか](../questions.md#direct-repeat) ｜ [箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか](../questions.md#box-choice) ｜ [箱の60枚で、DINOの枠を渡すと関係を出力できる画像が増えるか](../questions.md#box-yield) ｜ [1枚の中で2つ以上の親が候補になったとき、どの結果を見るか](../questions.md#box-parents) ｜ [同じ箱の同じ写真でも、認識をやり直すと結果が変わるか](../questions.md#box-same) ｜ [説明文とグラフでどちらの処理に時間がかかるか](../questions.md#reply-mode)

<a id="still-refine"></a>

## 静止画38枚でDINOの候補をQwenとGemmaで再判定する

**再集計**　[静止画で物品の候補を選び直すと、検索しやすくなるか](../../reproduce/inventory/public-stills/refine/README.md)

**再判定と検索の1位**　DINO単体で42問中21問、Qwenで再判定すると17問、Gemmaで17問。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/README.md?plain=1#L5-L5)

候補の提案、重複の統合、採否、改名、位置と名前の一致、検索順位を区別する。正解枠は626件で、未注釈を不在としない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/public-stills/refine/boxes.tsv.gz](../../reproduce/inventory/public-stills/refine/boxes.tsv.gz)|5008|`condition unit name photo position named position_event named_event`|
|[inventory/public-stills/refine/candidates.tsv.gz](../../reproduce/inventory/public-stills/refine/candidates.tsv.gz)|2253|`condition photo status phase node origin kept before after renamed bbox`|
|[inventory/public-stills/refine/flow.tsv](../../reproduce/inventory/public-stills/refine/flow.tsv)|304|`condition photo status phase parents failed proposed merged offered from_dino requested no_candidates nodes renamed colors texts …`|
|[inventory/public-stills/refine/losses.tsv.gz](../../reproduce/inventory/public-stills/refine/losses.tsv.gz)|5008|`condition photo unit name reason status offered kept excluded after position named position_event named_event`|
|[inventory/public-stills/refine/methods.tsv](../../reproduce/inventory/public-stills/refine/methods.tsv)|8|`condition photos ok events edges conflicting boxes position named level asked returned parent positive pos_return top1 …`|
|[inventory/public-stills/refine/paired-inputs.tsv](../../reproduce/inventory/public-stills/refine/paired-inputs.tsv)|228|`photo left right outcome_a outcome_b offered_a offered_b both_requests same_prompt same_output same_ref`|
|[inventory/public-stills/refine/parent-cases.tsv](../../reproduce/inventory/public-stills/refine/parent-cases.tsv)|202|`condition photo node label options removed parents`|
|[inventory/public-stills/refine/parent-diffs.tsv](../../reproduce/inventory/public-stills/refine/parent-diffs.tsv)|48|`left right metric n both left_only right_only neither delta subjects photos before after`|
|[inventory/public-stills/refine/parent-queries.tsv](../../reproduce/inventory/public-stills/refine/parent-queries.tsv)|432|`condition photo question query case affected order_changed returned_a returned_b top1_a top1_b top3_a top3_b any_a any_b top_a …`|
|[inventory/public-stills/refine/photos.tsv](../../reproduce/inventory/public-stills/refine/photos.tsv)|304|`condition photo status events nodes edges conflicting label_count index boxes position named`|
|[inventory/public-stills/refine/predictions.jsonl.gz](../../reproduce/inventory/public-stills/refine/predictions.jsonl.gz)|304|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/public-stills/refine/queries.tsv.gz](../../reproduce/inventory/public-stills/refine/queries.tsv.gz)|3040|`condition photo status question label query case level state returned count has_parent hit1 hit3 hit_any top_entity …`|
|[inventory/public-stills/refine/ranks.tsv](../../reproduce/inventory/public-stills/refine/ranks.tsv)|336|`condition photo status question label query candidates first earliest latest first_tie hits_in_tie`|
|[inventory/public-stills/refine/reasons.tsv](../../reproduce/inventory/public-stills/refine/reasons.tsv)|8|`condition boxes upstream_failed no_matching_box generation_failed not_retained parent_conflict name_or_assignment named`|
|[inventory/public-stills/refine/stages.tsv](../../reproduce/inventory/public-stills/refine/stages.tsv)|8|`condition images ok invalid truncated upstream_failed incomplete requested no_candidates proposed merged offered from_dino nodes renamed colors …`|
|[inventory/public-stills/refine/ties.tsv](../../reproduce/inventory/public-stills/refine/ties.tsv)|8|`condition positive tied ambiguous_match at1_first at1_earliest at1_latest at3_first at3_earliest at3_latest`|
|[inventory/public-stills/refine/view.html](../../reproduce/inventory/public-stills/refine/view.html)|-|`-`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`still-refine-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/README.md?plain=1#L11-L23)|同じ写真と質問で結果を比べる|11|[主資料 README.md](../../reproduce/inventory/public-stills/refine/README.md)|
|[`still-refine-L50`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/README.md?plain=1#L50-L56)|どの段階で候補を失うか|5|[主資料 README.md](../../reproduce/inventory/public-stills/refine/README.md)|

</details>

**関連文書**

- [静止画38枚に対する再判定を追試する](../../reproduce/REFINED_STILLS.md)　`REFINED_STILLS.md`

**分析の問い**　[静止画1枚から作ったシーングラフを何で比較するか](../questions.md#still) ｜ [Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [同じ写真で説明文と直接生成のどちらから探せるか](../questions.md#direct-photo) ｜ [どの段階でDINOの枠を渡すと関係のある画像が増えるか](../questions.md#graph-full) ｜ [DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか](../questions.md#refine-photo) ｜ [QwenとGemmaの1位一致数が同じなら、同じ物品を見つけたのか](../questions.md#refine-split) ｜ [写真を1枚外すだけで、方式間の差の向きは変わるか](../questions.md#still-robust) ｜ [探す物品は、候補の提案、採否、改名、親の競合のどこで消えたか](../questions.md#refine-drop) ｜ [机の名前と枠が残っているのに検索できないのはなぜか](../questions.md#refine-parents) ｜ [DINOに単体モデルの候補を加えても入力が変わらない例はあるか](../questions.md#refine-same) ｜ [1枚の写真で検出を増やすと「どこ」の1位は増えるか](../questions.md#rank-photo) ｜ [3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか](../questions.md#view-blocked) ｜ [静止画38枚のどこでモデルを呼び、どこは以前の結果を使ったか](../questions.md#still-requests)

<a id="still-pairs"></a>

## 静止画23方式の対照と、写真1枚を除いたときの差の範囲

**再集計**　[どの方式を比べるか。写真を1枚除くと見方が変わるか](../../reproduce/inventory/public-stills/refine/PAIRS.md)

**写真を1枚ずつ外す**　27枚から1枚を除いた差の範囲は−10.3〜−7.5ポイント。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/PAIRS.md?plain=1#L5-L5)

21通りのグラフから2方式を選び、同じ注釈を使った6指標の増減を調べる。差の範囲は1枚を除く試算で、信頼区間ではない。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/public-stills/refine/comparisons.tsv](../../reproduce/inventory/public-stills/refine/comparisons.tsv)|1260|`left right metric n both left_only right_only neither delta photos decreased equal increased delta_pp equal_photo_pp min_pp …`|
|[inventory/public-stills/refine/photo-counts.tsv.gz](../../reproduce/inventory/public-stills/refine/photo-counts.tsv.gz)|3150|`condition metric photo count n`|
|[inventory/public-stills/refine/all-methods.tsv](../../reproduce/inventory/public-stills/refine/all-methods.tsv)|23|`condition photos ok events edges conflicting boxes position named level asked returned parent positive pos_return top1 …`|
|[inventory/public-stills/refine/against-baselines.tsv](../../reproduce/inventory/public-stills/refine/against-baselines.tsv)|624|`left right metric n both left_only right_only neither delta`|
|[inventory/public-stills/refine/pairs.tsv](../../reproduce/inventory/public-stills/refine/pairs.tsv)|168|`left right metric n both left_only right_only neither delta`|
|[inventory/public-stills/refine/probe-changes.tsv](../../reproduce/inventory/public-stills/refine/probe-changes.tsv)|486|`left right photo question query case measure change status_a status_b returned_a returned_b hit1_a hit1_b any_a any_b`|
|[inventory/public-stills/refine/phases.tsv](../../reproduce/inventory/public-stills/refine/phases.tsv)|42|`condition phase photos ok upstream boxes position named positive hit1 hit3 hit_any absent absent_return`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`still-pairs-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/PAIRS.md?plain=1#L9-L16)|調べたいことに合わせて分母を選ぶ|6|[主資料 PAIRS.md](../../reproduce/inventory/public-stills/refine/PAIRS.md)|
|[`still-pairs-L22`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/PAIRS.md?plain=1#L22-L35)|DINOの同じ候補を再判定に回した場合|12|[主資料 PAIRS.md](../../reproduce/inventory/public-stills/refine/PAIRS.md)|

</details>

**分析の問い**　[DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか](../questions.md#refine-photo) ｜ [QwenとGemmaの1位一致数が同じなら、同じ物品を見つけたのか](../questions.md#refine-split) ｜ [写真を1枚外すだけで、方式間の差の向きは変わるか](../questions.md#still-robust) ｜ [探す物品は、候補の提案、採否、改名、親の競合のどこで消えたか](../questions.md#refine-drop) ｜ [机の名前と枠が残っているのに検索できないのはなぜか](../questions.md#refine-parents) ｜ [1枚の写真で検出を増やすと「どこ」の1位は増えるか](../questions.md#rank-photo) ｜ [正例の枠が残っているのに「本」が26位になった理由は何か](../questions.md#tie-order) ｜ [写真を指定せずに日本語で過去の写真を探せるか](../questions.md#image-search) ｜ [見えていない物や存在しない物への誤案内を防げるか](../questions.md#absent)

<a id="still-cost"></a>

## 静止画38枚で再利用した判定と追加で実行した要求の区別

**再集計**　[38枚の再判定で追加になった処理はどれか](../../reproduce/inventory/public-stills/refine/service/README.md)

**再利用と新規要求**　以前の232件を引き継ぎ、追加の224件中139件が応答、85件は前段失敗。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/service/README.md?plain=1#L5-L5)

前回の232処理を含む456件。処理件数と呼び出した回数、同じ試行の再利用と同じ要求を再送した場合を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/public-stills/refine/service/calls.tsv.gz](../../reproduce/inventory/public-stills/refine/service/calls.tsv.gz)|326|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/public-stills/refine/service/check-prefix.tsv](../../reproduce/inventory/public-stills/refine/service/check-prefix.tsv)|32|`sample condition rule floor calls truncated flagged missed valid valid_flagged nonempty_flagged invalid invalid_flagged median_remaining_pct`|
|[inventory/public-stills/refine/service/cohorts.tsv](../../reproduce/inventory/public-stills/refine/service/cohorts.tsv)|32|`sample condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s …`|
|[inventory/public-stills/refine/service/conditions.tsv](../../reproduce/inventory/public-stills/refine/service/conditions.tsv)|12|`run condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s …`|
|[inventory/public-stills/refine/service/contrasts.tsv](../../reproduce/inventory/public-stills/refine/service/contrasts.tsv)|144|`panel run left right metric images both left_only right_only neither left_total right_total`|
|[inventory/public-stills/refine/service/errors.tsv](../../reproduce/inventory/public-stills/refine/service/errors.tsv)|12|`run condition planned pending upstream reused no_candidates transport replies ok truncated invalid graph_replies empty nodes edges …`|
|[inventory/public-stills/refine/service/flags.tsv.gz](../../reproduce/inventory/public-stills/refine/service/flags.tsv.gz)|326|`run task mode condition model output status rule floor chars first remaining result group attempt`|
|[inventory/public-stills/refine/service/methods.tsv](../../reproduce/inventory/public-stills/refine/service/methods.tsv)|12|`condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s …`|
|[inventory/public-stills/refine/service/outputs.tsv.gz](../../reproduce/inventory/public-stills/refine/service/outputs.tsv.gz)|532|`run unit source complete_panel condition frame ms kind status valid nodes edges has_nodes has_edges other inside …`|
|[inventory/public-stills/refine/service/overlap.tsv.gz](../../reproduce/inventory/public-stills/refine/service/overlap.tsv.gz)|456|`run unit source condition status relation before_run before_unit before old_attempt attempt same_reply`|
|[inventory/public-stills/refine/service/paired.tsv](../../reproduce/inventory/public-stills/refine/service/paired.tsv)|38|`run unit source R0_G_status R0_G_tokens R0_G_call_us R0_G_nodes R0_G_edges R0_Q_status R0_Q_tokens R0_Q_call_us R0_Q_nodes R0_Q_edges R1_G_status R1_G_tokens R1_G_call_us …`|
|[inventory/public-stills/refine/service/prefix.tsv](../../reproduce/inventory/public-stills/refine/service/prefix.tsv)|182|`mode output model rule floor calls truncated flagged missed valid valid_flagged nonempty_flagged invalid invalid_flagged median_remaining_pct`|
|[inventory/public-stills/refine/service/responses.jsonl.gz](../../reproduce/inventory/public-stills/refine/service/responses.jsonl.gz)|326|`attempt payload raw request run task`|
|[inventory/public-stills/refine/service/runs.tsv](../../reproduce/inventory/public-stills/refine/service/runs.tsv)|1|`run tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s …`|
|[inventory/public-stills/refine/service/structural.tsv](../../reproduce/inventory/public-stills/refine/service/structural.tsv)|40|`panel run condition images calls blocked no_candidates truncated invalid empty valid has_nodes has_edges nodes edges inside …`|
|[inventory/public-stills/refine/service/tasks.tsv](../../reproduce/inventory/public-stills/refine/service/tasks.tsv)|456|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/public-stills/refine/service/total.tsv](../../reproduce/inventory/public-stills/refine/service/total.tsv)|1|`tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s truncated_s …`|

<details><summary>報告の表を開く　1表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`still-cost-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/service/README.md?plain=1#L9-L22)|方式別の処理と生成時間|12|[主資料 README.md](../../reproduce/inventory/public-stills/refine/service/README.md)|

</details>

**分析の問い**　[QwenとGemma両方の候補に検出枠も加えると、どんな変化が起きるか](../questions.md#graph-recheck) ｜ [DINOに単体モデルの候補を加えても入力が変わらない例はあるか](../questions.md#refine-same) ｜ [静止画38枚のどこでモデルを呼び、どこは以前の結果を使ったか](../questions.md#still-requests) ｜ [モデル起動のほかに、上限まで続く生成に何秒かかったか](../questions.md#reply-time) ｜ [説明文とグラフでどちらの処理に時間がかかるか](../questions.md#reply-mode)

<a id="diagram-trials"></a>

## 連写した合成図288枚でQwenが名前と所在を記録できるか

**再集計**　[連写した合成図でQwenだけを使うと何が残るか](../../reproduce/inventory/diagram-trials/Q/README.md)

**Qwenの直接生成とDINO単体**　388区間中140区間で位置、116区間で名前も一致。DINOの0.20のみで位置を拾えたのは57区間。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/Q/README.md?plain=1#L5-L5)

見える物品と撮影回の388組を基本とし、同じコマに絞った差、説明文だけの言及、親と所在を分ける。実写真の正解率とは区別する。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/diagram-trials/Q/calls.tsv.gz](../../reproduce/inventory/diagram-trials/Q/calls.tsv.gz)|576|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/diagram-trials/Q/caption-names.tsv](../../reproduce/inventory/diagram-trials/Q/caption-names.tsv)|9|`condition scene title exposures usable failed mentions frames_with_name distinct_names`|
|[inventory/diagram-trials/Q/captions.tsv](../../reproduce/inventory/diagram-trials/Q/captions.tsv)|9|`condition scene title frames valid truncated invalid upstream replies seconds nonempty with_edges nodes edges`|
|[inventory/diagram-trials/Q/diagnosis.json.gz](../../reproduce/inventory/diagram-trials/Q/diagnosis.json.gz)|-|`-`|
|[inventory/diagram-trials/Q/flags.tsv.gz](../../reproduce/inventory/diagram-trials/Q/flags.tsv.gz)|576|`run task mode condition model output status rule floor chars first remaining result group attempt`|
|[inventory/diagram-trials/Q/frames.tsv.gz](../../reproduce/inventory/diagram-trials/Q/frames.tsv.gz)|576|`condition scene frame ms status kind valid nodes edges caption_chars seconds attempt image`|
|[inventory/diagram-trials/Q/graphs.tsv](../../reproduce/inventory/diagram-trials/Q/graphs.tsv)|45|`condition scene title frames valid truncated invalid upstream replies seconds nonempty with_edges nodes edges unavailable miss …`|
|[inventory/diagram-trials/Q/matches.jsonl.gz](../../reproduce/inventory/diagram-trials/Q/matches.jsonl.gz)|4108|`condition event_id frame_id iou kind kind_match named predicted_name reference text track`|
|[inventory/diagram-trials/Q/mentions.tsv.gz](../../reproduce/inventory/diagram-trials/Q/mentions.tsv.gz)|4656|`condition scene frame object name status available mention`|
|[inventory/diagram-trials/Q/messages.tsv](../../reproduce/inventory/diagram-trials/Q/messages.tsv)|2|`condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s …`|
|[inventory/diagram-trials/Q/pairs.tsv](../../reproduce/inventory/diagram-trials/Q/pairs.tsv)|60|`first second scope metric intervals exposures both left right neither`|
|[inventory/diagram-trials/Q/predictions.jsonl.gz](../../reproduce/inventory/diagram-trials/Q/predictions.jsonl.gz)|576|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/diagram-trials/Q/queries.jsonl.gz](../../reproduce/inventory/diagram-trials/Q/queries.jsonl.gz)|560|`at_ms candidates diagnosis expected family gate limitation method ok prefix query_id required scene state state_match`|
|[inventory/diagram-trials/Q/questions.tsv](../../reproduce/inventory/diagram-trials/Q/questions.tsv)|160|`method query scene family ms text expected gate state strict diagnosis limitation list_type candidates target top3 …`|
|[inventory/diagram-trials/Q/responses.jsonl.gz](../../reproduce/inventory/diagram-trials/Q/responses.jsonl.gz)|576|`attempt payload raw request run task`|
|[inventory/diagram-trials/Q/search-pairs.tsv](../../reproduce/inventory/diagram-trials/Q/search-pairs.tsv)|110|`first second family questions joint both first_only second_only neither only_first_ready only_second_ready neither_ready`|
|[inventory/diagram-trials/Q/search.tsv](../../reproduce/inventory/diagram-trials/Q/search.tsv)|8|`method questions ready unavailable strict unknown locations top1 top3 contents_ready contents_exact contents_tp contents_fp contents_fn recursive_ready recursive_exact …`|
|[inventory/diagram-trials/Q/stage.json](../../reproduce/inventory/diagram-trials/Q/stage.json)|-|`-`|
|[inventory/diagram-trials/Q/tasks.tsv](../../reproduce/inventory/diagram-trials/Q/tasks.tsv)|576|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/diagram-trials/Q/windows.tsv.gz](../../reproduce/inventory/diagram-trials/Q/windows.tsv.gz)|606|`condition scene stage unit object name group visible_frames usable_frames failed_frames matched_frames status found named both edge …`|
|[inventory/diagram-trials/view.html](../../reproduce/inventory/diagram-trials/view.html)|-|`-`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`diagram-trials-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/Q/README.md?plain=1#L9-L16)|名称と場所を別々に調べる|6|[主資料 README.md](../../reproduce/inventory/diagram-trials/Q/README.md)|
|[`diagram-trials-1d2e12bb-L13`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/README.md?plain=1#L13-L23)|どの表を使うか|9|[関連 README.md](../../reproduce/inventory/diagram-trials/README.md)|

</details>

**関連文書**

- [連写した合成図で、物品と質問の対応を追試する](../../reproduce/DIAGRAM_TRIALS.md)　`DIAGRAM_TRIALS.md`
- [合成図の連写でDINO・Qwen・Gemmaを比較する](../../reproduce/inventory/diagram-trials/README.md)　`README.md`

**分析の問い**　[Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models) ｜ [自由記述で物体数の指定や形式制約は必要か](../questions.md#open-caption) ｜ [8場面の合成図で物品の位置・名前・収納先のどこまで合うか](../questions.md#diagram-items) ｜ [合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか](../questions.md#trial-q) ｜ [DINOとQwenは合成図で同じ物品を見つけているか](../questions.md#trial-pair) ｜ [説明文に物品名が含まれることと、特定の場所を指せることはどの程度違うか](../questions.md#trial-words) ｜ [検索で一致しなかったのは、必要なコマの処理失敗が原因か](../questions.md#trial-gate) ｜ [同じ288枚でGemmaとQwenのどちらがどの場面の物品を拾えたか](../questions.md#trial-g) ｜ [Qwenが見つけた物をGemmaもすべて見つけたか](../questions.md#trial-overlap) ｜ [3,308本の関係を出しても、なぜ正しい親子関係が残らなかったのか](../questions.md#trial-edges) ｜ [物品を見つけても、収納先の枠がなくて関係をつなげない例は多いか](../questions.md#trial-parent) ｜ [QwenとGemmaの枠にDINOの枠を追加すると、Qwenは物品を多く見つけるか](../questions.md#trial-dino-q) ｜ [DINOの枠は何枚で増え、Qwenは物品と親の枠を残せたか](../questions.md#trial-choices-q) ｜ [再判定の前から物品の候補がなかったのか、Qwenが採用しなかったのか](../questions.md#trial-loss-q) ｜ [Qwenの出力が4,096トークンより短いのに打ち切られたのはなぜか](../questions.md#trial-caps-q) ｜ [連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか](../questions.md#trial-matrix) ｜ [同じ候補、同じ指示文を送ったとき、QwenとGemmaは同じ枠を採用するか](../questions.md#trial-same) ｜ [Gemmaで再判定する場合、両モデルの候補にDINOを追加する効果は場面で変わるか](../questions.md#trial-dino-g) ｜ [Gemmaで選び直したグラフで、後から所在や中身を検索できたか](../questions.md#trial-search-g) ｜ [連続撮影で一度でも物品を拾えた割合はどう変わるか](../questions.md#series-recall) ｜ [位置は合うのに消しゴムやケーブルを名前で探せないのはなぜか](../questions.md#series-label) ｜ [物品と収納先の両方を検出しても関係を誤る原因は何か](../questions.md#series-parent) ｜ [収納の一覧が空のとき、本当に空か調査が不足かを区別できるか](../questions.md#series-query) ｜ [何を総当たりしていて、独立の試行はいくつか](../questions.md#grid)

<a id="diagram-gemma"></a>

## 連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する

**再集計**　[Gemma単体で物品の位置が合っても、正しい収納関係が残らない理由](../../reproduce/inventory/diagram-trials/G/README.md)

**Gemmaの直接生成と親の誤り**　388区間中246区間で位置、174区間で名前も一致。3,308本の関係を出したが、正しい物品と親の関係は0件。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/G/README.md?plain=1#L5-L5)

物品と撮影回の組での比較、コマ単位の正解側からの追跡、予測した関係の両端からの追跡を使い分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/diagram-trials/G/calls.tsv.gz](../../reproduce/inventory/diagram-trials/G/calls.tsv.gz)|576|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/diagram-trials/G/caption-names.tsv](../../reproduce/inventory/diagram-trials/G/caption-names.tsv)|18|`condition scene title exposures usable failed mentions frames_with_name distinct_names`|
|[inventory/diagram-trials/G/captions.tsv](../../reproduce/inventory/diagram-trials/G/captions.tsv)|18|`condition scene title frames valid truncated invalid upstream replies seconds nonempty with_edges nodes edges`|
|[inventory/diagram-trials/G/diagnosis.json.gz](../../reproduce/inventory/diagram-trials/G/diagnosis.json.gz)|-|`-`|
|[inventory/diagram-trials/G/edge-frames.tsv.gz](../../reproduce/inventory/diagram-trials/G/edge-frames.tsv.gz)|1728|`condition scene frame ms status valid proposals proposal_containers edges conflicts item container place item_hit container_hit place_hit`|
|[inventory/diagram-trials/G/edge-losses.tsv](../../reproduce/inventory/diagram-trials/G/edge-losses.tsv)|54|`condition scene title expected both unavailable item_missing parent_missing no_link reversed wrong_relation conflict correct`|
|[inventory/diagram-trials/G/edge-outputs.tsv.gz](../../reproduce/inventory/diagram-trials/G/edge-outputs.tsv.gz)|3638|`condition scene frame ms number subject predicate target parent_link src_label dst_label src_gold dst_gold src_role dst_role status`|
|[inventory/diagram-trials/G/edge-sources.tsv](../../reproduce/inventory/diagram-trials/G/edge-sources.tsv)|54|`condition scene title valid proposals containers_out container container_hit place place_hit item item_hit conflicts edges parent_edges neither …`|
|[inventory/diagram-trials/G/edge-targets.tsv.gz](../../reproduce/inventory/diagram-trials/G/edge-targets.tsv.gz)|27936|`condition scene frame ms reference name expected parent parent_role parent_name subject target forward backward parent_choices status`|
|[inventory/diagram-trials/G/flags.tsv.gz](../../reproduce/inventory/diagram-trials/G/flags.tsv.gz)|576|`run task mode condition model output status rule floor chars first remaining result group attempt`|
|[inventory/diagram-trials/G/frames.tsv.gz](../../reproduce/inventory/diagram-trials/G/frames.tsv.gz)|576|`condition scene frame ms status kind valid nodes edges caption_chars seconds attempt image`|
|[inventory/diagram-trials/G/graphs.tsv](../../reproduce/inventory/diagram-trials/G/graphs.tsv)|54|`condition scene title frames valid truncated invalid upstream replies seconds nonempty with_edges nodes edges unavailable miss …`|
|[inventory/diagram-trials/G/matches.jsonl.gz](../../reproduce/inventory/diagram-trials/G/matches.jsonl.gz)|5514|`condition event_id frame_id kind reference track`|
|[inventory/diagram-trials/G/mentions.tsv.gz](../../reproduce/inventory/diagram-trials/G/mentions.tsv.gz)|4656|`condition scene frame object name status available mention`|
|[inventory/diagram-trials/G/messages.tsv](../../reproduce/inventory/diagram-trials/G/messages.tsv)|2|`condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s …`|
|[inventory/diagram-trials/G/pairs.tsv](../../reproduce/inventory/diagram-trials/G/pairs.tsv)|90|`first second scope metric intervals exposures both left right neither`|
|[inventory/diagram-trials/G/predictions.jsonl.gz](../../reproduce/inventory/diagram-trials/G/predictions.jsonl.gz)|576|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/diagram-trials/G/queries.jsonl.gz](../../reproduce/inventory/diagram-trials/G/queries.jsonl.gz)|560|`at_ms candidates diagnosis expected family gate limitation method ok prefix query_id required scene state state_match`|
|[inventory/diagram-trials/G/questions.tsv](../../reproduce/inventory/diagram-trials/G/questions.tsv)|160|`method query scene family ms text expected gate state strict diagnosis limitation list_type candidates target top3 …`|
|[inventory/diagram-trials/G/responses.jsonl.gz](../../reproduce/inventory/diagram-trials/G/responses.jsonl.gz)|576|`attempt payload raw request run task`|
|[inventory/diagram-trials/G/search-pairs.tsv](../../reproduce/inventory/diagram-trials/G/search-pairs.tsv)|165|`first second family questions joint both first_only second_only neither only_first_ready only_second_ready neither_ready`|
|[inventory/diagram-trials/G/search.tsv](../../reproduce/inventory/diagram-trials/G/search.tsv)|10|`method questions ready unavailable strict unknown locations top1 top3 contents_ready contents_exact contents_tp contents_fp contents_fn recursive_ready recursive_exact …`|
|[inventory/diagram-trials/G/stage.json](../../reproduce/inventory/diagram-trials/G/stage.json)|-|`-`|
|[inventory/diagram-trials/G/tasks.tsv](../../reproduce/inventory/diagram-trials/G/tasks.tsv)|576|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/diagram-trials/G/windows.tsv.gz](../../reproduce/inventory/diagram-trials/G/windows.tsv.gz)|606|`condition scene stage unit object name group visible_frames usable_frames failed_frames matched_frames status found named both edge …`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`diagram-gemma-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/G/README.md?plain=1#L9-L13)|同じ388区間を対照にする|3|[主資料 README.md](../../reproduce/inventory/diagram-trials/G/README.md)|
|[`diagram-gemma-L24`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/G/README.md?plain=1#L24-L31)|物品から親にたどれなくなった場所|6|[主資料 README.md](../../reproduce/inventory/diagram-trials/G/README.md)|

</details>

**分析の問い**　[Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [親子や主語・目的語が逆になる原因は何か](../questions.md#direction) ｜ [箱と中身が両方見つかっても矢印が逆になるか](../questions.md#diagram-arrow) ｜ [合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか](../questions.md#trial-q) ｜ [DINOとQwenは合成図で同じ物品を見つけているか](../questions.md#trial-pair) ｜ [説明文に物品名が含まれることと、特定の場所を指せることはどの程度違うか](../questions.md#trial-words) ｜ [検索で一致しなかったのは、必要なコマの処理失敗が原因か](../questions.md#trial-gate) ｜ [同じ288枚でGemmaとQwenのどちらがどの場面の物品を拾えたか](../questions.md#trial-g) ｜ [Qwenが見つけた物をGemmaもすべて見つけたか](../questions.md#trial-overlap) ｜ [3,308本の関係を出しても、なぜ正しい親子関係が残らなかったのか](../questions.md#trial-edges) ｜ [物品を見つけても、収納先の枠がなくて関係をつなげない例は多いか](../questions.md#trial-parent) ｜ [QwenとGemmaの枠にDINOの枠を追加すると、Qwenは物品を多く見つけるか](../questions.md#trial-dino-q) ｜ [DINOの枠は何枚で増え、Qwenは物品と親の枠を残せたか](../questions.md#trial-choices-q) ｜ [再判定の前から物品の候補がなかったのか、Qwenが採用しなかったのか](../questions.md#trial-loss-q) ｜ [Qwenの再判定で親子関係が正しくても物品名が違う例はあるか](../questions.md#trial-r4-q) ｜ [Qwenの出力が4,096トークンより短いのに打ち切られたのはなぜか](../questions.md#trial-caps-q) ｜ [連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか](../questions.md#trial-matrix) ｜ [同じ候補、同じ指示文を送ったとき、QwenとGemmaは同じ枠を採用するか](../questions.md#trial-same) ｜ [Gemmaで再判定する場合、両モデルの候補にDINOを追加する効果は場面で変わるか](../questions.md#trial-dino-g) ｜ [正しい収納先への辺があるのに、どの箱に入っているかを決められないことがあるか](../questions.md#trial-conflict) ｜ [Gemmaで選び直したグラフで、後から所在や中身を検索できたか](../questions.md#trial-search-g) ｜ [連続撮影で一度でも物品を拾えた割合はどう変わるか](../questions.md#series-recall) ｜ [位置は合うのに消しゴムやケーブルを名前で探せないのはなぜか](../questions.md#series-label) ｜ [物品と収納先の両方を検出しても関係を誤る原因は何か](../questions.md#series-parent)

<a id="diagram-verify-q"></a>

## 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品

**再集計**　[Qwenで候補を選び直すとき、DINOを足すと何が変わるか](../../reproduce/inventory/diagram-trials/verifyQ/README.md)

**候補をQwenで選び直した場合**　388区間のうち、DINOの追加で位置一致は244から245、名前まで一致は178から147へ。共通コマに限ると名前一致は149と147。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/verifyQ/README.md?plain=1#L5-L5)

合成図288枚。候補の変化をコマごとに対応させ、全388区間と、両方で処理できたコマだけを使う結果を分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/diagram-trials/verifyQ/additional.tsv](../../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)|288|`scene frame ms first second category new_boxes status_a offered_a outcome_a kept_a seconds_a overlap_a pair_a hit_a named_a …`|
|[inventory/diagram-trials/verifyQ/availability.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/availability.tsv.gz)|18624|`condition scene frame ms reference parent offered parent_offered both_possible kept both_kept matched both edge reason`|
|[inventory/diagram-trials/verifyQ/budgets.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/budgets.tsv.gz)|862|`condition task server attempt prompt generated total maximum context available finish outcome limit seconds`|
|[inventory/diagram-trials/verifyQ/calls.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/calls.tsv.gz)|862|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/diagram-trials/verifyQ/candidate-groups.tsv](../../reproduce/inventory/diagram-trials/verifyQ/candidate-groups.tsv)|64|`condition scene band frames calls blocked empty truncated invalid seconds submitted offered dino kept renamed dino_kept …`|
|[inventory/diagram-trials/verifyQ/candidate-losses.tsv](../../reproduce/inventory/diagram-trials/verifyQ/candidate-losses.tsv)|36|`condition scene objects upstream_failed empty no_overlap generation_failed dropped unassigned wrong_name named both_possible both_kept both edge`|
|[inventory/diagram-trials/verifyQ/caption-names.tsv](../../reproduce/inventory/diagram-trials/verifyQ/caption-names.tsv)|18|`condition scene title exposures usable failed mentions frames_with_name distinct_names`|
|[inventory/diagram-trials/verifyQ/captions.tsv](../../reproduce/inventory/diagram-trials/verifyQ/captions.tsv)|18|`condition scene title frames valid truncated invalid upstream replies seconds nonempty with_edges nodes edges`|
|[inventory/diagram-trials/verifyQ/diagnosis.json.gz](../../reproduce/inventory/diagram-trials/verifyQ/diagnosis.json.gz)|-|`-`|
|[inventory/diagram-trials/verifyQ/dino-effect.tsv](../../reproduce/inventory/diagram-trials/verifyQ/dino-effect.tsv)|4|`category frames extra calls_a failed_a seconds_a overlap_a pair_a hit_a named_a both_a edge_a calls_b failed_b seconds_b overlap_b …`|
|[inventory/diagram-trials/verifyQ/dino-scenes.tsv](../../reproduce/inventory/diagram-trials/verifyQ/dino-scenes.tsv)|27|`metric scene intervals joint all_a all_b all_diff joint_a joint_b joint_diff exclusive_a exclusive_b`|
|[inventory/diagram-trials/verifyQ/dino-windows.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/dino-windows.tsv.gz)|1164|`scene segment reference metric exposures common all_a joint_a exclusive_a hits_a shared_hits_a all_b joint_b exclusive_b hits_b shared_hits_b`|
|[inventory/diagram-trials/verifyQ/edge-frames.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/edge-frames.tsv.gz)|1152|`condition scene frame ms status valid proposals proposal_containers edges conflicts item container place item_hit container_hit place_hit`|
|[inventory/diagram-trials/verifyQ/edge-losses.tsv](../../reproduce/inventory/diagram-trials/verifyQ/edge-losses.tsv)|90|`condition scene title expected both unavailable item_missing parent_missing no_link reversed wrong_relation conflict correct`|
|[inventory/diagram-trials/verifyQ/edge-outputs.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/edge-outputs.tsv.gz)|7929|`condition scene frame ms number subject predicate target parent_link src_label dst_label src_gold dst_gold src_role dst_role status`|
|[inventory/diagram-trials/verifyQ/edge-sources.tsv](../../reproduce/inventory/diagram-trials/verifyQ/edge-sources.tsv)|90|`condition scene title valid proposals containers_out container container_hit place place_hit item item_hit conflicts edges parent_edges neither …`|
|[inventory/diagram-trials/verifyQ/edge-targets.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/edge-targets.tsv.gz)|18624|`condition scene frame ms reference name expected parent parent_role parent_name subject target forward backward parent_choices status`|
|[inventory/diagram-trials/verifyQ/flags.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/flags.tsv.gz)|862|`run task mode condition model output status rule floor chars first remaining result group attempt`|
|[inventory/diagram-trials/verifyQ/frames.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/frames.tsv.gz)|1152|`condition scene frame ms status kind valid nodes edges caption_chars seconds attempt image`|
|[inventory/diagram-trials/verifyQ/graphs.tsv](../../reproduce/inventory/diagram-trials/verifyQ/graphs.tsv)|90|`condition scene title frames valid truncated invalid upstream replies seconds nonempty with_edges nodes edges unavailable miss …`|
|[inventory/diagram-trials/verifyQ/limits.tsv](../../reproduce/inventory/diagram-trials/verifyQ/limits.tsv)|4|`condition calls max_prompt max_generation fit_below_max truncated output context both seconds context_seconds`|
|[inventory/diagram-trials/verifyQ/matches.jsonl.gz](../../reproduce/inventory/diagram-trials/verifyQ/matches.jsonl.gz)|16597|`condition event_id frame_id kind reference track`|
|[inventory/diagram-trials/verifyQ/messages.tsv](../../reproduce/inventory/diagram-trials/verifyQ/messages.tsv)|4|`condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s …`|
|[inventory/diagram-trials/verifyQ/offers.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/offers.tsv.gz)|1152|`condition scene frame ms status failed offered submitted dino band objects overlap pair outcome kept renamed …`|
|[inventory/diagram-trials/verifyQ/pairs.tsv](../../reproduce/inventory/diagram-trials/verifyQ/pairs.tsv)|270|`first second scope metric intervals exposures both left right neither`|
|[inventory/diagram-trials/verifyQ/predictions.jsonl.gz](../../reproduce/inventory/diagram-trials/verifyQ/predictions.jsonl.gz)|1152|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/diagram-trials/verifyQ/queries.jsonl.gz](../../reproduce/inventory/diagram-trials/verifyQ/queries.jsonl.gz)|1920|`all_required_matched at_ms candidates diagnosis expected family gate limitation method ok prefix query_id required scene state state_match …`|
|[inventory/diagram-trials/verifyQ/questions.tsv](../../reproduce/inventory/diagram-trials/verifyQ/questions.tsv)|320|`method query scene family ms text expected gate state strict diagnosis limitation list_type candidates target top3 …`|
|[inventory/diagram-trials/verifyQ/responses.jsonl.gz](../../reproduce/inventory/diagram-trials/verifyQ/responses.jsonl.gz)|862|`attempt payload raw request run task`|
|[inventory/diagram-trials/verifyQ/search-pairs.tsv](../../reproduce/inventory/diagram-trials/verifyQ/search-pairs.tsv)|495|`first second family questions joint both first_only second_only neither only_first_ready only_second_ready neither_ready`|
|[inventory/diagram-trials/verifyQ/search.tsv](../../reproduce/inventory/diagram-trials/verifyQ/search.tsv)|14|`method questions ready unavailable strict unknown locations top1 top3 contents_ready contents_exact contents_tp contents_fp contents_fn recursive_ready recursive_exact …`|
|[inventory/diagram-trials/verifyQ/stage.json](../../reproduce/inventory/diagram-trials/verifyQ/stage.json)|-|`-`|
|[inventory/diagram-trials/verifyQ/tasks.tsv](../../reproduce/inventory/diagram-trials/verifyQ/tasks.tsv)|1152|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/diagram-trials/verifyQ/windows.tsv.gz](../../reproduce/inventory/diagram-trials/verifyQ/windows.tsv.gz)|2424|`condition scene stage unit object name group visible_frames usable_frames failed_frames matched_frames status found named both edge …`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`diagram-verify-q-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/verifyQ/README.md?plain=1#L11-L16)|何をQwenに渡したか|4|[主資料 README.md](../../reproduce/inventory/diagram-trials/verifyQ/README.md)|
|[`diagram-verify-q-L24`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/verifyQ/README.md?plain=1#L24-L29)|どのコマを含めると差が出るか|4|[主資料 README.md](../../reproduce/inventory/diagram-trials/verifyQ/README.md)|
|[`diagram-verify-q-L39`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/verifyQ/README.md?plain=1#L39-L44)|どの段階で親子関係を失ったか|4|[主資料 README.md](../../reproduce/inventory/diagram-trials/verifyQ/README.md)|

</details>

**分析の問い**　[Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [親子や主語・目的語が逆になる原因は何か](../questions.md#direction) ｜ [関係を全ペアに聞かずに計算を減らせるか](../questions.md#budget) ｜ [直接生成が打ち切られた画像をDINOの候補で再判定すると、物体を記録できるか](../questions.md#after-cut-r3) ｜ [DINOで候補を出して回答を得ても、探す品物の位置や名前は合うか](../questions.md#after-cut-item) ｜ [直接生成が途中で止まった合成図では、DINOの検出しきい値を下げると何が変わるか](../questions.md#after-cut-low) ｜ [出力の枠が短いとき、文脈を使い切ったとき、文字列を繰り返したときをどう区別するか](../questions.md#limit-context) ｜ [DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか](../questions.md#refine-photo) ｜ [DINOとQwenは合成図で同じ物品を見つけているか](../questions.md#trial-pair) ｜ [検索で一致しなかったのは、必要なコマの処理失敗が原因か](../questions.md#trial-gate) ｜ [Qwenが見つけた物をGemmaもすべて見つけたか](../questions.md#trial-overlap) ｜ [物品を見つけても、収納先の枠がなくて関係をつなげない例は多いか](../questions.md#trial-parent) ｜ [QwenとGemmaの枠にDINOの枠を追加すると、Qwenは物品を多く見つけるか](../questions.md#trial-dino-q) ｜ [DINOの枠は何枚で増え、Qwenは物品と親の枠を残せたか](../questions.md#trial-choices-q) ｜ [再判定の前から物品の候補がなかったのか、Qwenが採用しなかったのか](../questions.md#trial-loss-q) ｜ [Qwenの再判定で親子関係が正しくても物品名が違う例はあるか](../questions.md#trial-r4-q) ｜ [Qwenの出力が4,096トークンより短いのに打ち切られたのはなぜか](../questions.md#trial-caps-q) ｜ [連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか](../questions.md#trial-matrix) ｜ [同じ候補、同じ指示文を送ったとき、QwenとGemmaは同じ枠を採用するか](../questions.md#trial-same) ｜ [Gemmaで再判定する場合、両モデルの候補にDINOを追加する効果は場面で変わるか](../questions.md#trial-dino-g) ｜ [正しい収納先への辺があるのに、どの箱に入っているかを決められないことがあるか](../questions.md#trial-conflict) ｜ [Gemmaで選び直したグラフで、後から所在や中身を検索できたか](../questions.md#trial-search-g) ｜ [物品と収納先の両方を検出しても関係を誤る原因は何か](../questions.md#series-parent)

<a id="diagram-verify-g"></a>

## 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する

**再集計**　[候補の作り方、最後に選ぶモデル、親子関係の失敗を比較する](../../reproduce/inventory/diagram-trials/verifyG/README.md)

**合成図での発見と収納先検索**　388区間で位置一致は最大250区間、名前も一致したものは最大178区間。グラフ14方式で80問のうち厳密一致は0問。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/verifyG/README.md?plain=1#L5-L5)

位置・名前は同じ物品と撮影回の388区間、親の競合は物品とコマ、質問は80問。実写での成績とは分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/diagram-trials/verifyG/additional.tsv](../../reproduce/inventory/diagram-trials/verifyG/additional.tsv)|288|`scene frame ms first second category new_boxes status_a offered_a outcome_a kept_a seconds_a overlap_a pair_a hit_a named_a …`|
|[inventory/diagram-trials/verifyG/availability.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/availability.tsv.gz)|18624|`condition scene frame ms reference parent offered parent_offered both_possible kept both_kept matched both edge reason`|
|[inventory/diagram-trials/verifyG/budgets.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/budgets.tsv.gz)|899|`condition task server attempt prompt generated total maximum context available finish outcome limit seconds`|
|[inventory/diagram-trials/verifyG/calls.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/calls.tsv.gz)|899|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/diagram-trials/verifyG/candidate-groups.tsv](../../reproduce/inventory/diagram-trials/verifyG/candidate-groups.tsv)|64|`condition scene band frames calls blocked empty truncated invalid seconds submitted offered dino kept renamed dino_kept …`|
|[inventory/diagram-trials/verifyG/candidate-losses.tsv](../../reproduce/inventory/diagram-trials/verifyG/candidate-losses.tsv)|36|`condition scene objects upstream_failed empty no_overlap generation_failed dropped unassigned wrong_name named both_possible both_kept both edge`|
|[inventory/diagram-trials/verifyG/caption-names.tsv](../../reproduce/inventory/diagram-trials/verifyG/caption-names.tsv)|18|`condition scene title exposures usable failed mentions frames_with_name distinct_names`|
|[inventory/diagram-trials/verifyG/captions.tsv](../../reproduce/inventory/diagram-trials/verifyG/captions.tsv)|18|`condition scene title frames valid truncated invalid upstream replies seconds nonempty with_edges nodes edges`|
|[inventory/diagram-trials/verifyG/diagnosis.json.gz](../../reproduce/inventory/diagram-trials/verifyG/diagnosis.json.gz)|-|`-`|
|[inventory/diagram-trials/verifyG/dino-effect.tsv](../../reproduce/inventory/diagram-trials/verifyG/dino-effect.tsv)|4|`category frames extra calls_a failed_a seconds_a overlap_a pair_a hit_a named_a both_a edge_a calls_b failed_b seconds_b overlap_b …`|
|[inventory/diagram-trials/verifyG/dino-scenes.tsv](../../reproduce/inventory/diagram-trials/verifyG/dino-scenes.tsv)|27|`metric scene intervals joint all_a all_b all_diff joint_a joint_b joint_diff exclusive_a exclusive_b`|
|[inventory/diagram-trials/verifyG/dino-windows.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/dino-windows.tsv.gz)|1164|`scene segment reference metric exposures common all_a joint_a exclusive_a hits_a shared_hits_a all_b joint_b exclusive_b hits_b shared_hits_b`|
|[inventory/diagram-trials/verifyG/edge-frames.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/edge-frames.tsv.gz)|1152|`condition scene frame ms status valid proposals proposal_containers edges conflicts item container place item_hit container_hit place_hit`|
|[inventory/diagram-trials/verifyG/edge-losses.tsv](../../reproduce/inventory/diagram-trials/verifyG/edge-losses.tsv)|126|`condition scene title expected both unavailable item_missing parent_missing no_link reversed wrong_relation conflict correct`|
|[inventory/diagram-trials/verifyG/edge-outputs.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/edge-outputs.tsv.gz)|10794|`condition scene frame ms number subject predicate target parent_link src_label dst_label src_gold dst_gold src_role dst_role status`|
|[inventory/diagram-trials/verifyG/edge-sources.tsv](../../reproduce/inventory/diagram-trials/verifyG/edge-sources.tsv)|126|`condition scene title valid proposals containers_out container container_hit place place_hit item item_hit conflicts edges parent_edges neither …`|
|[inventory/diagram-trials/verifyG/edge-targets.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/edge-targets.tsv.gz)|18624|`condition scene frame ms reference name expected parent parent_role parent_name subject target forward backward parent_choices status`|
|[inventory/diagram-trials/verifyG/flags.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/flags.tsv.gz)|899|`run task mode condition model output status rule floor chars first remaining result group attempt`|
|[inventory/diagram-trials/verifyG/frames.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/frames.tsv.gz)|1152|`condition scene frame ms status kind valid nodes edges caption_chars seconds attempt image`|
|[inventory/diagram-trials/verifyG/graphs.tsv](../../reproduce/inventory/diagram-trials/verifyG/graphs.tsv)|126|`condition scene title frames valid truncated invalid upstream replies seconds nonempty with_edges nodes edges unavailable miss …`|
|[inventory/diagram-trials/verifyG/limits.tsv](../../reproduce/inventory/diagram-trials/verifyG/limits.tsv)|4|`condition calls max_prompt max_generation fit_below_max truncated output context both seconds context_seconds`|
|[inventory/diagram-trials/verifyG/matches.jsonl.gz](../../reproduce/inventory/diagram-trials/verifyG/matches.jsonl.gz)|17284|`condition event_id frame_id iou kind kind_match named predicted_name reference text track`|
|[inventory/diagram-trials/verifyG/messages.tsv](../../reproduce/inventory/diagram-trials/verifyG/messages.tsv)|4|`condition tasks calls images upstream_failed no_candidates truncated invalid description empty nodes edges call_s prompt_s generate_s other_s …`|
|[inventory/diagram-trials/verifyG/offers.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/offers.tsv.gz)|1152|`condition scene frame ms status failed offered submitted dino band objects overlap pair outcome kept renamed …`|
|[inventory/diagram-trials/verifyG/pairs.tsv](../../reproduce/inventory/diagram-trials/verifyG/pairs.tsv)|546|`first second scope metric intervals exposures both left right neither`|
|[inventory/diagram-trials/verifyG/predictions.jsonl.gz](../../reproduce/inventory/diagram-trials/verifyG/predictions.jsonl.gz)|1152|`clip_id condition edges frame_id id nodes outcome run_id schema_version sha256 source_ref t_ms task_id text time_s`|
|[inventory/diagram-trials/verifyG/queries.jsonl.gz](../../reproduce/inventory/diagram-trials/verifyG/queries.jsonl.gz)|1920|`all_required_matched at_ms candidates diagnosis expected family gate limitation method ok prefix query_id required scene state state_match …`|
|[inventory/diagram-trials/verifyG/questions.tsv](../../reproduce/inventory/diagram-trials/verifyG/questions.tsv)|320|`method query scene family ms text expected gate state strict diagnosis limitation list_type candidates target top3 …`|
|[inventory/diagram-trials/verifyG/responses.jsonl.gz](../../reproduce/inventory/diagram-trials/verifyG/responses.jsonl.gz)|899|`attempt payload raw request run task`|
|[inventory/diagram-trials/verifyG/same-candidates.tsv](../../reproduce/inventory/diagram-trials/verifyG/same-candidates.tsv)|27|`pool scene frames upstream empty calls joint q_valid_only g_valid_only both_failed offered comparable both q_only g_only neither …`|
|[inventory/diagram-trials/verifyG/same-frames.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/same-frames.tsv.gz)|864|`pool scene frame ms q g branch offered comparable both q_only g_only neither same_label same_kind q_edges …`|
|[inventory/diagram-trials/verifyG/search-pairs.tsv](../../reproduce/inventory/diagram-trials/verifyG/search-pairs.tsv)|1001|`first second family questions joint both first_only second_only neither only_first_ready only_second_ready neither_ready`|
|[inventory/diagram-trials/verifyG/search.tsv](../../reproduce/inventory/diagram-trials/verifyG/search.tsv)|18|`method questions ready unavailable strict unknown locations top1 top3 contents_ready contents_exact contents_tp contents_fp contents_fn recursive_ready recursive_exact …`|
|[inventory/diagram-trials/verifyG/stage.json](../../reproduce/inventory/diagram-trials/verifyG/stage.json)|-|`-`|
|[inventory/diagram-trials/verifyG/tasks.tsv](../../reproduce/inventory/diagram-trials/verifyG/tasks.tsv)|1152|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/diagram-trials/verifyG/windows.tsv.gz](../../reproduce/inventory/diagram-trials/verifyG/windows.tsv.gz)|2424|`condition scene stage unit object name group visible_frames usable_frames failed_frames matched_frames status found named both edge …`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`diagram-verify-g-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/verifyG/README.md?plain=1#L11-L26)|何をそろえて比較したか|14|[主資料 README.md](../../reproduce/inventory/diagram-trials/verifyG/README.md)|
|[`diagram-verify-g-L40`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/verifyG/README.md?plain=1#L40-L48)|両モデルの候補にDINOを足す場合|7|[主資料 README.md](../../reproduce/inventory/diagram-trials/verifyG/README.md)|
|[`diagram-verify-g-L56`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/verifyG/README.md?plain=1#L56-L60)|最後に選ぶモデルだけを変えた場合|3|[主資料 README.md](../../reproduce/inventory/diagram-trials/verifyG/README.md)|

</details>

**分析の問い**　[Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models) ｜ [親子や主語・目的語が逆になる原因は何か](../questions.md#direction) ｜ [まったく同じ画像と要求を再送したら、応答も再現されるか](../questions.md#direct-repeat) ｜ [直接生成が打ち切られた画像をDINOの候補で再判定すると、物体を記録できるか](../questions.md#after-cut-r3) ｜ [DINOで候補を出して回答を得ても、探す品物の位置や名前は合うか](../questions.md#after-cut-item) ｜ [直接生成が途中で止まった合成図では、DINOの検出しきい値を下げると何が変わるか](../questions.md#after-cut-low) ｜ [出力の枠が短いとき、文脈を使い切ったとき、文字列を繰り返したときをどう区別するか](../questions.md#limit-context) ｜ [グラフの打ち切りで、DINOを併用しても次の再判定に進めないのは何枚か](../questions.md#tum-both-ready) ｜ [合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか](../questions.md#trial-q) ｜ [DINOとQwenは合成図で同じ物品を見つけているか](../questions.md#trial-pair) ｜ [検索で一致しなかったのは、必要なコマの処理失敗が原因か](../questions.md#trial-gate) ｜ [同じ288枚でGemmaとQwenのどちらがどの場面の物品を拾えたか](../questions.md#trial-g) ｜ [QwenとGemmaの枠にDINOの枠を追加すると、Qwenは物品を多く見つけるか](../questions.md#trial-dino-q) ｜ [DINOの枠は何枚で増え、Qwenは物品と親の枠を残せたか](../questions.md#trial-choices-q) ｜ [Qwenの再判定で親子関係が正しくても物品名が違う例はあるか](../questions.md#trial-r4-q) ｜ [3Dの棚、箱、部屋、机などで、最初の候補に目当ての物品が来る方式はどれか](../questions.md#view-top) ｜ [3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか](../questions.md#view-blocked) ｜ [物品が1位で見つかるのに、部屋から収納先までの完全な経路が出ないのはなぜか](../questions.md#view-path) ｜ [最上位の部屋を除き、机や箱などの直接の収納先だけなら分かるか](../questions.md#view-parent) ｜ [最後に直接見えた時点と、それより前の正しい物品の画像を区別できるか](../questions.md#view-last) ｜ [別の角度から撮影したのに、再判定がほとんど動かなかった条件はあるか](../questions.md#camera-blocked) ｜ [連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか](../questions.md#trial-matrix) ｜ [同じ候補、同じ指示文を送ったとき、QwenとGemmaは同じ枠を採用するか](../questions.md#trial-same) ｜ [Gemmaで再判定する場合、両モデルの候補にDINOを追加する効果は場面で変わるか](../questions.md#trial-dino-g) ｜ [正しい収納先への辺があるのに、どの箱に入っているかを決められないことがあるか](../questions.md#trial-conflict) ｜ [Gemmaで選び直したグラフで、後から所在や中身を検索できたか](../questions.md#trial-search-g) ｜ [連続撮影で一度でも物品を拾えた割合はどう変わるか](../questions.md#series-recall) ｜ [物品と収納先の両方を検出しても関係を誤る原因は何か](../questions.md#series-parent)

<a id="render-refine"></a>

## 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する

**再集計**　[3Dの8場面で、検出できた物品を後から探せるか](../../reproduce/inventory/render-v1/refine/README.md)

**3Dの物品と収納先を14方式で比較**　120問で1位の物品一致は最大14問。DINOのしきい値を下げると位置一致は761から1,193、1位の物品一致は11から7へ変化。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/refine/README.md?plain=1#L5-L5)

同じ質問、時点、索引、表現で比較。追撮した54枚は含めず、物品一致と完全な経路を区別する。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/render-v1/refine/assessments.jsonl.gz](../../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)|15360|`candidates clip condition exact_1 exact_3 failed form id item_1 item_3 last_pixel_time level proposed state task when_1 …`|
|[inventory/render-v1/refine/calls.tsv](../../reproduce/inventory/render-v1/refine/calls.tsv)|72|`condition scene frames blocked empty_input calls empty_answer with_nodes truncated invalid offered dino kept seconds`|
|[inventory/render-v1/refine/complete.json](../../reproduce/inventory/render-v1/refine/complete.json)|-|`-`|
|[inventory/render-v1/refine/frames.tsv.gz](../../reproduce/inventory/render-v1/refine/frames.tsv.gz)|2016|`condition scene clip frame time outcome nodes links problems`|
|[inventory/render-v1/refine/losses.tsv](../../reproduce/inventory/render-v1/refine/losses.tsv)|126|`condition scene questions not_visible processing missed category masked_ancestor missing_ancestor relation not_ranked below_three below_first correct`|
|[inventory/render-v1/refine/matches.jsonl.gz](../../reproduce/inventory/render-v1/refine/matches.jsonl.gz)|1296|`breakdown condition counts details leftovers meta outcome ready run source_ref source_task`|
|[inventory/render-v1/refine/observation-pairs.tsv.gz](../../reproduce/inventory/render-v1/refine/observation-pairs.tsv.gz)|33124|`scene role metric a b denominator n both only_a only_b neither b_minus_a`|
|[inventory/render-v1/refine/observations.tsv](../../reproduce/inventory/render-v1/refine/observations.tsv)|2548|`scene role metric condition visible eligible hits instances ever_hit`|
|[inventory/render-v1/refine/outcomes.tsv](../../reproduce/inventory/render-v1/refine/outcomes.tsv)|126|`scene condition frames valid empty with_nodes with_links upstream truncated invalid nodes links`|
|[inventory/render-v1/refine/pairs.tsv.gz](../../reproduce/inventory/render-v1/refine/pairs.tsv.gz)|65520|`scene form level group a b metric n both only_a only_b neither b_minus_a`|
|[inventory/render-v1/refine/parent-queries.tsv.gz](../../reproduce/inventory/render-v1/refine/parent-queries.tsv.gz)|3360|`mode condition scene query has_item has_parent has_inner has_room has_all right_parent right_inner right_all`|
|[inventory/render-v1/refine/parent-scope.tsv](../../reproduce/inventory/render-v1/refine/parent-scope.tsv)|252|`mode condition scene questions has_item has_parent has_inner has_room has_all right_parent right_inner right_all`|
|[inventory/render-v1/refine/paths.tsv.gz](../../reproduce/inventory/render-v1/refine/paths.tsv.gz)|1680|`condition scene clip query task at last targets frames failed possible_mask visible processed box kind complete_masks …`|
|[inventory/render-v1/refine/plan.json](../../reproduce/inventory/render-v1/refine/plan.json)|-|`-`|
|[inventory/render-v1/refine/prerequisites.tsv](../../reproduce/inventory/render-v1/refine/prerequisites.tsv)|126|`condition scene questions possible_mask visible processed box kind complete_masks all_boxes valid_path ranked top3 top1 any_when item_1 …`|
|[inventory/render-v1/refine/protocol.json](../../reproduce/inventory/render-v1/refine/protocol.json)|-|`-`|
|[inventory/render-v1/refine/questions.tsv.gz](../../reproduce/inventory/render-v1/refine/questions.tsv.gz)|26880|`condition form level id task scene state failed_frames proposed item_1 item_3 when_1 when_3 exact_1 exact_3 offered …`|
|[inventory/render-v1/refine/requests.jsonl.gz](../../reproduce/inventory/render-v1/refine/requests.jsonl.gz)|1152|`attempt branch clip condition dino edges frame kept offered outcome scene seconds time`|
|[inventory/render-v1/refine/requests.tsv.gz](../../reproduce/inventory/render-v1/refine/requests.tsv.gz)|1152|`attempt branch clip condition dino edges frame kept offered outcome scene seconds time`|
|[inventory/render-v1/refine/scenes.json.gz](../../reproduce/inventory/render-v1/refine/scenes.json.gz)|-|`-`|
|[inventory/render-v1/refine/score.json](../../reproduce/inventory/render-v1/refine/score.json)|-|`-`|
|[inventory/render-v1/refine/summary.json](../../reproduce/inventory/render-v1/refine/summary.json)|-|`-`|
|[inventory/render-v1/refine/summary.tsv](../../reproduce/inventory/render-v1/refine/summary.tsv)|4032|`scene form level group condition n item_1 item_3 when_1 when_3 exact_1 exact_3 offered upstream unavailable unknown …`|
|[inventory/render-v1/refine/view.html](../../reproduce/inventory/render-v1/refine/view.html)|-|`-`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`render-refine-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/refine/README.md?plain=1#L9-L17)|何を知るためにどの表を使うか|7|[主資料 README.md](../../reproduce/inventory/render-v1/refine/README.md)|
|[`render-refine-L23`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/refine/README.md?plain=1#L23-L38)|同じ物品の位置・識別と順位|14|[主資料 README.md](../../reproduce/inventory/render-v1/refine/README.md)|

</details>

**関連文書**

- [3D画像で検出・検索・収納の経路を追試する](../../reproduce/RENDER_REFINEMENT.md)　`RENDER_REFINEMENT.md`

**分析の問い**　[棚の何段目にどの瓶や容器があるか](../questions.md#shelf) ｜ [箱に多数の物が重なっていても、何個どこにあるか](../questions.md#crowded) ｜ [部屋のどこに何があり、移動したか](../questions.md#room) ｜ [雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [本棚で書名、巻号、右隣の本まで探せるか](../questions.md#books) ｜ [倉庫のコンテナと中身をどこまで記録できるか](../questions.md#warehouse) ｜ [どの箱に何が入っているか、似た箱を区別できるか](../questions.md#boxes) ｜ [多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [静止画1枚から作ったシーングラフを何で比較するか](../questions.md#still) ｜ [Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [Grounding DINO 単独で何が分かるか](../questions.md#dino) ｜ [DINO を足すと Qwen や Gemma の何が改善するか](../questions.md#add) ｜ [3モデル全7通りで物品と収納先を両方見つけられるか](../questions.md#all-models) ｜ [親子や主語・目的語が逆になる原因は何か](../questions.md#direction) ｜ [関係を全ペアに聞かずに計算を減らせるか](../questions.md#budget) ｜ [説明文は返ってもグラフに物体を残せない画像は、同じ755枚で何枚あるか](../questions.md#direct-pair) ｜ [3Dの棚、箱、部屋、机などで、最初の候補に目当ての物品が来る方式はどれか](../questions.md#view-top) ｜ [DINOの設定や再判定で見つかる物品が増えると、検索の1位も増えるか](../questions.md#view-detect) ｜ [3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか](../questions.md#view-blocked) ｜ [物品が1位で見つかるのに、部屋から収納先までの完全な経路が出ないのはなぜか](../questions.md#view-path) ｜ [最上位の部屋を除き、机や箱などの直接の収納先だけなら分かるか](../questions.md#view-parent) ｜ [最後に直接見えた時点と、それより前の正しい物品の画像を区別できるか](../questions.md#view-last) ｜ [3Dの質問で箱の中身を過不足なく返せたか。入れ子と直下を分けて調べたい](../questions.md#view-contents) ｜ [倉庫のコンテナを別方向から撮り足すと、同じ物品を何件見つけられるか](../questions.md#camera-angle) ｜ [多段収納では別の角度から撮ると、物品が見えても種類は分からないままか](../questions.md#camera-nested) ｜ [別の角度から撮影したのに、再判定がほとんど動かなかった条件はあるか](../questions.md#camera-blocked) ｜ [連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか](../questions.md#trial-matrix) ｜ [Gemmaで再判定する場合、両モデルの候補にDINOを追加する効果は場面で変わるか](../questions.md#trial-dino-g) ｜ [正しい収納先への辺があるのに、どの箱に入っているかを決められないことがあるか](../questions.md#trial-conflict)

<a id="render-views"></a>

## 倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる

**再集計**　[倉庫と多段収納で、撮影方向を増やすと何が見つかるか](../../reproduce/inventory/render-v1/refine/views/README.md)

**別方向から追加撮影したときの検出**　元の視点と追撮込みで、物品と時点252件のうち画素が見えたのは122件から252件、DINO標準の位置一致は85件から236件に増加。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/refine/views/README.md?plain=1#L5-L5)

時点と物品を固定し、画素が初めて見えた場合、位置の一致、種類も条件にした一致を分ける。追撮の検索への影響は対象外。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/render-v1/refine/views/calls.tsv](../../reproduce/inventory/render-v1/refine/views/calls.tsv)|24|`condition scene frames blocked empty_input calls empty_answer with_nodes truncated invalid offered dino kept seconds`|
|[inventory/render-v1/refine/views/items.tsv.gz](../../reproduce/inventory/render-v1/refine/views/items.tsv.gz)|3528|`scene clip phase object category parent condition pixels_before pixels_extra pixels_new pixels_union position_before position_extra position_new position_union category_before …`|
|[inventory/render-v1/refine/views/pairs.tsv.gz](../../reproduce/inventory/render-v1/refine/views/pairs.tsv.gz)|2184|`scene phase metric view a b n both only_a only_b neither b_minus_a`|
|[inventory/render-v1/refine/views/requests.jsonl.gz](../../reproduce/inventory/render-v1/refine/views/requests.jsonl.gz)|432|`attempt branch clip condition dino edges frame kept offered outcome scene seconds time`|
|[inventory/render-v1/refine/views/requests.tsv.gz](../../reproduce/inventory/render-v1/refine/views/requests.tsv.gz)|432|`attempt branch clip condition dino edges frame kept offered outcome scene seconds time`|
|[inventory/render-v1/refine/views/supplementary.tsv](../../reproduce/inventory/render-v1/refine/views/supplementary.tsv)|56|`scene time condition items failed pixels_before pixels_extra pixels_union pixels_new position_before position_extra position_union position_new category_before category_extra category_union …`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`render-views-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/refine/views/README.md?plain=1#L11-L17)|何を分析するか|5|[主資料 README.md](../../reproduce/inventory/render-v1/refine/views/README.md)|
|[`render-views-L23`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/render-v1/refine/views/README.md?plain=1#L23-L38)|物品と時点の組ごとの変化|14|[主資料 README.md](../../reproduce/inventory/render-v1/refine/views/README.md)|

</details>

**分析の問い**　[倉庫のコンテナと中身をどこまで記録できるか](../questions.md#warehouse) ｜ [多段の入れ子で物品から内箱・外箱までたどれるか](../questions.md#nested) ｜ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](../questions.md#add-frames) ｜ [DINOの設定や再判定で見つかる物品が増えると、検索の1位も増えるか](../questions.md#view-detect) ｜ [3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか](../questions.md#view-blocked) ｜ [物品が1位で見つかるのに、部屋から収納先までの完全な経路が出ないのはなぜか](../questions.md#view-path) ｜ [倉庫のコンテナを別方向から撮り足すと、同じ物品を何件見つけられるか](../questions.md#camera-angle) ｜ [多段収納では別の角度から撮ると、物品が見えても種類は分からないままか](../questions.md#camera-nested) ｜ [別の角度から撮影したのに、再判定がほとんど動かなかった条件はあるか](../questions.md#camera-blocked)

<a id="direct-replies"></a>

## 異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる

**再集計**　[同じ応答が繰り返される原因を、画像と要求に戻って調べる](../../reproduce/inventory/direct-replies/README.md)

**755枚の画像で異なる応答と一致を照合**　同じ755枚で両モデルのグラフに物体が残ったのは173枚。Qwenだけが55枚、Gemmaだけが193枚、両方で物体を得られなかったのが334枚。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/README.md?plain=1#L5-L5)

同じ名称の実行の途中版と完了版は足さない。元の424枚、箱の60枚、合成図288枚の直接生成だけを照合。データの重複は画像ファイルで判断する。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/direct-replies/calls.tsv.gz](../../reproduce/inventory/direct-replies/calls.tsv.gz)|3088|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/frames.tsv.gz](../../reproduce/inventory/direct-replies/frames.tsv.gz)|772|`group run unit source R0-Q R0-G R1-Q R1-G R0-Q_attempt R0-G_attempt R1-Q_attempt R1-G_attempt`|
|[inventory/direct-replies/matches.tsv](../../reproduce/inventory/direct-replies/matches.tsv)|115|`condition body status calls files runs chars self_edges complete_edges standard_at eight_at first other`|
|[inventory/direct-replies/pairs.tsv](../../reproduce/inventory/direct-replies/pairs.tsv)|104|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/prefix.tsv](../../reproduce/inventory/direct-replies/prefix.tsv)|208|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/repeat.tsv](../../reproduce/inventory/direct-replies/repeat.tsv)|68|`group source condition prior_run prior_unit prior run unit attempt same_payload same_body before after`|
|[inventory/direct-replies/summary.tsv](../../reproduce/inventory/direct-replies/summary.tsv)|104|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/view.html](../../reproduce/inventory/direct-replies/view.html)|-|`-`|

<details><summary>報告の表を開く　3表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`direct-replies-L13`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/README.md?plain=1#L13-L20)|何を知るには何を使うか|6|[主資料 README.md](../../reproduce/inventory/direct-replies/README.md)|
|[`direct-replies-L26`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/README.md?plain=1#L26-L31)|同じ755枚で比較する|4|[主資料 README.md](../../reproduce/inventory/direct-replies/README.md)|
|[`direct-replies-L43`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/README.md?plain=1#L43-L50)|早く止めたら何を失うか|6|[主資料 README.md](../../reproduce/inventory/direct-replies/README.md)|

</details>

**関連文書**

- [説明文とグラフの直接生成をGitの記録から再計算する](../../reproduce/DIRECT_REPLIES.md)　`DIRECT_REPLIES.md`
- [写真が変わっても同じ応答になる場面の調べ方](../../reproduce/inventory/direct-replies/PROTOCOL.md)　`PROTOCOL.md`

**分析の問い**　[Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか](../questions.md#graph-base) ｜ [どの段階でDINOの枠を渡すと関係のある画像が増えるか](../questions.md#graph-full) ｜ [関係を全ペアに聞かずに計算を減らせるか](../questions.md#budget) ｜ [自己関係16件を待つ判定は、後続のコマでも物体を残せるか](../questions.md#limit-transfer) ｜ [物体IDがすべて異なっていても、同じ物体を書き続けていないか](../questions.md#limit-objects) ｜ [机や戸棚の代表画像では出た物体が、同じ映像の別の時点でも記録されるか](../questions.md#tum-q-new) ｜ [入力画像の画素が違うのに同じグラフ本文を返すことがあるか](../questions.md#tum-q-body) ｜ [同じコマのDINOとQwenで、同じ位置の枠に同じ名前を付けるか](../questions.md#tum-q-align) ｜ [実写の連続画像で反復警報を使うと、どの出力を早く止め過ぎるか](../questions.md#tum-q-alert) ｜ [DINOとQwenの名称が合わないのは、候補の選び方や照会語の影響か](../questions.md#tum-q-names) ｜ [Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か](../questions.md#tum-q-end) ｜ [冒頭で同じ形の自己関係が何件続いたら、物体を失わずに反復を検知できたか](../questions.md#tum-q-rules) ｜ [違う画像を見せても同じグラフが返るのは、どのような応答か](../questions.md#direct-shared) ｜ [説明文は返ってもグラフに物体を残せない画像は、同じ755枚で何枚あるか](../questions.md#direct-pair) ｜ [まったく同じ画像と要求を再送したら、応答も再現されるか](../questions.md#direct-repeat) ｜ [自分自身への関係を8回出した時点で止めると、有効な物体も失うか](../questions.md#direct-signal) ｜ [QwenとGemmaの出力上限に達したら、全部がループなのか](../questions.md#prior-stop-limits) ｜ [同じ語句を繰り返さず、数字だけを増やし続けた出力はあるか](../questions.md#prior-stop-numeric) ｜ [打ち切られたグラフに続きを書き足しても不合格になるものは何件か](../questions.md#prior-stop-prefix) ｜ [直接生成が打ち切られた画像をDINOの候補で再判定すると、物体を記録できるか](../questions.md#after-cut-r3) ｜ [DINOで候補を出して回答を得ても、探す品物の位置や名前は合うか](../questions.md#after-cut-item) ｜ [直接生成が途中で止まった合成図では、DINOの検出しきい値を下げると何が変わるか](../questions.md#after-cut-low) ｜ [Qwenの生成上限を延ばさず反復を抑えると、同じ写真で最後まで書けるか](../questions.md#fixed-cap-qwen) ｜ [同じ反復抑制をGemmaにも適用すると、使えるグラフは増えたか](../questions.md#fixed-cap-gemma) ｜ [同じ画像で反復抑制を変えた15枚をまとめると、上限に達したグラフに関係を残せたか](../questions.md#fixed-cap-transfer) ｜ [予備実験でDINOを使った再判定に実際に送れたコマはいくつか](../questions.md#tum-recheck-pilot) ｜ [Qwenの直接生成が止まったコマで、DINO併用後に関係は残るか](../questions.md#tum-verified-qwen-cut) ｜ [Qwenの再判定でも出力上限と文脈枠のどちらかに達するか](../questions.md#tum-verified-qwen-limits) ｜ [直接生成からQwenで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](../questions.md#tum-verified-qwen-delta) ｜ [Qwenで両方式とも実行できたコマだけを比較するとどうなるか](../questions.md#tum-verified-qwen-joint) ｜ [Qwenの再判定で複数の関係を順に繰り返す例はどれだけあるか](../questions.md#tum-verified-qwen-cycles) ｜ [Gemmaの直接生成が止まったコマで、DINO併用後に関係は残るか](../questions.md#tum-verified-gemma-cut) ｜ [Gemmaの再判定でも出力上限と文脈枠のどちらかに達するか](../questions.md#tum-verified-gemma-limits) ｜ [直接生成からGemmaで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](../questions.md#tum-verified-gemma-delta) ｜ [Gemmaで両方式とも実行できたコマだけを比較するとどうなるか](../questions.md#tum-verified-gemma-joint) ｜ [Gemmaの再判定で複数の関係を順に繰り返す例はどれだけあるか](../questions.md#tum-verified-gemma-cycles) ｜ [同じ方式と同じ実写で再判定したときのQwenとGemmaの違いは](../questions.md#tum-verified-gemma-models) ｜ [Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか](../questions.md#limit-current) ｜ [自己関係が何件続いても、その後に物体をきちんと書き終える可能性があるか](../questions.md#limit-warning) ｜ [同じコマで、QwenとGemmaの片方だけが物体や関係を残したのは何枚か](../questions.md#tum-both-graphs) ｜ [同じ写真で説明とグラフの出力上限・文脈枠・反復はどちらのモデルに多いか](../questions.md#tum-both-end) ｜ [長さでは止まっていないのに、物体名の空欄や不採用の関係でグラフが使えなかったか](../questions.md#tum-both-invalid) ｜ [反復していても文字の周期が長いために見逃した例は何件か](../questions.md#tum-both-period) ｜ [同じ写真でQwenもGemmaもグラフが打ち切られたのは何枚か](../questions.md#tum-both-same) ｜ [完全な繰り返しのほかに連番や同一単語の多用も起きているか](../questions.md#tum-both-numbered) ｜ [上限を延ばしても物体名の空欄が残る出力はあるか](../questions.md#tum-both-blank) ｜ [机やオフィスで動いた方式でも、戸棚に変わると出力が減るか](../questions.md#tum-both-scene) ｜ [机・オフィス・戸棚の代表画像6枚を1枚ずつ比べると、どちらのモデルで物体と関係が残るか](../questions.md#tum-pilot-pair) ｜ [生成を早く打ち切ると正常なグラフをいくつ失うか](../questions.md#prefix-transfer) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition) ｜ [何を総当たりしていて、独立の試行はいくつか](../questions.md#grid) ｜ [モデル起動のほかに、上限まで続く生成に何秒かかったか](../questions.md#reply-time) ｜ [説明文とグラフでどちらの処理に時間がかかるか](../questions.md#reply-mode)

<a id="gen-limits"></a>

## 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる

**再集計**　[生成が止まった理由と、長くなった理由を分ける](../../reproduce/inventory/generation-stops/README.md)

**TUM全6収録でQwenのグラフが打ち切られた理由**　1,185枚のうち792枚が出力上限で停止し、文脈枠には3,658トークン残った。791件で同じ関係が、1件で同じ物体が繰り返された。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/README.md?plain=1#L5-L5)

TUM全6収録と先頭329枚、以前の直接生成755枚、合成図の候補再判定。資料間の重複に注意。何で停止したかと、なぜ出力が長くなったかを分ける。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/generation-stops/through-6/overall.tsv](../../reproduce/inventory/generation-stops/through-6/overall.tsv)|3|`sample frames pilot caption_cut graph_cut both_cut caption_only_cut graph_only_cut neither_cut at_output at_context at_both n96 self_only same_first invalid …`|
|[inventory/generation-stops/after-dino/diagram-items.tsv.gz](../../reproduce/inventory/generation-stops/after-dino/diagram-items.tsv.gz)|9312|`model frame reference source direct r3 route direct_attempt attempt dino_hit dino_named low_hit r3_hit r3_named edge`|
|[inventory/generation-stops/after-dino/diagram.tsv](../../reproduce/inventory/generation-stops/after-dino/diagram.tsv)|11|`model direct frames with_nodes visible_frames visible_with_nodes frames_hit item_frames dino_hit dino_named low_hit r3_hit r3_named low_gain low_loss boxes …`|
|[inventory/generation-stops/after-dino/frames.tsv.gz](../../reproduce/inventory/generation-stops/after-dino/frames.tsv.gz)|1544|`sample first model run source direct direct_attempt direct_nodes task route status attempt candidates pool nodes edges …`|
|[inventory/generation-stops/after-dino/summary.tsv](../../reproduce/inventory/generation-stops/after-dino/summary.tsv)|127|`scope model direct frames absent compared no_candidates calls r3_cut r3_invalid empty nodes_only with_edges with_nodes`|
|[inventory/generation-stops/calls.tsv.gz](../../reproduce/inventory/generation-stops/calls.tsv.gz)|2419|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/generation-stops/cases.html](../../reproduce/inventory/generation-stops/cases.html)|-|`-`|
|[inventory/generation-stops/cuts.tsv](../../reproduce/inventory/generation-stops/cuts.tsv)|602|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/generation-stops/direct/calls.tsv.gz](../../reproduce/inventory/generation-stops/direct/calls.tsv.gz)|3088|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/generation-stops/direct/cases.html](../../reproduce/inventory/generation-stops/direct/cases.html)|-|`-`|
|[inventory/generation-stops/direct/pattern-calls.tsv.gz](../../reproduce/inventory/generation-stops/direct/pattern-calls.tsv.gz)|3020|`condition outcome marked task run attempt counter first_number last_number field translation outside degenerate blank duplicate_or_bad prefix_blocked …`|
|[inventory/generation-stops/direct/patterns.tsv](../../reproduce/inventory/generation-stops/direct/patterns.tsv)|16|`condition outcome marked n translated8 translated8_outside counter prefix_blocked outside degenerate blank duplicate_or_bad self_edges repeated_edges repeated_nodes multi_parent`|
|[inventory/generation-stops/direct/review.tsv](../../reproduce/inventory/generation-stops/direct/review.tsv)|215|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/generation-stops/direct/servers.tsv](../../reproduce/inventory/generation-stops/direct/servers.tsv)|36|`run server n_ctx total_slots props_sha256`|
|[inventory/generation-stops/direct/summary.tsv](../../reproduce/inventory/generation-stops/direct/summary.tsv)|84|`scope condition n cut output_cap context_cap both_cap edge8 node8 words10 fixed old wide extra marked unmarked …`|
|[inventory/generation-stops/first329/alerts.tsv](../../reproduce/inventory/generation-stops/first329/alerts.tsv)|10|`group sample rule n cut detected missed ok ok_flagged nodes_lost edges_lost invalid_flagged median_chars_after_pct`|
|[inventory/generation-stops/first329/cohorts.tsv](../../reproduce/inventory/generation-stops/first329/cohorts.tsv)|2|`group sample frames pilot caption_cut graph_cut both_cut caption_only_cut graph_only_cut neither_cut at_output at_context at_both n96 self_only same_first …`|
|[inventory/generation-stops/first329/frames.tsv.gz](../../reproduce/inventory/generation-stops/first329/frames.tsv.gz)|329|`group order clip frame pilot image caption_id graph_id caption graph caption_boundary boundary prompt generated spare complete …`|
|[inventory/generation-stops/freiburg2-sample/ends.tsv](../../reproduce/inventory/generation-stops/freiburg2-sample/ends.tsv)|292|`task attempt end config request`|
|[inventory/generation-stops/freiburg2-sample/responses.jsonl.gz](../../reproduce/inventory/generation-stops/freiburg2-sample/responses.jsonl.gz)|292|`attempt payload raw request run task`|
|[inventory/generation-stops/freiburg2-sample/tasks.tsv](../../reproduce/inventory/generation-stops/freiburg2-sample/tasks.tsv)|292|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/generation-stops/limits.tsv](../../reproduce/inventory/generation-stops/limits.tsv)|5|`sample model output boundary cut prompt_min prompt_max generated_min generated_max spare_min spare_max duplicate_edge no_duplicate_edge self_only n96_run37 no_dup_with_nodes …`|
|[inventory/generation-stops/models.tsv](../../reproduce/inventory/generation-stops/models.tsv)|2|`model file sha256 bytes key value_offset type_id context_length`|
|[inventory/generation-stops/node-copies.html](../../reproduce/inventory/generation-stops/node-copies.html)|-|`-`|
|[inventory/generation-stops/penalty/calls.tsv](../../reproduce/inventory/generation-stops/penalty/calls.tsv)|210|`sample condition variant source base_status status run task attempt server prompt output cap context spare boundary …`|
|[inventory/generation-stops/penalty/servers.tsv](../../reproduce/inventory/generation-stops/penalty/servers.tsv)|20|`run server n_ctx total_slots props_sha256`|
|[inventory/generation-stops/penalty/summary.tsv](../../reproduce/inventory/generation-stops/penalty/summary.tsv)|56|`sample condition variant n cut invalid empty has_nodes has_edges nodes edges originally_cut still_cut now_invalid now_empty now_nodes_only …`|
|[inventory/generation-stops/penalty/view.html](../../reproduce/inventory/generation-stops/penalty/view.html)|-|`-`|
|[inventory/generation-stops/period-calls.tsv.gz](../../reproduce/inventory/generation-stops/period-calls.tsv.gz)|2419|`clip model output attempt task outcome boundary total_chars fixed fixed_width old_signal span copies width extra missed …`|
|[inventory/generation-stops/periods.tsv](../../reproduce/inventory/generation-stops/periods.tsv)|12|`clip model output outcome calls fixed wider extra missed in_label other_field max_width`|
|[inventory/generation-stops/servers.tsv](../../reproduce/inventory/generation-stops/servers.tsv)|3|`run server n_ctx total_slots props_sha256`|
|[inventory/generation-stops/summary.tsv](../../reproduce/inventory/generation-stops/summary.tsv)|10|`sample model condition output calls stop ok ok_max cut at_output at_context both prompt_max spent_s cut_s`|
|[inventory/generation-stops/through-3/alerts.tsv](../../reproduce/inventory/generation-stops/through-3/alerts.tsv)|30|`group sample rule n cut detected missed ok ok_flagged nodes_lost edges_lost invalid_flagged median_chars_after_pct`|
|[inventory/generation-stops/through-3/cohorts.tsv](../../reproduce/inventory/generation-stops/through-3/cohorts.tsv)|6|`group sample frames pilot caption_cut graph_cut both_cut caption_only_cut graph_only_cut neither_cut at_output at_context at_both n96 self_only same_first …`|
|[inventory/generation-stops/through-3/frames.tsv.gz](../../reproduce/inventory/generation-stops/through-3/frames.tsv.gz)|531|`group order clip frame pilot image caption_id graph_id caption graph caption_boundary boundary prompt generated spare complete …`|
|[inventory/generation-stops/through-4/alerts.tsv](../../reproduce/inventory/generation-stops/through-4/alerts.tsv)|40|`group sample rule n cut detected missed ok ok_flagged nodes_lost edges_lost invalid_flagged median_chars_after_pct`|
|[inventory/generation-stops/through-4/cohorts.tsv](../../reproduce/inventory/generation-stops/through-4/cohorts.tsv)|8|`group sample frames pilot caption_cut graph_cut both_cut caption_only_cut graph_only_cut neither_cut at_output at_context at_both n96 self_only same_first …`|
|[inventory/generation-stops/through-4/frames.tsv.gz](../../reproduce/inventory/generation-stops/through-4/frames.tsv.gz)|899|`group order clip frame pilot image caption_id graph_id caption graph caption_boundary boundary prompt generated spare complete …`|
|[inventory/generation-stops/through-4/node-runs.tsv.gz](../../reproduce/inventory/generation-stops/through-4/node-runs.tsv.gz)|2409|`group pilot run task attempt image outcome finish complete ids boxes distinct repeated most max_ids longest …`|
|[inventory/generation-stops/through-4/node-summary.tsv](../../reproduce/inventory/generation-stops/through-4/node-summary.tsv)|24|`group outcome calls with_nodes duplicate different_ids run8 complete boxes distinct repeated max_run`|
|[inventory/generation-stops/through-5/alerts.tsv](../../reproduce/inventory/generation-stops/through-5/alerts.tsv)|50|`group sample rule n cut detected missed ok ok_flagged nodes_lost edges_lost invalid_flagged median_chars_after_pct`|
|[inventory/generation-stops/through-5/cohorts.tsv](../../reproduce/inventory/generation-stops/through-5/cohorts.tsv)|10|`group sample frames pilot caption_cut graph_cut both_cut caption_only_cut graph_only_cut neither_cut at_output at_context at_both n96 self_only same_first …`|
|[inventory/generation-stops/through-5/frames.tsv.gz](../../reproduce/inventory/generation-stops/through-5/frames.tsv.gz)|1055|`group order clip frame pilot image caption_id graph_id caption graph caption_boundary boundary prompt generated spare complete …`|
|[inventory/generation-stops/through-5/node-runs.tsv.gz](../../reproduce/inventory/generation-stops/through-5/node-runs.tsv.gz)|2565|`group pilot run task attempt image outcome finish complete ids boxes distinct repeated most max_ids longest …`|
|[inventory/generation-stops/through-5/node-summary.tsv](../../reproduce/inventory/generation-stops/through-5/node-summary.tsv)|27|`group outcome calls with_nodes duplicate different_ids run8 complete boxes distinct repeated max_run`|
|[inventory/generation-stops/through-6/alerts.tsv](../../reproduce/inventory/generation-stops/through-6/alerts.tsv)|60|`group sample rule n cut detected missed ok ok_flagged nodes_lost edges_lost invalid_flagged median_chars_after_pct`|
|[inventory/generation-stops/through-6/cohorts.tsv](../../reproduce/inventory/generation-stops/through-6/cohorts.tsv)|12|`group sample frames pilot caption_cut graph_cut both_cut caption_only_cut graph_only_cut neither_cut at_output at_context at_both n96 self_only same_first …`|
|[inventory/generation-stops/through-6/frames.tsv.gz](../../reproduce/inventory/generation-stops/through-6/frames.tsv.gz)|1185|`group order clip frame pilot image caption_id graph_id caption graph caption_boundary boundary prompt generated spare complete …`|
|[inventory/generation-stops/through-6/node-runs.tsv.gz](../../reproduce/inventory/generation-stops/through-6/node-runs.tsv.gz)|2695|`group pilot run task attempt image outcome finish complete ids boxes distinct repeated most max_ids longest …`|
|[inventory/generation-stops/through-6/node-summary.tsv](../../reproduce/inventory/generation-stops/through-6/node-summary.tsv)|30|`group outcome calls with_nodes duplicate different_ids run8 complete boxes distinct repeated max_run`|
|[inventory/generation-stops/through-6/overall-alerts.tsv](../../reproduce/inventory/generation-stops/through-6/overall-alerts.tsv)|15|`sample rule n cut detected missed ok ok_flagged nodes_lost edges_lost invalid_flagged median_chars_after_pct`|

<details><summary>報告の表を開く　17表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`gen-limits-2eef5c62-L9`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/FOLLOWUP.md?plain=1#L9-L14)|固定する区切り|4|[関連 FOLLOWUP.md](../../reproduce/inventory/generation-stops/FOLLOWUP.md)|
|[`gen-limits-L15`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/README.md?plain=1#L15-L20)|同じ長さで停止した記録を見分ける|4|[主資料 README.md](../../reproduce/inventory/generation-stops/README.md)|
|[`gen-limits-L28`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/README.md?plain=1#L28-L35)|反復も出力枠不足も、本文で確かめる|6|[主資料 README.md](../../reproduce/inventory/generation-stops/README.md)|
|[`gen-limits-L61`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/README.md?plain=1#L61-L67)|先頭で自己関係が何件続いたら、反復を疑うか|5|[主資料 README.md](../../reproduce/inventory/generation-stops/README.md)|
|[`gen-limits-L79`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/README.md?plain=1#L79-L83)|机の3本目を最後まで確認した結果|3|[主資料 README.md](../../reproduce/inventory/generation-stops/README.md)|
|[`gen-limits-L105`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/README.md?plain=1#L105-L111)|オフィスの収録を追加した結果|5|[主資料 README.md](../../reproduce/inventory/generation-stops/README.md)|
|[`gen-limits-L123`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/README.md?plain=1#L123-L128)|IDだけが変わる反復|4|[主資料 README.md](../../reproduce/inventory/generation-stops/README.md)|
|[`gen-limits-L143`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/README.md?plain=1#L143-L149)|戸棚1の収録を追加した結果|5|[主資料 README.md](../../reproduce/inventory/generation-stops/README.md)|
|[`gen-limits-L159`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/README.md?plain=1#L159-L165)|戸棚2の収録を追加した結果|5|[主資料 README.md](../../reproduce/inventory/generation-stops/README.md)|
|[`gen-limits-L209`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/README.md?plain=1#L209-L212)|モデルの記載値と実行時の設定|2|[主資料 README.md](../../reproduce/inventory/generation-stops/README.md)|
|[`gen-limits-bce1fd4e-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/after-dino/README.md?plain=1#L11-L22)|まず同じ写真で、物体が返るかを見る|10|[関連 README.md](../../reproduce/inventory/generation-stops/after-dino/README.md)|
|[`gen-limits-bce1fd4e-L32`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/after-dino/README.md?plain=1#L32-L43)|次に合成図で、探している品物が含まれるかを見る|10|[関連 README.md](../../reproduce/inventory/generation-stops/after-dino/README.md)|
|[`gen-limits-443faca5-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/direct/README.md?plain=1#L11-L16)|何に達して止まったのか|4|[関連 README.md](../../reproduce/inventory/generation-stops/direct/README.md)|
|[`gen-limits-443faca5-L26`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/direct/README.md?plain=1#L26-L30)|数字だけ変わる場合を見逃す|3|[関連 README.md](../../reproduce/inventory/generation-stops/direct/README.md)|
|[`gen-limits-443faca5-L37`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/direct/README.md?plain=1#L37-L40)|すでに書かれた部分が検査を通るか|2|[関連 README.md](../../reproduce/inventory/generation-stops/direct/README.md)|
|[`gen-limits-827e430c-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/penalty/README.md?plain=1#L11-L15)|同じ3枚の記録|3|[関連 README.md](../../reproduce/inventory/generation-stops/penalty/README.md)|
|[`gen-limits-827e430c-L23`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/penalty/README.md?plain=1#L23-L32)|打ち切りのなかった画像とGemmaも含めると|8|[関連 README.md](../../reproduce/inventory/generation-stops/penalty/README.md)|

</details>

**関連文書**

- [先頭329枚で見た反復は、後のコマにも現れるか](../../reproduce/inventory/generation-stops/FOLLOWUP.md)　`FOLLOWUP.md`
- [上限を延ばすだけで直るか 写真と合成画像755枚での検証](../../reproduce/inventory/generation-stops/direct/README.md)　`README.md`
- [グラフが途中で止まった写真で、DINOの候補から物品を見つけ直せたか](../../reproduce/inventory/generation-stops/after-dino/README.md)　`README.md`
- [出力上限を変えずに反復を抑えたら、何が残ったか](../../reproduce/inventory/generation-stops/penalty/README.md)　`README.md`

**分析の問い**　[自己関係16件を待つ判定は、後続のコマでも物体を残せるか](../questions.md#limit-transfer) ｜ [物体IDがすべて異なっていても、同じ物体を書き続けていないか](../questions.md#limit-objects) ｜ [入力画像の画素が違うのに同じグラフ本文を返すことがあるか](../questions.md#tum-q-body) ｜ [実写の連続画像で反復警報を使うと、どの出力を早く止め過ぎるか](../questions.md#tum-q-alert) ｜ [Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か](../questions.md#tum-q-end) ｜ [冒頭で同じ形の自己関係が何件続いたら、物体を失わずに反復を検知できたか](../questions.md#tum-q-rules) ｜ [自分自身への関係を8回出した時点で止めると、有効な物体も失うか](../questions.md#direct-signal) ｜ [512で切れたGemmaの日用品判定は、何トークンで回答を終えられたか](../questions.md#cap-gemma) ｜ [上限を延ばしても、Qwenが同じ文を繰り返した実例はあるか](../questions.md#cap-qwen) ｜ [QwenとGemmaの出力上限に達したら、全部がループなのか](../questions.md#prior-stop-limits) ｜ [同じ語句を繰り返さず、数字だけを増やし続けた出力はあるか](../questions.md#prior-stop-numeric) ｜ [打ち切られたグラフに続きを書き足しても不合格になるものは何件か](../questions.md#prior-stop-prefix) ｜ [直接生成が打ち切られた画像をDINOの候補で再判定すると、物体を記録できるか](../questions.md#after-cut-r3) ｜ [DINOで候補を出して回答を得ても、探す品物の位置や名前は合うか](../questions.md#after-cut-item) ｜ [直接生成が途中で止まった合成図では、DINOの検出しきい値を下げると何が変わるか](../questions.md#after-cut-low) ｜ [Qwenの生成上限を延ばさず反復を抑えると、同じ写真で最後まで書けるか](../questions.md#fixed-cap-qwen) ｜ [同じ反復抑制をGemmaにも適用すると、使えるグラフは増えたか](../questions.md#fixed-cap-gemma) ｜ [同じ画像で反復抑制を変えた15枚をまとめると、上限に達したグラフに関係を残せたか](../questions.md#fixed-cap-transfer) ｜ [予備実験でDINOを使った再判定に実際に送れたコマはいくつか](../questions.md#tum-recheck-pilot) ｜ [Qwenの直接生成が止まったコマで、DINO併用後に関係は残るか](../questions.md#tum-verified-qwen-cut) ｜ [Qwenの再判定でも出力上限と文脈枠のどちらかに達するか](../questions.md#tum-verified-qwen-limits) ｜ [直接生成からQwenで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](../questions.md#tum-verified-qwen-delta) ｜ [Qwenで両方式とも実行できたコマだけを比較するとどうなるか](../questions.md#tum-verified-qwen-joint) ｜ [Qwenの再判定で複数の関係を順に繰り返す例はどれだけあるか](../questions.md#tum-verified-qwen-cycles) ｜ [Gemmaの直接生成が止まったコマで、DINO併用後に関係は残るか](../questions.md#tum-verified-gemma-cut) ｜ [Gemmaの再判定でも出力上限と文脈枠のどちらかに達するか](../questions.md#tum-verified-gemma-limits) ｜ [直接生成からGemmaで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](../questions.md#tum-verified-gemma-delta) ｜ [Gemmaで両方式とも実行できたコマだけを比較するとどうなるか](../questions.md#tum-verified-gemma-joint) ｜ [Gemmaの再判定で複数の関係を順に繰り返す例はどれだけあるか](../questions.md#tum-verified-gemma-cycles) ｜ [同じ方式と同じ実写で再判定したときのQwenとGemmaの違いは](../questions.md#tum-verified-gemma-models) ｜ [Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか](../questions.md#limit-current) ｜ [出力の枠が短いとき、文脈を使い切ったとき、文字列を繰り返したときをどう区別するか](../questions.md#limit-context) ｜ [自己関係が何件続いても、その後に物体をきちんと書き終える可能性があるか](../questions.md#limit-warning) ｜ [同じ写真で説明とグラフの出力上限・文脈枠・反復はどちらのモデルに多いか](../questions.md#tum-both-end) ｜ [長さでは止まっていないのに、物体名の空欄や不採用の関係でグラフが使えなかったか](../questions.md#tum-both-invalid) ｜ [反復していても文字の周期が長いために見逃した例は何件か](../questions.md#tum-both-period) ｜ [同じ写真でQwenもGemmaもグラフが打ち切られたのは何枚か](../questions.md#tum-both-same) ｜ [グラフの打ち切りで、DINOを併用しても次の再判定に進めないのは何枚か](../questions.md#tum-both-ready) ｜ [完全な繰り返しのほかに連番や同一単語の多用も起きているか](../questions.md#tum-both-numbered) ｜ [上限を延ばしても物体名の空欄が残る出力はあるか](../questions.md#tum-both-blank) ｜ [机やオフィスで動いた方式でも、戸棚に変わると出力が減るか](../questions.md#tum-both-scene) ｜ [机・オフィス・戸棚の代表画像6枚を1枚ずつ比べると、どちらのモデルで物体と関係が残るか](../questions.md#tum-pilot-pair) ｜ [生成を早く打ち切ると正常なグラフをいくつ失うか](../questions.md#prefix-transfer) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition) ｜ [Qwenの出力が4,096トークンより短いのに打ち切られたのはなぜか](../questions.md#trial-caps-q) ｜ [モデル起動のほかに、上限まで続く生成に何秒かかったか](../questions.md#reply-time) ｜ [説明文とグラフでどちらの処理に時間がかかるか](../questions.md#reply-mode)

<a id="tum-direct-q"></a>

## TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる

**再集計**　[TUMの机や戸棚で、撮影を増やすとQwenのグラフに物体が残るか](../../reproduce/inventory/direct-replies/tum/Q/README.md)

**TUMの追加コマでの直接生成**　Qwenのグラフに物体が残ったのは1185枚中207枚。予備実験の画像を除いた1179枚では204枚。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/Q/README.md?plain=1#L5-L5)

Qwenの直接生成が完了した収録だけを集計。入力の重複、上限到達と空のグラフ、異なる方式の枠の重なりを分けて調べる。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/direct-replies/tum/Q/through-6/summary.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)|34|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/Q/clock-steps.tsv](../../reproduce/inventory/direct-replies/tum/Q/clock-steps.tsv)|3|`attempt task before after delta_ms`|
|[inventory/direct-replies/tum/Q/freiburg1_desk/boxes.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/boxes.tsv.gz)|957|`frame ms condition node label kind x1 y1 x2 y2 partner iou same_label graph_attempt`|
|[inventory/direct-replies/tum/Q/freiburg1_desk/compare.html](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/compare.html)|-|`-`|
|[inventory/direct-replies/tum/Q/freiburg1_desk/compared.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/compared.tsv)|89|`frame ms source rgb jpeg pilot status caption dino nodes edges matched named repeats body self_edges …`|
|[inventory/direct-replies/tum/Q/freiburg1_desk/overview.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/overview.tsv)|9|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/freiburg1_desk/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/responses.jsonl.gz)|178|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/Q/freiburg1_desk/tasks.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/tasks.tsv)|178|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/Q/freiburg1_desk/timing.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/timing.tsv)|178|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/Q/freiburg1_desk2/boxes.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk2/boxes.tsv.gz)|1000|`frame ms condition node label kind x1 y1 x2 y2 partner iou same_label graph_attempt`|
|[inventory/direct-replies/tum/Q/freiburg1_desk2/compare.html](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk2/compare.html)|-|`-`|
|[inventory/direct-replies/tum/Q/freiburg1_desk2/compared.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk2/compared.tsv)|94|`frame ms source rgb jpeg pilot status caption dino nodes edges matched named repeats body self_edges …`|
|[inventory/direct-replies/tum/Q/freiburg1_desk2/overview.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk2/overview.tsv)|9|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/freiburg1_desk2/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk2/responses.jsonl.gz)|188|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/Q/freiburg1_desk2/tasks.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk2/tasks.tsv)|188|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/Q/freiburg1_desk2/timing.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg1_desk2/timing.tsv)|188|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/Q/freiburg2_desk/boxes.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg2_desk/boxes.tsv.gz)|4485|`frame ms condition node label kind x1 y1 x2 y2 partner iou same_label graph_attempt`|
|[inventory/direct-replies/tum/Q/freiburg2_desk/compare.html](../../reproduce/inventory/direct-replies/tum/Q/freiburg2_desk/compare.html)|-|`-`|
|[inventory/direct-replies/tum/Q/freiburg2_desk/compared.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg2_desk/compared.tsv)|348|`frame ms source rgb jpeg pilot status caption dino nodes edges matched named repeats body self_edges …`|
|[inventory/direct-replies/tum/Q/freiburg2_desk/overview.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg2_desk/overview.tsv)|9|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/freiburg2_desk/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg2_desk/responses.jsonl.gz)|696|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/Q/freiburg2_desk/tasks.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg2_desk/tasks.tsv)|696|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/Q/freiburg2_desk/timing.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg2_desk/timing.tsv)|696|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet/boxes.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet/boxes.tsv.gz)|1307|`frame ms condition node label kind x1 y1 x2 y2 partner iou same_label graph_attempt`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet/compare.html](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet/compare.html)|-|`-`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet/compared.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet/compared.tsv)|156|`frame ms source rgb jpeg pilot status caption dino nodes edges matched named repeats body self_edges …`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet/overview.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet/overview.tsv)|9|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet/responses.jsonl.gz)|312|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet/tasks.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet/tasks.tsv)|312|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet/timing.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet/timing.tsv)|312|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/boxes.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/boxes.tsv.gz)|1065|`frame ms condition node label kind x1 y1 x2 y2 partner iou same_label graph_attempt`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/compare.html](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/compare.html)|-|`-`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/compared.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/compared.tsv)|130|`frame ms source rgb jpeg pilot status caption dino nodes edges matched named repeats body self_edges …`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/overview.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/overview.tsv)|9|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/responses.jsonl.gz)|260|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/tasks.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/tasks.tsv)|260|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/timing.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_cabinet_validation/timing.tsv)|260|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/Q/freiburg3_long_office_household/boxes.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_long_office_household/boxes.tsv.gz)|5704|`frame ms condition node label kind x1 y1 x2 y2 partner iou same_label graph_attempt`|
|[inventory/direct-replies/tum/Q/freiburg3_long_office_household/compare.html](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_long_office_household/compare.html)|-|`-`|
|[inventory/direct-replies/tum/Q/freiburg3_long_office_household/compared.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_long_office_household/compared.tsv)|368|`frame ms source rgb jpeg pilot status caption dino nodes edges matched named repeats body self_edges …`|
|[inventory/direct-replies/tum/Q/freiburg3_long_office_household/overview.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_long_office_household/overview.tsv)|9|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/freiburg3_long_office_household/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_long_office_household/responses.jsonl.gz)|736|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/Q/freiburg3_long_office_household/tasks.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_long_office_household/tasks.tsv)|736|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/Q/freiburg3_long_office_household/timing.tsv](../../reproduce/inventory/direct-replies/tum/Q/freiburg3_long_office_household/timing.tsv)|736|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/Q/through-1/alignment.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-1/alignment.tsv)|9|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/through-1/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/through-1/calls.tsv.gz)|178|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/Q/through-1/clips.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-1/clips.tsv)|1|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/Q/through-1/frames.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-1/frames.tsv)|89|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/Q/through-1/matches.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-1/matches.tsv)|6|`condition body status calls files runs chars self_edges complete_edges standard_at eight_at first other`|
|[inventory/direct-replies/tum/Q/through-1/pairs.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-1/pairs.tsv)|6|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/Q/through-1/prefix.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-1/prefix.tsv)|24|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/Q/through-1/summary.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-1/summary.tsv)|12|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/Q/through-1/view.html](../../reproduce/inventory/direct-replies/tum/Q/through-1/view.html)|-|`-`|
|[inventory/direct-replies/tum/Q/through-2/alignment.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-2/alignment.tsv)|18|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/through-2/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/through-2/calls.tsv.gz)|366|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/Q/through-2/clips.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-2/clips.tsv)|2|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/Q/through-2/frames.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-2/frames.tsv)|183|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/Q/through-2/matches.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-2/matches.tsv)|9|`condition body status calls files runs chars self_edges complete_edges standard_at eight_at first other`|
|[inventory/direct-replies/tum/Q/through-2/pairs.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-2/pairs.tsv)|9|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/Q/through-2/prefix.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-2/prefix.tsv)|36|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/Q/through-2/summary.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-2/summary.tsv)|18|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/Q/through-2/view.html](../../reproduce/inventory/direct-replies/tum/Q/through-2/view.html)|-|`-`|
|[inventory/direct-replies/tum/Q/through-3/alignment.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-3/alignment.tsv)|27|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/through-3/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/through-3/calls.tsv.gz)|1062|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/Q/through-3/clips.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-3/clips.tsv)|3|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/Q/through-3/frames.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-3/frames.tsv)|531|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/Q/through-3/matches.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-3/matches.tsv)|11|`condition body status calls files runs chars self_edges complete_edges standard_at eight_at first other`|
|[inventory/direct-replies/tum/Q/through-3/pairs.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-3/pairs.tsv)|11|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/Q/through-3/prefix.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-3/prefix.tsv)|44|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/Q/through-3/summary.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-3/summary.tsv)|22|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/Q/through-3/view.html](../../reproduce/inventory/direct-replies/tum/Q/through-3/view.html)|-|`-`|
|[inventory/direct-replies/tum/Q/through-4/alignment.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-4/alignment.tsv)|36|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/through-4/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/through-4/calls.tsv.gz)|1798|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/Q/through-4/clips.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-4/clips.tsv)|4|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/Q/through-4/frames.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-4/frames.tsv)|899|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/Q/through-4/matches.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-4/matches.tsv)|22|`condition body status calls files runs chars self_edges complete_edges standard_at eight_at first other`|
|[inventory/direct-replies/tum/Q/through-4/pairs.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-4/pairs.tsv)|13|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/Q/through-4/prefix.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-4/prefix.tsv)|52|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/Q/through-4/summary.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-4/summary.tsv)|26|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/Q/through-4/view.html](../../reproduce/inventory/direct-replies/tum/Q/through-4/view.html)|-|`-`|
|[inventory/direct-replies/tum/Q/through-5/alignment.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-5/alignment.tsv)|45|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/through-5/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/through-5/calls.tsv.gz)|2110|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/Q/through-5/candidates.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/through-5/candidates.tsv.gz)|488|`clip frame pilot condition attempt node label in_vocab assigned assigned_label iou assigned_same threshold options names any_same …`|
|[inventory/direct-replies/tum/Q/through-5/clips.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-5/clips.tsv)|5|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/Q/through-5/frames.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-5/frames.tsv)|1055|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/Q/through-5/labels.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-5/labels.tsv)|83|`clip label in_vocab assigned_label n`|
|[inventory/direct-replies/tum/Q/through-5/matches.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-5/matches.tsv)|26|`condition body status calls files runs chars self_edges complete_edges standard_at eight_at first other`|
|[inventory/direct-replies/tum/Q/through-5/names.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-5/names.tsv)|24|`clip sample threshold frames_with_nodes nodes in_vocab out_of_vocab assigned_at_50 assigned_name_at_50 median_assigned_iou positions multiple any_name in_vocab_position`|
|[inventory/direct-replies/tum/Q/through-5/pairs.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-5/pairs.tsv)|15|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/Q/through-5/prefix.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-5/prefix.tsv)|60|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/Q/through-5/summary.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-5/summary.tsv)|30|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/Q/through-5/view.html](../../reproduce/inventory/direct-replies/tum/Q/through-5/view.html)|-|`-`|
|[inventory/direct-replies/tum/Q/through-6/alignment.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-6/alignment.tsv)|54|`clip sample frames sources rgb texts dino_frames node_frames edge_frames common_frames dino nodes edges matched named`|
|[inventory/direct-replies/tum/Q/through-6/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/through-6/calls.tsv.gz)|2370|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/Q/through-6/candidates.tsv.gz](../../reproduce/inventory/direct-replies/tum/Q/through-6/candidates.tsv.gz)|724|`clip frame pilot condition attempt node label in_vocab assigned assigned_label iou assigned_same threshold options names any_same …`|
|[inventory/direct-replies/tum/Q/through-6/clips.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-6/clips.tsv)|6|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/Q/through-6/frames.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-6/frames.tsv)|1185|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/Q/through-6/labels.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-6/labels.tsv)|110|`clip label in_vocab assigned_label n`|
|[inventory/direct-replies/tum/Q/through-6/matches.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-6/matches.tsv)|29|`condition body status calls files runs chars self_edges complete_edges standard_at eight_at first other`|
|[inventory/direct-replies/tum/Q/through-6/names.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-6/names.tsv)|28|`clip sample threshold frames_with_nodes nodes in_vocab out_of_vocab assigned_at_50 assigned_name_at_50 median_assigned_iou positions multiple any_name in_vocab_position`|
|[inventory/direct-replies/tum/Q/through-6/pairs.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-6/pairs.tsv)|17|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/Q/through-6/prefix.tsv](../../reproduce/inventory/direct-replies/tum/Q/through-6/prefix.tsv)|68|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/Q/through-6/view.html](../../reproduce/inventory/direct-replies/tum/Q/through-6/view.html)|-|`-`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`tum-direct-q-L13`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/Q/README.md?plain=1#L13-L20)|画像で確認する|6|[主資料 README.md](../../reproduce/inventory/direct-replies/tum/Q/README.md)|
|[`tum-direct-q-L35`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/Q/README.md?plain=1#L35-L41)|分析の入口|5|[主資料 README.md](../../reproduce/inventory/direct-replies/tum/Q/README.md)|

</details>

**分析の問い**　[部屋のどこに何があり、移動したか](../questions.md#room) ｜ [雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [自己関係16件を待つ判定は、後続のコマでも物体を残せるか](../questions.md#limit-transfer) ｜ [物体IDがすべて異なっていても、同じ物体を書き続けていないか](../questions.md#limit-objects) ｜ [机や戸棚の代表画像では出た物体が、同じ映像の別の時点でも記録されるか](../questions.md#tum-q-new) ｜ [入力画像の画素が違うのに同じグラフ本文を返すことがあるか](../questions.md#tum-q-body) ｜ [同じコマのDINOとQwenで、同じ位置の枠に同じ名前を付けるか](../questions.md#tum-q-align) ｜ [実写の連続画像で反復警報を使うと、どの出力を早く止め過ぎるか](../questions.md#tum-q-alert) ｜ [DINOとQwenの名称が合わないのは、候補の選び方や照会語の影響か](../questions.md#tum-q-names) ｜ [Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か](../questions.md#tum-q-end) ｜ [冒頭で同じ形の自己関係が何件続いたら、物体を失わずに反復を検知できたか](../questions.md#tum-q-rules) ｜ [違う画像を見せても同じグラフが返るのは、どのような応答か](../questions.md#direct-shared) ｜ [まったく同じ画像と要求を再送したら、応答も再現されるか](../questions.md#direct-repeat) ｜ [自分自身への関係を8回出した時点で止めると、有効な物体も失うか](../questions.md#direct-signal) ｜ [Qwenの生成上限を延ばさず反復を抑えると、同じ写真で最後まで書けるか](../questions.md#fixed-cap-qwen) ｜ [同じ反復抑制をGemmaにも適用すると、使えるグラフは増えたか](../questions.md#fixed-cap-gemma) ｜ [同じ画像で反復抑制を変えた15枚をまとめると、上限に達したグラフに関係を残せたか](../questions.md#fixed-cap-transfer) ｜ [Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか](../questions.md#limit-current) ｜ [自己関係が何件続いても、その後に物体をきちんと書き終える可能性があるか](../questions.md#limit-warning) ｜ [同じコマで、QwenとGemmaの片方だけが物体や関係を残したのは何枚か](../questions.md#tum-both-graphs) ｜ [同じ写真で説明とグラフの出力上限・文脈枠・反復はどちらのモデルに多いか](../questions.md#tum-both-end) ｜ [長さでは止まっていないのに、物体名の空欄や不採用の関係でグラフが使えなかったか](../questions.md#tum-both-invalid) ｜ [Qwen・Gemma・DINOのうち、同じ写真で検出位置と物体名が一致しやすい組はどれか](../questions.md#tum-both-overlap) ｜ [反復していても文字の周期が長いために見逃した例は何件か](../questions.md#tum-both-period) ｜ [同じ写真でQwenもGemmaもグラフが打ち切られたのは何枚か](../questions.md#tum-both-same) ｜ [グラフの打ち切りで、DINOを併用しても次の再判定に進めないのは何枚か](../questions.md#tum-both-ready) ｜ [完全な繰り返しのほかに連番や同一単語の多用も起きているか](../questions.md#tum-both-numbered) ｜ [上限を延ばしても物体名の空欄が残る出力はあるか](../questions.md#tum-both-blank) ｜ [机やオフィスで動いた方式でも、戸棚に変わると出力が減るか](../questions.md#tum-both-scene) ｜ [机・オフィス・戸棚の代表画像6枚を1枚ずつ比べると、どちらのモデルで物体と関係が残るか](../questions.md#tum-pilot-pair) ｜ [生成を早く打ち切ると正常なグラフをいくつ失うか](../questions.md#prefix-transfer) ｜ [机や戸棚の同じ候補に対して、文字・E5・SigLIP・統合で何が変わるか](../questions.md#tum) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history) ｜ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](../questions.md#add-frames)

<a id="tum-pair"></a>

## 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる

**再集計**　[実写の同じコマで比較するQwen・Gemma・DINO](../../reproduce/inventory/direct-replies/tum/RESULTS.md)

**TUMの同じ写真で物体や関係が残るか**　同じ1,185枚で物体を残したのはQwenが207枚、Gemmaが640枚でした。関係まで残ったのはQwenが0枚、Gemmaが625枚でした。　[原文 5〜5行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/RESULTS.md?plain=1#L5-L5)

各収録1枚の予備実験は本実験と分ける。位置はIoUで対応付け、名前と採用関係が一致するかを別に調べる。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/direct-replies/tum/paired/through-6/summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)|84|`clip sample condition calls cut at_output at_context both ok invalid empty nodes edges accepted distinct accepted_edges …`|
|[inventory/direct-replies/tum/paired/diagram-check/eligibility.tsv](../../reproduce/inventory/direct-replies/tum/paired/diagram-check/eligibility.tsv)|200|`clip condition frames eligible no_candidates upstream_failed cut_only invalid_only mixed dino_only checked`|
|[inventory/direct-replies/tum/paired/diagram-check/routes.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/diagram-check/routes.tsv.gz)|2304|`clip frame image pilot condition task Q G Q_nodes G_nodes D_nodes route reason dino_only observed`|
|[inventory/direct-replies/tum/paired/pilot/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/pilot/calls.tsv.gz)|24|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/direct-replies/tum/paired/pilot/counts.tsv](../../reproduce/inventory/direct-replies/tum/paired/pilot/counts.tsv)|14|`clip sample frames pilot dino_frames nodes_both nodes_Q nodes_G nodes_neither edges_both edges_Q edges_G edges_neither QG_frames QG_matches QG_names …`|
|[inventory/direct-replies/tum/paired/pilot/frames.tsv](../../reproduce/inventory/direct-replies/tum/paired/pilot/frames.tsv)|6|`clip frame ms image pilot dino_task D_nodes Q_caption Q_caption_attempt Q_status Q_attempt Q_boundary Q_nodes Q_distinct Q_edges Q_graph_body …`|
|[inventory/direct-replies/tum/paired/pilot/graph-checks.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/pilot/graph-checks.tsv.gz)|12|`condition clip frame pilot attempt boundary outcome category labels blank duplicate_ids bad_kinds boxes relations self_edges dangling …`|
|[inventory/direct-replies/tum/paired/pilot/matches.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/pilot/matches.tsv.gz)|22|`frame pair left right left_label right_label iou same`|
|[inventory/direct-replies/tum/paired/pilot/servers.tsv](../../reproduce/inventory/direct-replies/tum/paired/pilot/servers.tsv)|2|`run server slots context sha256`|
|[inventory/direct-replies/tum/paired/pilot/summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/pilot/summary.tsv)|56|`clip sample condition calls cut at_output at_context both ok invalid empty nodes edges accepted distinct accepted_edges …`|
|[inventory/direct-replies/tum/paired/pilot/validity.tsv](../../reproduce/inventory/direct-replies/tum/paired/pilot/validity.tsv)|28|`clip sample condition calls cut invalid invalid_all_blank invalid_some_blank invalid_rest duplicate_ids bad_kinds boxes ok empty nodes_only with_edges …`|
|[inventory/direct-replies/tum/paired/through-1/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-1/calls.tsv.gz)|356|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/direct-replies/tum/paired/through-1/counts.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-1/counts.tsv)|6|`clip sample frames pilot dino_frames nodes_both nodes_Q nodes_G nodes_neither edges_both edges_Q edges_G edges_neither QG_frames QG_matches QG_names …`|
|[inventory/direct-replies/tum/paired/through-1/cut-pairs.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-1/cut-pairs.tsv)|6|`clip sample frames both q_only g_only neither two_signals q_edges_g_text q_edges_g_text_no_edge_repeat`|
|[inventory/direct-replies/tum/paired/through-1/eligibility.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-1/eligibility.tsv)|16|`clip condition frames eligible no_candidates upstream_failed cut_only invalid_only mixed dino_only checked`|
|[inventory/direct-replies/tum/paired/through-1/frames.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-1/frames.tsv)|89|`clip frame ms image pilot dino_task D_nodes Q_caption Q_caption_attempt Q_status Q_attempt Q_boundary Q_nodes Q_distinct Q_edges Q_graph_body …`|
|[inventory/direct-replies/tum/paired/through-1/graph-checks.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-1/graph-checks.tsv.gz)|178|`condition clip frame pilot attempt boundary outcome category labels blank duplicate_ids bad_kinds boxes relations self_edges dangling …`|
|[inventory/direct-replies/tum/paired/through-1/matches.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-1/matches.tsv.gz)|273|`frame pair left right left_label right_label iou same`|
|[inventory/direct-replies/tum/paired/through-1/period-calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-1/period-calls.tsv.gz)|356|`clip model output attempt task outcome boundary total_chars fixed fixed_width old_signal span copies width extra missed …`|
|[inventory/direct-replies/tum/paired/through-1/periods.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-1/periods.tsv)|24|`clip model output outcome calls fixed wider extra missed in_label other_field max_width`|
|[inventory/direct-replies/tum/paired/through-1/routes.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-1/routes.tsv.gz)|712|`clip frame image pilot condition task Q G Q_nodes G_nodes D_nodes route reason dino_only observed`|
|[inventory/direct-replies/tum/paired/through-1/servers.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-1/servers.tsv)|2|`run server slots context sha256`|
|[inventory/direct-replies/tum/paired/through-1/summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-1/summary.tsv)|24|`clip sample condition calls cut at_output at_context both ok invalid empty nodes edges accepted distinct accepted_edges …`|
|[inventory/direct-replies/tum/paired/through-1/validity.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-1/validity.tsv)|12|`clip sample condition calls cut invalid invalid_all_blank invalid_some_blank invalid_rest duplicate_ids bad_kinds boxes ok empty nodes_only with_edges …`|
|[inventory/direct-replies/tum/paired/through-2/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-2/calls.tsv.gz)|732|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/direct-replies/tum/paired/through-2/counts.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-2/counts.tsv)|9|`clip sample frames pilot dino_frames nodes_both nodes_Q nodes_G nodes_neither edges_both edges_Q edges_G edges_neither QG_frames QG_matches QG_names …`|
|[inventory/direct-replies/tum/paired/through-2/cut-pairs.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-2/cut-pairs.tsv)|9|`clip sample frames both q_only g_only neither two_signals q_edges_g_text q_edges_g_text_no_edge_repeat`|
|[inventory/direct-replies/tum/paired/through-2/eligibility.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-2/eligibility.tsv)|24|`clip condition frames eligible no_candidates upstream_failed cut_only invalid_only mixed dino_only checked`|
|[inventory/direct-replies/tum/paired/through-2/frames.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-2/frames.tsv)|183|`clip frame ms image pilot dino_task D_nodes Q_caption Q_caption_attempt Q_status Q_attempt Q_boundary Q_nodes Q_distinct Q_edges Q_graph_body …`|
|[inventory/direct-replies/tum/paired/through-2/graph-checks.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-2/graph-checks.tsv.gz)|366|`condition clip frame pilot attempt boundary outcome category labels blank duplicate_ids bad_kinds boxes relations self_edges dangling …`|
|[inventory/direct-replies/tum/paired/through-2/matches.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-2/matches.tsv.gz)|492|`frame pair left right left_label right_label iou same`|
|[inventory/direct-replies/tum/paired/through-2/period-calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-2/period-calls.tsv.gz)|732|`clip model output attempt task outcome boundary total_chars fixed fixed_width old_signal span copies width extra missed …`|
|[inventory/direct-replies/tum/paired/through-2/periods.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-2/periods.tsv)|36|`clip model output outcome calls fixed wider extra missed in_label other_field max_width`|
|[inventory/direct-replies/tum/paired/through-2/routes.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-2/routes.tsv.gz)|1464|`clip frame image pilot condition task Q G Q_nodes G_nodes D_nodes route reason dino_only observed`|
|[inventory/direct-replies/tum/paired/through-2/servers.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-2/servers.tsv)|2|`run server slots context sha256`|
|[inventory/direct-replies/tum/paired/through-2/summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-2/summary.tsv)|36|`clip sample condition calls cut at_output at_context both ok invalid empty nodes edges accepted distinct accepted_edges …`|
|[inventory/direct-replies/tum/paired/through-2/validity.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-2/validity.tsv)|18|`clip sample condition calls cut invalid invalid_all_blank invalid_some_blank invalid_rest duplicate_ids bad_kinds boxes ok empty nodes_only with_edges …`|
|[inventory/direct-replies/tum/paired/through-3/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-3/calls.tsv.gz)|2124|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/direct-replies/tum/paired/through-3/counts.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-3/counts.tsv)|12|`clip sample frames pilot dino_frames nodes_both nodes_Q nodes_G nodes_neither edges_both edges_Q edges_G edges_neither QG_frames QG_matches QG_names …`|
|[inventory/direct-replies/tum/paired/through-3/cut-pairs.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-3/cut-pairs.tsv)|12|`clip sample frames both q_only g_only neither two_signals q_edges_g_text q_edges_g_text_no_edge_repeat`|
|[inventory/direct-replies/tum/paired/through-3/eligibility.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-3/eligibility.tsv)|32|`clip condition frames eligible no_candidates upstream_failed cut_only invalid_only mixed dino_only checked`|
|[inventory/direct-replies/tum/paired/through-3/frames.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-3/frames.tsv)|531|`clip frame ms image pilot dino_task D_nodes Q_caption Q_caption_attempt Q_status Q_attempt Q_boundary Q_nodes Q_distinct Q_edges Q_graph_body …`|
|[inventory/direct-replies/tum/paired/through-3/graph-checks.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-3/graph-checks.tsv.gz)|1062|`condition clip frame pilot attempt boundary outcome category labels blank duplicate_ids bad_kinds boxes relations self_edges dangling …`|
|[inventory/direct-replies/tum/paired/through-3/matches.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-3/matches.tsv.gz)|1313|`frame pair left right left_label right_label iou same`|
|[inventory/direct-replies/tum/paired/through-3/nonperiodic.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-3/nonperiodic.tsv)|3|`clip frame attempt boundary generated spare nodes edges consecutive_subjects not_written counter occurrences word blocked blank degenerate …`|
|[inventory/direct-replies/tum/paired/through-3/pattern-details.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-3/pattern-details.tsv.gz)|531|`clip frame task attempt outcome boundary generated spare exact_field period copies counter first_number last_number field occurrences …`|
|[inventory/direct-replies/tum/paired/through-3/pattern-summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-3/pattern-summary.tsv)|12|`clip outcome frames periodic in_label in_text without_period numbered numbered_no_period longest_counter max_word longest_subject_run blocked`|
|[inventory/direct-replies/tum/paired/through-3/period-calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-3/period-calls.tsv.gz)|2124|`clip model output attempt task outcome boundary total_chars fixed fixed_width old_signal span copies width extra missed …`|
|[inventory/direct-replies/tum/paired/through-3/periods.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-3/periods.tsv)|48|`clip model output outcome calls fixed wider extra missed in_label other_field max_width`|
|[inventory/direct-replies/tum/paired/through-3/routes.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-3/routes.tsv.gz)|4248|`clip frame image pilot condition task Q G Q_nodes G_nodes D_nodes route reason dino_only observed`|
|[inventory/direct-replies/tum/paired/through-3/servers.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-3/servers.tsv)|2|`run server slots context sha256`|
|[inventory/direct-replies/tum/paired/through-3/summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-3/summary.tsv)|48|`clip sample condition calls cut at_output at_context both ok invalid empty nodes edges accepted distinct accepted_edges …`|
|[inventory/direct-replies/tum/paired/through-3/validity.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-3/validity.tsv)|24|`clip sample condition calls cut invalid invalid_all_blank invalid_some_blank invalid_rest duplicate_ids bad_kinds boxes ok empty nodes_only with_edges …`|
|[inventory/direct-replies/tum/paired/through-4/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-4/calls.tsv.gz)|3596|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/direct-replies/tum/paired/through-4/counts.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-4/counts.tsv)|15|`clip sample frames pilot dino_frames nodes_both nodes_Q nodes_G nodes_neither edges_both edges_Q edges_G edges_neither QG_frames QG_matches QG_names …`|
|[inventory/direct-replies/tum/paired/through-4/cut-pairs.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-4/cut-pairs.tsv)|15|`clip sample frames both q_only g_only neither two_signals q_edges_g_text q_edges_g_text_no_edge_repeat`|
|[inventory/direct-replies/tum/paired/through-4/eligibility.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-4/eligibility.tsv)|40|`clip condition frames eligible no_candidates upstream_failed cut_only invalid_only mixed dino_only checked`|
|[inventory/direct-replies/tum/paired/through-4/frames.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-4/frames.tsv)|899|`clip frame ms image pilot dino_task D_nodes Q_caption Q_caption_attempt Q_status Q_attempt Q_boundary Q_nodes Q_distinct Q_edges Q_graph_body …`|
|[inventory/direct-replies/tum/paired/through-4/graph-checks.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-4/graph-checks.tsv.gz)|1798|`condition clip frame pilot attempt boundary outcome category labels blank duplicate_ids bad_kinds boxes relations self_edges dangling …`|
|[inventory/direct-replies/tum/paired/through-4/matches.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-4/matches.tsv.gz)|2352|`frame pair left right left_label right_label iou same`|
|[inventory/direct-replies/tum/paired/through-4/nonperiodic.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-4/nonperiodic.tsv)|9|`clip frame attempt boundary generated spare nodes edges consecutive_subjects not_written counter occurrences word blocked blank degenerate …`|
|[inventory/direct-replies/tum/paired/through-4/pattern-details.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-4/pattern-details.tsv.gz)|899|`clip frame task attempt outcome boundary generated spare exact_field period copies counter first_number last_number field occurrences …`|
|[inventory/direct-replies/tum/paired/through-4/pattern-summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-4/pattern-summary.tsv)|15|`clip outcome frames periodic in_label in_text without_period numbered numbered_no_period longest_counter max_word longest_subject_run blocked`|
|[inventory/direct-replies/tum/paired/through-4/period-calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-4/period-calls.tsv.gz)|3596|`clip model output attempt task outcome boundary total_chars fixed fixed_width old_signal span copies width extra missed …`|
|[inventory/direct-replies/tum/paired/through-4/periods.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-4/periods.tsv)|60|`clip model output outcome calls fixed wider extra missed in_label other_field max_width`|
|[inventory/direct-replies/tum/paired/through-4/routes.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-4/routes.tsv.gz)|7192|`clip frame image pilot condition task Q G Q_nodes G_nodes D_nodes route reason dino_only observed`|
|[inventory/direct-replies/tum/paired/through-4/servers.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-4/servers.tsv)|2|`run server slots context sha256`|
|[inventory/direct-replies/tum/paired/through-4/summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-4/summary.tsv)|60|`clip sample condition calls cut at_output at_context both ok invalid empty nodes edges accepted distinct accepted_edges …`|
|[inventory/direct-replies/tum/paired/through-4/validity.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-4/validity.tsv)|30|`clip sample condition calls cut invalid invalid_all_blank invalid_some_blank invalid_rest duplicate_ids bad_kinds boxes ok empty nodes_only with_edges …`|
|[inventory/direct-replies/tum/paired/through-5/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-5/calls.tsv.gz)|4220|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/direct-replies/tum/paired/through-5/counts.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-5/counts.tsv)|18|`clip sample frames pilot dino_frames nodes_both nodes_Q nodes_G nodes_neither edges_both edges_Q edges_G edges_neither QG_frames QG_matches QG_names …`|
|[inventory/direct-replies/tum/paired/through-5/cut-pairs.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-5/cut-pairs.tsv)|18|`clip sample frames both q_only g_only neither two_signals q_edges_g_text q_edges_g_text_no_edge_repeat`|
|[inventory/direct-replies/tum/paired/through-5/eligibility.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-5/eligibility.tsv)|48|`clip condition frames eligible no_candidates upstream_failed cut_only invalid_only mixed dino_only checked`|
|[inventory/direct-replies/tum/paired/through-5/frames.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-5/frames.tsv)|1055|`clip frame ms image pilot dino_task D_nodes Q_caption Q_caption_attempt Q_status Q_attempt Q_boundary Q_nodes Q_distinct Q_edges Q_graph_body …`|
|[inventory/direct-replies/tum/paired/through-5/graph-checks.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-5/graph-checks.tsv.gz)|2110|`condition clip frame pilot attempt boundary outcome category labels blank duplicate_ids bad_kinds boxes relations self_edges dangling …`|
|[inventory/direct-replies/tum/paired/through-5/matches.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-5/matches.tsv.gz)|2566|`frame pair left right left_label right_label iou same`|
|[inventory/direct-replies/tum/paired/through-5/nonperiodic.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-5/nonperiodic.tsv)|9|`clip frame attempt boundary generated spare nodes edges consecutive_subjects not_written counter occurrences word blocked blank degenerate …`|
|[inventory/direct-replies/tum/paired/through-5/pattern-details.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-5/pattern-details.tsv.gz)|1055|`clip frame task attempt outcome boundary generated spare exact_field period copies counter first_number last_number field occurrences …`|
|[inventory/direct-replies/tum/paired/through-5/pattern-summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-5/pattern-summary.tsv)|18|`clip outcome frames periodic in_label in_text without_period numbered numbered_no_period longest_counter max_word longest_subject_run blocked`|
|[inventory/direct-replies/tum/paired/through-5/period-calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-5/period-calls.tsv.gz)|4220|`clip model output attempt task outcome boundary total_chars fixed fixed_width old_signal span copies width extra missed …`|
|[inventory/direct-replies/tum/paired/through-5/periods.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-5/periods.tsv)|72|`clip model output outcome calls fixed wider extra missed in_label other_field max_width`|
|[inventory/direct-replies/tum/paired/through-5/routes.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-5/routes.tsv.gz)|8440|`clip frame image pilot condition task Q G Q_nodes G_nodes D_nodes route reason dino_only observed`|
|[inventory/direct-replies/tum/paired/through-5/servers.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-5/servers.tsv)|2|`run server slots context sha256`|
|[inventory/direct-replies/tum/paired/through-5/summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-5/summary.tsv)|72|`clip sample condition calls cut at_output at_context both ok invalid empty nodes edges accepted distinct accepted_edges …`|
|[inventory/direct-replies/tum/paired/through-5/validity.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-5/validity.tsv)|36|`clip sample condition calls cut invalid invalid_all_blank invalid_some_blank invalid_rest duplicate_ids bad_kinds boxes ok empty nodes_only with_edges …`|
|[inventory/direct-replies/tum/paired/through-6/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-6/calls.tsv.gz)|4740|`sample model condition output run task attempt server end outcome finish boundary prompt generated total cap …`|
|[inventory/direct-replies/tum/paired/through-6/counts.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/counts.tsv)|21|`clip sample frames pilot dino_frames nodes_both nodes_Q nodes_G nodes_neither edges_both edges_Q edges_G edges_neither QG_frames QG_matches QG_names …`|
|[inventory/direct-replies/tum/paired/through-6/cut-pairs.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/cut-pairs.tsv)|21|`clip sample frames both q_only g_only neither two_signals q_edges_g_text q_edges_g_text_no_edge_repeat`|
|[inventory/direct-replies/tum/paired/through-6/eligibility.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/eligibility.tsv)|56|`clip condition frames eligible no_candidates upstream_failed cut_only invalid_only mixed dino_only checked`|
|[inventory/direct-replies/tum/paired/through-6/frames.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/frames.tsv)|1185|`clip frame ms image pilot dino_task D_nodes Q_caption Q_caption_attempt Q_status Q_attempt Q_boundary Q_nodes Q_distinct Q_edges Q_graph_body …`|
|[inventory/direct-replies/tum/paired/through-6/graph-checks.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-6/graph-checks.tsv.gz)|2370|`condition clip frame pilot attempt boundary outcome category labels blank duplicate_ids bad_kinds boxes relations self_edges dangling …`|
|[inventory/direct-replies/tum/paired/through-6/matches.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-6/matches.tsv.gz)|2722|`frame pair left right left_label right_label iou same`|
|[inventory/direct-replies/tum/paired/through-6/nonperiodic.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/nonperiodic.tsv)|9|`clip frame attempt boundary generated spare nodes edges consecutive_subjects not_written counter occurrences word blocked blank degenerate …`|
|[inventory/direct-replies/tum/paired/through-6/pattern-details.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-6/pattern-details.tsv.gz)|1185|`clip frame task attempt outcome boundary generated spare exact_field period copies counter first_number last_number field occurrences …`|
|[inventory/direct-replies/tum/paired/through-6/pattern-summary.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/pattern-summary.tsv)|21|`clip outcome frames periodic in_label in_text without_period numbered numbered_no_period longest_counter max_word longest_subject_run blocked`|
|[inventory/direct-replies/tum/paired/through-6/period-calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-6/period-calls.tsv.gz)|4740|`clip model output attempt task outcome boundary total_chars fixed fixed_width old_signal span copies width extra missed …`|
|[inventory/direct-replies/tum/paired/through-6/periods.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/periods.tsv)|84|`clip model output outcome calls fixed wider extra missed in_label other_field max_width`|
|[inventory/direct-replies/tum/paired/through-6/routes.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-6/routes.tsv.gz)|9480|`clip frame image pilot condition task Q G Q_nodes G_nodes D_nodes route reason dino_only observed`|
|[inventory/direct-replies/tum/paired/through-6/servers.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/servers.tsv)|2|`run server slots context sha256`|
|[inventory/direct-replies/tum/paired/through-6/validity.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/validity.tsv)|42|`clip sample condition calls cut invalid invalid_all_blank invalid_some_blank invalid_rest duplicate_ids bad_kinds boxes ok empty nodes_only with_edges …`|
|[inventory/direct-replies/tum/paired/views/frame-233.html](../../reproduce/inventory/direct-replies/tum/paired/views/frame-233.html)|-|`-`|
|[inventory/direct-replies/tum/paired/views/freiburg1_desk.html](../../reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk.html)|-|`-`|
|[inventory/direct-replies/tum/paired/views/freiburg1_desk2.html](../../reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk2.html)|-|`-`|
|[inventory/direct-replies/tum/paired/views/freiburg2_desk.html](../../reproduce/inventory/direct-replies/tum/paired/views/freiburg2_desk.html)|-|`-`|
|[inventory/direct-replies/tum/paired/views/freiburg3_cabinet.html](../../reproduce/inventory/direct-replies/tum/paired/views/freiburg3_cabinet.html)|-|`-`|
|[inventory/direct-replies/tum/paired/views/freiburg3_cabinet_validation.html](../../reproduce/inventory/direct-replies/tum/paired/views/freiburg3_cabinet_validation.html)|-|`-`|
|[inventory/direct-replies/tum/paired/views/freiburg3_long_office_household.html](../../reproduce/inventory/direct-replies/tum/paired/views/freiburg3_long_office_household.html)|-|`-`|
|[inventory/direct-replies/tum/paired/views/pilot.html](../../reproduce/inventory/direct-replies/tum/paired/views/pilot.html)|-|`-`|
|[inventory/direct-replies/tum/G/freiburg1_desk/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/G/freiburg1_desk/responses.jsonl.gz)|178|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/G/freiburg1_desk/tasks.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg1_desk/tasks.tsv)|178|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/G/freiburg1_desk/timing.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg1_desk/timing.tsv)|178|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/G/freiburg1_desk2/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/G/freiburg1_desk2/responses.jsonl.gz)|188|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/G/freiburg1_desk2/tasks.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg1_desk2/tasks.tsv)|188|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/G/freiburg1_desk2/timing.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg1_desk2/timing.tsv)|188|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/G/freiburg2_desk/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/G/freiburg2_desk/responses.jsonl.gz)|696|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/G/freiburg2_desk/tasks.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg2_desk/tasks.tsv)|696|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/G/freiburg2_desk/timing.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg2_desk/timing.tsv)|696|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/G/freiburg3_cabinet/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/G/freiburg3_cabinet/responses.jsonl.gz)|312|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/G/freiburg3_cabinet/tasks.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg3_cabinet/tasks.tsv)|312|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/G/freiburg3_cabinet/timing.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg3_cabinet/timing.tsv)|312|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/G/freiburg3_cabinet_validation/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/G/freiburg3_cabinet_validation/responses.jsonl.gz)|260|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/G/freiburg3_cabinet_validation/tasks.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg3_cabinet_validation/tasks.tsv)|260|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/G/freiburg3_cabinet_validation/timing.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg3_cabinet_validation/timing.tsv)|260|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/G/freiburg3_long_office_household/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/G/freiburg3_long_office_household/responses.jsonl.gz)|736|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/G/freiburg3_long_office_household/tasks.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg3_long_office_household/tasks.tsv)|736|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/G/freiburg3_long_office_household/timing.tsv](../../reproduce/inventory/direct-replies/tum/G/freiburg3_long_office_household/timing.tsv)|736|`clip task attempt start end config request seconds`|
|[inventory/direct-replies/tum/G/through-1/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-1/calls.tsv.gz)|178|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/G/through-1/candidates.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-1/candidates.tsv.gz)|1386|`clip frame pilot condition attempt node label in_vocab assigned assigned_label iou assigned_same threshold options names any_same …`|
|[inventory/direct-replies/tum/G/through-1/clips.tsv](../../reproduce/inventory/direct-replies/tum/G/through-1/clips.tsv)|1|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/G/through-1/frames.tsv](../../reproduce/inventory/direct-replies/tum/G/through-1/frames.tsv)|89|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/G/through-1/labels.tsv](../../reproduce/inventory/direct-replies/tum/G/through-1/labels.tsv)|257|`clip label in_vocab assigned_label n`|
|[inventory/direct-replies/tum/G/through-1/names.tsv](../../reproduce/inventory/direct-replies/tum/G/through-1/names.tsv)|8|`clip sample threshold frames_with_nodes nodes in_vocab out_of_vocab assigned_at_50 assigned_name_at_50 median_assigned_iou positions multiple any_name in_vocab_position`|
|[inventory/direct-replies/tum/G/through-1/pairs.tsv](../../reproduce/inventory/direct-replies/tum/G/through-1/pairs.tsv)|6|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/G/through-1/prefix.tsv](../../reproduce/inventory/direct-replies/tum/G/through-1/prefix.tsv)|24|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/G/through-1/summary.tsv](../../reproduce/inventory/direct-replies/tum/G/through-1/summary.tsv)|12|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/G/through-1/view.html](../../reproduce/inventory/direct-replies/tum/G/through-1/view.html)|-|`-`|
|[inventory/direct-replies/tum/G/through-2/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-2/calls.tsv.gz)|366|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/G/through-2/candidates.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-2/candidates.tsv.gz)|2456|`clip frame pilot condition attempt node label in_vocab assigned assigned_label iou assigned_same threshold options names any_same …`|
|[inventory/direct-replies/tum/G/through-2/clips.tsv](../../reproduce/inventory/direct-replies/tum/G/through-2/clips.tsv)|2|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/G/through-2/frames.tsv](../../reproduce/inventory/direct-replies/tum/G/through-2/frames.tsv)|183|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/G/through-2/labels.tsv](../../reproduce/inventory/direct-replies/tum/G/through-2/labels.tsv)|470|`clip label in_vocab assigned_label n`|
|[inventory/direct-replies/tum/G/through-2/names.tsv](../../reproduce/inventory/direct-replies/tum/G/through-2/names.tsv)|12|`clip sample threshold frames_with_nodes nodes in_vocab out_of_vocab assigned_at_50 assigned_name_at_50 median_assigned_iou positions multiple any_name in_vocab_position`|
|[inventory/direct-replies/tum/G/through-2/pairs.tsv](../../reproduce/inventory/direct-replies/tum/G/through-2/pairs.tsv)|9|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/G/through-2/prefix.tsv](../../reproduce/inventory/direct-replies/tum/G/through-2/prefix.tsv)|36|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/G/through-2/summary.tsv](../../reproduce/inventory/direct-replies/tum/G/through-2/summary.tsv)|18|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/G/through-2/view.html](../../reproduce/inventory/direct-replies/tum/G/through-2/view.html)|-|`-`|
|[inventory/direct-replies/tum/G/through-3/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-3/calls.tsv.gz)|1062|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/G/through-3/candidates.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-3/candidates.tsv.gz)|6662|`clip frame pilot condition attempt node label in_vocab assigned assigned_label iou assigned_same threshold options names any_same …`|
|[inventory/direct-replies/tum/G/through-3/clips.tsv](../../reproduce/inventory/direct-replies/tum/G/through-3/clips.tsv)|3|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/G/through-3/frames.tsv](../../reproduce/inventory/direct-replies/tum/G/through-3/frames.tsv)|531|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/G/through-3/labels.tsv](../../reproduce/inventory/direct-replies/tum/G/through-3/labels.tsv)|1058|`clip label in_vocab assigned_label n`|
|[inventory/direct-replies/tum/G/through-3/names.tsv](../../reproduce/inventory/direct-replies/tum/G/through-3/names.tsv)|16|`clip sample threshold frames_with_nodes nodes in_vocab out_of_vocab assigned_at_50 assigned_name_at_50 median_assigned_iou positions multiple any_name in_vocab_position`|
|[inventory/direct-replies/tum/G/through-3/pairs.tsv](../../reproduce/inventory/direct-replies/tum/G/through-3/pairs.tsv)|11|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/G/through-3/prefix.tsv](../../reproduce/inventory/direct-replies/tum/G/through-3/prefix.tsv)|44|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/G/through-3/summary.tsv](../../reproduce/inventory/direct-replies/tum/G/through-3/summary.tsv)|22|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/G/through-3/view.html](../../reproduce/inventory/direct-replies/tum/G/through-3/view.html)|-|`-`|
|[inventory/direct-replies/tum/G/through-4/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-4/calls.tsv.gz)|1798|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/G/through-4/candidates.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-4/candidates.tsv.gz)|11940|`clip frame pilot condition attempt node label in_vocab assigned assigned_label iou assigned_same threshold options names any_same …`|
|[inventory/direct-replies/tum/G/through-4/clips.tsv](../../reproduce/inventory/direct-replies/tum/G/through-4/clips.tsv)|4|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/G/through-4/frames.tsv](../../reproduce/inventory/direct-replies/tum/G/through-4/frames.tsv)|899|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/G/through-4/labels.tsv](../../reproduce/inventory/direct-replies/tum/G/through-4/labels.tsv)|1648|`clip label in_vocab assigned_label n`|
|[inventory/direct-replies/tum/G/through-4/names.tsv](../../reproduce/inventory/direct-replies/tum/G/through-4/names.tsv)|20|`clip sample threshold frames_with_nodes nodes in_vocab out_of_vocab assigned_at_50 assigned_name_at_50 median_assigned_iou positions multiple any_name in_vocab_position`|
|[inventory/direct-replies/tum/G/through-4/pairs.tsv](../../reproduce/inventory/direct-replies/tum/G/through-4/pairs.tsv)|13|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/G/through-4/prefix.tsv](../../reproduce/inventory/direct-replies/tum/G/through-4/prefix.tsv)|52|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/G/through-4/summary.tsv](../../reproduce/inventory/direct-replies/tum/G/through-4/summary.tsv)|26|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/G/through-4/view.html](../../reproduce/inventory/direct-replies/tum/G/through-4/view.html)|-|`-`|
|[inventory/direct-replies/tum/G/through-5/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-5/calls.tsv.gz)|2110|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/G/through-5/candidates.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-5/candidates.tsv.gz)|12114|`clip frame pilot condition attempt node label in_vocab assigned assigned_label iou assigned_same threshold options names any_same …`|
|[inventory/direct-replies/tum/G/through-5/clips.tsv](../../reproduce/inventory/direct-replies/tum/G/through-5/clips.tsv)|5|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/G/through-5/frames.tsv](../../reproduce/inventory/direct-replies/tum/G/through-5/frames.tsv)|1055|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/G/through-5/labels.tsv](../../reproduce/inventory/direct-replies/tum/G/through-5/labels.tsv)|1681|`clip label in_vocab assigned_label n`|
|[inventory/direct-replies/tum/G/through-5/matches.tsv](../../reproduce/inventory/direct-replies/tum/G/through-5/matches.tsv)|1|`condition body status calls files runs chars self_edges complete_edges standard_at eight_at first other`|
|[inventory/direct-replies/tum/G/through-5/names.tsv](../../reproduce/inventory/direct-replies/tum/G/through-5/names.tsv)|24|`clip sample threshold frames_with_nodes nodes in_vocab out_of_vocab assigned_at_50 assigned_name_at_50 median_assigned_iou positions multiple any_name in_vocab_position`|
|[inventory/direct-replies/tum/G/through-5/pairs.tsv](../../reproduce/inventory/direct-replies/tum/G/through-5/pairs.tsv)|15|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/G/through-5/prefix.tsv](../../reproduce/inventory/direct-replies/tum/G/through-5/prefix.tsv)|60|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/G/through-5/summary.tsv](../../reproduce/inventory/direct-replies/tum/G/through-5/summary.tsv)|30|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/G/through-5/view.html](../../reproduce/inventory/direct-replies/tum/G/through-5/view.html)|-|`-`|
|[inventory/direct-replies/tum/G/through-6/calls.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-6/calls.tsv.gz)|2370|`run task condition model mode output group source attempt server response outcome status chars prompt_tokens tokens …`|
|[inventory/direct-replies/tum/G/through-6/candidates.tsv.gz](../../reproduce/inventory/direct-replies/tum/G/through-6/candidates.tsv.gz)|12208|`clip frame pilot condition attempt node label in_vocab assigned assigned_label iou assigned_same threshold options names any_same …`|
|[inventory/direct-replies/tum/G/through-6/clips.tsv](../../reproduce/inventory/direct-replies/tum/G/through-6/clips.tsv)|6|`model clip closed planned start end elapsed_s total_boxes`|
|[inventory/direct-replies/tum/G/through-6/frames.tsv](../../reproduce/inventory/direct-replies/tum/G/through-6/frames.tsv)|1185|`clip frame ms source boxes names items dino_task caption graph kept_nodes kept_edges graph_self_edges graph_full_edges old graph_body …`|
|[inventory/direct-replies/tum/G/through-6/labels.tsv](../../reproduce/inventory/direct-replies/tum/G/through-6/labels.tsv)|1696|`clip label in_vocab assigned_label n`|
|[inventory/direct-replies/tum/G/through-6/matches.tsv](../../reproduce/inventory/direct-replies/tum/G/through-6/matches.tsv)|1|`condition body status calls files runs chars self_edges complete_edges standard_at eight_at first other`|
|[inventory/direct-replies/tum/G/through-6/names.tsv](../../reproduce/inventory/direct-replies/tum/G/through-6/names.tsv)|28|`clip sample threshold frames_with_nodes nodes in_vocab out_of_vocab assigned_at_50 assigned_name_at_50 median_assigned_iou positions multiple any_name in_vocab_position`|
|[inventory/direct-replies/tum/G/through-6/pairs.tsv](../../reproduce/inventory/direct-replies/tum/G/through-6/pairs.tsv)|17|`sample a b n both only_a only_b neither both_truncated`|
|[inventory/direct-replies/tum/G/through-6/prefix.tsv](../../reproduce/inventory/direct-replies/tum/G/through-6/prefix.tsv)|68|`sample condition rule calls truncated detected missed valid valid_flagged graph_flagged invalid invalid_flagged median_chars_after_pct truncated_call_s`|
|[inventory/direct-replies/tum/G/through-6/summary.tsv](../../reproduce/inventory/direct-replies/tum/G/through-6/summary.tsv)|34|`sample condition calls files payloads bodies shared_bodies largest shared shared_truncated shared_empty shared_graph descriptions truncated invalid empty …`|
|[inventory/direct-replies/tum/G/through-6/view.html](../../reproduce/inventory/direct-replies/tum/G/through-6/view.html)|-|`-`|
|[inventory/direct-replies/tum/rechecks/pilot/G/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/G/changes.tsv)|12|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/pilot/G/models.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/G/models.tsv)|4|`method frames joint sent_Q sent_G all_nodes_both all_nodes_Q all_nodes_G all_nodes_neither all_edges_both all_edges_Q all_edges_G all_edges_neither joint_nodes_both joint_nodes_Q joint_nodes_G …`|
|[inventory/direct-replies/tum/rechecks/pilot/G/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/G/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/pilot/G/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/G/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/pilot/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/outcomes.tsv.gz)|48|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/pilot/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/paired.tsv)|4|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/pilot/Q/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/Q/changes.tsv)|12|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/pilot/Q/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/Q/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/pilot/Q/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/Q/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/pilot/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/sent.tsv.gz)|24|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/pilot/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/servers.tsv)|2|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/pilot/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/pilot/summary.tsv)|16|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/outcomes.tsv.gz)|356|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/responses.jsonl.gz)|100|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/sent.tsv.gz)|178|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/tasks.tsv)|356|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk/timing.tsv)|100|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/Q/through-1/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-1/changes.tsv)|16|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/Q/through-1/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-1/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/through-1/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-1/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/outcomes.tsv.gz)|376|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/responses.jsonl.gz)|100|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/sent.tsv.gz)|188|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/tasks.tsv)|376|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg1_desk2/timing.tsv)|100|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/Q/through-2/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-2/changes.tsv)|16|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/Q/through-2/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-2/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/through-2/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-2/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/outcomes.tsv.gz)|1392|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/responses.jsonl.gz)|371|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/sent.tsv.gz)|696|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/tasks.tsv)|1392|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg2_desk/timing.tsv)|371|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/Q/through-3/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-3/changes.tsv)|16|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/Q/through-3/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-3/edge-cycles.tsv)|12|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/Q/through-3/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-3/edge-prefixes.tsv.gz)|571|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/rechecks/Q/through-3/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-3/edge-scenes.tsv)|12|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/Q/through-3/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-3/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/through-3/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-3/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/paired/through-6/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/edge-cycles.tsv)|6|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/paired/through-6/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/paired/through-6/edge-prefixes.tsv.gz)|2370|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/paired/through-6/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/paired/through-6/edge-scenes.tsv)|18|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/outcomes.tsv.gz)|1472|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/responses.jsonl.gz)|606|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/sent.tsv.gz)|736|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/tasks.tsv)|1472|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_long_office_household/timing.tsv)|606|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/Q/through-4/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-4/changes.tsv)|16|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/Q/through-4/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-4/edge-cycles.tsv)|12|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/Q/through-4/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-4/edge-prefixes.tsv.gz)|1177|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/rechecks/Q/through-4/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-4/edge-scenes.tsv)|24|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/Q/through-4/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-4/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/through-4/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-4/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/outcomes.tsv.gz)|624|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/responses.jsonl.gz)|387|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/sent.tsv.gz)|312|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/tasks.tsv)|624|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet/timing.tsv)|387|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/Q/through-5/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-5/changes.tsv)|16|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/Q/through-5/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-5/edge-cycles.tsv)|12|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/Q/through-5/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-5/edge-prefixes.tsv.gz)|1564|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/rechecks/Q/through-5/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-5/edge-scenes.tsv)|36|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/Q/through-5/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-5/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/through-5/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-5/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/outcomes.tsv.gz)|520|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/responses.jsonl.gz)|304|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/sent.tsv.gz)|260|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/tasks.tsv)|520|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/freiburg3_cabinet_validation/timing.tsv)|304|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/Q/through-6/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/changes.tsv)|16|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/Q/through-6/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/edge-cycles.tsv)|12|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/Q/through-6/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/edge-prefixes.tsv.gz)|1868|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/rechecks/Q/through-6/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/edge-scenes.tsv)|36|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/Q/through-6/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/Q/through-6/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/Q/through-6/summary.tsv)|8|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk/outcomes.tsv.gz)|356|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk/responses.jsonl.gz)|159|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk/sent.tsv.gz)|178|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk/tasks.tsv)|356|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk/timing.tsv)|159|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/G/through-1/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-1/changes.tsv)|20|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/G/through-1/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-1/edge-cycles.tsv)|12|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-1/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-1/edge-prefixes.tsv.gz)|159|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/rechecks/G/through-1/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-1/edge-scenes.tsv)|12|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-1/models.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-1/models.tsv)|4|`method frames joint sent_Q sent_G all_nodes_both all_nodes_Q all_nodes_G all_nodes_neither all_edges_both all_edges_Q all_edges_G all_edges_neither joint_nodes_both joint_nodes_Q joint_nodes_G …`|
|[inventory/direct-replies/tum/rechecks/G/through-1/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-1/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/through-1/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-1/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/outcomes.tsv.gz)|376|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/responses.jsonl.gz)|150|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/sent.tsv.gz)|188|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/tasks.tsv)|376|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg1_desk2/timing.tsv)|150|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/G/through-2/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-2/changes.tsv)|20|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/G/through-2/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-2/edge-cycles.tsv)|12|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-2/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-2/edge-prefixes.tsv.gz)|309|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/rechecks/G/through-2/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-2/edge-scenes.tsv)|12|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-2/models.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-2/models.tsv)|4|`method frames joint sent_Q sent_G all_nodes_both all_nodes_Q all_nodes_G all_nodes_neither all_edges_both all_edges_Q all_edges_G all_edges_neither joint_nodes_both joint_nodes_Q joint_nodes_G …`|
|[inventory/direct-replies/tum/rechecks/G/through-2/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-2/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/through-2/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-2/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg2_desk/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg2_desk/outcomes.tsv.gz)|1392|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg2_desk/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg2_desk/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg2_desk/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg2_desk/responses.jsonl.gz)|567|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/G/freiburg2_desk/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg2_desk/sent.tsv.gz)|696|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg2_desk/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg2_desk/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/G/freiburg2_desk/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg2_desk/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg2_desk/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg2_desk/tasks.tsv)|1392|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg2_desk/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg2_desk/timing.tsv)|567|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/G/through-3/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-3/changes.tsv)|20|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/G/through-3/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-3/edge-cycles.tsv)|12|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-3/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-3/edge-prefixes.tsv.gz)|876|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/rechecks/G/through-3/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-3/edge-scenes.tsv)|12|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-3/models.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-3/models.tsv)|4|`method frames joint sent_Q sent_G all_nodes_both all_nodes_Q all_nodes_G all_nodes_neither all_edges_both all_edges_Q all_edges_G all_edges_neither joint_nodes_both joint_nodes_Q joint_nodes_G …`|
|[inventory/direct-replies/tum/rechecks/G/through-3/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-3/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/through-3/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-3/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/outcomes.tsv.gz)|1472|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/responses.jsonl.gz)|753|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/sent.tsv.gz)|736|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/tasks.tsv)|1472|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_long_office_household/timing.tsv)|753|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/G/through-4/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-4/changes.tsv)|20|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/G/through-4/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-4/edge-cycles.tsv)|12|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-4/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-4/edge-prefixes.tsv.gz)|1629|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/rechecks/G/through-4/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-4/edge-scenes.tsv)|24|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-4/models.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-4/models.tsv)|4|`method frames joint sent_Q sent_G all_nodes_both all_nodes_Q all_nodes_G all_nodes_neither all_edges_both all_edges_Q all_edges_G all_edges_neither joint_nodes_both joint_nodes_Q joint_nodes_G …`|
|[inventory/direct-replies/tum/rechecks/G/through-4/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-4/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/through-4/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-4/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/outcomes.tsv.gz)|624|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/responses.jsonl.gz)|284|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/sent.tsv.gz)|312|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/tasks.tsv)|624|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet/timing.tsv)|284|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/G/through-5/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-5/changes.tsv)|20|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/G/through-5/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-5/edge-cycles.tsv)|12|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-5/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-5/edge-prefixes.tsv.gz)|1913|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/rechecks/G/through-5/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-5/edge-scenes.tsv)|36|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-5/models.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-5/models.tsv)|4|`method frames joint sent_Q sent_G all_nodes_both all_nodes_Q all_nodes_G all_nodes_neither all_edges_both all_edges_Q all_edges_G all_edges_neither joint_nodes_both joint_nodes_Q joint_nodes_G …`|
|[inventory/direct-replies/tum/rechecks/G/through-5/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-5/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/through-5/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-5/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/outcomes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/outcomes.tsv.gz)|520|`clip frame source model condition task Q G q_nodes g_nodes d_nodes kind reason dino_only status nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/responses.jsonl.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/responses.jsonl.gz)|202|`attempt payload raw request run task`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/sent.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/sent.tsv.gz)|260|`clip frame left right attempt_left attempt_right both_sent same_payload same_text same_status right_call_us`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/servers.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/servers.tsv)|1|`run server n_ctx total_slots props_sha256`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/tasks.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/tasks.tsv)|520|`run task condition state outcome attempt seconds kind server ready_s response tokens limit finish error nodes …`|
|[inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/timing.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/freiburg3_cabinet_validation/timing.tsv)|202|`task attempt start end config request seconds`|
|[inventory/direct-replies/tum/rechecks/G/through-6/changes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/changes.tsv)|20|`first condition frames overlap_pilot upstream_failed no_candidates calls cut output context both invalid empty with_nodes with_edges nodes_both …`|
|[inventory/direct-replies/tum/rechecks/G/through-6/edge-cycles.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/edge-cycles.tsv)|12|`condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-6/edge-prefixes.tsv.gz](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/edge-prefixes.tsv.gz)|2115|`clip frame condition attempt outcome boundary generated spare complete distinct last_run first3 single8 first8 width8 suffix_width …`|
|[inventory/direct-replies/tum/rechecks/G/through-6/edge-scenes.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/edge-scenes.tsv)|36|`scene condition outcome calls last_single8 single8 any3 any8 extra8 earlier8 longest_width8`|
|[inventory/direct-replies/tum/rechecks/G/through-6/models.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/models.tsv)|4|`method frames joint sent_Q sent_G all_nodes_both all_nodes_Q all_nodes_G all_nodes_neither all_edges_both all_edges_Q all_edges_G all_edges_neither joint_nodes_both joint_nodes_Q joint_nodes_G …`|
|[inventory/direct-replies/tum/rechecks/G/through-6/paired.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/paired.tsv)|2|`left right frames joint same_payload same_payload_same_body left_nodes right_nodes joint_left_nodes joint_right_nodes left_edges right_edges joint_left_edges joint_right_edges same_payload_right_us`|
|[inventory/direct-replies/tum/rechecks/G/through-6/summary.tsv](../../reproduce/inventory/direct-replies/tum/rechecks/G/through-6/summary.tsv)|12|`direct condition frames upstream_failed no_candidates calls cut at_output at_context both invalid empty with_nodes with_edges nodes edges …`|
|[tum_closeout.py](../../reproduce/tum_closeout.py)|-|`-`|
|[test_tum_closeout.py](../../reproduce/test_tum_closeout.py)|-|`-`|
|[inventory/direct-replies/tum/closed/dispatch.json.gz](../../reproduce/inventory/direct-replies/tum/closed/dispatch.json.gz)|-|`-`|
|[inventory/direct-replies/tum/closed/counts.tsv](../../reproduce/inventory/direct-replies/tum/closed/counts.tsv)|17|`method origin planned upstream_failed attempts ok invalid truncated attempt_us`|
|[inventory/direct-replies/tum/closed/files.tsv](../../reproduce/inventory/direct-replies/tum/closed/files.tsv)|35|`path bytes sha256`|
|[inventory/direct-replies/tum/closed/clock-steps.tsv](../../reproduce/inventory/direct-replies/tum/closed/clock-steps.tsv)|5|`attempt task before after delta_ms`|
|[inventory/direct-replies/tum/closed/stages.tsv](../../reproduce/inventory/direct-replies/tum/closed/stages.tsv)|8|`stage status start end elapsed_s attempts server ready_s gpu_samples gpu_mean_percent message`|

<details><summary>報告の表を開く　25表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`tum-pair-44c4e15a-L88`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/PAIRS.md?plain=1#L88-L93)|予備実験6枚で実際に再判定した結果|4|[関連 PAIRS.md](../../reproduce/inventory/direct-replies/tum/PAIRS.md)|
|[`tum-pair-44c4e15a-L124`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/PAIRS.md?plain=1#L124-L128)|連番や同じ単語が続く場合|3|[関連 PAIRS.md](../../reproduce/inventory/direct-replies/tum/PAIRS.md)|
|[`tum-pair-44c4e15a-L141`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/PAIRS.md?plain=1#L141-L148)|物体名の空欄が既に確定した打ち切り|6|[関連 PAIRS.md](../../reproduce/inventory/direct-replies/tum/PAIRS.md)|
|[`tum-pair-44c4e15a-L172`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/PAIRS.md?plain=1#L172-L177)|一つの関係が続く場合と複数の関係を巡回する場合|4|[関連 PAIRS.md](../../reproduce/inventory/direct-replies/tum/PAIRS.md)|
|[`tum-pair-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/RESULTS.md?plain=1#L11-L14)|出力が長引いた主な理由|2|[主資料 RESULTS.md](../../reproduce/inventory/direct-replies/tum/RESULTS.md)|
|[`tum-pair-L25`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/RESULTS.md?plain=1#L25-L32)|同じ写真で、どちらが物体や関係を返したか|6|[主資料 RESULTS.md](../../reproduce/inventory/direct-replies/tum/RESULTS.md)|
|[`tum-pair-L34`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/RESULTS.md?plain=1#L34-L38)|同じ写真で、どちらが物体や関係を返したか|3|[主資料 RESULTS.md](../../reproduce/inventory/direct-replies/tum/RESULTS.md)|
|[`tum-pair-L46`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/RESULTS.md?plain=1#L46-L53)|収録ごとに異なるグラフの失敗|6|[主資料 RESULTS.md](../../reproduce/inventory/direct-replies/tum/RESULTS.md)|
|[`tum-pair-L61`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/RESULTS.md?plain=1#L61-L66)|上限による停止と、通常終了後の不合格|4|[主資料 RESULTS.md](../../reproduce/inventory/direct-replies/tum/RESULTS.md)|
|[`tum-pair-L70`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/RESULTS.md?plain=1#L70-L73)|上限による停止と、通常終了後の不合格|2|[主資料 RESULTS.md](../../reproduce/inventory/direct-replies/tum/RESULTS.md)|
|[`tum-pair-L98`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/RESULTS.md?plain=1#L98-L104)|前段の打ち切りはどの再判定に影響するか|5|[主資料 RESULTS.md](../../reproduce/inventory/direct-replies/tum/RESULTS.md)|
|[`tum-pair-L112`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/RESULTS.md?plain=1#L112-L116)|枠の位置と物体名の一致|3|[主資料 RESULTS.md](../../reproduce/inventory/direct-replies/tum/RESULTS.md)|
|[`tum-pair-5fc75189-L11`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/closed/README.md?plain=1#L11-L16)|実行結果|4|[関連 README.md](../../reproduce/inventory/direct-replies/tum/closed/README.md)|
|[`tum-pair-5fc75189-L22`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/closed/README.md?plain=1#L22-L35)|実行結果|12|[関連 README.md](../../reproduce/inventory/direct-replies/tum/closed/README.md)|
|[`tum-pair-5fc75189-L45`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/closed/README.md?plain=1#L45-L54)|実験設定と時間|8|[関連 README.md](../../reproduce/inventory/direct-replies/tum/closed/README.md)|
|[`tum-pair-86b20315-L15`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/rechecks/README.md?plain=1#L15-L20)|両モデルで再判定した同じ写真|4|[関連 README.md](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)|
|[`tum-pair-86b20315-L28`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/rechecks/README.md?plain=1#L28-L33)|Gemmaの再判定 戸棚2までの1,185枚|4|[関連 README.md](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)|
|[`tum-pair-86b20315-L37`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/rechecks/README.md?plain=1#L37-L42)|Gemmaの再判定 戸棚2までの1,185枚|4|[関連 README.md](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)|
|[`tum-pair-86b20315-L46`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/rechecks/README.md?plain=1#L46-L49)|Gemmaの再判定 戸棚2までの1,185枚|2|[関連 README.md](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)|
|[`tum-pair-86b20315-L57`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/rechecks/README.md?plain=1#L57-L61)|Gemmaで同じ関係の組が繰り返された件数|3|[関連 README.md](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)|
|[`tum-pair-86b20315-L71`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/rechecks/README.md?plain=1#L71-L76)|Qwenの再判定 戸棚2までの1,185枚|4|[関連 README.md](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)|
|[`tum-pair-86b20315-L80`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/rechecks/README.md?plain=1#L80-L85)|Qwenの再判定 戸棚2までの1,185枚|4|[関連 README.md](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)|
|[`tum-pair-86b20315-L89`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/rechecks/README.md?plain=1#L89-L92)|Qwenの再判定 戸棚2までの1,185枚|2|[関連 README.md](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)|
|[`tum-pair-86b20315-L100`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/rechecks/README.md?plain=1#L100-L104)|Qwenで同じ関係の組が繰り返された件数|3|[関連 README.md](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)|
|[`tum-pair-86b20315-L118`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/direct-replies/tum/rechecks/README.md?plain=1#L118-L125)|収録ごとの根拠|6|[関連 README.md](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)|

</details>

**関連文書**

- [TUMの同じ画像でQwenとGemmaの直接生成を比べる手順](../../reproduce/inventory/direct-replies/tum/PAIRS.md)　`PAIRS.md`
- [DINOを使うと、直接グラフが打ち切られた写真でも関係を出せるか](../../reproduce/inventory/direct-replies/tum/rechecks/README.md)　`README.md`
- [TUM の記録と分析開始時点](../../reproduce/inventory/direct-replies/tum/closed/README.md)　`README.md`

**分析の問い**　[雑多な机の上の小物を個別に見つけられるか](../questions.md#desk) ｜ [Qwen 単体のどの作り方を比べるか](../questions.md#qwen) ｜ [Gemma 単体で枠と関係のどちらに改善の余地があるか](../questions.md#gemma) ｜ [机や戸棚の代表画像では出た物体が、同じ映像の別の時点でも記録されるか](../questions.md#tum-q-new) ｜ [同じコマのDINOとQwenで、同じ位置の枠に同じ名前を付けるか](../questions.md#tum-q-align) ｜ [実写の連続画像で反復警報を使うと、どの出力を早く止め過ぎるか](../questions.md#tum-q-alert) ｜ [DINOとQwenの名称が合わないのは、候補の選び方や照会語の影響か](../questions.md#tum-q-names) ｜ [Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か](../questions.md#tum-q-end) ｜ [説明文は返ってもグラフに物体を残せない画像は、同じ755枚で何枚あるか](../questions.md#direct-pair) ｜ [予備実験でDINOを使った再判定に実際に送れたコマはいくつか](../questions.md#tum-recheck-pilot) ｜ [Qwenの直接生成が止まったコマで、DINO併用後に関係は残るか](../questions.md#tum-verified-qwen-cut) ｜ [Qwenの再判定でも出力上限と文脈枠のどちらかに達するか](../questions.md#tum-verified-qwen-limits) ｜ [直接生成からQwenで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](../questions.md#tum-verified-qwen-delta) ｜ [Qwenで両方式とも実行できたコマだけを比較するとどうなるか](../questions.md#tum-verified-qwen-joint) ｜ [Qwenの再判定で複数の関係を順に繰り返す例はどれだけあるか](../questions.md#tum-verified-qwen-cycles) ｜ [Gemmaの直接生成が止まったコマで、DINO併用後に関係は残るか](../questions.md#tum-verified-gemma-cut) ｜ [Gemmaの再判定でも出力上限と文脈枠のどちらかに達するか](../questions.md#tum-verified-gemma-limits) ｜ [直接生成からGemmaで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](../questions.md#tum-verified-gemma-delta) ｜ [Gemmaで両方式とも実行できたコマだけを比較するとどうなるか](../questions.md#tum-verified-gemma-joint) ｜ [Gemmaの再判定で複数の関係を順に繰り返す例はどれだけあるか](../questions.md#tum-verified-gemma-cycles) ｜ [同じ方式と同じ実写で再判定したときのQwenとGemmaの違いは](../questions.md#tum-verified-gemma-models) ｜ [Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか](../questions.md#limit-current) ｜ [同じコマで、QwenとGemmaの片方だけが物体や関係を残したのは何枚か](../questions.md#tum-both-graphs) ｜ [同じ写真で説明とグラフの出力上限・文脈枠・反復はどちらのモデルに多いか](../questions.md#tum-both-end) ｜ [長さでは止まっていないのに、物体名の空欄や不採用の関係でグラフが使えなかったか](../questions.md#tum-both-invalid) ｜ [Qwen・Gemma・DINOのうち、同じ写真で検出位置と物体名が一致しやすい組はどれか](../questions.md#tum-both-overlap) ｜ [反復していても文字の周期が長いために見逃した例は何件か](../questions.md#tum-both-period) ｜ [同じ写真でQwenもGemmaもグラフが打ち切られたのは何枚か](../questions.md#tum-both-same) ｜ [グラフの打ち切りで、DINOを併用しても次の再判定に進めないのは何枚か](../questions.md#tum-both-ready) ｜ [完全な繰り返しのほかに連番や同一単語の多用も起きているか](../questions.md#tum-both-numbered) ｜ [上限を延ばしても物体名の空欄が残る出力はあるか](../questions.md#tum-both-blank) ｜ [机やオフィスで動いた方式でも、戸棚に変わると出力が減るか](../questions.md#tum-both-scene) ｜ [机・オフィス・戸棚の代表画像6枚を1枚ずつ比べると、どちらのモデルで物体と関係が残るか](../questions.md#tum-pilot-pair) ｜ [机や戸棚の同じ候補に対して、文字・E5・SigLIP・統合で何が変わるか](../questions.md#tum) ｜ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](../questions.md#single-history)

<a id="cap-extension"></a>

## 生成上限を延ばした実験014と016の同一入力を照合する

**再集計**　[上限を実際に延ばしたら、回答はどう変わったか](../../reproduce/inventory/generation-stops/extensions/README.md)

**日用品の再判定の出力上限**　512トークンで止まった47件は上限1,536で全件完了。消費した出力は513〜1,355トークン、中央値666。正解位置に対応した10件のうち正解は3件。　[原文 10〜10行](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/extensions/README.md?plain=1#L10-L10)

同じ指示で長さを変えたとき、回答を完了した例と、同じ文が続いた例を比べる。終了、内容の正誤、収納先の検索を別に見る。

|分析用の資料|データ行|先頭の列・フィールド|
|---|---:|---|
|[inventory/generation-stops/extensions/pairs014.tsv](../../reproduce/inventory/generation-stops/extensions/pairs014.tsv)|160|`model mode image sha256 prompt first later tokens1 tokens2 spare1 spare2 chars1 chars2 same prefix sentence1 …`|
|[inventory/generation-stops/extensions/pairs016.tsv](../../reproduce/inventory/generation-stops/extensions/pairs016.tsv)|47|`source sample repeat first later delta prompt empty auxiliary matched held correct wrong`|
|[inventory/generation-stops/extensions/summary016.tsv](../../reproduce/inventory/generation-stops/extensions/summary016.tsv)|3|`sample n repeat_cut empty auxiliary min median max le512 le640 le768 le1024 le1280 le1536 matched correct …`|
|[inventory/generation-stops/extensions/usage016.tsv](../../reproduce/inventory/generation-stops/extensions/usage016.tsv)|102|`source arm run attempt response cap prompt generated spare boundary empty auxiliary`|

<details><summary>報告の表を開く　2表</summary>

|表のID|見出し|行数|掲載文書|
|---|---|---:|---|
|[`cap-extension-L7`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/extensions/README.md?plain=1#L7-L10)|上限を実際に延ばしたら、回答はどう変わったか|2|[主資料 README.md](../../reproduce/inventory/generation-stops/extensions/README.md)|
|[`cap-extension-L25`](https://github.com/TakashiSasaki/SceneGraph/blob/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/generation-stops/extensions/README.md?plain=1#L25-L32)|016 回答を完了できた例|6|[主資料 README.md](../../reproduce/inventory/generation-stops/extensions/README.md)|

</details>

**分析の問い**　[Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か](../questions.md#tum-q-end) ｜ [冒頭で同じ形の自己関係が何件続いたら、物体を失わずに反復を検知できたか](../questions.md#tum-q-rules) ｜ [512で切れたGemmaの日用品判定は、何トークンで回答を終えられたか](../questions.md#cap-gemma) ｜ [上限を延ばしても、Qwenが同じ文を繰り返した実例はあるか](../questions.md#cap-qwen) ｜ [Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか](../questions.md#limit-current) ｜ [出力の枠が短いとき、文脈を使い切ったとき、文字列を繰り返したときをどう区別するか](../questions.md#limit-context) ｜ [同じ写真で説明とグラフの出力上限・文脈枠・反復はどちらのモデルに多いか](../questions.md#tum-both-end) ｜ [反復や出力上限への対策で有用な情報が増えたか](../questions.md#repetition)
