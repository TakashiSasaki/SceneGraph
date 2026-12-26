# 合成した8場面で物品と経路の検索を比べる

2026年12月26日 JST ｜ [固定した質問・方式・照合値](protocol.json) ｜ [8場面の内訳](../../../experiments/016/render3d_queries/README.md) ｜ [既存のDINO結果](../../../experiments/016/measurements/ALL_3D.md) ｜ [全体の進捗](../../../experiments/PROGRESS.md)

## 何を同じ条件にするか

棚、多物体の箱、部屋、雑多な机、本棚、倉庫、複数の箱、多段の入れ子収納を各3配置、合計24配置で比べる。各配置は3時点に2視点、計144枚。後から追加した54視点は、死角がどれだけ減ったかを調べる別の集計に使う。元の質問への回答には追加しない。モデルや物品の名前を隠した人手の独立評価には含めない。

今回の比較方法を記録したのはDINOの結果と予備6枚の結果が出た後、残り138枚のQwen・Gemma単体の処理中。質問と回答、画像、検索処理、採点方法は従来の実験016から引き継いだ。QwenとGemmaの単体がそろう前に同じ240問を使うことと、比較する全条件を記録した。

|比較の軸|値|
|---|---|
|物品・グラフの生成|Qwen単体（R1-Q）、Gemma単体（R1-G）、DINOの基本・幾何規則付き・低しきい値・最大12枠（R2-D、R2-geo、R2-low、R2-cap12）|
|検索|I1は品名と別名。I2で色やコード、I3で収納関係、I4で履歴や移動を加える。[各段階の対応範囲](../../../experiments/016/find_history.py)を区別|
|問い|各配置10問、合計240問の原文と同じIDの言い換え各1問。原文と別表現は別々に集計|
|記録数|1方式につき240問×2表現×4段階で1,920件。DINOの4方式が7,680件、単体の2方式が3,840件。合計11,520件。異なる問いは240問|

[検索に使うコマ](../../../experiments/016/render_search.py)は締切時刻までに撮った同一配置の画像だけ。撮影時刻は0秒、0.7秒、60秒、60.7秒、120秒、120.7秒。撮影の空白に当たる30秒時点を尋ねる9問を含む。後のコマをすべて取り除いても検索結果が変わらないことを検査する。

## どの成功を数えるか

|区分|原文の分母|結果の読み方|
|---|---:|---|
|個別物品|120|上位1件・3件で、対象の位置と種類、必要な時刻、部屋から物品までの向きと関係のそろった全経路を順に確認。最終目撃の24問では最後に1画素以上あった時刻を要求|
|中身の集合|48|直接の中身と再帰的な中身を分ける。容器、件数、対象の集合が同じ時点ですべて合ったかを確認|
|移動|24|初回と最後の両時点で正しい経路の記録があったか。移動の瞬間を推定しない|
|空白・閉じた収納・不在の確認|48|候補を出した件数を記録する。候補がないだけでは不在を確認できないため、正答率にはしない|

画像での枠の照合は[可視領域の採点器](../../../experiments/016/render3d_eval/README.md)に従い対応数を最大にする。検索の採点では既存の条件どおり、同じコマ内の全候補と注釈をIoUの大きい順に一対一で対応させる。どちらも基準は0.50。正しい枠が候補の中にあること、正しい候補が上位に来ること、収納経路が正しいことは区別する。

## GPUを使わない再計算

[軽量クローンの手順1](../../MINIMAL.md)を実行する。以下はPython 3.12の標準ライブラリを使用する。フルクローンでは先頭の1行を省く。

~~~powershell
Get-Content -Encoding ascii reproduce/sparse-render.txt | git sparse-checkout add --stdin
py -3.12 -B -X utf8 -S reproduce/test_render_queries.py
py -3.12 -B -X utf8 -S reproduce/render_queries.py --dino-only
~~~

この検算にはDINOの4方式を使う。[検索用グラフ](dino/scenes.json.gz)から各順位を作り直し、ファイルごとの[照合値](dino/complete.json)を確認した後、[参照データ](reference.json.gz)で質問別の[採点](dino/assessments.jsonl.gz)と計測時の[全体結果](../../../experiments/016/measurements/search3d-all-d-v1.json)を再現する。時刻・画像・方式の混入や、質問の欠損と二重計上を検査する。実行中の推論台帳は変更しない。

## 枠の照合と追加視点

~~~powershell
py -3.12 -B -X utf8 -S reproduce/test_render_observations.py
py -3.12 -B -X utf8 -S reproduce/render_observations.py --dino-only
~~~

[元のマスク採点記録](../../../experiments/016/render3d_eval/reports/detectors-144-v1/REPORT.md)を再集計する。部屋・家具・収納箱・物品を合わせて延べ2,634件に可視画素があり、うち1,906件が物品。正解の両端が見えた直接の親子関係は2,405件。位置対応を決めた後の種類一致（`label`）と、種類の一致を条件に最初から対応を取り直す場合（`typed`）を分ける。コードは対象自体に画素があって識別用の文字が設定された場合に集計する。人が文字を読める大きさは条件にしていない。

[追加の撮影](../../../experiments/016/measurements/extra-views-all-81073566.json)は倉庫3配置・多段収納3配置の初回と最後の時点。追加の54枚を使った場合に、元の2枚では位置が合わなかった物品をいくつ新たに記録できたかを、各配置・時点の在庫IDにつき一度だけ数える。

## 基本144枚の結果

**物品の位置を拾えた数と、質問からその品を見つけられた数は別の傾向を示した。** 延べ1,906件の物品の位置は、DINOのしきい値を下げると432件多く合った。一方、原文をI4で検索して1位の品が合ったのは120問中11問から7問になった。共通の7問に加え、通常設定だけで正解した4問はすべて机の場面だった。低しきい値だけの正解はなかった。

[画像別の対応と検査方法](../../../experiments/016/render3d_eval/reports/direct-144-v1/REPORT.md) ｜ [役割・場面別の集計](observations.tsv) ｜ [同じ物を両方式で照合した結果](observation-pairs.tsv.gz)

|方式|有効画像 / 144|物品の位置 / 1,906|位置を決めてから種類も一致 / 1,906|種類も要件にして再対応 / 1,906|直接関係 / 2,405|
|---|---:|---:|---:|---:|---:|
|Qwen単体|76|32|17|17|0|
|Gemma単体|30|211|48|48|6|
|DINO 0.30|144|761|86|224|0|
|同じ枠に幾何規則で親を追加|144|761|86|224|53|
|DINO 0.20|144|1,193|77|240|0|
|DINO 最大12枠|144|487|64|76|0|

- 失敗した画像を分母に残した。直接関係は物品以外の親子も含む。幾何規則のないDINOは関係を出力しない。採点時に台本を入力する検算では可視枠2,634件、両端可視の関係2,405本がすべて一致した。
- Qwenは形式不正10枚と上限終了58枚。有効76枚のうち70枚が空で、6枚に計50物体、関係0本。Gemmaは形式不正96枚と上限終了18枚。有効な30枚に計283物体、関係239本。説明文の正常終了はQwen 111枚、Gemma 144枚。説明文には枠がないので同じ指標では評価しない。
- 両方の直接出力が有効だった19枚に限ると、可視物品251件のうち位置が対応したのは両方10件、Qwenだけ3件、Gemmaだけ187件、どちらでも合わないもの51件。この19枚だけでは全体の性能を代表しない。

### 質問別の検索

[原文と言い換え・各段階の集計](summary.tsv) ｜ [質問別](questions.tsv.gz) ｜ [条件の対比較](pairs.tsv.gz) ｜ [単体の順位を再現するグラフ](direct/scenes.json.gz) ｜ [単体の質問ごとの採点記録](direct/assessments.jsonl.gz) ｜ [計測時の単体の全体結果](../../../experiments/016/measurements/search3d-all-direct-v1.json)

原文の個別物品120問をI4で検索。候補のない質問も分母に含めた。前段失敗ありは、検索時刻までの画像のうち1枚以上で推論が失敗した質問で、候補ありと重なる。

|方式|前段失敗あり|候補あり|対象が1位|対象が3位以内|対象と必要な時刻が1位|全経路が3位以内|
|---|---:|---:|---:|---:|---:|---:|
|Qwen単体|94|0|0|0|0|0|
|Gemma単体|118|14|14|14|13|0|
|DINO 0.30|0|25|11|18|11|0|
|同じ枠に幾何規則で親を追加|0|25|11|17|11|0|
|DINO 0.20|0|30|7|14|7|0|
|DINO 最大12枠|0|20|12|14|12|0|

- Gemmaの1位正解は部屋7問、机4問、本棚3問。DINO 0.30と共通2問、Gemmaだけ12問、DINOだけ9問。仮に正解を見て選べてもこの二つの1位がカバーするのは23問で、実際の併用結果ではない。正しい物が出たことだけで収納先を特定できたとは数えない。
- 中身を過不足なく返せたのは48問中0問、移動の両時点の経路が合ったのは24問中0問で、6方式共通。空白・閉じた収納・不在確認48問ではGemmaだけが1問で候補を出した。不在の正誤は未判定。I4の言い換えの集計も上の表と同じだった。
- 同じ配置の時刻・視点・質問には依存がある。上位件数の差からモデル一般の優劣を決めない。実物や未見の収納場所での成績は別に必要になる。

### 基本144枚をまとめて再計算する

上の軽量取得に続けて以下を実行する。単体の検索3,840件とDINO 7,680件の順位・採点を再構成し、質問別11,520行、集計1,728行、条件対比10,800行を照合する。画像では場面と役割別の1,092行、全可視と両条件有効の5,460対比を照合する。

~~~powershell
py -3.12 -B -X utf8 -S reproduce/render_queries.py
py -3.12 -B -X utf8 -S reproduce/render_observations.py --primary-only
~~~

## 別の角度から54枚を追加した場合

[各時点の可視性と対応](supplementary.tsv) ｜ [単体の全明細](../../../experiments/016/measurements/extra-views-all-7f58a231.json) ｜ [DINOの全明細](../../../experiments/016/measurements/extra-views-all-81073566.json)

各時点で、同じ品が一度でも条件を満たすかを数える。矢印の左は元の2視点、右は追加視点を含む結果。分母は写っていない物も含む台本上の物品。種類も一致の列では、種類一致を要求して位置を対応し直す。T0とT2の物品には重複がある。撮影方向だけを変える間は物を動かしていない。

|場面 / 物品数|画素あり|Qwen 位置|Qwen 種類も一致|Gemma 位置|Gemma 種類も一致|DINO 0.30 位置|DINO 0.30 種類も一致|
|---|---:|---:|---:|---:|---:|---:|---:|
|倉庫 初回 / 105|42→105|8→45|4→16|6→11|0→0|26→101|0→0|
|倉庫 最後 / 105|42→105|8→52|4→18|0→0|0→0|29→101|0→0|
|入れ子 初回 / 21|19→21|0→0|0→0|0→0|0→0|15→17|0→0|
|入れ子 最後 / 21|19→21|0→0|0→0|0→0|0→0|15→17|0→0|

- 倉庫でDINO 0.20を使うと、位置は初回32→103、最後31→103。種類も一致したのは両時点で0→1。別角度で広く見渡せた効果と品名を判断できた効果は異なる。
- 追加54枚のQwenは直接の生成43件が正常で、そのうち28件は空。物体150件、採用した関係は0本。上限終了11件にはすべて自己参照があった。Gemmaは正常1件、形式不正53件。53件すべてで空の物品名があり、そのうち44件では全物品名が空だった。[画像別の記録](../recognition/render-extra/tasks.tsv)と[生応答](../recognition/render-extra/responses.jsonl.gz)は基本138枚と追加54枚。残りの[予備6枚](../recognition/reference/tasks.tsv)と合わせて読む。
- 次に予定している併用は、[基本の残り131枚](../recognition/estimates/render-v1/calls.tsv)で1,048件のうち439件、[追加54枚](../recognition/estimates/extra-views-v1/calls.tsv)で432件のうち156件に推論が必要と予測した。前段失敗で残りの呼び出しは生じない見込み。単体の結果に予測件数を加算しない。

### 画像・検出配列・生応答から検算する

[この段階の配布版](https://github.com/TakashiSasaki/SceneGraph/releases/tag/evidence-render-direct-20261226)を固定して使う場合は、[軽量取得の手順1と2](../../MINIMAL.md)でクローン時に `--branch evidence-render-direct-20261226` を指定する。Windows、PowerShell、Python 3.12用。フルクローンでは先頭2行を省く。

~~~powershell
$lists = 'sparse-render','sparse-perception'
$lists | ForEach-Object { Get-Content -Encoding ascii "reproduce/$_.txt" } | git sparse-checkout add --stdin
$p = '.venv/Scripts/python.exe'
& $p -m pip install -r reproduce/perception.txt
& $p -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
$packs = @('render','016-snapshot-render-pilot-v1','016-render-direct',
           '016-snapshot-render-v1-logs','016-snapshot-extra-views-v1-logs')
& $p -B -X utf8 -S reproduce/estimate.py @packs
& $p -B -X utf8 -S reproduce/restore.py --link @packs
& $p -B -X utf8 -S reproduce/restore.py --offline --verify @packs
& $p -B -X utf8 reproduce/render_direct.py
& $p -B -X utf8 -S reproduce/render_queries.py --source
& $p -B -X utf8 -S reproduce/render_observations.py
& $p -B -X utf8 -S reproduce/verification_load.py render-v1 extra-views-v1 --source
& $p -B -X utf8 -S reproduce/diagnose_recognition.py --table-only --report reproduce/inventory/recognition/render-extra
& $p -B -X utf8 reproduce/replay_recognition.py reproduce/inventory/recognition/render-extra
~~~

- 入力は基本144枚、追加54枚のカラー画像、可視マスク、台本。浮動小数点の中間画像（EXR）とモデル重みは不要。初回だけDINOのトークナイザーを取得し、その後は `render_direct.py --offline` を使える。
- 記録の復元先は `.local/recognition-016/runs`。初めの6枚は既存の `016-snapshot-render-pilot-v1` を参照。残り138枚と追加54枚は直接生成が終わった時点を使う。先に処理された7枚の併用記録を含むが、今回の6方式の採点には加えない。
- 各画像のDINOの5組の出力、VLMの依頼内容・送信画像・生応答、グラフの復号、マスクとの対応、追加視点を加えたときの変化、検索順位・採点までを調べる。モデルを再度読み込んで同じ文が返ることを検証する手順とは区別する。
