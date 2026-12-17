# 写真の検証を501条件のどこに反映したか

[前回の台帳](../reports/progress-05/ledger.tsv)と[当初の条件](../../conditions.tsv)のID・並び・設定を照合。A07の[同一画像内でのペア選択](../../pruning/storage/RESULTS.md)、A09の[外観・文字・親による追跡](../../render_tracks/context/RESULTS.md)、C02の[範囲・分割・しきい値](../../scope_grid/RESULTS.md)の行だけを更新する。試行の成否と、その条件の記録が存在するかは区別する。独立231行、動画検索、再検索、全景12件上限は更新しない。

## 照合方法

- [A07](../../pruning/storage/)は同じ写真と方式の全ペアに対して実際に発行した要求を使った再計算。全3,072件のキー、前段失敗、物体数区分、採用した要求が全組の部分集合であること、重複をまとめた件数を確認する。
- [A09](../../render_tracks/context/)は32条件それぞれについて合成24配置のIDと近接・異時点の件数を検算する。OCR全要求と再実行結果を照合し、領域外のエラー表示が出た切り出しの出力を採用していないことを確認する。同じ入力での[時点別検索](../../render_tracks/context/query/RESULTS.md)、[移動した物の追試](../../render_tracks/context/reappear/RESULTS.md)と[24枚横断検索](../../still_storage/search/across/README.md)の予定、予測、集計も照合する。新しく更新するのは開発用の外観・文字・親の1行だけ。
- [C02](../../scope_grid/)は事前登録した72条件のうち、0.20と0.30両方で照合された組だけを先頭から採用する。設定、出力、工程記録、再集計、画像別対比較をSHA-256で接続。画像ごとの状態、6枚分の数値、比較先の実行と試行数を再検算する。1組につき6条件×6枚。深さとタイルの効果を混ぜない。
- [C01](../../stage_audit/RENDER_RESULTS.md)・[主語先の追試](../../still_storage/subject_order/RESULTS.md)・検索・幾何対照・重複統合は検算済み資料を再照合。保存した集計と証拠を対象にする。個々の生応答からの再生成は各実験の再現手順を参照。

## 実行

リポジトリ直下で Python 3.11 以降。取得済みファイルの読み取りのみで検証できる。モデルやキューは操作しない。

~~~powershell
$py = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/coverage_plan/snapshot06'
& $py -B -X utf8 "$d/test_audit06.py" -v
& $py -B -X utf8 "$d/audit06.py" preview --blocks 1
~~~

保存済みの範囲を再計算する場合は `preview` を `replay` に替え、`--blocks` で対象を指定。初回の保存に限り `create`。3組（Qwen・初期タイルなし）、6組（Qwen全て）、12組（両モデル）を別のフォルダーに保存する。対象の証拠が不足した場合や既存の保存先がある場合は作成を中止する。途中の整数は試読専用。
