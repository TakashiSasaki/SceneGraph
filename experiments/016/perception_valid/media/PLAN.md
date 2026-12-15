# Perception Test validation 開発用動画の事前選定計画

公式 validation 動画のうち最大25本を、既存train側とは別に選ぶ。検出結果、モデル予測、動画ごとの対象動作回数、個別の見た目を選択に用いない。validationの注釈が取得・読取不能または以下の必要な項目がない場合、動画は取得しない。trainから補充しない。

## 固定条件

- 出典は既存の公式READMEに記載された validation 用 all-tasks の valid_annotations.zip と valid_videos.zip。著作権表示は Copyright 2022 DeepMind Technologies Limited、データ・注釈は CC BY 4.0。旧train側とは別保存する。
- 旧 perception_media/pick.py の適格判定に従い、cup gameを除外。対象動作は公式label ID 38、46、53と公式ラベル文字列が一致し、参加物体がちょうど2件、いずれもobject_tracking中の異なるIDにあること。動作ごとに判定し、動画内の対象数を順位に使わない。
- 旧pick.pyと同様、参加物体リストに記録されたラベル順で、候補対が (book,bag)、(book,box)、(pen,bag)、(pen,box)、(bottle,bag)、(bottle,box)、(bag,bag)、(bag,box) のいずれかである動画を適格とする。参加物体の並びは公式上の親子や包含方向の保証ではなく、ラベル対は検索・層分け用に限る。
- 各対について、割当前の適格な異なる動画数を数える。動画が複数の対に該当する場合、候補数が最も少ない対へ一意に割り当て、同数の場合は対の辞書順とする。対自体も同じ候補数の昇順・辞書順で並べる。
- 各対の動画を SHA-256(UTF-8文字列 perception-valid016-v1: + 動画ID) の昇順で並べる。希少層から各層1本ずつ、次の周も同じ順序で取り、最大25本。層の枯渇は飛ばす。25本未満なら不足数を記録して終了。出力のselected_ids.txtは選ばれたIDの辞書順とし、実際の巡回順と層ごとの配分・候補数は選定記録に保存する。
- 動画を取得する前に、注釈の取得元・サイズ・SHA-256、選定プログラムと計画、選定IDとラベル参照のハッシュを固定。参照の内容と動画ごとの層の対応はGit外で扱う。公開するsampling.jsonにはtrain側のルートフィールドを維持しつつ、個別の正解や層の対応は出さない。
- 公式 valid_videos.zip は丸ごと取得しない。既存 perception_media/fetch.py の検証済みHTTP Range機能を指定URLに適用し、206・Content-Range・ETag/generation・ZIP64・BZIP2・各CRC・サイズ・SHA-256を確認する。中断後は取得済みファイルを再照合して続行。動画・注釈本体はGit外。

選ばれたvalidationはtrainと異なる公式splitだが、モデルの学習時データ、類似場面、出演者の重複は未確認。完全な独立評価や人手審査とはみなさない。個々の動作ラベルをユーザー向けの報告に掲載しない。
