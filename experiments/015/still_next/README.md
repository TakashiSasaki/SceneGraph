# 固定36条件が揃った時点で残りの作業を整理する

[静止画優先の計画](../../REMAINING.md)と対で使用する。現行の開発キューは、開発40枚の組み立て、要求の照合、追加試験前の再集計と再照合、最後に `report.py --handoff` を実行する。成功時は `NEXT.md` と `summary.json` を作成し、キューの既存の一時停止機能で次の推論の前に区切る。失敗時はキューがエラーを記録して停止する。実行中のグラフ作成には干渉しない。

再確認は `.local/sgg-env/Scripts/python.exe -B experiments/015/still_next/report.py`。新しい順序を決めて残りのキューを再開する際は、現在のプロセスとイベント記録を確認し、`report.py --release` でこの集計に対応する停止印だけを解除する。次に `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。別の理由で作られた停止印は解除しない。計画だけを確認する間は再開しない。
