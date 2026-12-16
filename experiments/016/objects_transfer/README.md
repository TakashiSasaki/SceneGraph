# 収納用品の写真で物体検出を比較する
[56枚のQwen・Gemma・DINOの比較結果と欠測分析](RESULTS.md)

[DINO単体の実測](DETECTOR.md) ｜ [比較の事前登録](PLAN.md) ｜ [対象と作者・利用条件](../objects_media/README.md) ｜ [要求の台帳](registration/requests.jsonl) ｜ [採点対象](registration/predictions.jsonl)

実験015で効果のあった、冠詞の省略・座標境界の補正・候補上限の変更を**別の56枚**で検証する。検出対象は10種類。画像と種類の560通りのうち、公式に存在を確認できるのが72通り、不在42通り、未確認446通り。個別の位置が付いた127枠を対象にする。公式の存在と不在に矛盾する組は0。未注釈の物への出力は誤りとしない。写真を選ぶ段階では各種類の所在と不在を使う。モデルへの入力と再集計用のラベルを別に管理する。

- 登録済みの照会は1,232件。DINOが2語形×10種類×56枚、Qwen3-VL-4B-Instruct と Gemma 4 E4B がそれぞれ56枚。両VLMは Q4_K_M。各推論には画像・プロンプト・モデルの識別情報を保存する。
- 1枚につきDINO 10条件、各VLM単体2条件、各VLMにDINOを加える4条件の計16条件。896個の結果を出す。検出後の補正・上限変更・和集合は元推論を共有する。VLMが用いる語彙は自由であり、DINOには探す10種類を指定する。VLMの別名・修飾語は一致しないことがある。
- DINOのみを先に集計し、全条件が終わったら同じ照合をもう一度行う。元runは `.local/runs/objects-v1`。申告した生データ、モデルの重み、画像、指示、選択した試行と原本を照合する。候補の有無・スコア・座標を元の配列から確認する。再現用にファイルのハッシュを保存する。

## 実行手順

通常は[開発実行列](../../development-01.txt)が順に処理する。並行起動しない。凍結は一度実施済み。登録の検査・CPUテストは次の通り。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/objects_transfer'
& $p -B experiments/016/objects_media/verify.py
& $p -B "$d/record.py" check
& $p -B -m unittest discover -s $d
~~~

手動で再開するときの順序。各段階の完了分を飛ばす。再集計は `--save` がないとき保存済み全ファイルとのバイト一致を要求する。

~~~powershell
& $p -B "$d/record.py" D
& $p -B "$d/replay.py" detector --save
& $p -B "$d/replay.py" detector
& $p -B "$d/record.py" Q
& $p -B "$d/record.py" G
& $p -B "$d/replay.py" all --save
& $p -B "$d/replay.py" all
~~~

## 結果の確認方法

保存先は `reports/detector` と `reports/all`。summary.tsv の iou=0.50、scope=all を最初に見る。matched は位置が付いた個体が見つかった数。complete は個別枠がある画像でその全てが拾えた枚数で、余分な出力を許す。absent_emitted は不在と判明している画像・種類の組で候補を1個以上出した組数。ok は空の正常応答も含む。比較の両方が成功した場合だけに限定した表も出す。pairs.tsv と paired_images.tsv.gz で条件間の増減、matches.tsv.gz と absent.tsv で元の枠と対応関係、records.jsonl.gz と attempts.jsonl.gz で出力と試行の元ファイルをたどれる。

[初回で空・空欄が多かった原因を調べる追加比較](inventory/PROTOCOL.md)では、同じ画像のまま物体と関係の項目順、探す物の明示、文法での品名の制約を分けて比較する。元の実行とは別管理。
