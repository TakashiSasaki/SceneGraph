# 実写の同じコマで比較するQwen・Gemma・DINO

[比較の手順](PAIRS.md) ｜ [コマごとの結果](paired/through-4/frames.tsv) ｜ [停止理由](paired/through-4/summary.tsv) ｜ [グラフの採否](paired/through-4/validity.tsv) ｜ [出力上限を延ばした別実験](../../generation-stops/extensions/README.md)

**同じ899枚で物体を残したのはQwenが14枚、Gemmaが570枚でした。関係まで残ったのはQwenが0枚、Gemmaが561枚でした。** 全1,185枚のうち、両モデルの出力が収録単位で確定した899枚を掲載しています。ほかの286枚はこの比較に含めません。 対象は、開発用映像の各コマを独立した静止画として処理した結果です。正しい物体や収納関係を検出した件数、追跡や所在検索の成績はまだこの表からは分かりません。

## 同じ写真で、どちらが物体や関係を返したか

各収録のリンクからHTMLを保存して開きます。画像上で物体を選ぶと位置が対応する枠が分かります。モデルが別々の物体名を与える場合や、片方が空のコマも確認できます。

|収録・画像を保存|枚数|Qwenに物体|Gemmaに物体|両方に物体|どちらにも物体なし|Qwenに関係|Gemmaに関係|どちらにも関係なし|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|[机1](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk.html)|89|1|64|1|25|0|63|26|
|[机2](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk2.html)|94|4|54|1|37|0|51|43|
|[机3](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg2_desk.html)|348|7|207|3|137|0|203|145|
|[オフィス](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg3_long_office_household.html)|368|2|245|2|123|0|244|124|

|対象|コマ数|双方に物体|Qwenだけ|Gemmaだけ|どちらもなし|双方に関係|Qwenだけに関係|Gemmaだけに関係|両方とも関係なし|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|全体|899|7|7|563|322|0|0|561|338|
|追加分|895|6|7|561|321|0|0|558|337|
|予備と同じ入力|4|1|0|2|1|0|0|3|1|

[集計表](paired/through-4/counts.tsv)の「予備と同じ入力」は本実験でその写真をもう一度処理したときの出力です。予備実験の応答そのものは含みません。予備と同じ入力と追加分の合計が全体です。過去の集計版は足しません。前後の時刻で同じ物体が写ることがあるため、コマ数を独立な物体数とみなしません。

## 上限による停止と、通常終了後の不合格

上限によるグラフの打ち切りはQwenで781件、Gemmaで84件。通常終了後の不合格はそれぞれ0件と245件でした。

|処理|要求|出力上限|文脈枠|両方|通常終了後の不合格|受理|反復の兆候あり／打ち切り|処理秒|うち打ち切り秒|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Qwen説明|899|736|0|0|0|163|736 / 736|41939|41616|
|Qwenグラフ|899|781|0|0|0|118|781 / 781|44949|44694|
|Gemma説明|899|3|0|0|0|896|3 / 3|6851|200|
|Gemmaグラフ|899|84|0|0|245|570|66 / 84|19130|5773|

[全応答のトークン数・時刻・反復の記録](paired/through-4/calls.tsv.gz)では、出力上限は指定した生成数、文脈枠は入力と出力の合計を比較しています。両方は同時に到達した件数で、前の2列に含めません。反復の兆候は[先に決めた条件](PAIRS.md)のうち1つ以上に当たった件数で、停止理由と重なります。0 / 0 は該当する打ち切りがなかったことを示します。処理秒は要求ごとの所要時間の合計で、モデルの準備時間は含みません。

|グラフ|名前が全て空|一部が空|他の不合格|受理した空の出力|物体だけ|関係あり|本文の関係数|自己関係|未登録の端点|その他の不採用|採用関係数|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Qwen|0|0|0|104|14|0|121|121|0|0|0|
|Gemma|191|50|4|0|9|561|5597|0|212|0|5385|

不合格の3列はコマ数です。関係数は受理したグラフだけを対象とし、同じ物体を両端に指定した関係や同じ関係の重複は除きます。[採否を判定した根拠](paired/through-4/graph-checks.tsv.gz)には試行IDがあります。空欄の内訳は最初の20枚を見てから追加した探索的な比較です。

## 同じ写真で異なる箇所を繰り返したとき

[机1の233番で実際の出力を並べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/frame-233.html) ／ [同一コマの打ち切り](paired/through-4/cut-pairs.tsv) ／ [反復の周期](paired/through-4/periods.tsv) ／ [各試行](paired/through-4/period-calls.tsv.gz)

同じコマで両方のグラフが打ち切られたのは59枚、Qwenだけが722枚、Gemmaだけが25枚、どちらも打ち切られなかったのは93枚です。両方が打ち切られたうち、Qwenで同じ関係が末尾に8件以上続き、Gemmaで64文字以内の周期を持つ反復が起きたものは44枚でした。

- 机1の233番では、Qwenの最後の37関係が n96 on n96 でした。Gemmaは異なる関係を5件書いた後、1つ目の物体名に _black を1,935回続けました。両者とも出力4,096で、文脈の空きはQwenで3,658、Gemmaで3,828トークンです。反復が永久に続くことを証明したわけではありません。
- 机1の271番では135文字が89回続き、長さ64文字までの末尾検査では見つかりませんでした。この例を見た後に追加した周期の長さに制限を設けない検査では、Gemmaのグラフの打ち切り84件のうち75件で末尾の反復が見つかりました。従来の文字列検査だけと比べて9件増え、元の複数の検査のどれでも検出できなかったうち9件を拾いました。受理されたグラフへの新たな警報は0件でした。

## 完全な繰り返しで説明できない打ち切り

Gemmaのグラフで打ち切られた84件のうち、末尾の完全反復が物体名の中に収まるものは73件、文字情報の中は2件です。末尾の完全反復がない9件のうち1件では、同じ値の中で数が1ずつ増える列が32個以上続きました。受理された570件にもこのような連番が3件あります。繰り返しの兆候だけで、出力が終わらないかどうかや記述が正しいかどうかは決まりません。

[画像ごとの測定値](paired/through-4/pattern-details.tsv.gz) ／ [終了状態別の集計](paired/through-4/pattern-summary.tsv) ／ [具体例と測り方](PAIRS.md#連番や同じ単語が続く場合)

Gemmaの打ち切り84件のうち4件は、書き終えた物体が既に形式検査に通りません。上限を延ばして同じ文章に続きを足しても、既存の不備は残ります。ほかの80件も、延長だけで直るかは未検証です。[オフィスの6例](PAIRS.md#物体名の空欄が既に確定した打ち切り) ／ [末尾の完全反復がなかった全件](paired/through-4/nonperiodic.tsv)

## 前段の打ち切りはどの再判定に影響するか

TUMの899枚から再判定に送れるのは、DINOの枠を使うR3で899枚、R4のQwenで118枚、Gemmaで570枚、両方のグラフとDINOを使うR6-withDで80枚です。8方式で計2,806件が入力条件を満たしています。ここでは前段の記録から判定しており、再判定の成功数や検索精度は未集計です。

|再判定|入力を送れる|うちDINO由来だけ|候補なし|前段の打ち切りだけで除外|前段の不合格だけで除外|両方で除外|
|---|---:|---:|---:|---:|---:|---:|
|DINO → 各モデル|899|899|0|0|0|0|
|Qwen と DINO → Qwen|118|104|0|781|0|0|
|Gemma と DINO → Gemma|570|0|0|84|245|0|
|両グラフ → 各モデル|80|0|0|574|13|232|
|両グラフと DINO → 各モデル|80|0|0|574|13|232|

各モデルと書いた行は、Qwenに送る場合とGemmaに送る場合のそれぞれの枚数です。必須のグラフが不合格だと、DINOの枠を加える方式でも再判定には進みません。空でも合格したグラフなら、DINOだけが候補を持つ場合に続行できます。

[入力を決める手順](PAIRS.md#上限に達したコマはどの再判定に使えるか) ／ [8方式別の集計](paired/through-4/eligibility.tsv) ／ [コマごとの理由](paired/through-4/routes.tsv.gz) ／ [合成図で実績と照合した結果](paired/diagram-check/eligibility.tsv)

## 枠の位置と物体名の一致

|枠の組|位置が対応するコマ|対応した組|うち名前が一致|
|---|---:|---:|---:|
|QwenとGemma|6|24|12|
|DINOとQwen|13|40|21|
|DINOとGemma|558|2288|828|

DINOは標準の検出結果です。[同じコマでの枠の対応](paired/through-4/matches.tsv.gz)はIoUが0.50以上の一対一の割り当てを使いました。QwenとGemmaの対応枠を両端に持ち、述語と向きが一致した関係は合計0件です。位置や名称が一致していても、正しいと判断するには画像との照合が必要です。

Gemmaが残した5970枠の名称のうち2967枠はDINOに指定した50語に含まれません。IoUが0.50以上の候補のいずれかに名前が一致したのは888枠でした。[名称の集計](G/through-4/names.tsv)と[全候補](G/through-4/candidates.tsv.gz)で確認できます。大文字小文字と前後の空白を除く完全一致で、同義語はまとめません。

## 画像と生の応答

- 机1　[Qwen](Q/freiburg1_desk/tasks.tsv) ／ [Gemma](G/freiburg1_desk/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk.html)
- 机2　[Qwen](Q/freiburg1_desk2/tasks.tsv) ／ [Gemma](G/freiburg1_desk2/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk2.html)
- 机3　[Qwen](Q/freiburg2_desk/tasks.tsv) ／ [Gemma](G/freiburg2_desk/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg2_desk.html)
- オフィス　[Qwen](Q/freiburg3_long_office_household/tasks.tsv) ／ [Gemma](G/freiburg3_long_office_household/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg3_long_office_household.html)

[Qwen全収録の本文を比較（HTML）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/through-6/view.html) ／ [Gemmaの収録分の本文を比較（HTML）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/G/through-4/view.html) ／ [Qwenの詳細](Q/README.md)

試行表と同じ場所に responses.jsonl.gz、timing.tsv があります。画像の出典は [TUM RGB-D](https://cvg.cit.tum.de/data/datasets/rgbd-dataset)、J. Sturm, N. Engelhard, F. Endres, W. Burgard, D. Cremers, IROS 2012、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)です。

## 集計を再現する

[追試の手順](../../../DIRECT_REPLIES.md)に従って Python と perception.txt の環境を用意します。次は公開済みの応答と各コマの縮小画像で検算するコマンドです。生成モデルを起動しません。

~~~powershell
python -B -X utf8 reproduce/tum_direct.py G --through 4 --validate
python -B -X utf8 reproduce/tum_pairs.py --through 4
python -B -X utf8 reproduce/tum_graph_audit.py --through 4
python -B -X utf8 reproduce/tum_same_frame.py --through 4
python -B -X utf8 -S reproduce/tum_text_periods.py --through 4
python -B -X utf8 -S reproduce/tum_model_context.py --through 4
python -B -X utf8 -S reproduce/tum_eligibility.py --diagram
python -B -X utf8 -S reproduce/tum_eligibility.py --through 4
python -B -X utf8 -S reproduce/tum_numbered_output.py --through 4
python -B -X utf8 reproduce/tum_names.py G --through 4
python -B -X utf8 reproduce/tum_pair_view.py --through 4
~~~

元の画像を復元したときは tum_pairs.py と tum_pair_view.py に --pixels を指定して、同じ入力から要求や表示画像を照合できます。GPUを使う再推論は repeat_tum_direct.py で別の実行先を指定します。

最終収録の最後の応答は2026年12月29日 13:18 JSTに記録されました。
