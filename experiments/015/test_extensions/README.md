# 015 独立側の追加対照と追試

[全体計画](../PLAN.md)、[DINOの選定規則と対照](../DINO.md)、[共通評価](../EVALUATION.md)に沿って、固定36条件とD00を終えた親runを読み、追加分を**別run**に作る。親runを追記・修復しない。開発向けの run_extra.py はそのまま残す。独立比較の凍結、方式の選定、人手審査、BUD3計時は別工程。

## 何を何枚で測るか

| 対象 | 独立範囲 | 同時に記録する対照 |
|---|---|---|
| V00～V02 | 60枚 | D00、OQ、OGそれぞれで位置、ラベル規則、位置で絞った規則。位置の表に4述語の判定を付けない |
| V03 | 事前に決めた共通20枚 | D00の各画像最大6組。両方向の4述語と名詞のみ、計10要求／組。V01、V02も同じ組に限定した比較表を別に作る |
| BUD1 | 60枚、Q/G別 | OM、D、OM先行、D先行。k件に合わせたPとFを別に採点 |
| BUD2 | 60枚、Q/G別 | OM、D、OM+D。最小ペア数と15の小さい方だけ判定。bが0の画像も分母に残す |
| 検出の追試 | 選定時60枚 | D00との比較。D01逆順とD02の一括text閾値にはD01正順も参照。H10に必要なD07全景＋タイル／D03の0.20だけは選定と別に前処理 |
| 連携の追試 | 選定時60枚、Q/G双方 | H03～H12の選定変種ごとに下記対照と、対応する既存の単体／置換／追加を比較 |
| T03 | 選定時60枚 | Q/G間のF不同意をPで再判定。Dあり／なし双方のF一致・P一致を保存 |
| T02 | 選定時のみ共通20枚 | QG・GQの両順序、Dあり／なし、双方のP、両者の積集合と和集合。Dが欠測でもDなしの計算が可能なケースを保持 |

[selection.py](selection.py) が条件と画像を展開し、[dispatch.py](dispatch.py) は選択に必要な問い合わせを実行する。H03はIoU 0.80を対照、H04は対応した双方、H05は元の辺の固定と再切出し、平均枠を選んだときはD枠も比較する。H06は両優先と順序反転、H07は一致限定と再分類、H08は名前の列挙とOM由来語、H09は局所D・局所MとH05の再切出し、H10は単体X02タイル、H11は一致・D枠での再検証・元枠での再検証、H12は近傍・同数ハッシュ順と出所別を扱う。入力不足による後段未実行は upstream_failed とする。

## 凍結記録を読む条件

**このツールは freeze.json を作成しない。** 独立推論の前に実験担当が画像、正例・負例、評価法、審査範囲、推論設定、費用、追加条件と選択の根拠を固定する。独立の実行と再採点は dataset/evaluation/freeze.json の test_extensions に次の5項目があるときに使える。

| キー | 値 |
|---|---|
| mode | 審査待ちは pending_review。開発での審査をもとに選定済みなら reviewed |
| sample_ids | dataset/evaluation/summary.json の independent.sample_ids と同じ順序の20画像ID。4群各5枚。診断に使うファイルはIDのみを評価器から受け取る |
| detector | 審査待ちは D07-D-full-tiles。審査済みは [選択肢](selection.py)の DETECTOR にある追加検出IDを最大1つ。該当なしはJSONのnull |
| hybrid | 審査待ちは H05-D-recrop。審査済みはモデル文字を省いたH03～H12のIDを最大1つ。例は H06-select。該当なしはnull |
| triple | 審査待ちは T03。審査済みは T02、T03、null のいずれか |

審査待ちは上表の3方式を**探索的な追試**として記録する。アシスタントによる選別や未審査の辺を独立した人手審査とみなさない。審査済みの採否は開発の共通8枚で、検出は両端の増加と確認済み不在クラスの誤検出割合非増、連携はS3または三者からDを除いた条件に対する回収増と画像当たり誤り非増を照合する。適格なものの回収増、同点なら不明の少なさ、さらに同点なら時間の短さの順に選ぶ。ツールは記録されたIDと範囲を検査し、審査判断の妥当性は実験担当が確認する。D08は元の候補を変更しない診断のため、両端の増加を条件にした候補から外している。

## GPUを使わない確認

リポジトリ直下の PowerShell で実行する。preview は台帳を保存しない。開発の既定は審査待ちの追試を固定8枚へ適用する。旧40枚の開発プレビューではV03・選択時のT02を共通8枚だけにする。開発の本比較は既存の実行器で実施し、このプレビューは独立用の分岐を検査するために使う。

~~~powershell
$py = '.local/sgg-env/Scripts/python.exe'
$ext = 'experiments/015/test_extensions'
& $py -B "$ext/run.py" preview dev8
& $py -B "$ext/run.py" preview dev40
& $py -B "$ext/test_extensions.py" -v
~~~

[CPUテスト](test_extensions.py) は合成画像と仮ID、開発8枚の入力台帳だけを使用する。実モデルや実データの独立試験は起動しない。モデル応答の模擬、親runの不変性、設定変更の拒否、再開時の重複回避、D欠測、V03の失敗、H10のX02対照、T02の共通標本、T03のDなし対照、全H系候補・組数・採否記録の開発版との一致、破損した配列の検知を含む。開発だけで別の選定分岐を確認するときは、同じ5項目のJSONファイルを --development-choice に渡す。独立側ではこの指定を拒否する。

## 独立側の実行例

親runの test-v1 は [run_core.py](../run_core.py) で test の prepare Q G D と linksQ linksG assemble を終えたものに限る。DXによる開発向け追加処理済みの親は使わない。ここでの新しいIDは test-extra-v1。DINO処理はそのプロセスの最後にして終了を待つ。実行中の同一runを重複起動しない。

~~~powershell
& $py -B "$ext/run.py" preview test
& $py -B "$ext/run.py" run test-v1 test-extra-v1 prepare D
& $py -B "$ext/run.py" run test-v1 test-extra-v1 Q G assemble --resume
& $py -B "$ext/score.py" test-extra-v1 --audit-only
& $py -B "$ext/score.py" test-extra-v1 --out experiments/015/measurements/test-extra-v1.json
& $py -B "$ext/score.py" test-extra-v1 --check experiments/015/measurements/test-extra-v1.json
~~~

- 初回だけ新規IDを作成する。途中で止まったら同じ親・子IDと直近の段階を指定して --resume を付ける。D中の再開は run test-v1 test-extra-v1 D --resume。設定、親台帳、画像、重み、固定した選択、依存コードの差があれば同じ子IDでは再開できない。
- 検出と追加出力の予定は子runの inventory.jsonl、画像ごとの対象と選定条件は manifest.json に保存する。審査待ちの独立例ではグラフ等の登録先が2,180件。うちV03は20件、D07は60件で、各条件の内部要求数とは異なる。要求ごとの予定・試行・失敗・再試行・生出力を tasks.jsonl、attempts.jsonl、artifacts.jsonl、raw/ に保存する。
- 親は読み取り専用。親runのフォルダーと台帳を子と一緒に保管する。親の同一画像・同一工程・同一モデル・同一入力・同一候補源・同一設定・正常なF/Pだけを再参照する。再参照は子タスクの external に親の元試行を記録し、推論回数と時間に二重加算しない。候補順や入力が変わる場合は新しい要求にする。
- [score.py](score.py) の --audit-only は正解を使わず、親子の参照と生ファイル・画像・出力の範囲を検査する。未完のまま採点は行わない。terminal は全予定の終了を示し、失敗も含む。親子の表示には子の専用監査を使い、親の固定36条件は従来どおり evaluate_core.py で採点する。
- 採点後の first が初回試行、selected が採用試行。detector は指定正例の両端の検出、phrase は共通ペアに限ったV03と規則の対照。通常のV01・V02全ペアとは分母を分ける。1画像1正例の回収と未審査の追加辺を分離し、推論時間の集計からBUD3の生成費用は推定しない。[BUD3の単独計時](../BUD3.md)は別途行う。追加辺の人手審査は共通20枚に限り、審査資料作成と採点はこの実行器の外で行う。
