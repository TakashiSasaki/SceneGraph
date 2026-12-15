# 収納記録の実験素材と検証範囲

実験016は、公開実写と合成写真の成績を別に集計する。実写には撮影者が作った現物台帳がない。物体の映り方、見える範囲の収納関係、根拠コマへの復元を調べる。後から物が取り出されたか、閉じた箱に何個残ったかを映像だけで確定できない場合は不明とする。

## 追加分を含む素材

2026年12月15日現在、実験016で使う実写は**86収録と静止画238枚**（従来の52枚に箱内の初回30枚、別配置40枚、収納用品56枚と別選定60枚を追加）。別の収録に同じ部屋・物品が含まれる可能性がある。合成は**計518枚**（自作486枚、公開32枚）。どちらも現物の確認記録を持つ独立試験の24場面には含めない。[追加前52枚の照合](coverage_plan/reports/progress-02/REPORT.md)、[追加30枚の資料](bin_media/)、[別配置40枚](bin_counts/holdout/)と[結果](../RESULTS_IN_PROGRESS.md)で、推論・採点・未確認を区別している。

| 用途 | 数え方 | 画像や動画から確認できる範囲 |
|---|---|---|
| 室内・箱・手元・棚など | 下表の動画25収録＋[開閉・出し入れの5収録](storage_media/README.md) | 各収録内の時間順。頭部と両手首は視点違い |
| 開封・箱の下段と包み | [再利用条件を確認した実写3本](nested_media/README.md)。30コマ、12問 | [端末の内箱や透明な小袋](nested_media/gallery.html)。[時刻を隠した検索](nested_lookup/)で直接写った物と親候補を区別 |
| 出し入れと入れるふり | [Perception Test訓練用映像25本](perception_media/README.md)。CC BY 4.0、合計17,540コマから1,204枚を抽出 | [同時に物品と入れ物を拾えるか](perception_eval/RESULTS.md)と[動作・最後の出し入れ](perception_eval/ACTIONS.md)。動作ラベルを使った開発用の選定 |
| 別の動画での再確認 | [Perception Testの公式Valid 25本](perception_valid/media/README.md)。CC BY 4.0、18,062コマから1,237枚を抽出 | [固定語彙の検出・最終目撃](perception_valid/PLAN.md)用。抽出済み640枚での推論は未実施。先行25本との[重複検査](perception_valid/media/overlap.json) |
| 卓上の多数の品 | [YCB-Video](household_media/README.md) の3系列の抜粋 | 1系列8枚。延べ120件の可視物体に位置と名前を対応させる |
| 文字・棚・本・倉庫など | 下表の単独写真38枚＋[文字位置付き8枚](books_media/README.md)＋[倉庫6枚](rack_media/gallery.html) | 52枚。追加した写真の切り出しは新しい写真として数えない |
| 収納用品10種類 | [Open Imagesの別の56枚](objects_media/README.md)。個別127枠・明示不在42組。[画像別の出典と利用条件](objects_media/credits.jsonl) | [検出条件の比較](objects_transfer/README.md)。各写真の未注釈の種類は不明。棚と本棚は区別 |
| 箱の中の重なり・同型品 | [WISDOM-Real](https://sites.google.com/view/wisdom-dataset/dataset_links) 12配置×2視点と [ARMBench](https://huggingface.co/datasets/amazon/armbench-segmentation) 6枚。双方ともCC BY 4.0 | [計30枚と可視205枠](bin_media/reference/gallery.html)。視点が異なる写真で現物数を合算しない。個体の位置と画像内個数に限定 |
| 箱内を数える規則の再確認 | WISDOM-Realの同じ公式train内で上の12配置以外の[20配置×2視点](bin_counts/holdout/README.md) | 40枚の画像。最初の選定の際に全100配置のマスクは点検済み。別の機材や場所による独立性はない |
| 収納用品の照会方法の検証 | [Open Images 第2セット60枚](objects_replica/media/README.md)。CC BY 2.0 | 公式180枠・不在40組。未確認488組。元の56枚で考えた[補完と除外規則](objects_replica/score/PLAN.md)を別写真で検証。015の独立60枚とは別 |
| 合成の箱と同型品 | [ZereData 32枚](dense_media/README.md) CC BY 4.0。うち24枚は可視20～33点 | 可視695件と非可視1件を分離。単独画像で位置と個数を検証 |
| 合成の全8場面 | 簡略図288枚＋[立体の配置144枚](render3d/README.md)＋[追加の視点54枚](measurements/ALL_3D.md) | 中身・階層・移動の台本から、撮影範囲の不足と認識の失敗を区別 |

## 最初に取得したもの

| 使い道 | 原本 | コマや標本 | 根拠と利用条件 |
|---|---|---|---|
| 開発・室内と机、戸棚 | TUM RGB-D 6本 | 8,903コマ、共通入力K2は1,185枚 | [原本一覧](tum_sources.json)・[照合結果](tum_checks.json)。J. Sturmほか、IROS 2012、[配布元](https://cvg.cit.tum.de/data/datasets/rgbd-dataset)、CC BY 4.0 |
| 開発・箱、袋、棚の入替えや移動 | EgoViz-120 8本、8グループ | 7,959コマ、K2は915枚 | Humaid、[配布元](https://huggingface.co/datasets/humaidtech/EgoViz-120)、CC BY 4.0。[原本の識別子・保存値](ego_attribution.json)と[左目映像](ego_sources.json) |
| 開発・本の文字、仕切り、棚、倉庫 | Open Images validation 31枚とWikimedia Commons 7枚 | 単独写真38枚。原注釈がある30枚から、集合などを除いた626正例枠 | [写真一覧](public_media/gallery.html)・[写真別クレジット](public_media/ATTRIBUTION.md)。異なる写真間の移動は判断しない |
| 開発外の評価候補 | Internet Archiveの11本、9撮影者グループ | 86,237コマを読み出し、36時点を点検 | [各原本と撮影の限界](independent_media/README.md)・[各ファイルの利用条件](independent_media/attribution.jsonl)。編集、遮蔽、重複場所に注意 |
| 合成の機能試験 | 8場面×3時点×各12枚 | 288枚、台本による観測6,048件、質問80問 | [生成器](synthetic.py)・[検証](synthetic_checks.json)。同じ台本から生成した観測によるテストと、画像からモデルが予測した結果を分ける |

初回分は公開動画25本、公開写真38枚、合成写真288枚。動画から抽出したフレームを独立した撮影回に加算しない。実験015の[Open Images testの60枚](../015/dataset/README.md)は別用途。公開素材の利用条件と作者表示は各ファイルの資料に従い、配布前には写真・映像・派生物ごとに確認する。

## 8場面で使える証拠

| 場面 | 使える実写の例 | 追加検証が必要な点 |
|---|---|---|
| 棚 | EgoVizの箱を載せる映像、公開の部品棚 | 同じ段の手前と奥、物を置いたまま隠れた場合 |
| 多数の物が入った箱 | 仕切り箱の静止画、WISDOMとARMBenchの箱内、開封映像 | 下層も含む現物数、出し入れ前後の再識別 |
| 部屋 | TUMのオフィス | 全ての場所を一周したか、別視点の同一物 |
| 雑多な机 | TUMの机とEgoVizの清掃 | ケーブルの交差と重なり、紙の下の物 |
| 本棚 | 日本語の背表紙、洋書の巻号、書店 | 同一作品の別巻・複本の同一性と全冊数 |
| 倉庫 | 公開倉庫写真、電子機器倉庫の動画 | 番地と可動コンテナの対応、閉じたコンテナの内容 |
| 複数の箱 | 部品箱の写真、仕分け映像 | 箱ごとの空・満と一時取り出し、ふたの交換 |
| 入れ子 | 外箱、内箱、ケース、ページのポケット | 全経路の同時成立、外箱だけを移した後の中身 |

実写の更新時点を別の場所の撮影で埋めない。現物台帳と独立した質問のある24場面・240問については、撮影回、元映像、前後の対応、判定者を確定してから評価する。合成データの80問で同じ正答率を主張しない。

## 元映像から復元する

C:\SceneGraph の専用Pythonで実行する。原本は .local/data に置く。EgoVizは全データの一括取得を避け、選んだ8本のMCAPだけを取得した。選定時のメタデータ、動作ラベル、字幕付きプレビュー、別視点のセンサーは画像推論に渡さない。H.264ストリームを再圧縮せずMP4に移し、カメラ時刻の原値と公開ファイル内の相対時刻を対応させた。コマごとに元の時刻とデコード結果を照合し、K2のPNGを元映像と画素単位で比較する。

~~~powershell
uv pip install --python .local/sgg-env/Scripts/python.exe --target experiments/016/.local/video --only-binary :all: av==19.1.0
uv pip install --python .local/sgg-env/Scripts/python.exe --target experiments/016/.local/mcap mcap==1.7.0 mcap-protobuf-support==0.6.0 protobuf==7.37.0
.local/sgg-env/Scripts/python.exe -B experiments/016/ego_media.py
.local/sgg-env/Scripts/python.exe -B experiments/016/ego_video.py
~~~

再取得は新しい作業コピーで行う。既存の確定資料と異なる場合は元の版を残す。ほかの再現手順は[フレームと索引](PIPELINE.md)、[公開写真](public_media/README.md)、[独立候補](independent_media/README.md)を参照。

## 容器の開閉・取り出しを追加点検した5収録

[追加の出典と手順](storage_media/README.md)はEgoViz-120の別の収録。頭部映像5本と手首映像10本を、5件の行動の複数視点として扱う。上表と合計で30件の映像資料となる。同じ厨房と思われる映像もあり、独立した30地点とは数えない。[確認したコマ](storage_media/gallery.html)は頭部44枚と手首15枚。単コマの検出試験は頭部44枚と対応時刻を選んだ手首10枚、[15の時系列質問](storage_media/SEQUENCE_QA.md)は質問時刻以前の画像から構成する。

- ふたを閉める前の細切りの中身、閉めた後に見える外側の容器、台下の収納を別々の証拠とする。
- 複数の段ボールに白いボトルがある場面では、同じように見える別の箱や、すでに取り出したボトルと混同しないか確認する。
- 小瓶を袋から取り出し、残りの入った袋だけを戻す場面では、戻した先と取り出した1本の行先を区別する。

[初回比較](storage_media/RESULTS.md)の分類値は暫定のAI判断との照合だけに使う。[全場面の範囲](coverage_plan/scenes.tsv)と[測定の限界](coverage_plan/reports/v2/REPORT.md)も参照。

## 追加した立体配置の合成データ

[3D画像と再現手順](render3d/README.md)には8種類×3配置、3時点、全景・近景の144枚がある。[別の設問群](render3d_queries/README.md)は原文240問と同じ意味の別表現240文。倉庫と入れ子は追加の撮影視点を独立した条件とする。原本30収録、実写38枚、簡略図288枚と分けて評価する。ユーザーの指定に基づき合成で不足条件を補い、撮影の死角・モデルの検出漏れ・検索処理の不具合を切り分ける。実環境での独立した成功率は引き続き未測定。

## YCB-Video の可視領域付き実写

[原著者のリポジトリ](https://github.com/yuxng/YCB_Video_toolbox)と[BOPでの配布](https://huggingface.co/datasets/bop-benchmark/ycbv)から、公開データのうち3収録の24枚を追加した。[ライセンス](household_media/YCB_LICENSE.txt)と[取得記録](household_media/provenance.json)を保管した。公開実写はこれで33収録と単独写真38枚。追加分を24の独立場所として数えない。

- [選定表](household_media/selection.json)の12収録のうち、箱と缶の双方があり、一部の物がほとんど隠れるものを選んだ。撮影した部屋や個体の独立性は未確認。各収録で4区間×連続2枚。連番からの換算時刻を用い、実時刻が記録されている映像とは区別する。
- [入力](household_media/inputs.jsonl)から分離した[公開正解](household_media/truth.jsonl)には、120物体コマに対する可視領域と投影領域の二値マスク各120枚がある。画面内投影に対して見えている面積は6件が半分未満、うち2件が1割未満。投影が一部画面外の4件やマスク間で重なる画素もあり、各個体を別々に照合する。現物の持ち出しや箱の親子関係の正解を与えるデータではない。
- [検出の5条件](household_run.py)と[日本語の設問](measurements/household-questions.json)を推論前に分離して保存。[検索の比較方法](measurements/HOUSEHOLD.md)を参照。

## 文字位置付きの棚・書籍・ケース

[Open Imagesの写真](https://storage.googleapis.com/openimages/web/download_v7.html)から撮影者の異なる8枚を追加した。実験016の単独写真は従来の38枚と合計46枚。[各写真の配布元と作者](books_media/README.md)にCC BY 2.0の表示と出典を記録した。文字位置・転写は[TextOCR v0.1](https://textvqa.org/textocr/dataset/)のCC BY 4.0の注釈。[画像と日本語24問の点検](books_media/gallery.html)には対象位置が含まれる。認識前は[画像の台帳](books_media/inputs.jsonl)だけを入力にする。

- 8枚の公開注釈は878箇所。判読可能な567語の位置・文字と、巻号などの質問に対応する24語の位置を別々に評価。正しい写真の検索と、その中の正しい位置を分ける。文字の枠だけから本全体の枠や棚の中の経路を正解にしない。
- [初回の文字認識](books_media/README.md)に続き、英語を指定する処理、分割して読み取る処理、共通語彙と棚用の9語を使う[記録方法](book_run.py)を比較する。元の8件に時間の前後関係は付けない。

## 倉庫に積まれたパレットと小型容器

[LOCOの配布元](https://github.com/tum-fml/loco)がデータセットにCC0を表示している。各画像の[取得元・画像識別子](rack_media/credits.jsonl)と[取得記録](rack_media/provenance.json)を保存。3場面から6枚を追加し、時刻のある収録とは別に数えた単独写真は当時の計52枚。6枚すべてを異なる倉庫とはみなさない。

- [入力](rack_media/inputs.jsonl)は写真のみ。公式の299枠はパレット89、小型容器208、金属容器2。[24問と別表現](rack_media/questions.jsonl)のうち、[12問](rack_media/derived.jsonl)は左半分にある小型容器の個数と、枠の中心が最も下にあるパレットの位置を計算する。棚の実際の段数とは異なる。
- [残る12問](rack_media/review.jsonl)は支持関係などの確認候補。人手で確認するまでは採点保留。[点検画面](rack_media/gallery.html)には注釈を含む。中身の直接確認や、移動した同一物を特定する試験には使わない。
