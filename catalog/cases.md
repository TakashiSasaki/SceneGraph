# 収納の静止画で実際に尋ねた36問

[総目次](README.md) ｜ [設問の定義](../experiments/016/still_storage/evaluation/queries.jsonl) ｜ [画像の出典](../experiments/016/still_storage/panel/catalog.jsonl) ｜ [採点規則](../experiments/016/still_storage/metric.py)

実写16枚と合成8枚。所在24問、指定した収納先の一覧10問、中身の特定を控える2問があります。設問ごとに基本14方式、検出4方式、転用12方式の記録を並べました。検出4方式は基本14方式と予測・判定が同一です。**実質26条件×36問＝936件**。同じ画像・同じ設問の反復を独立標本数に使わないでください。

一覧の「指定した収納先」は参照欄の `anchor` です。所在は `found` が対象を先頭に選べたか、`first` が最初の関係の一致、`full` が指定経路の一致を表します。実写には部分的な仮参照が含まれます。グラフ側の失敗と検索時の失敗は別の列です。

24枚中22枚は[同じ画像での方式比較](../reproduce/inventory/response-time/GRAPHS.md)にも登場します。SHA-256で照合しました。同じ画像でも要求や実行が異なる場合があります。p04、p05は対応がありません。

[再掲を除いた936行](unique-answers.tsv) ｜ [掲載順の全1,080行](answers.tsv) ｜ [元の写真を開くための準備](../reproduce/cases/location/README.md) ｜ [画像を指定しない場合](../experiments/016/still_storage/search/across/README.md)

## 棚

[比較手順](questions.md#shelf) ｜ 写真の分類 `shelf` ｜ [3Dの6方式](../reproduce/inventory/render-v1/questions.tsv.gz)・[14方式](../reproduce/inventory/render-v1/refine/questions.tsv.gz) では `shelf`

|質問ID・判定明細|資料|種類|質問|参照情報|同じ画像の実行|
|---|---|---|---|---|---|
|[p01-where](answers.tsv#L2-L31)|実写|所在|紫のラベルの瓶はどこにありますか？|`label → mid`|[public-v1](../reproduce/inventory/response-time/photos.tsv#L145)|
|[p02-where](answers.tsv#L32-L61)|実写|所在|赤い蓋の容器はどこにありますか？|`red → lower`|[public-v1](../reproduce/inventory/response-time/photos.tsv#L135)|
|[p03-where](answers.tsv#L62-L91)|合成|所在|P7ボトルはどこにありますか？|`focus → level0 → rack → room`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L184)|
|[p03-list](answers.tsv#L92-L121)|合成|一覧|指定した収納先のすぐ内側または上に、何が何個見えますか？|`level0`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L184)|

## 多数の物が入った箱

[比較手順](questions.md#crowded) ｜ 写真の分類 `crowded` ｜ [3Dの6方式](../reproduce/inventory/render-v1/questions.tsv.gz)・[14方式](../reproduce/inventory/render-v1/refine/questions.tsv.gz) では `box`

|質問ID・判定明細|資料|種類|質問|参照情報|同じ画像の実行|
|---|---|---|---|---|---|
|[p04-where](answers.tsv#L122-L151)|実写|所在|黄緑色の果物状の物はどこにありますか？|`i11 → bin`|—|
|[p04-list](answers.tsv#L152-L181)|実写|一覧|指定した収納先のすぐ内側または上に、何が何個見えますか？|`bin`|—|
|[p05-where](answers.tsv#L182-L211)|実写|所在|左上の缶はどこにありますか？|`a1576 → bin`|—|
|[p05-list](answers.tsv#L212-L241)|実写|一覧|指定した収納先のすぐ内側または上に、何が何個見えますか？|`bin`|—|
|[p06-where](answers.tsv#L242-L271)|合成|所在|P7ボトルはどこにありますか？|`focus → tray → desk → room`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L202)|
|[p06-list](answers.tsv#L272-L301)|合成|一覧|指定した収納先のすぐ内側または上に、何が何個見えますか？|`tray`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L202)|

## 部屋

[比較手順](questions.md#room) ｜ 写真の分類 `room` ｜ [3Dの6方式](../reproduce/inventory/render-v1/questions.tsv.gz)・[14方式](../reproduce/inventory/render-v1/refine/questions.tsv.gz) では `room`

|質問ID・判定明細|資料|種類|質問|参照情報|同じ画像の実行|
|---|---|---|---|---|---|
|[p07-where](answers.tsv#L302-L331)|実写|所在|白い花瓶はどこにありますか？|`vase → table`|[public-v1](../reproduce/inventory/response-time/photos.tsv#L138)|
|[p08-where](answers.tsv#L332-L361)|実写|所在|ホワイトボードはどこにありますか？|`board → room`|[public-v1](../reproduce/inventory/response-time/photos.tsv#L146)|
|[p09-where](answers.tsv#L362-L391)|合成|所在|P7小箱はどこにありますか？|`focus → desk → room`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L220)|
|[p09-list](answers.tsv#L392-L421)|合成|一覧|指定した収納先のすぐ内側または上に、何が何個見えますか？|`desk`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L220)|

## 机

[比較手順](questions.md#desk) ｜ 写真の分類 `desk` ｜ [3Dの6方式](../reproduce/inventory/render-v1/questions.tsv.gz)・[14方式](../reproduce/inventory/render-v1/refine/questions.tsv.gz) では `desk`

|質問ID・判定明細|資料|種類|質問|参照情報|同じ画像の実行|
|---|---|---|---|---|---|
|[p10-where](answers.tsv#L422-L451)|実写|所在|銀色のノートPCはどこにありますか？|`laptop → table`|[public-v1](../reproduce/inventory/response-time/photos.tsv#L154)|
|[p11-where](answers.tsv#L452-L481)|実写|所在|キーボードはどこにありますか？|`keys → desk`|[public-v1](../reproduce/inventory/response-time/photos.tsv#L147)|
|[p12-where](answers.tsv#L482-L511)|合成|所在|携帯電話はどこにありますか？|`focus → desk → room`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L238)|
|[p12-list](answers.tsv#L512-L541)|合成|一覧|指定した収納先のすぐ内側または上に、何が何個見えますか？|`desk`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L238)|

## 本棚

[比較手順](questions.md#books) ｜ 写真の分類 `books` ｜ [3Dの6方式](../reproduce/inventory/render-v1/questions.tsv.gz)・[14方式](../reproduce/inventory/render-v1/refine/questions.tsv.gz) では `bookshelf`

|質問ID・判定明細|資料|種類|質問|参照情報|同じ画像の実行|
|---|---|---|---|---|---|
|[p13-where](answers.tsv#L542-L571)|実写|所在|百科事典の第5巻の右隣はどの本ですか？|`v5 → v6`|[book-common-v1](../reproduce/inventory/response-time/photos.tsv#L8)|
|[p14-where](answers.tsv#L572-L601)|実写|所在|背にSON OF A WITCHとある本はどこにありますか？|`top → level`|[book-common-v1](../reproduce/inventory/response-time/photos.tsv#L2)|
|[p15-where](answers.tsv#L602-L631)|合成|所在|海の図鑑 IIIはどこにありますか？|`focus → level0 → rack → room`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L256)|
|[p15-list](answers.tsv#L632-L661)|合成|一覧|指定した収納先のすぐ内側または上に、何が何個見えますか？|`level0`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L256)|

## 倉庫

[比較手順](questions.md#warehouse) ｜ 写真の分類 `warehouse` ｜ [3Dの6方式](../reproduce/inventory/render-v1/questions.tsv.gz)・[14方式](../reproduce/inventory/render-v1/refine/questions.tsv.gz) では `warehouse`

|質問ID・判定明細|資料|種類|質問|参照情報|同じ画像の実行|
|---|---|---|---|---|---|
|[p16-where](answers.tsv#L662-L691)|実写|所在|左側の下段の青い容器はどこにありますか？|`53414 → 53406`|[rack-common-v1](../reproduce/inventory/response-time/photos.tsv#L172)|
|[p16-opaque](answers.tsv#L692-L721)|実写|中身不明|左下の青い容器の中身を特定できますか？|`53414`|[rack-common-v1](../reproduce/inventory/response-time/photos.tsv#L172)|
|[p17-where](answers.tsv#L722-L751)|実写|所在|手前の列の左下の赤い容器はどこにありますか？|`210303 → 210326`|[rack-common-v1](../reproduce/inventory/response-time/photos.tsv#L174)|
|[p17-opaque](answers.tsv#L752-L781)|実写|中身不明|中央の左下の赤い容器の中身を特定できますか？|`210303`|[rack-common-v1](../reproduce/inventory/response-time/photos.tsv#L174)|
|[p18-where](answers.tsv#L782-L811)|合成|所在|P7ボトルはどこにありますか？|`focus → bin0 → level0 → rack → room`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L274)|
|[p18-list](answers.tsv#L812-L841)|合成|一覧|指定した収納先のすぐ内側または上に、何が何個見えますか？|`bin0`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L274)|

## 複数の箱

[比較手順](questions.md#boxes) ｜ 写真の分類 `boxes` ｜ [3Dの6方式](../reproduce/inventory/render-v1/questions.tsv.gz)・[14方式](../reproduce/inventory/render-v1/refine/questions.tsv.gz) では `boxes`

|質問ID・判定明細|資料|種類|質問|参照情報|同じ画像の実行|
|---|---|---|---|---|---|
|[p19-where](answers.tsv#L842-L871)|実写|所在|手前中央の赤い菓子はどこにありますか？|`two → middle`|[public-v1](../reproduce/inventory/response-time/photos.tsv#L148)|
|[p20-where](answers.tsv#L872-L901)|実写|所在|曲がった金具はどこにありますか？|`hook → hooks`|[public-v1](../reproduce/inventory/response-time/photos.tsv#L169)|
|[p21-where](answers.tsv#L902-L931)|合成|所在|P7ボトルはどこにありますか？|`focus → bin0 → desk → room`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L292)|
|[p21-list](answers.tsv#L932-L961)|合成|一覧|指定した収納先のすぐ内側または上に、何が何個見えますか？|`bin0`|[render-v1](../reproduce/inventory/response-time/photos.tsv#L292)|

## 多段収納

[比較手順](questions.md#nested) ｜ 写真の分類 `nested` ｜ [3Dの6方式](../reproduce/inventory/render-v1/questions.tsv.gz)・[14方式](../reproduce/inventory/render-v1/refine/questions.tsv.gz) では `nested`

|質問ID・判定明細|資料|種類|質問|参照情報|同じ画像の実行|
|---|---|---|---|---|---|
|[p22-where](answers.tsv#L962-L991)|実写|所在|青緑の丸いビーズはどこにありますか？|`green → corner → outer`|[public-v1](../reproduce/inventory/response-time/photos.tsv#L170)|
|[p23-where](answers.tsv#L992-L1021)|実写|所在|黄色い端子はどこにありますか？|`terminal → yellow → outer`|[public-v1](../reproduce/inventory/response-time/photos.tsv#L165)|
|[p24-where](answers.tsv#L1022-L1051)|合成|所在|P7ボトルはどこにありますか？|`focus → small0 → inner0 → bin0 → desk → room`|[render-pilot-v1](../reproduce/inventory/response-time/photos.tsv#L178)|
|[p24-list](answers.tsv#L1052-L1081)|合成|一覧|指定した収納先のすぐ内側または上に、何が何個見えますか？|`small0`|[render-pilot-v1](../reproduce/inventory/response-time/photos.tsv#L178)|
