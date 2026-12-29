# 分析に使う証拠から選ぶ

[総目次](README.md) ｜ [問い別の手順](questions.md) ｜ [比較表と列](examples.md) ｜ [抽出コマンド付きの一覧](basis.tsv)

たとえば、DINOの追加で関係を正しく拾えたかは[同じ60枚の比較](examples.md#add)、物品を正しく選べたかは[正例枠のある42問](examples.md#rank-photo)、撮影履歴から候補が増えたかは[中央の1枚と動画](examples.md#single-history)で調べます。候補が増えても、目的の物品をより多く見つけたとは限りません。

分類は各問いで**最初に抽出する例**に付けています。一つの研究に異なる種類の判定を含むときは、問いを開き関連資料まで確認してください。動画から1枚だけ使う比較は静止画に含めます。表の行数は写真、質問、独立した場面の数とは限りません。

[指定した関係（10）](#basis-1) ｜ [物品の枠と不在（14）](#basis-2) ｜ [所在の設問（12）](#basis-3) ｜ [時刻・個体・動作（6）](#basis-4) ｜ [合成の台本（39）](#basis-5) ｜ [出力の挙動（83）](#basis-6) ｜ [処理時間（9）](#basis-7) ｜ [計画と来歴（7）](#basis-8)

<a id="basis-1"></a>

## 指定した関係

一般写真で注釈された一つの正例を起点に、物体の両端、向き、指定関係を追います。未注釈の他の辺は採点していません。

|入力・問い|何をそろえるか|何を見るか|抽出例|
|---|---|---|---|
|静止画　[静止画1枚から作ったシーングラフを何で比較するか](questions.md#still)|一般画像ごとの指定正例1件|両端が見つかったか、向きまで合うかを開発と独立で分ける。|[4行](examples.md#still)|
|静止画　[Qwen 単体のどの作り方を比べるか](questions.md#qwen)|独立60枚の同じ正例|候補の出し方で両端の回収と指定関係がどう変わるかを見る。|[7行](examples.md#qwen)|
|静止画　[Gemma 単体で枠と関係のどちらに改善の余地があるか](questions.md#gemma)|独立60枚の同じ正例|物体の欠落、関係の欠落、生成の失敗を区別する。|[7行](examples.md#gemma)|
|静止画　[Grounding DINO 単独で何が分かるか](questions.md#dino)|開発40枚の指定物体80件|片側の検出と両端の検出を比べる。辺は別の判断を要する。|[12行](examples.md#dino)|
|静止画　[DINO を足すと Qwen や Gemma の何が改善するか](questions.md#add)|同じ独立60枚、事前指定した4対|追加で拾えた画像と失った画像を両端・指定関係で分ける。|[4行](examples.md#add)|
|静止画　[Qwen と Gemma のどちらが説明を書き、どちらが辺を選ぶべきか](questions.md#relay)|開発40枚、固定した候補の組|説明側と判断側を入れ替え、同じ指定関係の回収を調べる。|[12行](examples.md#relay)|
|静止画　[親子や主語・目的語が逆になる原因は何か](questions.md#direction)|開発40枚の同じ向き付き正例|候補を固定し、正方向の増減と逆方向の増減を別々に数える。|[4行](examples.md#direction)|
|静止画　[全景、切り出し、描画枠、数値座標のどれを渡すか](questions.md#input)|同じ画像の対象と候補数|画像の見せ方を変え、両端の有無と対象関係を確認する。|[4行](examples.md#input)|
|静止画　[小物や隠れた物に拡大やタイル分割は効くか](questions.md#tiles)|独立60枚の指定物体の両端|分割で両端が揃う写真と候補の組数がどう変わるかを見る。|[7行](examples.md#tiles)|
|静止画　[別の写真でも再現する効果はどれか](questions.md#generalize)|開発40枚と別の60枚で同じ条件対|条件間の差を画像群ごとに求め、符号と不確かさを比べる。|[4行](examples.md#generalize)|

<a id="basis-2"></a>

## 物品の枠と不在

対象の枠、名称、明示的な不在ラベルを使い分けます。枠を付けていない領域の物が存在しないとは限りません。

|入力・問い|何をそろえるか|何を見るか|抽出例|
|---|---|---|---|
|静止画　[箱に多数の物が重なっていても、何個どこにあるか](questions.md#crowded)|同じ配置の各個体と写真単位の個数|枠の一対一照合と、総数が合う写真の数を分ける。|[9行](examples.md#crowded)|
|静止画　[倉庫のコンテナと中身をどこまで記録できるか](questions.md#warehouse)|同じ6枚の容器の注釈枠|外枠と種類を照合する。内部の在庫は別の課題で調べる。|[12行](examples.md#warehouse)|
|静止画　[余計な物体や誤った関係をどこまで測れるか](questions.md#negatives)|明示的に不在とされた画像と種類の組|不在の種類を出した数を、注釈がない候補と切り離す。|[10行](examples.md#negatives)|
|静止画　[DINO に何語ずつ、どの名前で聞くか](questions.md#dino-words)|収納写真56枚の指定した種類|語彙の渡し方で検出と既知の不在への応答を比べる。|[12行](examples.md#dino-words)|
|静止画　[物の位置は合うのに名前で見つからないのはなぜか](questions.md#detect-name)|日用品24枚の可視物体120件|位置、一般名、商品を特定する語を段階ごとに照合する。|[14行](examples.md#detect-name)|
|静止画　[名前を出せない物と、位置を見落とした物を分けられるか](questions.md#fixed-words)|注釈のある626枠のうち語彙内の268枠|対象を固定し、位置を拾える場合と名前も合う場合を分ける。|[13行](examples.md#fixed-words)|
|静止画　[DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか](questions.md#refine-photo)|同じ静止画での物品の位置と名前、検索結果|位置、名前、検索順位、不在での回答を別々に読む。|[23行](examples.md#refine-photo)|
|静止画　[QwenとGemmaの1位一致数が同じなら、同じ物品を見つけたのか](questions.md#refine-split)|2モデルで同じ物品名を尋ねる|合計で差し引きゼロでも、異なる質問で当たったかを確認する。|[42行](examples.md#refine-split)|
|静止画　[写真を1枚外すだけで、方式間の差の向きは変わるか](questions.md#still-robust)|注釈がある写真を単位とする対応比較|合計、写真の等重み平均、1枚ずつ除いた差の幅を比べる。|[6行](examples.md#still-robust)|
|静止画　[探す物品は、候補の提案、採否、改名、親の競合のどこで消えたか](questions.md#refine-drop)|注釈された626枠から候補へ逆引き|同一の正解枠を二重に数えず失敗段階を切り分ける。|[8行](examples.md#refine-drop)|
|静止画　[机の名前と枠が残っているのに検索できないのはなぜか](questions.md#refine-parents)|同じノードと名前で親候補だけを変更|検索の改善と不在での誤答をともに数える。|[6行](examples.md#refine-parents)|
|静止画　[1枚の写真で検出を増やすと「どこ」の1位は増えるか](questions.md#rank-photo)|同一写真で正例枠のある42問|先頭、上位3件、全候補のどこに正例の枠が入るかを比べる。|[11行](examples.md#rank-photo)|
|静止画　[正例の枠が残っているのに「本」が26位になった理由は何か](questions.md#tie-order)|先頭が正例枠から外れた6問|同じ候補が残るか、先頭と同点かを調べる。選んだ失敗例に限る。|[6行](examples.md#tie-order)|
|静止画　[見えていない物や存在しない物への誤案内を防げるか](questions.md#absent)|正例のある42問と不在の12問|正例の回収と、不在と分かる場面で回答を控えた数を分ける。|[10行](examples.md#absent)|

<a id="basis-3"></a>

## 所在の設問

写真と質問に指定した物品、相手、場所を照合します。実写では指定された範囲だけを評価し、合成と分けて読みます。

|入力・問い|何をそろえるか|何を見るか|抽出例|
|---|---|---|---|
|静止画　[棚の何段目にどの瓶や容器があるか](questions.md#shelf)|写真ごとの指定物品と棚板|物品の順位、段との関係、指定経路の順に一致を見る。|[78行](examples.md#shelf)|
|静止画　[部屋のどこに何があり、移動したか](questions.md#room)|写真ごとの対象と家具|場所を示す関係を照合する。移動は別の時系列で調べる。|[78行](examples.md#room)|
|静止画　[雑多な机の上の小物を個別に見つけられるか](questions.md#desk)|同じ質問の小物と机|先頭に来るか、どの机か、経路が合うかを分ける。|[78行](examples.md#desk)|
|静止画　[本棚で書名、巻号、右隣の本まで探せるか](questions.md#books)|書籍やケースの質問と指定位置|正しい写真を選べても、違う巻に枠を出す例を数える。|[13行](examples.md#books)|
|静止画　[どの箱に何が入っているか、似た箱を区別できるか](questions.md#boxes)|同じ物品と直接の親箱|提示する候補の数を揃えて親箱の選び方を比べる。|[13行](examples.md#boxes)|
|静止画　[3モデル全7通りで物品と収納先を両方見つけられるか](questions.md#all-models)|実写16問の物品と相手|単体3通りと併用4通りで両端の検出と同時提示を比べる。|[7行](examples.md#all-models)|
|静止画　[関係を全ペアに聞かずに計算を減らせるか](questions.md#budget)|実写16枚の参照関係47本|候補を減らしたときに両端、正方向、案内が残るかを見る。|[5行](examples.md#budget)|
|静止画　[箱や棚の中身が一覧に出ないのは、どの段階で失敗したからか](questions.md#contents)|同じ画像と同じ収納先で位置を対応付けた物品|両端の枠があるのに指定収納先へ結べない例を探す。|[10行](examples.md#contents)|
|静止画　[物品と箱の枠が全部そろっても一覧が間違うのはなぜか](questions.md#inventory-edge)|同じ箱と中身を指した12組の枠|向きが合う関係、逆向きだけの関係、別の相手への接続を分ける。|[12行](examples.md#inventory-edge)|
|静止画　[閉じたコンテナを見て中身を断定しなかったのか、容器自体を見逃したのか](questions.md#opaque)|中身を確認できない指定容器の同じ2問|容器の枠を見つけられた場合だけ、直接の中身の主張があったか判定する。|[2行](examples.md#opaque)|
|静止画　[候補を複数提示すると正解が増えるか、誤案内が増えるか](questions.md#guide)|実写16問の物品と指定経路|候補の上限を変え、正しい親の案内、保留、誤案内を分ける。|[8行](examples.md#guide)|
|静止画　[写真を指定せずに日本語で過去の写真を探せるか](questions.md#image-search)|実写の16問と横断検索する写真群|目的の写真と、その中の正しい物品がそれぞれ何位かを見る。|[13行](examples.md#image-search)|

<a id="basis-4"></a>

## 時刻・個体・動作

動画の参考時刻、個体の対応、動作を照合します。参照の作り方は個別の手順を確認し、現在地と最後の直接観測を区別します。

|入力・問い|何をそろえるか|何を見るか|抽出例|
|---|---|---|---|
|動画　[連続動画を日本語で探すと、元の場面に戻れるか](questions.md#frame-search)|11動画の36問と選定した参考時刻|時間差と上位何件で届くかを見る。参考時刻はAIによる選定。|[6行](examples.md#frame-search)|
|動画　[最後に見た時刻と、その時の位置を同時に当てられるか](questions.md#last-seen)|別の25動画で注釈のある68問|最後の観測が時刻と位置の両方で一致するかを比べる。|[3行](examples.md#last-seen)|
|動画　[箱を閉じて運んだ後、物品の履歴を復元できるか](questions.md#close)|収納5収録の時刻を指定した15問|物品が直接見えるコマを照合し、その後の運搬を区別する。|[18行](examples.md#close)|
|動画　[収納、取り出し、入れたふりを区別できるか](questions.md#action)|開発25動画の指定された動作|入れる、出す、ふりの各動作と、最後の出し入れを照合する。|[6行](examples.md#action)|
|動画　[カメラが動いた後も同じ個体として追跡できるか](questions.md#track)|同じ物品を含む2コマの組|両端を検出できた場合に同じ物品を結ぶか、別の個体を結ぶかを見る。|[4行](examples.md#track)|
|動画　[箱を開けている動画を横断し、どの包みだったか探せるか](questions.md#unbox)|開封3動画の9問と参考コマ|時刻を知らせずに、正しい収録の参考時刻付近に届くかを見る。|[7行](examples.md#unbox)|

<a id="basis-5"></a>

## 合成の台本

配置と関係が既知の入力を使います。検出を含む評価と、両端を与えたときの評価では比較できる段階が異なります。

|入力・問い|何をそろえるか|何を見るか|抽出例|
|---|---|---|---|
|静止画　[多段の入れ子で物品から内箱・外箱までたどれるか](questions.md#nested)|同じ場面にある直接辺と2段の経路|一段ごとの正方向と経路全体を分け、未完成のグラフも残す。|[8行](examples.md#nested)|
|静止画　[8場面の合成図で物品の位置・名前・収納先のどこまで合うか](questions.md#diagram-items)|合成図8枚に描いた194物品|位置、種類、親も検出できたかを照合する。|[16行](examples.md#diagram-items)|
|静止画　[箱と中身が両方見つかっても矢印が逆になるか](questions.md#diagram-arrow)|合成図の物品と指定した親|両端で別々の枠を拾えた組の正方向と逆方向を照合する。|[3行](examples.md#diagram-arrow)|
|静止画　[物品と親箱は同じ質問に提示されていたか](questions.md#pool)|両端の検出に成功した物品と親|並べ替えた選択肢に親を含められるかを見る。選択の成否は別。|[10行](examples.md#pool)|
|動画　[合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか](questions.md#trial-q)|12コマ中1回以上、物品の枠と名前、親が合った区間|親子両方の枠があることと、関係が合うことを分ける。|[9行](examples.md#trial-q)|
|動画　[DINOとQwenは合成図で同じ物品を見つけているか](questions.md#trial-pair)|正常に記録できたコマが同じ場合と全ての場合|どちらが単独で発見したか、同じ条件にそろえても差が出るかを調べる。|[6行](examples.md#trial-pair)|
|動画　[説明文に物品名が含まれることと、特定の場所を指せることはどの程度違うか](questions.md#trial-words)|コマごとの物品名と台本を照合|説明文における言及と物体検出を別々に数える。|[9行](examples.md#trial-words)|
|動画　[検索で一致しなかったのは、必要なコマの処理失敗が原因か](questions.md#trial-gate)|両方式とも採点できた質問とできなかった質問|採点できる証拠の不足と検索失敗を分ける。|[11行](examples.md#trial-gate)|
|動画　[同じ288枚でGemmaとQwenのどちらがどの場面の物品を拾えたか](questions.md#trial-g)|12コマ中で1枚でも物体を拾えた区間|同じ物品と撮影回に絞り、場面により差が逆転するか調べる。|[9行](examples.md#trial-g)|
|動画　[Qwenが見つけた物をGemmaもすべて見つけたか](questions.md#trial-overlap)|物品と撮影回の一致と入れ替わり|同じ方式だけが拾い続けるか、方式ごとに拾える対象が違うかを見る。|[6行](examples.md#trial-overlap)|
|動画　[3,308本の関係を出しても、なぜ正しい親子関係が残らなかったのか](questions.md#trial-edges)|同一コマで出力した関係1本|親を指せない原因を、枠の不足、相手、向き、関係の種類に分ける。|[9行](examples.md#trial-edges)|
|動画　[物品を見つけても、収納先の枠がなくて関係をつなげない例は多いか](questions.md#trial-parent)|必要な物品と親の組を各コマで確認|物品の検出不足、親の検出不足、予測した関係の誤りを区別する。|[9行](examples.md#trial-parent)|
|動画　[QwenとGemmaの枠にDINOの枠を追加すると、Qwenは物品を多く見つけるか](questions.md#trial-dino-q)|見える同じ物品と撮影回を1区間|同じ区間で名前と位置が一致したかを全コマと共通コマで比較する。|[9行](examples.md#trial-dino-q)|
|動画　[DINOの枠は何枚で増え、Qwenは物品と親の枠を残せたか](questions.md#trial-choices-q)|同じコマと物品の組|入力候補の増加と最終的な枠の対応、関係の正解を比較する。|[4行](examples.md#trial-choices-q)|
|動画　[再判定の前から物品の候補がなかったのか、Qwenが採用しなかったのか](questions.md#trial-loss-q)|見える物品1点と1コマの組|最初の見落としを候補作成、生成、採否、割当、名前に分ける。|[4行](examples.md#trial-loss-q)|
|動画　[Qwenの再判定で親子関係が正しくても物品名が違う例はあるか](questions.md#trial-r4-q)|同じ物品と撮影回|親子の枠と関係を区別し、正しい関係に対する物品名を確認する。|[9行](examples.md#trial-r4-q)|
|動画　[Qwenの出力が4,096トークンより短いのに打ち切られたのはなぜか](questions.md#trial-caps-q)|実際に返答があった1回の生成|入力長と出力長から打ち切りの種類と時間を集計する。|[4行](examples.md#trial-caps-q)|
|動画　[3Dの棚、箱、部屋、机などで、最初の候補に目当ての物品が来る方式はどれか](questions.md#view-top)|同じ物品の質問と質問時点|全14方式の候補、対象、時刻、経路の一致を段階ごとに確認する。|[14行](examples.md#view-top)|
|動画　[DINOの設定や再判定で見つかる物品が増えると、検索の1位も増えるか](questions.md#view-detect)|物品とコマの組|検出の位置一致と、別分母の検索順位を比較する。|[14行](examples.md#view-detect)|
|動画　[3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか](questions.md#view-blocked)|同じ入力画像と再判定方式|呼び出しの可否と結果の有効性を区別する。|[8行](examples.md#view-blocked)|
|動画　[物品が1位で見つかるのに、部屋から収納先までの完全な経路が出ないのはなぜか](questions.md#view-path)|同じ質問と同時に写った対象と祖先|検索前の物体検出と経路の対応、順位による損失を分ける。|[14行](examples.md#view-path)|
|動画　[最上位の部屋を除き、机や箱などの直接の収納先だけなら分かるか](questions.md#view-parent)|1位で返した候補の物品と経路|直近の収納関係、部屋を除く経路、完全な経路の一致を比べる。|[14行](examples.md#view-parent)|
|動画　[最後に直接見えた時点と、それより前の正しい物品の画像を区別できるか](questions.md#view-last)|最後に見えた時点を求める質問と候補画像|同じ物を見つけても時刻が合わない例を識別する。|[9行](examples.md#view-last)|
|動画　[3Dの質問で箱の中身を過不足なく返せたか。入れ子と直下を分けて調べたい](questions.md#view-contents)|同じ収納先の質問と時点|収納先と中身の全件がそろったかを判定する。|[14行](examples.md#view-contents)|
|動画　[倉庫のコンテナを別方向から撮り足すと、同じ物品を何件見つけられるか](questions.md#camera-angle)|同じ倉庫、時点、物品|元の画像と全画像での一致数を比較する。|[14行](examples.md#camera-angle)|
|動画　[多段収納では別の角度から撮ると、物品が見えても種類は分からないままか](questions.md#camera-nested)|多段収納の同じ物品と時点|元のコマと追加コマの画素、位置、種類の変化を分ける。|[14行](examples.md#camera-nested)|
|動画　[別の角度から撮影したのに、再判定がほとんど動かなかった条件はあるか](questions.md#camera-blocked)|追加した同じコマと再判定条件|実際の呼び出しと実行前に止まった件数を比較する。|[8行](examples.md#camera-blocked)|
|動画　[連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか](questions.md#trial-matrix)|同じ物品と撮影回の組|発見、識別、収納先の特定に向く方式が同じかを比較する。|[14行](examples.md#trial-matrix)|
|動画　[同じ候補、同じ指示文を送ったとき、QwenとGemmaは同じ枠を採用するか](questions.md#trial-same)|両モデルに共通する同じ候補IDとコマ|候補の採否と名前・関係の一致を比べる。|[3行](examples.md#trial-same)|
|動画　[Gemmaで再判定する場合、両モデルの候補にDINOを追加する効果は場面で変わるか](questions.md#trial-dino-g)|同じ物品と撮影回を1区間|DINOの追加前後で名前が合う区間の差を全体と共通コマで比較する。|[9行](examples.md#trial-dino-g)|
|動画　[正しい収納先への辺があるのに、どの箱に入っているかを決められないことがあるか](questions.md#trial-conflict)|親が必要な物品とコマ|正しい辺の存在と、正しい相手・向き・種類が一意に定まることを区別する。|[9行](examples.md#trial-conflict)|
|動画　[Gemmaで選び直したグラフで、後から所在や中身を検索できたか](questions.md#trial-search-g)|同じ質問時点と日本語の質問|正解、不明、必要なコマに結果がない場合を分ける。|[18行](examples.md#trial-search-g)|
|動画　[連続撮影で一度でも物品を拾えた割合はどう変わるか](questions.md#series-recall)|見える物品と区間の388組|1コマ以上で位置が合った区間数を比べる。|[9行](examples.md#series-recall)|
|動画　[位置は合うのに消しゴムやケーブルを名前で探せないのはなぜか](questions.md#series-label)|しきい値0.20の同一コマの物品と枠|検出語と台本上の名前の偏りを確認する。|[4行](examples.md#series-label)|
|動画　[何枚かだけ保存しても一瞬写る物や通常の物を拾えるか](questions.md#series-mask)|同じ388区間と短く現れる24枚のタグ|保存後の位置一致とタグの露出を比較する。|[7行](examples.md#series-mask)|
|動画　[物品と収納先の両方を検出しても関係を誤る原因は何か](questions.md#series-parent)|同じ物品と直接の親の両端があるコマ|親の種類だけを直し、必要な関係を出せるか確かめる。|[8行](examples.md#series-parent)|
|動画　[関係を調べる組を減らすと、必要な親子まで消えるか](questions.md#series-prune)|0.20の全288枚で正解となる親子延べ5,760件|両端が拾えた関係の取り逃しを測る。|[1行](examples.md#series-prune)|
|動画　[収納の一覧が空のとき、本当に空か調査が不足かを区別できるか](questions.md#series-query)|各場面10問、8場面で80問|所在、直下、全階層、遮蔽、不在を区別する。|[6行](examples.md#series-query)|
|動画　[正しい名前を補うだけで、どこにいつあったかまで探せるか](questions.md#series-route)|所在48問に対する検出4条件と3段階の補足|物品ID、時点、経路、根拠の一致をそれぞれ比べる。|[12行](examples.md#series-route)|

<a id="basis-6"></a>

## 出力の挙動

候補、順位、形式や検出枠の変化を比べます。この抽出だけでは実際の物品や所在の正誤は決まりません。

|入力・問い|何をそろえるか|何を見るか|抽出例|
|---|---|---|---|
|静止画　[同じ写真で説明文と直接生成のどちらから探せるか](questions.md#direct-photo)|同じ写真への説明文と直接生成したグラフ|生成完了、空出力、検索できる候補を順に数える。|[16行](examples.md#direct-photo)|
|静止画　[自由記述で物体数の指定や形式制約は必要か](questions.md#open-caption)|同じ切り出しへの指示の対|物体数を指定したときの完了率と処理時間を比べる。|[5行](examples.md#open-caption)|
|横断　[Qwen、Gemma、DINO単体を同じ424枚で比較するとどれが空になるか](questions.md#graph-base)|原画が同じ424枚|出力形式が通った画像、物体、関係を出した画像を比較する。|[6行](examples.md#graph-base)|
|横断　[どの段階でDINOの枠を渡すと関係のある画像が増えるか](questions.md#graph-full)|併用まで記録した同じ211枚|候補の渡し方別に関係を出した画像と失敗した段階を見る。|[14行](examples.md#graph-full)|
|横断　[同じ検出枠をQwenとGemmaに渡すと、片方だけが関係を出すのは何枚か](questions.md#graph-shared)|同じ211枚の検出枠と再判定器|形式、物体、関係の各段階で両者の重なりを調べる。|[3行](examples.md#graph-shared)|
|横断　[QwenとGemma両方の候補に検出枠も加えると、どんな変化が起きるか](questions.md#graph-recheck)|同じ211枚、両モデルの候補と最終判定を固定|検出器の候補追加と出力の変化を画像単位に対応させる。|[3行](examples.md#graph-recheck)|
|静止画　[検出枠が増えたとき、別名の枠はどの程度重なるか](questions.md#alias-box)|各写真で名前の異なる予測枠|枠の重複を調べる。現物が幾つあるかは判定できない。|[6行](examples.md#alias-box)|
|動画　[自己関係16件を待つ判定は、後続のコマでも物体を残せるか](questions.md#limit-transfer)|連番の自己関係が16件続いたときの警報|分けておいた後半での見逃しと、物体が残るのに止めてしまう枚数。|[3行](examples.md#limit-transfer)|
|動画　[物体IDがすべて異なっていても、同じ物体を書き続けていないか](questions.md#limit-objects)|同じコマの物体IDとその他の5項目|正常終了と上限到達の両方で、同じ位置・属性を繰り返す出力を見つける。|[3行](examples.md#limit-objects)|
|動画　[机や戸棚の代表画像では出た物体が、同じ映像の別の時点でも記録されるか](questions.md#tum-q-new)|同じ映像の代表コマ以外|追加した画像に対するQwenの直接生成を確認する。|[2行](examples.md#tum-q-new)|
|動画　[入力画像の画素が違うのに同じグラフ本文を返すことがあるか](questions.md#tum-q-body)|同一収録で同じグラフ本文になったコマ|異なる画素と同じ出力が併存するかを見る。|[6行](examples.md#tum-q-body)|
|動画　[同じコマのDINOとQwenで、同じ位置の枠に同じ名前を付けるか](questions.md#tum-q-align)|同一画像で位置を合わせた両方式の枠|位置だけ、名前も合った組、片方しか出なかったコマを調べる。|[6行](examples.md#tum-q-align)|
|動画　[実写の連続画像で反復警報を使うと、どの出力を早く止め過ぎるか](questions.md#tum-q-alert)|同じ応答で検知位置と最終結果|検知、見逃し、物体のある有効なグラフを失う場合を数える。|[4行](examples.md#tum-q-alert)|
|動画　[DINOとQwenの名称が合わないのは、候補の選び方や照会語の影響か](questions.md#tum-q-names)|物体のある207枚でQwenが出した362枠|位置による対応、名称の候補数、固定語彙の範囲を確認する。|[2行](examples.md#tum-q-names)|
|動画　[Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か](questions.md#tum-q-end)|全6収録でのQwenの直接生成|停止した原因と、長くなった原因を別々に確認する。|[3行](examples.md#tum-q-end)|
|動画　[冒頭で同じ形の自己関係が何件続いたら、物体を失わずに反復を検知できたか](questions.md#tum-q-rules)|実写1,185枚での反復の検知時点|必要な物体を失わずに打ち切りを予測できたか検算する。|[5行](examples.md#tum-q-rules)|
|横断　[違う画像を見せても同じグラフが返るのは、どのような応答か](questions.md#direct-shared)|同じ方式を使った別の画像|同一の応答が空、物体あり、生成途中のどれかを比べる。|[4行](examples.md#direct-shared)|
|横断　[説明文は返ってもグラフに物体を残せない画像は、同じ755枚で何枚あるか](questions.md#direct-pair)|同じ入力に対するグラフと説明文|同じ画像のモデル差と同じモデルでの出力の差を分ける。|[4行](examples.md#direct-pair)|
|横断　[まったく同じ画像と要求を再送したら、応答も再現されるか](questions.md#direct-repeat)|同じ画像ファイル・同じ方式の独立した呼び出し|送信内容の同一性と出力の再現を分ける。|[17行](examples.md#direct-repeat)|
|横断　[自分自身への関係を8回出した時点で止めると、有効な物体も失うか](questions.md#direct-signal)|同じ本文の途中の文字列と最終結果|打ち切りの見逃しと物体を失う誤警報を比べる。|[8行](examples.md#direct-signal)|
|動画　[512で切れたGemmaの日用品判定は、何トークンで回答を終えられたか](questions.md#cap-gemma)|Gemmaの打ち切り47件とその内訳|元の打ち切り47件について、設定以外が一致する各要求と、最終的な出力長・品名の正誤を照合する。|[3行](examples.md#cap-gemma)|
|静止画　[上限を延ばしても、Qwenが同じ文を繰り返した実例はあるか](questions.md#cap-qwen)|上限を変えたQwenの全景説明2組|全景説明のうち短い設定で打ち切られた要求を抽出し、回答の冒頭の一致と同じ文の回数を見る。|[2行](examples.md#cap-qwen)|
|横断　[QwenとGemmaの出力上限に達したら、全部がループなのか](questions.md#prior-stop-limits)|異なる755枚に対する各4条件の初回|画像ごとに各モデルの初回の説明とグラフを使い、出力上限、文脈枠、本文の反復、通常終了時の検知を別々に数える。|[4行](examples.md#prior-stop-limits)|
|横断　[同じ語句を繰り返さず、数字だけを増やし続けた出力はあるか](questions.md#prior-stop-numeric)|初回に打ち切られ、同じ語句や関係の反復が見つからない3群|従来の反復検査で見逃した応答から、同じ欄の連番と一定方向にずれる枠を選ぶ。|[3行](examples.md#prior-stop-numeric)|
|横断　[打ち切られたグラフに続きを書き足しても不合格になるものは何件か](questions.md#prior-stop-prefix)|初回の打ち切り421応答をモデル・説明かグラフか・反復の兆候で分けた7群|完成済みの物体だけを元の検査に渡し、名前、座標、物体IDなどの条件を確認する。|[7行](examples.md#prior-stop-prefix)|
|横断　[直接生成が打ち切られた画像をDINOの候補で再判定すると、物体を記録できるか](questions.md#after-cut-r3)|初回755枚のうち直接生成で上限に達した画像|画像と実行をそろえ、直接生成が途中終了したときにR3から物体や関係を得た枚数を数える。候補がない場合も比較の分母に含める。|[2行](examples.md#after-cut-r3)|
|横断　[DINOで候補を出して回答を得ても、探す品物の位置や名前は合うか](questions.md#after-cut-item)|合成図288枚中、モデルごとに直接生成が打ち切られたコマ|直接生成の打ち切り画像でDINOと再判定後の位置の一致、名前、親との関係を照合する。|[2行](examples.md#after-cut-item)|
|横断　[直接生成が途中で止まった合成図では、DINOの検出しきい値を下げると何が変わるか](questions.md#after-cut-low)|直接生成が途中で止まった合成図の同一物品|同じ合成図で検出しきい値を変え、位置が一致する物品の増減と候補の総数を比べる。|[2行](examples.md#after-cut-low)|
|横断　[Qwenの生成上限を延ばさず反復を抑えると、同じ写真で最後まで書けるか](questions.md#fixed-cap-qwen)|実写6枚のQwen直接グラフを基準とした4条件|同じ3枚で、上限4,096のまま指示だけを変えた条件と、反復ペナルティ1.10・直近128トークンの条件を照合する。|[4行](examples.md#fixed-cap-qwen)|
|横断　[同じ反復抑制をGemmaにも適用すると、使えるグラフは増えたか](questions.md#fixed-cap-gemma)|実写6枚のGemma直接グラフを基準とした4条件|同じ写真で打ち切り、通常終了後の不合格、物体を残した枚数、関係を残した枚数を分ける。|[4行](examples.md#fixed-cap-gemma)|
|横断　[同じ画像で反復抑制を変えた15枚をまとめると、上限に達したグラフに関係を残せたか](questions.md#fixed-cap-transfer)|15枚のQwen直接グラフと同じ写真の応答|TUM、レンダリング、日用品の15枚で、標準時に打ち切られた同じ画像の再試行を追う。|[4行](examples.md#fixed-cap-transfer)|
|動画　[予備実験でDINOを使った再判定に実際に送れたコマはいくつか](questions.md#tum-recheck-pilot)|実写TUMの予備実験6枚で比較した4組|同じモデルでR3とR4、R6-noDとR6-withDを、全コマと両方式で実際に送信したコマに分けて比較する。|[4行](examples.md#tum-recheck-pilot)|
|動画　[Qwenの直接生成が止まったコマで、DINO併用後に関係は残るか](questions.md#tum-verified-qwen-cut)|Qwenの直接生成が打ち切られた792枚、4方式|直接生成が打ち切られた同じコマで、再判定への送信数、受理された物体や関係を含む枚数を数える。|[4行](examples.md#tum-verified-qwen-cut)|
|動画　[Qwenの再判定でも出力上限と文脈枠のどちらかに達するか](questions.md#tum-verified-qwen-limits)|Qwenの再判定1,185枚、4方式|方式ごとに生成の停止理由、末尾の同じ関係または文字列の反復、所要時間を調べる。|[4行](examples.md#tum-verified-qwen-limits)|
|動画　[直接生成からQwenで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](questions.md#tum-verified-qwen-delta)|Qwenの直接グラフとの比較1,185枚、4方式|同じコマについて、関係が1件以上採用されたかを直接生成と方式ごとに比較する。|[4行](examples.md#tum-verified-qwen-delta)|
|動画　[Qwenで両方式とも実行できたコマだけを比較するとどうなるか](questions.md#tum-verified-qwen-joint)|Qwenの再判定2組|同じコマで両方の方式に要求を送れたコマに絞って、関係が残るコマ数を比較する。|[2行](examples.md#tum-verified-qwen-joint)|
|動画　[Qwenの再判定で複数の関係を順に繰り返す例はどれだけあるか](questions.md#tum-verified-qwen-cycles)|Qwenの再判定4方式と終了状態3種|出力を途中で止めずに保存し、完結した関係の列で同じ一件の8連続と、任意の長さの組の8連続を比べる。|[12行](examples.md#tum-verified-qwen-cycles)|
|動画　[Gemmaの直接生成が止まったコマで、DINO併用後に関係は残るか](questions.md#tum-verified-gemma-cut)|Gemmaの直接生成が打ち切られた87枚、4方式|直接生成が打ち切られた同じコマで、再判定への送信数、受理された物体や関係を含む枚数を数える。|[4行](examples.md#tum-verified-gemma-cut)|
|動画　[Gemmaの再判定でも出力上限と文脈枠のどちらかに達するか](questions.md#tum-verified-gemma-limits)|Gemmaの再判定1,055枚、4方式|方式ごとに生成の停止理由、末尾の同じ関係または文字列の反復、所要時間を調べる。|[4行](examples.md#tum-verified-gemma-limits)|
|動画　[直接生成からGemmaで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](questions.md#tum-verified-gemma-delta)|Gemmaの直接グラフとの比較1,055枚、4方式|同じコマについて、関係が1件以上採用されたかを直接生成と方式ごとに比較する。|[4行](examples.md#tum-verified-gemma-delta)|
|動画　[Gemmaで両方式とも実行できたコマだけを比較するとどうなるか](questions.md#tum-verified-gemma-joint)|Gemmaの再判定2組|同じコマで両方の方式に要求を送れたコマに絞って、関係が残るコマ数を比較する。|[2行](examples.md#tum-verified-gemma-joint)|
|動画　[Gemmaの再判定で複数の関係を順に繰り返す例はどれだけあるか](questions.md#tum-verified-gemma-cycles)|Gemmaの再判定4方式と終了状態3種|出力を途中で止めずに保存し、完結した関係の列で同じ一件の8連続と、任意の長さの組の8連続を比べる。|[12行](examples.md#tum-verified-gemma-cycles)|
|動画　[同じ方式と同じ実写で再判定したときのQwenとGemmaの違いは](questions.md#tum-verified-gemma-models)|両モデルの4方式|終了した同じ収録のうち、方式ごとに両モデルに送れた同じ画像に絞って数える。|[4行](examples.md#tum-verified-gemma-models)|
|横断　[Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか](questions.md#limit-current)|Qwenで同じ329枚の説明とグラフ|出力上限、文脈枠の残り、同一関係の連続数を照合する。|[2行](examples.md#limit-current)|
|横断　[出力の枠が短いとき、文脈を使い切ったとき、文字列を繰り返したときをどう区別するか](questions.md#limit-context)|合成図288枚でモデル・停止理由別の応答|途中まで書けた物体IDの数、関係の重複、文字列の反復を確認する。|[3行](examples.md#limit-context)|
|横断　[自己関係が何件続いても、その後に物体をきちんと書き終える可能性があるか](questions.md#limit-warning)|TUMの先頭329枚の終了結果と警報の位置|検知、見逃し、通過したグラフの誤停止と残り文字割合を比べる。|[5行](examples.md#limit-warning)|
|動画　[同じコマで、QwenとGemmaの片方だけが物体や関係を残したのは何枚か](questions.md#tum-both-graphs)|同一の実写1,185枚とその内訳|採用した物体と関係について、両者にある、片方にのみある、どちらにもないコマをそれぞれ比較する。|[3行](examples.md#tum-both-graphs)|
|動画　[同じ写真で説明とグラフの出力上限・文脈枠・反復はどちらのモデルに多いか](questions.md#tum-both-end)|同一の実写1,185枚に対する説明とグラフの4条件|同じ画像の説明とグラフを分け、途中で切れた条件、反復の兆候と通常終了後の不合格を比べる。|[4行](examples.md#tum-both-end)|
|動画　[長さでは止まっていないのに、物体名の空欄や不採用の関係でグラフが使えなかったか](questions.md#tum-both-invalid)|同一の実写1,185枚でモデルごとの検査結果|同じ画像で出力の打ち切り、不合格、空のグラフ、物体のみ、関係ありに分ける。|[2行](examples.md#tum-both-invalid)|
|動画　[Qwen・Gemma・DINOのうち、同じ写真で検出位置と物体名が一致しやすい組はどれか](questions.md#tum-both-overlap)|同一の実写1,185枚で照合した位置と名称|同じ写真の3組で面積の重なりを使い、位置だけが一致した数と物体名も一致した数を分ける。|[3行](examples.md#tum-both-overlap)|
|動画　[反復していても文字の周期が長いために見逃した例は何件か](questions.md#tum-both-period)|同じ実写1,185枚で打ち切られた4条件|条件と終了状態を分け、周期1〜64文字の集計と上限なしの集計を比べる。|[4行](examples.md#tum-both-period)|
|動画　[同じ写真でQwenもGemmaもグラフが打ち切られたのは何枚か](questions.md#tum-both-same)|同じ実写1,185枚の2モデルのグラフ|同じ入力の2件を照合し、長さで停止した組み合わせを4通りに分ける。|[3行](examples.md#tum-both-same)|
|動画　[グラフの打ち切りで、DINOを併用しても次の再判定に進めないのは何枚か](questions.md#tum-both-ready)|同じ実写に対する8方式の入力条件|必要なグラフが一つでも失敗した場合、すべて合格して候補がゼロの場合、再判定に送れる場合に分ける。|[8行](examples.md#tum-both-ready)|
|動画　[完全な繰り返しのほかに連番や同一単語の多用も起きているか](questions.md#tum-both-numbered)|Gemmaのグラフの終了状態別の反復|終了状態別に、各値の連番、最も多い単語の出現回数、関係の主語IDだけが連続して増える長さを見る。|[3行](examples.md#tum-both-numbered)|
|動画　[上限を延ばしても物体名の空欄が残る出力はあるか](questions.md#tum-both-blank)|Gemmaの末尾の完全反復がないグラフの打ち切り|Gemmaで末尾の完全反復のない打ち切りを列挙し、完結した物体だけを元の検査にかけて、空欄と重複した枠を調べる。|[9行](examples.md#tum-both-blank)|
|動画　[机やオフィスで動いた方式でも、戸棚に変わると出力が減るか](questions.md#tum-both-scene)|収録別と合計、各2モデル|収録ごとに、打ち切り・通常終了後の不合格・空のグラフ・物体だけ・関係ありを比較する。|[14行](examples.md#tum-both-scene)|
|動画　[机・オフィス・戸棚の代表画像6枚を1枚ずつ比べると、どちらのモデルで物体と関係が残るか](questions.md#tum-pilot-pair)|各収録から1枚ずつの同一画像|物体と採用関係を含むグラフ、モデル間の位置と名称の一致を測る。|[6行](examples.md#tum-pilot-pair)|
|横断　[生成を早く打ち切ると正常なグラフをいくつ失うか](questions.md#prefix-transfer)|同じ424枚での各モデルのグラフ出力|初めて警報が出る時点と最終結果を照合する。|[10行](examples.md#prefix-transfer)|
|静止画　[反復や出力上限への対策で有用な情報が増えたか](questions.md#repetition)|収納24枚の同じ入力と指示|反復と完了件数を比べる。名前が合うかは同じ資料の別表で見る。|[8行](examples.md#repetition)|
|静止画　[実行成功のうち何件が検索に使えるグラフか](questions.md#format)|写真ごとの応答1件|形式に合う応答のうち空のものと物体を含むものを分ける。|[4行](examples.md#format)|
|静止画　[DINOに単体モデルの候補を加えても入力が変わらない例はあるか](questions.md#refine-same)|同じ写真とモデルへの二つの要求|別々に呼んだ場合と同じ結果を流用した場合を分ける。|[38行](examples.md#refine-same)|
|静止画　[机や戸棚の同じ候補に対して、文字・E5・SigLIP・統合で何が変わるか](questions.md#tum)|6収録から各1枚、1枚10問|同じ候補を4方式で並べ、先頭の物品名や根拠の違いを見る。|[8行](examples.md#tum)|
|静止画　[実写の候補をE5・SigLIP・文字検索で並べると何が変わるか](questions.md#ego-rank)|8収録から各1枚、同じ80問|文字と埋め込みが候補を返すか、どの物を選ぶかを比べる。|[16行](examples.md#ego-rank)|
|静止画　[「本」の所在が11段の経路で返るとき何を疑うか](questions.md#ego-route)|1枚の同じ質問に付いた親の列|親が連なる経路と根拠を読む。実際の収納の深さは未確認。|[12行](examples.md#ego-route)|
|動画　[箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか](questions.md#box-choice)|同じ記録から作った索引の先頭候補|候補があるか、過去の根拠が付くか、親が分かるかを分ける。|[16行](examples.md#box-choice)|
|動画　[箱の60枚で、DINOの枠を渡すと関係を出力できる画像が増えるか](questions.md#box-yield)|同じ箱の動画60枚|前段失敗・応答上限・形式不正・物体と関係の有無を順に比べる。|[14行](examples.md#box-yield)|
|動画　[8枚から60枚に記録を増やすと、QwenやGemmaで何が新たに見つかるか](questions.md#box-extra)|同じ映像の質問を同じ時刻で比較|新しい候補を得た件数と、両方に候補があって根拠の時刻だけ変わった件数を分ける。|[16行](examples.md#box-extra)|
|動画　[語句と画像・文の順位を合わせると、最後の目撃を優先できるか](questions.md#box-rank)|同じ認識条件・コマ・質問で候補の並べ方だけを変える|語句を含むかと、先頭候補の根拠時刻が移ったかを調べる。|[16行](examples.md#box-rank)|
|動画　[1枚の中で2つ以上の親が候補になったとき、どの結果を見るか](questions.md#box-parents)|同じ画像・同じ物体の親候補|異なる相手と関係の種類を分け、親を選ばなかった例を検査する。|[14行](examples.md#box-parents)|
|動画　[同じ箱の同じ写真でも、認識をやり直すと結果が変わるか](questions.md#box-same)|同じ9枚を別の試行で再び認識|同一画像の新しい推論の結果だけを比較し、前段で止まった行を区別する。|[9行](examples.md#box-same)|
|動画　[同じ箱の動画で、末尾1枚、8枚、60枚と記録を増やすと何が見つかるか](questions.md#box-60)|質問時刻と検出を固定した同じ箱の同じ物品|コマを増やしたときに先頭の候補が出たか、時刻や名前が変わったかを調べる。|[10行](examples.md#box-60)|
|動画　[末尾の画像だけを使う場合と過去の8枚を残す場合の差は何か](questions.md#anchor-count)|箱の1収録で同じ10問|末尾だけと全8枚で候補が出るかを見る。追跡は成立していない。|[16行](examples.md#anchor-count)|
|動画　[質問が来た時に再度画像を見る価値があるか](questions.md#requery)|同じ箱の映像と同じ照会|見直すコマ数と最後の候補時刻を比較する。実物の所在は未判定。|[6行](examples.md#requery)|
|動画　[動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](questions.md#single-history)|同じ収録の終端に置いた質問|中央1枚と撮影履歴で、候補の有無と根拠の時刻を比べる。|[2行](examples.md#single-history)|
|動画　[毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](questions.md#add-frames)|同じ動画の質問、検出条件、締切|どのコマを追加すると新しい候補や根拠に切り替わるかを見る。|[10行](examples.md#add-frames)|
|動画　[DINOのしきい値を下げると探せる候補と確定件数はどう変わるか](questions.md#dino-floor)|同じコマと同じ語彙の検出|しきい値と上限による候補数と検索状態の変化を見る。|[4行](examples.md#dino-floor)|
|動画　[検出枠の位置だけで推定した親は何問の検索に現れるか](questions.md#dino-parent)|同じコマでの検出枠と推定した親|グラフで親を付けた数と、検索で親を示した数を分ける。|[4行](examples.md#dino-parent)|
|動画　[後から撮った映像が、それ以前の物探しに影響するか](questions.md#cut-time)|同じ動画の同じ質問時刻と検索条件|採用コマを選ぶ範囲だけを変え、先頭が新しいか古いかを見る。|[14行](examples.md#cut-time)|
|動画　[両方に残るコマ同士でも順位は変わるか](questions.md#cut-shared)|同じ締切の両方式に残る先頭候補のコマ|共通のコマ内で時刻や先頭の物品が入れ替わる例を読む。|[21行](examples.md#cut-shared)|
|動画　[文と画像で先頭が替わるとき、首位の同点はどの程度あるか](questions.md#cut-ties)|同じ延べ420問と同じ候補集合|先頭の交代と、どちらかで首位が同点だった回数を分ける。|[4行](examples.md#cut-ties)|
|動画　[どのコマを保存し、どの順に検索するか](questions.md#sampling)|同じ撮影区間と質問|コマ数、追跡ID、親、検索候補を各選び方で比較する。|[5行](examples.md#sampling)|
|動画　[同じ入力のベクトルを最初の値に置き換えると、順位や先頭が変わるか](questions.md#encoder-order)|同じ登録と候補集合の得点・順位|同じ入力の反復を置き換えたときの点数と順位の差を分ける。|[4行](examples.md#encoder-order)|
|動画　[計算したベクトルを再利用すると上位3件の並びまで変わるか](questions.md#encoder-top3)|同じ質問・候補集合の上位3件|順位が動いた最初の位置と3位までへの影響を測る。|[4行](examples.md#encoder-top3)|

<a id="basis-7"></a>

## 処理時間

同じ入力や実装条件で実際に計測した時間を比べます。別の機器や、これから実行する処理に直接換算できる値ではありません。

|入力・問い|何をそろえるか|何を見るか|抽出例|
|---|---|---|---|
|静止画　[静止画38枚のどこでモデルを呼び、どこは以前の結果を使ったか](questions.md#still-requests)|直接生成、再判定と既存記録の再利用|モデルが呼ばれた要求と失敗で呼ばなかった処理を分ける。|[12行](examples.md#still-requests)|
|横断　[モデル起動のほかに、上限まで続く生成に何秒かかったか](questions.md#reply-time)|視覚言語モデルの応答がある17実行|上限到達、形式不正、起動待ちの実測時間を切り分ける。|[1行](examples.md#reply-time)|
|横断　[説明文とグラフでどちらの処理に時間がかかるか](questions.md#reply-mode)|同じ方式と要求形式で実行した応答|生成上限への到達と形式不正を、それぞれ時間と件数で比較する。|[20行](examples.md#reply-mode)|
|横断　[QwenとGemmaのモデル起動待ちは、長い実験のどれくらいを占めるか](questions.md#server-load)|同じデバイス設定と稼働時間の区分|モデルの起動、設定確認を含む起動待ちが稼働時間の何割かを比べる。|[4行](examples.md#server-load)|
|横断　[GPUは推論中にどれくらい使われ、どこに観測の空白があるか](questions.md#gpu-use)|起動ごとの受付開始から停止まで|GPU使用率の点ごとの平均と、同じ実行に観測がない起動を区別する。|[2行](examples.md#gpu-use)|
|横断　[QwenとGemmaを交代するとき、次の起動までどれくらい間が空くか](questions.md#handover)|GPU設定で隣接するサーバーの停止と次の起動|モデルの読み込みにかかった秒数を除いて、切り替え前の間隔を調べる。|[4行](examples.md#handover)|
|動画　[長い動画のDINO処理はモデルの読み直しで遅くなっているか](questions.md#detector-load)|検出の4試行と時刻付きの記録|起動、推論、後処理の時間を分けて読み、GPUの標本を照合する。|[4行](examples.md#detector-load)|
|動画　[各時刻でのCPUの検索計算は重みの読み込みに時間を使ったか](questions.md#encoder-load)|同じ条件での画像数とバッチごとの要求時間|検出済みのコマを検索用に符号化する際の読み込みの割合を求める。|[98行](examples.md#encoder-load)|
|静止画　[同じ精度なら計算時間・GPU起動・保存量が少ない方式はどれか](questions.md#cost)|比較可能な同じ推論手順と入力|再実行で同じ出力が得られた条件に絞って計時値を比べる。|[5行](examples.md#cost)|

<a id="basis-8"></a>

## 計画と来歴

試した条件、完了した範囲、出典や素材の重複を確認します。計画の行数と、完了した推論や採点の件数は別です。

|入力・問い|何をそろえるか|何を見るか|抽出例|
|---|---|---|---|
|静止画　[何を総当たりしていて、独立の試行はいくつか](questions.md#grid)|同じ6枚に適用する登録条件|どの因子の組を試す設計かを見る。実行と完了は別表で確認。|[72行](examples.md#grid)|
|動画　[同じ画像や文の計算をどれだけ繰り返しているか](questions.md#encoder-cache)|同じ収録・符号化器・入力とバッチ全体|重複件数と、同じ入力を再計算したときの数値差を数える。|[3行](examples.md#encoder-cache)|
|動画　[保存済みの検索順位をCPUで最初から符号化し直して再現できるか](questions.md#encoder-repeat)|同じ登録と別々の符号化実行|新しい計算を行い、ベクトル、全順位、先頭がどこまで一致したかを見る。|[2行](examples.md#encoder-repeat)|
|横断　[まだ結論を出せない部分と、残りの試験はどれか](questions.md#gaps)|計画にある要件ごとの証拠|実行済み、結果の未審査、独立した現物台帳の不足を区別する。|[10行](examples.md#gaps)|
|横断　[最初から現在まで問いと評価方法はどう変わったか](questions.md#history)|実験番号ごとの代表結果|同じ入力を引き継いだ条件と、新しく検証した対象をたどる。|[16行](examples.md#history)|
|横断　[GitHubからどの範囲を追試できるか](questions.md#replay)|公表した版と照合用ハッシュ|表の再集計、保存出力からの再構成、新しい推論を区別する。|[3行](examples.md#replay)|
|横断　[同じ写真や切り出しを別の実験で何度使っているか](questions.md#reuse)|入力の集合と同じファイル・画素|共有した画像の範囲を特定し、繰り返し使った素材を除いて比べる。|[10行](examples.md#reuse)|

## コマンドで選ぶ

公開したカタログだけで、例えば動画で候補や順位の変化を調べる表を選べます。次に対応する ID で実際の集計行を取り出します。

~~~powershell
python -X utf8 catalog/query.py basis --where material=動画 --where basis=出力の挙動 --columns id,question,comparison_unit,measure
python -X utf8 catalog/query.py --example single-history
~~~

同じ画像での対応を保つには[画像群の重複](cohorts.md)、同一出力の再採点を区別するには[推論の共有](inferences.md)も確認します。
