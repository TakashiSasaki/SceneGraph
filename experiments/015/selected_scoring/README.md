# 015 追加試験の採点確認

独立側は [test_extensions/score.py](../test_extensions/score.py) を使う。親の固定36条件は [evaluate_core.py](../evaluate_core.py) で採点し、子の追加実験は [既存手順](../test_extensions/README.md) で親を参照する。開発側の evaluate_extras.py を直接実行すると全診断条件が分母に入り、V03・D07の専用表も含まれない。

## 選定範囲

仮ID60件、共通20件で採点関数の分母と対応比較を検証した。以下は推論結果や呼出回数ではなく、登録する出力の予定数。

| 区分 | 審査待ち | 同じ検出・連携でT02を選んだ場合 |
|---|---:|---:|
| D07 全景＋タイル | 60 | 60 |
| V03 共通20枚 | 20 | 20 |
| V00・V01・V02を3候補源で実行 | 540 | 540 |
| H05 D枠固定・再切出し、Q/G別 | 240 | 240 |
| BUD1・BUD2 | 480 + 360 | 480 + 360 |
| T03 | 480 | 0 |
| T02 共通20枚の個別グラフ・合意 | 0 | 160 + 80 |
| 計 | **2,180** | **1,940** |

V00 は両端だけを採点。V03 は同じ組に絞った V01・V02 と比較する。BUD1 の P と F、T02 の積集合と和集合は別の集計欄に置き、元の出力件数を二重に数えない。上流失敗を分母に残し、正常な空出力と区別する。対象外の出力、未完了、正例の順序違いを拒否する。

## 初回と再試行の分離

固定36条件のグラフは入力の dependencies に根拠を持ち、台帳の parent_task_ids は空になる。初回に失敗して再試行で成功した関係が、保存済みグラフを使う追加試験の初回に混入していた。仮の1枚で Qwen の物体ペア判定だけを初回に失敗させ、2回目で正例を返して確認した。

| 模擬例の正例回収 | 修正前の初回 | 修正後の初回 | 採用試行 |
|---|---|---|---|
| 親 A-OQ-PQ | なし | なし | あり |
| H05-Q-D-static | あり | なし | あり |
| T03-Q-noD | あり | なし | あり |
| 開発側 H11-Q-S2-recheck の own | あり | なし | あり |

[共通の採点処理](../evaluate_extras.py) が元グラフの依存先をたどる。復旧した入力が必要な派生判定は初回を upstream_failed とし、採用試行は維持する。X09-full と X10-revised にも適用する。T03 の F と P の合意、H11 の元枠と D 枠を分け、再判定に使わなかった P の再試行で主判定を無効にしない。H05-static など保存グラフを一体で使う派生判定は保守的にその画像の初回全体を未回収とする。親自体は既存どおり失敗した辺だけを除外する。確認時に実行済みだった smoke-v1 の1,019試行と dev8-v1 の1,122試行に再試行はなかった。

## 再現

リポジトリ直下から実行する。追加テストは模擬IDと模擬応答を使い、一時ファイルを本ディレクトリ内で破棄する。開発版の採点テストは開発用の画像と指定正例を参照する。実モデル、実際の独立データ、凍結記録の作成、実行キューは使わない。

~~~powershell
$py = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/015'
& $py -B "$d/selected_scoring/test_scope.py" -v
& $py -B "$d/selected_scoring/check_retry.py" -v
& $py -B "$d/selected_scoring/check_retry.py" --diagnose
& $py -B "$d/test_evaluate_core.py" -v
& $py -B "$d/test_evaluate_extras.py" -v
& $py -B "$d/test_extensions/test_extensions.py" -v
~~~

独立側の実行を終えた後の確認例は次のとおり。審査待ちの追加試験は探索的に解釈する。指定正例の回収だけでは誤検出の精度を確定できない。

~~~powershell
& $py -B "$d/test_extensions/score.py" test-extra-v1 --audit-only
& $py -B "$d/test_extensions/score.py" test-extra-v1 --out "$d/measurements/test-extra-v1.json"
& $py -B "$d/test_extensions/score.py" test-extra-v1 --check "$d/measurements/test-extra-v1.json"
~~~
