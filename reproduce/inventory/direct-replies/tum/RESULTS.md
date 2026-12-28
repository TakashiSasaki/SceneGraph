# 実写の同じコマで比較するQwen・Gemma・DINO

[比較の手順](PAIRS.md) ｜ [コマごとの結果](paired/through-2/frames.tsv) ｜ [停止理由](paired/through-2/summary.tsv) ｜ [グラフの採否](paired/through-2/validity.tsv) ｜ [出力上限を延ばした別実験](../../generation-stops/extensions/README.md)

**同じ183枚で物体を残したのはQwenが5枚、Gemmaが118枚でした。関係まで残ったのはQwenが0枚、Gemmaが114枚でした。** 全1,185枚のうち、両モデルの出力が収録単位で確定した183枚を掲載しています。ほかの1,002枚はこの比較に含めません。 対象は、開発用映像の各コマを独立した静止画として処理した結果です。正しい物体や収納関係を検出した件数、追跡や所在検索の成績はまだこの表からは分かりません。

## 同じ写真で、どちらが物体や関係を返したか

各収録のリンクからHTMLを保存して開きます。画像上で物体を選ぶと位置が対応する枠が分かります。モデルが別々の物体名を与える場合や、片方が空のコマも確認できます。

|収録・画像を保存|枚数|Qwenに物体|Gemmaに物体|両方に物体|どちらにも物体なし|Qwenに関係|Gemmaに関係|どちらにも関係なし|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|[机1](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk.html)|89|1|64|1|25|0|63|26|
|[机2](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk2.html)|94|4|54|1|37|0|51|43|

|対象|コマ数|双方に物体|Qwenだけ|Gemmaだけ|どちらもなし|双方に関係|Qwenだけに関係|Gemmaだけに関係|両方とも関係なし|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|全体|183|2|3|116|62|0|0|114|69|
|追加分|181|1|3|115|62|0|0|112|69|
|予備と同じ入力|2|1|0|1|0|0|0|2|0|

[集計表](paired/through-2/counts.tsv)の「予備と同じ入力」は本実験でその写真をもう一度処理したときの出力です。予備実験の応答そのものは含みません。予備と同じ入力と追加分の合計が全体です。過去の集計版は足しません。前後の時刻で同じ物体が写ることがあるため、コマ数を独立な物体数とみなしません。

## 上限による停止と、通常終了後の不合格

上限によるグラフの打ち切りはQwenで174件、Gemmaで9件。通常終了後の不合格はそれぞれ0件と56件でした。

|処理|要求|出力上限|文脈枠|両方|通常終了後の不合格|受理|反復の兆候あり／打ち切り|処理秒|うち打ち切り秒|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Qwen説明|183|96|0|0|0|87|96 / 96|5524|5420|
|Qwenグラフ|183|174|0|0|0|9|174 / 174|10007|9942|
|Gemma説明|183|2|0|0|0|181|2 / 2|1592|133|
|Gemmaグラフ|183|9|0|0|56|118|8 / 9|3327|624|

[全応答のトークン数・時刻・反復の記録](paired/through-2/calls.tsv.gz)では、出力上限は指定した生成数、文脈枠は入力と出力の合計を比較しています。両方は同時に到達した件数で、前の2列に含めません。反復の兆候は[先に決めた条件](PAIRS.md)のうち1つ以上に当たった件数で、停止理由と重なります。0 / 0 は該当する打ち切りがなかったことを示します。処理秒は要求ごとの所要時間の合計で、モデルの準備時間は含みません。

|グラフ|名前が全て空|一部が空|他の不合格|受理した空の出力|物体だけ|関係あり|本文の関係数|自己関係|未登録の端点|その他の不採用|採用関係数|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Qwen|0|0|0|4|5|0|41|41|0|0|0|
|Gemma|42|14|0|0|4|114|1133|0|48|0|1085|

不合格の3列はコマ数です。関係数は受理したグラフだけを対象とし、同じ物体を両端に指定した関係や同じ関係の重複は除きます。[採否を判定した根拠](paired/through-2/graph-checks.tsv.gz)には試行IDがあります。空欄の内訳は最初の20枚を見てから追加した探索的な比較です。

## 同じ写真で異なる箇所を繰り返したとき

[机1の233番で実際の出力を並べる（HTMLを保存）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/frame-233.html) ／ [同一コマの打ち切り](paired/through-2/cut-pairs.tsv) ／ [反復の周期](paired/through-2/periods.tsv) ／ [各試行](paired/through-2/period-calls.tsv.gz)

同じコマで両方のグラフが打ち切られたのは9枚、Qwenだけが165枚、Gemmaだけが0枚、どちらも打ち切られなかったのは9枚です。両方が打ち切られたうち、Qwenで同じ関係が末尾に8件以上続き、Gemmaで64文字以内の周期を持つ反復が起きたものは8枚でした。

- 机1の233番では、Qwenの最後の37関係が n96 on n96 でした。Gemmaは異なる関係を5件書いた後、1つ目の物体名に _black を1,935回続けました。両者とも出力4,096で、文脈の空きはQwenで3,658、Gemmaで3,828トークンです。反復が永久に続くことを証明したわけではありません。
- 机1の271番では135文字が89回続き、長さ64文字までの末尾検査では見つかりませんでした。この例を見た後に追加した周期の長さに制限を設けない検査では、Gemmaのグラフの打ち切り9件のうち9件で末尾の反復が見つかりました。従来の文字列検査だけと比べて1件増え、元の複数の検査のどれでも検出できなかったうち1件を拾いました。受理されたグラフへの新たな警報は0件でした。

## 前段の打ち切りはどの再判定に影響するか

TUMの183枚から再判定に送れるのは、DINOの枠を使うR3で183枚、R4のQwenで9枚、Gemmaで118枚、両方のグラフとDINOを使うR6-withDで4枚です。8方式で計509件が入力条件を満たしています。ここでは前段の記録から判定しており、再判定の成功数や検索精度は未集計です。

|再判定|入力を送れる|うちDINO由来だけ|候補なし|前段の打ち切りだけで除外|前段の不合格だけで除外|両方で除外|
|---|---:|---:|---:|---:|---:|---:|
|DINO → 各モデル|183|183|0|0|0|0|
|Qwen と DINO → Qwen|9|4|0|174|0|0|
|Gemma と DINO → Gemma|118|0|0|9|56|0|
|両グラフ → 各モデル|4|0|0|123|5|51|
|両グラフと DINO → 各モデル|4|0|0|123|5|51|

各モデルと書いた行は、Qwenに送る場合とGemmaに送る場合のそれぞれの枚数です。必須のグラフが不合格だと、DINOの枠を加える方式でも再判定には進みません。空でも合格したグラフなら、DINOだけが候補を持つ場合に続行できます。

[入力を決める手順](PAIRS.md#上限に達したコマはどの再判定に使えるか) ／ [8方式別の集計](paired/through-2/eligibility.tsv) ／ [コマごとの理由](paired/through-2/routes.tsv.gz) ／ [合成図で実績と照合した結果](paired/diagram-check/eligibility.tsv)

## 枠の位置と物体名の一致

|枠の組|位置が対応するコマ|対応した組|うち名前が一致|
|---|---:|---:|---:|
|QwenとGemma|1|4|0|
|DINOとQwen|5|14|3|
|DINOとGemma|116|474|132|

DINOは標準の検出結果です。[同じコマでの枠の対応](paired/through-2/matches.tsv.gz)はIoUが0.50以上の一対一の割り当てを使いました。QwenとGemmaの対応枠を両端に持ち、述語と向きが一致した関係は合計0件です。位置や名称が一致していても、正しいと判断するには画像との照合が必要です。

Gemmaが残した1228枠の名称のうち663枠はDINOに指定した50語に含まれません。IoUが0.50以上の候補のいずれかに名前が一致したのは135枠でした。[名称の集計](G/through-2/names.tsv)と[全候補](G/through-2/candidates.tsv.gz)で確認できます。大文字小文字と前後の空白を除く完全一致で、同義語はまとめません。

## 画像と生の応答

- 机1　[Qwen](Q/freiburg1_desk/tasks.tsv) ／ [Gemma](G/freiburg1_desk/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk.html)
- 机2　[Qwen](Q/freiburg1_desk2/tasks.tsv) ／ [Gemma](G/freiburg1_desk2/tasks.tsv) ／ [3方式の画像を保存](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/paired/views/freiburg1_desk2.html)

[Qwen全収録の本文を比較（HTML）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/Q/through-6/view.html) ／ [Gemmaの収録分の本文を比較（HTML）](https://github.com/TakashiSasaki/SceneGraph/raw/refs/heads/master/reproduce/inventory/direct-replies/tum/G/through-2/view.html) ／ [Qwenの詳細](Q/README.md)

試行表と同じ場所に responses.jsonl.gz、timing.tsv があります。画像の出典は [TUM RGB-D](https://cvg.cit.tum.de/data/datasets/rgbd-dataset)、J. Sturm, N. Engelhard, F. Endres, W. Burgard, D. Cremers, IROS 2012、[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)です。

## 集計を再現する

[追試の手順](../../../DIRECT_REPLIES.md)に従って Python と perception.txt の環境を用意します。次は公開済みの応答と各コマの縮小画像で検算するコマンドです。生成モデルを起動しません。

~~~powershell
python -B -X utf8 reproduce/tum_direct.py G --through 2 --validate
python -B -X utf8 reproduce/tum_pairs.py --through 2
python -B -X utf8 reproduce/tum_graph_audit.py --through 2
python -B -X utf8 reproduce/tum_same_frame.py --through 2
python -B -X utf8 -S reproduce/tum_text_periods.py --through 2
python -B -X utf8 -S reproduce/tum_model_context.py --through 2
python -B -X utf8 -S reproduce/tum_eligibility.py --diagram
python -B -X utf8 -S reproduce/tum_eligibility.py --through 2
python -B -X utf8 reproduce/tum_names.py G --through 2
python -B -X utf8 reproduce/tum_pair_view.py --through 2
~~~

元の画像を復元したときは tum_pairs.py と tum_pair_view.py に --pixels を指定して、同じ入力から要求や表示画像を照合できます。GPUを使う再推論は repeat_tum_direct.py で別の実行先を指定します。

最終収録の最後の応答は2026年12月29日 07:24 JSTに記録されました。
