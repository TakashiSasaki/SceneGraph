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

## Gemma　初期タイルなし・0段・0.20

[初回と再確認の144件](reports/scope-grid-G-t0-d0-b20-v1/summary.tsv)を再現。[最終段階だけの24グラフ](summary/G-01/summary.tsv)で入力から名前を補ったのは687件。種類と位置が合った42件は箱40、机2。補う前後に対応付けが変わるため、物体全体の一致は62→96件の純増34件。いずれも中身の種類一致は0。未完のまま残る出力を含む診断。

空欄のある要求から辺も追加すると、528辺が加わり、複数の直接の親を持つ物体は159→284件に増えた。合っていた辺はどの扱いでも同じ写真の箱同士の2件。複数の親を保留するとこのうち局所の1件を失う。名前の補完を正しい収納先の裏付けには使えない。

[0.30を合わせた36グラフ](summary/G-02/summary.tsv)では、補った1,115件のうち一致76件は箱73・机3。全体の一致は113→175件、物品0件。辺を906件戻すと複数の親が247→454件になる。直接の正解も逆向きも増えない。
