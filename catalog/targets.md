# 実用の目標ごとに分析先を選ぶ

[結果カタログ](README.md) ｜ [目標と原表の一覧](targets.tsv) ｜ [指標の定義](../experiments/016/SEARCH.md#L57) ｜ [目標値を置いた計画](../experiments/ROADMAP.md#L51) ｜ [評価に足りないもの](questions.md#gaps)

**今の結果で調べられるのは、発見・記録・検索の各段階です。** 目安は独立評価の前に置いた暫定値です。表の数値を実測値や合格判定として使わないでください。 先に指標を選び、「最初の表」で比較単位と列を確認します。具体的な検証手順と不足する記録は各指標の下にあります。

|知りたいこと|暫定の目安|最初の表の対象|最初の分析資料|
|---|---|---|---|
|[映像から見える物品を拾えるか](#recall)|95%以上|[全体と8場面](examples.md#series-recall)|[合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series)|
|[最初の案内だけで所在と時刻が分かるか](#top1)|90%以上|[実写の所在16問での候補数](examples.md#guide)|[物品の候補を1件から3件に増やす](series/reproduce.md#location)|
|[3候補を確認すれば正解に着けるか](#hit3)|95%以上|[同じ写真と日本語の質問を使ったDINO 11条件](examples.md#rank-photo)|[静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search)|
|[箱や棚の直下の物品を列挙できるか](#direct)|90%以上|[指定した収納先の直下を尋ねる10問。各26方式](examples.md#contents)|[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel)|
|[内箱や袋をたどって中身を漏れなく列挙できるか](#recursive)|90%以上|[関係の種類と判定モデル](examples.md#nested)|[入れ子収納の全72条件をどう比較するか](series/016.md#grid)|
|[所在を断定した案内に誤りはどれだけあるか](#error)|2%以下|[実写の所在16問での候補数](examples.md#guide)|[写真を指定して探すとき候補を何件出すか](series/016.md#where)|
|[どれだけの質問に回答できたか](#coverage)|設定なし|[実写の所在16問での候補数](examples.md#guide)|[写真を指定して探すとき候補を何件出すか](series/016.md#where)|
|[見えない中身や根拠の弱い所在を断定していないか](#unsupported)|設定なし|[倉庫で中身が見えない2問。各26方式](examples.md#opaque)|[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel)|
|[中身の個数をいくつ間違えるか](#mae)|設定なし|[画像群と検出条件](examples.md#crowded)|[実写の箱で同型品と重なった日用品の位置・数を数える](series/016.md#bin)|
|[最後に直接見えた時刻へ戻れるか](#last)|設定なし|[別の25動画の注釈がある68問](examples.md#last-seen)|[別の公開動画25本で最終目撃と所在案内を検証](series/016.md#action-valid)|

## 全指標で確認すること

- [独立した実写と未使用問](questions.md#generalize)を区別します。8場面の独立24か所での3時点の撮影、未使用240問、独立した人の確認は揃っていません。投じた推論数や同じ写真を使った方式数で場所数を増やさないでください。
- [同じ画像を使った結果](cohorts.md)を先に調べ、同じ場所・同じ質問で差を取ります。実写と合成、開発用と独立評価用を分け、[場所別と全問の値](../experiments/016/SEARCH.md#L71)、分母、欠測、失敗を示します。
- [誤案内率](#error)には[回答率](#coverage)と[根拠不足での断定率](#unsupported)を、[一覧](#direct)には[個数の誤差](#mae)を並べます。分母が0なら算出不能です。
- 最初の表は論点の切り分けに使う抜粋です。原表や検索画面で方式と設問を指定し、対象が同じか、注釈が何を保証するかを確認してください。

<a id="recall"></a>

## 映像から見える物品を拾えるか

**暫定目標　95%以上**　原映像で判別できる個体と所在区間の組を分母にする。区間内の同じコマで種別が正しく、枠のIoUが0.5以上になった組を一度だけ数える。　[定義](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/016/SEARCH.md#L61) ／ [計画](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/ROADMAP.md#L57)

**最初に開く表**　[全体と8場面](examples.md#series-recall)　合成図の388区間で保存枚数、位置の一致、同じ検出名への偏りを調べる。次に実写で同じ物品の時刻、枠、種類を照合する。

分析に使う資料　[合成図288枚で物品を見つけるしきい値と保存枚数](series/reproduce.md#diagram-series) → [家庭用品の枠・名称・検索を通した再集計](series/reproduce.md#house) → [実写の箱で同型品と重なった日用品の位置・数を数える](series/016.md#bin) → [実写14収録のコマ選択と DINO・Qwen・Gemma](series/016.md#frames) → [カメラ移動と時間間隔をまたぐ追跡に印字を使う](series/016.md#home-track) → [動画14本の検出枠・しきい値・上限・親の効果を見る](series/reproduce.md#k2-detection) → [連写した合成図288枚でQwenが名前と所在を記録できるか](series/reproduce.md#diagram-trials) → [連写でGemmaとQwenが拾った物品、親の枠と関係の失敗を照合する](series/reproduce.md#diagram-gemma) → [候補をQwenで選び直すとき、DINOの追加で変わるコマと物品](series/reproduce.md#diagram-verify-q) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views)

関連する問い　[連続撮影で一度でも物品を拾えた割合はどう変わるか](questions.md#series-recall) ／ [位置は合うのに消しゴムやケーブルを名前で探せないのはなぜか](questions.md#series-label) ／ [何枚かだけ保存しても一瞬写る物や通常の物を拾えるか](questions.md#series-mask) ／ [物の位置は合うのに名前で見つからないのはなぜか](questions.md#detect-name) ／ [箱に多数の物が重なっていても、何個どこにあるか](questions.md#crowded) ／ [どのコマを保存し、どの順に検索するか](questions.md#sampling) ／ [カメラが動いた後も同じ個体として追跡できるか](questions.md#track) ／ [DINOのしきい値を下げると探せる候補と確定件数はどう変わるか](questions.md#dino-floor) ／ [合成図の同じ物を繰り返し撮ると、Qwen単体で名前と親まで残せたか](questions.md#trial-q) ／ [DINOとQwenは合成図で同じ物品を見つけているか](questions.md#trial-pair) ／ [同じ288枚でGemmaとQwenのどちらがどの場面の物品を拾えたか](questions.md#trial-g) ／ [Qwenが見つけた物をGemmaもすべて見つけたか](questions.md#trial-overlap) ／ [QwenとGemmaの枠にDINOの枠を追加すると、Qwenは物品を多く見つけるか](questions.md#trial-dino-q) ／ [DINOの枠は何枚で増え、Qwenは物品と親の枠を残せたか](questions.md#trial-choices-q) ／ [再判定の前から物品の候補がなかったのか、Qwenが採用しなかったのか](questions.md#trial-loss-q) ／ [連写した合成図で、物品の位置・名前・正しい収納先が最も多く合う方式は同じか](questions.md#trial-matrix) ／ [Gemmaで再判定する場合、両モデルの候補にDINOを追加する効果は場面で変わるか](questions.md#trial-dino-g) ／ [同じ候補、同じ指示文を送ったとき、QwenとGemmaは同じ枠を採用するか](questions.md#trial-same) ／ [DINOの設定や再判定で見つかる物品が増えると、検索の1位も増えるか](questions.md#view-detect) ／ [3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか](questions.md#view-blocked) ／ [倉庫のコンテナを別方向から撮り足すと、同じ物品を何件見つけられるか](questions.md#camera-angle) ／ [多段収納では別の角度から撮ると、物品が見えても種類は分からないままか](questions.md#camera-nested)

**読み方**　台本の位置一致や粗い item 分類だけで、実写の品種まで識別できたとは判定できない。選択漏れと検出漏れを分ける。

**実用判定に必要なもの**　原映像での個体別の可視区間、同じコマでの種別と枠の参照、コマの選択記録が必要。

[検証目的](conditions.md#purposes)　E01 撮影・抽出・物体発見の分母 ／ K02 K0〜K4、等枚数、全数と診断区間 ／ K04 短時間の露出・遮蔽・カット ／ H01 個体・容器・固定位置、異時点の同一性

~~~powershell
python -X utf8 catalog/query.py --example series-recall
~~~

<a id="top1"></a>

## 最初の案内だけで所在と時刻が分かるか

**暫定目標　90%以上**　回答可能な単一対象の所在・時刻問が分母。1位が正しい個体を指し、指定時点の経路と根拠区間もすべて合った問を数える。棄権と欠測を分母に残す。　[定義](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/016/SEARCH.md#L63) ／ [計画](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/ROADMAP.md#L58)

**最初に開く表**　[実写の所在16問での候補数](examples.md#guide)　静止画で物品、直接の親、経路を順に照合する。次に動画で最終観測区間への命中と原画への移動を点検する。

分析に使う資料　[物品の候補を1件から3件に増やす](series/reproduce.md#location) → [写真を指定して探すとき候補を何件出すか](series/016.md#where) → [静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [別の公開動画25本で最終目撃と所在案内を検証](series/016.md#action-valid) → [5収録で直接目撃と後続の根拠を同時検索](series/reproduce.md#storage) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

関連する問い　[候補を複数提示すると正解が増えるか、誤案内が増えるか](questions.md#guide) ／ [棚の何段目にどの瓶や容器があるか](questions.md#shelf) ／ [1枚の写真で検出を増やすと「どこ」の1位は増えるか](questions.md#rank-photo) ／ [最後に見た時刻と、その時の位置を同時に当てられるか](questions.md#last-seen) ／ [箱を閉じて運んだ後、物品の履歴を復元できるか](questions.md#close) ／ [正しい名前を補うだけで、どこにいつあったかまで探せるか](questions.md#series-route) ／ [DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか](questions.md#refine-photo) ／ [写真を1枚外すだけで、方式間の差の向きは変わるか](questions.md#still-robust) ／ [Gemmaで選び直したグラフで、後から所在や中身を検索できたか](questions.md#trial-search-g) ／ [3Dの棚、箱、部屋、机などで、最初の候補に目当ての物品が来る方式はどれか](questions.md#view-top) ／ [物品が1位で見つかるのに、部屋から収納先までの完全な経路が出ないのはなぜか](questions.md#view-path)

**読み方**　別々の写真と動画で得た正解率を掛け合わせても、同じ問で全部が正しかった割合は求まらない。

**実用判定に必要なもの**　同一の未使用問に対する個体ID、時点付き全経路、許容する根拠区間、引用コマの判定が必要。

[検証目的](conditions.md#purposes)　E02 個体・経路・時刻・根拠を同時に採点 ／ G01 保存記録から日本語で所在を調べる ／ G04 時刻と原本への復元 ／ H02 直接の親、祖先、方向と不明

~~~powershell
python -X utf8 catalog/query.py --example guide
~~~

<a id="hit3"></a>

## 3候補を確認すれば正解に着けるか

**暫定目標　95%以上**　Top 1と同じ全設問を使う。同一個体・時区間・経路の別コマを重複排除した上で、3位までに個体・経路・根拠区間が同時に合う問を数える。　[定義](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/016/SEARCH.md#L63) ／ [計画](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/ROADMAP.md#L59)

**最初に開く表**　[同じ写真と日本語の質問を使ったDINO 11条件](examples.md#rank-photo)　1位、上位3件、全順位のどこかで正例枠に届いた問を比較する。候補自体の欠落と、同点や重複による順位の差を分ける。

分析に使う資料　[静止画38枚で検出枠と日本語の検索順位を照合する](series/reproduce.md#photo-search) → [写真を指定して探すとき候補を何件出すか](series/016.md#where) → [11動画を横断した時刻検索と収録内検索](series/reproduce.md#probes) → [実写8収録で場所を尋ねたときの候補と順位を照合する](series/reproduce.md#ego-search) → [98試行の入力、CPUの読み込みと同じ入力を再利用した場合の順位](series/reproduce.md#deadline-audit) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [静止画38枚でDINOの候補をQwenとGemmaで再判定する](series/reproduce.md#still-refine) → [静止画23方式の対照と、写真1枚を除いたときの差の範囲](series/reproduce.md#still-pairs) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

関連する問い　[1枚の写真で検出を増やすと「どこ」の1位は増えるか](questions.md#rank-photo) ／ [正例の枠が残っているのに「本」が26位になった理由は何か](questions.md#tie-order) ／ [候補を複数提示すると正解が増えるか、誤案内が増えるか](questions.md#guide) ／ [連続動画を日本語で探すと、元の場面に戻れるか](questions.md#frame-search) ／ [実写の候補をE5・SigLIP・文字検索で並べると何が変わるか](questions.md#ego-rank) ／ [計算したベクトルを再利用すると上位3件の並びまで変わるか](questions.md#encoder-top3) ／ [正しい名前を補うだけで、どこにいつあったかまで探せるか](questions.md#series-route) ／ [DINOの枠をQwenやGemmaで選び直すと、静止画で物を探しやすくなるか](questions.md#refine-photo) ／ [写真を1枚外すだけで、方式間の差の向きは変わるか](questions.md#still-robust) ／ [3Dの棚、箱、部屋、机などで、最初の候補に目当ての物品が来る方式はどれか](questions.md#view-top) ／ [物品が1位で見つかるのに、部屋から収納先までの完全な経路が出ないのはなぜか](questions.md#view-path)

**読み方**　同じ物の似た3コマは3つの案内に数えない。計算を再利用したときの上位3件の一致も、検索の正解率とは分ける。候補が出た、正しい枠があった、正しい経路まで示した、の3段階は別々に扱う。

**実用判定に必要なもの**　候補ごとの個体と時区間、経路、評価前に固定した重複排除規則、全候補の順位が必要。

[検証目的](conditions.md#purposes)　E02 個体・経路・時刻・根拠を同時に採点 ／ S01 I0〜I4を同じ候補・質問で比較 ／ S02 I2・I4の文字、画像、順位統合 ／ H01 個体・容器・固定位置、異時点の同一性

~~~powershell
python -X utf8 catalog/query.py --example rank-photo
~~~

<a id="direct"></a>

## 箱や棚の直下の物品を列挙できるか

**暫定目標　90%以上**　指定収納先の直下の物品集合を照合する。正しく含めた件数をTP、余分をFP、漏れをFNとして F1 = 2TP / (2TP + FP + FN)。空集合同士の一致は別に示す。　[定義](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/016/SEARCH.md#L64) ／ [計画](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/ROADMAP.md#L60)

**最初に開く表**　[指定した収納先の直下を尋ねる10問。各26方式](examples.md#contents)　一覧を作れたかを確認し、物品と親の両方に枠があるときの逆向き、誤接続、未接続を物品別に調べる。

分析に使う資料　[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) → [物品を列挙した候補が正しい所在案内につながるか](series/reproduce.md#links) → [直接回答、位置検出、グラフからの個数](series/016.md#count-graph) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

関連する問い　[箱や棚の中身が一覧に出ないのは、どの段階で失敗したからか](questions.md#contents) ／ [物品と箱の枠が全部そろっても一覧が間違うのはなぜか](questions.md#inventory-edge) ／ [どの箱に何が入っているか、似た箱を区別できるか](questions.md#boxes) ／ [箱に多数の物が重なっていても、何個どこにあるか](questions.md#crowded) ／ [収納の一覧が空のとき、本当に空か調査が不足かを区別できるか](questions.md#series-query) ／ [Gemmaで選び直したグラフで、後から所在や中身を検索できたか](questions.md#trial-search-g) ／ [最上位の部屋を除き、机や箱などの直接の収納先だけなら分かるか](questions.md#view-parent) ／ [3Dの質問で箱の中身を過不足なく返せたか。入れ子と直下を分けて調べたい](questions.md#view-contents)

**読み方**　グラフ生成失敗や収納先の見落としは、空の箱を正しく答えたことにはならない。直下の中身に孫の物品を加えない。

**実用判定に必要なもの**　独立した実写で時点ごとの直下の現物ID、空箱の正解、同一品の重複判定が必要。

[検証目的](conditions.md#purposes)　E03 一覧、個数、時系列、不明と不在 ／ H02 直接の親、祖先、方向と不明 ／ G01 保存記録から日本語で所在を調べる

~~~powershell
python -X utf8 catalog/query.py --example contents
~~~

<a id="recursive"></a>

## 内箱や袋をたどって中身を漏れなく列挙できるか

**暫定目標　90%以上**　収納先から下位の容器を再帰的にたどった対象物品の集合を照合する。直接と同じ式でF1を別に計算し、重複物品と空集合同士を分ける。　[定義](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/016/SEARCH.md#L64) ／ [計画](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/ROADMAP.md#L60)

**最初に開く表**　[関係の種類と判定モデル](examples.md#nested)　合成の多段収納で親子の辺、2段経路、探索方向の順に見る。枠、品名、向きのどこで途切れるかを調べる。

分析に使う資料　[入れ子収納の全72条件をどう比較するか](series/016.md#grid) → [箱・中身を見つけ、同じ判定に入れられたか](series/016.md#grid-items) → [合成図の物品と親の位置、名前、関係の向きを照合する](series/reproduce.md#diagram-links) → [外箱だけ見えるときに根拠が残る収納経路](series/016.md#oracle) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

関連する問い　[多段の入れ子で物品から内箱・外箱までたどれるか](questions.md#nested) ／ [箱と中身が両方見つかっても矢印が逆になるか](questions.md#diagram-arrow) ／ [箱や棚の中身が一覧に出ないのは、どの段階で失敗したからか](questions.md#contents) ／ [閉じたコンテナを見て中身を断定しなかったのか、容器自体を見逃したのか](questions.md#opaque) ／ [収納の一覧が空のとき、本当に空か調査が不足かを区別できるか](questions.md#series-query) ／ [Gemmaで選び直したグラフで、後から所在や中身を検索できたか](questions.md#trial-search-g) ／ [最上位の部屋を除き、机や箱などの直接の収納先だけなら分かるか](questions.md#view-parent) ／ [3Dの質問で箱の中身を過不足なく返せたか。入れ子と直下を分けて調べたい](questions.md#view-contents)

**読み方**　正しい辺の割合や2段経路の命中率は再帰的な集合F1と異なる。同じ合成図の条件違いは独立した実写に加えない。

**実用判定に必要なもの**　参照する全階層と現物ID、容器自体を含める範囲、重複・循環の処理、閉じた箱の履歴が必要。

[検証目的](conditions.md#purposes)　E03 一覧、個数、時系列、不明と不在 ／ H02 直接の親、祖先、方向と不明 ／ H03 収納・取出し・通過、容器と物品の履歴

~~~powershell
python -X utf8 catalog/query.py --example nested
~~~

<a id="error"></a>

## 所在を断定した案内に誤りはどれだけあるか

**暫定目標　2%以下**　所在を断定した回答が分母。個体、所在、時刻の一つ以上を誤った回答を一度だけ数える。断定が0件なら率は算出できない。　[定義](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/016/SEARCH.md#L66) ／ [計画](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/ROADMAP.md#L61)

**最初に開く表**　[実写の所在16問での候補数](examples.md#guide)　実写の所在問で回答を控えた件数と誤った経路を確認し、不在問と証拠不足問も別に調べる。回答率と併読する。

分析に使う資料　[写真を指定して探すとき候補を何件出すか](series/016.md#where) → [複数の親候補と重複した机に対する案内を一つにする](series/016.md#resolve) → [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [別の公開動画25本で最終目撃と所在案内を検証](series/016.md#action-valid)

関連する問い　[候補を複数提示すると正解が増えるか、誤案内が増えるか](questions.md#guide) ／ [見えていない物や存在しない物への誤案内を防げるか](questions.md#absent) ／ [閉じたコンテナを見て中身を断定しなかったのか、容器自体を見逃したのか](questions.md#opaque) ／ [最後に見た時刻と、その時の位置を同時に当てられるか](questions.md#last-seen)

**読み方**　要確認の候補を見せただけの件数と、誤った所在を断定した件数は分ける。未注釈に対する候補は正誤不明。

**実用判定に必要なもの**　最終表示が断定・候補・保留のどれかを固定し、発話単位で個体・所在・時刻の正誤を判定する必要がある。

[検証目的](conditions.md#purposes)　E03 一覧、個数、時系列、不明と不在 ／ E02 個体・経路・時刻・根拠を同時に採点 ／ H03 収納・取出し・通過、容器と物品の履歴

~~~powershell
python -X utf8 catalog/query.py --example guide
~~~

<a id="coverage"></a>

## どれだけの質問に回答できたか

**併記する指標　設定なし**　対象とする質問群の全問に対し、回答した問の割合を示す。回答可能、不明、不在を分け、保留、候補のみ、欠測、処理失敗の件数も残す。　[定義](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/016/SEARCH.md#L66) ／ [計画](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/ROADMAP.md#L63)

**最初に開く表**　[実写の所在16問での候補数](examples.md#guide)　1候補と複数候補にしたときの表示件数を比べる。次に収納一覧でグラフの失敗、収納先の見落とし、空の回答を切り分ける。

分析に使う資料　[写真を指定して探すとき候補を何件出すか](series/016.md#where) → [両モデルの合意と物品・収納先の候補被覆](series/016.md#agree) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [合成図288枚の14方式で、同じ候補の採用と親子関係の競合を比較する](series/reproduce.md#diagram-verify-g) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine) → [倉庫と多段収納の追撮54枚で新たに見つかった物品を確かめる](series/reproduce.md#render-views) → [異なる写真で同じ応答を返した場合と、同じ要求を繰り返した場合を調べる](series/reproduce.md#direct-replies) → [TUMでQwenの説明文とグラフをDINO標準とコマごとに比べる](series/reproduce.md#tum-direct-q) → [生成が途中で止まる理由を、出力上限・文脈枠・本文の反復から調べる](series/reproduce.md#gen-limits) → [同じコマでQwen・Gemmaの直接生成とDINO標準の検出を比べる](series/reproduce.md#tum-pair) → [生成上限を延ばした実験014と016の同一入力を照合する](series/reproduce.md#cap-extension)

関連する問い　[候補を複数提示すると正解が増えるか、誤案内が増えるか](questions.md#guide) ／ [箱や棚の中身が一覧に出ないのは、どの段階で失敗したからか](questions.md#contents) ／ [動画の1枚だけで探す場合と、撮影履歴まで使う場合の差は何か](questions.md#single-history) ／ [閉じたコンテナを見て中身を断定しなかったのか、容器自体を見逃したのか](questions.md#opaque) ／ [収納の一覧が空のとき、本当に空か調査が不足かを区別できるか](questions.md#series-query) ／ [Gemmaで選び直したグラフで、後から所在や中身を検索できたか](questions.md#trial-search-g) ／ [3D画像で両モデルの候補がそろわず、再判定へ進めなかった枚数はどれくらいか](questions.md#view-blocked) ／ [別の角度から撮影したのに、再判定がほとんど動かなかった条件はあるか](questions.md#camera-blocked) ／ [説明文は返ってもグラフに物体を残せない画像は、同じ755枚で何枚あるか](questions.md#direct-pair) ／ [自分自身への関係を8回出した時点で止めると、有効な物体も失うか](questions.md#direct-signal) ／ [机や戸棚の代表画像では出た物体が、同じ映像の別の時点でも記録されるか](questions.md#tum-q-new) ／ [実写の連続画像で反復警報を使うと、どの出力を早く止め過ぎるか](questions.md#tum-q-alert) ／ [Qwenが机の映像で出力上限に達したのは、文脈が短かったからか、反復したからか](questions.md#limit-current) ／ [出力の枠が短いとき、文脈を使い切ったとき、文字列を繰り返したときをどう区別するか](questions.md#limit-context) ／ [自己関係が何件続いても、その後に物体をきちんと書き終える可能性があるか](questions.md#limit-warning) ／ [自己関係16件を待つ判定は、後続のコマでも物体を残せるか](questions.md#limit-transfer) ／ [物体IDがすべて異なっていても、同じ物体を書き続けていないか](questions.md#limit-objects) ／ [DINOとQwenの名称が合わないのは、候補の選び方や照会語の影響か](questions.md#tum-q-names) ／ [Qwenのグラフが途中で切れたのは出力上限か、文脈枠不足か、反復か](questions.md#tum-q-end) ／ [冒頭で同じ形の自己関係が何件続いたら、物体を失わずに反復を検知できたか](questions.md#tum-q-rules) ／ [机・オフィス・戸棚の代表画像6枚を1枚ずつ比べると、どちらのモデルで物体と関係が残るか](questions.md#tum-pilot-pair) ／ [512で切れたGemmaの日用品判定は、何トークンで回答を終えられたか](questions.md#cap-gemma) ／ [上限を延ばしても、Qwenが同じ文を繰り返した実例はあるか](questions.md#cap-qwen) ／ [同じコマで、QwenとGemmaの片方だけが物体や関係を残したのは何枚か](questions.md#tum-both-graphs) ／ [同じ写真で説明とグラフの出力上限・文脈枠・反復はどちらのモデルに多いか](questions.md#tum-both-end) ／ [長さでは止まっていないのに、物体名の空欄や不採用の関係でグラフが使えなかったか](questions.md#tum-both-invalid) ／ [Qwen・Gemma・DINOのうち、同じ写真で検出位置と物体名が一致しやすい組はどれか](questions.md#tum-both-overlap) ／ [同じ写真でQwenもGemmaもグラフが打ち切られたのは何枚か](questions.md#tum-both-same) ／ [反復していても文字の周期が長いために見逃した例は何件か](questions.md#tum-both-period) ／ [QwenとGemmaの出力上限に達したら、全部がループなのか](questions.md#prior-stop-limits) ／ [同じ語句を繰り返さず、数字だけを増やし続けた出力はあるか](questions.md#prior-stop-numeric) ／ [打ち切られたグラフに続きを書き足しても不合格になるものは何件か](questions.md#prior-stop-prefix) ／ [グラフの打ち切りで、DINOを併用しても次の再判定に進めないのは何枚か](questions.md#tum-both-ready) ／ [直接生成が打ち切られた画像をDINOの候補で再判定すると、物体を記録できるか](questions.md#after-cut-r3) ／ [DINOで候補を出して回答を得ても、探す品物の位置や名前は合うか](questions.md#after-cut-item) ／ [直接生成が途中で止まった合成図では、DINOの検出しきい値を下げると何が変わるか](questions.md#after-cut-low) ／ [Qwenの生成上限を延ばさず反復を抑えると、同じ写真で最後まで書けるか](questions.md#fixed-cap-qwen) ／ [同じ反復抑制をGemmaにも適用すると、使えるグラフは増えたか](questions.md#fixed-cap-gemma) ／ [同じ画像で反復抑制を変えた15枚をまとめると、上限に達したグラフに関係を残せたか](questions.md#fixed-cap-transfer) ／ [予備実験でDINOを使った再判定に実際に送れたコマはいくつか](questions.md#tum-recheck-pilot) ／ [完全な繰り返しのほかに連番や同一単語の多用も起きているか](questions.md#tum-both-numbered) ／ [上限を延ばしても物体名の空欄が残る出力はあるか](questions.md#tum-both-blank) ／ [机やオフィスで動いた方式でも、戸棚に変わると出力が減るか](questions.md#tum-both-scene) ／ [Qwenの直接生成が止まったコマで、DINO併用後に関係は残るか](questions.md#tum-verified-qwen-cut) ／ [Qwenの再判定でも出力上限と文脈枠のどちらかに達するか](questions.md#tum-verified-qwen-limits) ／ [直接生成からQwenで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](questions.md#tum-verified-qwen-delta) ／ [Qwenで両方式とも実行できたコマだけを比較するとどうなるか](questions.md#tum-verified-qwen-joint) ／ [Qwenの再判定で複数の関係を順に繰り返す例はどれだけあるか](questions.md#tum-verified-qwen-cycles) ／ [Gemmaの直接生成が止まったコマで、DINO併用後に関係は残るか](questions.md#tum-verified-gemma-cut) ／ [Gemmaの再判定でも出力上限と文脈枠のどちらかに達するか](questions.md#tum-verified-gemma-limits) ／ [直接生成からGemmaで再判定したとき、関係が出るようになった枚数と出なくなった枚数は](questions.md#tum-verified-gemma-delta) ／ [Gemmaで両方式とも実行できたコマだけを比較するとどうなるか](questions.md#tum-verified-gemma-joint) ／ [Gemmaの再判定で複数の関係を順に繰り返す例はどれだけあるか](questions.md#tum-verified-gemma-cycles) ／ [同じ方式と同じ実写で再判定したときのQwenとGemmaの違いは](questions.md#tum-verified-gemma-models)

**読み方**　候補の有無だけではユーザーに何を回答したかは分からない。回答率と誤案内率を同じ方式、同じ質問群で示す。

**実用判定に必要なもの**　どの表示までを回答に含めるかを先に定め、全問に対する最終回答の記録と回答可能性の判定を揃える。

[検証目的](conditions.md#purposes)　E03 一覧、個数、時系列、不明と不在 ／ G01 保存記録から日本語で所在を調べる ／ S01 I0〜I4を同じ候補・質問で比較

~~~powershell
python -X utf8 catalog/query.py --example guide
~~~

<a id="unsupported"></a>

## 見えない中身や根拠の弱い所在を断定していないか

**併記する指標　設定なし**　証拠が足りず答えを決められない問が分母。その中で具体的な答えを断定した問を数える。確認済みの不在とは分ける。　[定義](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/016/SEARCH.md#L66) ／ [計画](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/ROADMAP.md#L63)

**最初に開く表**　[倉庫で中身が見えない2問。各26方式](examples.md#opaque)　閉じた容器の例で、容器に枠があり主張を控えた場合と、生成や検出ができなかった場合を分ける。不在の写真と対照する。

分析に使う資料　[棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [一般画像で選んだ方式が収納写真で通用するか](series/016.md#transfer) → [日本語質問の変換、順位付け、不在時の案内](series/016.md#retrieval) → [5収録で直接目撃と後続の根拠を同時検索](series/reproduce.md#storage) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search)

関連する問い　[閉じたコンテナを見て中身を断定しなかったのか、容器自体を見逃したのか](questions.md#opaque) ／ [見えていない物や存在しない物への誤案内を防げるか](questions.md#absent) ／ [箱を閉じて運んだ後、物品の履歴を復元できるか](questions.md#close) ／ [収納の一覧が空のとき、本当に空か調査が不足かを区別できるか](questions.md#series-query)

**読み方**　見えない物を「入っていない」と言い切ることも断定。未判定の質問をすべて証拠不足に分類しない。

**実用判定に必要なもの**　現物台帳とその時点までの映像で回答可能性を判定し、最終回答が不明、候補、不在、断定のどれかを記録する必要がある。

[検証目的](conditions.md#purposes)　E03 一覧、個数、時系列、不明と不在 ／ H04 回顧検索と期限時点で再構築する検索 ／ G03 未使用質問と人による独立審査

~~~powershell
python -X utf8 catalog/query.py --example opaque
~~~

<a id="mae"></a>

## 中身の個数をいくつ間違えるか

**併記する指標　設定なし**　各問で回答個数と正解個数の差の絶対値を取り、平均する。直下と再帰を別にし、計算対象数と無回答数、過大・過小の内訳を並べる。　[定義](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/016/SEARCH.md#L64) ／ [計画](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/ROADMAP.md#L63)

**最初に開く表**　[画像群と検出条件](examples.md#crowded)　密集した物品の写真で正解数、候補数、重複を確認する。次に一覧の expected、reported、absolute_error、members_ok を同じ設問・方式で比べる。

分析に使う資料　[実写の箱で同型品と重なった日用品の位置・数を数える](series/016.md#bin) → [DINO の既存候補から重複を抑えて数え直す](series/016.md#count) → [直接回答、位置検出、グラフからの個数](series/016.md#count-graph) → [個数を候補上限に使う効果と親箱の辺での脱落](series/016.md#count-cap) → [棚・箱・部屋・机・本棚・倉庫を含む静止画24枚の基本比較](series/016.md#panel) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search)

関連する問い　[箱に多数の物が重なっていても、何個どこにあるか](questions.md#crowded) ／ [箱や棚の中身が一覧に出ないのは、どの段階で失敗したからか](questions.md#contents) ／ [物品と箱の枠が全部そろっても一覧が間違うのはなぜか](questions.md#inventory-edge) ／ [多段の入れ子で物品から内箱・外箱までたどれるか](questions.md#nested) ／ [収納の一覧が空のとき、本当に空か調査が不足かを区別できるか](questions.md#series-query)

**読み方**　個数が一致しても物品が入れ替わることがある。無回答を無条件に0個へ置換すると、空であるという回答と混ざる。

**実用判定に必要なもの**　現物に基づく収納先別・時点別の個数、同一物の重複処理、欠測時の集計規則が必要。

[検証目的](conditions.md#purposes)　E03 一覧、個数、時系列、不明と不在 ／ H01 個体・容器・固定位置、異時点の同一性 ／ H02 直接の親、祖先、方向と不明

~~~powershell
python -X utf8 catalog/query.py --example crowded
~~~

<a id="last"></a>

## 最後に直接見えた時刻へ戻れるか

**併記する指標　設定なし**　最終直接観測が判定できる問について、提示した根拠コマが参照区間に入ったかを見る。順位別に命中数、時間誤差、移動後に古い所在を示した数を併記する。　[定義](https://github.com/TakashiSasaki/SceneGraph/blob/6117a92b00e5ea561720deb964eba96312a654b6/experiments/016/SEARCH.md#L65)

**最初に開く表**　[別の25動画の注釈がある68問](examples.md#last-seen)　別収録での最後の位置と時刻、収納前の直接観測、質問時点までのコマだけで再構築したときの変化を順に調べる。

分析に使う資料　[別の公開動画25本で最終目撃と所在案内を検証](series/016.md#action-valid) → [5収録で直接目撃と後続の根拠を同時検索](series/reproduce.md#storage) → [出し入れの判定に DINO 候補を添える](series/016.md#action-d) → [動画14本で質問時点までの記録と全期間で選んだ記録を比較](series/reproduce.md#deadline-all) → [中央の1枚、毎秒、変化の周辺、履歴全体の検索を比較する](series/reproduce.md#k2-history) → [台本の所在・中身80問で名前や履歴を補った場合の検索](series/reproduce.md#diagram-search) → [同じ箱の動画60枚を16方式で記録し、いつ見えたかを比較する](series/reproduce.md#box-history) → [箱1本で索引の作り方と検索候補の順位を切り分ける](series/reproduce.md#box-orders) → [3D画像144枚と240問で14方式の検出・検索・経路の失敗箇所を比較する](series/reproduce.md#render-refine)

関連する問い　[最後に見た時刻と、その時の位置を同時に当てられるか](questions.md#last-seen) ／ [箱を閉じて運んだ後、物品の履歴を復元できるか](questions.md#close) ／ [収納、取り出し、入れたふりを区別できるか](questions.md#action) ／ [後から撮った映像が、それ以前の物探しに影響するか](questions.md#cut-time) ／ [毎秒の記録に変化の大きい時点を加えると何秒新しくなるか](questions.md#add-frames) ／ [正しい名前を補うだけで、どこにいつあったかまで探せるか](questions.md#series-route) ／ [箱の動画にQwenやGemmaを加えると、探せる物品や時刻はどう変わるか](questions.md#box-choice) ／ [8枚から60枚に記録を増やすと、QwenやGemmaで何が新たに見つかるか](questions.md#box-extra) ／ [語句と画像・文の順位を合わせると、最後の目撃を優先できるか](questions.md#box-rank) ／ [最後に直接見えた時点と、それより前の正しい物品の画像を区別できるか](questions.md#view-last)

**読み方**　新しい時刻に移っただけでは正解とは言えない。最後に見えた場所、閉じた箱の履歴から推定した場所、現時点での所在を分ける。

**実用判定に必要なもの**　個体別の最後の直接観測区間と移動後の所在、質問の期限、根拠コマと原本の時刻対応が必要。

[検証目的](conditions.md#purposes)　E03 一覧、個数、時系列、不明と不在 ／ H03 収納・取出し・通過、容器と物品の履歴 ／ H04 回顧検索と期限時点で再構築する検索 ／ G04 時刻と原本への復元

~~~powershell
python -X utf8 catalog/query.py --example last-seen
~~~
