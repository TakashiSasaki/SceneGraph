# 固定36条件が揃った時点で残りの作業を整理する

[静止画優先の計画](../../REMAINING.md)と対で使用する。継続の指示に従い、開発40枚の組み立て、要求の照合、追加試験前の再集計と再照合の後、`report.py --save` で `NEXT.md` と `summary.json` を作成する。引数なしで同じ2ファイルの一致を確認して次の推論へ進む。失敗時はキューがエラーを記録して停止する。既存の停止印や保存済みの異なる出力は上書きしない。

再確認は `.local/sgg-env/Scripts/python.exe -B experiments/015/still_next/report.py`。手動で区切る場合のみ `--handoff` で停止印を作る。再開時は現在のプロセスとイベント記録を確認し、`report.py --release` でこの集計に対応する停止印だけを解除する。未起動なら `.local/sgg-env/Scripts/python.exe -B -u experiments/dispatch.py experiments/development-01.txt`。
