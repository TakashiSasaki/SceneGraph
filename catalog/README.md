# シーングラフ実験の結果カタログ

実験001〜016と公開後の追試から、**162の問い**を起点に **214項目**を探せます。最初に見る結果を左に、その数値がどの条件で成り立つかを右に示します。

**[検索版を保存する](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html)**　保存した `index.html` をブラウザーで開くと、質問文・資料名・列名・ファイル名で検索できます。ダウンロード済みのカタログだけで閲覧と絞り込みができます。外部の原表を開くときはGitHubまたは手元のリポジトリを選びます。

**[実用の目標から選ぶ](targets.md)** ｜ [判定の根拠と比較単位から選ぶ](basis.md) ｜ [結果から探す](observations.md) ｜ [同じ画像の2方式比較](images.md) ｜ [物体の枠と関係の向き](graphs.md) ｜ [推論の共有と追加件数](inferences.md) ｜ [016の画像別出力](records.md) ｜ [条件・画像・対照を選ぶ](conditions.md) ｜ [問い別の抽出例](examples.md) ｜ [報告の表](reports.md) ｜ [8場面・日本語36問](cases.md) ｜ [収納一覧と不明の内訳](inventory.md) ｜ [同じ画像を使った実験](cohorts.md) ｜ [比較方法と限界](questions.md) ｜ [実験番号から探す](#series) ｜ [実行予定と確認した工程](queue.md) ｜ [実行記録の版](versions.md) ｜ [試行時間と集計後の変化](journals.md) ｜ [モデル起動とGPU使用率](servers.md) ｜ [全ファイルと再集計](METHOD.md) ｜ [最新の進捗](../experiments/PROGRESS.md)

[動画で2モデルの候補を見比べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/requery/view.html)　同じ13秒のコマでも枠が重ならない例を最初に表示します。[全751枚の画像を含む版の作成](../reproduce/inventory/requery/README.md#画面の検算と全コマを含む版の作成)

## 分析を始めるとき

- **実用上の判断**　[10指標と分析先の早見表](targets.md)で、暫定目標、分母、比較する表、まだ足りない評価を確認します。
- **一般の静止画**　[独立60枚の比較](../experiments/015/replication/INDEPENDENT.md)で、同じ画像に対する両端の検出と向きが合った関係を見比べます。開発40枚は原因を調べるときに使います。
- **同じ箱の動画にQwenやGemmaを加えた効果**　[60枚での検索と順位](../reproduce/inventory/box-history/README.md) ／ [単体と併用の出力・所要時間](../reproduce/inventory/box-history/service/README.md) ／ [比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/box-history/view.html)
- **1枚、8枚、60枚を残した違い**　[同じ箱の10問](../reproduce/inventory/box-history/control/README.md)で、新たに候補が出た物品と、根拠の時刻が動いた物品を調べます。[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/box-history/control/view.html)
- **同じ画像での単体と併用**　[424枚とそのうち211枚の方式比較](../reproduce/inventory/response-time/GRAPHS.md) ／ [グラフ比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/response-time/view.html) ／ [2,705応答の時間](../reproduce/inventory/response-time/README.md) ／ [途中の反復を検知する](../reproduce/inventory/response-time/PREFIX.md)
- **机と戸棚の実写で何が写ったか**　[TUMのQwenとDINOをコマ別に比較](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [異なる画像で同じ本文を出した場合](questions.md#tum-q-body) ／ [机1の89枚を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/freiburg1_desk/compare.html)
- **写真を変えても同じグラフが返るか**　[755枚の直接生成と応答本文](../reproduce/inventory/direct-replies/README.md) ／ [途中で止めると物体を失う例](questions.md#direct-signal) ／ [3,088件の比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/view.html)
- **生成が止まった理由**　[出力枠と反復](questions.md#limit-current) ／ [文脈の残りと打ち切り](questions.md#limit-context) ／ [誤って止めるコマ](questions.md#limit-warning) ／ [後半181枚で検証](questions.md#limit-transfer) ／ [同じ物体に65個のID](questions.md#limit-objects) ／ [元の応答7件を見比べる画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/generation-stops/cases.html)
- **立体の8場面で、検出が増えても探しやすくならない理由**　[14方式と240問](../reproduce/inventory/render-v1/refine/README.md) ／ [収納経路のどこで失敗したか](questions.md#view-path) ／ [倉庫と入れ子の追撮54枚](../reproduce/inventory/render-v1/refine/views/README.md) ／ [比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/render-v1/refine/view.html)
- **同じ物を12コマ撮ると、何が残るか**　[8場面の単体・併用の収録状況](../reproduce/inventory/diagram-trials/README.md) ／ [質問した時刻と、枠を拾えたコマの違い](../reproduce/inventory/diagram-trials/Q/README.md#検出と質問の時刻がずれる例) ／ [比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/diagram-trials/view.html)
- **連続撮影で物を拾えても名前で探せない理由**　[合成図288枚](../reproduce/inventory/diagram-series/README.md)で位置と名前、[収納先](../reproduce/inventory/diagram-series/LINKS.md)で親子、[検索](../reproduce/inventory/diagram-series/SEARCH.md)で時点と経路を調べます。[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/diagram-series/view.html)
- **撮影途中の質問**　[14本の途中3時点](../reproduce/inventory/deadlines/README.md)で、コマを選び直すと根拠の時刻が変わる例を調べます。[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/deadlines/view.html)
- **中央の1枚と撮影履歴**　[動画14本の同じ質問](../reproduce/inventory/k2-detection/SEARCH.md)で、検索候補が増えたか、根拠の時刻だけ変わったかを比べます。[比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/k2-detection/view.html)
- **物品の名前が合っても収納先を誤る理由**　[8場面の合成図](../reproduce/inventory/diagrams/README.md)では方向を、[実写8収録](../reproduce/inventory/ego-search/README.md)では候補の順位を、[同じ箱の8枚](../reproduce/inventory/box-anchors/README.md)では過去の観測の効果を見ます。
- **静止画の同じ枠をQwenやGemmaで再判定する**　[候補が消えた理由](../reproduce/inventory/public-stills/refine/README.md) ／ [全21方式の対ごとの比較](../reproduce/inventory/public-stills/refine/PAIRS.md) ／ [23方式の比較画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/public-stills/refine/view.html)
- **1枚の写真から探す**　[静止画38枚の検索順位と原画](../reproduce/inventory/public-stills/README.md)で、対象を検出できないときと、正例枠が同点の下位に残ったときを区別します。
- **DINOを加える費用と効果**　[同じ画像での推論と採点](inferences.md)で、どの判定を共有し、追加した処理で何枚の関係を新たに回収できたかを調べます。
- **箱と中身の一覧**　[収納先10問と閉じた箱2問](inventory.md)で、未生成、枠の見落とし、逆向きの関係、別の相手への接続を分けます。
- **収納した物品**　[実写16枚と合成8枚](cases.md)で物品、直接の相手、指定した経路、一覧を分けます。原画での確認には[追試手順](../reproduce/cases/location/README.md)が使えます。
- **過去の所在**　[別の公開動画25本](../experiments/016/perception_valid/RESULTS.md)で最後の目撃を、[収納5収録](../reproduce/inventory/storage-v1/README.md)でその後の移動を調べます。

同じ画像や応答を別方式で採点した行が含まれます。**条件数・応答数・質問数・独立した場面数を分けてください。** 全実験を通した一つの正解率にはできません。数値は各資料の収録範囲での観測です。

[場面から探す](#section-1) ｜ [静止画とモデル](#section-2) ｜ [見落としの原因](#section-3) ｜ [所在と検索](#section-4) ｜ [比較の信頼性](#section-5)

<a id="section-1"></a>

## 場面から探す

|知りたいこと・比較の手順|最初の報告と原表|結果を読む手掛かり|
|---|---|---|
|[棚の何段目にどの瓶や容器があるか](questions.md#shelf)|[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [原表・資料](../experiments/016/still_storage/reports/all/summary.tsv)|p01〜p03 で紫のラベル、赤い蓋、P7を比較する。|
|[箱に多数の物が重なっていても、何個どこにあるか](questions.md#crowded)|[実験016 実写の箱で同型品と重なった日用品の位置・数を数える](../experiments/016/bin_media/RESULTS.md) ／ [原表・資料](../experiments/016/bin_media/reports/bin-armbench-v1/details.jsonl)|実写の同型品6枚では46個体に枠が当たった一方で候補は109枠あり、個数一致は0枚。|
|[部屋のどこに何があり、移動したか](questions.md#room)|[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [原表・資料](../experiments/016/still_storage/reports/all/summary.tsv)|p07〜p09 の花瓶、ホワイトボード、小箱で位置と隣接・支持関係を確認。|
|[雑多な机の上の小物を個別に見つけられるか](questions.md#desk)|[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [原表・資料](../experiments/016/still_storage/reports/all/summary.tsv)|p10〜p12 のノートPC、キーボード、携帯電話で検出から案内まで追う。|
|[本棚で書名、巻号、右隣の本まで探せるか](questions.md#books)|[実験016 巻号の位置はグラフに残るか、周囲の語で絞れるか](../experiments/016/book_graphs/README.md) ／ [原表・資料](../experiments/016/book_graphs/reports/summary.tsv)|開発8枚24問には「2」だけでは区別できない別の書名がある。|
|[倉庫のコンテナと中身をどこまで記録できるか](questions.md#warehouse)|[実験016 実写の倉庫ラックでコンテナ・パレットの位置と個数](../experiments/016/rack_eval/reports/gpu/REPORT.md) ／ [原表・資料](../experiments/016/rack_eval/reports/gpu/questions.jsonl)|実写LOCOは6枚299枠・12問。p16 と p17 には中身を特定できるかを問う設問もある。|
|[どの箱に何が入っているか、似た箱を区別できるか](questions.md#boxes)|[追試・追加分析 物品を列挙した候補が正しい所在案内につながるか](../reproduce/cases/location/inventory/links/RESULTS.md) ／ [原表・資料](../reproduce/cases/location/inventory/links/trials.tsv)|p19〜p21 で赤い菓子、曲がった金具、P7の直接の親を確認。|
|[多段の入れ子で物品から内箱・外箱までたどれるか](questions.md#nested)|[追試・追加分析 入れ子収納で中身から直接の親箱まで残ったか](../reproduce/DIRECT_EDGES.md) ／ [原表・資料](../reproduce/results/direct-edges.tsv)|合成6枚の72条件では全432グラフ中44件が完成。未完成も含め指定の直接辺は延べ0/4,752、2段は0/2,304。|

<a id="section-2"></a>

## 静止画とモデル

|知りたいこと・比較の手順|最初の報告と原表|結果を読む手掛かり|
|---|---|---|
|[静止画1枚から作ったシーングラフを何で比較するか](questions.md#still)|[実験015 独立60枚で DINO の候補置換と追加を検証](../experiments/015/replication/INDEPENDENT.md) ／ [原表・資料](../experiments/015/replication/reports/test/contrasts.tsv)|一般の実写は015の独立60枚、収納の案内は016の24枚から始める。|
|[Qwen 単体のどの作り方を比べるか](questions.md#qwen)|[実験015 独立60枚で DINO の候補置換と追加を検証](../experiments/015/replication/INDEPENDENT.md) ／ [原表・資料](../experiments/015/replication/reports/test/contrasts.tsv)|独立60枚の conditions 表で models=Q を選ぶ。X01〜X12の詳細は単体追加表で読む。|
|[Gemma 単体で枠と関係のどちらに改善の余地があるか](questions.md#gemma)|[実験015 独立60枚で DINO の候補置換と追加を検証](../experiments/015/replication/INDEPENDENT.md) ／ [原表・資料](../experiments/015/replication/reports/test/contrasts.tsv)|独立60枚は models=G で抽出。013は指定80物体での枠の基準。|
|[Grounding DINO 単独で何が分かるか](questions.md#dino)|[実験015 Grounding DINO 単独の検出とグラフ化](../experiments/015/DEV40_DETECTOR.md) ／ [原表・資料](../experiments/015/measurements/dev40-v1-detector.json)|物体の検出、位置規則で辺を作ったグラフ、名前を使う検索を別に読む。|
|[DINO を足すと Qwen や Gemma の何が改善するか](questions.md#add)|[実験015 独立60枚で DINO の候補置換と追加を検証](../experiments/015/replication/INDEPENDENT.md) ／ [原表・資料](../experiments/015/replication/reports/test/contrasts.tsv)|独立60枚で両端はQwen 52→57、Gemma 48→58。指定関係は14→14、6→7。|
|[同じ写真で説明文と直接生成のどちらから探せるか](questions.md#direct-photo)|[追試・追加分析 公開静止画の記述・直接生成と過去の10枚の重複](../reproduce/inventory/public-stills/direct/README.md) ／ [原表・資料](../reproduce/inventory/public-stills/direct/methods.tsv)|Qwenで38枚に直接グラフを求めると正常終了38枚、物体がある写真は0枚。説明文は13枚で完了し、25枚は出力上限に達した。|
|[3モデル全7通りで物品と収納先を両方見つけられるか](questions.md#all-models)|[追試・追加分析 Qwen・Gemma・DINO の単独と全7組で検出](../reproduce/cases/location/inventory/RESULTS.md) ／ [原表・資料](../reproduce/cases/location/inventory/totals.tsv)|収納の実写16問でDINOにQwenを加えると、両端を検出できた写真は7→9、選択肢に入った写真は6→7。|
|[Qwen と Gemma のどちらが説明を書き、どちらが辺を選ぶべきか](questions.md#relay)|[実験014 Qwen と Gemma で記述・抽出・直接判定を分担](../experiments/014/RESULTS_v2.md) ／ [原表・資料](../experiments/014/analysis_v2.json)|014は40枚・1,102候補組。直接判定、全景記述、組別の記述からの抽出を比較できる。|
|[自由記述で物体数の指定や形式制約は必要か](questions.md#open-caption)|[実験012 同じ切り出しを物体数の指定なしで記述](../experiments/012/RESULTS.md) ／ [原表・資料](../experiments/012/comparison.json)|011と012は同一の342切り出しを質問の違いだけで比較できる。|
|[親子や主語・目的語が逆になる原因は何か](questions.md#direction)|[追試・追加分析 静止画40枚で項目順と関係判定器の効果を照合](../reproduce/order/PAIRED.md) ／ [原表・資料](../reproduce/order/paired/contrasts.tsv)|開発40枚の44方式で項目順を比較し、正解枠、予測枠、収納24枚で再点検できる。|
|[8場面の合成図で物品の位置・名前・収納先のどこまで合うか](questions.md#diagram-items)|[追試・追加分析 合成図の物品と親の位置、名前、関係の向きを照合する](../reproduce/inventory/diagrams/README.md) ／ [原表・資料](../reproduce/inventory/diagrams/methods.tsv)|同じ194物品で、位置と名前の一致は直接生成のQwenが1件、Gemmaが16件。DINOの低閾値では位置33件、名前0件。|
|[箱と中身が両方見つかっても矢印が逆になるか](questions.md#diagram-arrow)|[追試・追加分析 合成図の物品と親の位置、名前、関係の向きを照合する](../reproduce/inventory/diagrams/README.md) ／ [原表・資料](../reproduce/inventory/diagrams/methods.tsv)|合成図では物品と親に重なる別の枠が延べ63件。物品から親への関係は0件で、逆向きは35件。白いアダプターと収納箱は名称が合っても向きが逆。|
|[Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか](questions.md#graph-base)|[追試・追加分析 同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](../reproduce/inventory/response-time/GRAPHS.md) ／ [原表・資料](../reproduce/inventory/response-time/structural.tsv)|Qwenのグラフは形式合格292枚中252枚が空。Gemmaは122枚中1枚が空。DINOのしきい値0.30で枠がないのは2枚。|
|[どの段階でDINOの枠を渡すと関係のある画像が増えるか](questions.md#graph-full)|[追試・追加分析 同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](../reproduce/inventory/response-time/GRAPHS.md) ／ [原表・資料](../reproduce/inventory/response-time/structural.tsv)|211枚で関係が残ったのはQwen単体7枚、Gemma単体75枚。DINOの枠を渡して再判定すると171枚と176枚。|
|[同じ検出枠をQwenとGemmaに渡すと、片方だけが関係を出すのは何枚か](questions.md#graph-shared)|[追試・追加分析 同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](../reproduce/inventory/response-time/GRAPHS.md) ／ [原表・資料](../reproduce/inventory/response-time/structural.tsv)|211枚中146枚では両方が関係を出し、Qwenだけが25枚、Gemmaだけが30枚、どちらもないのが10枚。|
|[QwenとGemma両方の候補に検出枠も加えると、どんな変化が起きるか](questions.md#graph-recheck)|[追試・追加分析 同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](../reproduce/inventory/response-time/GRAPHS.md) ／ [原表・資料](../reproduce/inventory/response-time/structural.tsv)|両方の単体生成が通るのは211枚中61枚。DINOも加えると最終判定がGemmaでもQwenでも関係ありに変わるのが6枚、逆が5枚。|
|[全景、切り出し、描画枠、数値座標のどれを渡すか](questions.md#input)|[実験006 候補を2件に揃えた枠の表示と重なり](../experiments/006/RESULTS.md) ／ [原表・資料](../experiments/006/analysis.json)|候補数を揃えた006と同じ対象範囲を切り替える008から比較する。|
|[余計な物体や誤った関係をどこまで測れるか](questions.md#negatives)|[実験015 人が不在を確認したラベルに反する予測](../experiments/015/negative_audit/RESULTS.md) ／ [原表・資料](../experiments/015/negative_audit/current/reports/dev40-v1/by_class.tsv)|人が不在を確認したラベル、公開済みの追加正例、未審査の逆方向例を分ける。|

<a id="section-3"></a>

## 見落としの原因

|知りたいこと・比較の手順|最初の報告と原表|結果を読む手掛かり|
|---|---|---|
|[DINO に何語ずつ、どの名前で聞くか](questions.md#dino-words)|[実験016 DINO への単語のまとめ方と名称の扱い](../experiments/016/objects_transfer/batches/RESULTS.md) ／ [原表・資料](../experiments/016/objects_transfer/batches/reports/images.tsv)|収納写真56枚で10語をまとめると、公開の不在ラベルに反する組は37→13。|
|[小物や隠れた物に拡大やタイル分割は効くか](questions.md#tiles)|[実験015 DINO の閾値、候補上限、局所再検出の効果](../experiments/015/detector_transfer/README.md) ／ [原表・資料](../experiments/015/detector_transfer/reports/full/comparisons.tsv)|独立試験にはタイル追加で両端を失った5枚の再生記録がある。|
|[物の位置は合うのに名前で見つからないのはなぜか](questions.md#detect-name)|[追試・追加分析 家庭用品の枠・名称・検索を通した再集計](../reproduce/inventory/household-v1/README.md) ／ [原表・資料](../reproduce/inventory/household-v1/observation-pairs.tsv)|日用品の一般名で位置は120件中90件、種類も一致したのは2件。|
|[名前を出せない物と、位置を見落とした物を分けられるか](questions.md#fixed-words)|[追試・追加分析 DINOが名前を出せる範囲と、小物の検出・質問別の成績](../reproduce/inventory/public-stills/DETECTION.md) ／ [原表・資料](../reproduce/inventory/public-stills/units.tsv)|固定50語で名前を照合できるのは626枠中268枠。残り358枠は位置が正しくても、固定語彙では名前が一致しない。|
|[検出枠が増えたとき、別名の枠はどの程度重なるか](questions.md#alias-box)|[追試・追加分析 同じ机や戸棚で日本語の質問に対する順位と枠を比較する](../reproduce/inventory/tum-stages/README.md) ／ [原表・資料](../reproduce/inventory/tum-stages/methods.tsv)|Gemma＋DINO全景の机1枚で、539枠中491枠が異なる名前の枠と IoU 0.85 以上で重なった。|
|[物品と親箱は同じ質問に提示されていたか](questions.md#pool)|[実験016 判定回数を揃えて物品と親を同時提示](../experiments/016/scope_grid/grouping/RESULTS.md) ／ [原表・資料](../experiments/016/scope_grid/grouping/summary/Q-06/summary.tsv)|親の並べ方で同時提示が増えた例には、同じボトルを5回数えたものがある。|
|[関係を全ペアに聞かずに計算を減らせるか](questions.md#budget)|[実験016 親・左右・近傍だけに関係判定を絞れるか](../experiments/016/pruning/storage/RESULTS.md) ／ [原表・資料](../experiments/016/pruning/storage/reports/budget.tsv)|合成8枚の正解枠では3,925組を902組に減らして直接親子240組をすべて維持。|
|[自己関係16件を待つ判定は、後続のコマでも物体を残せるか](questions.md#limit-transfer)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|机3の後半181枚では打ち切り174件をすべて検知。自己関係8件で止めると物体が残る7枚のすべてを失うが、16件ではこの7枚を残せた。|
|[物体IDがすべて異なっていても、同じ物体を書き続けていないか](questions.md#limit-objects)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|オフィスでIDが75種類あっても、同じ位置の poster が65回連続した。机とオフィス899枚で物体を返した14枚のうち11枚に重複があり、145行をコマごとに完全一致でまとめると98行になった。|
|[机や戸棚の代表画像では出た物体が、同じ映像の別の時点でも記録されるか](questions.md#tum-q-new)|[追試・追加分析 TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)|完了した6収録の1185枚でQwenのグラフに物体が残ったのは207枚。各収録の代表画像を外すと追加1179枚中204枚だった。|
|[入力画像の画素が違うのに同じグラフ本文を返すことがあるか](questions.md#tum-q-body)|[追試・追加分析 TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)|机1の89枚のうち82枚は画素がすべて異なるが、同じ本文が生成上限まで続いた。本文で閉じた132件の関係はすべて自己関係。|
|[同じコマのDINOとQwenで、同じ位置の枠に同じ名前を付けるか](questions.md#tum-q-align)|[追試・追加分析 TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)|完了した6収録で位置が対応したのは延べ241組、そのうち英字の大小と前後の空白を無視して名前も一致したのは22組。|
|[実写の連続画像で反復警報を使うと、どの出力を早く止め過ぎるか](questions.md#tum-q-alert)|[追試・追加分析 TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)|上限に達したグラフ792件のうち既存の規則が791件、先頭8関係の規則が763件を検知。物体のあるグラフへの警報はそれぞれ0件と14件。|
|[DINOとQwenの名称が合わないのは、候補の選び方や照会語の影響か](questions.md#tum-q-names)|[追試・追加分析 TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](../reproduce/inventory/direct-replies/tum/Q/README.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/Q/through-6/summary.tsv)|Qwenが返した362枠中206枠の名称がDINOに指定した50語の外。IoUが0.50以上で名前が合う枠は位置による一対一の割り当てで22枠、候補全体で32枠。|
|[Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か](questions.md#tum-q-end)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|実写1,185枚で打ち切り792件はすべて出力4,096、残り文脈3,658。791件で末尾に同じ自己関係を37回、1件で同じポスターを別IDで65回連続記載した。|
|[冒頭で同じ形の自己関係が何件続いたら、物体を失わずに反復を検知できたか](questions.md#tum-q-rules)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|実写1,185枚では8件と16件で同じ763件の打ち切りを検出した。物体を含む最終結果にも警報を出したのは8件規則で14枚、16件規則で0枚。|
|[違う画像を見せても同じグラフが返るのは、どのような応答か](questions.md#direct-shared)|[追試・追加分析 異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](../reproduce/inventory/direct-replies/README.md) ／ [原表・資料](../reproduce/inventory/direct-replies/calls.tsv.gz)|755枚で同じ方式の別の画像と本文が一致したのはQwenのグラフで514枚、Gemmaで56枚。Qwenの514枚のうち296枚は物体なし、145枚は上限到達。|
|[説明文は返ってもグラフに物体を残せない画像は、同じ755枚で何枚あるか](questions.md#direct-pair)|[追試・追加分析 異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](../reproduce/inventory/direct-replies/README.md) ／ [原表・資料](../reproduce/inventory/direct-replies/calls.tsv.gz)|説明文が完了しグラフに物体が残らなかったのはQwenで377枚、Gemmaで389枚。グラフ同士では両方に物体あり173枚、Qwenのみ55枚、Gemmaのみ193枚。|
|[まったく同じ画像と要求を再送したら、応答も再現されるか](questions.md#direct-repeat)|[追試・追加分析 異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](../reproduce/inventory/direct-replies/README.md) ／ [原表・資料](../reproduce/inventory/direct-replies/calls.tsv.gz)|箱の9枚と合成図の8枚の再実行で、Qwen・Gemmaの説明文とグラフ各17件の全68組で本文が一致した。|
|[自分自身への関係を8回出した時点で止めると、有効な物体も失うか](questions.md#direct-signal)|[追試・追加分析 異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](../reproduce/inventory/direct-replies/README.md) ／ [原表・資料](../reproduce/inventory/direct-replies/calls.tsv.gz)|最初の8関係の条件を既存の検知に加えると、Qwenの上限到達の検知は139件から144件に増えるが、後で10物体ずつ返す2件にも警報が出る。|
|[512で切れたGemmaの日用品判定は、何トークンで回答を終えられたか](questions.md#cap-gemma)|[追試・追加分析 生成上限を延ばした実験014と016の同一入力を照合する](../reproduce/inventory/generation-stops/extensions/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/extensions/pairs014.tsv)|出力上限を1,536にして47件すべてが完了。実際の出力は513〜1,355、中央値666。正解枠がある10件中、正解3件、誤答4件、保留3件。|
|[上限を延ばしても、Qwenが同じ文を繰り返した実例はあるか](questions.md#cap-qwen)|[追試・追加分析 生成上限を延ばした実験014と016の同一入力を照合する](../reproduce/inventory/generation-stops/extensions/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/extensions/pairs014.tsv)|014の40枚×2形式×2モデルで158組は回答が一致した。Qwenの説明2組は同じ冒頭から先も反復し、一文の出現が29→93回と36→107回になった。|
|[QwenとGemmaの出力上限に達したら、全部がループなのか](questions.md#prior-stop-limits)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|既存755枚で打ち切られた421応答はすべて出力上限で停止。グラフではQwenの196件中153件、Gemmaの60件中17件で反復の兆候があった。|
|[同じ語句を繰り返さず、数字だけを増やし続けた出力はあるか](questions.md#prior-stop-numeric)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|Gemmaの棚の物品名に1〜938の連番、Qwenの合成図で最大座標10,900、日用品の説明で2〜550の数式があった。|
|[打ち切られたグラフに続きを書き足しても不合格になるものは何件か](questions.md#prior-stop-prefix)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|256件のうちQwenで13件、Gemmaで12件は、すでに書き終えた物体に範囲外の座標や空欄などがあった。|
|[直接生成が打ち切られた画像をDINOの候補で再判定すると、物体を記録できるか](questions.md#after-cut-r3)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|同じ画像で比較できたQwenの133枚中90枚、Gemmaの31枚中23枚で、DINO候補の再判定により物体が残った。両モデルとも再判定での打ち切りは0件。|
|[DINOで候補を出して回答を得ても、探す品物の位置や名前は合うか](questions.md#after-cut-item)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|直接生成の打ち切りがあった合成図で、再判定により対象物品の位置が一致したのはQwenが延べ4/1,042、Gemmaが0/202。位置と名前の一致は両方0。|
|[直接生成が途中で止まった合成図では、DINOの検出しきい値を下げると何が変わるか](questions.md#after-cut-low)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|しきい値0.30から0.20で、位置が合った物品はQwenが止まった41枚で延べ11から156、Gemmaが止まった11枚で0から16に増えた。候補の枠も48から267、18から56に増えた。|
|[Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか](questions.md#limit-current)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|TUMの先頭329枚でグラフ318件が4,096トークンに到達。全件で文脈枠が3,658トークン残り、最後に完成した37件は同じ自己関係だった。|
|[出力の枠が短いとき、文脈を使い切ったとき、文字列を繰り返したときをどう区別するか](questions.md#limit-context)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|合成図でQwenの候補再判定が途中で止まった21件は文脈枠9件と出力上限12件。後者のうち9件は異なる物体IDが41〜54個あり、関係の重複がなかった。Gemmaでは関係の重複がなくても文字列が反復した例があった。|
|[自己関係が何件続いても、その後に物体をきちんと書き終える可能性があるか](questions.md#limit-warning)|[追試・追加分析 生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](../reproduce/inventory/generation-stops/README.md) ／ [原表・資料](../reproduce/inventory/generation-stops/through-6/overall.tsv)|TUMの先頭329枚で、先頭の自己関係8件で止めると物体のある5枚中4枚を失う。16件まで待つと打ち切り318件中316件を検知し、この標本で物体のある応答への警報は0件。|
|[同じコマで、QwenとGemmaの片方だけが物体や関係を残したのは何枚か](questions.md#tum-both-graphs)|[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/paired/through-2/summary.tsv)|同じ183枚で物体を残したのはQwenが5枚、Gemmaが118枚でした。関係まで残ったのはQwenが0枚、Gemmaが114枚でした。物体は両方が2枚、Qwenだけが3枚、Gemmaだけが116枚、両方なしが62枚。|
|[同じ写真で説明とグラフの出力上限・文脈枠・反復はどちらのモデルに多いか](questions.md#tum-both-end)|[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/paired/through-2/summary.tsv)|上限によるグラフの打ち切りはQwenで174件、Gemmaで9件。通常終了後の不合格はそれぞれ0件と56件でした。|
|[長さでは止まっていないのに、物体名の空欄や不採用の関係でグラフが使えなかったか](questions.md#tum-both-invalid)|[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/paired/through-2/summary.tsv)|Gemmaの通常終了後の不合格56件で、名称が全て空のコマは42件、一部が空のコマは14件。Qwenの受理したグラフのうち自己関係は41件。|
|[Qwen・Gemma・DINOのうち、同じ写真で検出位置と物体名が一致しやすい組はどれか](questions.md#tum-both-overlap)|[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/paired/through-2/summary.tsv)|対応した枠のうち名称も一致した数はQwenとGemmaで0/4組、DINOとQwenで3/14組、DINOとGemmaで132/474組。|
|[反復していても文字の周期が長いために見逃した例は何件か](questions.md#tum-both-period)|[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/paired/through-2/summary.tsv)|Gemmaのグラフの打ち切り9件で、固定の末尾検査は8件、長い周期を含めると9件。従来の複数の検査のどれにも反応しなかったものを1件拾った。|
|[同じ写真でQwenもGemmaもグラフが打ち切られたのは何枚か](questions.md#tum-both-same)|[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/paired/through-2/summary.tsv)|両方の打ち切りは183枚中9枚。Qwenだけ165枚、Gemmaだけ0枚。机1の233番は同じ自己関係と物体名の反復が別々に起きた。|
|[グラフの打ち切りで、DINOを併用しても次の再判定に進めないのは何枚か](questions.md#tum-both-ready)|[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/paired/through-2/summary.tsv)|TUMの183枚から再判定に送れるのは、DINOの枠を使うR3で183枚、R4のQwenで9枚、Gemmaで118枚、両方のグラフとDINOを使うR6-withDで4枚です。|
|[机・オフィス・戸棚の代表画像6枚を1枚ずつ比べると、どちらのモデルで物体と関係が残るか](questions.md#tum-pilot-pair)|[追試・追加分析 同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](../reproduce/inventory/direct-replies/tum/RESULTS.md) ／ [原表・資料](../reproduce/inventory/direct-replies/tum/paired/through-2/summary.tsv)|予備6枚のうち、物体ありは両モデル2枚、Qwenだけ1枚、Gemmaだけ2枚、両方なし1枚。採用された関係のある4枚はすべてGemmaだけだった。|
|[生成を早く打ち切ると正常なグラフをいくつ失うか](questions.md#prefix-transfer)|[追試・追加分析 反復で打ち切りを見抜けるか、正常な生成まで止めるか](../reproduce/inventory/response-time/PREFIX.md) ／ [原表・資料](../reproduce/inventory/response-time/prefix.tsv)|同じ辺8回または規定の反復256文字で、本文3,072文字以上なら、Qwenの打ち切り121件中103件、Gemmaの49件中10件を検知。正常への警報は0件。|
|[反復や出力上限への対策で有用な情報が増えたか](questions.md#repetition)|[追試・追加分析 反復ペナルティで収納先の検出は良くなるか](../reproduce/cases/location/inventory/penalty/RESULTS.md) ／ [原表・資料](../reproduce/cases/location/inventory/penalty/totals.tsv)|収納24枚でGemmaの反復ペナルティを1.0→1.1にすると完了20→24枚、実写の種類一致は21→5件。|
|[実行成功のうち何件が検索に使えるグラフか](questions.md#format)|[追試・追加分析 形式は正しいのに空のグラフが返る頻度](../reproduce/inventory/recognition/README.md) ／ [原表・資料](../reproduce/inventory/recognition/reference/summary.tsv)|実写36枚でQwenは36枚が形式合格、物体を持つのは4枚。Gemmaは形式合格17枚中16枚。|

<a id="section-4"></a>

## 所在と検索

|知りたいこと・比較の手順|最初の報告と原表|結果を読む手掛かり|
|---|---|---|
|[箱や棚の中身が一覧に出ないのは、どの段階で失敗したからか](questions.md#contents)|[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [原表・資料](../experiments/016/still_storage/reports/all/summary.tsv)|10問×26方式で延べ260件。生成失敗131件、生成後に収納先の枠なし46件。残る83件中49件は中身が0件。全物品の一致は0件。|
|[物品と箱の枠が全部そろっても一覧が間違うのはなぜか](questions.md#inventory-edge)|[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [原表・資料](../experiments/016/still_storage/reports/all/summary.tsv)|実写 p05-list の R3-Q では、箱と12物品の位置がすべて合った。10件は箱から物品へ逆向き、2件は別の相手に向き、正しく一覧に載ったのは0件。|
|[閉じたコンテナを見て中身を断定しなかったのか、容器自体を見逃したのか](questions.md#opaque)|[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [原表・資料](../experiments/016/still_storage/reports/all/summary.tsv)|2問×26方式のうち、グラフ生成が成立しなかったのは24件、生成できても指定した容器を見つけられなかったのは26件。枠があって中身の主張なしは2件。|
|[候補を複数提示すると正解が増えるか、誤案内が増えるか](questions.md#guide)|[追試・追加分析 物品の候補を1件から3件に増やす](../reproduce/cases/location/RESULTS.md) ／ [原表・資料](../reproduce/cases/location/trials.tsv)|実写16問で物品の候補を3件まで許すとQwenの直接の相手までの一致は2→5問。|
|[DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか](questions.md#refine-photo)|[追試・追加分析 静止画23方式の対照と、写真1枚を除いたときの差の範囲](../reproduce/inventory/public-stills/refine/PAIRS.md) ／ [原表・資料](../reproduce/inventory/public-stills/refine/comparisons.tsv)|DINOからQwenに渡すと42問中の1位一致は21問から17問に変わった。Gemmaは17問。正解枠626件との位置と名前の一致は順に66、56、53件。|
|[QwenとGemmaの1位一致数が同じなら、同じ物品を見つけたのか](questions.md#refine-split)|[追試・追加分析 静止画23方式の対照と、写真1枚を除いたときの差の範囲](../reproduce/inventory/public-stills/refine/PAIRS.md) ／ [原表・資料](../reproduce/inventory/public-stills/refine/comparisons.tsv)|DINOの同じ候補から1位で当てた17問のうち、共通は16問。Qwenだけが当てた棚と、Gemmaだけが当てた机が各1問あった。|
|[写真を1枚外すだけで、方式間の差の向きは変わるか](questions.md#still-robust)|[追試・追加分析 静止画23方式の対照と、写真1枚を除いたときの差の範囲](../reproduce/inventory/public-stills/refine/PAIRS.md) ／ [原表・資料](../reproduce/inventory/public-stills/refine/comparisons.tsv)|DINOからQwenの再判定へ替えたときの1位一致率の差は、正例がある27枚からどの1枚を外しても−10.3〜−7.5ポイント。|
|[探す物品は、候補の提案、採否、改名、親の競合のどこで消えたか](questions.md#refine-drop)|[追試・追加分析 静止画38枚でDINOの候補をQwenとGemmaで再判定する](../reproduce/inventory/public-stills/refine/README.md) ／ [原表・資料](../reproduce/inventory/public-stills/refine/boxes.tsv.gz)|DINOをQwenで再判定した場合、626枠のうち473枠は重なる候補なし、10枠は不採用、16枠は残った候補の親がすべて競合。|
|[机の名前と枠が残っているのに検索できないのはなぜか](questions.md#refine-parents)|[追試・追加分析 静止画38枚でDINOの候補をQwenとGemmaで再判定する](../reproduce/inventory/public-stills/refine/README.md) ／ [原表・資料](../reproduce/inventory/public-stills/refine/boxes.tsv.gz)|親が複数ある物品を不明にしていた。DINOとQwenで競合する関係だけを外すと、1位一致は17→20問、不在への誤答は5→6問。|
|[DINOに単体モデルの候補を加えても入力が変わらない例はあるか](questions.md#refine-same)|[追試・追加分析 静止画38枚でDINOの候補をQwenとGemmaで再判定する](../reproduce/inventory/public-stills/refine/README.md) ／ [原表・資料](../reproduce/inventory/public-stills/refine/boxes.tsv.gz)|Qwenは直接生成で38枚とも物品を出さず、R3-QとR4-Qは再判定の入力もグラフも全38枚で一致した。|
|[1枚の写真で検出を増やすと「どこ」の1位は増えるか](questions.md#rank-photo)|[追試・追加分析 静止画38枚で検出枠と日本語の検索順位を照合する](../reproduce/inventory/public-stills/README.md) ／ [原表・資料](../reproduce/inventory/public-stills/view.html)|全景に4分割を足すと位置と名前が一致した枠は66→79。検索の1位一致は42問中21→16、順位を問わなければ23→26。|
|[正例の枠が残っているのに「本」が26位になった理由は何か](questions.md#tie-order)|[追試・追加分析 静止画38枚で検出枠と日本語の検索順位を照合する](../reproduce/inventory/public-stills/README.md) ／ [原表・資料](../reproduce/inventory/public-stills/view.html)|1位から外れた6問とも、元の1位と同じ枠が先頭と同点で残っていた。本の例は27件が同点で、IDの文字順では26位、数値順では1位。|
|[写真を指定せずに日本語で過去の写真を探せるか](questions.md#image-search)|[実験016 写真を指定せず全24枚から所在を探す](../experiments/016/still_storage/search/across/README.md) ／ [原表・資料](../experiments/016/still_storage/search/across/reports/summary.tsv)|収納24枚を横断した検索では百科事典の第5巻が通常31位から経路優先で2位になった例がある。|
|[見えていない物や存在しない物への誤案内を防げるか](questions.md#absent)|[実験016 棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](../experiments/016/still_storage/BASE_RESULTS.md) ／ [原表・資料](../experiments/016/still_storage/reports/all/summary.tsv)|不在が注釈された種類、外から見えない中身、検出器が見落とした物を分ける。|
|[連続動画を日本語で探すと、元の場面に戻れるか](questions.md#frame-search)|[追試・追加分析 11動画を横断した時刻検索と収録内検索](../reproduce/cases/probes/RESULTS.md) ／ [原表・資料](../reproduce/cases/probes/summary.tsv)|11動画3,089枚では短い英語への変換で指定時刻±1秒が上位3件に6/36問。収録を教えると9問。|
|[机や戸棚の同じ候補に対して、文字・E5・SigLIP・統合で何が変わるか](questions.md#tum)|[追試・追加分析 同じ机や戸棚で日本語の質問に対する順位と枠を比較する](../reproduce/inventory/tum-stages/README.md) ／ [原表・資料](../reproduce/inventory/tum-stages/methods.tsv)|実写の机で「本」を尋ねると、R1-G の文字検索は候補なし。統合検索の先頭には book_opencv_white_01 が残る。親の位置も原画で確認できる。|
|[実写の候補をE5・SigLIP・文字検索で並べると何が変わるか](questions.md#ego-rank)|[追試・追加分析 実写8収録で場所を尋ねたときの候補と順位を照合する](../reproduce/inventory/ego-search/README.md) ／ [原表・資料](../reproduce/inventory/ego-search/methods.tsv)|実写8枚で検索順を比べると文字で候補が出た延べ103件に対して、埋め込みは620件。文字の先頭と同じ候補を選ぶのはE5で74件、SigLIPで34件。|
|[「本」の所在が11段の経路で返るとき何を疑うか](questions.md#ego-route)|[追試・追加分析 実写8収録で場所を尋ねたときの候補と順位を照合する](../reproduce/inventory/ego-search/README.md) ／ [原表・資料](../reproduce/inventory/ego-search/methods.tsv)|1枚の実写からGemmaが作ったグラフで「本」に親が11段連なる。検索の confirmed は実際の収納先の正しさを保証しない。|
|[最後に見た時刻と、その時の位置を同時に当てられるか](questions.md#last-seen)|[実験016 別の公開動画25本で最終目撃と所在案内を検証](../experiments/016/perception_valid/RESULTS.md) ／ [原表・資料](../experiments/016/perception_valid/search/tables/clips.tsv)|別25動画で単語別に検出すると物と容器が揃う動作は15→21件、最後の時刻と位置の1位は18→14問。|
|[箱を閉じて運んだ後、物品の履歴を復元できるか](questions.md#close)|[追試・追加分析 5収録で直接目撃と後続の根拠を同時検索](../reproduce/inventory/storage-v1/README.md) ／ [原表・資料](../reproduce/inventory/storage-v1/scores.tsv)|実写5収録・15問で直接目撃とその後の移動を分けて記録。|
|[収納、取り出し、入れたふりを区別できるか](questions.md#action)|[実験016 出し入れの判定に DINO 候補を添える](../experiments/016/perception_eval/individual/RESULTS.md) ／ [原表・資料](../experiments/016/perception_eval/individual/assessment/all/paired.jsonl)|開発25動画でGemma単体の取り出しは2/15件、入れるふりは0/9件。|
|[箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか](questions.md#box-choice)|[追試・追加分析 同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](../reproduce/inventory/box-history/README.md) ／ [原表・資料](../reproduce/inventory/box-history/selection.tsv)|DINO単体、DINOからQwen、同じくGemmaの3方式は10問中同じ7問で語句に該当。DINO単体と比べてQwenで4問の根拠が古くなり、Gemmaは全7問で同じ時刻と枠。|
|[箱の60枚で、DINOの枠を渡すと関係を出力できる画像が増えるか](questions.md#box-yield)|[追試・追加分析 箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](../reproduce/inventory/box-history/service/README.md) ／ [原表・資料](../reproduce/inventory/box-history/service/calls.tsv.gz)|関係が残った画像はQwenで0枚から40枚、Gemmaで15枚から56枚。両方の直接生成が必要な4条件は60枚中55枚で再判定に進めなかった。|
|[8枚から60枚に記録を増やすと、QwenやGemmaで何が新たに見つかるか](questions.md#box-extra)|[追試・追加分析 同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](../reproduce/inventory/box-history/README.md) ／ [原表・資料](../reproduce/inventory/box-history/selection.tsv)|DINOからQwenではキーボードと引き出し、DINOからGemmaではキーボードの候補が増えた。DINOのしきい値0.20ではカップとボトルも増えた。|
|[語句と画像・文の順位を合わせると、最後の目撃を優先できるか](questions.md#box-rank)|[追試・追加分析 箱1本で索引の作り方と検索候補の順位を切り分ける](../reproduce/inventory/box-history/SEARCH.md) ／ [原表・資料](../reproduce/inventory/box-history/indexes.tsv)|R3-Qで箱の先頭候補は語句検索の18秒から順位統合の9秒に移った。統合では10問に候補が出ても3問の先頭が該当語候補の外。|
|[1枚の中で2つ以上の親が候補になったとき、どの結果を見るか](questions.md#box-parents)|[追試・追加分析 箱1本で索引の作り方と検索候補の順位を切り分ける](../reproduce/inventory/box-history/SEARCH.md) ／ [原表・資料](../reproduce/inventory/box-history/indexes.tsv)|箱の動画では延べ136件の親候補の競合を未確定で保存。同じ関係で相手が異なる121件、同じ相手で関係が異なる2件、両方異なる13件。|
|[同じ箱の同じ写真でも、認識をやり直すと結果が変わるか](questions.md#box-same)|[追試・追加分析 同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](../reproduce/inventory/box-history/README.md) ／ [原表・資料](../reproduce/inventory/box-history/selection.tsv)|同じ9枚の再実行で16条件の処理状態と出力144件が一致。実際に返答のあった70組では文もすべて一致した。|
|[同じ箱の動画で、末尾1枚、8枚、60枚と記録を増やすと何が見つかるか](questions.md#box-60)|[追試・追加分析 箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](../reproduce/inventory/box-history/control/README.md) ／ [原表・資料](../reproduce/inventory/box-history/control/selection.tsv)|DINOの候補は10問中1問、6問、7問。8枚から60枚で増えたのはキーボードで、ほかに本・椅子・モニターの根拠が新しくなった。|
|[末尾の画像だけを使う場合と過去の8枚を残す場合の差は何か](questions.md#anchor-count)|[追試・追加分析 箱の約19秒で過去の画像を何枚使うと候補が変わるか](../reproduce/inventory/box-anchors/README.md) ／ [原表・資料](../reproduce/inventory/box-anchors/methods.tsv)|箱の約19秒の映像でDINOの候補返却は末尾だけで10問中1問、8枚で6問。増えた5問は過去のフレームが根拠。|
|[カメラが動いた後も同じ個体として追跡できるか](questions.md#track)|[実験016 カメラ移動と時間間隔をまたぐ追跡に印字を使う](../experiments/016/household_tracks/RESULTS.md) ／ [原表・資料](../experiments/016/household_tracks/reports/d-v1/evaluation/bands.csv)|実写24コマで印字の効果、合成24配置で視点だけの変化と物品の移動を分けて確認。|
|[箱を開けている動画を横断し、どの包みだったか探せるか](questions.md#unbox)|[実験016 別の開封映像も含めて包装や前後の場面を探す](../experiments/016/nested_video/RESULTS.md) ／ [原表・資料](../experiments/016/nested_video/results/summary.tsv)|3本1,353コマの9問で±1秒以内が上位10件に入ったのは日本語0問、英語3問。|
|[質問が来た時に再度画像を見る価値があるか](questions.md#requery)|[追試・追加分析 動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](../reproduce/inventory/requery/README.md) ／ [原表・資料](../reproduce/inventory/requery/box/summary.tsv)|箱の再確認で全570枚を見た場合と索引周囲150枚を見た場合、両モデルとも最後の候補時刻は同じ。対象は1動画の1問。|
|[動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](questions.md#single-history)|[追試・追加分析 中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](../reproduce/inventory/k2-detection/SEARCH.md) ／ [原表・資料](../reproduce/inventory/k2-detection/tum/sampling.tsv)|TUMの各収録で中央の1枚を使うと60問中15問、撮影履歴では43問に候補。28問で新たに現れた。EgoVizは80問中16問から56問。|
|[毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](questions.md#add-frames)|[追試・追加分析 中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](../reproduce/inventory/k2-detection/SEARCH.md) ／ [原表・資料](../reproduce/inventory/k2-detection/tum/sampling.tsv)|TUMで毎秒300枚からK2の1,185枚に増やすと候補のある問いは42問から43問へ。両方で返った42問のうち36問で先頭の観測時刻が新しくなる。EgoVizは44問から56問。|
|[DINOのしきい値を下げると探せる候補と確定件数はどう変わるか](questions.md#dino-floor)|[追試・追加分析 中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](../reproduce/inventory/k2-detection/SEARCH.md) ／ [原表・資料](../reproduce/inventory/k2-detection/tum/sampling.tsv)|TUMの最終時刻で検出のしきい値を0.30から0.20へ下げると、候補は60問中43問から51問に増える。規則上の確定はどちらも11問。EgoVizは候補56問から67問、確定17問から19問。|
|[検出枠の位置だけで推定した親は何問の検索に現れるか](questions.md#dino-parent)|[追試・追加分析 動画14本の検出枠・しきい値・上限・親の効果を見る](../reproduce/inventory/k2-detection/README.md) ／ [原表・資料](../reproduce/inventory/k2-detection/tum/methods.tsv)|TUMの1,185枚で枠から1,221件の親を推定。60問のうち先頭に親が付いたのは4問。枠の出力量と検索結果での親の出現を区別。|
|[後から撮った映像が、それ以前の物探しに影響するか](questions.md#cut-time)|[追試・追加分析 動画14本で質問時点までの記録と全期間で選んだ記録を比較](../reproduce/inventory/deadlines/README.md) ／ [原表・資料](../reproduce/inventory/deadlines/pooled.tsv)|14収録で、撮影終了後に選んだコマから後ろを切る場合と質問時点までで選び直す場合を比較。順位統合の先頭は延べ420問中112問で変わり、83問では新しく、29問では古くなった。|
|[両方に残るコマ同士でも順位は変わるか](questions.md#cut-shared)|[追試・追加分析 動画14本で質問時点までの記録と全期間で選んだ記録を比較](../reproduce/inventory/deadlines/README.md) ／ [原表・資料](../reproduce/inventory/deadlines/pooled.tsv)|14収録の順位統合で、先頭が変わった112問中21問は、前後どちらの先頭も両方式に残るコマだった。|
|[文と画像で先頭が替わるとき、首位の同点はどの程度あるか](questions.md#cut-ties)|[追試・追加分析 動画14本で質問時点までの記録と全期間で選んだ記録を比較](../reproduce/inventory/deadlines/README.md) ／ [原表・資料](../reproduce/inventory/deadlines/pooled.tsv)|E5で先頭が替わった81問のうち少なくとも一方で同点だったのは52問。SigLIPでは77問中3問。|
|[合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか](questions.md#trial-q)|[追試・追加分析 連写した合成図288枚でQwenが名前と所在を記録できるか](../reproduce/inventory/diagram-trials/Q/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/Q/calls.tsv.gz)|Qwenのグラフは388区間のうち140区間で位置、116区間で位置と名前が一致。親の枠もそろうのは98区間だったが、関係が残ったのは0件。|
|[DINOとQwenは合成図で同じ物品を見つけているか](questions.md#trial-pair)|[追試・追加分析 連写した合成図288枚でQwenが名前と所在を記録できるか](../reproduce/inventory/diagram-trials/Q/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/Q/calls.tsv.gz)|DINOを0.20にした場合、両方に位置が合う区間は56件、DINOだけ57件、Qwenだけ84件。両方式が処理できたコマだけに絞ると55、55、85件。|
|[説明文に物品名が含まれることと、特定の場所を指せることはどの程度違うか](questions.md#trial-words)|[追試・追加分析 連写した合成図288枚でQwenが名前と所在を記録できるか](../reproduce/inventory/diagram-trials/Q/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/Q/calls.tsv.gz)|合成図でQwenが説明文を返したコマの延べ4,524件中4,181件に台本の物品名が含まれた。別にグラフを求めると位置と名前が一致したのは388区間中116区間。|
|[検索で一致しなかったのは、必要なコマの処理失敗が原因か](questions.md#trial-gate)|[追試・追加分析 連写した合成図288枚でQwenが名前と所在を記録できるか](../reproduce/inventory/diagram-trials/Q/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/Q/calls.tsv.gz)|Qwen単体の合成図では80問中13問が必要なコマの失敗で採点対象外。採点できた67問での厳密一致は0問、不明回答は60問。|
|[同じ288枚でGemmaとQwenのどちらがどの場面の物品を拾えたか](questions.md#trial-g)|[追試・追加分析 連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](../reproduce/inventory/diagram-trials/G/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/G/calls.tsv.gz)|位置が合ったのは全388区間中Gemmaが246、Qwenが140区間。机でGemmaは48区間中40、Qwenは0。複数箱ではGemmaが9、Qwenが14区間。|
|[Qwenが見つけた物をGemmaもすべて見つけたか](questions.md#trial-overlap)|[追試・追加分析 連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](../reproduce/inventory/diagram-trials/G/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/G/calls.tsv.gz)|位置が合ったのは両方107区間、Qwenのみ33、Gemmaのみ139。位置と名前までそろうのは共通52、Qwenのみ64、Gemmaのみ122区間。|
|[3,308本の関係を出しても、なぜ正しい親子関係が残らなかったのか](questions.md#trial-edges)|[追試・追加分析 連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](../reproduce/inventory/diagram-trials/G/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/G/calls.tsv.gz)|Gemmaが出した3,308本のうち1,989本は両端とも台本の枠と対応せず、878本は片方だけ対応。相手が正しく関係の種類を誤ったのは1本。|
|[物品を見つけても、収納先の枠がなくて関係をつなげない例は多いか](questions.md#trial-parent)|[追試・追加分析 連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](../reproduce/inventory/diagram-trials/G/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/G/calls.tsv.gz)|Gemmaで物品の枠が合った延べ800件のうち798件で親の枠が対応しなかった。残る2件は机の消しゴムとUSBメモリで、どちらも関係が合わなかった。|
|[QwenとGemmaの枠にDINOの枠を追加すると、Qwenは物品を多く見つけるか](questions.md#trial-dino-q)|[追試・追加分析 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](../reproduce/inventory/diagram-trials/verifyQ/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)|位置一致は244から245、名前まで一致は178から147に変わった。倉庫ラックでは名前が26から0、多段収納は19から21。|
|[DINOの枠は何枚で増え、Qwenは物品と親の枠を残せたか](questions.md#trial-choices-q)|[追試・追加分析 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](../reproduce/inventory/diagram-trials/verifyQ/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)|185枚で636枠が増えた。物品と親に重なる異なる2枠は延べ337組から369組に増え、一対一で対応したのは255から196に減った。|
|[再判定の前から物品の候補がなかったのか、Qwenが採用しなかったのか](questions.md#trial-loss-q)|[追試・追加分析 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](../reproduce/inventory/diagram-trials/verifyQ/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)|DINOだけの候補では延べ4,656件中、候補が空で946件、枠が重ならず3,597件。物品に重なる枠があっても41件で採用されなかった。|
|[Qwenの再判定で親子関係が正しくても物品名が違う例はあるか](questions.md#trial-r4-q)|[追試・追加分析 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](../reproduce/inventory/diagram-trials/verifyQ/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)|多物体の箱の白いアダプターと仮置き皿で正しい向きの inside が1件あったが、物品側も仮置き皿と呼んだ。|
|[Qwenの出力が4,096トークンより短いのに打ち切られたのはなぜか](questions.md#trial-caps-q)|[追試・追加分析 候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](../reproduce/inventory/diagram-trials/verifyQ/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/verifyQ/additional.tsv)|打ち切り21件のうち9件は入力と出力の合計が8,192トークンに達した。9件とも倉庫ラック。出力だけの上限に達したのは12件。|
|[3Dの棚、箱、部屋、机などで、最初の候補に目当ての物品が来る方式はどれか](questions.md#view-top)|[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [原表・資料](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)|120問中、元の文とI4ではGemma単体14問、DINOの候補上限12で12問、標準DINOで11問。Qwen単体は0問、DINOとQwenの併用で8問。|
|[DINOの設定や再判定で見つかる物品が増えると、検索の1位も増えるか](questions.md#view-detect)|[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [原表・資料](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)|DINOのしきい値を0.30から0.20に下げると位置が合う延べ件数は761から1,193へ増えたが、物品検索の1位正解は11から7に減った。|
|[3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか](questions.md#view-blocked)|[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [原表・資料](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)|R6は144枚中125枚が前段で止まり、各方式19枚だけ再判定できた。R3は144枚すべてに応答があり、Gemmaはそのうち59枚が形式不正。|
|[物品が1位で見つかるのに、部屋から収納先までの完全な経路が出ないのはなぜか](questions.md#view-path)|[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [原表・資料](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)|120問中117問で上位の全階層が見えるコマがあった。一方、対象の種類と経路上の全枠が正しく対応した質問は全14方式で0問。|
|[最上位の部屋を除き、机や箱などの直接の収納先だけなら分かるか](questions.md#view-parent)|[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [原表・資料](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)|1位が時点も合い、直近の親と関係まで正しかったのは一部のQwen再判定で各1問。全部が同じ机の携帯電話で、部屋までの完全一致は0問。|
|[最後に直接見えた時点と、それより前の正しい物品の画像を区別できるか](questions.md#view-last)|[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [原表・資料](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)|Gemma単体では1位で物品を当てた14問のうち、時点の条件まで満たしたのは13問。部屋の配置3で0.7秒の同じ小箱を選び、正しい60.7秒とずれた。|
|[3Dの質問で箱の中身を過不足なく返せたか。入れ子と直下を分けて調べたい](questions.md#view-contents)|[追試・追加分析 3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](../reproduce/inventory/render-v1/refine/README.md) ／ [原表・資料](../reproduce/inventory/render-v1/refine/assessments.jsonl.gz)|直下と入れ子を合わせた48問で、どの方式でも中身をすべて一致させた質問は0問。移動24問でも両端の経路が合ったものは0問。|
|[倉庫のコンテナを別方向から撮り足すと、同じ物品を何件見つけられるか](questions.md#camera-angle)|[追試・追加分析 倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](../reproduce/inventory/render-v1/refine/views/README.md) ／ [原表・資料](../reproduce/inventory/render-v1/refine/views/calls.tsv)|最後の時点の105件で、DINO標準の位置一致は29件から101件、低しきい値は31件から103件になった。|
|[多段収納では別の角度から撮ると、物品が見えても種類は分からないままか](questions.md#camera-nested)|[追試・追加分析 倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](../reproduce/inventory/render-v1/refine/views/README.md) ／ [原表・資料](../reproduce/inventory/render-v1/refine/views/calls.tsv)|最初の時点で21件中19件が元から見え、追加で全件が見えた。DINO標準で位置は15件から17件に増え、種類を要求すると0件。|
|[別の角度から撮影したのに、再判定がほとんど動かなかった条件はあるか](questions.md#camera-blocked)|[追試・追加分析 倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](../reproduce/inventory/render-v1/refine/views/README.md) ／ [原表・資料](../reproduce/inventory/render-v1/refine/views/calls.tsv)|追加54枚中、R4-G と R6 の4方式では各53枚が前段失敗で再判定に至らなかった。再判定8方式で実際の呼び出しは合計156件。|
|[連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか](questions.md#trial-matrix)|[追試・追加分析 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/verifyG/additional.tsv)|位置が合う区間はR4-Gの250、名前まで合うのはR6-noD-Qの178が最多。正しい収納先と関係はR4-Qの1区間だけで、物品名は誤り。|
|[同じ候補、同じ指示文を送ったとき、QwenとGemmaは同じ枠を採用するか](questions.md#trial-same)|[追試・追加分析 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/verifyG/additional.tsv)|DINO候補を両方が正常に処理した235コマで、783枠中359枠は共に採用、3枠はQwenのみ、417枠はGemmaのみ、4枠はどちらも不採用。|
|[Gemmaで再判定する場合、両モデルの候補にDINOを追加する効果は場面で変わるか](questions.md#trial-dino-g)|[追試・追加分析 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/verifyG/additional.tsv)|全388区間で名前の一致は136から124に減った。両方で処理できたコマでは128と124で、多物体の箱の8区間が差を広げていた。|
|[正しい収納先への辺があるのに、どの箱に入っているかを決められないことがあるか](questions.md#trial-conflict)|[追試・追加分析 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/verifyG/additional.tsv)|白いアダプターを同時に22か所に入っているとした例がある。R6-withD-Gは両端がそろった延べ167組で、親と関係が一意に正しい物品は0件。|
|[Gemmaで選び直したグラフで、後から所在や中身を検索できたか](questions.md#trial-search-g)|[追試・追加分析 合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](../reproduce/inventory/diagram-trials/verifyG/README.md) ／ [原表・資料](../reproduce/inventory/diagram-trials/verifyG/additional.tsv)|Gemmaの再判定4方式で採点できたのは80問中51〜70問。いずれも厳密一致は0問で、方式ごとに採点できた質問が異なる。|
|[連続撮影で一度でも物品を拾えた割合はどう変わるか](questions.md#series-recall)|[追試・追加分析 合成図288枚で物品を見つけるしきい値と保存枚数](../reproduce/inventory/diagram-series/README.md) ／ [原表・資料](../reproduce/inventory/diagram-series/methods.tsv)|合成図288枚で物品の位置が合ったのは、しきい値0.30で29/388区間、0.20で113/388区間。|
|[位置は合うのに消しゴムやケーブルを名前で探せないのはなぜか](questions.md#series-label)|[追試・追加分析 合成図288枚で物品を見つけるしきい値と保存枚数](../reproduce/inventory/diagram-series/README.md) ／ [原表・資料](../reproduce/inventory/diagram-series/methods.tsv)|0.20で位置が合う延べ785件のうち768件は document で、位置が合う113区間のうち108区間はその名前だけだった。|
|[何枚かだけ保存しても一瞬写る物や通常の物を拾えるか](questions.md#series-mask)|[追試・追加分析 合成図288枚で物品を見つけるしきい値と保存枚数](../reproduce/inventory/diagram-series/README.md) ／ [原表・資料](../reproduce/inventory/diagram-series/methods.tsv)|しきい値0.20では各区間の900ミリ秒の24枚で61区間、K0の72枚で94区間、全288枚で113区間の位置が合う。|
|[物品と収納先の両方を検出しても関係を誤る原因は何か](questions.md#series-parent)|[追試・追加分析 物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](../reproduce/inventory/diagram-series/LINKS.md) ／ [原表・資料](../reproduce/inventory/diagram-series/geometry.tsv)|しきい値0.20で親子の位置が合った3区間8コマでは親が容器と判定されず、正解を使って容器扱いにすると6コマで関係まで合う。|
|[関係を調べる組を減らすと、必要な親子まで消えるか](questions.md#series-prune)|[追試・追加分析 物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](../reproduce/inventory/diagram-series/LINKS.md) ／ [原表・資料](../reproduce/inventory/diagram-series/geometry.tsv)|0.20で7,982組を4,783組に絞ると、両端がある正解134件のうち124件が残る。近い3件だけでは99件。|
|[収納の一覧が空のとき、本当に空か調査が不足かを区別できるか](questions.md#series-query)|[追試・追加分析 台本の所在・中身80問で名前や履歴を補った場合の検索](../reproduce/inventory/diagram-series/SEARCH.md) ／ [原表・資料](../reproduce/inventory/diagram-series/search.tsv)|検出4条件は80問すべて不明。台本の見える情報を与えると一覧の構成員は合うが、完全に調べた証拠が欠ける。|
|[正しい名前を補うだけで、どこにいつあったかまで探せるか](questions.md#series-route)|[追試・追加分析 台本の所在・中身80問で名前や履歴を補った場合の検索](../reproduce/inventory/diagram-series/SEARCH.md) ／ [原表・資料](../reproduce/inventory/diagram-series/search.tsv)|0.20で正解IDと表示名と種別を補うと、所在48問のうち19問で先頭の物品、12問で時点が合い、経路が合うのは0問。|
|[どのコマを保存し、どの順に検索するか](questions.md#sampling)|[実験016 実写14収録のコマ選択と DINO・Qwen・Gemma](../experiments/016/frame_mix/README.md) ／ [原表・資料](../experiments/016/frame_inputs/reports/totals.tsv)|実写14収録の6選択法と、同じ候補を4方式で並べる K2 の結果を分けて使う。|

<a id="section-5"></a>

## 比較の信頼性

|知りたいこと・比較の手順|最初の報告と原表|結果を読む手掛かり|
|---|---|---|
|[何を総当たりしていて、独立の試行はいくつか](questions.md#grid)|[追試・追加分析 グリッドサーチの組み合わせ数と実処理数](../reproduce/inventory/WORKLOAD.md) ／ [原表・資料](../reproduce/inventory/budget-20261226-1302.json)|C02は2モデル×初回分割2通り×再分割3段階×各6方式で72条件。6枚で432件のグラフ処理。|
|[別の写真でも再現する効果はどれか](questions.md#generalize)|[実験015 独立60枚で DINO の候補置換と追加を検証](../experiments/015/replication/INDEPENDENT.md) ／ [原表・資料](../experiments/015/replication/reports/test/contrasts.tsv)|015独立60枚、016収納用品の別60枚、WISDOM別20配置、別25動画を使い分ける。|
|[静止画38枚のどこでモデルを呼び、どこは以前の結果を使ったか](questions.md#still-requests)|[追試・追加分析 静止画38枚で再利用した判定と追加で実行した要求の区別](../reproduce/inventory/public-stills/refine/service/README.md) ／ [原表・資料](../reproduce/inventory/public-stills/refine/service/calls.tsv.gz)|VLMの456件のうち232件は以前の記録。追加した224件のうち139件でモデルに要求し、85件は前段の失敗。|
|[モデル起動のほかに、上限まで続く生成に何秒かかったか](questions.md#reply-time)|[追試・追加分析 実験016の17実行で応答の生成と上限到達に使った時間](../reproduce/inventory/response-time/README.md) ／ [原表・資料](../reproduce/inventory/response-time/total.tsv)|17実行の2,705応答で、上限到達323件に使った時間は19,559.90秒、全応答時間の51.4%。受付を待ったのは66起動で384.69秒。|
|[説明文とグラフでどちらの処理に時間がかかるか](questions.md#reply-mode)|[追試・追加分析 実験016の17実行で応答の生成と上限到達に使った時間](../reproduce/inventory/response-time/README.md) ／ [原表・資料](../reproduce/inventory/response-time/total.tsv)|同じ424枚で、Qwenの説明文とグラフの両方で上限到達が応答時間の約9割。Gemmaのグラフでは形式不正も約2,953秒。|
|[QwenとGemmaのモデル起動待ちは、長い実験のどれくらいを占めるか](questions.md#server-load)|[追試・追加分析 QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](../reproduce/inventory/server-times/README.md) ／ [原表・資料](../reproduce/inventory/server-times/duration.tsv)|箱の8枚の処理までのGPU設定268起動で待ち時間の割合は0.1552%。1分未満の53回では13.0862%、1時間以上の35回では0.0274%。|
|[GPUは推論中にどれくらい使われ、どこに観測の空白があるか](questions.md#gpu-use)|[追試・追加分析 QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](../reproduce/inventory/server-times/README.md) ／ [原表・資料](../reproduce/inventory/server-times/duration.tsv)|GPU設定268起動のうち207回で受付開始後の176,962標本があり、平均87.174%。0%は518標本、記録のない61起動は集計から除外。|
|[QwenとGemmaを交代するとき、次の起動までどれくらい間が空くか](questions.md#handover)|[追試・追加分析 QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](../reproduce/inventory/server-times/README.md) ／ [原表・資料](../reproduce/inventory/server-times/duration.tsv)|同じ登録で交代した98区間の中央値は0.061秒で73区間が5秒未満。全267区間のうち85区間でGPU標本があり、検出工程も記録された。|
|[長い動画のDINO処理はモデルの読み直しで遅くなっているか](questions.md#detector-load)|[追試・追加分析 検出11,385回を再構成し、読み込みと実行時間を切り分ける](../reproduce/K2.md) ／ [原表・資料](../reproduce/inventory/k2-detection/timing.tsv)|TUM 1,185枚のジョブは36分7秒。読み込みは1回で1.72秒。GPU使用率は約5秒ごとに417標本、平均60.9%で0%が18標本。|
|[各時刻でのCPUの検索計算は重みの読み込みに時間を使ったか](questions.md#encoder-load)|[追試・追加分析 98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](../reproduce/DEADLINE_ALL.md) ／ [原表・資料](../reproduce/inventory/deadlines/cost.tsv)|14収録・98試行でCPUの符号化要求時間の合計に占めるE5とSigLIPの読み込みは約1.87%。|
|[同じ画像や文の計算をどれだけ繰り返しているか](questions.md#encoder-cache)|[追試・追加分析 98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](../reproduce/DEADLINE_ALL.md) ／ [原表・資料](../reproduce/inventory/deadlines/cost.tsv)|同じ収録内で入力と設定をそろえると、画像の延べ51,680件中37,222件は以前に符号化した切り出しと同一。|
|[同じ入力のベクトルを最初の値に置き換えると、順位や先頭が変わるか](questions.md#encoder-order)|[追試・追加分析 98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](../reproduce/DEADLINE_ALL.md) ／ [原表・資料](../reproduce/inventory/deadlines/cost.tsv)|同じ候補を並べた延べ15,680列で順位が変わったのは26列、先頭が変わったのは0列。|
|[計算したベクトルを再利用すると上位3件の並びまで変わるか](questions.md#encoder-top3)|[追試・追加分析 98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](../reproduce/DEADLINE_ALL.md) ／ [原表・資料](../reproduce/inventory/deadlines/cost.tsv)|文、画像、統合の11,760列はすべて3件以上あり、上位3件の順序は変わらなかった。最も上の変化は画像で4位、統合で13位。|
|[保存済みの検索順位をCPUで最初から符号化し直して再現できるか](questions.md#encoder-repeat)|[追試・追加分析 動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](../reproduce/DEADLINES.md) ／ [原表・資料](../reproduce/inventory/deadlines/repeat.tsv)|箱の4.741秒時点の2条件で、132ベクトルと320列の全順序が一致した。|
|[同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](questions.md#cost)|[実験015 方式ごとに個別起動した時間と再現性](../experiments/015/timing/test.md) ／ [原表・資料](../experiments/015/timing/test.json)|015の独立計時は5方式中4方式が有効。016には日用品の時刻台帳と要求ごとの費用がある。|
|[まだ結論を出せない部分と、残りの試験はどれか](questions.md#gaps)|[全体 完了した範囲と速報](../experiments/PROGRESS.md) ／ [原表・資料](../experiments/development-01.txt)|進捗を起点に015と016の条件台帳、未審査、独立の現物台帳、時刻不足の試行を点検。|
|[最初から現在まで問いと評価方法はどう変わったか](questions.md#history)|[実験001 Qwen 2B・4B、RelTR、PGSG、DINO の出発点](../experiments/001/RESULTS.md) ／ [原表・資料](../experiments/001/results/model-sources.json)|001の予備試験、002の失敗調査、003〜014の同じ実写40枚、015の独立試験、016の所在探索の順にたどる。|
|[GitHubからどの範囲を追試できるか](questions.md#replay)|[追試・追加分析 取得する ZIP と最小構成を選ぶ](../reproduce/ARCHIVES.md) ／ [原表・資料](../reproduce/assets.json)|集計だけならGitの表から、保存応答の照合はZIPから、再推論はCPUの1枚または個別手順から始める。|
|[同じ写真や切り出しを別の実験で何度使っているか](questions.md#reuse)|[実験011 個数だけ指定して切り出し画像を自由記述](../experiments/011/RESULTS.md) ／ [原表・資料](../experiments/011/analysis.json)|011と012の記述は各342行で、同じ225種類の切り出しに対応。003と015の開発40枚も共通。|

<a id="series"></a>

## 実験番号から探す

|実験と関連資料|最初の参照先|項目|文書|Gitファイル|
|---|---|---:|---:|---:|
|[全体](series/experiments.md)|[完了した範囲と速報](../experiments/PROGRESS.md)|2|7|14|
|[実験001](series/001.md)|[Qwen 2B・4B、RelTR、PGSG、DINO の出発点](../experiments/001/RESULTS.md)|1|7|387|
|[実験002](series/002.md)|[有効な出力を形式判定で落としていないか](../experiments/002/FAILURE_ANALYSIS.md)|1|3|61|
|[実験003](series/003.md)|[実写40枚で物体と有向関係を照合する基準](../experiments/003/RESULTS.md)|1|4|413|
|[実験004](series/004.md)|[候補の取りこぼしと関係の失敗を切り分ける](../experiments/004/RESULTS.md)|1|2|472|
|[実験005](series/005.md)|[枠・ラベル・数値座標の渡し方](../experiments/005/RESULTS.md)|1|2|410|
|[実験006](series/006.md)|[候補を2件に揃えた枠の表示と重なり](../experiments/006/RESULTS.md)|1|2|572|
|[実験007](series/007.md)|[Qwen4 35B Q2_K と Qwen3-VL 4B Q4_K_M](../experiments/007/RESULTS.md)|1|2|155|
|[実験008](series/008.md)|[全景と2〜4物体の切り出し](../experiments/008/RESULTS.md)|1|2|3,041|
|[実験009](series/009.md)|[関係列挙と述語・方向別の質問](../experiments/009/RESULTS.md)|1|3|6,853|
|[実験010](series/010.md)|[ID順、正逆方向、質問表現による偏り](../experiments/010/RESULTS.md)|1|2|730|
|[実験011](series/011.md)|[個数だけ指定して切り出し画像を自由記述](../experiments/011/RESULTS.md)|1|3|1,386|
|[実験012](series/012.md)|[同じ切り出しを物体数の指定なしで記述](../experiments/012/RESULTS.md)|1|3|1,045|
|[実験013](series/013.md)|[Gemma 4 E4B・Qwen・DINO の枠を比較](../experiments/013/RESULTS.md)|1|2|145|
|[実験014](series/014.md)|[Qwen と Gemma で記述・抽出・直接判定を分担](../experiments/014/RESULTS_v2.md)|2|4|10,465|
|[実験015](series/015.md)|[静止画36条件と追加試験の読み方](../experiments/015/RESULTS.md)|26|82|651|
|[実験016](series/016.md)|[連続撮影から物品・時刻・収納先を探す](../experiments/016/RESULTS.md)|95|350|4,722|
|[追試・追加分析](series/reproduce.md)|[取得する ZIP と最小構成を選ぶ](../reproduce/ARCHIVES.md)|76|157|1,492|

## 収録範囲

[収録した版 8b604cb4](https://github.com/TakashiSasaki/SceneGraph/tree/8b604cb40d13bfe1993c693a9cae3f3e9065d59d) の `experiments/` と `reproduce/` の全 33,014 ファイル、うち 637 文書。[分析用の表・資料](tables.tsv)は 1166 件です。公開データは [188 個の ZIP](packages.tsv) と、[実行集計の所在](runs.tsv)を照合しています。

これは指定版の索引です。進行中の実験は実行ファイルが存在しても採点が終わっているとは限りません。条件台帳は[過去の固定版](../reproduce/inventory/README.md)を保持し、[実行記録の版](versions.md)で同じ設定の時点差、手元の集計、公開済みの別形式の履歴を区別します。解析の再現には [収録方法と検算](METHOD.md) を参照してください。
