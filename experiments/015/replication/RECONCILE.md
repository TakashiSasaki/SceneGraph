# 独立画像の親実行と追加実行の照合

[従来の監査](../coverage_plan/README.md)は独立画像について親実行を調べる。別のフォルダーに保存する追加判定はそこで未実施または条件付きと表示される。この照合は既存の監査を保持し、[事前登録](../dataset/evaluation/freeze.json)で確認した親・子の対応のみを別表に反映する。

- 追加分67行のうちT02を選ばなかった16行は各20枚で not_selected。残り51行の2,940件は37種類2,180出力に対応する。BUD1の通常と全景、T03の noD と二つの一致判定、V03の3方向条件で共用がある。同じ物理的な要求を複数回と数えない。
- スコアの inventory、要求と完了結果のハッシュ、初回と採用試行を照合。比較できる画像は両側の利用可能なタスクの共通部分で再計算する。欠測は想定した分母から除外しない。未審査や判断保留は以前の状態を保持する。
- 開発側の実行時間で選んだ5条件のうち、当初の計時枠6行に含まれるのは二つのS3。残り3条件は実行時間の報告で別記する。全てを台帳の行数だけで判断しない。
- plan は登録済みの指示と画像IDだけで照合可能。extra は親・子の結果と追加条件の採点がそろった後、join はさらに計時と親監査が完了した後に実行する。各段階で出力を初めて保存するときだけ --save を付ける。

~~~powershell
$py = '.local/sgg-env/Scripts/python.exe'
& $py -B -m unittest discover -s experiments/015/replication
& $py -B experiments/015/replication/reconcile.py plan
& $py -B experiments/015/replication/reconcile.py extra
& $py -B experiments/015/replication/reconcile.py join --audit checked-v3
~~~

親監査の作成は `& $py -B experiments/015/coverage_plan/audit.py --save checked-v3`。作成済みの監査を上書きしない。作成後は同じ名前をjoinで指定する。
