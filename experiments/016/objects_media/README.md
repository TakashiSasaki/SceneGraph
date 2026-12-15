# Open Images 物体検出の転用確認用画像

検出器の探索的な転用確認に用いる56枚。実験015の開発・評価画像や既存公開素材とは別に選んだ。独立した人間による本実験の審査や、実運用画像を代表する検証セットの代替ではない。検出器の学習データとの重複も未確認。

対象は box, bottle, book, shelf, bookcase, drawer, table, chair, desk, suitcase。全クラスでOpen Images V6 validationの個別矩形のある画像6枚以上、同一クラスを人手で不在と記録した画像3枚以上を確保。複数クラスに該当する画像を共有し、合計56枚。枚数詳細と欠番は `counts.json`、除外した候補と理由は `exclusions.jsonl`、対象候補の事前固定した順序は `candidate_order.json`。

選択ルール：各画像IDを文字列 `objects016-v1:` と連結したUTF-8のSHA-256順とし、個別矩形の候補数が少ないクラスから処理。各クラスでまず6枚の正例、次に3枚の人手確認済み不在を確保する。すでに選択した画像の他クラスも数える。以前の実験・公開媒体に現れたIDやSHA-256、取得失敗、画像ページでCC BY 2.0が確認できないものは除外。`preflight.json`は重複除外前の全validationの元CSV集計。

`images.jsonl`はID、ローカル相対パス、SHA-256、寸法のみ。実JPEGは `.local/images/` に置き、Gitに追加しない。`evaluation.jsonl`は対象10クラスと完全一致する公式クラスIDの個別矩形のみを引用し、`IsGroupOf`、`IsDepiction`、`IsInside`を除外。矩形は正規化 `[xmin,ymin,xmax,ymax]`、`occluded`は公式値。`absent`は公式の人手確認済み負ラベルで、対応する個別枠や正ラベルがないものだけ。`present`は個別矩形または公式画像単位正ラベルによる存在、`unknown`はそれ以外。これらは公式注釈を引き継いだもので、本作業で写真を新たに人手審査した結果ではない。クラス階層・同義語の展開はしない。群や描写を除いた結果と画像中の全物体数は同じではない。

`credits.jsonl`には各画像のOpen Images配布時の作者・題名・原ページ・原URL・ライセンス、CVDFの取得URLと、2026-12-15 JSTにFlickr個別ページのJSON-LDから確認したCC BY 2.0情報を保存した。画像の著作権は各作者にあり、引用・共有時には各行の作者、ページ、[CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)を表示する。Open Imagesは個々のライセンスを保証しておらず、再利用前に現時点の情報を再確認する。注釈と画像の条件は別に扱う。

参照：[Open Images V6配布・スキーマ](https://storage.googleapis.com/openimages/web/download_v6.html)、[Open Images V6説明・引用情報](https://storage.googleapis.com/openimages/web/factsfigures_v6.html)、[CVDF画像配布](https://github.com/cvdfoundation/open-images-dataset)、[Open Imagesのライセンス確認に関する注意](https://github.com/openimages/dataset/blob/main/READMEV1.md)。

`.local/sgg-env/Scripts/python.exe experiments/016/objects_media/verify.py` は画像・SHA・寸法、公式CSVにある対象の全個別矩形、10クラスの状態とスキーマを検証する。再選定用の `collect.py` はネットワークや既存データの状態に依存して結果が変わるため、固定済みデータを使う場合には実行しない。
