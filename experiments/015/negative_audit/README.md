# 015　開発画像の不在ラベルと負例候補の監査

[結果と注意点](RESULTS.md) ｜ [評価の取り決め](../EVALUATION.md) ｜ [検出の既存集計](../DEV8_DETECTOR.md)

対象は003の Open Images validation 40枚と、そのうち015で固定した開発8枚のみ。既存のモデル出力を再利用する。正例だけでは判定できなかった不在クラスへの出力、同じ位置での競合、候補追加と取りこぼし、関係の負例候補と元の正例との衝突を調べる。独立側は参照しない。人手の審査表・画像・推論結果・選定規則は変更しない。

## 再計算

リポジトリ直下で実行する。CPUだけを使用。保存済みの入力が揃っていれば、同じ出力名では全ファイルのバイト一致を検査する。初回生成だけ --check を外す。

~~~powershell
$p = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/015/negative_audit'
& $p -B "$d/audit.py" dev-v1 --check
& $p -B "$d/candidate_checker.py" --check
& $p -B "$d/test_audit.py" -v
~~~

- [sources.py](sources.py) は旧40枚について、003の画像・選択正例、004のQwen、013のGemma、003のDINO、014の全景条件に使った予測を読む。画像ID、SHA-256、実行状態、元正例の行と両枠を確認する。015は dev8-v1 の公開済み初回出力だけを対象にし、実行ディレクトリと開発8枚の設定を検査する。
- [evaluate_core.py](../evaluate_core.py) の読み取り専用スナップショット、候補集合、物体・関係照合と [graphs.py](../graphs.py) の候補統合を使う。D00からD07は [evaluate_detector.py](../evaluate_detector.py) の条件リストを読み、保存済み測定とタスクハッシュ、画像ごとの状態、候補数、両端回収を照合する。D08は切り出し再検出で、全景からの物品候補には混ぜない。V03は実際に選ばれた組だけを確認する。
- [audit.py](audit.py) は候補ごとの根拠、画像×種類、同じ画像での差、関係候補との一致を集計する。[実行記録](reports/dev-v1/receipt.json) に入力、プログラム、旧予測、集計のハッシュを保存する。追記中の別工程は集計に入れない。後日レビュー欄が埋まった場合は未審査という前提が変わるため検査を止める。
- [candidate_checker.py](candidate_checker.py) は同じ50候補について元の関係注釈との衝突を確認し、最初の処理で一致した行と再照合する。[別表の検証値](reports/dev-v1/candidate_receipt.json) を残す。

## 判定単位

1. .local/data/openimages/ の validation-annotations-human-imagelabels.csv、classes.csv、bbox.csv、vrd.csv から選定画像の行を読む。行番号は見出しを1行目とする。10語の対応は [003の設定](../../003/config.json) に従う。この語彙辞書で対応しないラベルから上位概念や類義語の不在は推定しない。
2. 人が画像単位で検証した Source=verification、Confidence=0 のうち、対象クラスそのものに対応する名称だけを不在として採用する。Woman、Man、Boy、Girl が0でも Person の不在に拡大しない。Mug だけの不在も cup の不在にしない。正の画像ラベル、物体枠、関係の端点、選定正例に存在の根拠があれば不在判定を保留する。存在と不在の根拠が両方ある場合は conflict、どちらもない場合は unknown。クラスそのものを否定するラベルがない種類の誤検出率は算出できない。
3. 画像×クラスで1枠以上出た件数、個々の枠数、該当画像数を分ける。既知の不在に反する出力だけをこの診断の誤検出に数える。対象物体の選定正例はラベルと IoU 0.50 以上で照合し、2つの異なる候補を必要とする。対象以外に出た枠や、未確認のクラスは自動的に誤検出としない。
4. 同一ラベル、異なるラベルそれぞれの IoU 0.80 以上の無向の組数を数える。1枠が多数の組に寄与し得る。別ラベルで選定物体に IoU 0.50 以上重なる例も分ける。重なりだけでは同じ実物、重複、分類誤りのいずれも確定しない。位置の裏付けを示す同一ラベルの追加枠ではグループと描画物を除く。
5. 旧40枚のD040〜D070は003の採用済み上位12枠に記録されたスコアが指定値を超える枠だけを残す後処理。Dtop6 は先頭6件。旧データの0.30未満は復元しない。開発8枚の0.20などは015で保存済みの実条件を使う。Dを加える場合は元の候補を優先し、同じラベルの既存候補と IoU 0.80 以上重なる追加枠を抑制する。統合による両端の増減は候補の段階の結果で、関係の再推論は行っていない。
6. Q は004のQwen直接生成、G は013のGemma物体列挙。開発8枚の OQ・OG は物体列挙、JQ・JG は物体と関係の同時生成。D_to_Q は003のDINO候補からのQwenによる関係出力で、当時の画像境界内への座標補正も照合する。Q_to_Q と Q_to_G は014の Qwen の固定候補に対する両モデルの全景出力。自己参照や未知IDは別に数える。
7. 関係の負例候補は、反転40件、別述語8件、別個体2件。候補が既存の出力と合っても人手で否定された意味にはならない。逆も同様で、元の関係注釈に見当たらなくても不成立とは決められない。未審査のまま保存する。

## 関係候補の照合を再利用する場合

コードから次の関数に評価するレコードを明示して渡す。コマンド実行時は開発側だけに固定している。既定の判定は、元注釈と同じ向きでクラスと述語が対応し、両端の IoU が各0.50以上であること。下の例では判定関数だけを座標完全一致に差し替える。

~~~python
from candidate_checker import check_candidates

def exact(test):
    return test["same_classes"] and test["same_predicate"] and test["identical_boxes"]

result = check_candidates(candidates, numbered_vrd, descriptions, decision=exact)
~~~

candidates は image_id、candidate_id、kind、subject、object、predicate を含む辞書の列。各端点は label と bbox を持つ。numbered_vrd は (元CSVの行番号, 元の行の辞書) の反復、descriptions は Open Images のラベルIDから表示名への辞書。decision は同一画像内の各行に対し、元ラベル、元座標、両端の IoU、方向を保ったクラスと述語の一致などを受け取る。label、predicate、overlap も個別の関数に置き換えられる。出力は照合相手の候補と保留状態だけで、人手判定を書き込む処理はない。
