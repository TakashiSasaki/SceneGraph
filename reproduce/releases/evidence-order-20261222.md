[結果](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-order-20261222/reproduce/cases/box/order/RESULTS.md) ｜ [追試の手順](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-order-20261222/reproduce/cases/box/order/README.md) ｜ [96件の判定表](https://github.com/TakashiSasaki/SceneGraph/blob/evidence-order-20261222/reproduce/cases/box/order/trials.tsv) ｜ [比較画面を保存](https://raw.githubusercontent.com/TakashiSasaki/SceneGraph/evidence-order-20261222/reproduce/cases/box/order/review.html)

同じ合成シーン1枚で、ボトルと直接の親箱の関係を記録する際の出力順を比較しました。主語を先に出力した場合、正しい親を一つだけ記録できた回数がGemmaでは0/8から4/8に増え、Qwenでは0/8のままでした。候補を与えた既知の1例であり、検出を含む未知のシーンでの性能は測っていません。

追加ZIPは16,777,013バイト、449ファイル。先の試行との照合には次を実行します。モデルの再ダウンロードは不要です。

~~~text
python reproduce/restore.py cpu-p7-first cpu-order-first
python reproduce/p7_order.py first --verify --compare
python reproduce/p7_order_report.py first --check
~~~
