# 問いごとの分析手順

[総目次](README.md) ｜ [収納の質問一覧](cases.md) ｜ [収録した版 f549e1e5](https://github.com/TakashiSasaki/SceneGraph/tree/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8)

順序は分析するときの推奨順です。先頭が主な比較、その後は説明・失敗の内訳・追試を調べる資料です。リンク先で実際の結果、指標、追加のデータを確認できます。

## 場面から探す

<a id="shelf"></a>

### 棚の何段目にどの瓶や容器があるか

p01〜p03 で紫のラベル、赤い蓋、P7を比較する。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　写真ごとの指定物品と棚板。物品の順位、段との関係、指定経路の順に一致を見る。

**最初に開く資料**　[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [summary.tsv](../experiments/016/still_storage/reports/all/summary.tsv)

写真ごとに対象の枠が合うか、棚板との向きが合うか、経路全段が残るかを順に見る。

**解釈の範囲**　同じ種類の別の瓶も候補になる。段が正しくても対象物を取り違えていないか画像で確認。

**[比較する行と列を確認](examples.md#shelf)**　`python -X utf8 catalog/query.py --example shelf`

**関連する分析**　[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [写真を指定して探すとき候補を何件出すか](series/016.md#where) → [収納写真で位置・名前・読める印字のどこが欠けたか](series/016.md#visible) → [写真を指定せず全24枚から所在を探す](series/016.md#across) → [棚・箱・本の実写56枚で DINO の検出を比較](series/016.md#photos) → [別の実写60枚でも検出方法の順位が保たれるか](series/016.md#replica) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

<a id="crowded"></a>

### 箱に多数の物が重なっていても、何個どこにあるか

実写の同型品6枚では46個体に枠が当たった一方で候補は109枠あり、個数一致は0枚。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ配置の各個体と写真単位の個数。枠の一対一照合と、総数が合う写真の数を分ける。

**最初に開く資料**　[実験016 実写の箱で同型品と重なった日用品の位置・数を数える](../experiments/016/bin_media/RESULTS.md) ／ [details.jsonl](../experiments/016/bin_media/reports/bin-armbench-v1/details.jsonl)

p04〜p06 と実写30枚から始め、別20配置・合成32枚で個体の回収、余分な枠、個数一致を分ける。

**解釈の範囲**　同じ配置の別視点と独立した配置を区別。密度の違う資料を一つの率にまとめない。

**[比較する行と列を確認](examples.md#crowded)**　`python -X utf8 catalog/query.py --example crowded`

**関連する分析**　[実写の箱で同型品と重なった日用品の位置・数を数える](series/016.md#bin) → [DINO の既存候補から重複を抑えて数え直す](series/016.md#count) → [WISDOM の別20配置で直接個数と検出を照合](series/016.md#count-repeat) → [直接回答、位置検出、グラフからの個数](series/016.md#count-graph) → [個数を候補上限に使う効果と親箱の辺での脱落](series/016.md#count-cap) → [20点以上が重なる箱で個数・位置を比較](series/016.md#dense) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall) ／ [箱や棚の直下の物品を列挙できるか](targets.md#direct) ／ [中身の個数をいくつ間違えるか](targets.md#mae)

[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

<a id="room"></a>

### 部屋のどこに何があり、移動したか

p07〜p09 の花瓶、ホワイトボード、小箱で位置と隣接・支持関係を確認。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　写真ごとの対象と家具。場所を示す関係を照合する。移動は別の時系列で調べる。

**最初に開く資料**　[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [summary.tsv](../experiments/016/still_storage/reports/all/summary.tsv)

静止画の直接の相手を見た後、合成の room で視点変更と物の移動を対応付ける。

**解釈の範囲**　画像上の左右や近さと、部屋の座標や収納関係を区別。一定期間の実室内での保証は未確認。

**[比較する行と列を確認](examples.md#room)**　`python -X utf8 catalog/query.py --example room`

**関連する分析**　[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [物品の候補を1件から3件に増やす](series/reproduce.md#location) → [連続撮影の予備試験と隣接・支持・項目順](series/016.md#baselines) → [撮り直しで変わったのは視点か物の配置か](series/016.md#revisit) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [合成3Dの8場面24配置で物品・収納履歴を評価](series/016.md#synthetic) → [最後に見た写真から収納先までたどる](series/016.md#continuity) → [机・戸棚・部屋で段階ごとの候補と親を調べる](series/016.md#tum-compare) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q)

[実写6枚で2方式の検索候補と親の枠を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/view.html) ／ [比較表・検索例・注意点](../reproduce/inventory/tum-stages/README.md)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

<a id="desk"></a>

### 雑多な机の上の小物を個別に見つけられるか

p10〜p12 のノートPC、キーボード、携帯電話で検出から案内まで追う。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ質問の小物と机。先頭に来るか、どの机か、経路が合うかを分ける。

**最初に開く資料**　[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [summary.tsv](../experiments/016/still_storage/reports/all/summary.tsv)

写真内の重複した机や候補の統合前後を確認。TUMの映像は再確認できるコマと質問の対応から見る。

**解釈の範囲**　机の候補を一つにまとめることと正しい品を選ぶことを別集計にする。

**[比較する行と列を確認](examples.md#desk)**　`python -X utf8 catalog/query.py --example desk`

**関連する分析**　[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [複数の親候補と重複した机に対する案内を一つにする](series/016.md#resolve) → [収納写真で位置・名前・読める印字のどこが欠けたか](series/016.md#visible) → [家庭用品・机・合成収納で生成設定を変える](series/reproduce.md#repetition) → [動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery) → [同じ机で最後の候補時刻が合うと、物品の枠も合うか](series/reproduce.md#desk-i5) → [日本語の質問から I5 再確認用のコマへ](series/016.md#bridge) → [全景と切り出しで同じ対象の判定を比較](series/016.md#local) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [机・戸棚・部屋で段階ごとの候補と親を調べる](series/016.md#tum-compare) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

[箱の候補と応答の状態を2方式で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/requery/view.html) ／ [切り替え方と全コマの画像の取得](../reproduce/inventory/requery/README.md#同じコマに2つの候補を重ねる)

[実写6枚で2方式の検索候補と親の枠を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/view.html) ／ [比較表・検索例・注意点](../reproduce/inventory/tum-stages/README.md)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

<a id="books"></a>

### 本棚で書名、巻号、右隣の本まで探せるか

開発8枚24問には「2」だけでは区別できない別の書名がある。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　書籍やケースの質問と指定位置。正しい写真を選べても、違う巻に枠を出す例を数える。

**最初に開く資料**　[実験016 巻号の位置はグラフに残るか、周囲の語で絞れるか](../experiments/016/book_graphs/README.md) ／ [summary.tsv](../experiments/016/book_graphs/reports/summary.tsv)

p13〜p15 と本棚専用資料で、背表紙の検出、文字の読み取り、候補の順位、隣の本まで順に比較。

**解釈の範囲**　写真が合っても巻号を読めたとは限らない。指定語の位置と同点も調べる。

**[比較する行と列を確認](examples.md#books)**　`python -X utf8 catalog/query.py --example books`

**関連する分析**　[巻号の位置はグラフに残るか、周囲の語で絞れるか](series/016.md#book-graph) → [本棚の書名、巻号、ケースの印字で検索](series/016.md#book) → [DINO の切り出しと正解位置で文字の読み取りを比較](series/016.md#book-read) → [同種の本から指定の巻を選べるか](series/016.md#labels) → [写真を指定せず全24枚から所在を探す](series/016.md#across) → [1秒ごとの実写動画検索に OCR を加える](series/016.md#video-ocr) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

<a id="warehouse"></a>

### 倉庫のコンテナと中身をどこまで記録できるか

実写LOCOは6枚299枠・12問。p16 と p17 には中身を特定できるかを問う設問もある。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ6枚の容器の注釈枠。外枠と種類を照合する。内部の在庫は別の課題で調べる。

**最初に開く資料**　[実験016 実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md) ／ [questions.jsonl](../experiments/016/rack_eval/reports/gpu/questions.jsonl)

積み荷は位置、分類、個数の順に比較。中身の追跡は p18 と合成 warehouse の視点追加および収納履歴を使う。

**解釈の範囲**　閉じた実物の中身は外観だけで断定できない。実写の外枠と合成の経路は別に報告。

**[比較する行と列を確認](examples.md#warehouse)**　`python -X utf8 catalog/query.py --example warehouse`

**関連する分析**　[実写の倉庫ラックでコンテナ・パレットの位置と個数](series/016.md#rack) → [倉庫写真の分割と小さい荷物の検出](series/016.md#rack-tile) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [外箱だけ見えるときに根拠が残る収納経路](series/016.md#oracle) → [物品を最後に見た時とその後の移動を両方引用できるか](series/016.md#timeline) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views)

[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

<a id="boxes"></a>

### どの箱に何が入っているか、似た箱を区別できるか

p19〜p21 で赤い菓子、曲がった金具、P7の直接の親を確認。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ物品と直接の親箱。提示する候補の数を揃えて親箱の選び方を比べる。

**最初に開く資料**　[追試・追加分析 物品を列挙した候補が正しい所在案内につながるか](../reproduce/cases/location/inventory/links/RESULTS.md) ／ [trials.tsv](../reproduce/cases/location/inventory/links/trials.tsv)

質問対象と相手が両方提示されたか、正しい相手と向きを選んだかを追い、候補を増やした効果を比較。

**解釈の範囲**　箱があった場所、最後に見た中身、今の中身は異なる。全箱の在庫は一覧設問で別に検証。

**[比較する行と列を確認](examples.md#boxes)**　`python -X utf8 catalog/query.py --example boxes`

**関連する分析**　[物品を列挙した候補が正しい所在案内につながるか](series/reproduce.md#links) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [物品の候補を1件から3件に増やす](series/reproduce.md#location) → [両モデルの合意と物品・収納先の候補被覆](series/016.md#agree) → [複数の親候補と重複した机に対する案内を一つにする](series/016.md#resolve) → [箱の見落としと名称の読み替え、前後の映像](series/016.md#box) → [動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

**実用の目標**　[箱や棚の直下の物品を列挙できるか](targets.md#direct)

[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)

[箱の動画の末尾1枚、8枚、60枚を比べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/control/view.html) ／ [質問別の時刻](../reproduce/inventory/box-history/control/README.md)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

<a id="nested"></a>

### 多段の入れ子で物品から内箱・外箱までたどれるか

合成6枚の72条件では全432グラフ中44件が完成。未完成も含め指定の直接辺は延べ0/4,752、2段は0/2,304。

**抽出例の根拠**　静止画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ場面にある直接辺と2段の経路。一段ごとの正方向と経路全体を分け、未完成のグラフも残す。

**最初に開く資料**　[追試・追加分析 入れ子収納で中身から直接の親箱まで残ったか](../reproduce/DIRECT_EDGES.md) ／ [direct-edges.tsv](../reproduce/results/direct-edges.tsv)

p22〜p24 で対象を探し、検出、同時提示、向き、経路のどこで途切れたかを確認。開封動画で別途照合。

**解釈の範囲**　分母には同じ関係の繰り返しを含む。独立した数千個の物品を調べた結果として扱わない。

**[比較する行と列を確認](examples.md#nested)**　`python -X utf8 catalog/query.py --example nested`

**関連する分析**　[入れ子収納で中身から直接の親箱まで残ったか](series/reproduce.md#direct) → [入れ子収納の全72条件をどう比較するか](series/016.md#grid) → [箱・中身を見つけ、同じ判定に入れられたか](series/016.md#grid-items) → [P7 ボトルと親箱を同時に見せたらどうなるか](series/reproduce.md#p7) → [P7 の入れ物を主語・目的語の順で取り違えるか](series/reproduce.md#p7-order) → [物品列挙・局所検出・関係確認を分けた段階方式](series/016.md#stage) → [外箱だけ見えるときに根拠が残る収納経路](series/016.md#oracle) → [開封・包み・下段を日本語で探す](series/016.md#nested) → [入れ子と室内で列挙・確認・関係の処理を再現する](series/reproduce.md#stage-check) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views)

**実用の目標**　[内箱や袋をたどって中身を漏れなく列挙できるか](targets.md#recursive) ／ [中身の個数をいくつ間違えるか](targets.md#mae)

[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

## 静止画とモデル

<a id="still"></a>

### 静止画1枚から作ったシーングラフを何で比較するか

一般の実写は015の独立60枚、収納の案内は016の24枚から始める。

**抽出例の根拠**　静止画 ／ 指定した関係　[ほかの根拠と比べる](basis.md)

**比較の単位**　一般画像ごとの指定正例1件。両端が見つかったか、向きまで合うかを開発と独立で分ける。

**最初に開く資料**　[実験015 独立60枚で DINO の候補置換と追加を検証](../experiments/015/replication/INDEPENDENT.md) ／ [contrasts.tsv](../experiments/015/replication/reports/test/contrasts.tsv)

1枚1正例の両端と有向辺は同じ画像の増減で比較。収納は対象、直接の相手、全段、一覧の指標を使い分ける。

**解釈の範囲**　開発8枚は40枚に含まれる。実験番号をまたいで分母を加算しない。

**[比較する行と列を確認](examples.md#still)**　`python -X utf8 catalog/query.py --example still`

**関連する分析**　[独立60枚で DINO の候補置換と追加を検証](series/015.md#test) → [静止画36条件と追加試験の読み方](series/015.md#overview) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) → [実写40枚で物体と有向関係を照合する基準](series/003.md#base) → [固定36条件の動作確認、開発8枚・40枚と分離監査](series/015.md#batches) → [どの画像で検出・関係が改善または悪化したか](series/015.md#dev) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="qwen"></a>

### Qwen 単体のどの作り方を比べるか

独立60枚の conditions 表で models=Q を選ぶ。X01〜X12の詳細は単体追加表で読む。

**抽出例の根拠**　静止画 ／ 指定した関係　[ほかの根拠と比べる](basis.md)

**比較の単位**　独立60枚の同じ正例。候補の出し方で両端の回収と指定関係がどう変わるかを見る。

**最初に開く資料**　[実験015 独立60枚で DINO の候補置換と追加を検証](../experiments/015/replication/INDEPENDENT.md) ／ [contrasts.tsv](../experiments/015/replication/reports/test/contrasts.tsv)

直接出力、列挙からの関係判定、ペアごとの質問、自由記述を分ける。失敗、両端、正方向の一致、時間を並べる。

**解釈の範囲**　4Bと35Bの比較には系列や量子化の差がある。正解枠を使う対照を単体の通常推論に含めない。

**[比較する行と列を確認](examples.md#qwen)**　`python -X utf8 catalog/query.py --example qwen`

**関連する分析**　[独立60枚で DINO の候補置換と追加を検証](series/015.md#test) → [Qwen 単体・Gemma 単体の質問形式と方向](series/015.md#solo) → [独立側の追加方式と親・子実行の照合](series/015.md#extend) → [自由な JSON の表現ゆれと本当の欠落](series/015.md#plain) → [Qwen4 35B Q2_K と Qwen3-VL 4B Q4_K_M](series/007.md#qsize) → [候補の取りこぼしと関係の失敗を切り分ける](series/004.md#follow) → [全景と2〜4物体の切り出し](series/008.md#crop) → [関係列挙と述語・方向別の質問](series/009.md#yesno) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="gemma"></a>

### Gemma 単体で枠と関係のどちらに改善の余地があるか

独立60枚は models=G で抽出。013は指定80物体での枠の基準。

**抽出例の根拠**　静止画 ／ 指定した関係　[ほかの根拠と比べる](basis.md)

**比較の単位**　独立60枚の同じ正例。物体の欠落、関係の欠落、生成の失敗を区別する。

**最初に開く資料**　[実験015 独立60枚で DINO の候補置換と追加を検証](../experiments/015/replication/INDEPENDENT.md) ／ [contrasts.tsv](../experiments/015/replication/reports/test/contrasts.tsv)

単体の関係の向きと空出力を見て、反復の抑制、品名の長さ、判定打ち切りの影響を同じ入力で確認。

**解釈の範囲**　形式合格と物品が記録されたことを分ける。反復した例だけの救済率を全体に当てはめない。

**[比較する行と列を確認](examples.md#gemma)**　`python -X utf8 catalog/query.py --example gemma`

**関連する分析**　[独立60枚で DINO の候補置換と追加を検証](series/015.md#test) → [Qwen 単体・Gemma 単体の質問形式と方向](series/015.md#solo) → [Gemma 4 E4B・Qwen・DINO の枠を比較](series/013.md#three) → [品名を短く指定すると見落としは減るか](series/reproduce.md#brief) → [反復ペナルティで収納先の検出は良くなるか](series/reproduce.md#penalty-panel) → [家庭用品・机・合成収納で生成設定を変える](series/reproduce.md#repetition) → [Gemma の物品名の反復を抑える](series/016.md#retry) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="dino"></a>

### Grounding DINO 単独で何が分かるか

物体の検出、位置規則で辺を作ったグラフ、名前を使う検索を別に読む。

**抽出例の根拠**　静止画 ／ 指定した関係　[ほかの根拠と比べる](basis.md)

**比較の単位**　開発40枚の指定物体80件。片側の検出と両端の検出を比べる。辺は別の判断を要する。

**最初に開く資料**　[実験015 Grounding DINO 単独の検出とグラフ化](../experiments/015/DEV40_DETECTOR.md) ／ [dev40-v1-detector.json](../experiments/015/measurements/dev40-v1-detector.json)

一般の開発40枚と収納用品56枚で検出を調べ、別の60枚と収納24枚で語彙、位置、種類、見逃しを追う。

**解釈の範囲**　ここでのDINOは Grounding DINO Tiny。規則で付けた関係は検出器自体が回答した関係と分ける。

**[比較する行と列を確認](examples.md#dino)**　`python -X utf8 catalog/query.py --example dino`

**関連する分析**　[Grounding DINO 単独の検出とグラフ化](series/015.md#dino) → [DINO の閾値、候補上限、局所再検出の効果](series/015.md#detector) → [棚・箱・本の実写56枚で DINO の検出を比較](series/016.md#photos) → [別の実写60枚でも検出方法の順位が保たれるか](series/016.md#replica) → [DINO の照会語と規則で収納関係を増やす](series/016.md#vocab) → [登録語の選び方と日本語検索への影響](series/016.md#lexical) → [家庭用品の枠・名称・検索を通した再集計](series/reproduce.md#house) → [終了した処理と画像ごとの未出力を分ける](series/reproduce.md#checkpoints) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

<a id="add"></a>

### DINO を足すと Qwen や Gemma の何が改善するか

独立60枚で両端はQwen 52→57、Gemma 48→58。指定関係は14→14、6→7。

**抽出例の根拠**　静止画 ／ 指定した関係　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ独立60枚、事前指定した4対。追加で拾えた画像と失った画像を両端・指定関係で分ける。

**最初に開く資料**　[実験015 独立60枚で DINO の候補置換と追加を検証](../experiments/015/replication/INDEPENDENT.md) ／ [contrasts.tsv](../experiments/015/replication/reports/test/contrasts.tsv)

判定器を固定し、候補を置換する比較と候補を追加する比較を分ける。増減、逆向き併記、区間、追加費用も確認。

**解釈の範囲**　各画像の選定正例1件に限定。辺全体の適合率や収納検索の成功率を示す値ではない。

**[比較する行と列を確認](examples.md#add)**　`python -X utf8 catalog/query.py --example add`

**関連する分析**　[独立60枚で DINO の候補置換と追加を検証](series/015.md#test) → [独立側の追加方式と親・子実行の照合](series/015.md#extend) → [どの画像で検出・関係が改善または悪化したか](series/015.md#dev) → [検出と関係判定を入れ替えた二要因の効果](series/015.md#factor) → [追加した単体・併用方式の比較と費用](series/015.md#extra) → [Qwen・Gemma・DINO の単独と全7組で検出](series/reproduce.md#seven) → [物品を列挙した候補が正しい所在案内につながるか](series/reproduce.md#links) → [動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery) → [入れ子と室内で列挙・確認・関係の処理を再現する](series/reproduce.md#stage-check) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

[箱の候補と応答の状態を2方式で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/requery/view.html) ／ [切り替え方と全コマの画像の取得](../reproduce/inventory/requery/README.md#同じコマに2つの候補を重ねる)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="direct-photo"></a>

### 同じ写真で説明文と直接生成のどちらから探せるか

Qwenで38枚に直接グラフを求めると正常終了38枚、物体がある写真は0枚。説明文は13枚で完了し、25枚は出力上限に達した。

**抽出例の根拠**　静止画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ写真への説明文と直接生成したグラフ。生成完了、空出力、検索できる候補を順に数える。

**最初に開く資料**　[追試・追加分析 公開静止画の記述・直接生成と過去の10枚の重複](../reproduce/inventory/public-stills/direct/README.md) ／ [methods.tsv](../reproduce/inventory/public-stills/direct/methods.tsv)

QwenとGemmaでR0記述とR1直接生成を比較。写真ごとに出力上限、形式、空の結果、文字検索での提示、位置の一致を順に調べる。

**解釈の範囲**　記述はI0の文字検索で枠なし。直接生成のI4と位置の得点を比較しない。10枚分の先行結果を重複して数えない。

**[比較する行と列を確認](examples.md#direct-photo)**　`python -X utf8 catalog/query.py --example direct-photo`

**関連する分析**　[公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [形式は正しいのに空のグラフが返る頻度](series/reproduce.md#health) → [独立60枚で DINO の候補置換と追加を検証](series/015.md#test) → [Qwen 単体・Gemma 単体の質問形式と方向](series/015.md#solo) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine)

[同じ写真で単体と併用の候補の採否・競合を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/view.html) ／ [入力・検索例・原画を重ねる方法](../reproduce/inventory/public-stills/refine/README.md)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="all-models"></a>

### 3モデル全7通りで物品と収納先を両方見つけられるか

収納の実写16問でDINOにQwenを加えると、両端を検出できた写真は7→9、選択肢に入った写真は6→7。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　実写16問の物品と相手。単体3通りと併用4通りで両端の検出と同時提示を比べる。

**最初に開く資料**　[追試・追加分析 Qwen・Gemma・DINO の単独と全7組で検出](../reproduce/cases/location/inventory/RESULTS.md) ／ [totals.tsv](../reproduce/cases/location/inventory/totals.tsv)

同じ写真で候補生成と選択までを追い、全7組の検出と判定モデルごとの結果を対応付ける。

**解釈の範囲**　候補の組み合わせと後段で関係を決めたモデルを別々に記録。3モデル合流での改善は一律には認められない。

**[比較する行と列を確認](examples.md#all-models)**　`python -X utf8 catalog/query.py --example all-models`

**関連する分析**　[Qwen・Gemma・DINO の単独と全7組で検出](series/reproduce.md#seven) → [物品を列挙した候補が正しい所在案内につながるか](series/reproduce.md#links) → [物品の候補を1件から3件に増やす](series/reproduce.md#location) → [両モデルの合意と物品・収納先の候補被覆](series/016.md#agree) → [Qwen・Gemma の列挙で DINO の物品候補を絞る](series/016.md#fusion) → [検出と関係判定を入れ替えた二要因の効果](series/015.md#factor) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="relay"></a>

### Qwen と Gemma のどちらが説明を書き、どちらが辺を選ぶべきか

014は40枚・1,102候補組。直接判定、全景記述、組別の記述からの抽出を比較できる。

**抽出例の根拠**　静止画 ／ 指定した関係　[ほかの根拠と比べる](basis.md)

**比較の単位**　開発40枚、固定した候補の組。説明側と判断側を入れ替え、同じ指定関係の回収を調べる。

**最初に開く資料**　[実験014 Qwen と Gemma で記述・抽出・直接判定を分担](../experiments/014/RESULTS_v2.md) ／ [analysis_v2.json](../experiments/014/analysis_v2.json)

候補を揃え、記述側と抽出側の一方だけを変える。出力が途切れた件数と最終回収を両方示す。

**解釈の範囲**　固定したQwen候補に基づく。自由文そのものの意味の判定は人手未審査。

**[比較する行と列を確認](examples.md#relay)**　`python -X utf8 catalog/query.py --example relay`

**関連する分析**　[Qwen と Gemma で記述・抽出・直接判定を分担](series/014.md#pipelines) → [静止画40枚で項目順と関係判定器の効果を照合](series/reproduce.md#paired) → [検出と関係判定を入れ替えた二要因の効果](series/015.md#factor) → [主語・述語・目的語の出力順を変えた比較](series/015.md#field) → [生成が打ち切られた記述の追跡](series/014.md#truncation)

<a id="open-caption"></a>

### 自由記述で物体数の指定や形式制約は必要か

011と012は同一の342切り出しを質問の違いだけで比較できる。

**抽出例の根拠**　静止画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ切り出しへの指示の対。物体数を指定したときの完了率と処理時間を比べる。

**最初に開く資料**　[実験012 同じ切り出しを物体数の指定なしで記述](../experiments/012/RESULTS.md) ／ [comparison.json](../experiments/012/comparison.json)

正解枠由来40と検出枠由来302を分け、記述量、切れ、対応、後段の抽出を照合。X01は別資料で再解釈。

**解釈の範囲**　空白の審査欄を不正解扱いしない。自由文の正答率を形式合格で代用しない。

**[比較する行と列を確認](examples.md#open-caption)**　`python -X utf8 catalog/query.py --example open-caption`

**関連する分析**　[同じ切り出しを物体数の指定なしで記述](series/012.md#no-count) → [個数だけ指定して切り出し画像を自由記述](series/011.md#with-count) → [自由な JSON の表現ゆれと本当の欠落](series/015.md#plain) → [014・015の人手審査の方法と負担](series/015.md#review) → [方式名を隠して候補と辺を目視する](series/reproduce.md#blind) → [Qwen と Gemma で記述・抽出・直接判定を分担](series/014.md#pipelines) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials)

<a id="direction"></a>

### 親子や主語・目的語が逆になる原因は何か

開発40枚の44方式で項目順を比較し、正解枠、予測枠、収納24枚で再点検できる。

**抽出例の根拠**　静止画 ／ 指定した関係　[ほかの根拠と比べる](basis.md)

**比較の単位**　開発40枚の同じ向き付き正例。候補を固定し、正方向の増減と逆方向の増減を別々に数える。

**最初に開く資料**　[追試・追加分析 静止画40枚で項目順と関係判定器の効果を照合](../reproduce/order/PAIRED.md) ／ [contrasts.tsv](../reproduce/order/paired/contrasts.tsv)

同じ画像・候補を維持して提示順、出力順、モデルを切り替える。両向き併記と逆向きだけの辺を別集計。

**解釈の範囲**　単純に辺を反転する対照とも比べる。向きだけでは複数の親の問題が残る。

**[比較する行と列を確認](examples.md#direction)**　`python -X utf8 catalog/query.py --example direction`

**関連する分析**　[静止画40枚で項目順と関係判定器の効果を照合](series/reproduce.md#paired) → [主語・述語・目的語の出力順を変えた比較](series/015.md#field) → [正解枠で候補順と JSON キー順を交差](series/015.md#gold) → [予測枠での役割指定と辺の形式](series/015.md#pair) → [追加正例と切り出しで項目順・候補順を再点検](series/015.md#order) → [物品と親の逆転を主語先行の出力で減らせるか](series/016.md#subject) → [P7 の入れ物を主語・目的語の順で取り違えるか](series/reproduce.md#p7-order) → [入れ子収納・本棚・倉庫・日用品で出力順を変える](series/016.md#schema) → [ID順、正逆方向、質問表現による偏り](series/010.md#wording) → [正解枠・候補順・回答上限・時刻引用の原記録](series/reproduce.md#aux-raw) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

<a id="diagram-items"></a>

### 8場面の合成図で物品の位置・名前・収納先のどこまで合うか

同じ194物品で、位置と名前の一致は直接生成のQwenが1件、Gemmaが16件。DINOの低閾値では位置33件、名前0件。

**抽出例の根拠**　静止画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　合成図8枚に描いた194物品。位置、種類、親も検出できたかを照合する。

**最初に開く資料**　[追試・追加分析 合成図の物品と親の位置、名前、関係の向きを照合する](../reproduce/inventory/diagrams/README.md) ／ [methods.tsv](../reproduce/inventory/diagrams/methods.tsv)

比較画面で場面と物品を指定し、枠を見ながら方式を選ぶ。親の候補が出たかと、正しい方向で結べたかを別々に調べる。

**解釈の範囲**　日本語の模式図8枚。正常な出力を得られない物品も分母に含む。実写や実環境の成績とは別。

**[比較する行と列を確認](examples.md#diagram-items)**　`python -X utf8 catalog/query.py --example diagram-items`

**関連する分析**　[合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [台本画像の不足時刻と情報を補う対照](series/016.md#script) → [合成3Dの8場面24配置で物品・収納履歴を評価](series/016.md#synthetic) → [連続撮影の予備試験と隣接・支持・項目順](series/016.md#baselines) → [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

<a id="diagram-arrow"></a>

### 箱と中身が両方見つかっても矢印が逆になるか

合成図では物品と親に重なる別の枠が延べ63件。物品から親への関係は0件で、逆向きは35件。白いアダプターと収納箱は名称が合っても向きが逆。

**抽出例の根拠**　静止画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　合成図の物品と指定した親。両端で別々の枠を拾えた組の正方向と逆方向を照合する。

**最初に開く資料**　[追試・追加分析 合成図の物品と親の位置、名前、関係の向きを照合する](../reproduce/inventory/diagrams/README.md) ／ [methods.tsv](../reproduce/inventory/diagrams/methods.tsv)

R6-noD-Q の白いアダプターを開く。台本の経路と元の出力の主語・目的語を照合し、親が競合した場合の扱いを確認する。

**解釈の範囲**　枠の重なり0.5以上。重なる別の候補があるかを調べた診断で、逆転すれば35件の所在が正解になるとは言えない。

**[比較する行と列を確認](examples.md#diagram-arrow)**　`python -X utf8 catalog/query.py --example diagram-arrow`

**関連する分析**　[合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay) → [静止画40枚で項目順と関係判定器の効果を照合](series/reproduce.md#paired) → [主語・述語・目的語の出力順を変えた比較](series/015.md#field) → [入れ子収納・本棚・倉庫・日用品で出力順を変える](series/016.md#schema) → [台本画像の不足時刻と情報を補う対照](series/016.md#script) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)

**実用の目標**　[内箱や袋をたどって中身を漏れなく列挙できるか](targets.md#recursive)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[原図と矢印で物品と収納先を確認する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagrams/view.html) ／ [台本と枠の対応](../reproduce/inventory/diagrams/README.md)

<a id="graph-base"></a>

### Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか

Qwenのグラフは形式合格292枚中252枚が空。Gemmaは122枚中1枚が空。DINOのしきい値0.30で枠がないのは2枚。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　原画が同じ424枚。出力形式が通った画像、物体、関係を出した画像を比較する。

**最初に開く資料**　[追試・追加分析 同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](../reproduce/inventory/response-time/GRAPHS.md) ／ [structural.tsv](../reproduce/inventory/response-time/structural.tsv)

base と run=all を開き、valid、has_nodes、has_edges を順に確認。次に実行名を指定し場面の影響を分ける。

**解釈の範囲**　複数時刻と合成画像を含む。同じ画像で結果が出たことと、正しい物体や位置を示せたことは別。

**[比較する行と列を確認](examples.md#graph-base)**　`python -X utf8 catalog/query.py --example graph-base`

**関連する分析**　[同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [実写36枚で質問の対象を写真と枠まで照合](series/reproduce.md#scene) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="graph-full"></a>

### どの段階でDINOの枠を渡すと関係のある画像が増えるか

211枚で関係が残ったのはQwen単体7枚、Gemma単体75枚。DINOの枠を渡して再判定すると171枚と176枚。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　併用まで記録した同じ211枚。候補の渡し方別に関係を出した画像と失敗した段階を見る。

**最初に開く資料**　[追試・追加分析 同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](../reproduce/inventory/response-time/GRAPHS.md) ／ [structural.tsv](../reproduce/inventory/response-time/structural.tsv)

full の14方式で blocked と no_candidates を区別。R3は検出枠、R4は単体と検出枠、R6は両モデルの枠から出発。

**解釈の範囲**　両端や述語の正確さは別の採点を参照。再判定では座標を新たに作る必要がなく、指示と出力形式も変わる。

**[比較する行と列を確認](examples.md#graph-full)**　`python -X utf8 catalog/query.py --example graph-full`

**関連する分析**　[同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [家庭用品の枠・名称・検索を通した再集計](series/reproduce.md#house) → [実写36枚で質問の対象を写真と枠まで照合](series/reproduce.md#scene) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) → [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="graph-shared"></a>

### 同じ検出枠をQwenとGemmaに渡すと、片方だけが関係を出すのは何枚か

211枚中146枚では両方が関係を出し、Qwenだけが25枚、Gemmaだけが30枚、どちらもないのが10枚。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ211枚の検出枠と再判定器。形式、物体、関係の各段階で両者の重なりを調べる。

**最初に開く資料**　[追試・追加分析 同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](../reproduce/inventory/response-time/GRAPHS.md) ／ [structural.tsv](../reproduce/inventory/response-time/structural.tsv)

R3-Q と R3-G の has_edges を見る。比較画面で左のみ、右のみを選び、その画像で物体と関係を開く。

**解釈の範囲**　両方に関係があっても、同じ向き、同じ両端、同じ関係ラベルとは限らない。

**[比較する行と列を確認](examples.md#graph-shared)**　`python -X utf8 catalog/query.py --example graph-shared`

**関連する分析**　[同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [物品を列挙した候補が正しい所在案内につながるか](series/reproduce.md#links) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="graph-recheck"></a>

### QwenとGemma両方の候補に検出枠も加えると、どんな変化が起きるか

両方の単体生成が通るのは211枚中61枚。DINOも加えると最終判定がGemmaでもQwenでも関係ありに変わるのが6枚、逆が5枚。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ211枚、両モデルの候補と最終判定を固定。検出器の候補追加と出力の変化を画像単位に対応させる。

**最初に開く資料**　[追試・追加分析 同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](../reproduce/inventory/response-time/GRAPHS.md) ／ [structural.tsv](../reproduce/inventory/response-time/structural.tsv)

R6-noD と R6-withD を最後のモデルごとに比較。前段で止まった150枚を分母から外した値も必要なら別に示す。

**解釈の範囲**　呼び出しを省略した例を空の正常回答と区別する。関係が新しく出た枚数は正しい関係が増えた数とは異なる。

**[比較する行と列を確認](examples.md#graph-recheck)**　`python -X utf8 catalog/query.py --example graph-recheck`

**関連する分析**　[同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [実写36枚で質問の対象を写真と枠まで照合](series/reproduce.md#scene) → [静止画38枚で再利用した判定と追加で実行した要求の区別](series/reproduce.md#still-cost)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="input"></a>

### 全景、切り出し、描画枠、数値座標のどれを渡すか

候補数を揃えた006と同じ対象範囲を切り替える008から比較する。

**抽出例の根拠**　静止画 ／ 指定した関係　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ画像の対象と候補数。画像の見せ方を変え、両端の有無と対象関係を確認する。

**最初に開く資料**　[実験006 候補を2件に揃えた枠の表示と重なり](../experiments/006/RESULTS.md) ／ [analysis.json](../experiments/006/analysis.json)

枠の由来と候補数を固定し、両端の回収、関係が空の例、向き、生成費用を見る。座標の桁数も別途比較。

**解釈の範囲**　切り出しで周囲の情報が消える。正解2枠と予測12枠の違いを表示効果と解釈しない。

**[比較する行と列を確認](examples.md#input)**　`python -X utf8 catalog/query.py --example input`

**関連する分析**　[候補を2件に揃えた枠の表示と重なり](series/006.md#overlap) → [枠・ラベル・数値座標の渡し方](series/005.md#bbox) → [全景と2〜4物体の切り出し](series/008.md#crop) → [全景と切り出しで同じ対象の判定を比較](series/016.md#local) → [全景と局所で同じ候補の判定が変わるか](series/016.md#grid-views) → [座標の小数点以下5・3・2桁で選択が変わるか](series/reproduce.md#round) → [検出をやり直したときの収納先の再現性](series/reproduce.md#linked) → [入れ子と室内で列挙・確認・関係の処理を再現する](series/reproduce.md#stage-check) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

<a id="negatives"></a>

### 余計な物体や誤った関係をどこまで測れるか

人が不在を確認したラベル、公開済みの追加正例、未審査の逆方向例を分ける。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　明示的に不在とされた画像と種類の組。不在の種類を出した数を、注釈がない候補と切り離す。

**最初に開く資料**　[実験015 人が不在を確認したラベルに反する予測](../experiments/015/negative_audit/RESULTS.md) ／ [by_class.tsv](../experiments/015/negative_audit/current/reports/dev40-v1/by_class.tsv)

不在ラベルに対する出力、既知正例の回収、向きの矛盾をそれぞれ数える。全辺の適合率にはさらに人手確認が必要。

**解釈の範囲**　未注釈は正誤不明。009と010の暫定負例を独立した人手評価として扱わない。

**[比較する行と列を確認](examples.md#negatives)**　`python -X utf8 catalog/query.py --example negatives`

**関連する分析**　[人が不在を確認したラベルに反する予測](series/015.md#neg) → [独立画像の追加正例・不在と誤りの再点検](series/015.md#public-audit) → [開発画像で複数の公開正例を評価](series/015.md#known) → [関係列挙と述語・方向別の質問](series/009.md#yesno) → [ID順、正逆方向、質問表現による偏り](series/010.md#wording) → [無情報画像や正解枠で何が残るか](series/015.md#controls) → [014・015の人手審査の方法と負担](series/015.md#review) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search)

## 見落としの原因

<a id="dino-words"></a>

### DINO に何語ずつ、どの名前で聞くか

収納写真56枚で10語をまとめると、公開の不在ラベルに反する組は37→13。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　収納写真56枚の指定した種類。語彙の渡し方で検出と既知の不在への応答を比べる。

**最初に開く資料**　[実験016 DINO への単語のまとめ方と名称の扱い](../experiments/016/objects_transfer/batches/RESULTS.md) ／ [images.tsv](../experiments/016/objects_transfer/batches/reports/images.tsv)

同じ語彙を一括と単語別で比較し、正例の喪失、不在時の提示、検索順位を追う。動画は同じ5語の対照を使う。

**解釈の範囲**　語数、候補上限、照会回数も変わる比較と、語の渡し方だけの比較を分ける。

**[比較する行と列を確認](examples.md#dino-words)**　`python -X utf8 catalog/query.py --example dino-words`

**関連する分析**　[DINO への単語のまとめ方と名称の扱い](series/016.md#batches-d) → [同じ5語を一括または単語別に与える](series/016.md#five) → [関係を含む句を DINO に与える効果](series/015.md#phrase) → [箱と中身で語彙を使い分ける](series/016.md#expanded) → [人が不在を確認したラベルに反する予測](series/015.md#neg) → [登録語の選び方と日本語検索への影響](series/016.md#lexical) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

<a id="tiles"></a>

### 小物や隠れた物に拡大やタイル分割は効くか

独立試験にはタイル追加で両端を失った5枚の再生記録がある。

**抽出例の根拠**　静止画 ／ 指定した関係　[ほかの根拠と比べる](basis.md)

**比較の単位**　独立60枚の指定物体の両端。分割で両端が揃う写真と候補の組数がどう変わるかを見る。

**最初に開く資料**　[実験015 DINO の閾値、候補上限、局所再検出の効果](../experiments/015/detector_transfer/README.md) ／ [comparisons.tsv](../experiments/015/detector_transfer/reports/full/comparisons.tsv)

全景と分割で同じ可視領域を比較。画素面積、位置、名前、重複除去、候補上限の順に失った段階を探す。

**解釈の範囲**　見えていない対象と見えるが小さい対象を分ける。5枚は失敗を選んだ事例。

**[比較する行と列を確認](examples.md#tiles)**　`python -X utf8 catalog/query.py --example tiles`

**関連する分析**　[DINO の閾値、候補上限、局所再検出の効果](series/015.md#detector) → [タイル追加で正しい両端を失う原因](series/015.md#tile) → [小物・隠れた物と位置の許容範囲](series/016.md#small) → [倉庫写真の分割と小さい荷物の検出](series/016.md#rack-tile) → [段階認識で再分割の深さを変える](series/016.md#depth) → [R5 の語彙・再分割・閾値が中身に与える影響](series/016.md#proposals) → [収納写真で位置・名前・読める印字のどこが欠けたか](series/016.md#visible) → [3Dの可視領域で各検出器の候補消失を追う](series/016.md#render-d) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

<a id="detect-name"></a>

### 物の位置は合うのに名前で見つからないのはなぜか

日用品の一般名で位置は120件中90件、種類も一致したのは2件。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　日用品24枚の可視物体120件。位置、一般名、商品を特定する語を段階ごとに照合する。

**最初に開く資料**　[追試・追加分析 家庭用品の枠・名称・検索を通した再集計](../reproduce/inventory/household-v1/README.md) ／ [observation-pairs.tsv](../reproduce/inventory/household-v1/observation-pairs.tsv)

同一の可視マスクと検出候補を使い、IoU、種類、入力名の引き継ぎ、再確認の変更、別名での検索を調べる。

**解釈の範囲**　同一商品の別個体を区別。物品名の空白や位置説明を誤検出と一括にしない。

**[比較する行と列を確認](examples.md#detect-name)**　`python -X utf8 catalog/query.py --example detect-name`

**関連する分析**　[家庭用品の枠・名称・検索を通した再集計](series/reproduce.md#house) → [日用品の可視領域、検出、商品名による動画検索](series/016.md#home) → [DINO 候補を再確認するモデル、回答上限、欠落名の救済](series/016.md#home-recheck) → [位置の説明を含む品名と枠の失敗を分離](series/reproduce.md#name-check) → [候補を絞ると何を失うか、名称欠落を救えるか](series/016.md#inventory) → [同種の本から指定の巻を選べるか](series/016.md#labels) → [ボトルの候補枠を再確認する手順](series/016.md#bottle) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

<a id="fixed-words"></a>

### 名前を出せない物と、位置を見落とした物を分けられるか

固定50語で名前を照合できるのは626枠中268枠。残り358枠は位置が正しくても、固定語彙では名前が一致しない。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　注釈のある626枠のうち語彙内の268枠。対象を固定し、位置を拾える場合と名前も合う場合を分ける。

**最初に開く資料**　[追試・追加分析 DINOが名前を出せる範囲と、小物の検出・質問別の成績](../reproduce/inventory/public-stills/DETECTION.md) ／ [units.tsv](../reproduce/inventory/public-stills/units.tsv)

units.tsv の available と正例の面積で分ける。strata.tsv の in_vocab で R2-D、R2-single、R2-full-tile を同じ268枠で比べる。

**解釈の範囲**　写真ごとの平均と、全枠をまとめた一致率では物が多い写真の重みが異なる。語彙内の区分を直接生成の出力制約と解釈しない。

**[比較する行と列を確認](examples.md#fixed-words)**　`python -X utf8 catalog/query.py --example fixed-words`

**関連する分析**　[DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [DINO への単語のまとめ方と名称の扱い](series/016.md#batches-d) → [棚・箱・本の実写56枚で DINO の検出を比較](series/016.md#photos) → [登録語の選び方と日本語検索への影響](series/016.md#lexical)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

<a id="alias-box"></a>

### 検出枠が増えたとき、別名の枠はどの程度重なるか

Gemma＋DINO全景の机1枚で、539枠中491枠が異なる名前の枠と IoU 0.85 以上で重なった。

**抽出例の根拠**　静止画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　各写真で名前の異なる予測枠。枠の重複を調べる。現物が幾つあるかは判定できない。

**最初に開く資料**　[追試・追加分析 同じ机や戸棚で日本語の質問に対する順位と枠を比較する](../reproduce/inventory/tum-stages/README.md) ／ [methods.tsv](../reproduce/inventory/tum-stages/methods.tsv)

画像と認識段階を固定。frames.tsv で物品候補、別名との重なり、複数の親を持つ子を照合し、比較画面で2つの枠を重ねて確認する。

**解釈の範囲**　件数は別名の相手を持つ枠の数。独立した物品数、除去できる重複数、偽陽性の数は未確定。

**[比較する行と列を確認](examples.md#alias-box)**　`python -X utf8 catalog/query.py --example alias-box`

**関連する分析**　[同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [机・戸棚・部屋で段階ごとの候補と親を調べる](series/016.md#tum-compare) → [実写の段階認識を日本語で検索する条件](series/016.md#stage-lookup) → [連続撮影の予備試験と隣接・支持・項目順](series/016.md#baselines)

[実写6枚で2方式の検索候補と親の枠を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/view.html) ／ [比較表・検索例・注意点](../reproduce/inventory/tum-stages/README.md)

<a id="pool"></a>

### 物品と親箱は同じ質問に提示されていたか

親の並べ方で同時提示が増えた例には、同じボトルを5回数えたものがある。

**抽出例の根拠**　静止画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　両端の検出に成功した物品と親。並べ替えた選択肢に親を含められるかを見る。選択の成否は別。

**最初に開く資料**　[実験016 判定回数を揃えて物品と親を同時提示](../experiments/016/scope_grid/grouping/RESULTS.md) ／ [summary.tsv](../experiments/016/scope_grid/grouping/summary/Q-06/summary.tsv)

両端の検出、同一入力での提示、正しい辺の採用を別段階とし、同一写真・物品でまとめ直す。

**解釈の範囲**　候補提示の改善は正しい回答の必要条件の一つ。再生成をしていない組の改善を推定しない。

**[比較する行と列を確認](examples.md#pool)**　`python -X utf8 catalog/query.py --example pool`

**関連する分析**　[判定回数を揃えて物品と親を同時提示](series/016.md#grouping) → [親候補の並べ方と抑制で判定の機会が変わるか](series/016.md#layout) → [箱・中身を見つけ、同じ判定に入れられたか](series/016.md#grid-items) → [入れ子収納で中身から直接の親箱まで残ったか](series/reproduce.md#direct) → [P7 ボトルと親箱を同時に見せたらどうなるか](series/reproduce.md#p7) → [親・左右・近傍だけに関係判定を絞れるか](series/016.md#prune) → [物品列挙・局所検出・関係確認を分けた段階方式](series/016.md#stage) → [机・戸棚・部屋で段階ごとの候補と親を調べる](series/016.md#tum-compare) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

[実写6枚で2方式の検索候補と親の枠を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/view.html) ／ [比較表・検索例・注意点](../reproduce/inventory/tum-stages/README.md)

<a id="budget"></a>

### 関係を全ペアに聞かずに計算を減らせるか

合成8枚の正解枠では3,925組を902組に減らして直接親子240組をすべて維持。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　実写16枚の参照関係47本。候補を減らしたときに両端、正方向、案内が残るかを見る。

**最初に開く資料**　[実験016 親・左右・近傍だけに関係判定を絞れるか](../experiments/016/pruning/storage/RESULTS.md) ／ [budget.tsv](../experiments/016/pruning/storage/reports/budget.tsv)

親・左右・近傍の和集合をモデル枠でも照合。関係の喪失、減った要求数、重複整理、分割の代償を記録。

**解釈の範囲**　正解枠での上限と実際の検出枠による結果を区別。候補削減率を推論時間の短縮率に置き換えない。

**[比較する行と列を確認](examples.md#budget)**　`python -X utf8 catalog/query.py --example budget`

**関連する分析**　[親・左右・近傍だけに関係判定を絞れるか](series/016.md#prune) → [重なる候補をまとめる利点と消える物品](series/016.md#dedup) → [判定回数を揃えて物品と親を同時提示](series/016.md#grouping) → [再分割費用と途中まで生成された辺](series/016.md#splits) → [重複した要求の再計算時間と回答の違い](series/016.md#repeat-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

<a id="limit-transfer"></a>

### 自己関係16件を待つ判定は、後続のコマでも物体を残せるか

机3の後半181枚では打ち切り174件をすべて検知。自己関係8件で止めると物体が残る7枚のすべてを失うが、16件ではこの7枚を残せた。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　連番の自己関係が16件続いたときの警報。分けておいた後半での見逃しと、物体が残るのに止めてしまう枚数。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

最初の329枚、前後の比較から分けた21枚、後半181枚で同じ規則を調べる。物体が出た7枚の撮影時刻と検出枠も確認する。

**解釈の範囲**　7枚は約5秒の同じ場面。物体の候補は残っても、採用できた関係は0件。時間の短縮は未計測。

**[比較する行と列を確認](examples.md#limit-transfer)**　`python -X utf8 catalog/query.py --example limit-transfer`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="limit-objects"></a>

### 物体IDがすべて異なっていても、同じ物体を書き続けていないか

オフィスでIDが75種類あっても、同じ位置の poster が65回連続した。机とオフィス899枚で物体を返した14枚のうち11枚に重複があり、145行をコマごとに完全一致でまとめると98行になった。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じコマの物体IDとその他の5項目。正常終了と上限到達の両方で、同じ位置・属性を繰り返す出力を見つける。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

元の画像と生成座標を対応させる。打ち切り・正常終了・形式不正ごとに、座標だけ、色や名前も同じ、物体IDも同じという違いを調べる。

**解釈の範囲**　出力後の探索的検査。記録同士の一致を調べた結果で、98点の実物を正しく検出したという意味ではない。

**[比較する行と列を確認](examples.md#limit-objects)**　`python -X utf8 catalog/query.py --example limit-objects`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-q-new"></a>

### 机や戸棚の代表画像では出た物体が、同じ映像の別の時点でも記録されるか

完了した6収録の1185枚でQwenのグラフに物体が残ったのは207枚。各収録の代表画像を外すと追加1179枚中204枚だった。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ映像の代表コマ以外。追加した画像に対するQwenの直接生成を確認する。

**最初に開く資料**　[追試・追加分析 TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)

同じ収録ごとに代表画像1枚とそれ以外を分ける。説明文の完了、上限到達、物体のない有効な結果、物体・関係のある結果を分ける。

**解釈の範囲**　コマごとの出力の有無。同一物品を追跡できたかや検索で正しい収納先を出せたかは別に調べる。全1,185枚での集計。

**[比較する行と列を確認](examples.md#tum-q-new)**　`python -X utf8 catalog/query.py --example tum-q-new`

**関連する分析**　[TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-q-body"></a>

### 入力画像の画素が違うのに同じグラフ本文を返すことがあるか

机1の89枚のうち82枚は画素がすべて異なるが、同じ本文が生成上限まで続いた。本文で閉じた132件の関係はすべて自己関係。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同一収録で同じグラフ本文になったコマ。異なる画素と同じ出力が併存するかを見る。

**最初に開く資料**　[追試・追加分析 TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)

収録内で一番多い同じ本文の組を取り出す。異なるPNG、復号したRGB、DINOの枠数と本文を比べ、画面の「同じ本文の別画像」で時点を切り替える。

**解釈の範囲**　最初の机を見てから加えた探索的な比較。異なる画像の同じ回答から、原因が画像の読み込み、モデル、出力形式のどれかは特定できない。

**[比較する行と列を確認](examples.md#tum-q-body)**　`python -X utf8 catalog/query.py --example tum-q-body`

**関連する分析**　[TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits)

<a id="tum-q-align"></a>

### 同じコマのDINOとQwenで、同じ位置の枠に同じ名前を付けるか

完了した6収録で位置が対応したのは延べ241組、そのうち英字の大小と前後の空白を無視して名前も一致したのは22組。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同一画像で位置を合わせた両方式の枠。位置だけ、名前も合った組、片方しか出なかったコマを調べる。

**最初に開く資料**　[追試・追加分析 TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)

コマ別の枠に戻り、IoUが0.50以上の一対一の組を確認する。机1の10秒では位置で6組が対応し、mouse と cable の2組は名前も合う。

**解釈の範囲**　両方式とも正解を与えられていない。片側に枠がないコマも残す。重なりの多さがそのまま検出精度を表すわけではない。

**[比較する行と列を確認](examples.md#tum-q-align)**　`python -X utf8 catalog/query.py --example tum-q-align`

**関連する分析**　[TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

<a id="tum-q-alert"></a>

### 実写の連続画像で反復警報を使うと、どの出力を早く止め過ぎるか

上限に達したグラフ792件のうち既存の規則が791件、先頭8関係の規則が763件を検知。物体のあるグラフへの警報はそれぞれ0件と14件。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ応答で検知位置と最終結果。検知、見逃し、物体のある有効なグラフを失う場合を数える。

**最初に開く資料**　[追試・追加分析 TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)

同じ応答で検知位置と最終結果を比べる。画面で予備画像と同じコマか確認し、先の755枚との重複は再現例として扱う。

**解釈の範囲**　途中で停止した場合の実測時間ではない。最初の机の画像から規則を選んだので、他の収録の追加分も分けて確認する。

**[比較する行と列を確認](examples.md#tum-q-alert)**　`python -X utf8 catalog/query.py --example tum-q-alert`

**関連する分析**　[TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [反復を早く検知して短縮できるか](series/016.md#prefix) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-q-names"></a>

### DINOとQwenの名称が合わないのは、候補の選び方や照会語の影響か

Qwenが返した362枠中206枠の名称がDINOに指定した50語の外。IoUが0.50以上で名前が合う枠は位置による一対一の割り当てで22枠、候補全体で32枠。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　物体のある207枚でQwenが出した362枠。位置による対応、名称の候補数、固定語彙の範囲を確認する。

**最初に開く資料**　[追試・追加分析 TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)

一対一で対応した相手と、位置が重なるすべての候補を比較する。単数・複数や同義語を別の語として扱う。

**解釈の範囲**　ラベルの文字列を比較する。名前の正誤や固定語彙を変えた場合の効果は未測定。

**[比較する行と列を確認](examples.md#tum-q-names)**　`python -X utf8 catalog/query.py --example tum-q-names`

**関連する分析**　[TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-q-end"></a>

### Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か

実写1,185枚で打ち切り792件はすべて出力4,096、残り文脈3,658。791件で末尾に同じ自己関係を37回、1件で同じポスターを別IDで65回連続記載した。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　全6収録でのQwenの直接生成。停止した原因と、長くなった原因を別々に確認する。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

設定した制限と入出力トークン数を照合した後、本文に反復があるかを別に調べる。

**解釈の範囲**　上限は停止条件、反復は出力内容。上限を延ばせば止まるかは分からない。予備6枚と追加1,179枚は全体の内訳。

**[比較する行と列を確認](examples.md#tum-q-end)**　`python -X utf8 catalog/query.py --example tum-q-end`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [生成上限を延ばした実験014と016の同一入力を照合する](series/reproduce.md#cap-extension) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-q-rules"></a>

### 冒頭で同じ形の自己関係が何件続いたら、物体を失わずに反復を検知できたか

実写1,185枚では8件と16件で同じ763件の打ち切りを検出した。物体を含む最終結果にも警報を出したのは8件規則で14枚、16件規則で0枚。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　実写1,185枚での反復の検知時点。必要な物体を失わずに打ち切りを予測できたか検算する。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

同じ応答に5規則を適用し、検出、見逃し、物体のある応答を失う枚数、検知位置を比較する。

**解釈の範囲**　規則を考えた際の画像を含む。見逃しは16件の規則で29枚。残り文字の割合は時間の短縮率と異なる。

**[比較する行と列を確認](examples.md#tum-q-rules)**　`python -X utf8 catalog/query.py --example tum-q-rules`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [反復を早く検知して短縮できるか](series/016.md#prefix) → [生成上限を延ばした実験014と016の同一入力を照合する](series/reproduce.md#cap-extension)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="direct-shared"></a>

### 違う画像を見せても同じグラフが返るのは、どのような応答か

755枚で同じ方式の別の画像と本文が一致したのはQwenのグラフで514枚、Gemmaで56枚。Qwenの514枚のうち296枚は物体なし、145枚は上限到達。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ方式を使った別の画像。同一の応答が空、物体あり、生成途中のどれかを比べる。

**最初に開く資料**　[追試・追加分析 異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](../reproduce/inventory/direct-replies/README.md) ／ [calls.tsv.gz](../reproduce/inventory/direct-replies/calls.tsv.gz)

同じ方式と画像ファイル1件1票で集計。本文の完全一致を出力状態で分け、matches.tsv にある2件の試行IDを比較画面で開く。

**解釈の範囲**　同じ内容を写した連続写真や空のグラフも含む。画像が処理されなかった証拠とは限らない。

**[比較する行と列を確認](examples.md#direct-shared)**　`python -X utf8 catalog/query.py --example direct-shared`

**関連する分析**　[異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q)

<a id="direct-pair"></a>

### 説明文は返ってもグラフに物体を残せない画像は、同じ755枚で何枚あるか

説明文が完了しグラフに物体が残らなかったのはQwenで377枚、Gemmaで389枚。グラフ同士では両方に物体あり173枚、Qwenのみ55枚、Gemmaのみ193枚。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ入力に対するグラフと説明文。同じ画像のモデル差と同じモデルでの出力の差を分ける。

**最初に開く資料**　[追試・追加分析 異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](../reproduce/inventory/direct-replies/README.md) ／ [calls.tsv.gz](../reproduce/inventory/direct-replies/calls.tsv.gz)

R0は上限までに完了した空でない説明、R1は有効な物体のあるグラフを数える。a と b が同じモデルか、同じ種類の出力かを確認する。

**解釈の範囲**　出力の成立を測る。説明に目的の物品が含まれるか、グラフの位置や名前が正しいかは別に確認する。

**[比較する行と列を確認](examples.md#direct-pair)**　`python -X utf8 catalog/query.py --example direct-pair`

**関連する分析**　[異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="direct-repeat"></a>

### まったく同じ画像と要求を再送したら、応答も再現されるか

箱の9枚と合成図の8枚の再実行で、Qwen・Gemmaの説明文とグラフ各17件の全68組で本文が一致した。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ画像ファイル・同じ方式の独立した呼び出し。送信内容の同一性と出力の再現を分ける。

**最初に開く資料**　[追試・追加分析 異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](../reproduce/inventory/direct-replies/README.md) ／ [calls.tsv.gz](../reproduce/inventory/direct-replies/calls.tsv.gz)

同じ要求か、別の試行か、返答本文が同じかを順に確認。Gemmaのグラフ17件を例示。他の3条件は同じ表で condition を替える。

**解釈の範囲**　同じ撮影の隣り合う別コマは含めない。再実行は17枚だけで、モデルや環境を変えた場合の再現性は測っていない。

**[比較する行と列を確認](examples.md#direct-repeat)**　`python -X utf8 catalog/query.py --example direct-repeat`

**関連する分析**　[異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q)

<a id="direct-signal"></a>

### 自分自身への関係を8回出した時点で止めると、有効な物体も失うか

最初の8関係の条件を既存の検知に加えると、Qwenの上限到達の検知は139件から144件に増えるが、後で10物体ずつ返す2件にも警報が出る。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ本文の途中の文字列と最終結果。打ち切りの見逃しと物体を失う誤警報を比べる。

**最初に開く資料**　[追試・追加分析 異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](../reproduce/inventory/direct-replies/README.md) ／ [calls.tsv.gz](../reproduce/inventory/direct-replies/calls.tsv.gz)

R1-Q で standard と either の detected、graph_flagged を照合。比較画面で机と家庭用品の717文字目から先を確認する。

**解釈の範囲**　同じ本文を最後まで保存した後での検算。判定位置は文字数。検知した応答の時間から実際の短縮時間は計算できない。

**[比較する行と列を確認](examples.md#direct-signal)**　`python -X utf8 catalog/query.py --example direct-signal`

**関連する分析**　[異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [反復を早く検知して短縮できるか](series/016.md#prefix) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="cap-gemma"></a>

### 512で切れたGemmaの日用品判定は、何トークンで回答を終えられたか

出力上限を1,536にして47件すべてが完了。実際の出力は513〜1,355、中央値666。正解枠がある10件中、正解3件、誤答4件、保留3件。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Gemmaの打ち切り47件とその内訳。元の打ち切り47件について、設定以外が一致する各要求と、最終的な出力長・品名の正誤を照合する。

**最初に開く資料**　[追試・追加分析 生成上限を延ばした実験014と016の同一入力を照合する](../reproduce/inventory/generation-stops/extensions/README.md) ／ [pairs014.tsv](../reproduce/inventory/generation-stops/extensions/pairs014.tsv)

元の打ち切り47件について、設定以外が一致する各要求と、最終的な出力長・品名の正誤を照合する。

**解釈の範囲**　512のまま再送した対照は8件。中間の上限を実際に設定した結果ではない。正解位置に未対応の37件は正誤に含めない。

**[比較する行と列を確認](examples.md#cap-gemma)**　`python -X utf8 catalog/query.py --example cap-gemma`

**関連する分析**　[生成上限を延ばした実験014と016の同一入力を照合する](series/reproduce.md#cap-extension) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [DINO 候補を再確認するモデル、回答上限、欠落名の救済](series/016.md#home-recheck)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="cap-qwen"></a>

### 上限を延ばしても、Qwenが同じ文を繰り返した実例はあるか

014の40枚×2形式×2モデルで158組は回答が一致した。Qwenの説明2組は同じ冒頭から先も反復し、一文の出現が29→93回と36→107回になった。

**抽出例の根拠**　静止画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　上限を変えたQwenの全景説明2組。全景説明のうち短い設定で打ち切られた要求を抽出し、回答の冒頭の一致と同じ文の回数を見る。

**最初に開く資料**　[追試・追加分析 生成上限を延ばした実験014と016の同一入力を照合する](../reproduce/inventory/generation-stops/extensions/README.md) ／ [pairs014.tsv](../reproduce/inventory/generation-stops/extensions/pairs014.tsv)

全景説明のうち短い設定で打ち切られた要求を抽出し、回答の冒頭の一致と同じ文の回数を見る。

**解釈の範囲**　出力上限1,536→4,096と同時に文脈枠4,096→8,192も変更した。機序や無限に続くことを確かめた結果ではない。

**[比較する行と列を確認](examples.md#cap-qwen)**　`python -X utf8 catalog/query.py --example cap-qwen`

**関連する分析**　[生成上限を延ばした実験014と016の同一入力を照合する](series/reproduce.md#cap-extension) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [生成が打ち切られた記述の追跡](series/014.md#truncation) → [Qwen と Gemma で記述・抽出・直接判定を分担](series/014.md#pipelines)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="prior-stop-limits"></a>

### QwenとGemmaの出力上限に達したら、全部がループなのか

既存755枚で打ち切られた421応答はすべて出力上限で停止。グラフではQwenの196件中153件、Gemmaの60件中17件で反復の兆候があった。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　異なる755枚に対する各4条件の初回。画像ごとに各モデルの初回の説明とグラフを使い、出力上限、文脈枠、本文の反復、通常終了時の検知を別々に数える。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

画像ごとに各モデルの初回の説明とグラフを使い、出力上限、文脈枠、本文の反復、通常終了時の検知を別々に数える。

**解釈の範囲**　兆候があっても通常終了した応答は128件。上限を取り払ったらいつ終わるかは判定できない。TUMの予備6枚を含む。

**[比較する行と列を確認](examples.md#prior-stop-limits)**　`python -X utf8 catalog/query.py --example prior-stop-limits`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="prior-stop-numeric"></a>

### 同じ語句を繰り返さず、数字だけを増やし続けた出力はあるか

Gemmaの棚の物品名に1〜938の連番、Qwenの合成図で最大座標10,900、日用品の説明で2〜550の数式があった。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　初回に打ち切られ、同じ語句や関係の反復が見つからない3群。従来の反復検査で見逃した応答から、同じ欄の連番と一定方向にずれる枠を選ぶ。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

従来の反復検査で見逃した応答から、同じ欄の連番と一定方向にずれる枠を選ぶ。

**解釈の範囲**　結果を見てから加えた検査。規則的な間隔に物品が並ぶ場合もあり、等間隔だけでは誤りを断定できない。

**[比較する行と列を確認](examples.md#prior-stop-numeric)**　`python -X utf8 catalog/query.py --example prior-stop-numeric`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="prior-stop-prefix"></a>

### 打ち切られたグラフに続きを書き足しても不合格になるものは何件か

256件のうちQwenで13件、Gemmaで12件は、すでに書き終えた物体に範囲外の座標や空欄などがあった。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　初回の打ち切り421応答をモデル・説明かグラフか・反復の兆候で分けた7群。完成済みの物体だけを元の検査に渡し、名前、座標、物体IDなどの条件を確認する。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

完成済みの物体だけを元の検査に渡し、名前、座標、物体IDなどの条件を確認する。

**解釈の範囲**　続きを足すだけの場合に限る。179件は完成した物体がゼロ、52件は完成分が検査を通っただけで、延長による完結や正解を保証しない。

**[比較する行と列を確認](examples.md#prior-stop-prefix)**　`python -X utf8 catalog/query.py --example prior-stop-prefix`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="after-cut-r3"></a>

### 直接生成が打ち切られた画像をDINOの候補で再判定すると、物体を記録できるか

同じ画像で比較できたQwenの133枚中90枚、Gemmaの31枚中23枚で、DINO候補の再判定により物体が残った。両モデルとも再判定での打ち切りは0件。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　初回755枚のうち直接生成で上限に達した画像。画像と実行をそろえ、直接生成が途中終了したときにR3から物体や関係を得た枚数を数える。候補がない場合も比較の分母に含める。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

画像と実行をそろえ、直接生成が途中終了したときにR3から物体や関係を得た枚数を数える。候補がない場合も比較の分母に含める。

**解釈の範囲**　モデルごとに異なる画像群で、両方の直接生成が打ち切られ同じ候補を送れたのは4枚。物体の正しさを採点した数ではない。

**[比較する行と列を確認](examples.md#after-cut-r3)**　`python -X utf8 catalog/query.py --example after-cut-r3`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="after-cut-item"></a>

### DINOで候補を出して回答を得ても、探す品物の位置や名前は合うか

直接生成の打ち切りがあった合成図で、再判定により対象物品の位置が一致したのはQwenが延べ4/1,042、Gemmaが0/202。位置と名前の一致は両方0。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　合成図288枚中、モデルごとに直接生成が打ち切られたコマ。直接生成の打ち切り画像でDINOと再判定後の位置の一致、名前、親との関係を照合する。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

直接生成の打ち切り画像でDINOと再判定後の位置の一致、名前、親との関係を照合する。

**解釈の範囲**　物体が残るコマと、探したい品物が見つかったコマは区別する。合成図の物品の延べ数で、実写の精度には換算できない。

**[比較する行と列を確認](examples.md#after-cut-item)**　`python -X utf8 catalog/query.py --example after-cut-item`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="after-cut-low"></a>

### 直接生成が途中で止まった合成図では、DINOの検出しきい値を下げると何が変わるか

しきい値0.30から0.20で、位置が合った物品はQwenが止まった41枚で延べ11から156、Gemmaが止まった11枚で0から16に増えた。候補の枠も48から267、18から56に増えた。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　直接生成が途中で止まった合成図の同一物品。同じ合成図で検出しきい値を変え、位置が一致する物品の増減と候補の総数を比べる。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

同じ合成図で検出しきい値を変え、位置が一致する物品の増減と候補の総数を比べる。

**解釈の範囲**　DINO単独の比較。しきい値0.20の候補をモデルに渡した場合の検索成績や打ち切りの増減は未測定。

**[比較する行と列を確認](examples.md#after-cut-low)**　`python -X utf8 catalog/query.py --example after-cut-low`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="fixed-cap-qwen"></a>

### Qwenの生成上限を延ばさず反復を抑えると、同じ写真で最後まで書けるか

実写6枚中、標準で止まった3枚は簡潔さを指示しても同じ本文で再停止。反復抑制を変えると79、79、225トークンで完了したが、空2件、物体のみ1件で関係なし。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　実写6枚のQwen直接グラフを基準とした4条件。同じ3枚で、上限4,096のまま指示だけを変えた条件と、反復ペナルティ1.10・直近128トークンの条件を照合する。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

同じ3枚で、上限4,096のまま指示だけを変えた条件と、反復ペナルティ1.10・直近128トークンの条件を照合する。

**解釈の範囲**　実写TUMの予備実験。全1,185枚に抑制を適用した結果ではない。DINO候補の再判定は指示も変わる参考条件。

**[比較する行と列を確認](examples.md#fixed-cap-qwen)**　`python -X utf8 catalog/query.py --example fixed-cap-qwen`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [家庭用品・机・合成収納で生成設定を変える](series/reproduce.md#repetition) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="fixed-cap-gemma"></a>

### 同じ反復抑制をGemmaにも適用すると、使えるグラフは増えたか

実写6枚で不合格が2件から5件に増え、関係があるグラフは4件から1件に減った。簡潔さの指示だけでは関係があるものが5件。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　実写6枚のGemma直接グラフを基準とした4条件。同じ写真で打ち切り、通常終了後の不合格、物体を残した枚数、関係を残した枚数を分ける。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

同じ写真で打ち切り、通常終了後の不合格、物体を残した枚数、関係を残した枚数を分ける。

**解釈の範囲**　反復抑制時の5件の不合格はすべて名前の空欄を含んだ。実写6枚に限り、関係の正解数は採点していない。

**[比較する行と列を確認](examples.md#fixed-cap-gemma)**　`python -X utf8 catalog/query.py --example fixed-cap-gemma`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [家庭用品・机・合成収納で生成設定を変える](series/reproduce.md#repetition) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="fixed-cap-transfer"></a>

### 同じ画像で反復抑制を変えた15枚をまとめると、上限に達したグラフに関係を残せたか

Qwenで標準時に止まった8件は反復抑制時に打ち切り0件。内訳は不合格3件、空2件、物体のみ3件で関係が残ったものはなかった。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　15枚のQwen直接グラフと同じ写真の応答。TUM、レンダリング、日用品の15枚で、標準時に打ち切られた同じ画像の再試行を追う。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

TUM、レンダリング、日用品の15枚で、標準時に打ち切られた同じ画像の再試行を追う。

**解釈の範囲**　小標本。DINOから再判定した条件は8件とも関係が残ったが、位置や名前の一致は別途調べる。

**[比較する行と列を確認](examples.md#fixed-cap-transfer)**　`python -X utf8 catalog/query.py --example fixed-cap-transfer`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [家庭用品・机・合成収納で生成設定を変える](series/reproduce.md#repetition) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-recheck-pilot"></a>

### 予備実験でDINOを使った再判定に実際に送れたコマはいくつか

実写TUMの予備6枚×8方式で送信27件、前段の失敗で未送信21件。Qwenの直接生成が打ち切られた3枚で、R3は3枚とも関係を返し、R4はすべて未送信。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　実写TUMの予備実験6枚で比較した4組。同じモデルでR3とR4、R6-noDとR6-withDを、全コマと両方式で実際に送信したコマに分けて比較する。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

同じモデルでR3とR4、R6-noDとR6-withDを、全コマと両方式で実際に送信したコマに分けて比較する。

**解釈の範囲**　6枚の予備実験の結果で、1,185枚の本実験とは別。同じ画像を送れても候補の内容が異なる。関係が正しいかは未採点。

**[比較する行と列を確認](examples.md#tum-recheck-pilot)**　`python -X utf8 catalog/query.py --example tum-recheck-pilot`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-qwen-cut"></a>

### Qwenの直接生成が止まったコマで、DINO併用後に関係は残るか

Qwenで直接生成が打ち切られたのは792枚。DINOの枠だけを候補として使うR3は、このうち792枚を再判定し、物体を残せたのは780枚、関係を残せたのは716枚。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Qwenの直接生成が打ち切られた792枚、4方式。直接生成が打ち切られた同じコマで、再判定への送信数、受理された物体や関係を含む枚数を数える。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

直接生成が打ち切られた同じコマで、再判定への送信数、受理された物体や関係を含む枚数を数える。

**解釈の範囲**　前段の出力が必須の方式は再判定を開始できない。位置や収納先の正誤は未判定。

**[比較する行と列を確認](examples.md#tum-verified-qwen-cut)**　`python -X utf8 catalog/query.py --example tum-verified-qwen-cut`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-qwen-limits"></a>

### Qwenの再判定でも出力上限と文脈枠のどちらかに達するか

Qwenの再判定4方式、計4,740件のうち実送信は1,868件。打ち切りは4件で、出力上限のみ4件、文脈枠のみ0件、両方0件。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Qwenの再判定1,185枚、4方式。方式ごとに生成の停止理由、末尾の同じ関係または文字列の反復、所要時間を調べる。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

方式ごとに生成の停止理由、末尾の同じ関係または文字列の反復、所要時間を調べる。

**解釈の範囲**　末尾に二つの兆候が重なる場合がある。no_signal には連番のような別の形式の反復もあり得る。

**[比較する行と列を確認](examples.md#tum-verified-qwen-limits)**　`python -X utf8 catalog/query.py --example tum-verified-qwen-limits`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-qwen-delta"></a>

### 直接生成からQwenで再判定したとき、関係が出るようになった枚数と出なくなった枚数は

QwenでDINOの枠から再判定したR3は、直接生成にない関係出力を977枚で得た。逆に、直接生成だけに関係があるのは0枚。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Qwenの直接グラフとの比較1,185枚、4方式。同じコマについて、関係が1件以上採用されたかを直接生成と方式ごとに比較する。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

同じコマについて、関係が1件以上採用されたかを直接生成と方式ごとに比較する。

**解釈の範囲**　両方式の関係の中身は同一とは限らない。どちらでも関係が出なかった場合には、未送信と送信後の失敗が含まれる。

**[比較する行と列を確認](examples.md#tum-verified-qwen-delta)**　`python -X utf8 catalog/query.py --example tum-verified-qwen-delta`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-qwen-joint"></a>

### Qwenで両方式とも実行できたコマだけを比較するとどうなるか

QwenでR3とR4の双方に送信した393枚のうち、関係を残したのはR3で261枚、R4で226枚。送信内容が同じ186件で、本文も一致したのは186件。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Qwenの再判定2組。同じコマで両方の方式に要求を送れたコマに絞って、関係が残るコマ数を比較する。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

同じコマで両方の方式に要求を送れたコマに絞って、関係が残るコマ数を比較する。

**解釈の範囲**　同じ画像でも候補の内容と順序が変わり得る。条件の優劣や実際に省ける待ち時間は未検証。

**[比較する行と列を確認](examples.md#tum-verified-qwen-joint)**　`python -X utf8 catalog/query.py --example tum-verified-qwen-joint`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-qwen-cycles"></a>

### Qwenの再判定で複数の関係を順に繰り返す例はどれだけあるか

打ち切り4件のうち、同一関係の8回連続で2件、複数の関係を単位とした繰り返しも含めると4件で8周を検出。受理した1864件では3周を1件、8周を0件で検出しました。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Qwenの再判定4方式と終了状態3種。出力を途中で止めずに保存し、完結した関係の列で同じ一件の8連続と、任意の長さの組の8連続を比べる。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

出力を途中で止めずに保存し、完結した関係の列で同じ一件の8連続と、任意の長さの組の8連続を比べる。

**解釈の範囲**　Qwenの机の3収録で見つけて追加した事後集計。警報だけで誤りと確定はできない。

**[比較する行と列を確認](examples.md#tum-verified-qwen-cycles)**　`python -X utf8 catalog/query.py --example tum-verified-qwen-cycles`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-gemma-cut"></a>

### Gemmaの直接生成が止まったコマで、DINO併用後に関係は残るか

Gemmaで直接生成が打ち切られたのは89枚。DINOの枠だけを候補として使うR3は、このうち89枚を再判定し、物体を残せたのは88枚、関係を残せたのは87枚。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Gemmaの直接生成が打ち切られた89枚、4方式。直接生成が打ち切られた同じコマで、再判定への送信数、受理された物体や関係を含む枚数を数える。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

直接生成が打ち切られた同じコマで、再判定への送信数、受理された物体や関係を含む枚数を数える。

**解釈の範囲**　前段の出力が必須の方式は再判定を開始できない。位置や収納先の正誤は未判定。

**[比較する行と列を確認](examples.md#tum-verified-gemma-cut)**　`python -X utf8 catalog/query.py --example tum-verified-gemma-cut`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-gemma-limits"></a>

### Gemmaの再判定でも出力上限と文脈枠のどちらかに達するか

Gemmaの再判定4方式、計4,740件のうち実送信は2,115件。打ち切りは1件で、出力上限のみ1件、文脈枠のみ0件、両方0件。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Gemmaの再判定1,185枚、4方式。方式ごとに生成の停止理由、末尾の同じ関係または文字列の反復、所要時間を調べる。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

方式ごとに生成の停止理由、末尾の同じ関係または文字列の反復、所要時間を調べる。

**解釈の範囲**　末尾に二つの兆候が重なる場合がある。no_signal には連番のような別の形式の反復もあり得る。

**[比較する行と列を確認](examples.md#tum-verified-gemma-limits)**　`python -X utf8 catalog/query.py --example tum-verified-gemma-limits`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-gemma-delta"></a>

### 直接生成からGemmaで再判定したとき、関係が出るようになった枚数と出なくなった枚数は

GemmaでDINOの枠から再判定したR3は、直接生成にない関係出力を464枚で得た。逆に、直接生成だけに関係があるのは32枚。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Gemmaの直接グラフとの比較1,185枚、4方式。同じコマについて、関係が1件以上採用されたかを直接生成と方式ごとに比較する。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

同じコマについて、関係が1件以上採用されたかを直接生成と方式ごとに比較する。

**解釈の範囲**　両方式の関係の中身は同一とは限らない。どちらでも関係が出なかった場合には、未送信と送信後の失敗が含まれる。

**[比較する行と列を確認](examples.md#tum-verified-gemma-delta)**　`python -X utf8 catalog/query.py --example tum-verified-gemma-delta`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-gemma-joint"></a>

### Gemmaで両方式とも実行できたコマだけを比較するとどうなるか

GemmaでR3とR4の双方に送信した640枚のうち、関係を残したのはR3で606枚、R4で619枚。送信内容が同一の組はなく、同一要求での本文一致率は計算できません。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Gemmaの再判定2組。同じコマで両方の方式に要求を送れたコマに絞って、関係が残るコマ数を比較する。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

同じコマで両方の方式に要求を送れたコマに絞って、関係が残るコマ数を比較する。

**解釈の範囲**　同じ画像でも候補の内容と順序が変わり得る。条件の優劣や実際に省ける待ち時間は未検証。

**[比較する行と列を確認](examples.md#tum-verified-gemma-joint)**　`python -X utf8 catalog/query.py --example tum-verified-gemma-joint`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-gemma-cycles"></a>

### Gemmaの再判定で複数の関係を順に繰り返す例はどれだけあるか

打ち切り1件では、単一の関係でも複数の関係の組でも8周の反復は検出されませんでした。受理した2,054件では3周以上の反復が1件あり、8周に達したものはありません。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Gemmaの再判定4方式と終了状態3種。出力を途中で止めずに保存し、完結した関係の列で同じ一件の8連続と、任意の長さの組の8連続を比べる。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

出力を途中で止めずに保存し、完結した関係の列で同じ一件の8連続と、任意の長さの組の8連続を比べる。

**解釈の範囲**　Qwenの机の3収録で見つけて追加した事後集計。警報だけで誤りと確定はできない。

**[比較する行と列を確認](examples.md#tum-verified-gemma-cycles)**　`python -X utf8 catalog/query.py --example tum-verified-gemma-cycles`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-verified-gemma-models"></a>

### 同じ方式と同じ実写で再判定したときのQwenとGemmaの違いは

DINOの枠を使うR3では、両方に送れた1185枚で、両方に関係があるもの905枚、Qwenだけ72枚、Gemmaだけ152枚。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　両モデルの4方式。終了した同じ収録のうち、方式ごとに両モデルに送れた同じ画像に絞って数える。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

終了した同じ収録のうち、方式ごとに両モデルに送れた同じ画像に絞って数える。

**解釈の範囲**　方式ごとに対象のコマが異なり、位置・品名・関係の正しさは未評価。

**[比較する行と列を確認](examples.md#tum-verified-gemma-models)**　`python -X utf8 catalog/query.py --example tum-verified-gemma-models`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="limit-current"></a>

### Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか

TUMの先頭329枚でグラフ318件が4,096トークンに到達。全件で文脈枠が3,658トークン残り、最後に完成した37件は同じ自己関係だった。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Qwenで同じ329枚の説明とグラフ。出力上限、文脈枠の残り、同一関係の連続数を照合する。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

停止した境界を入力・生成トークン数で確認し、自己関係と末尾で同じ関係が続いた回数を調べる。7例の比較画面で先頭と末尾を読む。

**解釈の範囲**　この329枚は本集計の一部。出力上限を延ばした場合にいつ終わるかや、モデル本来の最大長は測っていない。

**[比較する行と列を確認](examples.md#limit-current)**　`python -X utf8 catalog/query.py --example limit-current`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [家庭用品・机・合成収納で生成設定を変える](series/reproduce.md#repetition) → [生成が打ち切られた記述の追跡](series/014.md#truncation) → [生成上限を延ばした実験014と016の同一入力を照合する](series/reproduce.md#cap-extension) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="limit-context"></a>

### 出力の枠が短いとき、文脈を使い切ったとき、文字列を繰り返したときをどう区別するか

合成図でQwenの候補再判定が途中で止まった21件は文脈枠9件と出力上限12件。後者のうち9件は異なる物体IDが41〜54個あり、関係の重複がなかった。Gemmaでは関係の重複がなくても文字列が反復した例があった。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　合成図288枚でモデル・停止理由別の応答。途中まで書けた物体IDの数、関係の重複、文字列の反復を確認する。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

入力と出力の合計が8,192に達したか、出力が4,096に達したかを確認。さらに関係の重複と本文の反復を調べる。

**解釈の範囲**　重複が見つからなくても、上限を延ばせば正しい関係が返るとは限らない。入力段階の拒否は別に扱う。

**[比較する行と列を確認](examples.md#limit-context)**　`python -X utf8 catalog/query.py --example limit-context`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [生成を開始できなかった入力と再確認の上限](series/016.md#reject) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [生成上限を延ばした実験014と016の同一入力を照合する](series/reproduce.md#cap-extension)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="limit-warning"></a>

### 自己関係が何件続いても、その後に物体をきちんと書き終える可能性があるか

TUMの先頭329枚で、先頭の自己関係8件で止めると物体のある5枚中4枚を失う。16件まで待つと打ち切り318件中316件を検知し、この標本で物体のある応答への警報は0件。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　TUMの先頭329枚の終了結果と警報の位置。検知、見逃し、通過したグラフの誤停止と残り文字割合を比べる。

**最初に開く資料**　[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [overall.tsv](../reproduce/inventory/generation-stops/through-6/overall.tsv)

打ち切りを検知した件数と、通常終了で物体や関係が残った応答への警報を同時に比較する。8・16・32・64件の規則では自己関係が連番で続く場合だけ数える。

**解釈の範囲**　先頭329枚を見て決めた比較。残った文字割合の中央値は時間の節約率を示さない。

**[比較する行と列を確認](examples.md#limit-warning)**　`python -X utf8 catalog/query.py --example limit-warning`

**関連する分析**　[生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-both-graphs"></a>

### 同じコマで、QwenとGemmaの片方だけが物体や関係を残したのは何枚か

同じ1,185枚で物体を残したのはQwenが207枚、Gemmaが640枚でした。関係まで残ったのはQwenが0枚、Gemmaが625枚でした。物体は両方が68枚、Qwenだけが139枚、Gemmaだけが572枚、両方なしが406枚。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同一の実写1,185枚とその内訳。採用した物体と関係について、両者にある、片方にのみある、どちらにもないコマをそれぞれ比較する。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

採用した物体と関係について、両者にある、片方にのみある、どちらにもないコマをそれぞれ比較する。

**解釈の範囲**　正解率ではない。同じ収録の近接コマを含む。元の予備実験とは分けて読む。

**[比較する行と列を確認](examples.md#tum-both-graphs)**　`python -X utf8 catalog/query.py --example tum-both-graphs`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [机・戸棚・部屋で段階ごとの候補と親を調べる](series/016.md#tum-compare)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-both-end"></a>

### 同じ写真で説明とグラフの出力上限・文脈枠・反復はどちらのモデルに多いか

上限によるグラフの打ち切りはQwenで792件、Gemmaで89件。通常終了後の不合格はそれぞれ0件と456件でした。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同一の実写1,185枚に対する説明とグラフの4条件。同じ画像の説明とグラフを分け、途中で切れた条件、反復の兆候と通常終了後の不合格を比べる。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

同じ画像の説明とグラフを分け、途中で切れた条件、反復の兆候と通常終了後の不合格を比べる。

**解釈の範囲**　停止した制限と反復の兆候は重なる。反復を検出しなかった場合も、上限の延長で解決するかは不明。

**[比較する行と列を確認](examples.md#tum-both-end)**　`python -X utf8 catalog/query.py --example tum-both-end`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [生成上限を延ばした実験014と016の同一入力を照合する](series/reproduce.md#cap-extension) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-both-invalid"></a>

### 長さでは止まっていないのに、物体名の空欄や不採用の関係でグラフが使えなかったか

Gemmaの通常終了後の不合格456件で、名称が全て空のコマは400件、一部が空のコマは52件。Qwenの受理したグラフのうち自己関係は324件。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同一の実写1,185枚でモデルごとの検査結果。同じ画像で出力の打ち切り、不合格、空のグラフ、物体のみ、関係ありに分ける。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

同じ画像で出力の打ち切り、不合格、空のグラフ、物体のみ、関係ありに分ける。

**解釈の範囲**　名称の空欄を調べ始めたのは最初の20枚を確認した後。不合格の本文を直して成功扱いにはしない。

**[比較する行と列を確認](examples.md#tum-both-invalid)**　`python -X utf8 catalog/query.py --example tum-both-invalid`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-both-overlap"></a>

### Qwen・Gemma・DINOのうち、同じ写真で検出位置と物体名が一致しやすい組はどれか

対応した枠のうち名称も一致した数はQwenとGemmaで22/87組、DINOとQwenで22/241組、DINOとGemmaで829/2394組。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同一の実写1,185枚で照合した位置と名称。同じ写真の3組で面積の重なりを使い、位置だけが一致した数と物体名も一致した数を分ける。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

同じ写真の3組で面積の重なりを使い、位置だけが一致した数と物体名も一致した数を分ける。

**解釈の範囲**　コマをまたぐ同一個体の対応ではない。両者の誤りや類義語があり、人手による正誤の判定が要る。

**[比較する行と列を確認](examples.md#tum-both-overlap)**　`python -X utf8 catalog/query.py --example tum-both-overlap`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-both-period"></a>

### 反復していても文字の周期が長いために見逃した例は何件か

Gemmaのグラフの打ち切り89件で、固定の末尾検査は69件、長い周期を含めると80件。従来の複数の検査のどれにも反応しなかったものを11件拾った。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ実写1,185枚で打ち切られた4条件。条件と終了状態を分け、周期1〜64文字の集計と上限なしの集計を比べる。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

条件と終了状態を分け、周期1〜64文字の集計と上限なしの集計を比べる。

**解釈の範囲**　机1の271番で長い周期を見て追加した探索的な解析。末尾に残る完全反復を数えた結果で、途中停止の安全性は未検証。

**[比較する行と列を確認](examples.md#tum-both-period)**　`python -X utf8 catalog/query.py --example tum-both-period`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-both-same"></a>

### 同じ写真でQwenもGemmaもグラフが打ち切られたのは何枚か

両方の打ち切りは1,185枚中61枚。Qwenだけ731枚、Gemmaだけ28枚。机1の233番は同じ自己関係と物体名の反復が別々に起きた。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ実写1,185枚の2モデルのグラフ。同じ入力の2件を照合し、長さで停止した組み合わせを4通りに分ける。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

同じ入力の2件を照合し、長さで停止した組み合わせを4通りに分ける。

**解釈の範囲**　neither には形式が不正だった出力も入る。233番は違う反復が起きたために選んだ例。

**[比較する行と列を確認](examples.md#tum-both-same)**　`python -X utf8 catalog/query.py --example tum-both-same`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-both-ready"></a>

### グラフの打ち切りで、DINOを併用しても次の再判定に進めないのは何枚か

TUMの1,185枚から再判定に送れるのは、DINOの枠を使うR3で1,185枚、R4のQwenで393枚、Gemmaで640枚、両方のグラフとDINOを使うR6-withDで145枚です。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ実写に対する8方式の入力条件。必要なグラフが一つでも失敗した場合、すべて合格して候補がゼロの場合、再判定に送れる場合に分ける。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

必要なグラフが一つでも失敗した場合、すべて合格して候補がゼロの場合、再判定に送れる場合に分ける。

**解釈の範囲**　前段の結果と処理条件から求めた枚数。再判定で得られた応答数や検索精度ではない。合成図では2,304件の処理実績と照合した。

**[比較する行と列を確認](examples.md#tum-both-ready)**　`python -X utf8 catalog/query.py --example tum-both-ready`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-both-numbered"></a>

### 完全な繰り返しのほかに連番や同一単語の多用も起きているか

Gemmaのグラフで打ち切られた89件のうち末尾の完全反復は80件。残り9件のうち1件で長い連番を検出。机3の1259番では一つの名前に container が495回出た。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Gemmaのグラフの終了状態別の反復。終了状態別に、各値の連番、最も多い単語の出現回数、関係の主語IDだけが連続して増える長さを見る。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

終了状態別に、各値の連番、最も多い単語の出現回数、関係の主語IDだけが連続して増える長さを見る。

**解釈の範囲**　事後集計。長い連番は受理されたグラフにも3件あり、これだけで打ち切りや誤認識とは判断できない。

**[比較する行と列を確認](examples.md#tum-both-numbered)**　`python -X utf8 catalog/query.py --example tum-both-numbered`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-both-blank"></a>

### 上限を延ばしても物体名の空欄が残る出力はあるか

オフィスで4件の打ち切りに41〜46個の確定済みの空欄があり、同じ出力の続きだけでは形式検査を通らない。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　Gemmaの末尾の完全反復がないグラフの打ち切り。Gemmaで末尾の完全反復のない打ち切りを列挙し、完結した物体だけを元の検査にかけて、空欄と重複した枠を調べる。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

Gemmaで末尾の完全反復のない打ち切りを列挙し、完結した物体だけを元の検査にかけて、空欄と重複した枠を調べる。

**解釈の範囲**　末尾に完全な繰り返しがある出力はこの表に含めない。blocked が0でも、延長すれば完成したとは言えない。

**[比較する行と列を確認](examples.md#tum-both-blank)**　`python -X utf8 catalog/query.py --example tum-both-blank`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-both-scene"></a>

### 机やオフィスで動いた方式でも、戸棚に変わると出力が減るか

机の3収録とオフィスの899枚では、Qwenが物体を残せたのは14枚、Gemmaは570枚でした。戸棚の286枚ではQwenが193枚、Gemmaが70枚で、物体が出たコマ数の多いモデルが入れ替わりました。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　収録別と合計、各2モデル。収録ごとに、打ち切り・通常終了後の不合格・空のグラフ・物体だけ・関係ありを比較する。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

収録ごとに、打ち切り・通常終了後の不合格・空のグラフ・物体だけ・関係ありを比較する。

**解釈の範囲**　追加集計。コマ数の比較で物体の正解率ではない。all は収録別の数に加えない。

**[比較する行と列を確認](examples.md#tum-both-scene)**　`python -X utf8 catalog/query.py --example tum-both-scene`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="tum-pilot-pair"></a>

### 机・オフィス・戸棚の代表画像6枚を1枚ずつ比べると、どちらのモデルで物体と関係が残るか

予備6枚のうち、物体ありは両モデル2枚、Qwenだけ1枚、Gemmaだけ2枚、両方なし1枚。採用された関係のある4枚はすべてGemmaだけだった。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　各収録から1枚ずつの同一画像。物体と採用関係を含むグラフ、モデル間の位置と名称の一致を測る。

**最初に開く資料**　[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [summary.tsv](../reproduce/inventory/direct-replies/tum/paired/through-6/summary.tsv)

コマ別の結果でQwenとGemmaの物体数・関係数を確認し、同じ位置に対応した枠や採用した関係が両者で一致するかを調べる。

**解釈の範囲**　同じ映像の各1枚だけを使った予備実験。後に同じ画像で再度試した場合は新しい場面として数えない。

**[比較する行と列を確認](examples.md#tum-pilot-pair)**　`python -X utf8 catalog/query.py --example tum-pilot-pair`

**関連する分析**　[同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [机・戸棚・部屋で段階ごとの候補と親を調べる](series/016.md#tum-compare) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="prefix-transfer"></a>

### 生成を早く打ち切ると正常なグラフをいくつ失うか

同じ辺8回または規定の反復256文字で、本文3,072文字以上なら、Qwenの打ち切り121件中103件、Gemmaの49件中10件を検知。正常への警報は0件。

**抽出例の根拠**　横断 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ424枚での各モデルのグラフ出力。初めて警報が出る時点と最終結果を照合する。

**最初に開く資料**　[追試・追加分析 反復で打ち切りを見抜けるか、正常な生成まで止めるか](../reproduce/inventory/response-time/PREFIX.md) ／ [prefix.tsv](../reproduce/inventory/response-time/prefix.tsv)

main と length_only の valid_flagged、nonempty_flagged を比較。説明文では別の four10 を使う。

**解釈の範囲**　保存した本文での診断。残った文字の割合から、実際に短縮できる秒数は決まらない。

**[比較する行と列を確認](examples.md#prefix-transfer)**　`python -X utf8 catalog/query.py --example prefix-transfer`

**関連する分析**　[反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [反復を早く検知して短縮できるか](series/016.md#prefix) → [家庭用品・机・合成収納で生成設定を変える](series/reproduce.md#repetition) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="repetition"></a>

### 反復や出力上限への対策で有用な情報が増えたか

収納24枚でGemmaの反復ペナルティを1.0→1.1にすると完了20→24枚、実写の種類一致は21→5件。

**抽出例の根拠**　静止画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　収納24枚の同じ入力と指示。反復と完了件数を比べる。名前が合うかは同じ資料の別表で見る。

**最初に開く資料**　[追試・追加分析 反復ペナルティで収納先の検出は良くなるか](../reproduce/cases/location/inventory/penalty/RESULTS.md) ／ [totals.tsv](../reproduce/cases/location/inventory/penalty/totals.tsv)

同じ要求で形式、物品あり、辺あり、正しい位置・種類を比較。途中出力の救済と新規再推論を別扱いにする。

**解釈の範囲**　上限とプロンプトを同時変更した場合に一方だけの効果とは断定できない。

**[比較する行と列を確認](examples.md#repetition)**　`python -X utf8 catalog/query.py --example repetition`

**関連する分析**　[反復ペナルティで収納先の検出は良くなるか](series/reproduce.md#penalty-panel) → [家庭用品・机・合成収納で生成設定を変える](series/reproduce.md#repetition) → [反復を早く検知して短縮できるか](series/016.md#prefix) → [生成を開始できなかった入力と再確認の上限](series/016.md#reject) → [ID重複や空の名前を含む回答を救済したらどうなるか](series/016.md#partial) → [Gemma の物品名の反復を抑える](series/016.md#retry) → [Gemma の反復抑制を同じ入力で再検証](series/reproduce.md#penalty) → [品名を短く指定すると見落としは減るか](series/reproduce.md#brief) → [生成が打ち切られた記述の追跡](series/014.md#truncation) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [生成上限を延ばした実験014と016の同一入力を照合する](series/reproduce.md#cap-extension)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="format"></a>

### 実行成功のうち何件が検索に使えるグラフか

実写36枚でQwenは36枚が形式合格、物体を持つのは4枚。Gemmaは形式合格17枚中16枚。

**抽出例の根拠**　静止画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　写真ごとの応答1件。形式に合う応答のうち空のものと物体を含むものを分ける。

**最初に開く資料**　[追試・追加分析 形式は正しいのに空のグラフが返る頻度](../reproduce/inventory/recognition/README.md) ／ [summary.tsv](../reproduce/inventory/recognition/reference/summary.tsv)

未実施、前段失敗、形式不正、空の物品、辺なし、正解不一致を別集計。最初期と後続の判定規則も比較。

**解釈の範囲**　処理が終わった件数は利用可能なグラフ数を表さない。空の回答を分母から除かない。

**[比較する行と列を確認](examples.md#format)**　`python -X utf8 catalog/query.py --example format`

**関連する分析**　[形式は正しいのに空のグラフが返る頻度](series/reproduce.md#health) → [有効な出力を形式判定で落としていないか](series/002.md#failure) → [Qwen 2B・4B、RelTR、PGSG、DINO の出発点](series/001.md#pilot) → [自由な JSON の表現ゆれと本当の欠落](series/015.md#plain) → [ID重複や空の名前を含む回答を救済したらどうなるか](series/016.md#partial) → [Gemma 座標との融合、再実行、壊れた応答の救済](series/016.md#render-plus) → [実写36枚で質問の対象を写真と枠まで照合](series/reproduce.md#scene) → [動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery) → [同じ机で最後の候補時刻が合うと、物品の枠も合うか](series/reproduce.md#desk-i5) → [正解枠・候補順・回答上限・時刻引用の原記録](series/reproduce.md#aux-raw) → [終了した処理と画像ごとの未出力を分ける](series/reproduce.md#checkpoints) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix)

[箱の候補と応答の状態を2方式で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/requery/view.html) ／ [切り替え方と全コマの画像の取得](../reproduce/inventory/requery/README.md#同じコマに2つの候補を重ねる)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

## 所在と検索

<a id="contents"></a>

### 箱や棚の中身が一覧に出ないのは、どの段階で失敗したからか

10問×26方式で延べ260件。生成失敗131件、生成後に収納先の枠なし46件。残る83件中49件は中身が0件。全物品の一致は0件。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ画像と同じ収納先で位置を対応付けた物品。両端の枠があるのに指定収納先へ結べない例を探す。

**最初に開く資料**　[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [summary.tsv](../experiments/016/still_storage/reports/all/summary.tsv)

生成に失敗した場合、指定した収納先がない場合、収納先があっても物品がない場合を分ける。両端があれば親子関係の向きを調べる。

**解釈の範囲**　実写は密集した箱2枚、合成は8枚。見える直下の物品だけが対象。後の時点や内部まで再帰的に一覧化した場合は別途判定する。

**[比較する行と列を確認](examples.md#contents)**　`python -X utf8 catalog/query.py --example contents`

**関連する分析**　[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) → [物品を列挙した候補が正しい所在案内につながるか](series/reproduce.md#links) → [直接回答、位置検出、グラフからの個数](series/016.md#count-graph) → [個数を候補上限に使う効果と親箱の辺での脱落](series/016.md#count-cap) → [外箱だけ見えるときに根拠が残る収納経路](series/016.md#oracle) → [入れ子収納の全72条件をどう比較するか](series/016.md#grid) → [実際の収納場所と現物を照合する記録票](series/016.md#capture) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search)

**実用の目標**　[箱や棚の直下の物品を列挙できるか](targets.md#direct) ／ [内箱や袋をたどって中身を漏れなく列挙できるか](targets.md#recursive) ／ [どれだけの質問に回答できたか](targets.md#coverage) ／ [中身の個数をいくつ間違えるか](targets.md#mae)

[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)

<a id="inventory-edge"></a>

### 物品と箱の枠が全部そろっても一覧が間違うのはなぜか

実写 p05-list の R3-Q では、箱と12物品の位置がすべて合った。10件は箱から物品へ逆向き、2件は別の相手に向き、正しく一覧に載ったのは0件。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ箱と中身を指した12組の枠。向きが合う関係、逆向きだけの関係、別の相手への接続を分ける。

**最初に開く資料**　[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [summary.tsv](../experiments/016/still_storage/reports/all/summary.tsv)

同じ物品の参照と予測の枠を表示し、forward と reverse を比較する。別の相手へ向かう辺と、親への接続がない場合も確認する。

**解釈の範囲**　元の採点は枠の位置を使い、名前は照合しない。全矢印を後から反転する診断は別集計。選んだ対象外にある枠も実在する可能性がある。

**[比較する行と列を確認](examples.md#inventory-edge)**　`python -X utf8 catalog/query.py --example inventory-edge`

**関連する分析**　[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [個数を候補上限に使う効果と親箱の辺での脱落](series/016.md#count-cap) → [物品を列挙した候補が正しい所在案内につながるか](series/reproduce.md#links) → [両モデルの合意と物品・収納先の候補被覆](series/016.md#agree) → [同じフレーム列を順方向・逆方向にたどる](series/016.md#direction) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent)

**実用の目標**　[箱や棚の直下の物品を列挙できるか](targets.md#direct) ／ [中身の個数をいくつ間違えるか](targets.md#mae)

[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)

<a id="opaque"></a>

### 閉じたコンテナを見て中身を断定しなかったのか、容器自体を見逃したのか

2問×26方式のうち、グラフ生成が成立しなかったのは24件、生成できても指定した容器を見つけられなかったのは26件。枠があって中身の主張なしは2件。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　中身を確認できない指定容器の同じ2問。容器の枠を見つけられた場合だけ、直接の中身の主張があったか判定する。

**最初に開く資料**　[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [summary.tsv](../experiments/016/still_storage/reports/all/summary.tsv)

指定容器に位置が対応したかを確認してから、その中にあると主張した物品を数える。p16-opaque と p17-opaque を比較。

**解釈の範囲**　中身が不明な2問。主張がなかった場合も、不明と正しく説明したかは未確認。物が存在しないことを確かめた設問とは分ける。

**[比較する行と列を確認](examples.md#opaque)**　`python -X utf8 catalog/query.py --example opaque`

**関連する分析**　[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) → [外箱だけ見えるときに根拠が残る収納経路](series/016.md#oracle) → [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) → [独立画像の追加正例・不在と誤りの再点検](series/015.md#public-audit) → [実写の倉庫ラックでコンテナ・パレットの位置と個数](series/016.md#rack) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search)

**実用の目標**　[内箱や袋をたどって中身を漏れなく列挙できるか](targets.md#recursive) ／ [所在を断定した案内に誤りはどれだけあるか](targets.md#error) ／ [どれだけの質問に回答できたか](targets.md#coverage) ／ [見えない中身や根拠の弱い所在を断定していないか](targets.md#unsupported)

[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)

<a id="guide"></a>

### 候補を複数提示すると正解が増えるか、誤案内が増えるか

実写16問で物品の候補を3件まで許すとQwenの直接の相手までの一致は2→5問。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　実写16問の物品と指定経路。候補の上限を変え、正しい親の案内、保留、誤案内を分ける。

**最初に開く資料**　[追試・追加分析 物品の候補を1件から3件に増やす](../reproduce/cases/location/RESULTS.md) ／ [trials.tsv](../reproduce/cases/location/trials.tsv)

1件と3件を質問単位で対応させ、対象、直接の相手、経路の完全一致、誤案内、見直し枚数を比較。

**解釈の範囲**　正しい候補が含まれても首位とは限らない。合意で案内を控えた件数も分母に残す。

**[比較する行と列を確認](examples.md#guide)**　`python -X utf8 catalog/query.py --example guide`

**関連する分析**　[物品の候補を1件から3件に増やす](series/reproduce.md#location) → [写真を指定して探すとき候補を何件出すか](series/016.md#where) → [複数の親候補と重複した机に対する案内を一つにする](series/016.md#resolve) → [両モデルの合意と物品・収納先の候補被覆](series/016.md#agree) → [物品を列挙した候補が正しい所在案内につながるか](series/reproduce.md#links) → [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1) ／ [3候補を確認すれば正解に着けるか](targets.md#hit3) ／ [所在を断定した案内に誤りはどれだけあるか](targets.md#error) ／ [どれだけの質問に回答できたか](targets.md#coverage)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)

<a id="refine-photo"></a>

### DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか

DINOからQwenに渡すと42問中の1位一致は21問から17問に変わった。Gemmaは17問。正解枠626件との位置と名前の一致は順に66、56、53件。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ静止画での物品の位置と名前、検索結果。位置、名前、検索順位、不在での回答を別々に読む。

**最初に開く資料**　[追試・追加分析 静止画23方式の対照と、写真1枚を除いたときの差の範囲](../reproduce/inventory/public-stills/refine/PAIRS.md) ／ [comparisons.tsv](../reproduce/inventory/public-stills/refine/comparisons.tsv)

R2-Dの同じ候補を使うR3-QとR3-Gを比べる。直接生成はR1、直接生成の候補を加えたときはR4を開く。失敗した画像も分母に含む。

**解釈の範囲**　正例42問と不在12問。残る326問は有無を採点していない。名称と位置の一致は収納先の正しさを保証しない。

**[比較する行と列を確認](examples.md#refine-photo)**　`python -X utf8 catalog/query.py --example refine-photo`

**関連する分析**　[静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1) ／ [3候補を確認すれば正解に着けるか](targets.md#hit3)

[同じ写真で単体と併用の候補の採否・競合を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/view.html) ／ [入力・検索例・原画を重ねる方法](../reproduce/inventory/public-stills/refine/README.md)

<a id="refine-split"></a>

### QwenとGemmaの1位一致数が同じなら、同じ物品を見つけたのか

DINOの同じ候補から1位で当てた17問のうち、共通は16問。Qwenだけが当てた棚と、Gemmaだけが当てた机が各1問あった。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　2モデルで同じ物品名を尋ねる。合計で差し引きゼロでも、異なる質問で当たったかを確認する。

**最初に開く資料**　[追試・追加分析 静止画23方式の対照と、写真1枚を除いたときの差の範囲](../reproduce/inventory/public-stills/refine/PAIRS.md) ／ [comparisons.tsv](../reproduce/inventory/public-stills/refine/comparisons.tsv)

左にR3-Q、右にR3-Gを置いた正例42問で、lost と gained を調べる。photo で画像と候補を照合する。

**解釈の範囲**　個体を識別した正解数ではなく、指定した写真内の同名の正解枠に重なった質問数。

**[比較する行と列を確認](examples.md#refine-split)**　`python -X utf8 catalog/query.py --example refine-split`

**関連する分析**　[静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine)

[同じ写真で単体と併用の候補の採否・競合を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/view.html) ／ [入力・検索例・原画を重ねる方法](../reproduce/inventory/public-stills/refine/README.md)

<a id="still-robust"></a>

### 写真を1枚外すだけで、方式間の差の向きは変わるか

DINOからQwenの再判定へ替えたときの1位一致率の差は、正例がある27枚からどの1枚を外しても−10.3〜−7.5ポイント。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　注釈がある写真を単位とする対応比較。合計、写真の等重み平均、1枚ずつ除いた差の幅を比べる。

**最初に開く資料**　[追試・追加分析 静止画23方式の対照と、写真1枚を除いたときの差の範囲](../reproduce/inventory/public-stills/refine/PAIRS.md) ／ [comparisons.tsv](../reproduce/inventory/public-stills/refine/comparisons.tsv)

比較表で左と右の方式と指標を固定する。差は右から左を引いた値。ほかの組み合わせは21方式の全210対を収録。

**解釈の範囲**　同じ写真に複数の質問がある。1枚ずつ外した範囲は統計的な信頼区間ではない。

**[比較する行と列を確認](examples.md#still-robust)**　`python -X utf8 catalog/query.py --example still-robust`

**関連する分析**　[静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1) ／ [3候補を確認すれば正解に着けるか](targets.md#hit3)

[同じ写真で単体と併用の候補の採否・競合を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/view.html) ／ [入力・検索例・原画を重ねる方法](../reproduce/inventory/public-stills/refine/README.md)

<a id="refine-drop"></a>

### 探す物品は、候補の提案、採否、改名、親の競合のどこで消えたか

DINOをQwenで再判定した場合、626枠のうち473枠は重なる候補なし、10枠は不採用、16枠は残った候補の親がすべて競合。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　注釈された626枠から候補へ逆引き。同一の正解枠を二重に数えず失敗段階を切り分ける。

**最初に開く資料**　[追試・追加分析 静止画38枚でDINOの候補をQwenとGemmaで再判定する](../reproduce/inventory/public-stills/refine/README.md) ／ [boxes.tsv.gz](../reproduce/inventory/public-stills/refine/boxes.tsv.gz)

reasons で大きな原因を見た後、losses の unit と candidates の枠番号をつないで、提示時と再判定後の名前を確認する。

**解釈の範囲**　IoU 0.5以上で重なる候補の有無から順に分類する。別の正解枠への割り当てでも名前不一致の群に入る。

**[比較する行と列を確認](examples.md#refine-drop)**　`python -X utf8 catalog/query.py --example refine-drop`

**関連する分析**　[静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs)

[同じ写真で単体と併用の候補の採否・競合を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/view.html) ／ [入力・検索例・原画を重ねる方法](../reproduce/inventory/public-stills/refine/README.md)

<a id="refine-parents"></a>

### 机の名前と枠が残っているのに検索できないのはなぜか

親が複数ある物品を不明にしていた。DINOとQwenで競合する関係だけを外すと、1位一致は17→20問、不在への誤答は5→6問。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じノードと名前で親候補だけを変更。検索の改善と不在での誤答をともに数える。

**最初に開く資料**　[追試・追加分析 静止画38枚でDINOの候補をQwenとGemmaで再判定する](../reproduce/inventory/public-stills/refine/README.md) ／ [boxes.tsv.gz](../reproduce/inventory/public-stills/refine/boxes.tsv.gz)

R3-Qの試算を開く。parent-cases でどの親が競合したか、parent-queries で同じ写真のどの質問が変化したかを追う。

**解釈の範囲**　事後の診断。親を選び直しておらず、元の実験結果も変更しない。正しい収納先を判断できたとは言えない。

**[比較する行と列を確認](examples.md#refine-parents)**　`python -X utf8 catalog/query.py --example refine-parents`

**関連する分析**　[静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs) → [箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders)

[同じ写真で単体と併用の候補の採否・競合を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/view.html) ／ [入力・検索例・原画を重ねる方法](../reproduce/inventory/public-stills/refine/README.md)

<a id="refine-same"></a>

### DINOに単体モデルの候補を加えても入力が変わらない例はあるか

Qwenは直接生成で38枚とも物品を出さず、R3-QとR4-Qは再判定の入力もグラフも全38枚で一致した。

**抽出例の根拠**　静止画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ写真とモデルへの二つの要求。別々に呼んだ場合と同じ結果を流用した場合を分ける。

**最初に開く資料**　[追試・追加分析 静止画38枚でDINOの候補をQwenとGemmaで再判定する](../reproduce/inventory/public-stills/refine/README.md) ／ [boxes.tsv.gz](../reproduce/inventory/public-stills/refine/boxes.tsv.gz)

候補を追加する前後の件数、要求の一致、応答から得たグラフの一致、記録先の一致を順に調べる。

**解釈の範囲**　同一画像の別の要求。同じグラフを独立な38枚の追加データとして扱わない。

**[比較する行と列を確認](examples.md#refine-same)**　`python -X utf8 catalog/query.py --example refine-same`

**関連する分析**　[静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [静止画38枚で再利用した判定と追加で実行した要求の区別](series/reproduce.md#still-cost)

[同じ写真で単体と併用の候補の採否・競合を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/view.html) ／ [入力・検索例・原画を重ねる方法](../reproduce/inventory/public-stills/refine/README.md)

<a id="rank-photo"></a>

### 1枚の写真で検出を増やすと「どこ」の1位は増えるか

全景に4分割を足すと位置と名前が一致した枠は66→79。検索の1位一致は42問中21→16、順位を問わなければ23→26。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　同一写真で正例枠のある42問。先頭、上位3件、全候補のどこに正例の枠が入るかを比べる。

**最初に開く資料**　[追試・追加分析 静止画38枚で検出枠と日本語の検索順位を照合する](../reproduce/inventory/public-stills/README.md) ／ [view.html](../reproduce/inventory/public-stills/view.html)

比較画面で全景と全景＋分割を選び、正例のある問を左右で比較する。処理に失敗した写真、候補なし、最初に重なる順位を確認する。

**解釈の範囲**　同一写真の中から探す開発評価。正例のある42問、不在12問、未判定326問を分ける。収納の親や写真横断の順位は別の評価。

**[比較する行と列を確認](examples.md#rank-photo)**　`python -X utf8 catalog/query.py --example rank-photo`

**関連する分析**　[静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) → [収納・所在確認の公開写真と収録元](series/016.md#public) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1) ／ [3候補を確認すれば正解に着けるか](targets.md#hit3)

[同じ写真で単体と併用の候補の採否・競合を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/view.html) ／ [入力・検索例・原画を重ねる方法](../reproduce/inventory/public-stills/refine/README.md)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

<a id="tie-order"></a>

### 正例の枠が残っているのに「本」が26位になった理由は何か

1位から外れた6問とも、元の1位と同じ枠が先頭と同点で残っていた。本の例は27件が同点で、IDの文字順では26位、数値順では1位。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　先頭が正例枠から外れた6問。同じ候補が残るか、先頭と同点かを調べる。選んだ失敗例に限る。

**最初に開く資料**　[追試・追加分析 静止画38枚で検出枠と日本語の検索順位を照合する](../reproduce/inventory/public-stills/README.md) ／ [view.html](../reproduce/inventory/public-stills/view.html)

比較画面で右の「最初の一致」を選び、枠と名前を照合。元のID文字順、ID数値順、検出スコア順に切り替えて順位の変化を調べる。

**解釈の範囲**　同点内だけを変える事後分析。数値順は全景候補が先に登録される影響を受ける。位置が合っても検索状態が曖昧なことがある。

**[比較する行と列を確認](examples.md#tie-order)**　`python -X utf8 catalog/query.py --example tie-order`

**関連する分析**　[静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) → [同じ名称で同点の候補を並べ替える](series/016.md#ties) → [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs)

**実用の目標**　[3候補を確認すれば正解に着けるか](targets.md#hit3)

[静止画38枚で枠と順位を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/view.html) ／ [原画の取得と質問別の集計](../reproduce/inventory/public-stills/README.md)

<a id="image-search"></a>

### 写真を指定せずに日本語で過去の写真を探せるか

収納24枚を横断した検索では百科事典の第5巻が通常31位から経路優先で2位になった例がある。

**抽出例の根拠**　静止画 ／ 所在の設問　[ほかの根拠と比べる](basis.md)

**比較の単位**　実写の16問と横断検索する写真群。目的の写真と、その中の正しい物品がそれぞれ何位かを見る。

**最初に開く資料**　[実験016 写真を指定せず全24枚から所在を探す](../experiments/016/still_storage/search/across/README.md) ／ [summary.tsv](../experiments/016/still_storage/search/across/reports/summary.tsv)

写真を指定した条件、全写真の横断、実写36コマの枠付き検索で、先頭と上位3件、同点、位置の一致を追う。

**解釈の範囲**　例示した順位の変化は1問。巻号そのものを読み取ったとは限らない。

**[比較する行と列を確認](examples.md#image-search)**　`python -X utf8 catalog/query.py --example image-search`

**関連する分析**　[写真を指定せず全24枚から所在を探す](series/016.md#across) → [写真を指定して探すとき候補を何件出すか](series/016.md#where) → [実写36枚で質問の対象を写真と枠まで照合](series/reproduce.md#scene) → [同じ名称で同点の候補を並べ替える](series/016.md#ties) → [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs)

[実写6枚で2方式の検索候補と親の枠を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/view.html) ／ [比較表・検索例・注意点](../reproduce/inventory/tum-stages/README.md)

<a id="absent"></a>

### 見えていない物や存在しない物への誤案内を防げるか

不在が注釈された種類、外から見えない中身、検出器が見落とした物を分ける。

**抽出例の根拠**　静止画 ／ 物品の枠と不在　[ほかの根拠と比べる](basis.md)

**比較の単位**　正例のある42問と不在の12問。正例の回収と、不在と分かる場面で回答を控えた数を分ける。

**最初に開く資料**　[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [summary.tsv](../experiments/016/still_storage/reports/all/summary.tsv)

p16-opaque と p17-opaque は中身が見えない対照。別の不在ラベルと棄権条件で誤提示と見送りを確認。

**解釈の範囲**　2問だけで不在一般を評価しない。見えないことは存在しないことの証拠にはならない。

**[比較する行と列を確認](examples.md#absent)**　`python -X utf8 catalog/query.py --example absent`

**関連する分析**　[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) → [人が不在を確認したラベルに反する予測](series/015.md#neg) → [独立画像の追加正例・不在と誤りの再点検](series/015.md#public-audit) → [外箱だけ見えるときに根拠が残る収納経路](series/016.md#oracle) → [複数の親候補と重複した机に対する案内を一つにする](series/016.md#resolve) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs)

**実用の目標**　[所在を断定した案内に誤りはどれだけあるか](targets.md#error) ／ [見えない中身や根拠の弱い所在を断定していないか](targets.md#unsupported)

[中身の一覧と、見えない箱の判定を比べる](inventory.md) ／ [各物品の接続](inventory-items.tsv.gz)

<a id="frame-search"></a>

### 連続動画を日本語で探すと、元の場面に戻れるか

11動画3,089枚では短い英語への変換で指定時刻±1秒が上位3件に6/36問。収録を教えると9問。

**抽出例の根拠**　動画 ／ 時刻・個体・動作　[ほかの根拠と比べる](basis.md)

**比較の単位**　11動画の36問と選定した参考時刻。時間差と上位何件で届くかを見る。参考時刻はAIによる選定。

**最初に開く資料**　[追試・追加分析 11動画を横断した時刻検索と収録内検索](../reproduce/cases/probes/RESULTS.md) ／ [summary.tsv](../reproduce/cases/probes/summary.tsv)

同じ36問で検索対象を固定し、質問表現、画像・OCR・説明文、対象枠、正しい録画と時刻を比較。

**解釈の範囲**　36コマだけから選ぶ試験は別の母集団。AIが選んだ参照時刻と人の所在台帳を区別。

**[比較する行と列を確認](examples.md#frame-search)**　`python -X utf8 catalog/query.py --example frame-search`

**関連する分析**　[11動画を横断した時刻検索と収録内検索](series/reproduce.md#probes) → [実写36枚で質問の対象を写真と枠まで照合](series/reproduce.md#scene) → [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) → [1秒ごとの実写動画検索に OCR を加える](series/016.md#video-ocr) → [公開実写11動画・固定36コマと補助質問](series/016.md#media) → [最後に見た原画を公開データで照合する](series/reproduce.md#lookup) → [検索結果から根拠の原画と動画時刻へ戻る](series/016.md#finder) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders)

**実用の目標**　[3候補を確認すれば正解に着けるか](targets.md#hit3)

<a id="tum"></a>

### 机や戸棚の同じ候補に対して、文字・E5・SigLIP・統合で何が変わるか

実写の机で「本」を尋ねると、R1-G の文字検索は候補なし。統合検索の先頭には book_opencv_white_01 が残る。親の位置も原画で確認できる。

**抽出例の根拠**　静止画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　6収録から各1枚、1枚10問。同じ候補を4方式で並べ、先頭の物品名や根拠の違いを見る。

**最初に開く資料**　[追試・追加分析 同じ机や戸棚で日本語の質問に対する順位と枠を比較する](../reproduce/inventory/tum-stages/README.md) ／ [methods.tsv](../reproduce/inventory/tum-stages/methods.tsv)

実写6枚の比較画面で「文字検索と E5」を選ぶ。同じ認識結果で検索方式を変え、次に検索方式を固定して単体・DINO併用・全景・局所を比較する。

**解釈の範囲**　各収録1枚で10問ずつ。候補が1つでもあれば、文字以外の3方式は順位を付ける。候補の提示率、時系列の追跡、所在の正解率を分ける。

**[比較する行と列を確認](examples.md#tum)**　`python -X utf8 catalog/query.py --example tum`

**関連する分析**　[同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [机・戸棚・部屋で段階ごとの候補と親を調べる](series/016.md#tum-compare) → [実写の段階認識を日本語で検索する条件](series/016.md#stage-lookup) → [入れ子と室内で列挙・確認・関係の処理を再現する](series/reproduce.md#stage-check) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [連続撮影の予備試験と隣接・支持・項目順](series/016.md#baselines) → [全景と切り出しで同じ対象の判定を比較](series/016.md#local) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

[実写6枚で2方式の検索候補と親の枠を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/view.html) ／ [比較表・検索例・注意点](../reproduce/inventory/tum-stages/README.md)

<a id="ego-rank"></a>

### 実写の候補をE5・SigLIP・文字検索で並べると何が変わるか

実写8枚で検索順を比べると文字で候補が出た延べ103件に対して、埋め込みは620件。文字の先頭と同じ候補を選ぶのはE5で74件、SigLIPで34件。

**抽出例の根拠**　静止画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　8収録から各1枚、同じ80問。文字と埋め込みが候補を返すか、どの物を選ぶかを比べる。

**最初に開く資料**　[追試・追加分析 実写8収録で場所を尋ねたときの候補と順位を照合する](../reproduce/inventory/ego-search/README.md) ／ [methods.tsv](../reproduce/inventory/ego-search/methods.tsv)

同じ80問のI4を選ぶ。文字の候補がある条件で先頭の一致と上位3件への残り方を調べ、実写比較画面で枠と根拠を確認する。

**解釈の範囲**　16方式は4通りの候補の組み合わせを含む。1収録1枚で、実物や時刻の正答率は算出できない。

**[比較する行と列を確認](examples.md#ego-rank)**　`python -X utf8 catalog/query.py --example ego-rank`

**関連する分析**　[実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [連続撮影の予備試験と隣接・支持・項目順](series/016.md#baselines) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay) → [箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders)

**実用の目標**　[3候補を確認すれば正解に着けるか](targets.md#hit3)

<a id="ego-route"></a>

### 「本」の所在が11段の経路で返るとき何を疑うか

1枚の実写からGemmaが作ったグラフで「本」に親が11段連なる。検索の confirmed は実際の収納先の正しさを保証しない。

**抽出例の根拠**　静止画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　1枚の同じ質問に付いた親の列。親が連なる経路と根拠を読む。実際の収納の深さは未確認。

**最初に開く資料**　[追試・追加分析 実写8収録で場所を尋ねたときの候補と順位を照合する](../reproduce/inventory/ego-search/README.md) ／ [methods.tsv](../reproduce/inventory/ego-search/methods.tsv)

実写比較画面の最初の「本」でモデルの関係を追い、観測時刻と各親の意味を原画で確認する。質問別の path は外側から読む。

**解釈の範囲**　長い経路の例を1件選んだ診断。今回の実写では物品・収納先の正解ラベルがない。

**[比較する行と列を確認](examples.md#ego-route)**　`python -X utf8 catalog/query.py --example ego-route`

**関連する分析**　[実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [連続撮影の予備試験と隣接・支持・項目順](series/016.md#baselines) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [物品の候補を1件から3件に増やす](series/reproduce.md#location) → [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay)

<a id="last-seen"></a>

### 最後に見た時刻と、その時の位置を同時に当てられるか

別25動画で単語別に検出すると物と容器が揃う動作は15→21件、最後の時刻と位置の1位は18→14問。

**抽出例の根拠**　動画 ／ 時刻・個体・動作　[ほかの根拠と比べる](basis.md)

**比較の単位**　別の25動画で注釈のある68問。最後の観測が時刻と位置の両方で一致するかを比べる。

**最初に開く資料**　[実験016 別の公開動画25本で最終目撃と所在案内を検証](../experiments/016/perception_valid/RESULTS.md) ／ [clips.tsv](../experiments/016/perception_valid/search/tables/clips.tsv)

68問のうち採用候補で変わった問いを追い、判定時刻、位置、別コマの裏付け、誤案内を確認。

**解釈の範囲**　最後に直接見えた位置、最も新しい検索候補、現在地を混同しない。

**[比較する行と列を確認](examples.md#last-seen)**　`python -X utf8 catalog/query.py --example last-seen`

**関連する分析**　[別の公開動画25本で最終目撃と所在案内を検証](series/016.md#action-valid) → [最後の目撃を裏付ける候補とペンの見落とし](series/016.md#last) → [同じ5語を一括または単語別に与える](series/016.md#five) → [映像内で商品が最後に見えたコマを探す](series/016.md#home-rank) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [コマの残し方で最後に見た時刻が変わるか](series/016.md#last-frame) → [動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery) → [同じ机で最後の候補時刻が合うと、物品の枠も合うか](series/reproduce.md#desk-i5) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1) ／ [所在を断定した案内に誤りはどれだけあるか](targets.md#error) ／ [最後に直接見えた時刻へ戻れるか](targets.md#last)

[箱の候補と応答の状態を2方式で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/requery/view.html) ／ [切り替え方と全コマの画像の取得](../reproduce/inventory/requery/README.md#同じコマに2つの候補を重ねる)

[実写6枚で2方式の検索候補と親の枠を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/tum-stages/view.html) ／ [比較表・検索例・注意点](../reproduce/inventory/tum-stages/README.md)

[14収録の先頭候補と時刻を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/view.html) ／ [全体集計](../reproduce/inventory/deadlines/README.md) ／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) ／ [先行の机2本と箱1本（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/view.html) ／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)

[14収録でコマ・時刻・親の推定を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/view.html) ／ [質問別の差と見方](../reproduce/inventory/k2-detection/SEARCH.md)

<a id="close"></a>

### 箱を閉じて運んだ後、物品の履歴を復元できるか

実写5収録・15問で直接目撃とその後の移動を分けて記録。

**抽出例の根拠**　動画 ／ 時刻・個体・動作　[ほかの根拠と比べる](basis.md)

**比較の単位**　収納5収録の時刻を指定した15問。物品が直接見えるコマを照合し、その後の運搬を区別する。

**最初に開く資料**　[追試・追加分析 5収録で直接目撃と後続の根拠を同時検索](../reproduce/inventory/storage-v1/README.md) ／ [scores.tsv](../reproduce/inventory/storage-v1/scores.tsv)

質問時刻までで観測を切り、最後に見えたコマと後続の出し入れを両方提示できるか、頭部と手首で比較。

**解釈の範囲**　未来情報を使う対照を除く。容器の移動から推定した所在には最後の直接証拠を添える。

**[比較する行と列を確認](examples.md#close)**　`python -X utf8 catalog/query.py --example close`

**関連する分析**　[5収録で直接目撃と後続の根拠を同時検索](series/reproduce.md#storage) → [物品を最後に見た時とその後の移動を両方引用できるか](series/016.md#timeline) → [質問時刻までの記録で閉じた容器の移動を追う](series/016.md#cutoff) → [頭部に手首の映像を足す効果と自然文の先行生成](series/016.md#wrist) → [後から増えた映像が過去の検索に及ぼす影響](series/016.md#history) → [外箱だけ見えるときに根拠が残る収納経路](series/016.md#oracle) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1) ／ [見えない中身や根拠の弱い所在を断定していないか](targets.md#unsupported) ／ [最後に直接見えた時刻へ戻れるか](targets.md#last)

<a id="action"></a>

### 収納、取り出し、入れたふりを区別できるか

開発25動画でGemma単体の取り出しは2/15件、入れるふりは0/9件。

**抽出例の根拠**　動画 ／ 時刻・個体・動作　[ほかの根拠と比べる](basis.md)

**比較の単位**　開発25動画の指定された動作。入れる、出す、ふりの各動作と、最後の出し入れを照合する。

**最初に開く資料**　[実験016 出し入れの判定に DINO 候補を添える](../experiments/016/perception_eval/individual/RESULTS.md) ／ [paired.jsonl](../experiments/016/perception_eval/individual/assessment/all/paired.jsonl)

動作の時刻、方向、物品と容器、最後の実際のイベントを照合し、候補を添える効果と比べる。

**解釈の範囲**　物と容器の枠が同時に存在しても収納動作の成立を意味しない。検出だけの別動画試験と区別。

**[比較する行と列を確認](examples.md#action)**　`python -X utf8 catalog/query.py --example action`

**関連する分析**　[出し入れの判定に DINO 候補を添える](series/016.md#action-d) → [実物の出し入れと、入れたふりを見分ける](series/016.md#action) → [公開動画50本の検出・収納動作・所在を検算](series/reproduce.md#perception) → [別の公開動画25本で最終目撃と所在案内を検証](series/016.md#action-valid)

**実用の目標**　[最後に直接見えた時刻へ戻れるか](targets.md#last)

<a id="box-choice"></a>

### 箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか

DINO単体、DINOからQwen、同じくGemmaの3方式は10問中同じ7問で語句に該当。DINO単体と比べてQwenで4問の根拠が古くなり、Gemmaは全7問で同じ時刻と枠。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ記録から作った索引の先頭候補。候補があるか、過去の根拠が付くか、親が分かるかを分ける。

**最初に開く資料**　[追試・追加分析 同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](../reproduce/inventory/box-history/README.md) ／ [selection.tsv](../reproduce/inventory/box-history/selection.tsv)

同じ60枚のI4を使い、R2-D、R3-Q、R3-Gの候補と親への経路を比べる。pairs の same_bbox_frame と earlier から画像を開く。

**解釈の範囲**　1収録の同じ10問。該当語のある候補が出ても、正しい個体、親、時刻かは未確認。R0は説明文の検索。

**[比較する行と列を確認](examples.md#box-choice)**　`python -X utf8 catalog/query.py --example box-choice`

**関連する分析**　[同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) → [箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders) → [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery)

**実用の目標**　[最後に直接見えた時刻へ戻れるか](targets.md#last)

<a id="box-yield"></a>

### 箱の60枚で、DINOの枠を渡すと関係を出力できる画像が増えるか

関係が残った画像はQwenで0枚から40枚、Gemmaで15枚から56枚。両方の直接生成が必要な4条件は60枚中55枚で再判定に進めなかった。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ箱の動画60枚。前段失敗・応答上限・形式不正・物体と関係の有無を順に比べる。

**最初に開く資料**　[追試・追加分析 箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](../reproduce/inventory/box-history/service/README.md) ／ [calls.tsv.gz](../reproduce/inventory/box-history/service/calls.tsv.gz)

R1の直接生成とR3の再判定を同じ画像で比べ、R4とR6は前段失敗と実際に応答した件数を分ける。

**解釈の範囲**　画像に関係が1本以上残ることを数えた。辺の正確さや正解の収納経路の回収を保証しない。

**[比較する行と列を確認](examples.md#box-yield)**　`python -X utf8 catalog/query.py --example box-yield`

**関連する分析**　[箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost)

<a id="box-extra"></a>

### 8枚から60枚に記録を増やすと、QwenやGemmaで何が新たに見つかるか

DINOからQwenではキーボードと引き出し、DINOからGemmaではキーボードの候補が増えた。DINOのしきい値0.20ではカップとボトルも増えた。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ映像の質問を同じ時刻で比較。新しい候補を得た件数と、両方に候補があって根拠の時刻だけ変わった件数を分ける。

**最初に開く資料**　[追試・追加分析 同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](../reproduce/inventory/box-history/README.md) ／ [selection.tsv](../reproduce/inventory/box-history/selection.tsv)

同じ検出結果から残すコマだけを変えて比較し、gained の質問と時刻だけが変わった質問を分ける。

**解釈の範囲**　追加した画像で追跡できる件数も変化する。候補の語句や、新しい時刻が実際の正解とは限らない。

**[比較する行と列を確認](examples.md#box-extra)**　`python -X utf8 catalog/query.py --example box-extra`

**関連する分析**　[同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history)

**実用の目標**　[最後に直接見えた時刻へ戻れるか](targets.md#last)

<a id="box-rank"></a>

### 語句と画像・文の順位を合わせると、最後の目撃を優先できるか

R3-Qで箱の先頭候補は語句検索の18秒から順位統合の9秒に移った。統合では10問に候補が出ても3問の先頭が該当語候補の外。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ認識条件・コマ・質問で候補の並べ方だけを変える。語句を含むかと、先頭候補の根拠時刻が移ったかを調べる。

**最初に開く資料**　[追試・追加分析 箱1本で索引の作り方と検索候補の順位を切り分ける](../reproduce/inventory/box-history/SEARCH.md) ／ [indexes.tsv](../reproduce/inventory/box-history/indexes.tsv)

orders の I4 で語句、E5、SigLIP、順位統合を比較し、候補の集合と先頭の時刻、同点の個数を見る。

**解釈の範囲**　語句との一致と実物の正誤は別々に判定する。物品の正解注釈は未作成。

**[比較する行と列を確認](examples.md#box-rank)**　`python -X utf8 catalog/query.py --example box-rank`

**関連する分析**　[箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders) → [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all)

**実用の目標**　[最後に直接見えた時刻へ戻れるか](targets.md#last)

<a id="box-parents"></a>

### 1枚の中で2つ以上の親が候補になったとき、どの結果を見るか

箱の動画では延べ136件の親候補の競合を未確定で保存。同じ関係で相手が異なる121件、同じ相手で関係が異なる2件、両方異なる13件。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ画像・同じ物体の親候補。異なる相手と関係の種類を分け、親を選ばなかった例を検査する。

**最初に開く資料**　[追試・追加分析 箱1本で索引の作り方と検索候補の順位を切り分ける](../reproduce/inventory/box-history/SEARCH.md) ／ [indexes.tsv](../reproduce/inventory/box-history/indexes.tsv)

K4の1枚単位の競合をフレーム番号と物体IDで特定し、K2の時刻間の関連付けと区別する。

**解釈の範囲**　同じ物品が複数の画像や方式に現れる。同じ物品の繰り返しや正しい親候補まで誤りと扱わない。

**[比較する行と列を確認](examples.md#box-parents)**　`python -X utf8 catalog/query.py --example box-parents`

**関連する分析**　[箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders) → [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) → [同一個体を追うときの DINO 閾値の影響](series/016.md#tracking)

<a id="box-same"></a>

### 同じ箱の同じ写真でも、認識をやり直すと結果が変わるか

同じ9枚の再実行で16条件の処理状態と出力144件が一致。実際に返答のあった70組では文もすべて一致した。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ9枚を別の試行で再び認識。同一画像の新しい推論の結果だけを比較し、前段で止まった行を区別する。

**最初に開く資料**　[追試・追加分析 同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](../reproduce/inventory/box-history/README.md) ／ [selection.tsv](../reproduce/inventory/box-history/selection.tsv)

原画のSHA-256で同じ9枚を確定し、前回と今回の試行IDが異なることを確認して本文・グラフを比較する。

**解釈の範囲**　前段失敗の38組はモデルに問い合わせていない。同じ目的の別の映像での再現性は未評価。

**[比較する行と列を確認](examples.md#box-same)**　`python -X utf8 catalog/query.py --example box-same`

**関連する分析**　[同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) → [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search)

<a id="box-60"></a>

### 同じ箱の動画で、末尾1枚、8枚、60枚と記録を増やすと何が見つかるか

DINOの候補は10問中1問、6問、7問。8枚から60枚で増えたのはキーボードで、ほかに本・椅子・モニターの根拠が新しくなった。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　質問時刻と検出を固定した同じ箱の同じ物品。コマを増やしたときに先頭の候補が出たか、時刻や名前が変わったかを調べる。

**最初に開く資料**　[追試・追加分析 箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](../reproduce/inventory/box-history/control/README.md) ／ [selection.tsv](../reproduce/inventory/box-history/control/selection.tsv)

同じ60枚の検出結果から残すコマだけを変える。先頭が現れた問いを見た後、両方に候補がある問いを時刻差と画像で確認。

**解釈の範囲**　1収録での出力。キーボードの候補があっても状態は不明。追跡も0件から190件に変わり、枚数だけの効果とは断定できない。

**[比較する行と列を確認](examples.md#box-60)**　`python -X utf8 catalog/query.py --example box-60`

**関連する分析**　[箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [箱の見落としと名称の読み替え、前後の映像](series/016.md#box) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [同一個体を追うときの DINO 閾値の影響](series/016.md#tracking) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay) → [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history)

[箱の動画の末尾1枚、8枚、60枚を比べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/control/view.html) ／ [質問別の時刻](../reproduce/inventory/box-history/control/README.md)

<a id="anchor-count"></a>

### 末尾の画像だけを使う場合と過去の8枚を残す場合の差は何か

箱の約19秒の映像でDINOの候補返却は末尾だけで10問中1問、8枚で6問。増えた5問は過去のフレームが根拠。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　箱の1収録で同じ10問。末尾だけと全8枚で候補が出るかを見る。追跡は成立していない。

**最初に開く資料**　[追試・追加分析 箱の約19秒で過去の画像を何枚使うと候補が変わるか](../reproduce/inventory/box-anchors/README.md) ／ [methods.tsv](../reproduce/inventory/box-anchors/methods.tsv)

only8 と first8 を比べ、by-question の seen_ms と cites で画像と時刻を追う。同一物品を時刻間で結んだかは methods の accepted で確認。

**解釈の範囲**　最短間隔1.8秒は対応の上限1.5秒を超え、追跡の採用は0件。過去の独立した観測の効果。質問の時刻は固定で現物正解なし。

**[比較する行と列を確認](examples.md#anchor-count)**　`python -X utf8 catalog/query.py --example anchor-count`

**関連する分析**　[箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [箱の見落としと名称の読み替え、前後の映像](series/016.md#box) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [同一個体を追うときの DINO 閾値の影響](series/016.md#tracking) → [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [物品を最後に見た時とその後の移動を両方引用できるか](series/016.md#timeline) → [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history)

[箱の動画の末尾1枚、8枚、60枚を比べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/control/view.html) ／ [質問別の時刻](../reproduce/inventory/box-history/control/README.md)

<a id="track"></a>

### カメラが動いた後も同じ個体として追跡できるか

実写24コマで印字の効果、合成24配置で視点だけの変化と物品の移動を分けて確認。

**抽出例の根拠**　動画 ／ 時刻・個体・動作　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ物品を含む2コマの組。両端を検出できた場合に同じ物品を結ぶか、別の個体を結ぶかを見る。

**最初に開く資料**　[実験016 カメラ移動と時間間隔をまたぐ追跡に印字を使う](../experiments/016/household_tracks/RESULTS.md) ／ [bands.csv](../experiments/016/household_tracks/reports/d-v1/evaluation/bands.csv)

同一IDの維持、誤接続、再出現時の候補順位を記録。外見、文字、親容器の追加を同じ組で比較。

**解釈の範囲**　往復一致だけで個体の同一性を保証しない。実写の正解可視範囲と合成の既知IDを分ける。

**[比較する行と列を確認](examples.md#track)**　`python -X utf8 catalog/query.py --example track`

**関連する分析**　[カメラ移動と時間間隔をまたぐ追跡に印字を使う](series/016.md#home-track) → [同一個体を追うときの DINO 閾値の影響](series/016.md#tracking) → [外見・印字・親容器を使う追跡と検索](series/016.md#context) → [移動後に同じ物を探し直す](series/016.md#reappear) → [同じフレーム列を順方向・逆方向にたどる](series/016.md#direction) → [撮り直しで変わったのは視点か物の配置か](series/016.md#revisit) → [最後に見た写真から収納先までたどる](series/016.md#continuity) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[14収録でコマ・時刻・親の推定を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/view.html) ／ [質問別の差と見方](../reproduce/inventory/k2-detection/SEARCH.md)

<a id="unbox"></a>

### 箱を開けている動画を横断し、どの包みだったか探せるか

3本1,353コマの9問で±1秒以内が上位10件に入ったのは日本語0問、英語3問。

**抽出例の根拠**　動画 ／ 時刻・個体・動作　[ほかの根拠と比べる](basis.md)

**比較の単位**　開封3動画の9問と参考コマ。時刻を知らせずに、正しい収録の参考時刻付近に届くかを見る。

**最初に開く資料**　[実験016 別の開封映像も含めて包装や前後の場面を探す](../experiments/016/nested_video/RESULTS.md) ／ [summary.tsv](../experiments/016/nested_video/results/summary.tsv)

30枚からの選択、動画全体の検索を分け、物品そのものと入れ物が手掛かりになる設問を比較。

**解釈の範囲**　見直す場面の検索と、全段の収納経路が正しいことは別。複数候補の同点も確認。

**[比較する行と列を確認](examples.md#unbox)**　`python -X utf8 catalog/query.py --example unbox`

**関連する分析**　[別の開封映像も含めて包装や前後の場面を探す](series/016.md#unbox) → [開封・包み・下段を日本語で探す](series/016.md#nested) → [同じ名称で同点の候補を並べ替える](series/016.md#ties) → [開封の30コマと保存した16条件で検索を検算](series/reproduce.md#unbox-archive)

<a id="requery"></a>

### 質問が来た時に再度画像を見る価値があるか

箱の再確認で全570枚を見た場合と索引周囲150枚を見た場合、両モデルとも最後の候補時刻は同じ。対象は1動画の1問。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ箱の映像と同じ照会。見直すコマ数と最後の候補時刻を比較する。実物の所在は未判定。

**最初に開く資料**　[追試・追加分析 動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](../reproduce/inventory/requery/README.md) ／ [summary.tsv](../reproduce/inventory/requery/box/summary.tsv)

箱では直接質問、DINO併用、索引周辺の再確認を比較。机では両モデルの最後の候補時刻が同じ13秒でも、そこでの2つの物品枠が重ならない点を確認。

**解釈の範囲**　有効なIDを返すことと正しい場所を示すことは別。未取得の回答を成功として扱わない。

**[比較する行と列を確認](examples.md#requery)**　`python -X utf8 catalog/query.py --example requery`

**関連する分析**　[動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery) → [同じ机で最後の候補時刻が合うと、物品の枠も合うか](series/reproduce.md#desk-i5) → [日本語の質問から I5 再確認用のコマへ](series/016.md#bridge) → [箱の見落としと名称の読み替え、前後の映像](series/016.md#box) → [同じ映像で名称・属性・親・時刻の索引を比較](series/016.md#indexes) → [実写の段階認識を日本語で検索する条件](series/016.md#stage-lookup) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all)

[箱の候補と応答の状態を2方式で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/requery/view.html) ／ [切り替え方と全コマの画像の取得](../reproduce/inventory/requery/README.md#同じコマに2つの候補を重ねる)

<a id="single-history"></a>

### 動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か

TUMの各収録で中央の1枚を使うと60問中15問、撮影履歴では43問に候補。28問で新たに現れた。EgoVizは80問中16問から56問。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ収録の終端に置いた質問。中央1枚と撮影履歴で、候補の有無と根拠の時刻を比べる。

**最初に開く資料**　[追試・追加分析 中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](../reproduce/inventory/k2-detection/SEARCH.md) ／ [sampling.tsv](../reproduce/inventory/k2-detection/tum/sampling.tsv)

中央1枚と履歴を開く。検出を標準に固定し、右だけに候補のある問いを見た後、両方の候補で時刻の差を調べる。EgoVizは別の80問で比較。

**解釈の範囲**　K2で選んだコマの中央。静止画用に撮影した写真とは異なる。収録ごとに同じ10種の問いを使い、正解は未判定。

**[比較する行と列を確認](examples.md#single-history)**　`python -X utf8 catalog/query.py --example single-history`

**関連する分析**　[中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

[箱の動画の末尾1枚、8枚、60枚を比べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/control/view.html) ／ [質問別の時刻](../reproduce/inventory/box-history/control/README.md)

[14収録でコマ・時刻・親の推定を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/view.html) ／ [質問別の差と見方](../reproduce/inventory/k2-detection/SEARCH.md)

<a id="add-frames"></a>

### 毎秒の記録に変化の大きい時点を加えると何秒新しくなるか

TUMで毎秒300枚からK2の1,185枚に増やすと候補のある問いは42問から43問へ。両方で返った42問のうち36問で先頭の観測時刻が新しくなる。EgoVizは44問から56問。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ動画の質問、検出条件、締切。どのコマを追加すると新しい候補や根拠に切り替わるかを見る。

**最初に開く資料**　[追試・追加分析 中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](../reproduce/inventory/k2-detection/SEARCH.md) ／ [sampling.tsv](../reproduce/inventory/k2-detection/tum/sampling.tsv)

比較画面で毎秒に変化周辺を追加し、両方に候補のある問を選ぶ。paired の delta_ms は右から左の時刻を引いた値。過去の画像を追加しただけか、先頭が変わったかを確認。

**解釈の範囲**　同じ収録の終端で比較。K1は末尾も含む。時間が新しくても物品や場所が正しい保証はない。K4では順序と対応付けの両方が変わる。

**[比較する行と列を確認](examples.md#add-frames)**　`python -X utf8 catalog/query.py --example add-frames`

**関連する分析**　[中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders) → [倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q)

**実用の目標**　[最後に直接見えた時刻へ戻れるか](targets.md#last)

[箱の動画の末尾1枚、8枚、60枚を比べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/box-history/control/view.html) ／ [質問別の時刻](../reproduce/inventory/box-history/control/README.md)

[14収録の先頭候補と時刻を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/view.html) ／ [全体集計](../reproduce/inventory/deadlines/README.md) ／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) ／ [先行の机2本と箱1本（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/view.html) ／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)

[14収録でコマ・時刻・親の推定を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/view.html) ／ [質問別の差と見方](../reproduce/inventory/k2-detection/SEARCH.md)

<a id="dino-floor"></a>

### DINOのしきい値を下げると探せる候補と確定件数はどう変わるか

TUMの最終時刻で検出のしきい値を0.30から0.20へ下げると、候補は60問中43問から51問に増える。規則上の確定はどちらも11問。EgoVizは候補56問から67問、確定17問から19問。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じコマと同じ語彙の検出。しきい値と上限による候補数と検索状態の変化を見る。

**最初に開く資料**　[追試・追加分析 中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](../reproduce/inventory/k2-detection/SEARCH.md) ／ [sampling.tsv](../reproduce/inventory/k2-detection/tum/sampling.tsv)

同じ画像のR2-DとR2-lowのI4を比較し、増えた問いと、元から候補のある問いの先頭の違いを調べる。上位12枠で打ち切る場合も同じ表で確認。

**解釈の範囲**　物品と時刻の正解台帳はない。候補があっても unknown は残る。同一画像の検出をしきい値別に繰り返した回数として数えない。

**[比較する行と列を確認](examples.md#dino-floor)**　`python -X utf8 catalog/query.py --example dino-floor`

**関連する分析**　[中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[14収録でコマ・時刻・親の推定を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/view.html) ／ [質問別の差と見方](../reproduce/inventory/k2-detection/SEARCH.md)

<a id="dino-parent"></a>

### 検出枠の位置だけで推定した親は何問の検索に現れるか

TUMの1,185枚で枠から1,221件の親を推定。60問のうち先頭に親が付いたのは4問。枠の出力量と検索結果での親の出現を区別。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じコマでの検出枠と推定した親。グラフで親を付けた数と、検索で親を示した数を分ける。

**最初に開く資料**　[追試・追加分析 動画14本の検出枠・しきい値・上限・親の効果を見る](../reproduce/inventory/k2-detection/README.md) ／ [methods.tsv](../reproduce/inventory/k2-detection/tum/methods.tsv)

R2-DとR2-geoで同じコマと枠を確認し、推定された箱の中に本当に入っていたかを画像で検討。収録別に with_parent と changed_path を区別。

**解釈の範囲**　中心点を内包する大きな収納枠を選ぶ幾何規則。実物の包含関係は未判定。名前の経路が同じでも親の根拠が変わり得る。

**[比較する行と列を確認](examples.md#dino-parent)**　`python -X utf8 catalog/query.py --example dino-parent`

**関連する分析**　[動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent)

[14収録でコマ・時刻・親の推定を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/view.html) ／ [質問別の差と見方](../reproduce/inventory/k2-detection/SEARCH.md)

<a id="cut-time"></a>

### 後から撮った映像が、それ以前の物探しに影響するか

14収録で、撮影終了後に選んだコマから後ろを切る場合と質問時点までで選び直す場合を比較。順位統合の先頭は延べ420問中112問で変わり、83問では新しく、29問では古くなった。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ動画の同じ質問時刻と検索条件。採用コマを選ぶ範囲だけを変え、先頭が新しいか古いかを見る。

**最初に開く資料**　[追試・追加分析 動画14本で質問時点までの記録と全期間で選んだ記録を比較](../reproduce/inventory/deadlines/README.md) ／ [pooled.tsv](../reproduce/inventory/deadlines/pooled.tsv)

同じ物品と時刻をそろえ、追加されたコマへの交代、除外されたコマからの交代、両方にあったコマ間の交代を分ける。

**解釈の範囲**　物品の所在や最終観測の正解は未確定。先行3本は14本の一部で、終端は両方式が同じ入力なので1回だけ数える。

**[比較する行と列を確認](examples.md#cut-time)**　`python -X utf8 catalog/query.py --example cut-time`

**関連する分析**　[動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders)

**実用の目標**　[最後に直接見えた時刻へ戻れるか](targets.md#last)

[14収録の先頭候補と時刻を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/view.html) ／ [全体集計](../reproduce/inventory/deadlines/README.md) ／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) ／ [先行の机2本と箱1本（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/view.html) ／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)

<a id="cut-shared"></a>

### 両方に残るコマ同士でも順位は変わるか

14収録の順位統合で、先頭が変わった112問中21問は、前後どちらの先頭も両方式に残るコマだった。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ締切の両方式に残る先頭候補のコマ。共通のコマ内で時刻や先頭の物品が入れ替わる例を読む。

**最初に開く資料**　[追試・追加分析 動画14本で質問時点までの記録と全期間で選んだ記録を比較](../reproduce/inventory/deadlines/README.md) ／ [pooled.tsv](../reproduce/inventory/deadlines/pooled.tsv)

元の候補ID、物品名、隣の観測、追跡の対応、親の経路、首位同点を比較する。

**解釈の範囲**　候補集合や時系列の前後関係が変わる。どの処理が原因かはこの差だけで特定できない。

**[比較する行と列を確認](examples.md#cut-shared)**　`python -X utf8 catalog/query.py --example cut-shared`

**関連する分析**　[動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify)

[14収録の先頭候補と時刻を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/view.html) ／ [全体集計](../reproduce/inventory/deadlines/README.md) ／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) ／ [先行の机2本と箱1本（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/view.html) ／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)

<a id="cut-ties"></a>

### 文と画像で先頭が替わるとき、首位の同点はどの程度あるか

E5で先頭が替わった81問のうち少なくとも一方で同点だったのは52問。SigLIPでは77問中3問。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ延べ420問と同じ候補集合。先頭の交代と、どちらかで首位が同点だった回数を分ける。

**最初に開く資料**　[追試・追加分析 動画14本で質問時点までの記録と全期間で選んだ記録を比較](../reproduce/inventory/deadlines/README.md) ／ [pooled.tsv](../reproduce/inventory/deadlines/pooled.tsv)

候補あり・なしを分け、両方に候補があるときだけ同点、先頭の同一性、時刻差を数える。

**解釈の範囲**　同点があることは先頭の変化が同点処理だけで起きたことを意味しない。時刻と所在の正誤は未確認。

**[比較する行と列を確認](examples.md#cut-ties)**　`python -X utf8 catalog/query.py --example cut-ties`

**関連する分析**　[動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify)

[14収録の先頭候補と時刻を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/view.html) ／ [全体集計](../reproduce/inventory/deadlines/README.md) ／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) ／ [先行の机2本と箱1本（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/view.html) ／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)

<a id="trial-q"></a>

### 合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか

Qwenのグラフは388区間のうち140区間で位置、116区間で位置と名前が一致。親の枠もそろうのは98区間だったが、関係が残ったのは0件。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　12コマ中1回以上、物品の枠と名前、親が合った区間。親子両方の枠があることと、関係が合うことを分ける。

**最初に開く資料**　[追試・追加分析 連写した合成図288枚でQwenが名前と所在を記録できるか](../reproduce/inventory/diagram-trials/Q/README.md) ／ [calls.tsv.gz](../reproduce/inventory/diagram-trials/Q/calls.tsv.gz)

R1-Qの全体と8場面で、正常なコマ、位置、名前、親の枠、関係を順に比べる。未処理の区間と見落としも別に調べる。

**解釈の範囲**　物品の単位は物品と撮影回の組。図には文字があり、同じ物を12コマ撮っている。実写の評価と足し合わせない。

**[比較する行と列を確認](examples.md#trial-q)**　`python -X utf8 catalog/query.py --example trial-q`

**関連する分析**　[連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-pair"></a>

### DINOとQwenは合成図で同じ物品を見つけているか

DINOを0.20にした場合、両方に位置が合う区間は56件、DINOだけ57件、Qwenだけ84件。両方式が処理できたコマだけに絞ると55、55、85件。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　正常に記録できたコマが同じ場合と全ての場合。どちらが単独で発見したか、同じ条件にそろえても差が出るかを調べる。

**最初に開く資料**　[追試・追加分析 連写した合成図288枚でQwenが名前と所在を記録できるか](../reproduce/inventory/diagram-trials/Q/README.md) ／ [calls.tsv.gz](../reproduce/inventory/diagram-trials/Q/calls.tsv.gz)

R2-lowとR1-Qで、全区間に対する比較と両方が処理できたコマでの比較を切り替える。差のある例で片方だけが拾った物を見る。

**解釈の範囲**　独立な2方式の比較。同じ区間の別々のコマで当たっても両方式の一致になる。両者を併用した場合の得点ではない。

**[比較する行と列を確認](examples.md#trial-pair)**　`python -X utf8 catalog/query.py --example trial-pair`

**関連する分析**　[連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-words"></a>

### 説明文に物品名が含まれることと、特定の場所を指せることはどの程度違うか

合成図でQwenが説明文を返したコマの延べ4,524件中4,181件に台本の物品名が含まれた。別にグラフを求めると位置と名前が一致したのは388区間中116区間。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　コマごとの物品名と台本を照合。説明文における言及と物体検出を別々に数える。

**最初に開く資料**　[追試・追加分析 連写した合成図288枚でQwenが名前と所在を記録できるか](../reproduce/inventory/diagram-trials/Q/README.md) ／ [calls.tsv.gz](../reproduce/inventory/diagram-trials/Q/calls.tsv.gz)

caption-names で物品名の言及、graphs で位置の対応、search で同じ語句に場所の証拠が付くかを分ける。

**解釈の範囲**　説明文の名称は正規化した部分一致。言及件数と位置を当てた区間数は別々の分母で、差し引けない。

**[比較する行と列を確認](examples.md#trial-words)**　`python -X utf8 catalog/query.py --example trial-words`

**関連する分析**　[連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-gate"></a>

### 検索で一致しなかったのは、必要なコマの処理失敗が原因か

Qwen単体の合成図では80問中13問が必要なコマの失敗で採点対象外。採点できた67問での厳密一致は0問、不明回答は60問。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　両方式とも採点できた質問とできなかった質問。採点できる証拠の不足と検索失敗を分ける。

**最初に開く資料**　[追試・追加分析 連写した合成図288枚でQwenが名前と所在を記録できるか](../reproduce/inventory/diagram-trials/Q/README.md) ／ [calls.tsv.gz](../reproduce/inventory/diagram-trials/Q/calls.tsv.gz)

R1-QとR2-Dの共通の質問をそろえ、どちらで必要なコマが失敗したかを調べる。各問の診断は questions の gate と diagnosis を参照する。

**解釈の範囲**　図で表現できない手掛かりや、収納先を完全に確認した証拠が必要な質問を含む。全問の不正解として一括集計しない。

**[比較する行と列を確認](examples.md#trial-gate)**　`python -X utf8 catalog/query.py --example trial-gate`

**関連する分析**　[連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-g"></a>

### 同じ288枚でGemmaとQwenのどちらがどの場面の物品を拾えたか

位置が合ったのは全388区間中Gemmaが246、Qwenが140区間。机でGemmaは48区間中40、Qwenは0。複数箱ではGemmaが9、Qwenが14区間。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　12コマ中で1枚でも物体を拾えた区間。同じ物品と撮影回に絞り、場面により差が逆転するか調べる。

**最初に開く資料**　[追試・追加分析 連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](../reproduce/inventory/diagram-trials/G/README.md) ／ [calls.tsv.gz](../reproduce/inventory/diagram-trials/G/calls.tsv.gz)

R1-GとR1-Qの位置と名前を場面ごとに読む。差のある例を調べるときは二つの方式で同じ物品と撮影回に固定する。

**解釈の範囲**　同じ台本の合成図。部屋や棚の種類、重なり方、物の個数による偏りがある。

**[比較する行と列を確認](examples.md#trial-g)**　`python -X utf8 catalog/query.py --example trial-g`

**関連する分析**　[連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-overlap"></a>

### Qwenが見つけた物をGemmaもすべて見つけたか

位置が合ったのは両方107区間、Qwenのみ33、Gemmaのみ139。位置と名前までそろうのは共通52、Qwenのみ64、Gemmaのみ122区間。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　物品と撮影回の一致と入れ替わり。同じ方式だけが拾い続けるか、方式ごとに拾える対象が違うかを見る。

**最初に開く資料**　[追試・追加分析 連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](../reproduce/inventory/diagram-trials/G/README.md) ／ [calls.tsv.gz](../reproduce/inventory/diagram-trials/G/calls.tsv.gz)

表の first をR1-Q、second をR1-Gに絞る。scope=joint では両方で使える同じコマに限り、片方にしかない物品がどれだけ残るかを比較する。

**解釈の範囲**　2つの検出集合を比較する。単純に併用すれば同じ個数を回収できるとは限らない。

**[比較する行と列を確認](examples.md#trial-overlap)**　`python -X utf8 catalog/query.py --example trial-overlap`

**関連する分析**　[連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-edges"></a>

### 3,308本の関係を出しても、なぜ正しい親子関係が残らなかったのか

Gemmaが出した3,308本のうち1,989本は両端とも台本の枠と対応せず、878本は片方だけ対応。相手が正しく関係の種類を誤ったのは1本。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同一コマで出力した関係1本。親を指せない原因を、枠の不足、相手、向き、関係の種類に分ける。

**最初に開く資料**　[追試・追加分析 連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](../reproduce/inventory/diagram-trials/G/README.md) ／ [calls.tsv.gz](../reproduce/inventory/diagram-trials/G/calls.tsv.gz)

先に出力した辺の両端を調べる。位置が両方とも合った組は、台本と相手が違う、向きが逆、種類が違う、正しいの順に追う。

**解釈の範囲**　出力した関係の本数。容器や場所同士も含み、物品の正解数とは異なる。

**[比較する行と列を確認](examples.md#trial-edges)**　`python -X utf8 catalog/query.py --example trial-edges`

**関連する分析**　[連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-parent"></a>

### 物品を見つけても、収納先の枠がなくて関係をつなげない例は多いか

Gemmaで物品の枠が合った延べ800件のうち798件で親の枠が対応しなかった。残る2件は机の消しゴムとUSBメモリで、どちらも関係が合わなかった。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　必要な物品と親の組を各コマで確認。物品の検出不足、親の検出不足、予測した関係の誤りを区別する。

**最初に開く資料**　[追試・追加分析 連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](../reproduce/inventory/diagram-trials/G/README.md) ／ [calls.tsv.gz](../reproduce/inventory/diagram-trials/G/calls.tsv.gz)

必要な親子関係から、物品が見えるコマで両方の枠がそろったかを追跡。机3回目、4枚目を表示して逆向きの関係も確かめる。

**解釈の範囲**　各コマで台本にある物品と親の組。同じ物でも繰り返し数える。多段経路が正しいかは別に確認する。

**[比較する行と列を確認](examples.md#trial-parent)**　`python -X utf8 catalog/query.py --example trial-parent`

**関連する分析**　[連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-dino-q"></a>

### QwenとGemmaの枠にDINOの枠を追加すると、Qwenは物品を多く見つけるか

位置一致は244から245、名前まで一致は178から147に変わった。倉庫ラックでは名前が26から0、多段収納は19から21。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　見える同じ物品と撮影回を1区間。同じ区間で名前と位置が一致したかを全コマと共通コマで比較する。

**最初に開く資料**　[追試・追加分析 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](../reproduce/inventory/diagram-trials/verifyQ/README.md) ／ [additional.tsv](../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)

aは両モデルの候補、bはさらにDINOを使用。全体と8場面で、名前と位置が合う区間の差を読む。共通コマだけでは149から147。

**解釈の範囲**　両方で有効なコマに絞ると難しい画像が抜ける。exclusiveは相手が失敗したコマでしか見つからなかった区間。

**[比較する行と列を確認](examples.md#trial-dino-q)**　`python -X utf8 catalog/query.py --example trial-dino-q`

**関連する分析**　[候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-choices-q"></a>

### DINOの枠は何枚で増え、Qwenは物品と親の枠を残せたか

185枚で636枠が増えた。物品と親に重なる異なる2枠は延べ337組から369組に増え、一対一で対応したのは255から196に減った。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じコマと物品の組。入力候補の増加と最終的な枠の対応、関係の正解を比較する。

**最初に開く資料**　[追試・追加分析 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](../reproduce/inventory/diagram-trials/verifyQ/README.md) ／ [additional.tsv](../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)

変更のあったコマと変化のないコマ、前段失敗を分ける。両モデルの共通の候補と順序を固定し、追加前後で出力に残った枠をたどる。

**解釈の範囲**　pairは重なる枠の有無、bothは一対一の対応、edgeは正しい向きと種類の親子関係。各コマで同じ物品を繰り返し数える。

**[比較する行と列を確認](examples.md#trial-choices-q)**　`python -X utf8 catalog/query.py --example trial-choices-q`

**関連する分析**　[候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-loss-q"></a>

### 再判定の前から物品の候補がなかったのか、Qwenが採用しなかったのか

DINOだけの候補では延べ4,656件中、候補が空で946件、枠が重ならず3,597件。物品に重なる枠があっても41件で採用されなかった。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　見える物品1点と1コマの組。最初の見落としを候補作成、生成、採否、割当、名前に分ける。

**最初に開く資料**　[追試・追加分析 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](../reproduce/inventory/diagram-trials/verifyQ/README.md) ／ [additional.tsv](../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)

候補の作り方4通りで、前段失敗から名前の一致まで、最初に当てはまった理由を確認する。

**解釈の範囲**　先に該当した理由を一つ数える。たとえば枠が重ならず、かつ生成にも失敗した場合は重なりなしに含む。

**[比較する行と列を確認](examples.md#trial-loss-q)**　`python -X utf8 catalog/query.py --example trial-loss-q`

**関連する分析**　[候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-r4-q"></a>

### Qwenの再判定で親子関係が正しくても物品名が違う例はあるか

多物体の箱の白いアダプターと仮置き皿で正しい向きの inside が1件あったが、物品側も仮置き皿と呼んだ。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ物品と撮影回。親子の枠と関係を区別し、正しい関係に対する物品名を確認する。

**最初に開く資料**　[追試・追加分析 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](../reproduce/inventory/diagram-trials/verifyQ/README.md) ／ [additional.tsv](../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)

多物体の箱の3回目、6枚目を表示する。台本と物品名、親、関係の向きを別々に見る。

**解釈の範囲**　edgeは両端の位置と関係が合う場合。検索に使う名前が正しいことは条件に入っていない。

**[比較する行と列を確認](examples.md#trial-r4-q)**　`python -X utf8 catalog/query.py --example trial-r4-q`

**関連する分析**　[候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-caps-q"></a>

### Qwenの出力が4,096トークンより短いのに打ち切られたのはなぜか

打ち切り21件のうち9件は入力と出力の合計が8,192トークンに達した。9件とも倉庫ラック。出力だけの上限に達したのは12件。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　実際に返答があった1回の生成。入力長と出力長から打ち切りの種類と時間を集計する。

**最初に開く資料**　[追試・追加分析 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](../reproduce/inventory/diagram-trials/verifyQ/README.md) ／ [additional.tsv](../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)

モデル応答862件を調べ、入力と生成を加算する。候補が空で呼ばなかった56件と前段失敗234件を除く。

**解釈の範囲**　1回の応答で上限に達したかを分類する。上限を増やせば正解するかはこの試験で分からない。

**[比較する行と列を確認](examples.md#trial-caps-q)**　`python -X utf8 catalog/query.py --example trial-caps-q`

**関連する分析**　[候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="view-top"></a>

### 3Dの棚、箱、部屋、机などで、最初の候補に目当ての物品が来る方式はどれか

120問中、元の文とI4ではGemma単体14問、DINOの候補上限12で12問、標準DINOで11問。Qwen単体は0問、DINOとQwenの併用で8問。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ物品の質問と質問時点。全14方式の候補、対象、時刻、経路の一致を段階ごとに確認する。

**最初に開く資料**　[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [assessments.jsonl.gz](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)

元の質問文と時刻を使う索引にそろえる。上位3件に広げたときの変化、時点の一致、経路の一致も読む。

**解釈の範囲**　item_1 は物品と種類の一致。正しい収納先の案内は exact_1 で区別する。検索の表現や索引を変えた結果は独立の設問に加えない。

**[比較する行と列を確認](examples.md#view-top)**　`python -X utf8 catalog/query.py --example view-top`

**関連する分析**　[3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [合成3Dの8場面24配置で物品・収納履歴を評価](series/016.md#synthetic) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1) ／ [3候補を確認すれば正解に着けるか](targets.md#hit3)

<a id="view-detect"></a>

### DINOの設定や再判定で見つかる物品が増えると、検索の1位も増えるか

DINOのしきい値を0.30から0.20に下げると位置が合う延べ件数は761から1,193へ増えたが、物品検索の1位正解は11から7に減った。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　物品とコマの組。検出の位置一致と、別分母の検索順位を比較する。

**最初に開く資料**　[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [assessments.jsonl.gz](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)

8場面で画素が見える物品を同じコマごとに比べ、別表の同じ120問と突き合わせる。役割を item にそろえる。

**解釈の範囲**　同じ物品が複数の視点や時点に写る。枠が合う位置の件数を、独立した物品の検出率や質問への正答数としては扱わない。

**[比較する行と列を確認](examples.md#view-detect)**　`python -X utf8 catalog/query.py --example view-detect`

**関連する分析**　[3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [3Dの可視領域で各検出器の候補消失を追う](series/016.md#render-d) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

<a id="view-blocked"></a>

### 3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか

R6は144枚中125枚が前段で止まり、各方式19枚だけ再判定できた。R3は144枚すべてに応答があり、Gemmaはそのうち59枚が形式不正。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ入力画像と再判定方式。呼び出しの可否と結果の有効性を区別する。

**最初に開く資料**　[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [assessments.jsonl.gz](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)

方式ごとの入力元を読み、呼び出し前の失敗、空の候補、空の返答、形式不正、出力の打ち切りを分ける。

**解釈の範囲**　候補がそろった画像だけの成績は処理しやすい場面に偏る。費用は全段階の時間と分けて見る。

**[比較する行と列を確認](examples.md#view-blocked)**　`python -X utf8 catalog/query.py --example view-blocked`

**関連する分析**　[3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall) ／ [どれだけの質問に回答できたか](targets.md#coverage)

<a id="view-path"></a>

### 物品が1位で見つかるのに、部屋から収納先までの完全な経路が出ないのはなぜか

120問中117問で上位の全階層が見えるコマがあった。一方、対象の種類と経路上の全枠が正しく対応した質問は全14方式で0問。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ質問と同時に写った対象と祖先。検索前の物体検出と経路の対応、順位による損失を分ける。

**最初に開く資料**　[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [assessments.jsonl.gz](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)

対象が見えるコマから始め、処理成功、枠、種類、上位のマスク、上位の枠、関係の順に条件を増やす。同じコマで全部を満たすかを見る。

**解釈の範囲**　対象から部屋までの枠を必要とする厳しい定義。直近の収納先が分かるか、目当ての物だけが見つかるかは別に測る。

**[比較する行と列を確認](examples.md#view-path)**　`python -X utf8 catalog/query.py --example view-path`

**関連する分析**　[3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [3Dの可視領域で各検出器の候補消失を追う](series/016.md#render-d) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1) ／ [3候補を確認すれば正解に着けるか](targets.md#hit3)

<a id="view-parent"></a>

### 最上位の部屋を除き、机や箱などの直接の収納先だけなら分かるか

1位が時点も合い、直近の親と関係まで正しかったのは一部のQwen再判定で各1問。全部が同じ机の携帯電話で、部屋までの完全一致は0問。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　1位で返した候補の物品と経路。直近の収納関係、部屋を除く経路、完全な経路の一致を比べる。

**最初に開く資料**　[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [assessments.jsonl.gz](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)

机の配置1の最後の目撃を開き、直接の親への関係と、その上の親の競合を区別する。first と available を別に見る。

**解釈の範囲**　部屋を省く診断は当初の採点後の追加分析。直近だけ正しくても多段収納の検索が正しいとは言えない。

**[比較する行と列を確認](examples.md#view-parent)**　`python -X utf8 catalog/query.py --example view-parent`

**関連する分析**　[3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent)

**実用の目標**　[箱や棚の直下の物品を列挙できるか](targets.md#direct) ／ [内箱や袋をたどって中身を漏れなく列挙できるか](targets.md#recursive)

<a id="view-last"></a>

### 最後に直接見えた時点と、それより前の正しい物品の画像を区別できるか

Gemma単体では1位で物品を当てた14問のうち、時点の条件まで満たしたのは13問。部屋の配置3で0.7秒の同じ小箱を選び、正しい60.7秒とずれた。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　最後に見えた時点を求める質問と候補画像。同じ物を見つけても時刻が合わない例を識別する。

**最初に開く資料**　[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [assessments.jsonl.gz](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)

比較画面で部屋の配置3の質問07を開き、候補の画像と台本で最後に見える画像を切り替える。質問ごとの根拠も残る。

**解釈の範囲**　表示した集計は物品の120問。そのうち最終目撃24問だけで最後に画素が見える時点との一致を求める。

**[比較する行と列を確認](examples.md#view-last)**　`python -X utf8 catalog/query.py --example view-last`

**関連する分析**　[3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

**実用の目標**　[最後に直接見えた時刻へ戻れるか](targets.md#last)

<a id="view-contents"></a>

### 3Dの質問で箱の中身を過不足なく返せたか。入れ子と直下を分けて調べたい

直下と入れ子を合わせた48問で、どの方式でも中身をすべて一致させた質問は0問。移動24問でも両端の経路が合ったものは0問。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ収納先の質問と時点。収納先と中身の全件がそろったかを判定する。

**最初に開く資料**　[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [assessments.jsonl.gz](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)

同じ索引で質問に対する候補の有無、一覧の完全一致を比べる。個別の質問表で direct と recursive を分けて追う。

**解釈の範囲**　1件の見落としでも一覧は不一致。空の出力を空箱の証明に使わない。部分的に合った中身や個数は別分析。

**[比較する行と列を確認](examples.md#view-contents)**　`python -X utf8 catalog/query.py --example view-contents`

**関連する分析**　[3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [合成3Dの8場面24配置で物品・収納履歴を評価](series/016.md#synthetic) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search)

**実用の目標**　[箱や棚の直下の物品を列挙できるか](targets.md#direct) ／ [内箱や袋をたどって中身を漏れなく列挙できるか](targets.md#recursive)

<a id="camera-angle"></a>

### 倉庫のコンテナを別方向から撮り足すと、同じ物品を何件見つけられるか

最後の時点の105件で、DINO標準の位置一致は29件から101件、低しきい値は31件から103件になった。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ倉庫、時点、物品。元の画像と全画像での一致数を比較する。

**最初に開く資料**　[追試・追加分析 倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](../reproduce/inventory/render-v1/refine/views/README.md) ／ [calls.tsv](../reproduce/inventory/render-v1/refine/views/calls.tsv)

倉庫のT2で元の2視点と追加6視点の合計を比較する。物品と時点を固定し、位置と種類をそれぞれ照合する。

**解釈の範囲**　同じ配置内の比較。撮影回数と角度が一緒に変わるため、角度だけの効果や実写での効果は断定できない。

**[比較する行と列を確認](examples.md#camera-angle)**　`python -X utf8 catalog/query.py --example camera-angle`

**関連する分析**　[倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [合成3Dの8場面24配置で物品・収納履歴を評価](series/016.md#synthetic)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

<a id="camera-nested"></a>

### 多段収納では別の角度から撮ると、物品が見えても種類は分からないままか

最初の時点で21件中19件が元から見え、追加で全件が見えた。DINO標準で位置は15件から17件に増え、種類を要求すると0件。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　多段収納の同じ物品と時点。元のコマと追加コマの画素、位置、種類の変化を分ける。

**最初に開く資料**　[追試・追加分析 倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](../reproduce/inventory/render-v1/refine/views/README.md) ／ [calls.tsv](../reproduce/inventory/render-v1/refine/views/calls.tsv)

多段収納のT0で元の2視点と追加3視点を合算。位置を見つけた物品と種類も合った物品を分ける。

**解釈の範囲**　容器内の物品だけを確認する。容器との関係や、正解の収納経路が得られたかは別に見る。

**[比較する行と列を確認](examples.md#camera-nested)**　`python -X utf8 catalog/query.py --example camera-nested`

**関連する分析**　[倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) → [合成3Dの8場面24配置で物品・収納履歴を評価](series/016.md#synthetic)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

<a id="camera-blocked"></a>

### 別の角度から撮影したのに、再判定がほとんど動かなかった条件はあるか

追加54枚中、R4-G と R6 の4方式では各53枚が前段失敗で再判定に至らなかった。再判定8方式で実際の呼び出しは合計156件。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　追加した同じコマと再判定条件。実際の呼び出しと実行前に止まった件数を比較する。

**最初に開く資料**　[追試・追加分析 倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](../reproduce/inventory/render-v1/refine/views/README.md) ／ [calls.tsv](../reproduce/inventory/render-v1/refine/views/calls.tsv)

blocked と calls を分け、呼び出したものだけで打ち切りや無効な出力、空の応答の件数を確認する。

**解釈の範囲**　再判定前の入力の違いがある。失敗込みで処理全体を評価した結果から再判定器単体の優劣は決められない。

**[比較する行と列を確認](examples.md#camera-blocked)**　`python -X utf8 catalog/query.py --example camera-blocked`

**関連する分析**　[倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

**実用の目標**　[どれだけの質問に回答できたか](targets.md#coverage)

<a id="trial-matrix"></a>

### 連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか

位置が合う区間はR4-Gの250、名前まで合うのはR6-noD-Qの178が最多。正しい収納先と関係はR4-Qの1区間だけで、物品名は誤り。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ物品と撮影回の組。発見、識別、収納先の特定に向く方式が同じかを比較する。

**最初に開く資料**　[追試・追加分析 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md) ／ [additional.tsv](../reproduce/inventory/diagram-trials/verifyG/additional.tsv)

DINO単独・幾何規則・しきい値変更・候補数制限と、Qwen・Gemma直接生成、再判定8方式を同じ388区間で比較する。

**解釈の範囲**　名前も一致と親子関係が正しいは別の判定。可視だった開発用の合成図の話で、独立した388物品ではない。

**[比較する行と列を確認](examples.md#trial-matrix)**　`python -X utf8 catalog/query.py --example trial-matrix`

**関連する分析**　[合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-same"></a>

### 同じ候補、同じ指示文を送ったとき、QwenとGemmaは同じ枠を採用するか

DINO候補を両方が正常に処理した235コマで、783枠中359枠は共に採用、3枠はQwenのみ、417枠はGemmaのみ、4枠はどちらも不採用。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　両モデルに共通する同じ候補IDとコマ。候補の採否と名前・関係の一致を比べる。

**最初に開く資料**　[追試・追加分析 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md) ／ [additional.tsv](../reproduce/inventory/diagram-trials/verifyG/additional.tsv)

モデル名以外の要求内容が同じ3条件で、同じ枠のID、出力ラベルと親子の向きが一致した件数を比べる。

**解釈の範囲**　joint は両モデルの返答が有効なコマ。両方の採用や辺の一致は台本に対する正解を意味しない。R4では候補自体が違う。

**[比較する行と列を確認](examples.md#trial-same)**　`python -X utf8 catalog/query.py --example trial-same`

**関連する分析**　[合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-dino-g"></a>

### Gemmaで再判定する場合、両モデルの候補にDINOを追加する効果は場面で変わるか

全388区間で名前の一致は136から124に減った。両方で処理できたコマでは128と124で、多物体の箱の8区間が差を広げていた。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ物品と撮影回を1区間。DINOの追加前後で名前が合う区間の差を全体と共通コマで比較する。

**最初に開く資料**　[追試・追加分析 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md) ／ [additional.tsv](../reproduce/inventory/diagram-trials/verifyG/additional.tsv)

追加前a、追加後b。名前も一致した区間を全コマと共通コマで比較する。位置だけで見ると全コマでは10区間減少、共通コマでは4区間増加。

**解釈の範囲**　各区間には同じ品を撮った複数のコマがある。前段失敗で採点できないコマを無視すると差の向きが変わる場合がある。

**[比較する行と列を確認](examples.md#trial-dino-g)**　`python -X utf8 catalog/query.py --example trial-dino-g`

**関連する分析**　[合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-conflict"></a>

### 正しい収納先への辺があるのに、どの箱に入っているかを決められないことがあるか

白いアダプターを同時に22か所に入っているとした例がある。R6-withD-Gは両端がそろった延べ167組で、親と関係が一意に正しい物品は0件。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　親が必要な物品とコマ。正しい辺の存在と、正しい相手・向き・種類が一意に定まることを区別する。

**最初に開く資料**　[追試・追加分析 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md) ／ [additional.tsv](../reproduce/inventory/diagram-trials/verifyG/additional.tsv)

多物体の箱3回目、11枚目の親子関係を見る。必要な物品側から競合を数え、出力側の正しい辺2本のうち、容器間の1本を区別する。

**解釈の範囲**　同じ物品の複数の親に正解が含まれても、正しい収納先を一つに決めた扱いはできない。

**[比較する行と列を確認](examples.md#trial-conflict)**　`python -X utf8 catalog/query.py --example trial-conflict`

**関連する分析**　[合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="trial-search-g"></a>

### Gemmaで選び直したグラフで、後から所在や中身を検索できたか

Gemmaの再判定4方式で採点できたのは80問中51〜70問。いずれも厳密一致は0問で、方式ごとに採点できた質問が異なる。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ質問時点と日本語の質問。正解、不明、必要なコマに結果がない場合を分ける。

**最初に開く資料**　[追試・追加分析 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md) ／ [additional.tsv](../reproduce/inventory/diagram-trials/verifyG/additional.tsv)

検索用のグラフ14方式について採点可能数と不明数を読み、search-pairs で共通質問を確認。スクリプトから作った2つの対照も分けて見る。

**解釈の範囲**　回答の可否は質問時点までの処理状況に依存。説明文2方式には位置の採点がない。合成図には文字や別名がない質問もある。

**[比較する行と列を確認](examples.md#trial-search-g)**　`python -X utf8 catalog/query.py --example trial-search-g`

**関連する分析**　[合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1) ／ [箱や棚の直下の物品を列挙できるか](targets.md#direct) ／ [内箱や袋をたどって中身を漏れなく列挙できるか](targets.md#recursive) ／ [どれだけの質問に回答できたか](targets.md#coverage)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

<a id="series-recall"></a>

### 連続撮影で一度でも物品を拾えた割合はどう変わるか

合成図288枚で物品の位置が合ったのは、しきい値0.30で29/388区間、0.20で113/388区間。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　見える物品と区間の388組。1コマ以上で位置が合った区間数を比べる。

**最初に開く資料**　[追試・追加分析 合成図288枚で物品を見つけるしきい値と保存枚数](../reproduce/inventory/diagram-series/README.md) ／ [methods.tsv](../reproduce/inventory/diagram-series/methods.tsv)

同じ物品と撮影区間で両方が拾う、片方だけが拾う、両方が逃す場合を数える。場面別に開き、名前まで合うかは別に確認。

**解釈の範囲**　同じ194物品が2回ずつ見える合成図。枠の一致だけで品種や経路まで合うとはいえない。

**[比較する行と列を確認](examples.md#series-recall)**　`python -X utf8 catalog/query.py --example series-recall`

**関連する分析**　[合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [終了した処理と画像ごとの未出力を分ける](series/reproduce.md#checkpoints) → [台本画像の不足時刻と情報を補う対照](series/016.md#script) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

<a id="series-label"></a>

### 位置は合うのに消しゴムやケーブルを名前で探せないのはなぜか

0.20で位置が合う延べ785件のうち768件は document で、位置が合う113区間のうち108区間はその名前だけだった。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　しきい値0.20の同一コマの物品と枠。検出語と台本上の名前の偏りを確認する。

**最初に開く資料**　[追試・追加分析 合成図288枚で物品を見つけるしきい値と保存枚数](../reproduce/inventory/diagram-series/README.md) ／ [methods.tsv](../reproduce/inventory/diagram-series/methods.tsv)

labels で名前の集中を見てから label-pairs で台本の表示名を確認。同じ種類の別個体と、全く違う物品に同じ語が付く例を分ける。

**解釈の範囲**　粗い item 分類、品種、個別の表示名は別。英語の出力と日本語の台本を含む。

**[比較する行と列を確認](examples.md#series-label)**　`python -X utf8 catalog/query.py --example series-label`

**関連する分析**　[合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

<a id="series-mask"></a>

### 何枚かだけ保存しても一瞬写る物や通常の物を拾えるか

しきい値0.20では各区間の900ミリ秒の24枚で61区間、K0の72枚で94区間、全288枚で113区間の位置が合う。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ388区間と短く現れる24枚のタグ。保存後の位置一致とタグの露出を比較する。

**最初に開く資料**　[追試・追加分析 合成図288枚で物品を見つけるしきい値と保存枚数](../reproduce/inventory/diagram-series/README.md) ／ [methods.tsv](../reproduce/inventory/diagram-series/methods.tsv)

items_selected と items_detected、tags_selected と tags_detected を対にしてコマ選択と検出器の見落としを分ける。

**解釈の範囲**　同じ1枚ごとの出力に保存対象を重ねた診断。再追跡は含まず、K2とK4は同じコマ。

**[比較する行と列を確認](examples.md#series-mask)**　`python -X utf8 catalog/query.py --example series-mask`

**関連する分析**　[合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [コマの残し方で最後に見た時刻が変わるか](series/016.md#last-frame)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

<a id="series-parent"></a>

### 物品と収納先の両方を検出しても関係を誤る原因は何か

しきい値0.20で親子の位置が合った3区間8コマでは親が容器と判定されず、正解を使って容器扱いにすると6コマで関係まで合う。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ物品と直接の親の両端があるコマ。親の種類だけを直し、必要な関係を出せるか確かめる。

**最初に開く資料**　[追試・追加分析 物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](../reproduce/inventory/diagram-series/LINKS.md) ／ [geometry.tsv](../reproduce/inventory/diagram-series/geometry.tsv)

親の検出名と種類、必要な関係、元の規則の選択、種類を補った選択を比較。本棚は on を出せるか確認。

**解釈の範囲**　親を補う診断には正解を利用。0.20の規則も追加計算なので通常の成績から除く。

**[比較する行と列を確認](examples.md#series-parent)**　`python -X utf8 catalog/query.py --example series-parent`

**関連する分析**　[物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

<a id="series-prune"></a>

### 関係を調べる組を減らすと、必要な親子まで消えるか

0.20で7,982組を4,783組に絞ると、両端がある正解134件のうち124件が残る。近い3件だけでは99件。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　0.20の全288枚で正解となる親子延べ5,760件。両端が拾えた関係の取り逃しを測る。

**最初に開く資料**　[追試・追加分析 物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](../reproduce/inventory/diagram-series/LINKS.md) ／ [geometry.tsv](../reproduce/inventory/diagram-series/geometry.tsv)

model/R2-low で両端のある数を分母にする。pairs-counts と同じ sample と group で結ぶ。

**解釈の範囲**　どちらかが相手を選ぶと両方向を調べられる仮定。残った候補数は正解した関係数とは異なる。

**[比較する行と列を確認](examples.md#series-prune)**　`python -X utf8 catalog/query.py --example series-prune`

**関連する分析**　[物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [親・左右・近傍だけに関係判定を絞れるか](series/016.md#prune)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

<a id="series-query"></a>

### 収納の一覧が空のとき、本当に空か調査が不足かを区別できるか

検出4条件は80問すべて不明。台本の見える情報を与えると一覧の構成員は合うが、完全に調べた証拠が欠ける。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　各場面10問、8場面で80問。所在、直下、全階層、遮蔽、不在を区別する。

**最初に開く資料**　[追試・追加分析 台本の所在・中身80問で名前や履歴を補った場合の検索](../reproduce/inventory/diagram-series/SEARCH.md) ／ [search.tsv](../reproduce/inventory/diagram-series/search.tsv)

contents と recursive で構成員、完全性、件数の平均絶対誤差を分ける。questions の q09 と q10 で不明と不在を比較。

**解釈の範囲**　script は台本を与えた対照。不明でリストの返却がない場合も件数の計算では0になる。

**[比較する行と列を確認](examples.md#series-query)**　`python -X utf8 catalog/query.py --example series-query`

**関連する分析**　[台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [台本画像の不足時刻と情報を補う対照](series/016.md#script) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials)

**実用の目標**　[箱や棚の直下の物品を列挙できるか](targets.md#direct) ／ [内箱や袋をたどって中身を漏れなく列挙できるか](targets.md#recursive) ／ [どれだけの質問に回答できたか](targets.md#coverage) ／ [見えない中身や根拠の弱い所在を断定していないか](targets.md#unsupported) ／ [中身の個数をいくつ間違えるか](targets.md#mae)

[12枚ずつ比較して質問時刻に戻る（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-trials/view.html) ／ [使う表と方式の範囲](../reproduce/inventory/diagram-trials/README.md)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

<a id="series-route"></a>

### 正しい名前を補うだけで、どこにいつあったかまで探せるか

0.20で正解IDと表示名と種別を補うと、所在48問のうち19問で先頭の物品、12問で時点が合い、経路が合うのは0問。

**抽出例の根拠**　動画 ／ 合成の台本　[ほかの根拠と比べる](basis.md)

**比較の単位**　所在48問に対する検出4条件と3段階の補足。物品ID、時点、経路、根拠の一致をそれぞれ比べる。

**最初に開く資料**　[追試・追加分析 台本の所在・中身80問で名前や履歴を補った場合の検索](../reproduce/inventory/diagram-series/SEARCH.md) ／ [search.tsv](../reproduce/inventory/diagram-series/search.tsv)

oracle_id から oracle_name、oracle_relation と進め、locations で同じ質問の先頭候補と時刻、経路を結ぶ。

**解釈の範囲**　検出済みの枠だけに台本を補う。古い候補も返るため、必要時点に対象枠がある数と候補数は増減が一致しない。

**[比較する行と列を確認](examples.md#series-route)**　`python -X utf8 catalog/query.py --example series-route`

**関連する分析**　[台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [台本画像の不足時刻と情報を補う対照](series/016.md#script)

**実用の目標**　[最初の案内だけで所在と時刻が分かるか](targets.md#top1) ／ [3候補を確認すれば正解に着けるか](targets.md#hit3) ／ [最後に直接見えた時刻へ戻れるか](targets.md#last)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

<a id="sampling"></a>

### どのコマを保存し、どの順に検索するか

実写14収録の6選択法と、同じ候補を4方式で並べる K2 の結果を分けて使う。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ撮影区間と質問。コマ数、追跡ID、親、検索候補を各選び方で比較する。

**最初に開く資料**　[実験016 実写14収録のコマ選択と DINO・Qwen・Gemma](../experiments/016/frame_mix/README.md) ／ [totals.tsv](../experiments/016/frame_inputs/reports/totals.tsv)

候補生成を固定して索引の効果を比較し、次にコマ選択を変える。締切以前の最終時刻と重複、計算量を記録。

**解釈の範囲**　全選択法が全録画で採点済みとは限らない。計画表、先頭コマ、最後まで処理した記録を区別。

**[比較する行と列を確認](examples.md#sampling)**　`python -X utf8 catalog/query.py --example sampling`

**関連する分析**　[実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) → [同じ映像で名称・属性・親・時刻の索引を比較](series/016.md#indexes) → [コマの残し方で最後に見た時刻が変わるか](series/016.md#last-frame) → [実写の段階認識を日本語で検索する条件](series/016.md#stage-lookup) → [グリッドサーチの組み合わせ数と実処理数](series/reproduce.md#workload) → [終了した処理と画像ごとの未出力を分ける](series/reproduce.md#checkpoints) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search)

**実用の目標**　[映像から見える物品を拾えるか](targets.md#recall)

[14収録でコマ・時刻・親の推定を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/view.html) ／ [質問別の差と見方](../reproduce/inventory/k2-detection/SEARCH.md)

[合成288枚で1物品の36枚を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/diagram-series/view.html) ／ [位置と名前](../reproduce/inventory/diagram-series/README.md) ／ [親と関係](../reproduce/inventory/diagram-series/LINKS.md) ／ [検索](../reproduce/inventory/diagram-series/SEARCH.md)

[6選択法と収録別のコマの重複](sampling.md)

## 比較の信頼性

<a id="grid"></a>

### 何を総当たりしていて、独立の試行はいくつか

C02は2モデル×初回分割2通り×再分割3段階×各6方式で72条件。6枚で432件のグラフ処理。

**抽出例の根拠**　静止画 ／ 計画と来歴　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ6枚に適用する登録条件。どの因子の組を試す設計かを見る。実行と完了は別表で確認。

**最初に開く資料**　[追試・追加分析 グリッドサーチの組み合わせ数と実処理数](../reproduce/inventory/WORKLOAD.md) ／ [budget-20261226-1302.json](../reproduce/inventory/budget-20261226-1302.json)

同一入力を固定した要因差を抽出。静止画は固定36方式と追加、動画は共通コマを使う論理条件と実処理を別計上。

**解釈の範囲**　同一配置の条件反復は独立例を増やさない。試行回数、写真枚数、配置数を併記する。

**[比較する行と列を確認](examples.md#grid)**　`python -X utf8 catalog/query.py --example grid`

**関連する分析**　[グリッドサーチの組み合わせ数と実処理数](series/reproduce.md#workload) → [入れ子収納の全72条件をどう比較するか](series/016.md#grid) → [入れ子収納で中身から直接の親箱まで残ったか](series/reproduce.md#direct) → [検出と関係判定を入れ替えた二要因の効果](series/015.md#factor) → [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies)

[集計後の変化と、時間を使った工程を確認する](journals.md)

<a id="generalize"></a>

### 別の写真でも再現する効果はどれか

015独立60枚、016収納用品の別60枚、WISDOM別20配置、別25動画を使い分ける。

**抽出例の根拠**　静止画 ／ 指定した関係　[ほかの根拠と比べる](basis.md)

**比較の単位**　開発40枚と別の60枚で同じ条件対。条件間の差を画像群ごとに求め、符号と不確かさを比べる。

**最初に開く資料**　[実験015 独立60枚で DINO の候補置換と追加を検証](../experiments/015/replication/INDEPENDENT.md) ／ [contrasts.tsv](../experiments/015/replication/reports/test/contrasts.tsv)

事前に固定した主要比較の増減と区間から読み、開発群だけに出た差、重複、作者共通、事後診断を確認。

**解釈の範囲**　データの選択、目的、正解の由来が異なる。現物を確認した独立収納試験は別途必要。

**[比較する行と列を確認](examples.md#generalize)**　`python -X utf8 catalog/query.py --example generalize`

**関連する分析**　[独立60枚で DINO の候補置換と追加を検証](series/015.md#test) → [画像群と独立試験の事前登録](series/015.md#dataset) → [評価画像の出典と既存画像の類似](series/015.md#overlap-source) → [別の実写60枚でも検出方法の順位が保たれるか](series/016.md#replica) → [収納写真の重複と同じ作者を除いた感度分析](series/016.md#duplicate) → [WISDOM の別20配置で直接個数と検出を照合](series/016.md#count-repeat) → [別の公開動画25本で最終目撃と所在案内を検証](series/016.md#action-valid) → [実際の収納場所と現物を照合する記録票](series/016.md#capture) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)

<a id="still-requests"></a>

### 静止画38枚のどこでモデルを呼び、どこは以前の結果を使ったか

VLMの456件のうち232件は以前の記録。追加した224件のうち139件でモデルに要求し、85件は前段の失敗。

**抽出例の根拠**　静止画 ／ 処理時間　[ほかの根拠と比べる](basis.md)

**比較の単位**　直接生成、再判定と既存記録の再利用。モデルが呼ばれた要求と失敗で呼ばなかった処理を分ける。

**最初に開く資料**　[追試・追加分析 静止画38枚で再利用した判定と追加で実行した要求の区別](../reproduce/inventory/public-stills/refine/service/README.md) ／ [calls.tsv.gz](../reproduce/inventory/public-stills/refine/service/calls.tsv.gz)

cohorts の全体を見てから、以前の記録と追加分を分ける。overlap から同じ試行の二重計上を避ける。

**解釈の範囲**　処理件数はモデルを実際に呼んだ回数と異なる。起動時間は同じサーバーを重ねて足さない。

**[比較する行と列を確認](examples.md#still-requests)**　`python -X utf8 catalog/query.py --example still-requests`

**関連する分析**　[静止画38枚で再利用した判定と追加で実行した要求の区別](series/reproduce.md#still-cost) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost)

[同じ写真で単体と併用の候補の採否・競合を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/public-stills/refine/view.html) ／ [入力・検索例・原画を重ねる方法](../reproduce/inventory/public-stills/refine/README.md)

<a id="reply-time"></a>

### モデル起動のほかに、上限まで続く生成に何秒かかったか

17実行の2,705応答で、上限到達323件に使った時間は19,559.90秒、全応答時間の51.4%。受付を待ったのは66起動で384.69秒。

**抽出例の根拠**　横断 ／ 処理時間　[ほかの根拠と比べる](basis.md)

**比較の単位**　視覚言語モデルの応答がある17実行。上限到達、形式不正、起動待ちの実測時間を切り分ける。

**最初に開く資料**　[追試・追加分析 実験016の17実行で応答の生成と上限到達に使った時間](../reproduce/inventory/response-time/README.md) ／ [total.tsv](../reproduce/inventory/response-time/total.tsv)

total で起動を重複なく集計し、methods と conditions で方式、素材を分ける。応答のない前段失敗や候補なしは別に扱う。

**解釈の範囲**　起動とは違う時間区間。GPU稼働率や全実験の壁時計時間、実際に節約できる秒数としては使わない。

**[比較する行と列を確認](examples.md#reply-time)**　`python -X utf8 catalog/query.py --example reply-time`

**関連する分析**　[実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost) → [保存した認識要求から検索まで復元する](series/reproduce.md#recognition) → [静止画38枚で再利用した判定と追加で実行した要求の区別](series/reproduce.md#still-cost) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="reply-mode"></a>

### 説明文とグラフでどちらの処理に時間がかかるか

同じ424枚で、Qwenの説明文とグラフの両方で上限到達が応答時間の約9割。Gemmaのグラフでは形式不正も約2,953秒。

**抽出例の根拠**　横断 ／ 処理時間　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ方式と要求形式で実行した応答。生成上限への到達と形式不正を、それぞれ時間と件数で比較する。

**最初に開く資料**　[追試・追加分析 実験016の17実行で応答の生成と上限到達に使った時間](../reproduce/inventory/response-time/README.md) ／ [total.tsv](../reproduce/inventory/response-time/total.tsv)

R0の説明文、R1の直接生成と、再判定や指示変更の要求を分ける。画像別では paired を見る。

**解釈の範囲**　後段は入力候補と前段の成否が異なる。方式の時間を足すと共通の処理を重複して数える場合がある。

**[比較する行と列を確認](examples.md#reply-mode)**　`python -X utf8 catalog/query.py --example reply-mode`

**関連する分析**　[実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) → [QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost) → [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) → [静止画38枚で再利用した判定と追加で実行した要求の区別](series/reproduce.md#still-cost) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits)

[同じ画像のグラフを左右で比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/response-time/view.html) ／ [画像と方式](../reproduce/inventory/response-time/GRAPHS.md) ／ [応答と時間](../reproduce/inventory/response-time/README.md) ／ [上限到達](../reproduce/inventory/response-time/PREFIX.md)

<a id="server-load"></a>

### QwenとGemmaのモデル起動待ちは、長い実験のどれくらいを占めるか

箱の8枚の処理までのGPU設定268起動で待ち時間の割合は0.1552%。1分未満の53回では13.0862%、1時間以上の35回では0.0274%。

**抽出例の根拠**　横断 ／ 処理時間　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じデバイス設定と稼働時間の区分。モデルの起動、設定確認を含む起動待ちが稼働時間の何割かを比べる。

**最初に開く資料**　[追試・追加分析 QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](../reproduce/inventory/server-times/README.md) ／ [duration.tsv](../reproduce/inventory/server-times/duration.tsv)

起動から受付開始までの秒数を合計し、起動から停止までの秒数の和で割る。短時間の動作確認と長い推論を分ける。

**解釈の範囲**　立ち上げと設定確認も含む。最初の起動前やサーバー間の時間、DINOや検索用エンコーダーは別に調べる。

**[比較する行と列を確認](examples.md#server-load)**　`python -X utf8 catalog/query.py --example server-load`

**関連する分析**　[QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost) → [方式ごとに個別起動した時間と再現性](series/015.md#time) → [形式は正しいのに空のグラフが返る頻度](series/reproduce.md#health) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost)

[最新のモデル起動時間、GPU標本と観測できない区間](servers.md) ／ [各起動の時刻・元データ](servers.tsv)

<a id="gpu-use"></a>

### GPUは推論中にどれくらい使われ、どこに観測の空白があるか

GPU設定268起動のうち207回で受付開始後の176,962標本があり、平均87.174%。0%は518標本、記録のない61起動は集計から除外。

**抽出例の根拠**　横断 ／ 処理時間　[ほかの根拠と比べる](basis.md)

**比較の単位**　起動ごとの受付開始から停止まで。GPU使用率の点ごとの平均と、同じ実行に観測がない起動を区別する。

**最初に開く資料**　[追試・追加分析 QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](../reproduce/inventory/server-times/README.md) ／ [duration.tsv](../reproduce/inventory/server-times/duration.tsv)

QwenとGemmaで総起動数、観測できた起動数、サンプルの数、平均、0%の回数を並べる。公開した集計と元の時刻を照合。

**解釈の範囲**　約5秒ごとのGPU全体の観測。0%を秒数に換算できず、別の処理が使った分も含み得る。モデルの速度比較には使えない。

**[比較する行と列を確認](examples.md#gpu-use)**　`python -X utf8 catalog/query.py --example gpu-use`

**関連する分析**　[QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [方式ごとに個別起動した時間と再現性](series/015.md#time) → [入れ子収納の全72条件をどう比較するか](series/016.md#grid) → [形式は正しいのに空のグラフが返る頻度](series/reproduce.md#health) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost)

[最新のモデル起動時間、GPU標本と観測できない区間](servers.md) ／ [各起動の時刻・元データ](servers.tsv)

<a id="handover"></a>

### QwenとGemmaを交代するとき、次の起動までどれくらい間が空くか

同じ登録で交代した98区間の中央値は0.061秒で73区間が5秒未満。全267区間のうち85区間でGPU標本があり、検出工程も記録された。

**抽出例の根拠**　横断 ／ 処理時間　[ほかの根拠と比べる](basis.md)

**比較の単位**　GPU設定で隣接するサーバーの停止と次の起動。モデルの読み込みにかかった秒数を除いて、切り替え前の間隔を調べる。

**最初に開く資料**　[追試・追加分析 QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](../reproduce/inventory/server-times/README.md) ／ [duration.tsv](../reproduce/inventory/server-times/duration.tsv)

前の停止から次の起動までの時間を、同じ登録でのモデル交代、別の登録への移行などに分けて確認する。

**解釈の範囲**　次のモデルの受付開始までの秒数は別。間に検出や前処理があるので、すべてをGPUの遊休時間と見なせない。

**[比較する行と列を確認](examples.md#handover)**　`python -X utf8 catalog/query.py --example handover`

**関連する分析**　[QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost) → [方式ごとに個別起動した時間と再現性](series/015.md#time) → [固定36条件の動作確認、開発8枚・40枚と分離監査](series/015.md#batches) → [グリッドサーチの組み合わせ数と実処理数](series/reproduce.md#workload) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost)

[最新のモデル起動時間、GPU標本と観測できない区間](servers.md) ／ [各起動の時刻・元データ](servers.tsv)

<a id="detector-load"></a>

### 長い動画のDINO処理はモデルの読み直しで遅くなっているか

TUM 1,185枚のジョブは36分7秒。読み込みは1回で1.72秒。GPU使用率は約5秒ごとに417標本、平均60.9%で0%が18標本。

**抽出例の根拠**　動画 ／ 処理時間　[ほかの根拠と比べる](basis.md)

**比較の単位**　検出の4試行と時刻付きの記録。起動、推論、後処理の時間を分けて読み、GPUの標本を照合する。

**最初に開く資料**　[追試・追加分析 検出11,385回を再構成し、読み込みと実行時間を切り分ける](../reproduce/K2.md) ／ [timing.tsv](../reproduce/inventory/k2-detection/timing.tsv)

timing の job_s、stage_s、load_s、first_call_s を比較し、telemetry と detections の時刻を突き合わせる。検出5回で各フレームの出力を共有。

**解釈の範囲**　初回の呼び出しは読み込みを含む。5秒ごとのGPU使用率は連続計測でもプロセス単位の占有率でもない。別のPCへの速度の外挿はできない。

**[比較する行と列を確認](examples.md#detector-load)**　`python -X utf8 catalog/query.py --example detector-load`

**関連する分析**　[検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [グリッドサーチの組み合わせ数と実処理数](series/reproduce.md#workload) → [QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost)

[14収録でコマ・時刻・親の推定を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/k2-detection/view.html) ／ [質問別の差と見方](../reproduce/inventory/k2-detection/SEARCH.md)

[最新のモデル起動時間、GPU標本と観測できない区間](servers.md) ／ [各起動の時刻・元データ](servers.tsv)

<a id="encoder-load"></a>

### 各時刻でのCPUの検索計算は重みの読み込みに時間を使ったか

14収録・98試行でCPUの符号化要求時間の合計に占めるE5とSigLIPの読み込みは約1.87%。

**抽出例の根拠**　動画 ／ 処理時間　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ条件での画像数とバッチごとの要求時間。検出済みのコマを検索用に符号化する際の読み込みの割合を求める。

**最初に開く資料**　[追試・追加分析 98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](../reproduce/DEADLINE_ALL.md) ／ [cost.tsv](../reproduce/inventory/deadlines/cost.tsv)

タスクの要求秒数に読み込みは含まれる。読み込み秒数の和を全要求秒数の和で割る。

**解釈の範囲**　他の処理が並行した開発機での計測。動画の復号やDINOの検出を含めた全工程の比率とは区別。

**[比較する行と列を確認](examples.md#encoder-load)**　`python -X utf8 catalog/query.py --example encoder-load`

**関連する分析**　[98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [方式ごとに個別起動した時間と再現性](series/015.md#time) → [QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost)

[14収録の先頭候補と時刻を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/view.html) ／ [全体集計](../reproduce/inventory/deadlines/README.md) ／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) ／ [先行の机2本と箱1本（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/view.html) ／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)

[最新のモデル起動時間、GPU標本と観測できない区間](servers.md) ／ [各起動の時刻・元データ](servers.tsv)

<a id="encoder-cache"></a>

### 同じ画像や文の計算をどれだけ繰り返しているか

同じ収録内で入力と設定をそろえると、画像の延べ51,680件中37,222件は以前に符号化した切り出しと同一。

**抽出例の根拠**　動画 ／ 計画と来歴　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ収録・符号化器・入力とバッチ全体。重複件数と、同じ入力を再計算したときの数値差を数える。

**最初に開く資料**　[追試・追加分析 98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](../reproduce/DEADLINE_ALL.md) ／ [cost.tsv](../reproduce/inventory/deadlines/cost.tsv)

入力数から初出数を引き、同じバッチと並びが変わったバッチに分け、数値差の有無を比べる。

**解釈の範囲**　異なる収録間では共有しない。反復の割合をそのまま短縮できる時間の割合にはできない。

**[比較する行と列を確認](examples.md#encoder-cache)**　`python -X utf8 catalog/query.py --example encoder-cache`

**関連する分析**　[98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost)

[14収録の先頭候補と時刻を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/view.html) ／ [全体集計](../reproduce/inventory/deadlines/README.md) ／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) ／ [先行の机2本と箱1本（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/view.html) ／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)

<a id="encoder-order"></a>

### 同じ入力のベクトルを最初の値に置き換えると、順位や先頭が変わるか

同じ候補を並べた延べ15,680列で順位が変わったのは26列、先頭が変わったのは0列。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ登録と候補集合の得点・順位。同じ入力の反復を置き換えたときの点数と順位の差を分ける。

**最初に開く資料**　[追試・追加分析 98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](../reproduce/DEADLINE_ALL.md) ／ [cost.tsv](../reproduce/inventory/deadlines/cost.tsv)

文字一致を対照にし、E5、SigLIP、順位統合で得点の違い、並びの違い、先頭の違いを分ける。

**解釈の範囲**　記録後の置換。実際にバッチを組み替えた場合の数値、実行速度、検索の正解率には直接換算できない。

**[比較する行と列を確認](examples.md#encoder-order)**　`python -X utf8 catalog/query.py --example encoder-order`

**関連する分析**　[98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all)

[14収録の先頭候補と時刻を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/view.html) ／ [全体集計](../reproduce/inventory/deadlines/README.md) ／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) ／ [先行の机2本と箱1本（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/view.html) ／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)

<a id="encoder-top3"></a>

### 計算したベクトルを再利用すると上位3件の並びまで変わるか

文、画像、統合の11,760列はすべて3件以上あり、上位3件の順序は変わらなかった。最も上の変化は画像で4位、統合で13位。

**抽出例の根拠**　動画 ／ 出力の挙動　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ質問・候補集合の上位3件。順位が動いた最初の位置と3位までへの影響を測る。

**最初に開く資料**　[追試・追加分析 98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](../reproduce/DEADLINE_ALL.md) ／ [cost.tsv](../reproduce/inventory/deadlines/cost.tsv)

候補0件と1〜2件を区別して、3件以上ある列で何位から順序が替わったかを確認する。

**解釈の範囲**　比較の対象は同じ候補の並び。最初の3候補が正しいことも、別のバッチ構成で同じ結果になることも保証しない。

**[比較する行と列を確認](examples.md#encoder-top3)**　`python -X utf8 catalog/query.py --example encoder-top3`

**関連する分析**　[98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify)

**実用の目標**　[3候補を確認すれば正解に着けるか](targets.md#hit3)

[14収録の先頭候補と時刻を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/view.html) ／ [全体集計](../reproduce/inventory/deadlines/README.md) ／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) ／ [先行の机2本と箱1本（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/view.html) ／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)

<a id="encoder-repeat"></a>

### 保存済みの検索順位をCPUで最初から符号化し直して再現できるか

箱の4.741秒時点の2条件で、132ベクトルと320列の全順序が一致した。

**抽出例の根拠**　動画 ／ 計画と来歴　[ほかの根拠と比べる](basis.md)

**比較の単位**　同じ登録と別々の符号化実行。新しい計算を行い、ベクトル、全順位、先頭がどこまで一致したかを見る。

**最初に開く資料**　[追試・追加分析 動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](../reproduce/DEADLINES.md) ／ [repeat.tsv](../reproduce/inventory/deadlines/repeat.tsv)

最初に画像と依頼を照合してから、元の実行と異なる試行IDでE5とSigLIPを動かし、数値と順位の差を確認する。

**解釈の範囲**　2試行での照合で、DINOの再推論や他環境での一致を保証しない。性能評価の標本に加えない。

**[比較する行と列を確認](examples.md#encoder-repeat)**　`python -X utf8 catalog/query.py --example encoder-repeat`

**関連する分析**　[動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [取得する ZIP と最小構成を選ぶ](series/reproduce.md#archive) → [98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit)

[14収録の先頭候補と時刻を比較する（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/view.html) ／ [全体集計](../reproduce/inventory/deadlines/README.md) ／ [初出のベクトルを使う場合の順位](../reproduce/DEADLINE_ALL.md) ／ [先行の机2本と箱1本（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/f549e1e5eb74e004cea8559a1f2e4c5aec4556a8/reproduce/inventory/deadlines/first/view.html) ／ [先頭が交代した場合の内訳](../reproduce/inventory/deadlines/first/README.md)

<a id="cost"></a>

### 同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか

015の独立計時は5方式中4方式が有効。016には日用品の時刻台帳と要求ごとの費用がある。

**抽出例の根拠**　静止画 ／ 処理時間　[ほかの根拠と比べる](basis.md)

**比較の単位**　比較可能な同じ推論手順と入力。再実行で同じ出力が得られた条件に絞って計時値を比べる。

**最初に開く資料**　[実験015 方式ごとに個別起動した時間と再現性](../experiments/015/timing/test.md) ／ [test.json](../experiments/015/timing/test.json)

モデル起動、推論、再試行、重複、保存量を分け、同じ画像・採点規則での1枚当たり費用と照合。

**解釈の範囲**　処理時間の見積もりには未測定のジョブもある。実測と予定、コールド起動と常駐実行を区別。

**[比較する行と列を確認](examples.md#cost)**　`python -X utf8 catalog/query.py --example cost`

**関連する分析**　[方式ごとに個別起動した時間と再現性](series/015.md#time) → [日用品24枚で時間と保存量を監査](series/016.md#cost) → [形式は正しいのに空のグラフが返る頻度](series/reproduce.md#health) → [重複した要求の再計算時間と回答の違い](series/016.md#repeat-cost) → [実行枠と再利用する切り出しの容量](series/016.md#capacity) → [グリッドサーチの組み合わせ数と実処理数](series/reproduce.md#workload) → [入れ子収納で中身から直接の親箱まで残ったか](series/reproduce.md#direct) → [動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery) → [同じ机で最後の候補時刻が合うと、物品の枠も合うか](series/reproduce.md#desk-i5) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) → [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost) → [98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit) → [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) → [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix)

[最新のモデル起動時間、GPU標本と観測できない区間](servers.md) ／ [各起動の時刻・元データ](servers.tsv)

[集計後の変化と、時間を使った工程を確認する](journals.md)

<a id="gaps"></a>

### まだ結論を出せない部分と、残りの試験はどれか

進捗を起点に015と016の条件台帳、未審査、独立の現物台帳、時刻不足の試行を点検。

**抽出例の根拠**　横断 ／ 計画と来歴　[ほかの根拠と比べる](basis.md)

**比較の単位**　計画にある要件ごとの証拠。実行済み、結果の未審査、独立した現物台帳の不足を区別する。

**最初に開く資料**　[全体 完了した範囲と速報](../experiments/PROGRESS.md) ／ [development-01.txt](../experiments/development-01.txt)

条件の時点と入力範囲を確かめてから後続資料と突合。欠測、未選定、未審査、正解なし、採点不能を分ける。

**解釈の範囲**　固定時点の状態を現在値として使わない。実際の24か所×3回の収録と未見の質問は公開素材の補助試験だけでは埋まらない。

**[比較する行と列を確認](examples.md#gaps)**　`python -X utf8 catalog/query.py --example gaps`

**関連する分析**　[完了した範囲と速報](series/experiments.md#status) → [調べ終えた問いと残る検証](series/experiments.md#roadmap) → [要求ごとの対象画像と実測状況](series/015.md#registry) → [016の要求、場面、条件と未完の対応](series/016.md#coverage) → [最初のファイル・条件・配布一覧の固定版](series/reproduce.md#snapshot) → [台本画像の不足時刻と情報を補う対照](series/016.md#script) → [実際の収納場所と現物を照合する記録票](series/016.md#capture) → [014・015の人手審査の方法と負担](series/015.md#review) → [正解枠・候補順・回答上限・時刻引用の原記録](series/reproduce.md#aux-raw) → [終了した処理と画像ごとの未出力を分ける](series/reproduce.md#checkpoints) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit)

[集計後の変化と、時間を使った工程を確認する](journals.md)

<a id="history"></a>

### 最初から現在まで問いと評価方法はどう変わったか

001の予備試験、002の失敗調査、003〜014の同じ実写40枚、015の独立試験、016の所在探索の順にたどる。

**抽出例の根拠**　横断 ／ 計画と来歴　[ほかの根拠と比べる](basis.md)

**比較の単位**　実験番号ごとの代表結果。同じ入力を引き継いだ条件と、新しく検証した対象をたどる。

**最初に開く資料**　[実験001 Qwen 2B・4B、RelTR、PGSG、DINO の出発点](../experiments/001/RESULTS.md) ／ [model-sources.json](../experiments/001/results/model-sources.json)

画像群と採点規則を固定できる行だけを比較。初期の実行失敗、形式の扱いの変更、共通の予測を特定。

**解釈の範囲**　全実験を通じた一つの正答率やモデル総合順位を作らない。

**[比較する行と列を確認](examples.md#history)**　`python -X utf8 catalog/query.py --example history`

**関連する分析**　[Qwen 2B・4B、RelTR、PGSG、DINO の出発点](series/001.md#pilot) → [有効な出力を形式判定で落としていないか](series/002.md#failure) → [実写40枚で物体と有向関係を照合する基準](series/003.md#base) → [Qwen と Gemma で記述・抽出・直接判定を分担](series/014.md#pipelines) → [静止画36条件と追加試験の読み方](series/015.md#overview) → [連続撮影から物品・時刻・収納先を探す](series/016.md#search) → [完了した範囲と速報](series/experiments.md#status) → [正解枠・候補順・回答上限・時刻引用の原記録](series/reproduce.md#aux-raw) → [終了した処理と画像ごとの未出力を分ける](series/reproduce.md#checkpoints) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit)

<a id="replay"></a>

### GitHubからどの範囲を追試できるか

集計だけならGitの表から、保存応答の照合はZIPから、再推論はCPUの1枚または個別手順から始める。

**抽出例の根拠**　横断 ／ 計画と来歴　[ほかの根拠と比べる](basis.md)

**比較の単位**　公表した版と照合用ハッシュ。表の再集計、保存出力からの再構成、新しい推論を区別する。

**最初に開く資料**　[追試・追加分析 取得する ZIP と最小構成を選ぶ](../reproduce/ARCHIVES.md) ／ [assets.json](../reproduce/assets.json)

手順ごとに入力、公開データの分量と照合値、必要なモデル、再採点と再生成の区別を確認。

**解釈の範囲**　モデルの重み、利用条件付きの元映像、進行中の生ログまで一括でGitに含まれるわけではない。

**[比較する行と列を確認](examples.md#replay)**　`python -X utf8 catalog/query.py --example replay`

**関連する分析**　[取得する ZIP と最小構成を選ぶ](series/reproduce.md#archive) → [CPU 1枚で固定36方式を動かす](series/reproduce.md#cpu) → [24枚の DINO 検出を CPU と GPU で照合](series/reproduce.md#cpu-dino) → [保存した認識要求から検索まで復元する](series/reproduce.md#recognition) → [公開動画50本の検出・収納動作・所在を検算](series/reproduce.md#perception) → [最後に見た原画を公開データで照合する](series/reproduce.md#lookup) → [方式名を隠して候補と辺を目視する](series/reproduce.md#blind) → [公開時点ごとの収録内容・出典・制約](series/reproduce.md#releases) → [収納・所在確認の公開写真と収録元](series/016.md#public) → [開封の30コマと保存した16条件で検索を検算](series/reproduce.md#unbox-archive) → [入れ子と室内で列挙・確認・関係の処理を再現する](series/reproduce.md#stage-check) → [正解枠・候補順・回答上限・時刻引用の原記録](series/reproduce.md#aux-raw) → [終了した処理と画像ごとの未出力を分ける](series/reproduce.md#checkpoints) → [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost) → [98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit)

<a id="reuse"></a>

### 同じ写真や切り出しを別の実験で何度使っているか

011と012の記述は各342行で、同じ225種類の切り出しに対応。003と015の開発40枚も共通。

**抽出例の根拠**　横断 ／ 計画と来歴　[ほかの根拠と比べる](basis.md)

**比較の単位**　入力の集合と同じファイル・画素。共有した画像の範囲を特定し、繰り返し使った素材を除いて比べる。

**最初に開く資料**　[実験011 個数だけ指定して切り出し画像を自由記述](../experiments/011/RESULTS.md) ／ [analysis.json](../experiments/011/analysis.json)

画像群の交差表から両方の群を選び、明細のファイル、切り出し、復号RGBを別々に照合。検出条件やプロンプトの比較は同じ画像で対応を取る。

**解釈の範囲**　共通するハッシュが0でも、別角度や再圧縮した写真、同じ物体の別時点を含み得る。独立性の確認には撮影元やシーンも必要。

**[比較する行と列を確認](examples.md#reuse)**　`python -X utf8 catalog/query.py --example reuse`

**関連する分析**　[個数だけ指定して切り出し画像を自由記述](series/011.md#with-count) → [同じ切り出しを物体数の指定なしで記述](series/012.md#no-count) → [実写40枚で物体と有向関係を照合する基準](series/003.md#base) → [どの画像で検出・関係が改善または悪化したか](series/015.md#dev) → [評価画像の出典と既存画像の類似](series/015.md#overlap-source) → [収納写真の重複と同じ作者を除いた感度分析](series/016.md#duplicate) → [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery) → [正解枠・候補順・回答上限・時刻引用の原記録](series/reproduce.md#aux-raw) → [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) → [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay) → [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) → [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) → [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) → [QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost) → [98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit)

[画像群の交差表と元画像の明細](cohorts.md)
