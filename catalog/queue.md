# どの工程まで公開記録を確認できるか

[問いから探す](questions.md) ｜ [結果カタログ](README.md) ｜ [実行元の予定表](../experiments/development-01.txt) ｜ [工程ごとの完了記録](queue.tsv) ｜ [目的別集計](queue-groups.tsv) ｜ [開始と終了](queue-attempts.tsv) ｜ [一時停止など](queue-events.tsv)

**予定1,854工程のうち、公開ZIPで完了を確認したのは471工程です。** 最後に収録した終了は2026年12月28日 04時53分 JST。実験015・016の共通実行リストだけが対象です。001〜014、単独実行、集計後の追試は[全体の索引](README.md#series)を参照してください。

**工程472で先に読める結果**　完了した6収録の1185枚でQwenのグラフに物体が残ったのは207枚。各収録の代表画像を外すと追加1179枚中204枚だった。 [Qwenの直接生成](questions.md#tum-q-new)と[同じ時刻のDINOの枠](questions.md#tum-q-align)を収録単位で公開しています。

**同じコマでの比較**　同じ1,185枚で物体を残したのはQwenが207枚、Gemmaが640枚でした。関係まで残ったのはQwenが0枚、Gemmaが625枚でした。物体は両方が68枚、Qwenだけが139枚、Gemmaだけが572枚、両方なしが406枚。 [QwenとGemmaの直接生成](questions.md#tum-both-graphs) ／ [打ち切りと形式不正](questions.md#tum-both-end) ／ [同じ写真で起きた2種類の反復](questions.md#tum-both-same)。候補の再判定を含む工程全体の完了は実行記録で別に確認します。

94分類のうち81分類は全工程、5分類は一部の工程で完了を確認しました。成功した処理の開始から終了までの合計は299.91時間、失敗した10回は16.9分です。停止中の時間や処理の切り替えを除き、モデル読み込み・推論・採点・照合を含みます。GPUの稼働時間とは区別します。

|対象|予定|完了記録あり|完了記録なし|完了分の時間|
|---|---:|---:|---:|---:|
|実験015|73|73|0|35.51時間|
|実験016|1,781|398|1,383|264.39時間|

- **完了記録あり**　開始と終了が同じコマンド、実行キー、プロセス、ログ名に対応し、終了値が0の工程です。認識が成功した数や正解数は各結果表で調べます。
- **完了記録なし**　収録時点では終了を裏付けるログを公開していません。実行中の処理やすでに一部の結果がある処理も含みます。進行中の様子は[進捗の末尾](../experiments/PROGRESS.md)に残しています。
- **分析の入口**　関連する問いと資料を案内します。個々の行がリンク先の表を直接生成したとは限りません。複数回の集計・検算、同じ画像を使う条件を独立した評価標本に数えないでください。
- **工程番号**　先頭が1です。ログ名の先頭は0です。同じ番号が過去の別の計画にも使われます。完了状況は番号だけで決めず、[実行器](../experiments/dispatch.py)と同じく引数と実行スクリプトのSHA-256を照合します。

## 目的別に調べる

残る工程の多い順です。「次」はその分類で完了記録がない最初の工程番号です。1工程の所要時間には大きな差があるため、件数の割合から残り時間を推定しないでください。

|対象と分析手順|完了 / 予定|次|調べる資料|
|---|---:|---:|---|
|016 [単独方式と段階方式の観測と採点](questions.md#last-seen)|0 / 752|[622](../experiments/development-01.txt#L641)|[コマの残し方で最後に見た時刻が変わるか](series/016.md#last-frame)|
|016 [複数方式によるコマ選択と順位](questions.md#sampling)|0 / 253|[484](../experiments/development-01.txt#L501)|[実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames)|
|016 [実写の段階認識とコマの選択](questions.md#sampling)|4 / 228|[926](../experiments/development-01.txt#L945)|[実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames)|
|016 [コマの保存方針とDINO](questions.md#sampling)|0 / 97|[483](../experiments/development-01.txt#L500)|[実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames)|
|016 [実写の段階認識と検索](questions.md#frame-search)|0 / 17|[1102](../experiments/development-01.txt#L1122)|[実写の段階認識を日本語で検索する条件](series/016.md#stage-lookup)|
|016 [全景と局所切り出し](questions.md#input)|3 / 12|[609](../experiments/development-01.txt#L627)|[全景と切り出しで同じ対象の判定を比較](series/016.md#local)|
|016 [実写の観測履歴から検索](questions.md#frame-search)|0 / 8|[475](../experiments/development-01.txt#L491)|[実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank)|
|016 [コマ選択別の段階認識の検索](questions.md#frame-search)|0 / 8|[1094](../experiments/development-01.txt#L1113)|[実写の段階認識を日本語で検索する条件](series/016.md#stage-lookup)|
|016 [段階ごとの検出容量の確認と実行](questions.md#cost)|0 / 8|[1104](../experiments/development-01.txt#L1124)|[実行枠と再利用する切り出しの容量](series/016.md#capacity)|
|016 [箱、机などの時系列索引](questions.md#frame-search)|0 / 4|[473](../experiments/development-01.txt#L489)|[同じ映像で名称・属性・親・時刻の索引を比較](series/016.md#indexes)|
|016 [同じ箱の観測と補完コマ](questions.md#close)|2 / 3|[482](../experiments/development-01.txt#L498)|[箱の見落としと名称の読み替え、前後の映像](series/016.md#box)|
|016 [TUM の保存コマ全体](questions.md#single-history)|1 / 2|[472](../experiments/development-01.txt#L488)|[動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)|
|016 [EgoViz の保存コマ全体](questions.md#single-history)|1 / 2|[477](../experiments/development-01.txt#L493)|[動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)|
|016 [机・戸棚などの代表画像](questions.md#tum)|3 / 3|-|[同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search)|
|016 [8場面を描いた画像の検出と関係](questions.md#diagram-items)|3 / 3|-|[合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links)|
|016 [公開静止画の検出・グラフと検索](questions.md#rank-photo)|4 / 4|-|[静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search)|
|015 [固定条件の認識と関係生成](questions.md#still)|6 / 6|-|[固定36条件の動作確認、開発8枚・40枚と分離監査](series/015.md#batches)|
|015 [無情報画像と正解枠の対照](questions.md#negatives)|2 / 2|-|[無情報画像や正解枠で何が残るか](series/015.md#controls)|
|016 [EgoViz の代表画像](questions.md#ego-rank)|5 / 5|-|[実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search)|
|016 [質問の翻訳と文脈長](questions.md#frame-search)|2 / 2|-|[日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval)|
|016 [場面単位の絞り込み](questions.md#frame-search)|3 / 3|-|[実写36枚で質問の対象を写真と枠まで照合](series/reproduce.md#scene)|
|016 [質問からの再照会](questions.md#requery)|4 / 4|-|[動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery)|
|015 [実験002の検出要求を再現](questions.md#dino)|1 / 1|-|[要求ごとの対象画像と実測状況](series/015.md#registry)|
|016 [箱を閉じた後の所在](questions.md#close)|3 / 3|-|[5収録で直接目撃と後続の根拠を同時検索](series/reproduce.md#storage)|
|016 [手首の映像と説明文](questions.md#close)|2 / 2|-|[頭部に手首の映像を足す効果と自然文の先行生成](series/016.md#wrist)|
|016 [文字、上下左右と項目順の予備試験](questions.md#input)|3 / 3|-|[連続撮影の予備試験と隣接・支持・項目順](series/016.md#baselines)|
|016 [立体の収納場面の画像と角度](questions.md#still)|11 / 11|-|[3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render)|
|016 [瓶を識別するための判定と生成上限](questions.md#shelf)|4 / 4|-|[ボトルの候補枠を再確認する手順](series/016.md#bottle)|
|016 [日用品の認識、検索の曖昧さと失敗](questions.md#desk)|21 / 21|-|[日用品の可視領域、検出、商品名による動画検索](series/016.md#home)|
|016 [本の領域、巻号と検索](questions.md#books)|5 / 5|-|[本棚の書名、巻号、ケースの印字で検索](series/016.md#book)|
|016 [倉庫ラックと荷物](questions.md#warehouse)|7 / 7|-|[実写の倉庫ラックでコンテナ・パレットの位置と個数](series/016.md#rack)|
|015 [予測枠の順、主語と親の指定](questions.md#direction)|4 / 4|-|[予測枠での役割指定と辺の形式](series/015.md#pair)|
|016 [倉庫画像の分割](questions.md#tiles)|4 / 4|-|[倉庫写真の分割と小さい荷物の検出](series/016.md#rack-tile)|
|016 [異なる収納写真での出力順](questions.md#direction)|8 / 8|-|[入れ子収納・本棚・倉庫・日用品で出力順を変える](series/016.md#schema)|
|016 [日用品の再確認、反復と打ち切り](questions.md#repetition)|13 / 13|-|[DINO 候補を再確認するモデル、回答上限、欠落名の救済](series/016.md#home-recheck)|
|016 [箱の中の位置と数](questions.md#crowded)|3 / 3|-|[実写の箱で同型品と重なった日用品の位置・数を数える](series/016.md#bin)|
|015 [正解枠の順と出力形式](questions.md#direction)|5 / 5|-|[正解枠で候補順と JSON キー順を交差](series/015.md#gold)|
|016 [別の箱で同じ数え方を試す](questions.md#crowded)|5 / 5|-|[WISDOM の別20配置で直接個数と検出を照合](series/016.md#count-repeat)|
|016 [移動の引用に関する指示](questions.md#last-seen)|3 / 3|-|[物品を最後に見た時とその後の移動を両方引用できるか](series/016.md#timeline)|
|016 [Gemma 再確認の生成上限](questions.md#repetition)|4 / 4|-|[DINO 候補を再確認するモデル、回答上限、欠落名の救済](series/016.md#home-recheck)|
|016 [本棚の向きと隣接関係](questions.md#books)|2 / 2|-|[巻号の位置はグラフに残るか、周囲の語で絞れるか](series/016.md#book-graph)|
|016 [開封動画の観測と検索](questions.md#unbox)|9 / 9|-|[開封・包み・下段を日本語で探す](series/016.md#nested)|
|016 [本棚と倉庫での項目順](questions.md#direction)|4 / 4|-|[入れ子収納・本棚・倉庫・日用品で出力順を変える](series/016.md#schema)|
|015 [開発画像での両端と向き](questions.md#add)|6 / 6|-|[どの画像で検出・関係が改善または悪化したか](series/015.md#dev)|
|016 [グラフから数えた個数と直接回答](questions.md#crowded)|7 / 7|-|[直接回答、位置検出、グラフからの個数](series/016.md#count-graph)|
|016 [収納写真の枠と名称](questions.md#detect-name)|9 / 9|-|[棚・箱・本の実写56枚で DINO の検出を比較](series/016.md#photos)|
|016 [DINO に渡す語のグループ](questions.md#dino-words)|3 / 3|-|[DINO への単語のまとめ方と名称の扱い](series/016.md#batches-d)|
|015 [句の指定と検出結果](questions.md#dino-words)|4 / 4|-|[関係を含む句を DINO に与える効果](series/015.md#phrase)|
|016 [密集した品物の検出と直接回答](questions.md#crowded)|8 / 8|-|[20点以上が重なる箱で個数・位置を比較](series/016.md#dense)|
|016 [動作の検出と所在確認](questions.md#action)|11 / 11|-|[実物の出し入れと、入れたふりを見分ける](series/016.md#action)|
|016 [最後に見た場面の候補](questions.md#last-seen)|4 / 4|-|[最後の目撃を裏付ける候補とペンの見落とし](series/016.md#last)|
|016 [出し入れと空振り](questions.md#action)|9 / 9|-|[実物の出し入れと、入れたふりを見分ける](series/016.md#action)|
|016 [別の収納写真で検出を比較](questions.md#generalize)|5 / 5|-|[別の実写60枚でも検出方法の順位が保たれるか](series/016.md#replica)|
|016 [重複、作者と感度分析](questions.md#reuse)|2 / 2|-|[収納写真の重複と同じ作者を除いた感度分析](series/016.md#duplicate)|
|016 [5語のまとめ方と個別照会](questions.md#dino-words)|5 / 5|-|[同じ5語を一括または単語別に与える](series/016.md#five)|
|015 [別の画像への検出条件の移行](questions.md#dino)|1 / 1|-|[DINO の閾値、候補上限、局所再検出の効果](series/015.md#detector)|
|015 [推論の保存状況と再点検](questions.md#grid)|3 / 3|-|[固定36条件の動作確認、開発8枚・40枚と分離監査](series/015.md#batches)|
|015 [固定条件を終えた時の集計](questions.md#still)|2 / 2|-|[どの画像で検出・関係が改善または悪化したか](series/015.md#dev)|
|015 [個別起動して時間を実測](questions.md#cost)|2 / 2|-|[方式ごとに個別起動した時間と再現性](series/015.md#time)|
|015 [関係候補とモデル呼び出し](questions.md#budget)|3 / 3|-|[追加した単体・併用方式の比較と費用](series/015.md#extra)|
|015 [入力の分離と審査の準備](questions.md#generalize)|5 / 5|-|[画像群と独立試験の事前登録](series/015.md#dataset)|
|015 [検出と関係判定の組み合わせ](questions.md#relay)|3 / 3|-|[検出と関係判定を入れ替えた二要因の効果](series/015.md#factor)|
|015 [項目順を変えたときの関係](questions.md#direction)|10 / 10|-|[主語・述語・目的語の出力順を変えた比較](series/015.md#field)|
|015 [切り出し画像の提示順](questions.md#input)|4 / 4|-|[追加正例と切り出しで項目順・候補順を再点検](series/015.md#order)|
|016 [収納写真の基準条件と所在](questions.md#still)|11 / 11|-|[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel)|
|016 [収納写真の語彙と検出](questions.md#dino-words)|4 / 4|-|[DINO の照会語と規則で収納関係を増やす](series/016.md#vocab)|
|016 [候補による所在の案内](questions.md#guide)|8 / 8|-|[写真を指定して探すとき候補を何件出すか](series/016.md#where)|
|016 [列挙された語と検出の併用](questions.md#all-models)|5 / 5|-|[候補を絞ると何を失うか、名称欠落を救えるか](series/016.md#inventory)|
|015 [独立画像の選択と条件比較](questions.md#generalize)|4 / 4|-|[独立60枚で DINO の候補置換と追加を検証](series/015.md#test)|
|015 [独立側の追加条件](questions.md#add)|6 / 6|-|[独立側の追加方式と親・子実行の照合](series/015.md#extend)|
|015 [推論時間の内訳](questions.md#cost)|2 / 2|-|[方式ごとに個別起動した時間と再現性](series/015.md#time)|
|016 [立体場面の段階認識](questions.md#pool)|6 / 6|-|[物品列挙・局所検出・関係確認を分けた段階方式](series/016.md#stage)|
|016 [段階ごとの候補と親の監査](questions.md#pool)|4 / 4|-|[親候補の並べ方と抑制で判定の機会が変わるか](series/016.md#layout)|
|016 [物品を主語にする効果](questions.md#direction)|5 / 5|-|[物品と親の逆転を主語先行の出力で減らせるか](series/016.md#subject)|
|016 [入れ子収納の72条件と点検](questions.md#grid)|81 / 81|-|[入れ子収納の全72条件をどう比較するか](series/016.md#grid)|
|016 [最初の打ち切りを再試行](questions.md#repetition)|4 / 4|-|[Gemma の物品名の反復を抑える](series/016.md#retry)|
|016 [1語ずつの検出と動作判定](questions.md#action)|7 / 7|-|[出し入れの判定に DINO 候補を添える](series/016.md#action-d)|
|016 [別の25動画での最終目撃](questions.md#last-seen)|8 / 8|-|[別の公開動画25本で最終目撃と所在案内を検証](series/016.md#action-valid)|
|016 [同じ箱から時刻を離して選んだ画像](questions.md#anchor-count)|2 / 2|-|[箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time)|
|016 [3D基本144枚の再判定](questions.md#view-top)|2 / 2|-|[3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)|
|016 [合成図288枚の全時点の検出と関係](questions.md#series-recall)|1 / 1|-|[合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series)|
|016 [日用品の候補と順位](questions.md#image-search)|7 / 7|-|[映像内で商品が最後に見えたコマを探す](series/016.md#home-rank)|
|016 [TUM の同じ要求に再度回答](questions.md#repetition)|1 / 1|-|[重複した要求の再計算時間と回答の違い](series/016.md#repeat-cost)|
|016 [日本語の質問から再確認に進む処理](questions.md#requery)|2 / 2|-|[日本語の質問から I5 再確認用のコマへ](series/016.md#bridge)|
|016 [代表画像の段階認識](questions.md#tum)|12 / 12|-|[机・戸棚・部屋で段階ごとの候補と親を調べる](series/016.md#tum-compare)|
|016 [代表画像での検索順位](questions.md#ego-rank)|2 / 2|-|[実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search)|
|016 [質問時点までに必要な追加画像](questions.md#add-frames)|4 / 4|-|[動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection)|
|016 [時点を限定した検索と再計算](questions.md#cut-time)|4 / 4|-|[動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all)|
|016 [箱の60枚を単体と併用で認識](questions.md#box-yield)|1 / 1|-|[箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses)|
|016 [箱で収録時刻と候補の対応を確認](questions.md#box-choice)|2 / 2|-|[同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history)|
|016 [箱で候補の順位を比較](questions.md#box-rank)|2 / 2|-|[箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders)|
|016 [静止画の候補を2モデルで再判定](questions.md#refine-photo)|1 / 1|-|[静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine)|
|016 [合成図288枚の説明・直接生成と候補再判定](questions.md#trial-q)|1 / 1|-|[連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials)|
|016 [倉庫と多段収納の追撮54枚の再判定](questions.md#camera-angle)|2 / 2|-|[倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views)|

## 途中のエラーの確認

同じ実行キーで終了値0を確認したものが3回、同じ引数でキーが異なるものが2回、同じ番号が別のコマンドに振られたものが5回です。後の2種類から、失敗した元の条件をそのまま再実行したとは判断できません。ログが同じときは開始と終了の行番号で試行を区別します。

|番号|現在の予定との関係|終了値|失敗時のコマンド|公開記録と終了行|
|---:|---|---:|---|---|
|14|別のコマンド|1|`requery D box-requery-v1`|dispatch-349 の 34 行|
|21|別のコマンド|1|`direction run direction-v1`|dispatch-349 の 50 行|
|72|別のコマンド|1|`016/household_repeat.py audit`|dispatch-349 の 154 行|
|95|別のコマンド|4294967295|`016/bin_counts/holdout/transfer.py D`|dispatch-349 の 202 行|
|177|同じ実行キー|1|`016/objects_replica/sensitivity/profile.py --save`|dispatch-349 の 368 行|
|207|同じ実行キー|1|`015/factorial/pilot/pilot.py dev40-v1 --blind --save dev40-01`|dispatch-349 の 430 行|
|215|引数は同じ、実行キーが別|1|`015/crop_order/results.py --save`|dispatch-349 の 448 行|
|273|同じ実行キー|1|`016/stage_audit/collect_stage.py render --save`|dispatch-349 の 566 行|
|396|引数は同じ、実行キーが別|1|`016/perception_valid/search/score_valid.py --save`|dispatch-371-397 の 52 行|
|463|別のコマンド|1|`016/index_compare/compare.py box --save`|dispatch-462-466 の 4 行|

## 手元での抽出例

実行の成否を調べるときは `queue-attempts` を使います。条件ごとの回答状態や未出力は[画像別の記録](records.md)と[推論履歴](journals.md)を参照してください。

~~~powershell
python -X utf8 catalog/query.py queue-groups --where question=sampling --columns group,closed,planned,next_number
python -X utf8 catalog/query.py queue --where question=grid --limit 5 --columns number,state,command,package
python -X utf8 catalog/query.py queue-attempts --where event=error --columns number,match,command,log,end_line
~~~

[再検証手順](METHOD.md) ｜ [配布ZIP](packages.tsv) ｜ [実行スクリプトから問いへの対応](src/queue_routes.tsv)
