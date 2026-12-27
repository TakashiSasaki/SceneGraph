# 条件から画像・対照・原記録を選ぶ

[何を分析するか](questions.md) ｜ [問い別の抽出例](examples.md) ｜ [実行の版](versions.md) ｜ [照合の手順](METHOD.md)

**[検索画面を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/catalog/index.html)** してブラウザーで開きます。「条件・画像別」で条件名を検索し、「画像から試行をたどる」で対象を選びます。別の条件が同じ試行を使ったときは相手の判定も表示します。「検証目的」では連続撮影を想定した32の要求から、問いと報告を引けます。

|探すもの|入口|単位|
|---|---|---|
|実験015の条件、対照、対象数と異常終了|[条件表](conditions.tsv) の `experiment=015`|717件。基本36方式のほか、同一結果の別集計、対照、費用、審査の項目も含む|
|同じ対象で比較できるか、どこで失敗したか|[画像別の表](condition-images.tsv.gz) の `key` と `image_id`|21,730行。元の試行と条件別の判定を分けて保存|
|同じ応答の再利用と追加推論の数|[入力まで追跡](inferences.md) ｜ [条件別の集計](inferences.tsv)|前段の応答にもさかのぼって重複を除去|
|実験016の登録条件と後続報告|[条件表](conditions.tsv) の `experiment=016`|開発270件と独立231件。後続資料の行番号と適用範囲は別列|
|連続撮影と探索のどの課題を扱ったか|[検証目的](goals.tsv) ／ [下の表](#purposes)|32件。目的の優先度・元の範囲・当時の不足も収録|

登録時点の状態は[元台帳](../reproduce/inventory/evidence-field-order-20261226/conditions.tsv)と同じです。実験001〜014は[実験番号別](README.md#series)、収録後の追加実験は[実行記録](latest-runs.tsv)や[追試資料](series/reproduce.md)も確認してください。

## 静止画で比較する前に

1. **対象を揃える**　`population` は元台帳の実行区分、`cohort` は定義にある実際の対象です。56条件で表記が異なります。例として `dev40/T02-Q-QG` は開発40枚の区分ですが実際の対象は8枚です。
2. **正常終了と正答を分ける**　`usable` は正常な空出力を含みます。`paired` はさらに指定された全対照でも正常だった共通画像の数です。対照がない条件では両者が一致します。例えば `test/A-OG-FG` は正常60枚、全対照と比較可能59枚です。比較対象を絞るときも、失敗込みの元の分母を併記します。
3. **試行の重複を除く**　同じ処理にかかった費用を数えるときは空でない `attempt` を一意にします。条件の効果を比較するときは別々の判定を保持し、同じ `image_id` 同士で揃えます。元試行の `outcome` と条件別の `status` は別の欄です。

### 同じ試行でも判定が変わる例

画像 `0be6fd5c4b8b2f0c` は全景とタイルを併用した `dev8/D07-D-full-tiles` では `ok`、タイルのみの `dev8/D07-D-tiles` では `partial`。同じ検出処理の結果から別の項目を読みます。この差は[判定処理](../experiments/015/coverage_plan/audit.py)と[タイルの比較](../experiments/015/replication/TILE_REPLAY.md)で追えます。

~~~powershell
python -X utf8 catalog/query.py conditions --where id=test/A-OG-FG --columns id,cohort,expected,usable,paired,controls
python -X utf8 catalog/query.py condition-images --where key=test/A-OG-FG --where paired=0 --columns image_id,status,attempt,output_path
python -X utf8 catalog/query.py condition-images --where image_id=0be6fd5c4b8b2f0c --search D07-D --columns key,status,outcome,attempt
python -X utf8 catalog/query.py condition-images --where different_views=1 --columns key,image_id,status,also_used --limit 5
~~~

### 分母の照合

|何を数えるか|件数|注意|
|---|---:|---|
|015の要求|717|計測済み632、一部未完了35、選外20、手動確認22、審査待ち8。後二者には個別画像の行がない|
|条件と画像の対応|21,730|出力あり14,755、正常な空6,222、一部142、失敗12、前段失敗39、選外560|
|全対照と比較可能な行|20,960|正常の20,977行から、指定された対照が揃わない17行を除いた数|
|試行IDのある行|21,119|選外560、前段失敗39、無情報画像の閾値別の集計値12は単独の試行IDなし|
|異なる試行ID|16,096|複数の条件から参照された3,517試行のうち351試行で条件別の判定が異なる。出力ありと空が339、一部との差が12|

### 復元先を調べる

`condition-images` の `packages` は該当する終了イベントと選択された出力を取得する最小限のZIP名です。`journal` に入る `tasks.jsonl` の `event` 番号を確認します。`output_path` は選択された出力の相対パス、前段失敗時は履歴、集計値では報告です。`output_sha256` は出力本体の照合値です。

16,096試行のうち、サービスの応答を直接持つものは826件、DINOの生の配列を持つものは37件です。残る15,233件はグラフ生成、後処理、合議などの結果です。`raw_path` が空でも、`input.json` の依存先や `tasks.jsonl` の親を調べると上流の試行を特定できる場合があります。表の `nodes` と `edges` は元の出力のリスト長です。同じ結果の一部を参照する条件では、条件別の採点値と一致するとは限りません。該当欄がない場合は `-` としています。

~~~powershell
python -X utf8 catalog/query.py condition-images --where key=dev8/D07-D-full-tiles --where image_id=0be6fd5c4b8b2f0c --columns packages,event,attempt,output_path
python -S reproduce/restore.py --link dev8-v1-records
~~~

選択された出力をZIPから全件検算するときは[照合の手順](METHOD.md)を参照。通常のカタログ閲覧にZIPの取得は不要です。

## 連続撮影と質問後の探索

016の501条件について、`status` は[旧台帳の判定06](../experiments/016/coverage_plan/reports/progress-06/12/ledger.tsv)、`previous` は判定05。後続の[箱の再検索](../reproduce/inventory/requery/README.md)とは別欄にしています。I6は4方式ごとに同じ開発1問の全570コマ。I5は候補周辺を見直した関連試験2方式です。撮影した場所、質問、コマ、方式は異なる単位です。独立231条件には開発の成績を代入していません。

~~~powershell
python -X utf8 catalog/query.py goals --where id=S03 --columns purpose,guidance,questions,studies
python -X utf8 catalog/query.py conditions --where experiment=016 --where index=I6 --where cohort=development --columns id,status,followup,new_method,new_frames,new_nonempty,new_source
~~~

<a id="purposes"></a>
## 検証したい目的と読む順序

下表は分析先の案内です。登録条件と直接対応しない要求もあります。例えば独立した審査の有無は、条件の数からは判断できません。

|要求|何を調べるか|まず読む資料|分析時の注意|
|---|---|---|---|
|G01|[保存記録から日本語で所在を調べる](questions.md#guide)|[写真を指定して探すとき候補を何件出すか](series/016.md#where) ／ [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) ／ [実写36枚で質問の対象を写真と枠まで照合](series/reproduce.md#scene) ／ [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) ／ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) ／ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) ／ [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) ／ [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) ／ [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs)|物品から場所と原画を引けたかを同じ質問で評価。写真を指定した探索と複数動画を横断した探索は分ける。検索できた件数と根拠が合った件数を分ける。|
|G02|[8種類の3時点を独立した実写で検証](questions.md#generalize)|[実際の収納場所と現物を照合する記録票](series/016.md#capture) ／ [画像群と独立試験の事前登録](series/015.md#dataset) ／ [評価画像の出典と既存画像の類似](series/015.md#overlap-source)|場所・時点を単位に独立性を確認。合成や別視点を独立した実写の場所数に加算しない。|
|G03|[未使用質問と人による独立審査](questions.md#gaps)|[014・015の人手審査の方法と負担](series/015.md#review) ／ [人が不在を確認したラベルに反する予測](series/015.md#neg) ／ [独立画像の追加正例・不在と誤りの再点検](series/015.md#public-audit)|未使用質問、正解ラベル、人による独立審査の有無を確認。未審査を正例・負例とみなさない。|
|G04|[時刻と原本への復元](questions.md#last-seen)|[最後に見た原画を公開データで照合する](series/reproduce.md#lookup) ／ [動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery) ／ [同じ机で最後の候補時刻が合うと、物品の枠も合うか](series/reproduce.md#desk-i5) ／ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) ／ [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) ／ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all)|出典の収録ID、時刻、フレームと枠を追う。候補の表示と、同一物品を特定できたかを区別する。同じ締切での差と、動画からのPNG復元を照合する。|
|G05|[予定・試行・失敗・再開・再現](questions.md#replay)|[取得する ZIP と最小構成を選ぶ](series/reproduce.md#archive) ／ [正解枠・候補順・回答上限・時刻引用の原記録](series/reproduce.md#aux-raw) ／ [入れ子と室内で列挙・確認・関係の処理を再現する](series/reproduce.md#stage-check) ／ [検出11,385回を再構成し、読み込みと実行時間を切り分ける](series/reproduce.md#k2-replay) ／ [合成図・実写・箱の3試行を完了時点から再現する](series/reproduce.md#pilot-replay) ／ [動画の質問時点をそろえ、符号化の読み込み時間と再計算結果を検査する](series/reproduce.md#deadline-verify) ／ [QwenとGemmaの起動待ち、観測したGPU使用率と交代の間隔](series/reproduce.md#server-cost) ／ [98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit) ／ [実験016の17実行で応答の生成と上限到達に使った時間](series/reproduce.md#reply-cost) ／ [反復で打ち切りを見抜けるか、正常な生成まで止めるか](series/reproduce.md#reply-prefix) ／ [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) ／ [静止画38枚で再利用した判定と追加で実行した要求の区別](series/reproduce.md#still-cost)|登録・試行・再利用・失敗を分離し、元応答と照合する。公開スナップショットの版違いに注意。保存結果からの再計算と別の推論を区別する。|
|G06|[場面別の採用判断と失敗分析](questions.md#still)|[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) ／ [収納写真で位置・名前・読める印字のどこが欠けたか](series/016.md#visible) ／ [写真を指定せず全24枚から所在を探す](series/016.md#across) ／ [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) ／ [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) ／ [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) ／ [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) ／ [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) ／ [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) ／ [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) ／ [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs) ／ [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) ／ [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)|対象・名称・枠・親・経路のどこで失敗したかを場面別に確認。各場面の画像数を必ず添える。|
|K01|[全景→接写→開封の追加価値](questions.md#unbox)|[実際の収納場所と現物を照合する記録票](series/016.md#capture) ／ [別の開封映像も含めて包装や前後の場面を探す](series/016.md#unbox) ／ [5収録で直接目撃と後続の根拠を同時検索](series/reproduce.md#storage)|同じ収納の全景・接写・開封前後で必要な情報が初めて見えた時点を比較する。|
|K02|[K0〜K4、等枚数、全数と診断区間](questions.md#sampling)|[実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) ／ [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) ／ [同じ映像で名称・属性・親・時刻の索引を比較](series/016.md#indexes) ／ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) ／ [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) ／ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) ／ [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) ／ [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) ／ [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) ／ [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) ／ [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)|同じ収録で選択されたコマと時間範囲を比較。全数と等枚数の対照を分ける。K0・K1・K2・K4は同じ質問で比較。K4は順序と同一視を同時に変える。|
|K03|[単発・新番号・読取不一致の前後1秒](questions.md#sampling)|[実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) ／ [日本語の質問から I5 再確認用のコマへ](series/016.md#bridge) ／ [箱の見落としと名称の読み替え、前後の映像](series/016.md#box)|新しい番号や読取不一致の前後を見る条件と、質問時に候補周辺を再確認する条件を区別する。|
|K04|[短時間の露出・遮蔽・カット](questions.md#sampling)|[コマの残し方で最後に見た時刻が変わるか](series/016.md#last-frame) ／ [別の公開動画25本で最終目撃と所在案内を検証](series/016.md#action-valid) ／ [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) ／ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) ／ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) ／ [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) ／ [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) ／ [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) ／ [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) ／ [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)|短い露出、遮蔽、切替をまたぐ事例は、観測可能だった時間と選択コマを照合する。選択の差は見えても、実物の目撃時間の正しさは未判定。|
|R01|[R0・R1一括・R2・R3・R4・R6](questions.md#all-models)|[連続撮影の予備試験と隣接・支持・項目順](series/016.md#baselines) ／ [家庭用品の枠・名称・検索を通した再集計](series/reproduce.md#house) ／ [保存した認識要求から検索まで復元する](series/reproduce.md#recognition) ／ [公開静止画の記述・直接生成と過去の10枚の重複](series/reproduce.md#photo-direct) ／ [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) ／ [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) ／ [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) ／ [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) ／ [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) ／ [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) ／ [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) ／ [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)|同じ画像・コマで、単体と併用の候補、名称、辺を別々に比較。入力コストも記録する。|
|R02|[R1段階別・R5自由語再探索](questions.md#pool)|[物品列挙・局所検出・関係確認を分けた段階方式](series/016.md#stage) ／ [入れ子と室内で列挙・確認・関係の処理を再現する](series/reproduce.md#stage-check) ／ [R5 の語彙・再分割・閾値が中身に与える影響](series/016.md#proposals) ／ [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs)|段階方式の候補列挙と関係確認、自由語による再検出で失った物品を個別に追う。|
|R03|[R3・R4の同一候補で全景と局所判定](questions.md#input)|[全景と切り出しで同じ対象の判定を比較](series/016.md#local) ／ [DINO 候補を再確認するモデル、回答上限、欠落名の救済](series/016.md#home-recheck) ／ [検出と関係判定を入れ替えた二要因の効果](series/015.md#factor)|全景と局所画像に渡した候補を揃え、追加の検出と同じ候補の再確認を分ける。|
|R04|[全景・60%タイル・例外時2段再分割・候補上限](questions.md#tiles)|[R5 の語彙・再分割・閾値が中身に与える影響](series/016.md#proposals) ／ [箱・中身を見つけ、同じ判定に入れられたか](series/016.md#grid-items) ／ [倉庫写真の分割と小さい荷物の検出](series/016.md#rack-tile) ／ [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words) ／ [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) ／ [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) ／ [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) ／ [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs) ／ [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)|重複除去や候補上限の前後で正解物品と親が残るかを確認。タイル数だけで評価しない。|
|R05|[OCR、拡大、文字・巻・番号](questions.md#books)|[DINO の切り出しと正解位置で文字の読み取りを比較](series/016.md#book-read) ／ [同種の本から指定の巻を選べるか](series/016.md#labels) ／ [1秒ごとの実写動画検索に OCR を加える](series/016.md#video-ocr) ／ [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) ／ [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials)|文字が読める対象に限定した値と、全対象の値を併記。巻・番号・別個体の誤認を分ける。|
|R06|[総当たりと親・左右隣接・近傍3件](questions.md#budget)|[親・左右・近傍だけに関係判定を絞れるか](series/016.md#prune) ／ [判定回数を揃えて物品と親を同時提示](series/016.md#grouping) ／ [入れ子収納で中身から直接の親箱まで残ったか](series/reproduce.md#direct) ／ [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) ／ [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) ／ [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) ／ [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) ／ [箱の60枚でQwenとGemmaの直接生成と再判定で止まった箇所](series/reproduce.md#box-responses) ／ [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) ／ [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)|親子が候補に残った割合、関係判定回数、取り違えを同じ対象で比較する。|
|R07|[単発候補の維持と複数コマ支持](questions.md#last-seen)|[連続撮影の予備試験と隣接・支持・項目順](series/016.md#baselines) ／ [同一個体を追うときの DINO 閾値の影響](series/016.md#tracking) ／ [外見・印字・親容器を使う追跡と検索](series/016.md#context) ／ [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) ／ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) ／ [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) ／ [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history)|単発の目撃を捨てたときに、正しい最後の時点まで消えた事例を確認する。|
|H01|[個体・容器・固定位置、異時点の同一性](questions.md#track)|[カメラ移動と時間間隔をまたぐ追跡に印字を使う](series/016.md#home-track) ／ [外見・印字・親容器を使う追跡と検索](series/016.md#context) ／ [移動後に同じ物を探し直す](series/016.md#reappear) ／ [箱の約19秒で過去の画像を何枚使うと候補が変わるか](series/reproduce.md#anchor-time) ／ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) ／ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) ／ [箱の動画で検出結果を固定し、末尾1枚、8枚、60枚で候補を比べる](series/reproduce.md#box-control) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) ／ [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) ／ [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) ／ [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials)|個体と容器と位置を別IDとして扱う。同じ種類の別の物を再発見と数えない。|
|H02|[直接の親、祖先、方向と不明](questions.md#nested)|[入れ子収納で中身から直接の親箱まで残ったか](series/reproduce.md#direct) ／ [入れ子収納の全72条件をどう比較するか](series/016.md#grid) ／ [写真を指定して探すとき候補を何件出すか](series/016.md#where) ／ [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) ／ [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) ／ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) ／ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) ／ [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) ／ [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) ／ [同じ424枚の単体方式と211枚のDINO併用で物体や関係を出せたか](series/reproduce.md#graph-pairs) ／ [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)|直接の親、全祖先、逆向き、不明を別集計。親が正しくても経路全体は誤る場合がある。|
|H03|[収納・取出し・通過、容器と物品の履歴](questions.md#action)|[出し入れの判定に DINO 候補を添える](series/016.md#action-d) ／ [5収録で直接目撃と後続の根拠を同時検索](series/reproduce.md#storage) ／ [物品を最後に見た時とその後の移動を両方引用できるか](series/016.md#timeline)|収納・取出し・通過と容器自体の移動を分け、起きた時刻を元の画像で確認する。|
|H04|[回顧検索と期限時点で再構築する検索](questions.md#close)|[質問時刻までの記録で閉じた容器の移動を追う](series/016.md#cutoff) ／ [後から増えた映像が過去の検索に及ぼす影響](series/016.md#history) ／ [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) ／ [箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders)|後続映像の利用可否を揃え、質問の時点より後の情報が混ざる影響を調べる。|
|S01|[I0〜I4を同じ候補・質問で比較](questions.md#frame-search)|[同じ映像で名称・属性・親・時刻の索引を比較](series/016.md#indexes) ／ [実写 K2 の順位と質問時刻での打ち切り](series/016.md#rank) ／ [実写36枚で質問の対象を写真と枠まで照合](series/reproduce.md#scene) ／ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) ／ [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) ／ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all)|同じ物品の同じ候補集合に対する索引・順位の差を比較。候補自体が欠けた例は別に示す。I1〜I3で名詞だけを探す場合とI4で最後の時点を求める場合を分ける。|
|S02|[I2・I4の文字、画像、順位統合](questions.md#image-search)|[同じ映像で名称・属性・親・時刻の索引を比較](series/016.md#indexes) ／ [11動画を横断した時刻検索と収録内検索](series/reproduce.md#probes) ／ [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) ／ [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) ／ [同じ机や戸棚で日本語の質問に対する順位と枠を比較する](series/reproduce.md#tum-search) ／ [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) ／ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) ／ [98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit) ／ [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs)|文字列・画像・統合順位を同じ候補と質問で比較し、探索範囲と同順位の扱いを固定する。|
|S03|[I5前後3秒とI6全編質問時再検索](questions.md#requery)|[動画で質問したときに、時刻を絞る方法と全コマを見る方法を比べる](series/reproduce.md#requery) ／ [同じ机で最後の候補時刻が合うと、物品の枠も合うか](series/reproduce.md#desk-i5) ／ [日本語の質問から I5 再確認用のコマへ](series/016.md#bridge)|質問後に見直す区間・全編と、先に保存した候補を区別。再検索の正解がない場合は応答状況まで。|
|S04|[新しい日本語文と英語文で検索](questions.md#frame-search)|[日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) ／ [11動画を横断した時刻検索と収録内検索](series/reproduce.md#probes) ／ [登録語の選び方と日本語検索への影響](series/016.md#lexical)|新しい日本語・英語の質問、既知の辞書、登録時のラベルとの重なりを確認する。|
|S06|[単語辞書を広げたときの回収と誤認](questions.md#dino-words)|[DINO の照会語と規則で収納関係を増やす](series/016.md#vocab) ／ [箱と中身で語彙を使い分ける](series/016.md#expanded) ／ [登録語の選び方と日本語検索への影響](series/016.md#lexical) ／ [DINOが名前を出せる範囲と、小物の検出・質問別の成績](series/reproduce.md#photo-words)|辞書拡大で増えた正しい候補と誤認した候補を同時に計数する。|
|S05|[検出ラベル・説明・位置履歴と対象の枠](questions.md#guide)|[物品の候補を1件から3件に増やす](series/reproduce.md#location) ／ [収納写真で位置・名前・読める印字のどこが欠けたか](series/016.md#visible) ／ [最後に見た写真から収納先までたどる](series/016.md#continuity) ／ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) ／ [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) ／ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) ／ [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series)|説明語・名前・位置履歴のどれが対象物と枠の特定に役立ったかを比較する。|
|E01|[撮影・抽出・物体発見の分母](questions.md#sampling)|[実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) ／ [収納写真で位置・名前・読める印字のどこが欠けたか](series/016.md#visible) ／ [日用品の可視領域、検出、商品名による動画検索](series/016.md#home) ／ [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) ／ [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) ／ [途中の3時点で選び直すと先頭は変わるか。机2本と箱1本](series/reproduce.md#deadline-first) ／ [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) ／ [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) ／ [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) ／ [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)|撮影済み、コマ採用、検出、名称一致を段階別に数える。後段に届いた例だけで評価しない。|
|E02|[個体・経路・時刻・根拠を同時に採点](questions.md#guide)|[物品の候補を1件から3件に増やす](series/reproduce.md#location) ／ [3D全8場面の物品・時刻・経路と追加視点](series/reproduce.md#render) ／ [物品を最後に見た時とその後の移動を両方引用できるか](series/016.md#timeline) ／ [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) ／ [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials)|物品・経路・時刻・根拠を同時に満たしたかを問ごとに確認。部分成功と完全成功を分離。|
|E03|[一覧、個数、時系列、不明と不在](questions.md#crowded)|[直接回答、位置検出、グラフからの個数](series/016.md#count-graph) ／ [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) ／ [5収録で直接目撃と後続の根拠を同時検索](series/reproduce.md#storage) ／ [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) ／ [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) ／ [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) ／ [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs)|一覧、個数、不在、中身不明、時系列で正解の定義を分ける。空回答は単独で不在の証拠にならない。|
|E04|[正解情報を段階的に置換し原因を絞る](questions.md#pool)|[外箱だけ見えるときに根拠が残る収納経路](series/016.md#oracle) ／ [台本画像の不足時刻と情報を補う対照](series/016.md#script) ／ [入れ子収納で中身から直接の親箱まで残ったか](series/reproduce.md#direct) ／ [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) ／ [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) ／ [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) ／ [合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) ／ [物品と収納先の位置、親候補の絞り込み、関係の段階別の失敗](series/reproduce.md#diagram-parent) ／ [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) ／ [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) ／ [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma)|正解の枠、同一個体、親、履歴、質問解釈を順に置き換え、残る失敗を追う。|
|E05|[場所別統計とペア比較](questions.md#generalize)|[016の要求、場面、条件と未完の対応](series/016.md#coverage) ／ [評価画像の出典と既存画像の類似](series/015.md#overlap-source) ／ [収納写真の重複と同じ作者を除いた感度分析](series/016.md#duplicate)|同じ場所内の質問・コマを独立な場所として数えず、比較可能な対応組と不足数を示す。|
