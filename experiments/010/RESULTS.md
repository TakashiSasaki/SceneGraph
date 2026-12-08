# 実験010：質問方向・ID・表現の比較

2026-12-08 JST。009の暫定負例20画像（wearing 10、object_on 10）と同じ正解2物体・BBoxを使用。各画像でIDを2通り、関係を正方向／逆方向の2通りとし、質問方式を3通り比較した。合計240回答。正方向は003の正例、逆方向は助手が画像を確認した暫定負例であり、独立した人手確認は未済。各条件40回答は20画像をID割当を変えて繰り返したもので、40件を独立サンプルとして扱わない。

| 質問 | 正方向40回答 | 逆方向40回答 |
|---|---|---|
| Yes/No文A | yes 38、no 2 | yes 38、no 2 |
| Yes/No文B | yes 36、no 4 | yes 35、no 5 |
| 方向選択 | forward 38、reverse 2 | forward 37、reverse 3 |

uncertain/neitherは全条件で0。方向選択の `forward` は質問で指定したsubject→object、`reverse` はその逆。したがって正方向ではforward、逆方向ではreverseが期待値。全240応答は形式正常、cached tokensは全件0。

物体IDの入替えによる回答変化は、文Aで正方向0/20画像・逆方向0/20、文Bでは正方向0/20・逆方向1/20、方向選択では正方向0/20・逆方向1/20。wearing群10画像は、両ID・両方向・全方式でyesまたはforwardだった。on群では文Aのyesは正・逆とも18/20回答、文Bは正16・逆15、方向選択のforwardは正18・逆17。

この条件では単純なYes/Noの肯定に限らず、方向選択でも**質問が指定した向き**を選ぶ傾向が強く、ID入替えの影響は小さかった。質問方向と正解を判断できていない可能性を示すが、質問に従う傾向、選択肢順、モデルの方向理解、語彙の意味、画像認識を独立には切り分けられない。Yes/Noではyesを、方向選択ではforwardを選択肢の最初に固定したため、選択肢順バイアスも未切り分け。方向選択は質問文だけでなくschemaと選択肢も変わる。Yes/No文A/Bはschemaを揃えており、語句だけの比較。回答の順序や画像群の偏りにより一般化できない。

[計画](PLAN.md) の通り、候補・画像を固定しIDと方向を変え、schema制約・temperature 0・seed 20261208・context 4096・Qwen3-VL 4B Q4_K_Mを使った。文Bは初回実行中・結果集計前に追加。元画像は003、検証対象と著作情報は [負例確認表](../009/NEGATIVE_REVIEW.md) と[ATTRIBUTION](../003/ATTRIBUTION.md)。モデルはGit外、[取得元・SHA-256](../001/results/qwen-4b/model.json)を参照。

再実行すると保存結果を上書きするため別コピーで実施する。

```powershell
.local/sgg-env/Scripts/python.exe experiments/010/run.py
.local/sgg-env/Scripts/python.exe experiments/010/run_alt.py
.local/sgg-env/Scripts/python.exe experiments/010/evaluate.py
```

`runs/` は160回の要求・生応答、`runs-alt/` は80回の要求・生応答、両方とも設定とserver logを保存。`run_alt.py`の進捗分母160はコピー元由来で、実際は80回。`analysis.json` は全回答・条件別件数・ID割当別の一致、`evaluate.py` は全画像hash・cache設定と応答を照合し集計する。大規模な精度・偽陽性率は未計測。
