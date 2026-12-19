# 空の品名に入力候補の名称を補う診断

[比較の条件](PLAN.md)・[Qwenの対照](reports/scope-grid-Q-t0-d0-b20-v1/summary.tsv)

Qwenは初期タイルなし・0段・0.20の関係判定と再確認224件で11件が不正。品名の空欄はなく、補った数は0。初回を含む144グラフの各処理で、元の重複除去または親が複数の場合の保留とグラフのハッシュ・対応が一致した。実際の採点では不正や未完を除いていない。

## 検算方法

~~~powershell
$py = '.local/sgg-env/Scripts/python.exe'
$d = 'experiments/016/scope_grid/response_check/empty'
& $py -B -X utf8 "$d/test_empty.py"
& $py -B -X utf8 "$d/empty_labels.py" scope-grid-Q-t0-d0-b20-v1
~~~

各実行で上位の `evaluate_response.py` を検算後、同じ実行名で `empty_labels.py` を実行する。Gemmaは `summarize_empty.py` に先頭からの実行数を渡す。最初の保存だけ `--save`。補ったIDと元の応答は各実行のchanges、対応と増減はdetails、初回判定と最終段階の合計はsummaryに保存する。
