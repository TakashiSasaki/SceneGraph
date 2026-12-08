# 物体数あり／なしの人手審査

`review.html` を開くと、同じ元画像・実際の切り出し・個数あり／なしの全文が並ぶ。緑枠はGT主語、赤枠はGT目的語。枠やGTは評価用の表示でありモデルには渡していない。出力がtruncatedの場合、その記述だけで明確に判断できない項目はuncertainにする。

`review.csv` は各回答について `with_count_objects`、`with_count_relation`、`without_count_objects`、`without_count_relation` にyes/no/uncertainを入れる。`objects` は依頼された注目対象としてGT両端の同じ個体が特定できればyes、明らかに別物ならno、曖昧ならuncertain。`relation` はその対象物体同士のGT関係と向きが明確ならyes、異なる、または明確に述べていなければno、個体・関係が曖昧ならuncertain。012では物体数を与えないので、対象として選んだことが不明の場合は名前が全文にあってもyesにしない。厳密主評価ではonとridingを区別し、補足はnotesへ。各条件を同じ基準で採点する。空欄は未確認。

011で入力中の `experiments/011/review.csv` は上書きしない。group_indexと画像IDは012と一致するので、入力済みの正解をwith_count列に転記する場合は照合し、元表を保持する。入力後 `aggregate_reviews.py` は012の表を読み取り、保留と確定を区別して `human-review-analysis.json` を作る。`make_review.py` を再実行すると012の表も空欄で上書きされるので、審査済み表に対して実行しない。複数人の場合は別ファイルに独立記入して保持する。
